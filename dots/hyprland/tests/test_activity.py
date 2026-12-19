"""Synthetic focus observations only, never inspect the user's history."""
import datetime as dt
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'config/waybar'))
import app_activity as a


class ActivityTests(unittest.TestCase):
    day = dt.date(2026, 12, 31)
    workspace = {'id': 1}
    clients = [{'focusHistoryID': 0, 'workspace': {'id':1}, 'initialClass':'Editor',
                'class':'Editor modified', 'title':'DO NOT STORE', 'address':'0x1234'}]

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        state = patch.object(a, 'DB', Path(temp.name)/'history.db')
        state.start()
        self.addCleanup(state.stop)
        self.tracker = a.Tracker()
        self.stamp = dt.datetime.combine(self.day, dt.time(23, 59, 58)).timestamp()

    def sample(self, offset, locked=False, clients=None):
        with patch.object(a.time,'time',return_value=self.stamp+offset), \
             patch.object(a.time,'monotonic',return_value=100+offset):
            self.tracker.sample(self.workspace,self.clients if clients is None else clients,locked,True)

    def test_publisher_starts_by_default_without_opening_a_panel(self):
        self.assertTrue(a.enabled())
        self.assertTrue(a.summary(self.day)['enabled'])
        self.assertFalse(a.DB.exists())  # Read-only previews do not start a publisher.
        self.sample(0)
        self.sample(3)
        self.assertTrue(a.enabled())
        self.assertEqual(a.summary(self.day, 'week')['total'], 3)

    def test_pause_survives_restart_and_resume_keeps_existing_history(self):
        self.sample(0)
        self.sample(3)
        a.configure('pause')
        self.tracker = a.Tracker()
        self.sample(6)
        self.sample(9)
        self.assertFalse(a.enabled())
        self.assertEqual(a.summary(self.day, 'week')['total'], 3)
        a.configure('start')
        self.sample(12)
        self.sample(15)
        self.assertEqual(a.summary(self.day, 'week')['total'], 6)

    def test_pause_before_first_login_and_clear_do_not_enable_tracking(self):
        a.configure('pause')
        a.configure('clear')
        self.sample(0)
        self.sample(3)
        self.assertFalse(a.enabled())
        self.assertEqual(a.summary(self.day, 'week')['total'], 0)

    def test_disconnect_saves_only_valid_pending_time(self):
        for t in (0,3,6):self.sample(t)
        self.assertEqual(a.summary(self.day, 'week')['total'],3)
        self.tracker.close()
        self.assertEqual(a.summary(self.day, 'week')['total'],6)
        self.tracker = a.Tracker()
        for t in (9,12,15):self.sample(t)
        a.configure('pause')
        self.tracker.close()
        self.assertEqual(a.summary(self.day, 'week')['total'],9)

    def test_focus_midnight_and_privacy(self):
        a.configure('start')
        self.sample(0)
        self.sample(3)
        before, after = a.summary(self.day), a.summary(self.day+a.DAY)
        self.assertEqual(before['bars'][-1], 2)
        self.assertEqual(after['bars'][0], 1)
        self.assertEqual(a.summary(self.day,'week')['apps'], [('Editor',3)])
        self.assertEqual(a.summary(self.day,'month')['total'], 2)
        self.assertEqual(a.DB.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(b'DO NOT STORE', a.DB.read_bytes())
        self.assertNotIn(b'0x1234', a.DB.read_bytes())

    def test_pause_clear_and_old_buffer(self):
        a.configure('start')
        for t in (0,3,6):self.sample(t)
        self.assertTrue(self.tracker.pending)
        a.configure('clear')
        self.tracker.flush(self.day)
        self.assertEqual(a.summary(self.day,'week')['total'], 0)
        self.sample(9)
        a.configure('pause')
        self.sample(12)
        self.assertFalse(a.summary(self.day)['enabled'])
        self.assertEqual(a.summary(self.day,'week')['total'], 0)

    def test_no_lock_suspend_or_hidden_window_time(self):
        a.configure('start')
        self.sample(0)
        self.sample(3, locked=True)
        self.sample(6)
        self.sample(500)
        self.sample(503,clients=[dict(self.clients[0],hidden=True)])
        self.assertEqual(a.summary(self.day,'week')['total'], 0)
        self.assertIsNone(a.focused({'id':2},self.clients))
        self.assertIsNone(a.focused({'id':1,'lastwindow':'0x0'},self.clients))

    def test_broken_database_does_not_stop_workspace_updates(self):
        a.DB.write_bytes(b'bad data')
        self.sample(0)
        self.assertFalse(self.tracker.pending)

    def test_label_and_icon_from_local_desktop_entries(self):
        import activity_apps
        icon = object()
        entry = Mock()
        entry.get_id.return_value = 'org.example.Text.desktop'
        entry.get_startup_wm_class.return_value = 'editor-main'
        entry.get_name.return_value = 'Text Editor'
        entry.get_executable.return_value = '/bin/example-editor'
        entry.get_icon.return_value = icon
        lookup = activity_apps.catalog([entry])
        for raw in ('org.example.Text', 'Editor-Main', 'example-editor'):
            self.assertEqual(activity_apps.resolve(raw, lookup), ('Text Editor', icon))
        lookup['minecraft-launcher'] = 'MC Launcher', icon
        self.assertEqual(activity_apps.resolve('com.mojang.minecraft', lookup), ('Minecraft', icon))
        name, fallback = activity_apps.resolve('org.sample.my-app', {})
        self.assertEqual(name, 'My app')
        self.assertIn('application-x-executable', fallback.get_names())

    def test_year_monthly_buckets_match_daily_totals_and_filter(self):
        with a.connect(initialize=True) as db:
            db.executemany('INSERT INTO usage VALUES(?,?,?,?)', [('2024-02-29', 1, 'Editor', 90),
                ('2024-02-29', 7, 'Browser', 120), ('2024-03-01', 22, 'Editor', 180),
                ('2025-01-01', 0, 'Editor', 100)])
        data = a.summary(dt.date(2024, 1, 1), 'year')
        self.assertEqual(len(data['cells']), 366)
        self.assertEqual(data['bars'][1:3], [210, 180])
        self.assertEqual(data['cells'][59], 210)
        self.assertEqual(data['total'], 390)
        self.assertEqual(sum(data['series']['Editor']), 270)

    def test_leap_month_and_week(self):
        feb = dt.date(2024,2,29)
        self.assertEqual(len(a.summary(feb,'month')['bars']),29)
        self.assertEqual(a.bounds(feb,'week'),(dt.date(2024,2,26),dt.date(2024,3,4)))
        self.assertEqual(a.duration(3720),'1h 02m')


if __name__ == '__main__':
    unittest.main()
