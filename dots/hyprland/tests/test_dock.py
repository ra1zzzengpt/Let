#!/usr/bin/env python3
"""Isolated tests for Let Dock configuration, smart autohide, layout, rendering and Settings integration."""
import json
import os
from pathlib import Path
import signal
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import cairo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'config/hypr/material'))
sys.path.insert(0, str(ROOT / 'config/waybar'))

import desktop_backup
import dock
import dock_config
import palettes
import settings_search


def sample_catalog():
    return {
        'kitty': dock_config.AppEntry(
            desktop_id='kitty', name='Kitty', comment='Terminal', wm_class='kitty', executable='kitty'
        ),
        'firefox': dock_config.AppEntry(
            desktop_id='firefox', name='Firefox', comment='Web Browser', wm_class='firefox', executable='firefox'
        ),
        'org.telegram.desktop': dock_config.AppEntry(
            desktop_id='org.telegram.desktop', name='Telegram', comment='Messenger',
            wm_class='TelegramDesktop', executable='telegram-desktop'
        ),
        'org.gnome.Nautilus': dock_config.AppEntry(
            desktop_id='org.gnome.Nautilus', name='Files', comment='File Manager',
            wm_class='org.gnome.Nautilus', executable='nautilus'
        ),
        'homelet-settings': dock_config.AppEntry(
            desktop_id='homelet-settings', name='Let Settings', comment='Desktop settings',
            wm_class='local.homelet.Settings', executable='python3'
        ),
    }


class DockConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state_path = Path(self.tmp.name) / 'dock.json'
        self.catalog = sample_catalog()

    def test_defaults_and_sanitization(self):
        cfg = dock_config.normalize({
            'enabled': 'yes',  # invalid type -> default True
            'position': 'diagonal',
            'autohide': 'magic',
            'click_action': 'explode',
            'monitor': 'DP-1"; rm -rf /',
            'icon_size': 999,
            'spacing': -5,
            'radius': True,
            'edge_margin': 500,
            'autohide_delay': 10,
            'pinned': ['kitty.desktop', '../etc/passwd', 'FIREFOX.DESKTOP', 'kitty', 'bad/id'],
        }, catalog=self.catalog)
        self.assertTrue(cfg['enabled'])
        self.assertEqual(cfg['position'], 'bottom')
        self.assertEqual(cfg['autohide'], 'smart')
        self.assertEqual(cfg['click_action'], 'cycle')
        self.assertEqual(cfg['monitor'], 'all')
        self.assertEqual(cfg['icon_size'], 64)
        self.assertEqual(cfg['spacing'], 2)
        self.assertEqual(cfg['radius'], 22)
        self.assertEqual(cfg['edge_margin'], 28)
        self.assertEqual(cfg['autohide_delay'], 150)
        self.assertEqual(cfg['pinned'], ['kitty', 'FIREFOX'])

    def test_default_pinned_uses_installed_catalog(self):
        cfg = dock_config.load(path=self.state_path, catalog=self.catalog)
        self.assertEqual(cfg['pinned'], ['kitty', 'firefox', 'org.gnome.Nautilus', 'org.telegram.desktop', 'homelet-settings'])

    def test_save_update_pin_unpin_reorder_and_reset(self):
        saved = dock_config.save({'position': 'left', 'floating': False, 'pinned': ['kitty', 'firefox']},
                                 path=self.state_path, catalog=self.catalog)
        self.assertEqual(saved['position'], 'left')
        self.assertFalse(saved['floating'])
        self.assertEqual(dock_config.load(path=self.state_path, catalog=self.catalog)['pinned'], ['kitty', 'firefox'])

        updated = dock_config.pin_app('org.telegram.desktop.desktop', path=self.state_path, catalog=self.catalog)
        self.assertEqual(updated['pinned'], ['kitty', 'firefox', 'org.telegram.desktop'])

        moved = dock_config.move_pinned('org.telegram.desktop', -1, path=self.state_path, catalog=self.catalog)
        self.assertEqual(moved['pinned'], ['kitty', 'org.telegram.desktop', 'firefox'])

        unpinned = dock_config.unpin_app('firefox', path=self.state_path, catalog=self.catalog)
        self.assertEqual(unpinned['pinned'], ['kitty', 'org.telegram.desktop'])

        with self.assertRaises(ValueError):
            dock_config.pin_app('../bad', path=self.state_path, catalog=self.catalog)

        restored = dock_config.reset(path=self.state_path, catalog=self.catalog)
        self.assertEqual(restored['position'], 'bottom')
        self.assertTrue(restored['floating'])

    def test_build_items_merges_pinned_and_excludes_window_titles(self):
        cfg = dock_config.normalize({'pinned': ['kitty', 'org.telegram.desktop'], 'show_running': True}, catalog=self.catalog)
        clients = [
            {
                'address': '0x111',
                'class': 'TelegramDesktop',
                'title': 'SECRET PERSONAL CHAT TITLE',
                'mapped': True,
                'workspace': {'id': 1},
                'monitor': 0,
            },
            {
                'address': '0x222',
                'class': 'firefox',
                'title': 'PRIVATE BANKING TAB',
                'mapped': True,
                'workspace': {'id': 2},
                'monitor': 0,
            },
            {
                'address': '0x333',
                'class': 'kitty',
                'title': 'UNMAPPED',
                'mapped': False,
                'workspace': {'id': 1},
                'monitor': 0,
            },
            {
                'address': '0x444',
                'class': 'kitty',
                'title': 'SCRATCHPAD',
                'mapped': True,
                'workspace': {'id': -98},
                'monitor': 0,
            },
        ]
        items = dock_config.build_items(cfg, clients, active_address='0x111', catalog=self.catalog)
        self.assertEqual([it['id'] for it in items], ['kitty', 'org.telegram.desktop', 'firefox'])
        tg = items[1]
        self.assertTrue(tg['pinned'])
        self.assertTrue(tg['active'])
        self.assertEqual(len(tg['windows']), 1)
        self.assertEqual(items[2]['section'], 'running')
        self.assertFalse(items[2]['pinned'])
        # Privacy check: never expose or store raw window titles.
        serialized = json.dumps(items, default=str)
        self.assertNotIn('SECRET PERSONAL CHAT TITLE', serialized)
        self.assertNotIn('PRIVATE BANKING TAB', serialized)

    def test_running_windows_are_local_to_each_monitors_space(self):
        cfg = dock_config.normalize({'pinned': ['kitty']}, catalog=self.catalog)
        clients = [{'address': '0x1', 'class': 'kitty', 'workspace': {'id': 10}},
                   {'address': '0x2', 'class': 'firefox', 'workspace': {'id': 20}}]
        items = dock_config.build_items(cfg, clients, active_workspaces={'DP-1': 1, 'DP-2': 11},
                                        monitor_name='DP-2', catalog=self.catalog)
        self.assertEqual([it['id'] for it in items], ['kitty', 'firefox'])
        self.assertEqual(items[0]['windows'], [])

    def test_isolate_workspaces_and_hide_running(self):
        cfg = dock_config.normalize(
            {'pinned': ['kitty'], 'show_running': True, 'isolate_workspaces': True},
            catalog=self.catalog,
        )
        clients = [
            {'address': '0x1', 'class': 'firefox', 'mapped': True, 'workspace': {'id': 1}},
            {'address': '0x2', 'class': 'org.gnome.Nautilus', 'mapped': True, 'workspace': {'id': 3}},
        ]
        items = dock_config.build_items(cfg, clients, active_workspaces={'DP-1': 1}, monitor_name='DP-1', catalog=self.catalog)
        self.assertEqual([it['id'] for it in items], ['kitty', 'firefox'])

        cfg['show_running'] = False
        items_only_pinned = dock_config.build_items(cfg, clients, catalog=self.catalog)
        self.assertEqual([it['id'] for it in items_only_pinned], ['kitty'])


