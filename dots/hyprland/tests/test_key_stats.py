import datetime as dt
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

CONFIG = Path(__file__).resolve().parents[1]/'config'
sys.path.insert(0, str(CONFIG/'waybar'))
import key_count as keys


class KeyStatsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.session = self.root/'hypr'/'fake'
        self.session.mkdir(parents=True)
        for name, value in [('SESSION', self.session), ('DB', self.root/'keys.db')]:
            mock = patch.object(keys, name, value)
            mock.start()
            self.addCleanup(mock.stop)
        mock = patch.object(keys, 'unlocked', return_value=True)
        self.unlocked = mock.start()
        self.addCleanup(mock.stop)
        self.now = dt.datetime(2024, 2, 29, 23, 45)
        self.writer = keys.Counter()
        self.tick()

    def tick(self, value=None, mono=0):
        if value is not None:
            self.writer.count.write_text(f'{self.writer.token} {value}')
        with keys.connect() as db:
            self.writer.sample(db, self.now, mono)
        return keys.live()

    def test_rollover_delta_rate_and_summary(self):
        self.assertEqual(self.tick(12, 1)['today'], 12)
        self.assertEqual(self.tick(12, 2)['today'], 12)
        self.assertEqual(self.tick(16, 5)['rate'], 16)
        self.assertEqual(self.tick(16, 61)['rate'], 4)
        self.now += dt.timedelta(minutes=15)
        self.assertEqual(self.tick(19, 900)['today'], 3)
        with keys.connect() as db:
            self.assertEqual(keys.summary(db, self.now.date(), 'week')['total'], 19)
            self.assertEqual(keys.summary(db, self.now.date(), 'month')['total'], 3)
            result = keys.summary(db, self.now.date(), 'year')
            self.assertEqual(len(result['cells']), 366)
            self.assertEqual(result['peak'], ('2024-02-29', 23, 16))
            self.assertEqual(result['record'], ('2024-02-29', 16))
            self.assertEqual(result['cells'][59:61], [16,3])
            self.assertEqual([r[1] for r in db.execute('pragma table_info(counts)')], ['day','hour','presses'])

    def test_pause_clear_and_lock_drop_pending_counts(self):
        self.tick(10)
        self.unlocked.return_value = False
        self.assertEqual(self.tick(14)['state'], 'Locked')
        self.assertFalse(self.writer.lease.exists())
        self.unlocked.return_value = True
        self.tick()
        self.assertEqual(self.tick(2)['today'], 12)
        keys.configure('pause')
        self.assertEqual(self.tick(40)['state'], 'Paused')
        keys.configure('start')
        self.assertEqual(self.tick()['rate'], 0)
        keys.configure('clear')
        self.assertEqual(self.tick(90)['today'], 0)
        self.assertEqual(self.tick(1)['today'], 1)

    @unittest.skipUnless(shutil.which('lua'), 'Lua not installed')
    def test_lua_only_counts_presses_and_survives_reload(self):
        code = '''
        local callbacks = {}
        hl = { on = function(name, f) callbacks[name] = f end,
               timer = function(f) tick = f; return {set_enabled = function() end} end }
        dofile('key_count.lua')
        local key = callbacks['input.keyboard.key']
        key(nil,nil,1); key(nil,nil,2); key(nil,nil,0); key(nil,nil,1); tick()
        callbacks['config.unload']()
        dofile('key_count.lua'); callbacks['input.keyboard.key'](nil,nil,1); tick()
        '''
        env = dict(os.environ, XDG_RUNTIME_DIR=str(self.root), HYPRLAND_INSTANCE_SIGNATURE='fake')
        subprocess.run(['lua','-'], input=code, env=env, text=True, check=True, cwd=CONFIG/'hypr/material')
        self.assertEqual(self.tick()['today'], 3)

    @unittest.skipUnless(shutil.which('lua'), 'Lua not installed')
    def test_verify_config_skips_live_timer(self):
        env = dict(os.environ, XDG_RUNTIME_DIR=str(self.root), HYPRLAND_INSTANCE_SIGNATURE='fake')
        code = "hl={on=function() end,timer=function() error('live timer') end}; dofile('key_count.lua')"
        subprocess.run(['lua','-','--verify-config'],input=code,env=env,text=True,check=True,
                       cwd=CONFIG/'hypr/material')

    def test_launcher_and_module(self):
        env = dict(os.environ, XDG_DATA_HOME=str(self.root), XDG_CONFIG_HOME=str(CONFIG))
        subprocess.run([sys.executable,str(CONFIG/'hypr/material/settings.py'),'--install-launcher'],env=env,check=True)
        entry = (self.root/'applications/local.homelet.KeyStats.desktop').read_text()
        self.assertIn(str(CONFIG/'waybar/popups.py')+'" keys',entry)
        bar = json.loads((CONFIG/'waybar/config.jsonc').read_text())
        self.assertEqual(bar['modules-right'].count('custom/keys'), 1)
        self.assertIn('key_stats.py',bar['custom/keys']['on-click'])
        import runpy
        import popups
        with patch.object(popups, 'main', return_value=0) as main, self.assertRaises(SystemExit):
            runpy.run_path(str(CONFIG/'waybar/key_stats.py'),run_name='__main__')
        main.assert_called_once_with([popups.__file__, 'keys'])

    def test_centered_panel_and_charts(self):
        import gi
        gi.require_version("Gtk", "3.0")
        import key_stats
        Gtk = key_stats.Gtk
        if not Gtk.init_check()[0]: self.skipTest('No display')
        self.tick(1234)
        win = Gtk.OffscreenWindow()
        self.addCleanup(win.destroy)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        win.add(box)
        from types import SimpleNamespace
        panel = key_stats.KeyStats(box, Gtk.Label(), SimpleNamespace(width=800, height=600))
        self.assertEqual(tuple(box.get_size_request()), (768, 512))
        win.show_all()
        panel.select('day', self.now.date())
        self.assertEqual(panel.total.get_text(), '1,234')
        import cairo
        cr = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 800, 275))
        for period in ('day','week','month','year'):
            panel.select(period, self.now.date())
            for mode in ('grid','bars','line'):
                panel.view(mode)
                panel.chart.paint(panel.chart,cr)
                self.assertTrue(any('1,234' in row[4] for row in panel.chart.targets))
        panel.toggle()
        self.assertFalse(panel.enabled)
        panel.erase(); panel.cancel_erase()
        self.assertEqual(panel.total.get_text(), '1,234')
        panel.erase(); panel.erase()
        self.assertEqual(panel.total.get_text(), '0')


if __name__ == '__main__':
    unittest.main()
