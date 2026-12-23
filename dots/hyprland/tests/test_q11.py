import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/hypr/material'))
import settings
from settings import Gtk, Gdk, q11


class Q11Tests(unittest.TestCase):
    def test_ansi_hit_areas(self):
        self.assertEqual([len(q11.KEYS[s]) for s in (-1, 1)], [43, 48])
        for width, height in ((560, 237), (926, 360)):
            for split in (False, True):
                for side, keys in q11.KEYS.items():
                    transform = q11.transform(side, width, height, split)
                    for key, x, y, w in keys:
                        for dx in (.05, w / 2, w - .05):
                            px, py = transform.transform_point(x + dx, y + .5)
                            self.assertTrue(0 < px < width and 0 < py < height)
                            self.assertEqual(q11.key_at(px, py, width, height, split), key)

    def set_up_page(self, connected):
        if not Gtk.init_check()[0]:
            self.skipTest('No GTK display')
        app = settings.Settings()
        app.colors = settings.palettes.PALETTES['mono']
        app.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        win = Gtk.OffscreenWindow()
        self.addCleanup(win.destroy)
        win.set_default_size(850, -1)
        win.add(app.content)
        active = [{'combo': 'SUPER + Q', 'description': 'Close window'},
                  {'combo': 'SUPER + SHIFT + Left', 'description': 'Move left'}]
        with patch.object(q11, 'connected', return_value=connected), \
             patch.object(settings.keybinds, 'active', return_value=active), \
             patch.object(app, 'keybind_custom_card'), patch.object(app, 'keybind_active_card') as listing:
            app.page_keybinds()
            listing.assert_called_once_with(active)
        win.show_all()
        return app.content.get_children()

    def test_other_keyboards_keep_the_original_page(self):
        self.assertEqual(len(self.set_up_page(False)), 2)

    def test_keyboard_and_form_stay_in_sync(self):
        _, card, form = self.set_up_page(True)
        board = next(w for w in card.get_children()[0].get_children() if isinstance(w, q11.Keyboard))

        def click(name):
            for side, keys in q11.KEYS.items():
                transform = q11.transform(side, board.get_allocated_width(), board.get_allocated_height(), board.split)
                for key, x, y, w in keys:
                    if key == name:
                        px, py = transform.transform_point(x + w / 2, y + .5)
                        event = SimpleNamespace(x=px, y=py, button=1, type=Gdk.EventType.BUTTON_PRESS)
                        board.motion(board, event)
                        board.press(board, event)
                        board.highlight(None)
                        return
            self.fail(name)

        self.assertEqual(board.bound, {'q'})
        click('Q')
        self.assertEqual(board.entry.get_text(), 'Q')
        self.assertEqual(board.hint.get_text(), 'Close window')
        click('SHIFT')
        self.assertTrue(board.toggles['SHIFT'].get_active())
        self.assertEqual(board.bound, {'left'})
        board.entry.set_text('Left')
        self.assertEqual(board.hint.get_text(), 'Move left')
        for key in ('M1', 'Fn'):
            click(key)
            self.assertEqual(board.entry.get_text(), 'Left')
        board.toggles['SHIFT'].set_active(False)
        click('SUPER')
        click(q11.DIAL)
        self.assertEqual(board.combo.get_text(), 'XF86AudioMute')
