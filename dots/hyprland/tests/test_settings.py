#!/usr/bin/env python3
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/hypr/material'))
import keybinds as kb
import lock_layout
import settings_backend as b
import system_settings as system
import widget_layout as layouts

class SettingsTest(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.root=Path(temp.name)
        for name,value in [('CONFIG',self.root/'config'),('STATE',self.root/'state')]:
            mock=patch.object(b,name,value);mock.start();self.addCleanup(mock.stop)
        (b.CONFIG/'waybar').mkdir(parents=True)
        source=Path(__file__).resolve().parents[1]/'config/waybar/config.jsonc'
        self.data=json.loads(source.read_text());self.data['custom/ssh']['on-click']='personal command';self.data['personal']='keep me'
        self.target=self.root/'actual-config.json';self.target.write_text(json.dumps(self.data))
        (b.CONFIG/'waybar/config.jsonc').symlink_to(self.target)
        self.restart=patch.object(b.subprocess,'run',return_value=Mock(returncode=0));self.restart.start();self.addCleanup(self.restart.stop)

    def test_module_toggle_preserves_actions_groups_and_symlinks(self):
        before=self.target.read_bytes()
        b.edit_module('modules-right','cpu',False)
        after=b.read_bar();self.assertNotIn('cpu',after['modules-right'])
        self.assertEqual(after['cpu'],self.data['cpu']);self.assertEqual(after['personal'],'keep me')
        self.assertEqual(after['custom/ssh']['on-click'],'personal command')
        self.assertEqual(after['group/date-weather'],self.data['group/date-weather'])
        self.assertTrue((b.CONFIG/'waybar/config.jsonc').is_symlink())
        self.assertEqual(next((b.STATE/'settings-backups').iterdir()).read_bytes(),before)
        b.edit_module('modules-right','cpu',True);self.assertEqual(b.read_bar()['modules-right'].count('cpu'),1)

    def test_nested_toggle_and_reorder(self):
        b.edit_module('group/date-weather','custom/weather',False)
        self.assertNotIn('custom/weather',b.read_bar()['group/date-weather']['modules'])
        b.edit_module('group/date-weather','clock#time',direction=-1)
        self.assertEqual(b.read_bar()['group/date-weather']['modules'][0],'clock#time')
        self.assertEqual(b.read_bar()['modules-center'],self.data['modules-center'])

    def test_reload_failure_rolls_back(self):
        before=self.target.read_bytes()
        with patch.object(b.subprocess,'run',return_value=Mock(returncode=2)):
            with self.assertRaises(RuntimeError):b.edit_module('modules-right','cpu',False)
        self.assertEqual(self.target.read_bytes(),before)

    def test_waybar_position_switches_edges_and_orientations(self):
        self.assertEqual(b.waybar_position(),'top')
        with patch.object(b,'_restart_waybar'):
            b.set_waybar_position('left')
            left=b.read_bar()
            self.assertEqual(left['position'],'left')
            self.assertEqual(left['width'],44)
            self.assertNotIn('height',left)
            self.assertEqual(left['group/workspaces']['orientation'],'vertical')
            self.assertEqual(left['custom/media-title']['rotate'],0)
            self.assertEqual(left['group/media']['orientation'], 'vertical')
            self.assertIn('\n',left['clock#time']['format'])
            self.assertIn('\n',left['cpu']['format'])
            self.assertIn('\n',left['memory']['format'])
            self.assertEqual(left['custom/weather']['format'],'{alt}')
            self.assertNotIn('{ipaddr}',left['network']['format-ethernet'])
            self.assertEqual(left['custom/ssh']['on-click'],'personal command')
            b.set_waybar_position('right')
            right=b.read_bar()
            self.assertEqual(right['let-horizontal-faces'],left['let-horizontal-faces'])
            self.assertEqual(right['margin-right'],6)
            self.assertEqual(right['margin-left'],0)
            self.assertEqual(right['custom/media-title'],left['custom/media-title'])
            b.set_waybar_position('bottom')
            bottom=b.read_bar()
            self.assertEqual(bottom['position'],'bottom')
            self.assertEqual(bottom['height'],40)
            self.assertNotIn('width',bottom)
            self.assertEqual(bottom['group/workspaces']['orientation'],'horizontal')
            self.assertNotIn('rotate',bottom['custom/media-title'])
            self.assertNotIn('let-horizontal-faces',bottom)
            for key in b.SIDE_FACES:
                self.assertEqual(bottom[key],self.data[key],key)
        with self.assertRaises(ValueError):
            b.set_waybar_position('center')

    def test_side_faces_keep_edits_and_restore_custom_formats(self):
        data = self.data
        data['clock#time']['format'] = '{:%I:%M %p}'
        data['custom/media-title']['max-length'] = 51
        data['group/personal'] = {'orientation':'inherit', 'modules':['custom/foo']}
        b.position_bar(data, 'right')
        data['cpu']['format'] = 'personal'
        data['network']['on-click'] = 'other action'
        b.position_bar(data, 'left')
        b.position_bar(data, 'top')
        self.assertEqual(data['clock#time']['format'], '{:%I:%M %p}')
        self.assertEqual(data['custom/media-title']['max-length'], 51)
        self.assertEqual(data['cpu']['format'], 'personal')
        self.assertEqual(data['network']['on-click'], 'other action')
        self.assertEqual(data['group/personal']['orientation'], 'inherit')

    def test_scale_persists_only_after_success(self):
        with patch.object(b,'monitors',side_effect=[[{'name':'DP-1','scale':1.5}],[{'name':'DP-1','scale':2}]]),patch.object(b,'run',return_value='ok'),patch.object(b.time,'sleep'):
            self.assertEqual(b.set_scale('DP-1',2),1.5)
        self.assertEqual(b.scales(),{'DP-1':2})
        with patch.object(b,'monitors',side_effect=[[{'name':'DP-1','scale':2}],[{'name':'DP-1','scale':2}]]),patch.object(b,'run',return_value='ok') as run,patch.object(b.time,'sleep'):
            with self.assertRaises(ValueError):b.set_scale('DP-1',1.25)
            self.assertIn('2)',run.call_args.args[0][-1])
        self.assertEqual(b.scales(),{'DP-1':2})

    def test_rejects_invalid_scale_and_output(self):
        for name,value in [('DP-1',float('nan')),('DP-1',0),('DP-1',10),('DP-1"; os.execute("x")',1.5)]:
            with self.assertRaises(ValueError):b.set_scale(name,value)
        self.assertFalse((b.STATE/'display-scales.conf').exists())

    def test_desktop_widget_listing_and_removal(self):
        with patch.object(layouts,'STATE',self.root/'widgets.json'):
            layouts.save_monitor('eDP-1',[{'id':'w-clock','kind':'clock'},{'id':'w-cpu','kind':'cpu'}])
            layouts.save_monitor('DP-1',[{'id':'w-weather','kind':'weather'}])
            loaded=b.desktop_widgets()
            self.assertEqual([i['id'] for i in loaded['eDP-1']],['w-clock','w-cpu'])
            remaining=b.remove_desktop_widget('eDP-1','w-clock')
            self.assertEqual([i['id'] for i in remaining],['w-cpu'])
            self.assertEqual([i['id'] for i in b.desktop_widgets()['DP-1']],['w-weather'])

    def test_lock_widget_removal_protects_password_and_resets(self):
        with patch.object(layouts,'STATE',self.root/'widgets.json'), patch.object(lock_layout,'STATE',self.root/'lock.json'):
            screen=(1600,1000)
            items=b.lock_widgets('eDP-1',screen)
            pw=next(i for i in items if i['kind']=='password')
            hint=next(i for i in items if i['kind']=='hint')
            after_pw=b.remove_lock_widget('eDP-1',pw['id'],screen)
            self.assertEqual(sum(i['kind']=='password' for i in after_pw),1)
            after_hint=b.remove_lock_widget('eDP-1',hint['id'],screen)
            self.assertFalse(any(i['kind']=='hint' for i in after_hint))
            restored=b.reset_lock_layout('eDP-1',screen)
            self.assertTrue(any(i['kind']=='hint' for i in restored))

    def test_settings_is_separate_from_power_panel(self):
        popups=(Path(__file__).resolve().parents[1]/'config/waybar/popups.py').read_text()
        self.assertNotIn('("Settings", "settings")',popups)
        self.assertIn('custom/settings',self.data['modules-left'])
        self.assertNotIn('("Widgets", "widgets")',popups)
        self.assertNotIn('("Lock editor", "lock-edit")',popups)

    def test_stock_record_display_shortcut(self):
        config = Path(__file__).resolve().parents[1]/'config'
        with patch.object(kb, 'CONFIG', config):
            stock = kb.stock_binds()
        record = stock['super + shift + r']['command']
        self.assertEqual(record, stock['super + ctrl + print']['command'])
        self.assertTrue(record.endswith('record.py" full'))
        self.assertEqual(stock['super + r']['command'], 'hyprctl reload')

    def test_keybind_validation_and_lua_render(self):
        with patch.object(kb,'STORE',self.root/'keybinds.json'),patch.object(kb,'LUA',self.root/'keybinds.lua'),patch.object(kb,'CONFIG',self.root/'config'):
            for mods,key,command in [([],'G','kitty'),(['SUPER'],'','kitty'),(['SUPER'],'G',''),(['SUPER'],'G H','kitty'),(['SUPER'],'G"; os.exit()','kitty'),(['SUPER'],'G','kitty\nx')]:
                with self.assertRaises(ValueError):kb.add(mods,key,command)
            with patch.object(kb,'_reload'),patch.object(kb,'_present',return_value=True):
                bind=kb.add(['SHIFT','SUPER'],'G','kitty --title "x"',description='  Terminal  ')
            self.assertEqual(kb.combo(bind),'SUPER + SHIFT + G')
            self.assertEqual(bind['mods'],['SUPER','SHIFT'])
            self.assertEqual(bind['description'],'Terminal')
            rendered=(self.root/'keybinds.lua').read_text()
            self.assertIn('hl.bind("SUPER + SHIFT + G", hl.dsp.exec_cmd("kitty --title \\"x\\""))',rendered)
            self.assertEqual([item['id'] for item in kb.load()],[bind['id']])
            with patch.object(kb,'_reload'),patch.object(kb,'_present',return_value=True):
                with self.assertRaises(ValueError):kb.add(['SUPER','SHIFT'],'G','other')

    def test_keybind_media_key_without_modifier(self):
        with patch.object(kb,'STORE',self.root/'keybinds.json'),patch.object(kb,'LUA',self.root/'keybinds.lua'),patch.object(kb,'CONFIG',self.root/'config'),patch.object(kb,'_reload'),patch.object(kb,'_present',return_value=True):
            bind=kb.add([],'XF86AudioMute','wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle',repeat=True)
            self.assertEqual(kb.combo(bind),'XF86AudioMute')
            self.assertTrue(bind['repeat'])
            self.assertIn('repeating = true',(self.root/'keybinds.lua').read_text())

    def test_keybind_add_rolls_back_when_not_accepted(self):
        with patch.object(kb,'STORE',self.root/'keybinds.json'),patch.object(kb,'LUA',self.root/'keybinds.lua'),patch.object(kb,'CONFIG',self.root/'config'):
            with patch.object(kb,'_reload'),patch.object(kb,'_present',return_value=True):
                kb.add(['SUPER'],'G','kitty')
            before=(self.root/'keybinds.json').read_bytes()
            with patch.object(kb,'_reload'),patch.object(kb,'_present',return_value=False):
                with self.assertRaises(ValueError):kb.add(['SUPER'],'H','zen-browser')
            self.assertEqual((self.root/'keybinds.json').read_bytes(),before)
            self.assertEqual([item['key'] for item in kb.load()],['G'])

    def test_keybind_remove_restores_on_reload_failure(self):
        with patch.object(kb,'STORE',self.root/'keybinds.json'),patch.object(kb,'LUA',self.root/'keybinds.lua'),patch.object(kb,'CONFIG',self.root/'config'):
            with patch.object(kb,'_reload'),patch.object(kb,'_present',return_value=True):
                bind=kb.add(['SUPER'],'G','kitty')
            with patch.object(kb,'_reload',side_effect=RuntimeError('nope')):
                with self.assertRaises(RuntimeError):kb.remove(bind['id'])
            self.assertEqual([item['id'] for item in kb.load()],[bind['id']])
            with patch.object(kb,'_reload'):
                kb.remove(bind['id'])
            self.assertEqual(kb.load(),[])
            with self.assertRaises(ValueError):kb.remove('missing')

    def test_keybind_update_keeps_id_and_renders_new_command(self):
        with patch.object(kb,'STORE',self.root/'keybinds.json'),patch.object(kb,'LUA',self.root/'keybinds.lua'),patch.object(kb,'CONFIG',self.root/'config'),patch.object(kb,'_reload'),patch.object(kb,'_present',return_value=True):
            first=kb.add(['SUPER'],'G','kitty',description='Terminal')
            second=kb.add(['SUPER'],'H','zen-browser')
            changed=kb.update(first['id'],['SUPER','SHIFT'],'K','foot --title "Shell"',description='  Fast terminal  ',repeat=True)
            self.assertEqual(changed['id'],first['id'])
            self.assertEqual(kb.combo(changed),'SUPER + SHIFT + K')
            self.assertEqual(changed['description'],'Fast terminal')
            self.assertTrue(changed['repeat'])
            self.assertEqual([item['id'] for item in kb.load()],[first['id'],second['id']])
            rendered=(self.root/'keybinds.lua').read_text()
            self.assertIn('hl.bind("SUPER + SHIFT + K", hl.dsp.exec_cmd("foot --title \\"Shell\\""), { repeating = true })',rendered)
            self.assertNotIn('SUPER + G',rendered)

    def test_keybind_update_rejects_duplicate_and_invalid_input(self):
        with patch.object(kb,'STORE',self.root/'keybinds.json'),patch.object(kb,'LUA',self.root/'keybinds.lua'),patch.object(kb,'CONFIG',self.root/'config'),patch.object(kb,'_reload'),patch.object(kb,'_present',return_value=True):
            first=kb.add(['SUPER'],'G','kitty')
            second=kb.add(['SUPER'],'H','zen-browser')
            before=(self.root/'keybinds.json').read_bytes()
            with self.assertRaises(ValueError):kb.update(second['id'],['SUPER'],'G','other')
            for mods,key,command in [([],'G','kitty'),(['SUPER'],'','kitty'),(['SUPER'],'G',''),(['SUPER'],'G H','kitty')]:
                with self.assertRaises(ValueError):kb.update(first['id'],mods,key,command)
            with self.assertRaises(ValueError):kb.update('missing',['SUPER'],'J','kitty')
            self.assertEqual((self.root/'keybinds.json').read_bytes(),before)
            self.assertEqual([item['key'] for item in kb.load()],['G','H'])

    def test_keybind_update_restores_on_reload_failure(self):
        with patch.object(kb,'STORE',self.root/'keybinds.json'),patch.object(kb,'LUA',self.root/'keybinds.lua'),patch.object(kb,'CONFIG',self.root/'config'),patch.object(kb,'_reload'),patch.object(kb,'_present',return_value=True):
            bind=kb.add(['SUPER'],'G','kitty')
            before=(self.root/'keybinds.json').read_bytes()
            with patch.object(kb,'_reload',side_effect=RuntimeError('nope')):
                with self.assertRaises(RuntimeError):kb.update(bind['id'],['SUPER'],'W','firefox')
            self.assertEqual((self.root/'keybinds.json').read_bytes(),before)
            self.assertEqual(kb.load()[0]['key'],'G')
            with patch.object(kb,'_reload'),patch.object(kb,'_present',return_value=False):
                with self.assertRaises(ValueError):kb.update(bind['id'],['SUPER'],'W','firefox')
            self.assertEqual(kb.load()[0]['key'],'G')

    def test_keybind_source_parser_reads_stock_lua(self):
        with patch.object(kb,'CONFIG',Path(__file__).resolve().parents[1]/'config'):
            labels=kb.source_map()
        self.assertEqual(labels.get('super + q'),'Close window')
        self.assertEqual(labels.get('super + 1'),'Workspace 1')
        self.assertEqual(labels.get('super + shift + 1'),'Move to workspace 1')
        self.assertEqual(labels.get('super + ctrl + right'),'Move window right')
        self.assertEqual(labels.get('super + ctrl + f'),'Fullscreen')
        self.assertEqual(labels.get('super + shift + f'),'Maximize')
        self.assertEqual(labels.get('super + alt + f'),'Toggle floating')
        self.assertIn('super + t',labels)

    def test_keybind_stock_binds_expose_actions_and_commands(self):
        with patch.object(kb,'CONFIG',Path(__file__).resolve().parents[1]/'config'):
            stock=kb.stock_binds()
        self.assertEqual(stock['super + q']['action'],'hl.dsp.window.close()')
        self.assertEqual(stock['super + q']['mods'],['SUPER'])
        self.assertEqual(stock['super + q']['key'],'Q')
        self.assertEqual(stock['super + shift + f']['action'],'hl.dsp.window.fullscreen({ mode = "maximized" })')
        self.assertEqual(stock['super + 1']['action'],'homelet_workspace("slot", 1)')
        self.assertEqual(stock['super + ctrl + 0']['action'], 'homelet_workspace("space", 10)')
        self.assertEqual(stock['super + ctrl + shift + 2']['description'], 'Move to space 2')
        self.assertIn('popups.py" workspaces', stock['super + tab']['command'])
        self.assertTrue(stock['super + t']['command'])
        self.assertIn('screenshot_studio.py',stock['super + shift + s']['command'])
        self.assertTrue(stock['xf86audiomute']['command'])
        self.assertTrue(stock['xf86audiomute']['locked'])
        self.assertTrue(stock['super + mouse:272']['mouse'])
        self.assertEqual(stock['super + mouse:272']['action'],'hl.dsp.window.drag()')

    def test_keybind_stock_override_and_disable_render_unbind(self):
        with patch.object(kb,'STORE',self.root/'keybinds.json'),patch.object(kb,'LUA',self.root/'keybinds.lua'),patch.object(kb,'CONFIG',self.root/'config'),patch.object(kb,'_reload'),patch.object(kb,'_present',return_value=True):
            override=kb.add(['SUPER'],'X','',description='Close window',action='hl.dsp.window.close()',source='SUPER + Q')
            self.assertEqual(override['source'],'SUPER + Q')
            rendered=(self.root/'keybinds.lua').read_text()
            self.assertIn('hl.unbind("SUPER + Q")',rendered)
            self.assertIn('hl.unbind("SUPER + X")',rendered)
            self.assertIn('hl.bind("SUPER + X", hl.dsp.window.close())',rendered)
            disabled=kb.add(['SUPER'],'Q','',description='Close window',action='hl.dsp.window.close()',source='SUPER + Q',disabled=True)
            self.assertTrue(disabled['disabled'])
            rendered=(self.root/'keybinds.lua').read_text()
            self.assertIn('hl.unbind("SUPER + Q")\n',rendered)
            self.assertNotIn('hl.bind("SUPER + Q"',rendered)
            self.assertEqual([item['disabled'] for item in kb.load()],[False,True])
            with patch.object(kb,'_present',return_value=True):
                restored=kb.update(disabled['id'],['SUPER'],'Q','',description='Close window',action='hl.dsp.window.close()',source='SUPER + Q')
            self.assertFalse(restored['disabled'])
            self.assertIn('hl.bind("SUPER + Q", hl.dsp.window.close())',(self.root/'keybinds.lua').read_text())

    def test_keybind_active_merges_runtime_and_custom(self):
        runtime=[{'modmask':64,'key':'G','submap':'','repeat':False,'keycode':0}, {'modmask':65,'key':'G','submap':'','repeat':False,'keycode':0}]
        with patch.object(kb,'STORE',self.root/'keybinds.json'),patch.object(kb,'LUA',self.root/'keybinds.lua'),patch.object(kb,'CONFIG',self.root/'config'),patch.object(kb,'_runtime',return_value=runtime):
            kb.save([{'id':'a','mods':['SUPER'],'key':'G','command':'kitty','description':'Terminal','locked':False,'repeat':False}])
            rows=kb.active()
            self.assertEqual([row['combo'] for row in rows],['SUPER + G','SUPER + SHIFT + G'])
            self.assertTrue(rows[0]['custom'])
            self.assertEqual(rows[0]['description'],'Terminal')
            self.assertFalse(rows[1]['custom'])
            self.assertEqual(kb.display_name({'modmask':68,'key':'','keycode':23}),'SUPER + CTRL + keycode 23')

    def system_paths(self):
        for module, names in [(system, ('STORE', 'LUA', 'IDLE'))]:
            for name in names:
                mock = patch.object(module, name, self.root / 'system' / name.lower())
                mock.start()
                self.addCleanup(mock.stop)
        return system.STORE, system.LUA, system.IDLE

    def test_system_reads_lock_timer_and_defaults(self):
        store, lua, idle = self.system_paths()
        idle.parent.mkdir(parents=True)
        idle.write_text(
            'general {\n    before_sleep_cmd = loginctl lock-session\n}\n'
            'listener {\n    timeout = 600\n    on-timeout = loginctl lock-session\n}\n'
        )
        values = system.read()
        self.assertEqual(values['lock_minutes'], 10)
        self.assertTrue(values['tap_to_click'])
        self.assertTrue(values['natural_scroll'])
        self.assertFalse(values['disable_while_typing'])
        self.assertTrue(values['animations'])
        self.assertTrue(values['typing_sound'])
        store.write_text('{broken')
        self.assertEqual(system.read()['lock_minutes'], 10)

    def test_system_apply_updates_only_the_lock_listener(self):
        store, lua, idle = self.system_paths()
        idle.parent.mkdir(parents=True)
        idle.write_text(
            'general {\n    before_sleep_cmd = loginctl lock-session\n}\n'
            'listener {\n    timeout = 60\n    on-timeout = notify-send hi\n}\n'
            'listener {\n    timeout = 300\n    on-timeout = loginctl lock-session\n}\n'
        )
        with patch.object(system, '_reload') as reload, patch.object(system, '_restart_idle') as restart:
            values = system.apply({
                'lock_minutes': 15,
                'tap_to_click': False,
                'natural_scroll': False,
                'disable_while_typing': True,
                'animations': False,
            })
        text = idle.read_text()
        self.assertIn('timeout = 900', text)
        self.assertIn('timeout = 60', text)
        self.assertIn('on-timeout = notify-send hi', text)
        self.assertEqual(text.count('on-timeout = loginctl lock-session'), 1)
        rendered = lua.read_text()
        self.assertIn('tap_to_click = false', rendered)
        self.assertIn('natural_scroll = false', rendered)
        self.assertIn('disable_while_typing = true', rendered)
        self.assertIn('animations = { enabled = false }', rendered)
        self.assertEqual(values['lock_minutes'], 15)
        self.assertEqual(reload.call_count, 1)
        self.assertEqual(restart.call_count, 1)
        self.assertEqual(system.read()['lock_minutes'], 15)

    def test_system_persists_typing_sound_toggle(self):
        store, lua, idle = self.system_paths()
        idle.parent.mkdir(parents=True)
        idle.write_text('listener {\n    timeout = 300\n    on-timeout = loginctl lock-session\n}\n')
        with patch.object(system, '_reload'), patch.object(system, '_restart_idle'):
            values = system.apply({'typing_sound': False})
        self.assertFalse(values['typing_sound'])
        self.assertFalse(system.read()['typing_sound'])

    def test_accordion_navigation_and_panel_sections(self):
        import settings
        from gi.repository import Gtk
        if not Gtk.init_check()[0]:
            self.skipTest('No GTK display')
        self.system_paths()
        app = settings.Settings()
        app.style()
        window = Gtk.OffscreenWindow()
        self.addCleanup(window.destroy)
        body = Gtk.Box()
        window.add(body)
        app.search_entry = Gtk.SearchEntry()
        app.page_scroll = Gtk.Adjustment()
        app.build_sidebar(body)
        app.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        body.pack_start(app.content, True, True, 0)
        window.show_all()
        for group, state in app.group_widgets.items():
            self.assertTrue(state['button'].get_mapped(), group)
        self.assertEqual(app.expanded_groups, {'Desktop'})
        self.assertTrue(app.group_widgets['Desktop']['revealer'].get_reveal_child())
        self.assertFalse(app.group_widgets['System']['revealer'].get_reveal_child())
        for key in app.navigation:
            self.assertTrue(callable(getattr(app, 'page_' + key)))
        with patch.object(settings.GLib, 'idle_add'), patch.object(settings.typing_sound, 'play'):
            app.group_widgets['System']['button'].clicked()
            self.assertEqual(app.expanded_groups, {'System'})
            self.assertTrue(app.group_widgets['System']['revealer'].get_reveal_child())
            self.assertFalse(app.group_widgets['Desktop']['revealer'].get_reveal_child())
            self.assertTrue(app.group_widgets['Desktop']['box'].get_style_context().has_class('has-active'))
            self.assertIn('Appearance', app.group_widgets['Desktop']['subtitle'].get_text())
            app.group_widgets['System']['button'].clicked()
            self.assertEqual(app.expanded_groups, set())
            app.search_entry.set_text('тачпад')
            app.search_settings(app.search_entry)
            app.open_first_result(app.search_entry)
            self.assertEqual(app.page, 'input')
            self.assertEqual(app.search_entry.get_text(), '')
            self.assertEqual(app.expanded_groups, {'Input'})
            self.assertTrue(app.navigation['input'].get_style_context().has_class('selected'))
            app.show_page('waybar')
            self.assertEqual(app.expanded_groups, {'Desktop'})
            tabs = next(w for w in app.content.get_children() if w.get_style_context().has_class('section-tabs'))
            def buttons(widget):
                if isinstance(widget, Gtk.Button):
                    yield widget
                elif isinstance(widget, Gtk.Container):
                    for child in widget.get_children():
                        yield from buttons(child)

            def button(label):
                return next(btn for btn in buttons(app.content) if btn.get_label() == label)

            self.assertFalse(button('Save').get_sensitive())
            button('Left').clicked()
            button('⠿  CPU').clicked()
            button('Drop here').clicked()
            self.assertTrue(button('Save').get_sensitive())
            for key, tab in zip(('panel', 'group/workspaces', 'group/date-weather'), tabs.get_children(), strict=True):
                tab.clicked()
                self.assertEqual(app.panel_section, key)
                self.assertTrue(tab.get_style_context().has_class('active-pill'))
            self.assertTrue(button('Left').get_style_context().has_class('active-pill'))
            button('Cancel').clicked()
            self.assertTrue(button('Top').get_style_context().has_class('active-pill'))
            self.assertFalse(button('Save').get_sensitive())
            self.assertEqual(app.panel_section, 'group/date-weather')
            self.assertEqual(b.read_bar(), self.data)

    def test_about_only_offers_newer_releases_and_reopens_on_success(self):
        import settings
        from gi.repository import Gtk
        if not Gtk.init_check()[0]:
            self.skipTest('No GTK display')
        app = settings.Settings()
        app.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.addCleanup(app.content.destroy)
        release = settings.dots_update.Release
        record = b.CONFIG / settings.dots_update.RECEIPT
        record.parent.mkdir(parents=True)
        record.write_text('{"tag":"1.0"}')

        def buttons(widget):
            if isinstance(widget, Gtk.Button):
                yield widget
            elif isinstance(widget, Gtk.Container):
                for child in widget.get_children():
                    yield from buttons(child)

        def actions():
            return {button.get_label(): button for button in buttons(app.content)
                    if not isinstance(button, Gtk.CheckButton) or button.get_visible()}

        responses = [None, TimeoutError('Offline'), release('v1.0.0', ''), release('1.1', 'https://github.com/')]
        with patch.object(settings.dots_update, 'latest', side_effect=responses), \
             patch.object(settings.shutil, 'which', return_value='/usr/bin/sddm'), \
             patch.object(settings.dots_update, 'install') as install, \
             patch.object(settings.threading, 'Thread', side_effect=lambda target, **kw: Mock(start=target)), \
             patch.object(settings.GLib, 'idle_add', side_effect=lambda cb,*args: cb(*args)), \
             patch.object(app, 'work', side_effect=lambda task, msg, done, failed: done(task())), \
             patch.object(app, 'quit') as quit_app:
            app.page_about()
            for _ in range(3):
                self.assertEqual(list(actions()), ['Check for updates'])
                actions()['Check for updates'].clicked()
            self.assertIn('Release notes', actions())
            install.assert_not_called()
            actions()['Apply Let login screen (SDDM)'].set_active(True)
            actions()['Update to 1.1'].clicked()
            install.assert_called_once_with('1.1', b.CONFIG, b.STATE, sddm=True)
            self.assertTrue(app.restart_about)
            quit_app.assert_called_once()

    def test_app_activity_toggle_and_path_use_the_publishers_database(self):
        import settings
        from gi.repository import Gtk
        if not Gtk.init_check()[0]:
            self.skipTest('No GTK display')
        app = settings.Settings()
        app.colors = settings.palettes.PALETTES['mono']
        app.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        app.status = Gtk.Label()
        window = Gtk.OffscreenWindow()
        self.addCleanup(window.destroy)
        window.add(app.content)
        path = self.root / 'local state' / 'activity.sqlite3'

        def controls(widget):
            yield widget
            if isinstance(widget, Gtk.Container):
                for child in widget.get_children():
                    yield from controls(child)

        with patch.object(settings.app_activity, 'DB', path), \
             patch.object(settings.threading, 'Thread', side_effect=lambda target, **kw: Mock(start=target)), \
             patch.object(settings.GLib, 'idle_add', side_effect=lambda cb,*args: cb(*args)), \
             patch.object(settings.typing_sound, 'play'), \
             patch.object(app, 'work', side_effect=lambda task, msg: task()), \
             patch.object(settings.Gtk, 'Clipboard') as clipboard, \
             patch.object(settings.subprocess, 'Popen') as launch:
            app.page_activity()
            window.show_all()
            children = list(controls(app.content))
            switch = next(c for c in children if isinstance(c, Gtk.Switch))
            self.assertTrue(switch.get_active())
            self.assertFalse(path.exists())
            switch.set_active(False)
            self.assertFalse(settings.app_activity.enabled())
            switch.set_active(True)
            self.assertTrue(settings.app_activity.enabled())
            self.assertTrue(any(c.get_text()==str(path) and c.get_selectable()
                                for c in children if isinstance(c,Gtk.Label)))
            buttons = {c.get_label():c for c in children if isinstance(c,Gtk.Button)}
            buttons['Copy path'].clicked()
            clipboard.get.return_value.set_text.assert_called_once_with(str(path), -1)
            buttons['Open folder'].clicked()
            launch.assert_called_once_with(['xdg-open', str(path.parent)], start_new_session=True)

    def test_system_sound_controls_start_silently_and_edit_independently(self):
        import settings
        from gi.repository import Gtk
        if not Gtk.init_check()[0]:
            self.skipTest('No GTK display')
        self.system_paths()
        app = settings.Settings()
        app.colors = settings.palettes.PALETTES['mono']
        app.content = Gtk.Box()
        window = Gtk.OffscreenWindow()
        self.addCleanup(window.destroy)
        settings.typing_sound.attach_window(window)
        window.add(app.content)

        def widgets(widget):
            yield widget
            if isinstance(widget, Gtk.Container):
                for child in widget.get_children():
                    yield from widgets(child)

        with patch.object(settings.typing_sound, 'play') as play, patch.object(app, 'change_sound') as save:
            app.page_system()
            window.show_all()
            picker = next(w for w in widgets(window) if isinstance(w, Gtk.ComboBoxText)
                          and w.get_accessible().get_name() == 'Button sound')
            self.assertTrue(picker.set_active_id('serpantinum-quick'))
            save.assert_called_once_with('button_sample', 'serpantinum-quick')
            save.reset_mock()
            typing, buttons = [w for w in widgets(window) if isinstance(w, Gtk.Scale)]
            typing.set_value(28)
            save.assert_called_once_with('typing_volume', 28)
            buttons.set_value(71)
            save.assert_called_with('button_volume', 71)
            play.assert_not_called()
            switch = next(w for w in buttons.get_parent().get_children() if isinstance(w, Gtk.Switch))
            switch.set_active(False)
            play.assert_called_once_with('button')
            save.assert_called_with('button_sound', False)
            self.assertFalse(buttons.get_sensitive())
            self.assertTrue(typing.get_sensitive())

    def test_widget_sounds_merge_without_changing_session_files(self):
        store, lua, idle = self.system_paths()
        store.parent.mkdir(parents=True)
        store.write_text(json.dumps({'typing_sound': False, 'kb_layout': 'ru'}))
        with patch.object(system, '_reload') as reload, patch.object(system, '_restart_idle') as restart:
            system.update({'button_volume': 120, 'typing_volume': -5, 'button_sample': 'serpantinum'})
            self.assertEqual(system.read()['typing_volume'], 0)
            self.assertEqual(system.read()['button_volume'], 100)
            system.update({'button_sound': False, 'typing_volume': 31})
            reload.assert_not_called()
            restart.assert_not_called()
        saved = system.read()
        self.assertFalse(saved['typing_sound'])
        self.assertFalse(saved['button_sound'])
        self.assertEqual(saved['typing_volume'], 31)
        self.assertEqual(saved['button_sample'], 'serpantinum')
        self.assertEqual(system.normalize({'button_sample': '../file'})['button_sample'], 'let')
        self.assertEqual(saved['button_volume'], 100)
        self.assertEqual(saved['kb_layout'], 'ru')
        self.assertFalse(lua.exists())
        self.assertFalse(idle.exists())

    def test_system_never_removes_the_lock_listener(self):
        store, lua, idle = self.system_paths()
        idle.parent.mkdir(parents=True)
        idle.write_text(
            'general {\n    before_sleep_cmd = loginctl lock-session\n}\n'
            'listener {\n    timeout = 60\n    on-timeout = notify-send hi\n}\n'
            'listener {\n    timeout = 300\n    on-timeout = loginctl lock-session\n}\n'
        )
        with patch.object(system, '_reload'), patch.object(system, '_restart_idle'):
            system.apply({'lock_minutes': 0})
        text = idle.read_text()
        self.assertNotIn('on-timeout = loginctl lock-session', text)
        self.assertIn('on-timeout = notify-send hi', text)
        self.assertEqual(system.read()['lock_minutes'], 0)

    def test_system_apply_rolls_back_on_config_error(self):
        store, lua, idle = self.system_paths()
        idle.parent.mkdir(parents=True)
        original = (
            'general {\n    before_sleep_cmd = loginctl lock-session\n}\n'
            'listener {\n    timeout = 300\n    on-timeout = loginctl lock-session\n}\n'
        )
        idle.write_text(original)
        with patch.object(system, '_reload', side_effect=RuntimeError('rejected')), patch.object(system, '_restart_idle'):
            with self.assertRaises(RuntimeError):
                system.apply({'lock_minutes': 15, 'animations': False})
        self.assertEqual(idle.read_text(), original)
        self.assertFalse(store.exists())
        self.assertFalse(lua.exists())

    def test_waybar_language_and_media_are_registered(self):
        root = Path(__file__).resolve().parents[1] / 'config/waybar'
        data = json.loads((root / 'config.jsonc').read_text())
        self.assertIn('group/media', data['modules-left'])
        self.assertIn('tray', data['modules-right'])
        self.assertEqual(data['modules-left'][3], 'custom/session')
        self.assertIn('on-click', data['hyprland/language'])
        self.assertIn('custom/media-control', data)
        css = (root / 'style.css').read_text()
        self.assertIn('#backlight:hover', css)
        self.assertIn('#language:hover', css)
        self.assertIn('#custom-media-control', css)

    def test_find_pixel_updater_from_repo_and_desktop_entry(self):
        import os
        import settings as settings_mod
        found = settings_mod.find_pixel_updater()
        self.assertIsNotNone(found)
        self.assertEqual(found.name, 'pixel_updater.py')
        self.assertTrue(found.is_file())

        fake_script = self.root / 'custom-pixel/pixel_updater.py'
        fake_script.parent.mkdir(parents=True)
        fake_script.write_text('#!/usr/bin/env python3\n')
        fake_data = self.root / 'data'
        desktop = fake_data / 'applications/local.homelet.PixelUpdater.desktop'
        desktop.parent.mkdir(parents=True)
        desktop.write_text(f'[Desktop Entry]\nExec=python3 "{fake_script}"\n')
        with patch.object(settings_mod, 'HERE', self.root / 'isolated/hypr/material'), \
             patch.object(Path, 'home', return_value=self.root / 'empty-home'), \
             patch.dict(os.environ, {'XDG_DATA_HOME': str(fake_data)}, clear=False):
            os.environ.pop('HOMELET_PIXEL_UPDATER', None)
            os.environ.pop('HOMELET_REPO', None)
            self.assertEqual(settings_mod.find_pixel_updater(), fake_script)

        watch_found = settings_mod.find_pixel_watch_updater()
        self.assertIsNotNone(watch_found)
        self.assertEqual(watch_found.name, 'pixel_watch_updater.py')
        self.assertTrue(watch_found.is_file())

        fake_watch = self.root / 'custom-watch/pixel_watch_updater.py'
        fake_watch.parent.mkdir(parents=True)
        fake_watch.write_text('#!/usr/bin/env python3\n')
        w_desktop = fake_data / 'applications/local.homelet.PixelWatchUpdater.desktop'
        w_desktop.write_text(f'[Desktop Entry]\nExec=python3 "{fake_watch}"\n')
        with patch.object(settings_mod, 'HERE', self.root / 'isolated/hypr/material'), \
             patch.object(Path, 'home', return_value=self.root / 'empty-home'), \
             patch.dict(os.environ, {'XDG_DATA_HOME': str(fake_data)}, clear=False):
            os.environ.pop('HOMELET_PIXEL_WATCH_UPDATER', None)
            os.environ.pop('HOMELET_REPO', None)
            self.assertEqual(settings_mod.find_pixel_watch_updater(), fake_watch)

if __name__=='__main__':unittest.main()
