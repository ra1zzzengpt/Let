"""Isolated installs: no package manager, live profiles, network or desktop IPC."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from let import core, app, terminal


class InstallerTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='homelet-test-')
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.config=self.root/'config';self.data=self.root/'data';self.state=self.root/'state'
        self.config.mkdir();self.state.mkdir()
        self.plan=json.loads((core.ROOT/'installers/let/example-plan.json').read_text())
        self.plan.update(packages=False,install_apps=False,components=['dots'],profiles={})
        self.plan['user']={'github':'octocat','host':'server.example.org','port':443}

    def apply(self):
        with patch.object(app,'check_closed'), patch.object(core,'install_packages') as packages, contextlib.redirect_stdout(io.StringIO()):
            backup=app.apply(core.validate_plan(self.plan),self.config,self.data,self.state)
            packages.assert_called_once()
            return backup

    def test_quick_defaults_are_base_desktop_without_aur(self):
        with patch.object(core, 'executable_present', return_value=False), patch('builtins.input', side_effect=AssertionError('unexpected question')):
            plan = app.quick_plan({})
            official, aur = core.packages(plan)
        self.assertEqual(plan['components'], ['dots'])
        self.assertEqual(plan['browser'], 'firefox')
        self.assertEqual(plan['file_manager'], 'nautilus')
        self.assertEqual([row['name'] for row in plan['session']], ['Firefox', 'Kitty'])
        self.assertEqual(aur, [])
        self.assertIn('firefox', official)
        self.assertFalse(plan['services'] or plan['reload'])
        self.assertFalse(plan['profiles'] or plan['ide_versions'])
        self.assertEqual(plan['user']['host'], '')

    def test_quick_defaults_detect_apps_and_keep_personal_values(self):
        with patch.object(core, 'executable_present', side_effect=lambda name: name in ('zen-browser', 'thunar')):
            detected = app.quick_plan({})
        self.assertEqual((detected['browser'], detected['file_manager']), ('zen', 'thunar'))
        saved = copy.deepcopy(self.plan)
        saved.update(browser='firefox', file_manager='dolphin', weather={'city':'Example','latitude':10,'longitude':20})
        before = copy.deepcopy(saved)
        plan = app.quick_plan(saved)
        self.assertEqual(plan['user']['host'], saved['user']['host'])
        self.assertEqual(plan['weather'], saved['weather'])
        self.assertEqual((plan['browser'], plan['file_manager']), ('firefox', 'dolphin'))
        self.assertEqual(saved, before)
        plan['user']['host'] = 'changed'
        self.assertEqual(saved, before)

    def cli_paths(self):
        return ['--config-dir', str(self.config), '--data-dir', str(self.data), '--state-dir', str(self.state)]

    def test_quick_cli_asks_only_final_confirmation(self):
        with patch.object(os, 'geteuid', return_value=1000), patch.object(app, 'apply') as apply, patch.object(app, 'wizard', side_effect=AssertionError('wizard opened')), patch('builtins.input', return_value='y') as ask, contextlib.redirect_stdout(io.StringIO()):
            app.main(self.cli_paths())
        ask.assert_called_once()
        self.assertIn('Применить этот план?', ask.call_args.args[0])
        self.assertEqual(apply.call_args.args[0]['components'], ['dots'])

    def test_quick_cli_yes_is_noninteractive(self):
        with patch.object(os, 'geteuid', return_value=1000), patch.object(app, 'apply') as apply, patch('builtins.input', side_effect=AssertionError('unexpected question')), contextlib.redirect_stdout(io.StringIO()):
            app.main(self.cli_paths() + ['--yes'])
        apply.assert_called_once()

    def test_update_keeps_saved_plan_instead_of_quick_defaults(self):
        saved = copy.deepcopy(self.plan)
        saved.update(components=['dots', 'clion'], install_apps=False, packages=False)
        (self.state/'settings.json').write_text(json.dumps(saved))
        with patch.object(os, 'geteuid', return_value=1000), patch.object(app, 'apply') as apply, patch('builtins.input', side_effect=AssertionError('unexpected question')), contextlib.redirect_stdout(io.StringIO()):
            app.main(self.cli_paths() + ['--update', '--yes'])
        plan = apply.call_args.args[0]
        self.assertEqual(plan['components'], ['dots', 'clion'])
        self.assertFalse(plan['packages'])
        self.assertEqual(plan['user']['host'], saved['user']['host'])

    def test_quick_stage_is_ready_for_post_install_settings(self):
        with patch.object(core, 'executable_present', return_value=False):
            plan = app.quick_plan({})
        stage = self.root/'quick-stage'
        core.prepare_dots(plan, stage)
        bar = json.loads((stage/'waybar/config.jsonc').read_text())
        self.assertNotIn('custom/github', bar['modules-right'])
        self.assertNotIn('custom/ssh', bar['modules-right'])
        self.assertTrue((stage/'hypr/material/settings.py').is_file())
        receipt = json.loads((stage/'hypr/material/release.json').read_text())
        self.assertRegex(receipt['tag'], r'^v?[0-9]+\.[0-9]+')
        self.assertIn('hypr/material/dots_update.py', receipt['files'])
        self.assertTrue((stage/'hypr/material/launcher.py').is_file())
        self.assertEqual(json.loads((stage/'waybar/session.json').read_text())['apps'], plan['session'])
        self.assertIn('"firefox"', (stage/'hypr/config/keybinds.lua').read_text())

    def test_quick_cli_decline_does_not_apply(self):
        with patch.object(os, 'geteuid', return_value=1000), patch.object(app, 'apply') as apply, patch('builtins.input', return_value='n'), contextlib.redirect_stdout(io.StringIO()):
            app.main(self.cli_paths())
        apply.assert_not_called()
        self.assertFalse((self.state/'installer.lock').exists())

    def test_quick_dry_run_no_questions_or_changes(self):
        state = self.root/'new-state'
        with patch.object(app, 'apply') as apply, patch('builtins.input', side_effect=AssertionError('unexpected question')), contextlib.redirect_stdout(io.StringIO()):
            app.main(['--dry-run', '--state-dir', str(state)])
        apply.assert_not_called()
        self.assertFalse(state.exists())

    def test_advanced_is_explicit_and_plan_modes_conflict(self):
        with patch.object(app, 'wizard', return_value=self.plan) as wizard, contextlib.redirect_stdout(io.StringIO()):
            app.main(self.cli_paths() + ['--advanced', '--dry-run'], dots_only=True)
        wizard.assert_called_once_with({}, self.config, True)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            app.main(['--advanced', '--plan', 'unused.json'])
        self.assertEqual(error.exception.code, 2)

    def test_banner_plain_logs_and_no_color(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            terminal.banner()
        self.assertIn('Make yourself at home.', output.getvalue())
        self.assertNotIn('\x1b', output.getvalue())
        with patch.object(sys.stdout, 'isatty', return_value=True), patch.dict(os.environ, {'NO_COLOR':'1'}):
            self.assertEqual(terminal.styled('Let'), 'Let')
        with patch.object(shutil, 'get_terminal_size', return_value=os.terminal_size((30, 20))), contextlib.redirect_stdout(io.StringIO()) as narrow:
            terminal.banner()
        self.assertIn('L E T', narrow.getvalue())

    def test_android_standalone_artifact(self):
        manifest=self.root/'apps/android/letwidgets/app/src/main/AndroidManifest.xml'
        manifest.parent.mkdir(parents=True)
        manifest.write_text('<manifest xmlns:android="http://schemas.android.com/apk/res/android" android:versionName="4.4" />')
        dist=self.root/'apps/android/letwidgets/dist';dist.mkdir()
        original=dist/'DevWidgets-4.4.apk';original.write_bytes(b'original fixture')
        with patch.object(core,'ROOT',self.root):
            self.assertEqual(core.artifact_files(['android']),[original])
            standalone=dist/'DevWidgets-4.4-standalone.apk';standalone.write_bytes(b'standalone fixture')
            self.assertEqual(core.artifact_files(['android']),[standalone])

    def test_user_input(self):
        self.assertEqual(core.validate_user(' octocat ','[2001:db8::1]',2222),('octocat','2001:db8::1',2222))
        self.assertEqual(core.validate_user('','',22),('','',22))
        for user,host,port in [('bad--name','',22),('https://github.com/a','',22),('','[::1',22),('','https://example.org',22),('','999.1.2.3',22),('','example.org:22',22),('','example.org',0),('','example.org',65536)]:
            with self.subTest((user,host,port)),self.assertRaises(ValueError):core.validate_user(user,host,port)

    def test_agent_settings(self):
        self.plan['user']['agent_url']='http://server.example.org:8787/'
        self.plan['user']['agent_token']=' secret '
        plan=core.validate_plan(self.plan)
        self.assertEqual(plan['user']['agent_url'],'http://server.example.org:8787')
        self.assertEqual(plan['user']['agent_token'],'secret')
        destination=self.root/'agent';core.prepare_dots(plan,destination)
        ssh=json.loads((destination/'waybar/ssh.json').read_text())
        self.assertEqual(ssh,{'host':'server.example.org','port':443,
                              'agent_url':'http://server.example.org:8787',
                              'token_file':'agent.token'})
        token=destination/'waybar/agent.token'
        self.assertEqual(token.read_text(),'secret\n')
        self.assertEqual(stat.S_IMODE(token.stat().st_mode),0o600)
        for agent_url in ('ftp://server','http://user:pass@server','http://server/?query=1'):
            with self.subTest(agent_url),self.assertRaises(ValueError):
                core.validate_plan(dict(copy.deepcopy(self.plan),user={'host':'server.example.org','port':22,'agent_url':agent_url}))

    def test_invalid_plan(self):
        for change in [dict(packages='false'),dict(monitor={'name':'x"; os.exit()','scale':1}),dict(session=[{'name':'Kitty','workspace':1}]*2),dict(ide_versions={'clion':'../elsewhere'})]:
            with self.subTest(change),self.assertRaises(ValueError):core.validate_plan(dict(self.plan,**change))

    def test_reinstall_preserves_weather_visibility_from_settings(self):
        self.plan['weather'] = None
        location = {'city': 'Example', 'latitude': 10, 'longitude': 20}
        with patch.object(core, 'validate_hypr'):
            self.apply()
            bar = self.config/'waybar'
            (bar/'weather.json').write_text(json.dumps(location))
            for enabled in (True, False):
                cfg = json.loads((bar/'config.jsonc').read_text())
                modules = cfg['group/date-weather']['modules']
                if enabled:
                    modules.append('custom/weather')
                else:
                    modules.remove('custom/weather')
                (bar/'config.jsonc').write_text(json.dumps(cfg))
                self.apply()
                installed = json.loads((bar/'config.jsonc').read_text())
                self.assertEqual(installed['group/date-weather']['modules'], modules)
                self.assertEqual(json.loads((bar/'weather.json').read_text()), location)

    def test_personal_copy_disabled_modules_and_session(self):
        self.plan.update(browser='firefox',file_manager='thunar',session=[{'name':'Firefox','workspace':7}])
        self.plan['user']={'github':'','host':'','port':22}
        destination=self.root/'stage';core.prepare_dots(core.validate_plan(self.plan),destination)
        bar=json.loads((destination/'waybar/config.jsonc').read_text())
        self.assertNotIn('custom/github',bar['modules-right'])
        self.assertNotIn('custom/ssh',bar['modules-right'])
        self.assertNotIn('custom/weather',bar['group/date-weather']['modules'])
        self.assertFalse((destination/'hypr/host.lua').exists())
        self.assertFalse((destination/'waybar/weather.json').exists())
        keys=(destination/'hypr/config/keybinds.lua').read_text()
        self.assertIn('"firefox"',keys);self.assertIn('"thunar"',keys)
        result=subprocess.run([sys.executable,str(destination/'waybar/workspace_session.py'),'--check'],capture_output=True,text=True)
        self.assertIn('7: Firefox:',result.stdout);self.assertNotIn('CLion',result.stdout)
        for path in destination.rglob('*'):
            if path.is_file() and path.suffix in ('.json','.jsonc','.py','.lua'):
                self.assertNotIn('109.230.160.49',path.read_text())
                self.assertNotIn('ra1zzzengpt',path.read_text())

    @unittest.skipUnless(shutil.which('hyprland'),'Hyprland required for real Lua validation')
    def test_full_install_repeat_and_restore_original_symlink(self):
        original=self.root/'original';original.mkdir();(original/'old.txt').write_text('original')
        (self.config/'waybar').symlink_to(original)
        (self.config/'kitty').mkdir();(self.config/'kitty/personal.conf').write_text('keep')
        first=self.apply()
        generated=self.config/'waybar/github.json'
        self.assertEqual(json.loads(generated.read_text())['username'],'octocat')
        notes=(self.data/'homelet/current/NEXT-STEPS.txt').read_text()
        self.assertIn('Super+I', notes)
        self.assertIn('GitHub / Server / Weather', notes)
        first_target=os.readlink(self.config/'waybar')
        self.plan['user']['github']='another-user'
        second=self.apply()
        # Let Settings values remain authoritative over a stale installer plan.
        self.assertEqual(json.loads(generated.read_text())['username'],'octocat')
        core.restore(second)
        self.assertEqual(os.readlink(self.config/'waybar'),first_target)
        core.restore(first)
        self.assertEqual(os.readlink(self.config/'waybar'),str(original))
        self.assertEqual((self.config/'kitty/personal.conf').read_text(),'keep')
        self.assertEqual((original/'old.txt').read_text(),'original')
        self.assertFalse((self.config/'hypr').exists())

    @unittest.skipUnless(shutil.which('hyprland'),'Hyprland required for real Lua validation')
    def test_monitor_and_weather(self):
        self.plan['monitor']={'name':'eDP-1','scale':1.25}
        self.plan['weather']={'city':'Example','latitude':10,'longitude':20}
        stage=self.root/'monitor';core.prepare_dots(core.validate_plan(self.plan),stage)
        with contextlib.redirect_stdout(io.StringIO()):core.validate_hypr(stage)
        self.assertIn('1.25',(stage/'hypr/host.lua').read_text())
        self.assertEqual(json.loads((stage/'waybar/weather.json').read_text())['city'],'Example')

    def test_browser_install_is_idempotent_and_restorable(self):
        for browser in ('zen','firefox'):
            with self.subTest(browser):
                profile=self.root/browser;profile.mkdir();(profile/'prefs.js').write_text('// existing')
                (profile/'user.js').write_text('user_pref("example.custom", true);\n')
                chrome=profile/'chrome';chrome.mkdir()
                (chrome/'userChrome.css').write_text('/* personal UI */\n')
                (chrome/'userContent.css').write_text('/* personal sites */\n')
                before={p.name:p.read_bytes() for p in chrome.iterdir()}
                first=core.Transaction(self.state)
                with contextlib.redirect_stdout(io.StringIO()):core.install_browser(browser,profile,first)
                first.commit()
                self.assertIn('example.custom',(profile/'user.js').read_text())
                self.assertIn('personal sites',(chrome/'userContent.css').read_text())
                second=core.Transaction(self.state)
                with contextlib.redirect_stdout(io.StringIO()):core.install_browser(browser,profile,second)
                second.commit()
                self.assertEqual((profile/'user.js').read_text().count('// BEGIN HOMELET STYLES'),1)
                core.restore(second.backup);core.restore(first.backup)
                for name,data in before.items():self.assertEqual((chrome/name).read_bytes(),data)
                self.assertEqual((profile/'user.js').read_text(),'user_pref("example.custom", true);\n')

    def test_ide_install_and_restore(self):
        tx=core.Transaction(self.state)
        for component,version in [('clion','CLion2099.1'),('rustrover','RustRover2099.1')]:
            core.install_ide(component,version,self.data,tx)
            self.assertTrue(list((self.data/'JetBrains'/version/'plugins').rglob('*.jar')))
        tx.commit();core.restore(tx.backup)
        self.assertFalse(list((self.data/'JetBrains').rglob('*.jar')))

    def test_changed_file_blocks_restore(self):
        path=self.root/'personal';path.write_text('before')
        tx=core.Transaction(self.state);tx.write(path,'installed');tx.commit()
        path.write_text('user edit')
        with self.assertRaises(ValueError):core.restore(tx.backup)
        self.assertEqual(path.read_text(),'user edit')

    def test_failure_rolls_back(self):
        self.plan['components']=['dots','zen'];self.plan['profiles']={'zen':'/missing/profile'}
        (self.config/'mako').mkdir();(self.config/'mako/config').write_text('original')
        with patch.object(app,'check_closed'),patch.object(core,'browser_profile'),patch.object(core,'install_packages'),patch.object(core,'validate_hypr'),patch.object(core,'install_browser',side_effect=ValueError('failed')),contextlib.redirect_stdout(io.StringIO()),self.assertRaises(ValueError):
            app.apply(self.plan,self.config,self.data,self.state)
        self.assertEqual((self.config/'mako/config').read_text(),'original')
        self.assertFalse((self.config/'hypr').exists())

    def test_interrupt_rolls_back(self):
        self.plan['components']=['dots','zen'];self.plan['profiles']={'zen':'/unused'}
        with patch.object(app,'check_closed'),patch.object(core,'browser_profile'),patch.object(core,'install_packages'),patch.object(core,'validate_hypr'),patch.object(core,'install_browser',side_effect=KeyboardInterrupt),contextlib.redirect_stdout(io.StringIO()),self.assertRaises(KeyboardInterrupt):
            app.apply(self.plan,self.config,self.data,self.state)
        self.assertFalse((self.config/'waybar').exists())

    def test_dry_run_does_not_create_directories_or_call_packages(self):
        plan=self.root/'plan.json';plan.write_text(json.dumps(self.plan))
        config=self.root/'dry-config';data=self.root/'dry-data';state=self.root/'dry-state'
        with patch.object(core,'install_packages') as install,contextlib.redirect_stdout(io.StringIO()):
            app.main(['--plan',str(plan),'--dry-run','--config-dir',str(config),'--data-dir',str(data),'--state-dir',str(state)])
            install.assert_not_called()
        self.assertFalse(any(p.exists() for p in (config,data,state)))

    def test_missing_packages_use_full_system_upgrade(self):
        plan=dict(self.plan,packages=True)
        with patch.object(core,'packages',return_value=(['waybar'],[])),patch.object(core.shutil,'which',return_value='/usr/bin/pacman'),patch.object(core.subprocess,'run',return_value=subprocess.CompletedProcess([],1)),patch.object(core,'run') as run:
            core.install_packages(plan)
            run.assert_called_once_with(['sudo','pacman','-Syu','--needed','waybar'])


if __name__=='__main__':unittest.main(verbosity=2)
