#!/usr/bin/env python3
"""Isolated unit and rendering tests for Let Quick Actions."""
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import cairo

HYPR_ROOT = Path(__file__).resolve().parents[1]
MATERIAL = HYPR_ROOT / 'config/hypr/material'
WAYBAR = HYPR_ROOT / 'config/waybar'
sys.path.insert(0, str(MATERIAL))
sys.path.insert(0, str(WAYBAR))

import palettes
import quick_actions
import quick_actions_store as store
import settings_search


class QuickActionsStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.env = mock.patch.dict(os.environ, {'XDG_STATE_HOME': self.temp.name})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_settings_defaults_clamping_and_permissions(self):
        cfg = store.load_settings()
        self.assertTrue(cfg['enabled'])
        self.assertEqual(cfg['edge'], 'right')

        saved = store.save_settings({
            'enabled': False,
            'edge': 'invalid',
            'width': 9999,
            'hover_delay_ms': -50,
            'active_tab': 'draw',
            'draw_grid': 'grid',
        })
        self.assertFalse(saved['enabled'])
        self.assertEqual(saved['edge'], 'right')
        self.assertEqual(saved['width'], 620)
        self.assertEqual(saved['hover_delay_ms'], 0)
        self.assertEqual(saved['active_tab'], 'draw')
        self.assertEqual(saved['draw_grid'], 'grid')

        settings_file = store.store_dir() / 'settings.json'
        self.assertEqual(settings_file.stat().st_mode & 0o777, 0o600)
        self.assertEqual(store.load_settings()['active_tab'], 'draw')

    def test_notes_lifecycle_and_stats(self):
        data = store.load_notes()
        self.assertEqual(len(data['items']), 1)
        first = store.active_note(data)
        first['body'] = '# Sprint ideas\nDraw edge panel\nTest eraser'
        data = store.save_notes(data)
        self.assertEqual(store.note_title(store.active_note(data)), 'Sprint ideas')
        self.assertEqual(store.note_stats(first['body']), (3, 8, len(first['body'])))

        second = store.create_note(data)
        self.assertEqual(data['active'], second['id'])
        self.assertEqual(len(data['items']), 2)
        store.delete_note(data, second['id'])
        self.assertEqual(len(data['items']), 1)
        self.assertEqual(data['active'], first['id'])

        # Deleting the last note always creates a fresh blank one.
        store.delete_note(data, first['id'])
        self.assertEqual(len(data['items']), 1)
        self.assertEqual(store.active_note(data)['body'], '')

    def test_tasks_lifecycle(self):
        data = store.load_tasks()
        self.assertEqual(data['items'], [])
        item = store.add_task(data, '  Buy   coffee  ')
        self.assertIsNotNone(item)
        self.assertEqual(item['text'], 'Buy coffee')
        self.assertFalse(item['done'])
        self.assertTrue(store.toggle_task(data, item['id']))
        store.add_task(data, 'Ship Quick Actions')
        store.save_tasks(data)

        reloaded = store.load_tasks()
        self.assertEqual(len(reloaded['items']), 2)
        store.clear_done_tasks(reloaded)
        self.assertEqual([row['text'] for row in reloaded['items']], ['Ship Quick Actions'])

    def test_sketches_normalization_and_pages(self):
        data = store.load_sketches()
        self.assertEqual(len(data['pages']), 1)
        self.assertIsNone(store.normalize_stroke({'tool': 'bogus', 'points': [[1, 2]]}))
        self.assertIsNone(store.normalize_stroke({'tool': 'pen', 'points': [[float('nan'), 2]]}))

        stroke = store.normalize_stroke({
            'tool': 'arrow',
            'color': 'not-a-color',
            'width': 99,
            'points': [[1, 2], [5, 6], [10.123, 20.456]],
        })
        self.assertEqual(stroke['color'], '#e3e3e3')
        self.assertEqual(stroke['width'], 36)
        self.assertEqual(stroke['points'], [[1.0, 2.0], [10.1, 20.5]])

        page = store.active_page(data)
        page['strokes'].append(stroke)
        second = store.create_page(data)
        self.assertEqual(len(data['pages']), 2)
        store.save_sketches(data)

        reloaded = store.load_sketches()
        self.assertEqual(len(reloaded['pages']), 2)
        self.assertEqual(reloaded['active'], second['id'])
        store.delete_page(reloaded, second['id'])
        self.assertEqual(len(reloaded['pages']), 1)

    def test_safe_calculator(self):
        self.assertEqual(store.eval_expression('2 + 3 × 4'), '14')
        self.assertEqual(store.eval_expression('(10 − 2) ÷ 4'), '2')
        self.assertEqual(store.eval_expression('sqrt(81) + 2^3'), '17')
        self.assertEqual(store.eval_expression('0.1 + 0.2'), '0.3')
        for bad in (
            '',
            '1 / 0',
            '9 ** 9999',
            '__import__("os").system("true")',
            '(lambda: 1)()',
            'open("/etc/passwd")',
            'a.b',
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    store.eval_expression(bad)


class QuickActionsRenderAndIntegrationTests(unittest.TestCase):
    def test_cairo_sketch_render_and_eraser_restores_background(self):
        colors = palettes.PALETTES['ocean']
        baseline = quick_actions.render_sketch_surface([], 120, 80, colors, grid_mode='plain')
        drawn = quick_actions.render_sketch_surface(
            [{'tool': 'pen', 'color': '#ff0000', 'width': 8, 'points': [[10, 40], [60, 40], [110, 40]]}],
            120, 80, colors, grid_mode='plain',
        )
        erased = quick_actions.render_sketch_surface(
            [
                {'tool': 'pen', 'color': '#ff0000', 'width': 8, 'points': [[10, 40], [60, 40], [110, 40]]},
                {'tool': 'eraser', 'color': '#000000', 'width': 14, 'points': [[5, 40], [60, 40], [115, 40]]},
            ],
            120, 80, colors, grid_mode='plain',
        )
        self.assertNotEqual(bytes(baseline.get_data()), bytes(drawn.get_data()))
        self.assertEqual(bytes(baseline.get_data()), bytes(erased.get_data()))

        # Ensure PNG serialization works cleanly for all shape tools.
        all_tools = quick_actions.render_sketch_surface(
            [
                {'tool': 'pen', 'color': '#ffffff', 'width': 3, 'points': [[10, 10], [30, 20], [50, 15]]},
                {'tool': 'marker', 'color': '#e5c07b', 'width': 4, 'points': [[10, 30], [90, 30]]},
                {'tool': 'line', 'color': '#7aa2f7', 'width': 2, 'points': [[10, 50], [90, 50]]},
                {'tool': 'arrow', 'color': '#80cba1', 'width': 3, 'points': [[10, 65], [90, 65]]},
                {'tool': 'rect', 'color': '#f7768e', 'width': 2, 'points': [[15, 15], [60, 55]]},
                {'tool': 'oval', 'color': '#c6a0f6', 'width': 2, 'points': [[40, 20], [100, 70]]},
            ],
            120, 80, colors, grid_mode='dots', scale=2,
        )
        png = io.BytesIO()
        all_tools.write_to_png(png)
        self.assertTrue(png.getvalue().startswith(b'\x89PNG'))

    def test_fullscreen_guard_detects_active_fullscreen_workspace(self):
        monitors = json.dumps([{'name': 'DP-1', 'focused': True, 'activeWorkspace': {'id': 2}}])
        workspaces_fs = json.dumps([{'id': 2, 'hasfullscreen': True}])
        workspaces_ok = json.dumps([{'id': 2, 'hasfullscreen': False}])

        with mock.patch.object(quick_actions.subprocess, 'check_output', side_effect=[monitors, workspaces_fs]):
            self.assertTrue(quick_actions.is_fullscreen_on('DP-1'))
        with mock.patch.object(quick_actions.subprocess, 'check_output', side_effect=[monitors, workspaces_ok]):
            self.assertFalse(quick_actions.is_fullscreen_on('DP-1'))

    def test_settings_search_and_manifest_registration(self):
        for query in ('заметки', 'рисование', 'serpantinum', 'quick actions', 'edge hover'):
            with self.subTest(query=query):
                self.assertIn('quick_actions', [row[0] for row in settings_search.search(query)])
        self.assertEqual(settings_search.group_of('quick_actions'), 'Desktop')

        manifest = json.loads((HYPR_ROOT / 'material-update.json').read_text())
        self.assertIn('hypr/material/quick_actions_store.py', manifest)
        self.assertIn('hypr/material/quick_actions.py', manifest)
        self.assertIsNone(manifest['hypr/material/quick_actions_store.py'])
        self.assertIsNone(manifest['hypr/material/quick_actions.py'])

        hyprland_lua = (HYPR_ROOT / 'config/hypr/hyprland.lua').read_text()
        self.assertIn('hypr/material/quick_actions.py', hyprland_lua)
        bindings_lua = (HYPR_ROOT / 'config/hypr/material/bindings.lua').read_text()
        self.assertIn('quick_actions.py" toggle', bindings_lua)

    def test_settings_icon_and_css_validity(self):
        import gi
        gi.require_version('Gtk', '3.0')
        from gi.repository import Gtk
        import settings as let_settings

        css = Gtk.CssProvider()
        css.load_from_data((palettes.css('lavender') + '\n' + quick_actions.CSS).encode())
        self.assertGreater(len(css.to_string()), 1000)

        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 32, 32)
        cr = cairo.Context(surface)
        let_settings.draw_vector_icon(cr, 'quick_actions', 24, '#e3e3e3', '#1f1f1f')
        self.assertTrue(any(bytes(surface.get_data())))


if __name__ == '__main__':
    unittest.main()