class DockAutohideAndLayoutTests(unittest.TestCase):
    def test_smart_autohide_all_edges_and_fullscreen(self):
        mon = {'id': 0, 'name': 'DP-1', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'scale': 1.0,
               'transform': 0, 'activeWorkspace': {'id': 1}}
        # Never hide
        cfg = dock_config.normalize({'autohide': 'never', 'position': 'bottom'}, catalog={})
        overlapping = [{'mapped': True, 'workspace': {'id': 1}, 'monitor': 0, 'at': [800, 950], 'size': [400, 120]}]
        self.assertFalse(dock_config.should_hide(cfg, mon, (400, 68), overlapping))

        # Always hide
        cfg['autohide'] = 'always'
        self.assertTrue(dock_config.should_hide(cfg, mon, (400, 68), []))

        # Smart hide on empty desktop -> stay visible
        cfg['autohide'] = 'smart'
        self.assertFalse(dock_config.should_hide(cfg, mon, (400, 68), []))

        # Non-overlapping window at top-left -> stay visible for bottom dock
        top_win = [{'mapped': True, 'workspace': {'id': 1}, 'monitor': 0, 'at': [100, 100], 'size': [600, 500]}]
        self.assertFalse(dock_config.should_hide(cfg, mon, (400, 68), top_win))

        # Overlapping bottom window -> hide
        self.assertTrue(dock_config.should_hide(cfg, mon, (400, 68), overlapping))

        # Overlapping window on another workspace -> stay visible
        other_ws = [{'mapped': True, 'workspace': {'id': 2}, 'monitor': 0, 'at': [800, 950], 'size': [400, 120]}]
        self.assertFalse(dock_config.should_hide(cfg, mon, (400, 68), other_ws))

        # Fullscreen window anywhere -> hide
        fs_win = [{'mapped': True, 'workspace': {'id': 1}, 'monitor': 0, 'fullscreen': 1, 'at': [0, 0], 'size': [10, 10]}]
        self.assertTrue(dock_config.should_hide(cfg, mon, (400, 68), fs_win))

        # Left edge dock overlaps left-edge window
        cfg['position'] = 'left'
        left_win = [{'mapped': True, 'workspace': {'id': 1}, 'monitor': 0, 'at': [5, 450], 'size': [300, 200]}]
        self.assertTrue(dock_config.should_hide(cfg, mon, (68, 400), left_win))
        self.assertFalse(dock_config.should_hide(cfg, mon, (68, 400), overlapping))

        # Right edge dock overlaps right-edge window
        cfg['position'] = 'right'
        right_win = [{'mapped': True, 'workspace': {'id': 1}, 'monitor': 0, 'at': [1700, 450], 'size': [210, 200]}]
        self.assertTrue(dock_config.should_hide(cfg, mon, (68, 400), right_win))

        # Top edge dock overlaps top-edge window
        cfg['position'] = 'top'
        top_edge_win = [{'mapped': True, 'workspace': {'id': 1}, 'monitor': 0, 'at': [800, 0], 'size': [300, 100]}]
        self.assertTrue(dock_config.should_hide(cfg, mon, (400, 68), top_edge_win))

    def test_compute_layout_and_cairo_render_all_modes(self):
        catalog = sample_catalog()
        clients = [
            {'address': '0x1', 'class': 'kitty', 'mapped': True, 'workspace': {'id': 1}},
            {'address': '0x2', 'class': 'firefox', 'mapped': True, 'workspace': {'id': 1}},
        ]
        colors = palettes.PALETTES['mono']

        for pos in dock_config.POSITIONS:
            for floating in (True, False):
                cfg = dock_config.normalize({
                    'position': pos,
                    'floating': floating,
                    'pinned': ['kitty', 'org.telegram.desktop'],
                    'show_launcher': True,
                    'show_running': True,
                }, catalog=catalog)
                items = dock_config.build_items(cfg, clients, active_address='0x1', catalog=catalog)
                layout = dock.compute_layout(cfg, items, max_main=1200)
                # 1 launcher + 2 pinned + 1 running = 4 slots; 2 dividers (after launcher, between pinned & running)
                self.assertEqual(len(layout['slots']), 4)
                self.assertEqual(len(layout['dividers']), 2)
                self.assertEqual(layout['horizontal'], pos in ('bottom', 'top'))

                surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, layout['win_w'], layout['win_h'])
                cr = cairo.Context(surf)
                dock.draw_dock(cr, layout, cfg, colors, icon_resolver=None, hover_scales={1: 1.15}, hovered_index=1)
                self.assertTrue(any(surf.get_data()), f'Expected rendered pixels for {pos}/{floating}')

                # Fully hidden dock paints nothing.
                hidden_surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, layout['win_w'], layout['win_h'])
                dock.draw_dock(cairo.Context(hidden_surf), layout, cfg, colors, icon_resolver=None, hide_progress=1.0)
                self.assertFalse(any(hidden_surf.get_data()))

    def test_layout_shrinks_within_max_main(self):
        cfg = dock_config.normalize({'icon_size': 64, 'spacing': 16, 'pinned': [f'app{i}' for i in range(15)]}, catalog={})
        items = dock_config.build_items(cfg, [], catalog={})
        layout = dock.compute_layout(cfg, items, max_main=800)
        self.assertLessEqual(layout['pill'][2], 800)


