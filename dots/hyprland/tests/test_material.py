#!/usr/bin/env python3
"""Exercise the visual updater against isolated configurations and symlinks."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'apply-material.py'

class MaterialTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.release = self.root / 'release'
        shutil.copytree(ROOT / 'config', self.release)
        self.config = self.root / 'config'; self.config.mkdir()
        for name in ('hypr','waybar','mako','fuzzel','kitty'):
            (self.config/name).symlink_to(self.release/name)
        self.state = self.root / 'backups'
        self.bar = self.release/'waybar/config.jsonc'
        data = json.loads(self.bar.read_text())
        data.update(height=23, spacing=8)
        data['modules-right'].remove('custom/ssh')
        data['custom/session']['tooltip-format'] = 'Personal workflow'
        data['clock#date']['format'] = '{:%A} |'
        self.bar.write_text(json.dumps(data)+'\n')
        self.original = self.bar.read_bytes()
        self.host = self.release/'hypr/host.lua'; self.host.write_text('scale = 1.5\n')
        self.secret = self.release/'waybar/agent.token'; self.secret.write_text('test-only-token\n')

    def run_update(self, *args, success=True):
        result = subprocess.run([sys.executable,str(SCRIPT),'--no-reload','--config-dir',str(self.config),
                                 '--state-dir',str(self.state),*map(str,args)],text=True,capture_output=True)
        self.assertEqual(result.returncode == 0, success, result.stdout+result.stderr)
        return result

    def test_check_apply_repeat_restore_preserves_personal_data(self):
        self.run_update('--check')
        self.assertFalse(self.state.exists())
        self.assertEqual(self.bar.read_bytes(), self.original)
        self.run_update()
        data=json.loads(self.bar.read_text())
        self.assertEqual(data['height'],40)
        self.assertNotIn('custom/ssh',data['modules-right'])
        self.assertEqual(data['custom/session']['tooltip-format'],'Personal workflow')
        self.assertEqual(data['clock#date']['format'],'{:%A}')
        self.assertEqual(self.host.read_text(),'scale = 1.5\n')
        self.assertEqual(self.secret.read_text(),'test-only-token\n')
        self.assertTrue((self.config/'waybar').is_symlink())
        self.run_update()
        backups=list(self.state.iterdir());self.assertEqual(len(backups),1)
        self.run_update('--restore',backups[0])
        self.assertEqual(self.bar.read_bytes(),self.original)

    def test_old_side_panel_migrates_once_without_horizontal_geometry(self):
        data = json.loads(self.bar.read_text())
        data['position'] = 'left'
        data['custom/media-title'].update({'rotate':90, 'max-length':18})
        self.bar.write_text(json.dumps(data))
        self.run_update()
        updated = json.loads(self.bar.read_text())
        self.assertNotIn('height', updated)
        self.assertEqual(updated['width'], 44)
        self.assertEqual(updated['margin-bottom'], 8)
        self.assertEqual(updated['group/date-weather']['orientation'], 'vertical')
        self.assertEqual(updated['let-horizontal-faces']['clock#date']['format'], '{:%A}')
        self.assertEqual(updated['let-horizontal-faces']['custom/media-title']['max-length'], 32)
        self.assertNotIn('custom/ssh', updated['modules-right'])
        self.run_update()
        self.assertEqual(len(list(self.state.iterdir())), 1)

    def test_workspace_overview_upgrade_preserves_personal_clicks(self):
        bar = json.loads(self.bar.read_text())
        for i in range(1, 10):
            button = bar[f'custom/ws{i}']
            button.pop('on-click-right')
            button['tooltip'] = False
        bar['custom/ws3']['on-click-right'] = 'personal'
        bar['custom/ws5']['on-click'] = 'custom'
        bar['group/workspaces']['modules'].remove('custom/ws7')
        self.bar.write_text(json.dumps(bar))
        (self.release/'waybar/workspace_overview.py').unlink()
        self.run_update()
        updated = json.loads(self.bar.read_text())
        self.assertTrue((self.config/'waybar/workspace_overview.py').is_file())
        self.assertEqual(updated['group/workspaces'], bar['group/workspaces'])
        self.assertEqual(updated['custom/ws3'], bar['custom/ws3'])
        self.assertEqual(updated['custom/ws5'], bar['custom/ws5'])
        self.assertTrue(updated['custom/ws1']['tooltip'])
        self.assertIn('popups.py" workspaces', updated['custom/ws9']['on-click-right'])

    def test_migrate_stock_slots_and_gestures_once(self):
        bar = json.loads(self.bar.read_text())
        for key in ('custom/space', 'custom/ws10'):
            bar.pop(key)
            bar['group/workspaces']['modules'].remove(key)
        bar['custom/ws1']['on-click'] = "hyprctl dispatch 'hl.dsp.focus({ workspace = 1 })'"
        self.bar.write_text(json.dumps(bar))
        bindings = self.release/'hypr/config/keybinds.lua'
        bindings.write_text('hl.gesture({ fingers = 3, direction = "horizontal", action = "workspace" })\n'
                            'hl.bind(mainMod .. " + " .. i % 10, hl.dsp.focus({ workspace = i }))\n'
                            'hl.bind("ALT + 4", hl.dsp.focus({ workspace = 4 }))\n')
        (self.release/'hypr/material/spaces.lua').unlink()
        self.run_update()
        self.run_update()
        self.assertEqual(len(list(self.state.iterdir())), 1)
        updated = json.loads(self.bar.read_text())
        self.assertIn('homelet_workspace("slot", 1)', updated['custom/ws1']['on-click'])
        self.assertEqual(updated['group/workspaces']['modules'][0], 'custom/space')
        self.assertEqual(updated['group/workspaces']['modules'][-1], 'custom/ws10')
        self.assertEqual(bindings.read_text().count('require("material/spaces")'), 1)
        self.assertIn('homelet_workspace("step", -1)', bindings.read_text())
        self.assertIn('homelet_workspace("slot", i)', bindings.read_text())
        self.assertIn('hl.dsp.focus({ workspace = 4 })', bindings.read_text())

    def test_lock_command_merge_preserves_personal_settings(self):
        bindings = self.release/'hypr/config/keybinds.lua'
        original = 'hl.bind("SUPER + L", hl.dsp.exec_cmd("pidof hyprlock || hyprlock"))\n-- personal launcher\n'
        bindings.write_text(original)
        idle = self.release/'hypr/hypridle.conf'
        idle.write_text('general {\n lock_cmd = pidof hyprlock || hyprlock\n}\n# custom timeout: 900\n')
        self.run_update()
        self.assertIn('-- personal launcher', bindings.read_text())
        self.assertIn('material/lock.sh', bindings.read_text())
        self.assertIn('# custom timeout: 900', idle.read_text())
        self.run_update('--restore', next(self.state.iterdir()))
        self.assertEqual(bindings.read_text(), original)

    def test_palette_and_custom_metric_actions_survive_update(self):
        colors=self.release/'waybar/colors.css'
        colors.write_text('/* selected forest palette */')
        lua=self.release/'hypr/material/colors.lua'
        lua.write_text('-- selected palette')
        data=json.loads(self.bar.read_text());data['cpu']['on-click']='personal-monitor';data['memory'].pop('on-click',None);data['backlight'].pop('on-click',None)
        self.bar.write_text(json.dumps(data))
        self.run_update()
        self.assertEqual(colors.read_text(),'/* selected forest palette */')
        self.assertEqual(lua.read_text(),'-- selected palette')
        data=json.loads(self.bar.read_text())
        self.assertEqual(data['cpu']['on-click'],'personal-monitor')
        self.assertTrue(data['memory']['on-click'].endswith(' memory'))
        self.assertTrue(data['backlight']['on-click'].endswith(' brightness'))

    def test_local_edits_block_apply_before_writing(self):
        (self.release/'waybar/style.css').write_text('/* personal custom style */')
        self.run_update(success=False)
        self.assertEqual(self.bar.read_bytes(),self.original)
        self.assertFalse(self.state.exists())

    def test_new_edits_block_restore(self):
        self.run_update()
        self.bar.write_text(self.bar.read_text()+'\n')
        changed=self.bar.read_bytes()
        self.run_update('--restore',next(self.state.iterdir()),success=False)
        self.assertEqual(self.bar.read_bytes(),changed)

    def test_write_failure_rolls_back_already_written_files(self):
        (self.release/'waybar/popups.css').unlink()
        spec = importlib.util.spec_from_file_location('material_update', SCRIPT)
        updater = importlib.util.module_from_spec(spec); spec.loader.exec_module(updater)
        original_write = updater.write
        calls = 0
        def fail_second(path, data):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError('Simulated disk failure')
            original_write(path, data)
        argv = [str(SCRIPT),'--no-reload','--config-dir',str(self.config),'--state-dir',str(self.state)]
        with mock.patch.object(sys,'argv',argv), mock.patch.object(updater,'write',side_effect=fail_second):
            with self.assertRaises(OSError):
                updater.main()
        self.assertEqual(self.bar.read_bytes(),self.original)
        self.assertFalse((self.release/'waybar/popups.css').exists())

    def test_wireless_click_migrates_only_stock_bluetooth_action(self):
        key = 'custom/wireless-battery'
        data = json.loads(self.bar.read_text())
        old_click = data['bluetooth']['on-click']
        for before, after in [(old_click, data[key]['on-click']), ('personal-command', 'personal-command')]:
            data[key]['on-click'] = before
            self.bar.write_text(json.dumps(data))
            self.run_update()
            updated = json.loads(self.bar.read_text())
            self.assertEqual(updated[key]['on-click'], after)
            self.assertEqual(updated['bluetooth']['on-click'], old_click)
            visible = [key for key in updated['modules-right'] if key != 'cffi/let-motion']
            self.assertEqual(visible, data['modules-right'])

    def test_microphone_added_once_and_can_be_hidden(self):
        key = 'pulseaudio#microphone'
        config = json.loads(self.bar.read_text())
        del config[key]
        config['modules-right'].remove(key)
        self.bar.write_text(json.dumps(config))
        self.run_update()
        updated = json.loads(self.bar.read_text())
        self.assertEqual(updated['modules-right'].count(key), 1)
        self.assertEqual(updated[key]['target'], 'source')
        self.assertEqual(updated['modules-right'].index(key) + 1, updated['modules-right'].index('pulseaudio'))
        updated['modules-right'].remove(key)
        self.bar.write_text(json.dumps(updated))
        self.run_update()
        self.assertNotIn(key, json.loads(self.bar.read_text())['modules-right'])

    def test_mic_indicator_added_once_next_to_microphone_and_can_be_hidden(self):
        key = 'custom/mic-indicator'
        config = json.loads(self.bar.read_text())
        del config[key]
        config['modules-right'].remove(key)
        self.bar.write_text(json.dumps(config))
        self.run_update()
        updated = json.loads(self.bar.read_text())
        self.assertEqual(updated['modules-right'].count(key), 1)
        self.assertEqual(
            updated['modules-right'].index(key) + 1,
            updated['modules-right'].index('pulseaudio#microphone'),
        )
        updated['modules-right'].remove(key)
        self.bar.write_text(json.dumps(updated))
        self.run_update()
        self.assertNotIn(key, json.loads(self.bar.read_text())['modules-right'])

    def test_wireless_added_once_and_can_be_hidden(self):
        key = 'custom/wireless-battery'
        config = json.loads(self.bar.read_text())
        del config[key]
        config['modules-right'].remove(key)
        self.bar.write_text(json.dumps(config))
        self.run_update()
        updated = json.loads(self.bar.read_text())
        self.assertEqual(updated['modules-right'].count(key), 1)
        updated['modules-right'].remove(key)
        self.bar.write_text(json.dumps(updated))
        self.run_update()
        self.assertNotIn(key, json.loads(self.bar.read_text())['modules-right'])

    def test_recording_button_migrates_once_and_respects_hidden_choice(self):
        data = json.loads(self.bar.read_text())
        data.pop('custom/recording')
        data['modules-right'].remove('custom/recording')
        self.bar.write_text(json.dumps(data))
        self.run_update()
        updated = json.loads(self.bar.read_text())
        self.assertEqual(updated['modules-right'].count('custom/recording'), 1)
        self.assertTrue(updated['custom/recording']['on-click'].endswith('record.py" stop'))
        updated['modules-right'].remove('custom/recording')
        self.bar.write_text(json.dumps(updated))
        self.run_update()
        self.assertNotIn('custom/recording', json.loads(self.bar.read_text())['modules-right'])

    def test_vpn_is_added_once_and_hidden_choice_is_preserved(self):
        data=json.loads(self.bar.read_text())
        data.pop('custom/vpn')
        data['modules-right'].remove('custom/vpn')
        self.bar.write_text(json.dumps(data))
        self.run_update()
        data=json.loads(self.bar.read_text())
        self.assertIn('custom/vpn',data['modules-right'])
        data['modules-right'].remove('custom/vpn')
        self.bar.write_text(json.dumps(data))
        self.run_update()
        self.assertNotIn('custom/vpn',json.loads(self.bar.read_text())['modules-right'])

    def test_activity_upgrades_only_the_stock_icon(self):
        data = json.loads(self.bar.read_text())
        data['modules-right'].remove('custom/activity')
        for old, expected_fmt, expect_exec in [('', '{}', True), ('', '{}', True), ('personal', 'personal', False)]:
            data['custom/activity'] = {'format': old, 'on-click': 'custom'}
            self.bar.write_text(json.dumps(data))
            self.run_update()
            updated = json.loads(self.bar.read_text())
            self.assertEqual(updated['custom/activity']['format'], expected_fmt)
            self.assertEqual('exec' in updated['custom/activity'], expect_exec)
            self.assertEqual(updated['custom/activity']['on-click'], 'custom')
            self.assertNotIn('custom/activity', updated['modules-right'])

    def test_weather_poll_migration_respects_personal_settings(self):
        data = json.loads(self.bar.read_text())
        data['group/date-weather']['modules'].remove('custom/weather')
        module = data['custom/weather']
        module['exec'] = 'python3 "${XDG_CONFIG_HOME:-$HOME/.config}/waybar/weather.py"'
        module['interval'] = 1800
        module['on-click'] = 'personal-forecast'
        del module['restart-interval'], module['exec-on-event']
        self.bar.write_text(json.dumps(data))
        self.run_update()
        updated = json.loads(self.bar.read_text())
        self.assertNotIn('custom/weather', updated['group/date-weather']['modules'])
        migrated = updated['custom/weather']
        self.assertEqual(migrated['exec'], module['exec'] + ' --watch')
        self.assertNotIn('interval', migrated)
        self.assertEqual(migrated['on-click'], 'personal-forecast')
        self.assertFalse(migrated['exec-on-event'])
        module['interval'] = 900
        self.bar.write_text(json.dumps(data))
        self.run_update()
        self.assertEqual(json.loads(self.bar.read_text())['custom/weather'], module)

    def test_stock_equalizer_migrates_but_custom_and_hidden_choices_survive(self):
        data=json.loads(self.bar.read_text())
        for key in ('group/media','custom/media-title','custom/media-control'):data.pop(key)
        data['modules-left']=['custom/equalizer' if key=='group/media' else key for key in data['modules-left']]
        self.bar.write_text(json.dumps(data));self.run_update()
        actual=json.loads(self.bar.read_text())
        self.assertIn('group/media',actual['modules-left']);self.assertNotIn('custom/equalizer',actual['modules-left'])
        actual['modules-left'].remove('group/media');self.bar.write_text(json.dumps(actual));self.run_update()
        self.assertNotIn('group/media',json.loads(self.bar.read_text())['modules-left'])
        data['custom/equalizer']['exec']='personal sampler';self.bar.write_text(json.dumps(data));self.run_update()
        self.assertIn('custom/equalizer',json.loads(self.bar.read_text())['modules-left'])

    def test_settings_button_and_personal_notification_history_survive_updates(self):
        data=json.loads(self.bar.read_text());data.pop('custom/settings')
        data['modules-left'].remove('custom/settings');self.bar.write_text(json.dumps(data))
        mako=self.release/'mako/config';mako.write_text('max-history=7\nfont=Personal\n')
        self.run_update()
        data=json.loads(self.bar.read_text())
        self.assertEqual(data['modules-left'][1],'custom/settings')
        self.assertTrue(mako.read_text().startswith('max-history=7\nfont=Personal\n'))
        self.assertIn('[mode=let-focus]\ninvisible=1', mako.read_text())
        data['modules-left'].remove('custom/settings');self.bar.write_text(json.dumps(data))
        mako.write_text('font=Personal\n[urgency=critical]\ndefault-timeout=0\n')
        self.run_update()
        self.assertNotIn('custom/settings',json.loads(self.bar.read_text())['modules-left'])
        self.assertTrue(mako.read_text().startswith('max-history=30\nfont=Personal'))

    def test_settings_launch_leaves_waybar_click_process_group(self):
        # Waybar sends SIGTERM to the whole click group when it reloads.
        script = self.release / 'hypr/material/settings.py'
        script.write_text('import os; print(os.getpgrp())\n')
        command = json.loads(self.bar.read_text())['custom/settings']['on-click']
        with subprocess.Popen(['/bin/sh', '-c', command], start_new_session=True, stdout=subprocess.PIPE,
                              text=True, env={**os.environ, 'XDG_CONFIG_HOME': str(self.config)}) as click:
            output, _ = click.communicate(timeout=5)
            self.assertEqual(click.returncode, 0)
            self.assertNotEqual(int(output), click.pid)

    def test_only_stock_settings_launch_is_migrated(self):
        data = json.loads(self.bar.read_text())
        stock = data['custom/settings']['on-click']
        data['custom/settings']['on-click'] = 'python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/settings.py"'
        data['modules-left'].remove('custom/settings')
        self.bar.write_text(json.dumps(data))
        self.run_update()
        updated = json.loads(self.bar.read_text())
        self.assertEqual(updated['custom/settings']['on-click'], stock)
        self.assertNotIn('custom/settings', updated['modules-left'])
        data['custom/settings']['on-click'] = 'personal-settings'
        self.bar.write_text(json.dumps(data))
        self.run_update()
        self.assertEqual(json.loads(self.bar.read_text())['custom/settings'], data['custom/settings'])

    def test_open_editor_blocks_reload_and_process_paths_match(self):
        spec=importlib.util.spec_from_file_location('updater_guard',SCRIPT)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        with mock.patch.dict(module.os.environ,{'HYPRLAND_INSTANCE_SIGNATURE':'test'}), mock.patch.object(module.subprocess,'run',return_value=mock.Mock(stdout='{"monitor":{"levels":{"3":[{"namespace":"homelet-widget-editor"}]}}}')):
            with self.assertRaises(RuntimeError):module.guard_editor()
        with mock.patch.object(module.subprocess,'run',return_value=mock.Mock(returncode=0,stdout='')) as run:
            module.reload_session(self.config)
        pattern=run.call_args_list[0].args[0][-1]
        import re
        self.assertIsNotNone(re.fullmatch(pattern,'python3 '+str(self.config/'hypr/material/widgets.py')))
        self.assertIsNotNone(re.fullmatch(pattern,'python3 '+str(self.config/'waybar/workspaces.py')))
        self.assertIsNone(re.fullmatch(pattern,'python3 /unrelated/widgets.py'))

    def test_layout_and_actions_match_baseline(self):
        # Layout changes preserve the existing module actions.
        baseline=json.loads(subprocess.check_output(['git','show','HEAD:dots/hyprland/config/waybar/config.jsonc'],cwd=ROOT))
        current=json.loads((ROOT/'config/waybar/config.jsonc').read_text())
        self.assertEqual(current['modules-left'][:4], ['custom/power','custom/settings','group/workspaces','custom/session'])
        self.assertIn('tray',current['modules-right'])
        self.assertIn('cpu',current['modules-center'])
        bell = current['custom/notifications']
        self.assertTrue(bell['on-click'].endswith('popups.py" notifications'))
        self.assertTrue(bell['on-click-right'].endswith('notifications.py" toggle'))
        self.assertTrue(current['custom/wireless-battery']['on-click'].endswith('popups.py" wireless'))
        slots = [f'custom/ws{i}' for i in range(1, 11)]
        self.assertEqual(current['group/workspaces']['modules'], ['custom/space', *slots])
        for number, slot in enumerate(slots, 1):
            self.assertEqual(current[slot]['on-click'], f"hyprctl eval 'homelet_workspace(\"slot\", {number})()'")
            self.assertTrue(current[slot]['on-click-right'].endswith('popups.py" workspaces'))
        for key,value in baseline.items():
            if key in ('custom/notifications', 'custom/wireless-battery', 'group/workspaces', *slots):
                continue
            if isinstance(value,dict):
                for action in ('on-click','on-click-right','on-scroll-up','on-scroll-down','modules'):
                    if action in value:self.assertEqual(current[key][action],value[action])

    def test_upgrade_moves_only_the_stock_bell_and_preserves_focus_rules(self):
        data = json.loads(self.bar.read_text())
        bell = data['custom/notifications']
        center = bell['on-click']
        bell['on-click'] = bell.pop('on-click-right')
        self.bar.write_text(json.dumps(data))
        self.run_update()
        updated = json.loads(self.bar.read_text())['custom/notifications']
        self.assertEqual(updated['on-click'], center)
        self.assertEqual(updated['on-click-right'], bell['on-click'])
        bell.update({'on-click': 'personal', 'on-click-right': 'custom'})
        self.bar.write_text(json.dumps(data))
        mako = self.release / 'mako/config'
        personal = 'max-history=10\n[mode=let-focus]\ninvisible=0\n'
        mako.write_text(personal)
        self.run_update()
        self.assertEqual(json.loads(self.bar.read_text())['custom/notifications'], bell)
        self.assertEqual(mako.read_text(), personal)

    def test_font_change_restarts_only_the_running_stock_bar(self):
        spec = importlib.util.spec_from_file_location('updater_font', SCRIPT)
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        with mock.patch.object(module.os, 'kill') as kill, mock.patch.object(module.subprocess, 'run') as run:
            module.reload_waybar(False)
            kill.assert_not_called()
            self.assertIn('-USR2', run.call_args.args[0])
            run.side_effect = [mock.Mock(stdout='123'), mock.Mock(stdout=''), mock.Mock(returncode=0)]
            module.reload_waybar(True)
            kill.assert_called_once_with(123, module.signal.SIGTERM)
            self.assertEqual(run.call_args.args[0], ['hyprctl', 'eval', 'hl.exec_cmd("waybar")'])
            run.side_effect = [mock.Mock(stdout=''), mock.Mock(returncode=1)]
            kill.reset_mock()
            module.reload_waybar(True)
            kill.assert_not_called()
            self.assertNotIn('hyprctl', run.call_args.args[0])

    def test_workspace_turn_font_and_fontconfig_rule(self):
        style=(ROOT/'config/waybar/style.css').read_text()
        self.assertIn('"Let Workspace Turn"',style)
        font=ROOT/'config/waybar/workspace-turn.ttf'
        self.assertTrue(font.is_file())
        self.assertTrue((ROOT/'config/waybar/WORKSPACE-TURN-LICENSE.txt').is_file())
        rule=ROOT/'config/fontconfig/conf.d/50-let-workspace-turn.conf'
        self.assertIn('<dir prefix="relative">../../waybar</dir>',rule.read_text())
        try:
            from fontTools.ttLib import TTFont
        except ImportError:
            return
        sys.path.insert(0,str(ROOT/'config/waybar'))
        from workspaces import TURN_BASE,TURN_FRAMES,TURN_ICONS
        cmap=TTFont(font).getBestCmap()
        expected={TURN_BASE+index*TURN_FRAMES+frame for index in range(len(TURN_ICONS)) for frame in range(TURN_FRAMES)}
        self.assertEqual(set(cmap), expected | {ord(icon) for icon in TURN_ICONS})
        for index, icon in enumerate(TURN_ICONS):
            self.assertEqual(cmap[ord(icon)], cmap[TURN_BASE + index * TURN_FRAMES])
        self.assertEqual(TTFont(font)['name'].getDebugName(1),'Let Workspace Turn')

if __name__ == '__main__':
    unittest.main()
