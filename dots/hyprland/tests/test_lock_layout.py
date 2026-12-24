#!/usr/bin/env python3
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/hypr/material'))
import widget_layout as layouts
import lock_layout as lock
import widgets

class LockTest(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.root=Path(temp.name)
        for module,name,value in [(lock,'STATE',self.root/'lock.json'),(lock,'SETTINGS_STATE',self.root/'lock-settings.json'),(lock,'RUNTIME',self.root/'runtime'),(layouts,'STATE',self.root/'desktop.json')]:
            patcher=patch.object(module,name,value);patcher.start();self.addCleanup(patcher.stop)

    def test_password_cannot_be_removed_or_duplicated(self):
        default=lock.defaults((1000,800));pw=next(i for i in default if i['kind']=='password')
        lock.save('DP-1',[i for i in default if i['kind']!='password'],(1000,800))
        self.assertEqual(sum(i['kind']=='password' for i in lock.items('DP-1',(1000,800))),1)
        lock.save('DP-1',[pw,pw],(1000,800))
        self.assertEqual(len(lock.items('DP-1',(1000,800))),1)

    def test_layouts_are_separate_and_disconnected_outputs_survive(self):
        layouts.save_monitor('DP-1',[{'kind':'clock'}]);before=layouts.STATE.read_bytes()
        lock.save('DP-1',lock.defaults((1000,800)),(1000,800))
        lock.save('DP-2',lock.defaults((800,600)),(800,600))
        self.assertEqual(layouts.STATE.read_bytes(),before)
        self.assertEqual(set(layouts.load(lock.STATE)),{'DP-1','DP-2'})

    def test_native_config_positions_scale_and_safe_fallback(self):
        app=widgets.Widgets();app.colors=widgets.palettes.PALETTES['forest'];widgets.font_setup()
        items=lock.defaults((1000,800));pw=next(i for i in items if i['kind']=='password');pw.update(x=.1,y=.2)
        lock.save('DP-1',items,(1000,800));lock.prepare({'DP-1':(1000,800,1.5)},app)
        custom=(lock.RUNTIME/'lock.conf').read_text();fallback=(lock.RUNTIME/'fallback.conf').read_text()
        self.assertIn('position = 150, -240',custom)
        self.assertIn('size = 480, 90',custom)
        self.assertIn('reload_time_ms = 50',custom)
        self.assertIn('transition_style = gates',custom)
        self.assertNotIn('reload_time_ms',fallback)
        self.assertNotIn('transition_color',fallback)
        self.assertNotIn('transition_style',fallback)
        self.assertNotIn('dots_text_format = ✦', fallback)
        self.assertIn('dots_text_format = ✦', custom)
        self.assertIn('inner_color = rgb(14221d)',custom)
        jobs=json.loads((lock.RUNTIME/'jobs.json').read_text())['jobs']
        self.assertTrue(jobs)
        for job in jobs:self.assertTrue(Path(job['path']).read_bytes().startswith(b'\x89PNG'))
        self.assertNotIn('onclick',custom)

    def test_lock_animation_setting_persists_and_strips_from_fallback(self):
        app=widgets.Widgets();app.colors=widgets.palettes.PALETTES['forest'];widgets.font_setup()
        self.assertEqual(lock.load_settings()['animation'], 'gates')
        with self.assertRaises(ValueError):
            lock.save_settings({'animation': 'unknown'})
        lock.save_settings({'animation': 'lock'})
        self.assertEqual(lock.load_settings()['animation'], 'lock')
        lock.prepare({'DP-1':(1000,800,1.0)},app)
        self.assertIn('transition_style = lock', (lock.RUNTIME/'lock.conf').read_text())
        self.assertNotIn('transition_style', (lock.RUNTIME/'fallback.conf').read_text())

class SessionTest(unittest.TestCase):
    def test_locker_starts_before_worker_and_worker_stops(self):
        import lock_session
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as temp:
            home=Path(temp);runtime=home/'runtime/homelet-lock';runtime.mkdir(parents=True)
            custom=home/'.local/lib/homelet/hyprlock';custom.parent.mkdir(parents=True)
            custom.write_text('test');custom.chmod(0o700)
            custom.with_name('lock-widgets-v1').touch()
            (runtime/'lock.conf').write_text('test');(runtime/'jobs.json').write_text('{}')
            locker=Mock();locker.wait.return_value=0;worker=Mock()
            with patch.dict('os.environ',{'XDG_RUNTIME_DIR':str(home/'runtime')}), patch.object(Path,'home',return_value=home), patch.object(sys,'argv',['lock_session.py']), patch.object(lock_session.subprocess,'Popen',side_effect=[locker,worker]) as start:
                self.assertEqual(lock_session.main(),0)
            self.assertEqual(start.call_args_list[0].args[0][0],str(custom))
            self.assertIn('lock_widgets.py',start.call_args_list[1].args[0][1])
            locker.wait.assert_called_once();worker.terminate.assert_called_once()
            # Missing/failed artwork must still wait for the real lock to finish.
            locker.reset_mock()
            with patch.dict('os.environ',{'XDG_RUNTIME_DIR':str(home/'runtime')}), patch.object(Path,'home',return_value=home), patch.object(sys,'argv',['lock_session.py']), patch.object(lock_session.subprocess,'Popen',side_effect=[locker,OSError('worker unavailable')]):
                self.assertEqual(lock_session.main(),0)
            locker.wait.assert_called_once()

if __name__=='__main__':unittest.main()
