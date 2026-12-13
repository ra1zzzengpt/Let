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

    def test_save_preserves_definitions_and_detects_conflict(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'config.jsonc'
            data = {'modules-left':['cpu'], 'modules-center':[], 'modules-right':[], 'cpu': {'on-click':'personal-action'}}
            path.write_text(json.dumps(data))
            original = editor.layout(data)
            draft = copy.deepcopy(original);draft['modules-left']=[];draft['modules-right']=['cpu']
            with patch.object(editor.backend, 'bar_path', return_value=path), patch.object(editor.backend, 'STATE', Path(root)), patch.object(editor.subprocess, 'run') as run:
                run.return_value.returncode=0
                editor.save(original,draft)
                self.assertEqual(json.loads(path.read_text())['cpu'], data['cpu'])
                with self.assertRaises(ValueError):editor.save(original,draft)

    def test_reload_failure_rolls_back(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'bar';path.write_text('{"modules-left": ["cpu"]}')
            before=path.read_bytes();original=editor.layout(json.loads(before));draft=copy.deepcopy(original);draft['modules-left']=[]
            with patch.object(editor.backend,'bar_path',return_value=path),patch.object(editor.backend,'STATE',Path(root)),patch.object(editor.subprocess,'run',side_effect=OSError('failure')):
                with self.assertRaises(OSError):editor.save(original,draft)
            self.assertEqual(path.read_bytes(),before)