class DockServiceAndIntegrationTests(unittest.TestCase):
    def test_sync_service_lifecycle(self):
        fake_script = Path(__file__)
        with patch.object(dock_config, 'running_pids', return_value=[4242]), \
             patch.object(dock_config.os, 'kill') as kill_mock:
            self.assertEqual(dock_config.sync_service({'enabled': True}, script_path=fake_script), 'reloaded')
            kill_mock.assert_called_once_with(4242, signal.SIGHUP)

        with patch.object(dock_config, 'running_pids', return_value=[4242]), \
             patch.object(dock_config.os, 'kill') as kill_mock:
            self.assertEqual(dock_config.sync_service({'enabled': False}, script_path=fake_script), 'stopped')
            kill_mock.assert_called_once_with(4242, signal.SIGTERM)

        with patch.object(dock_config, 'running_pids', return_value=[]), \
             patch.dict(os.environ, {'HYPRLAND_INSTANCE_SIGNATURE': 'test-sig'}), \
             patch.object(dock_config.subprocess, 'Popen') as popen_mock:
            self.assertEqual(dock_config.sync_service({'enabled': True}, script_path=fake_script), 'started')
            popen_mock.assert_called_once()

    def test_settings_search_backup_and_manifest_registration(self):
        self.assertEqual(settings_search.group_of('dock'), 'Desktop')
        for query in ('dock', 'док', 'автоскрытие', 'pinned', 'serpantinum'):
            with self.subTest(query=query):
                self.assertIn('dock', [row[0] for row in settings_search.search(query)])

        self.assertIn('dock.json', desktop_backup.STATE_FILES)

        manifest = json.loads((ROOT / 'material-update.json').read_text())
        for rel in ('hypr/material/dock_config.py', 'hypr/material/dock.py', 'hypr/material/dock_settings.py'):
            self.assertIn(rel, manifest)
            self.assertIsNone(manifest[rel])


if __name__ == '__main__':
    unittest.main()
