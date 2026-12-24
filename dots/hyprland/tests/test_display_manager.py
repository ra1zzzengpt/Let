#!/usr/bin/env python3
"""Unit tests for the interactive Displays layout engine, Lua output, and GTK canvas."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/hypr/material'))
import display_manager as dm
import settings_backend as backend


SAMPLE_MONITORS = [
    {
        'name': 'DP-1',
        'make': 'MSI',
        'model': 'G274QPF',
        'description': 'MSI G274QPF',
        'width': 2560,
        'height': 1440,
        'refreshRate': 165.0,
        'x': 0,
        'y': 0,
        'scale': 1.25,
        'transform': 0,
        'vrr': 2,
        'disabled': False,
        'focused': True,
        'availableModes': [
            '2560x1440@165.00Hz',
            '2560x1440@144.00Hz',
            '2560x1440@60.00Hz',
            '1920x1080@144.00Hz',
            '1920x1080@60.00Hz',
        ],
    },
    {
        'name': 'HDMI-A-1',
        'make': 'Dell',
        'model': 'U2419H',
        'description': 'Dell U2419H',
        'width': 1920,
        'height': 1080,
        'refreshRate': 60.0,
        'x': 2048,
        'y': 0,
        'scale': 1.0,
        'transform': 1,
        'vrr': 0,
        'disabled': False,
        'focused': False,
        'availableModes': ['1920x1080@75.00Hz', '1920x1080@60.00Hz'],
    },
]


class DisplayGeometryTests(unittest.TestCase):
    def test_modes_logical_size_and_cursor_bridge(self):
        draft = dm.draft_from_monitors(SAMPLE_MONITORS)
        self.assertEqual([m['name'] for m in draft], ['DP-1', 'HDMI-A-1'])
        # DP-1: 2560/1.25 = 2048, 1440/1.25 = 1152
        self.assertEqual(dm.logical_size(draft[0]), (2048, 1152))
        # HDMI-A-1 rotated 90°: 1080 x 1920
        self.assertEqual(dm.logical_size(draft[1]), (1080, 1920))
        # Available modes sorted highest resolution and refresh rate first
        self.assertEqual(draft[0]['modes'][0][0:2], (2560, 1440))
        self.assertEqual(draft[0]['modes'][0][2], [165.0, 144.0, 60.0])
        issues = dm.layout_issues(draft)
        self.assertEqual(issues['overlaps'], [])
        self.assertEqual(issues['disconnected'], [])
        self.assertEqual(len(issues['bridges']), 1)
        self.assertEqual(issues['bridges'][0][2], ('v', 2048, 0, 1152))

    def test_snap_drag_and_gap_resolution(self):
        draft = dm.draft_from_monitors(SAMPLE_MONITORS)
        # Drag HDMI-A-1 near the right edge of DP-1 -> snaps cleanly to x=2048, y=0
        nx, ny, guides = dm.snap_drag(draft, 'HDMI-A-1', 2070, 18, threshold=56)
        self.assertEqual((nx, ny), (2048, 0))
        self.assertEqual(len(guides), 2)
        # Introduce a cursor gap, then resolve_layout reconnects without overlaps
        draft[1]['x'] = 2400
        self.assertEqual(dm.layout_issues(draft)['disconnected'], ['HDMI-A-1'])
        dm.resolve_layout(draft, anchor_name='DP-1', keep_touching=True)
        issues = dm.layout_issues(draft)
        self.assertEqual(issues['overlaps'], [])
        self.assertEqual(issues['disconnected'], [])
        self.assertEqual(draft[1]['x'], 2048)

    def test_rotate_keeps_cursor_path_clean_and_preserves_flip(self):
        draft = dm.draft_from_monitors(SAMPLE_MONITORS)
        draft[1]['transform'] = dm.make_transform(90, flipped=True)
        dm.rotate_monitor(draft, 'HDMI-A-1', delta_steps=1, keep_touching=True)
        angle, flipped = dm.transform_parts(draft[1]['transform'])
        self.assertEqual((angle, flipped), (180, True))
        issues = dm.layout_issues(draft)
        self.assertEqual(issues['overlaps'], [])
        self.assertEqual(issues['disconnected'], [])
        self.assertEqual(min(m['x'] for m in draft), 0)
        self.assertEqual(min(m['y'] for m in draft), 0)

    def test_arrange_horizontal_and_vertical(self):
        draft = dm.draft_from_monitors(SAMPLE_MONITORS)
        dm.arrange_row(draft, vertical=True)
        issues = dm.layout_issues(draft)
        self.assertEqual(issues['overlaps'], [])
        self.assertEqual(issues['disconnected'], [])
        self.assertEqual(issues['bridges'][0][2][0], 'h')
        dm.arrange_row(draft, vertical=False)
        issues = dm.layout_issues(draft)
        self.assertEqual(issues['bridges'][0][2][0], 'v')


class DisplayPersistenceTests(unittest.TestCase):
    def test_validation_rejects_bad_names_and_all_disabled(self):
        draft = dm.draft_from_monitors(SAMPLE_MONITORS)
        draft[0]['disabled'] = True
        draft[1]['disabled'] = True
        with self.assertRaises(ValueError):
            dm.validate_layout(draft)
        bad = dm.draft_from_monitors(SAMPLE_MONITORS)
        bad[0]['name'] = 'DP-1"; os.execute("id")'
        with self.assertRaises(ValueError):
            dm.validate_layout(bad)

    def test_render_lua_save_and_rollback(self):
        draft = dm.draft_from_monitors(SAMPLE_MONITORS)
        lua = dm.render_lua(draft)
        self.assertIn('["DP-1"]', lua)
        self.assertIn('mode = "2560x1440@165.000"', lua)
        self.assertIn('transform = 1', lua)
        self.assertIn('vrr = 2', lua)

        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / 'homelet'
            with patch.object(backend, 'STATE', state_dir):
                dm.save_state(draft)
                saved = json.loads((state_dir / 'displays.json').read_text())
                self.assertEqual(saved['DP-1']['mode'], '2560x1440@165.000')
                self.assertTrue((state_dir / 'displays.lua').exists())
                self.assertEqual(backend.scales()['DP-1'], 1.25)

                # Apply rollback if Hyprland reports zero active displays afterwards
                with patch.object(backend, 'run', return_value='ok') as run_mock, \
                     patch.object(backend, 'monitors_all', return_value=[]), \
                     patch.object(dm.time, 'sleep'):
                    with self.assertRaises(RuntimeError):
                        dm.apply_layout(draft, previous=draft, persist=True)
                    self.assertEqual(run_mock.call_count, 2)


class DisplayCanvasTests(unittest.TestCase):
    def test_gtk_page_and_cairo_draw(self):
        try:
            import cairo
            import gi
            gi.require_version('Gtk', '3.0')
            from gi.repository import Gtk
        except (ImportError, ValueError):
            self.skipTest('GTK/Cairo unavailable')
        if not Gtk.init_check()[0]:
            self.skipTest('GTK display unavailable')

        import settings
        win = settings.Settings.__new__(settings.Settings)
        win.page = 'displays'
        win.colors = ('#111111', '#1a1a1a', '#242424', '#c8b7ff', '#f5f5f5', '#999999')
        win.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        win.window = Gtk.Window()
        self.addCleanup(win.window.destroy)
        win.window.add(win.content)
        win.animations_enabled = lambda: False

        with patch.object(backend, 'monitors_all', return_value=SAMPLE_MONITORS):
            dm.build_page(win)
        win.window.show_all()

        # Find DisplayCanvas and verify Cairo drawing with 2 displays + cursor bridge
        canvases = []
        def walk(w):
            if isinstance(w, Gtk.DrawingArea):
                canvases.append(w)
            if hasattr(w, 'get_children'):
                for c in w.get_children():
                    walk(c)
        walk(win.content)
        self.assertTrue(canvases)
        canvas = canvases[0]
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 720, 300)
        cr = cairo.Context(surf)
        # Render directly with explicit allocation via mock
        with patch.object(canvas, 'get_allocated_width', return_value=720), \
             patch.object(canvas, 'get_allocated_height', return_value=300):
            canvas._on_draw(canvas, cr)


if __name__ == '__main__':
    unittest.main()
