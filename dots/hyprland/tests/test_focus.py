"""Exercise session transitions without changing the user's Mako or timers."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/waybar'))
import focus


class FocusTest(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, XDG_RUNTIME_DIR=tmp))
        self.run_command = self.enterContext(patch.object(focus, 'execute'))
        self.mako = self.enterContext(patch.object(focus.notifications, 'mako'))
        self.enterContext(patch.object(focus.notifications, 'refresh_bars'))
        self.now = self.enterContext(patch.object(focus.time, 'time', return_value=1000))
        self.enterContext(patch.object(focus, 'date', wraps=focus.date)).today.return_value = focus.date.fromtimestamp(1000)

    def test_work_break_and_duplicate_expiry(self):
        focus.start(25)
        work = focus.state()['session']
        self.assertEqual(work['deadline'], 2500)
        self.assertIn('--on-calendar=@2500', self.run_command.call_args.args[0])
        self.mako.assert_called_once_with('mode', '-a', 'let-focus')
        with self.assertRaises(ValueError):
            focus.start(50)
        self.now.return_value = 2500
        focus.finish(work['unit'])
        self.mako.assert_called_with('mode', '-r', 'let-focus')
        rest = focus.state()['session']
        self.assertEqual((rest['phase'], rest['deadline']), ('break', 2800))
        focus.finish(work['unit'])
        self.assertEqual(focus.state()['session'], rest)
        self.now.return_value = 2800
        focus.finish(rest['unit'])
        data = focus.state()
        self.assertEqual((data['session'], data['count'], data['minutes']), (None, 1, 25))
        self.assertEqual(self.mako.call_count, 2)

    def test_cancel_does_not_count_or_affect_next_session(self):
        focus.start(15)
        token = focus.state()['session']['unit']
        focus.finish(token, cancel=True)
        self.run_command.assert_called_with(['systemctl', '--user', 'stop', token + '.timer'], allow_missing=True)
        focus.start(50)
        focus.finish(token)
        self.assertEqual(focus.state()['count'], 0)
        self.assertEqual(focus.state()['session']['minutes'], 50)

    def test_failures_do_not_leave_focus_running(self):
        self.run_command.side_effect = RuntimeError('systemd unavailable')
        with self.assertRaises(RuntimeError):
            focus.start(25)
        self.mako.assert_not_called()
        self.run_command.side_effect = None
        self.mako.side_effect = OSError('Mako unavailable')
        with self.assertRaises(OSError):
            focus.start(25)
        self.assertIsNone(focus.state()['session'])
        self.assertIn('stop', self.run_command.call_args.args[0])

    def test_restart_and_resume_after_break_preserve_manual_dnd(self):
        focus.start(15)
        self.mako.reset_mock()
        focus.reconcile(['do-not-disturb'])
        self.mako.assert_any_call('mode', '-a', 'let-focus')
        self.now.return_value = 4000
        focus.reconcile(['do-not-disturb', 'let-focus'])
        self.assertIsNone(focus.state()['session'])
        self.mako.assert_any_call('mode', '-r', 'let-focus')
        self.assertNotIn('do-not-disturb', str(self.mako.call_args_list))


if __name__ == '__main__':
    unittest.main()
