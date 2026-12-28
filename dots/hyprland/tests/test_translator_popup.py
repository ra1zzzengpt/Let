#!/usr/bin/env python3
"""Isolated checks for translator popup routing and its stock shortcut."""
import ast
import os
import re
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'config'
WAYBAR = CONFIG / 'waybar'
sys.path.insert(0, str(WAYBAR))
sys.path.insert(0, str(CONFIG / 'hypr/material'))
import keybinds as kb


def popup_source():
    return (WAYBAR / 'popups.py').read_text()


def open_popup_function():
    tree = ast.parse(popup_source())
    popup = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'Popup')
    method = next(node for node in popup.body
                  if isinstance(node, ast.FunctionDef) and node.name == 'open_popup')
    return ast.get_source_segment(popup_source(), method)


class TranslatorRoutingTest(unittest.TestCase):
    def test_translator_is_an_allowed_popup_mode(self):
        source = open_popup_function()
        allowed = re.search(r'if mode not in \(([^)]*)\):', source)
        self.assertIsNotNone(allowed)
        self.assertIn('"translator"', allowed.group(1))

    def test_translator_uses_centered_shared_surface_and_toggle(self):
        source = open_popup_function()
        self.assertIn("'activity', 'keys', 'g435', 'microphone', 'workspaces', 'translator'", source)
        # Same minimal-popup namespace, monitor binding, Esc handler and shared toggle path.
        self.assertNotIn('homelet-translator', popup_source())
        full = popup_source()
        self.assertIn('Layer.set_namespace(win, "homelet-system-panel" if drawer else "homelet-vibe" if vibe_mode else "minimal-popup")', full)
        self.assertIn('Layer.set_exclusive_zone(win, -1)', source)
        self.assertIn('popup_position.bind_monitor(win, monitor)', source)
        self.assertIn('if self.mode == mode and popup_position.toggle_here(self.window, monitor):', source)
        self.assertIn('e.keyval == Gdk.KEY_Escape', source)
        self.assertIn('typing_sound.attach_window(win)', source)

    def test_translator_is_imported_lazily_and_gets_shared_close(self):
        tree = ast.parse(popup_source())
        top_level = [node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom))]
        self.assertFalse(any(
            getattr(node, 'module', '') == 'translator_popup'
            or any(alias.name == 'translator_popup' for alias in node.names)
            for node in top_level
        ))
        source = open_popup_function()
        block = ("        if mode == \"translator\":\n"
                 "            from translator_popup import TranslatorPanel\n"
                 "            TranslatorPanel(win, box, close, monitor)\n"
                 "            win.show_all()\n"
                 "            return 0\n")
        self.assertIn(block, source)
        # The panel builds the close button itself; popups.py must not add another one.
        self.assertLess(source.index('if mode == "translator":'), source.index('box.pack_start(close, False, False, 0)'))


class TranslatorBindingTest(unittest.TestCase):
    def test_super_x_opens_translator_with_xdg_config_home(self):
        bindings = (CONFIG / 'hypr/material/bindings.lua').read_text()
        self.assertIn(
            'hl.bind("SUPER + X", hl.dsp.exec_cmd([[python3 '
            '"${XDG_CONFIG_HOME:-$HOME/.config}/waybar/popups.py" translator]]))',
            bindings,
        )

    def test_binding_is_loaded_before_user_overrides(self):
        bindings = (CONFIG / 'hypr/material/bindings.lua').read_text()
        self.assertLess(bindings.index('hl.bind("SUPER + X"'), bindings.index('homelet/keybinds.lua'))
        self.assertLess(bindings.index('hl.bind("SUPER + X"'), bindings.index('dofile(custom)'))

    def test_no_stock_shortcut_conflicts_with_super_x(self):
        stock_files = list((CONFIG / 'hypr').rglob('*.lua'))
        occurrences = []
        for path in stock_files:
            for line_no, line in enumerate(path.read_text().splitlines(), 1):
                stripped = line.split('--', 1)[0]
                for combo in re.findall(r'hl\.bind\(\s*"([^"]+)"', stripped):
                    normalized = ' + '.join(part.strip() for part in combo.split('+'))
                    if normalized.casefold() == 'super + x':
                        occurrences.append((path, line_no))
        self.assertEqual(occurrences, [
            (CONFIG / 'hypr/material/bindings.lua',
             (CONFIG / 'hypr/material/bindings.lua').read_text().splitlines().index(
                 'hl.bind("SUPER + X", hl.dsp.exec_cmd([[python3 '
                 '"${XDG_CONFIG_HOME:-$HOME/.config}/waybar/popups.py" translator]]))') + 1),
        ])

    def test_let_settings_shortcuts_recognizes_super_x(self):
        with patch.object(kb, 'CONFIG', CONFIG):
            stock = kb.stock_binds()
        bind = stock['super + x']
        self.assertEqual(bind['mods'], ['SUPER'])
        self.assertEqual(bind['key'], 'X')
        self.assertTrue(bind['command'].endswith('waybar/popups.py" translator'))
        self.assertEqual(bind['action'], '')


class TranslatorPanelTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, XDG_STATE_HOME=temp.name, XDG_CONFIG_HOME=temp.name)
        env.start()
        self.addCleanup(env.stop)
        import translator_popup as ui
        if not ui.Gtk.init_check()[0]:
            self.skipTest('No GTK display')
        self.ui = ui
        win = ui.Gtk.OffscreenWindow()
        self.addCleanup(win.destroy)
        box = ui.Gtk.Box(orientation=ui.Gtk.Orientation.VERTICAL)
        win.add(box)
        self.panel = ui.TranslatorPanel(win, box, ui.Gtk.Button(), None)
        win.show_all()
        worker = patch.object(self.panel, '_translation_worker')
        worker.start()
        self.addCleanup(worker.stop)

    def test_swap_before_typing_and_after_detection(self):
        p = self.panel
        p.swap_btn.clicked()
        self.assertEqual((p.source, p.target), ('ru', 'en'))
        p.source_combo.set_active_id('auto')
        p.target_combo.set_active_id('ru')
        p.input_buffer.set_text('Hallo')
        p.translate_now()
        p._finish_translation(p.generation, 'auto', 'google', 'Привет', 'de', None)
        p.swap_btn.clicked()
        self.assertEqual((p.source, p.target), ('ru', 'de'))
        self.assertEqual((p._get_input_text(), p._get_output_text()), ('Привет', 'Hallo'))
        self.assertIsNone(p.debounce_timer)
        self.assertFalse(p.loading)

    def test_manual_edits_and_language_change_invalidate_result(self):
        p = self.panel
        p.auto_translate = False
        p.input_buffer.set_text('Hello')
        self.assertIsNone(p.debounce_timer)
        p.translate_now()
        gen = p.generation
        p.translate_now()
        self.assertEqual(p.generation, gen)
        p._finish_translation(gen, 'auto', 'google', 'Привет', 'en', None)
        self.assertTrue(p.copy_btn.get_sensitive())
        p.input_buffer.insert_at_cursor('!')
        self.assertFalse(p.copy_btn.get_sensitive())
        self.assertEqual(p._get_output_text(), '')
        p.translate_now()
        gen = p.generation
        p.target_combo.set_active_id('de')
        p._finish_translation(gen, 'auto', 'google', 'Привет!', 'en', None)
        self.assertEqual(p._get_output_text(), '')
        self.assertFalse(p.loading)

    def test_debounce_cancelled_by_clear_and_close(self):
        p = self.panel
        p.input_buffer.set_text('Hello')
        self.assertIsNotNone(p.debounce_timer)
        p.clear_btn.clicked()
        self.assertIsNone(p.debounce_timer)
        p.input_buffer.set_text('Hello')
        p.win.destroy()
        self.assertTrue(p.closed)
        self.assertIsNone(p.debounce_timer)


if __name__ == '__main__':
    unittest.main()
