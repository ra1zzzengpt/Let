import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/hypr/material'))
import panel_editor as editor


class PanelTests(unittest.TestCase):
    def test_move_across_zones_and_to_end(self):
        draft = dict(zip((*editor.ZONES, 'hidden'), [['a','b','c'], [], [], []]))
        editor.move(draft, 'modules-left', 0, 'modules-left', 3)
        self.assertEqual(draft['modules-left'], ['b','c','a'])
        editor.move(draft, 'modules-left', 1, 'modules-right', 0)
        self.assertEqual(draft['modules-right'], ['c'])
        editor.move(draft, 'modules-right', 0, 'hidden', 0)
        self.assertEqual(draft['hidden'], ['c'])

    def test_preview_tracks_hidden_and_group_order_without_mutating_config(self):
        data = {'modules-left': ['group/date-weather'], 'modules-center': ['cpu'],
                'modules-right': ['cffi/let-motion'], 'group/date-weather': {'modules': ['clock#time']},
                'custom/weather': {}, 'cpu': {}, 'memory': {}}
        draft = editor.make_draft(data)
        self.assertEqual(draft['hidden'], ['memory'])
        editor.move(draft, 'hidden:group/date-weather', 0, 'group/date-weather', 0)
        editor.move(draft, 'modules-center', 0, 'hidden', 0)
        self.assertEqual(editor.preview_groups(draft), [['custom/weather', 'clock#time'], [], []])
        self.assertEqual(data['modules-center'], ['cpu'])
        self.assertEqual(data['group/date-weather']['modules'], ['clock#time'])
        with self.assertRaises(ValueError):
            editor.move(draft, 'group/date-weather', 0, 'modules-left', 0)

    def test_dock_and_move_in_one_write_preserves_unedited_group(self):
        data = json.loads((Path(__file__).resolve().parents[1] / 'config/waybar/config.jsonc').read_text())
        original = editor.layout(data)
        draft = editor.make_draft(data)
        draft['position'] = 'right'
        editor.move(draft, 'modules-center', 1, 'modules-left', 0)
        editor.move(draft, 'group/date-weather', 0, 'hidden:group/date-weather', 0)
        data['cpu']['on-click'] = 'changed after opening'
        with patch.object(editor.backend, 'read_bar', return_value=data), patch.object(editor.backend, 'write_bar') as write:
            editor.save(original, draft)
            write.assert_called_once_with(data, restart=True)
        self.assertEqual(data['modules-left'][0], 'cpu')
        self.assertEqual(data['cpu']['on-click'], 'changed after opening')
        self.assertEqual(data['group/workspaces']['modules'], original['group/workspaces'])
        self.assertNotIn('clock#date', data['group/date-weather']['modules'])
        self.assertEqual(data['position'], 'right')
        self.assertEqual(data['width'], 44)

    def test_closest_edge_on_wide_and_narrow_screens(self):
        for width in (320, 700):
            for x, y, edge in ((5, 65, 'left'), (width-3, 60, 'right'),
                               (width/2, 6, 'top'), (width/2, 193, 'bottom')):
                self.assertEqual(editor.nearest_edge(x, y, width, 200), edge)

    def test_save_preserves_definitions_and_detects_conflict(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'config.jsonc'
            data = {'modules-left':['cpu'], 'modules-center':[], 'modules-right':[], 'cpu': {'on-click':'personal-action'}}
            path.write_text(json.dumps(data))
            original = editor.layout(data)
            draft = copy.deepcopy(original);draft['modules-left']=[];draft['modules-right']=['cpu']
            with patch.object(editor.backend, 'bar_path', return_value=path), patch.object(editor.backend, 'STATE', Path(root)), patch.object(editor.backend.subprocess, 'run') as run:
                run.return_value.returncode=0
                editor.save(original,draft)
                self.assertEqual(json.loads(path.read_text())['cpu'], data['cpu'])
                with self.assertRaises(ValueError):editor.save(original,draft)

    def test_reload_failure_rolls_back(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'bar';path.write_text('{"modules-left": ["cpu"]}')
            before=path.read_bytes();original=editor.layout(json.loads(before));draft=copy.deepcopy(original);draft['modules-left']=[]
            with patch.object(editor.backend,'bar_path',return_value=path),patch.object(editor.backend,'STATE',Path(root)),patch.object(editor.backend.subprocess,'run',side_effect=OSError('failure')):
                with self.assertRaises(OSError):editor.save(original,draft)
            self.assertEqual(path.read_bytes(),before)
