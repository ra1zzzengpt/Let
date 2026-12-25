"""Exercise the overview without a live compositor or any real windows."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/waybar'))
import workspace_overview as overview
import workspaces as ws


class OverviewTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        names = patch.object(ws, 'NAMES', Path(temp.name) / 'state/workspace-names.json')
        names.start()
        self.addCleanup(names.stop)

    def test_first_screen_switches_spaces_not_local_desktops(self):
        ui = overview.Overview.__new__(overview.Overview)
        for field in ('move', 'level', 'number', 'win', 'title', 'toolbar', 'status', 'render', 'name'):
            setattr(ui, field, Mock())
        ui.move.get_active.return_value = False
        ui.run = lambda action, *_: action()
        ui.loaded((23, {}, {}, ('0xabc', 'Editor'), {}))
        ui.title.set_text.assert_called_with('Spaces')
        with patch.object(overview, 'dispatch') as dispatch:
            ui.choose(2)
            dispatch.assert_called_once_with(13, None)
            ui.choose(10, move=True)
            dispatch.assert_called_with(93, '0xabc')
            ui.number.get_value_as_int.return_value = 3
            self.assertTrue(ui.edit(None, Mock(button=3), 5))
            self.assertEqual(dispatch.call_count, 2)
            ui.choose(2)
            dispatch.assert_called_with(42, None)
            ui.toggle_level()
            ui.choose(2)
            dispatch.assert_called_with(13, None)

    def test_names_are_local_atomic_and_escaped(self):
        self.assertEqual(ws.workspace_names(), {})
        ws.rename(1, '  <Код>  ')
        ws.rename(99, 'Dev')
        self.assertEqual(ws.workspace_names(), {1: '<Код>', 99: 'Dev'})
        data = ws.payload(1, 1, [], 'numbers', alias=ws.workspace_names()[1])
        self.assertIn('&lt;Код&gt;', data['tooltip'])
        self.assertEqual(data['text'], '1')
        self.assertEqual(ws.rename(1, '  '), {99: 'Dev'})
        with patch.object(Path, 'replace', side_effect=OSError):
            with self.assertRaises(OSError):
                ws.rename(99, 'Lost')
        self.assertEqual(ws.workspace_names(), {99: 'Dev'})
        self.assertEqual(list(ws.NAMES.parent.iterdir()), [ws.NAMES])

    def test_names_are_bounded(self):
        for number, name in [(0, 'Dev'), (101, 'Music'), (1, 'x'*33), (9, 'a\nb')]:
            with self.assertRaises(ValueError):
                ws.rename(number, name)
        ws.NAMES.parent.mkdir()
        for data in ('not json', '[]', '{"-1":"special","1":true,"2":"ok","101":"other"}'):
            ws.NAMES.write_text(data)
            self.assertEqual(ws.workspace_names(), {2:'ok'} if 'ok' in data else {})

    def test_clipping_on_scaled_rotated_secondary_output(self):
        monitor = {'width': 2400, 'height': 1600, 'scale': 2, 'transform': 1, 'x': -800, 'y': 80}
        window = {'at': [-900, 380], 'size': [500, 1400]}
        self.assertEqual(overview.layout(window, monitor), (0, .25, .5, .75))
        window['at'] = [0, 0]
        self.assertIsNone(overview.layout(window, monitor))

    def test_only_mapped_numbered_clients_and_no_pinned_move(self):
        window = {'workspace': {'id': 2}, 'at': [0, 0], 'size': [800, 600],
                  'class': 'kitty', 'address': '0xAb', 'monitor': 0}
        data = {'activeworkspace': {'id': 2, 'lastwindow': '0xAb'},
                'monitors': [{'id': 0, 'name': 'eDP-1', 'width': 800, 'height': 600,
                              'x': 0, 'y': 0, 'activeWorkspace': {'id': 2}}],
                'clients': [window, dict(window, mapped=False), dict(window, hidden=True),
                            dict(window, workspace={'id': -1}), dict(window, workspace={'id': 101})]}
        with patch.object(ws, 'query', side_effect=data.__getitem__):
            active, screens, apps, focused, names = overview.snapshot()
            self.assertEqual((active, screens, names), (2, {2: 'eDP-1'}, {}))
            self.assertEqual(apps, {2: [('kitty', (0, 0, 1, 1), True)]})
            self.assertEqual(focused, ('0xAb', 'kitty'))
            window['pinned'] = True
            self.assertIsNone(overview.snapshot()[3])

    @patch.object(overview, 'hypr')
    def test_dispatch_only_uses_validated_numbers_and_addresses(self, dispatch):
        for target in (0, -1, 101, '2', True, '1 })'):
            with self.assertRaises(ValueError):
                overview.dispatch(target)
        with self.assertRaises(ValueError):
            overview.dispatch(2, '0x45" }')
        dispatch.assert_not_called()
        overview.dispatch(100)
        dispatch.assert_called_with('dispatch', 'hl.dsp.focus({ workspace = 100 })')
        overview.dispatch(10)
        dispatch.assert_called_with('dispatch', 'hl.dsp.focus({ workspace = 10 })')
        overview.dispatch(99, '0x23')
        dispatch.assert_called_with('dispatch', 'hl.dsp.window.move({ window = "address:0x23", workspace = 99, follow = false })')


if __name__ == '__main__':
    unittest.main()
