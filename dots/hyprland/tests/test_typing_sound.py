#!/usr/bin/env python3
"""Unit tests for tactile typing sound synthesis, key classification and wiring."""
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import wave

import gi
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk

HYPR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HYPR / 'config/waybar'))
import typing_sound


class TypingSoundTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cache = self.root / 'cache'
        self.state = self.root / 'state/homelet/system.json'
        self.state.parent.mkdir(parents=True)
        patch_state = patch.object(typing_sound, 'state_path', return_value=self.state)
        patch_state.start()
        self.addCleanup(patch_state.stop)
        typing_sound._STATE_CACHE = (None, None, {})
        typing_sound._LAST_PLAYED = 0.0
        typing_sound._KEY_INDEX = 0

    def test_synthesizes_valid_wav_samples_with_silent_tail_and_reuses_cache(self):
        paths = typing_sound.ensure_samples(self.cache)
        expected = {'key-0', 'key-1', 'key-2', 'key-3', 'space', 'delete', 'enter', 'button'}
        self.assertEqual(set(paths), expected)
        for name, path in paths.items():
            with wave.open(str(path), 'rb') as wav:
                self.assertEqual(wav.getnchannels(), 1, name)
                self.assertEqual(wav.getsampwidth(), 2, name)
                self.assertEqual(wav.getframerate(), typing_sound.SAMPLE_RATE, name)
                frames = wav.readframes(wav.getnframes())
            samples = struct.unpack(f'<{len(frames) // 2}h', frames)
            self.assertTrue(any(samples[:400]), name)
            self.assertEqual(set(samples[-typing_sound.TAIL_FRAMES:]), {0}, name)
        mtime = paths['key-0'].stat().st_mtime_ns
        typing_sound.ensure_samples(self.cache)
        self.assertEqual(paths['key-0'].stat().st_mtime_ns, mtime)

    def test_classifies_typing_editing_and_navigation_keys(self):
        self.assertEqual(typing_sound.classify_key(Gdk.KEY_a), 'key')
        self.assertEqual(typing_sound.classify_key(Gdk.KEY_Cyrillic_a), 'key')
        self.assertEqual(typing_sound.classify_key(Gdk.KEY_KP_5), 'key')
        self.assertEqual(typing_sound.classify_key(Gdk.KEY_space), 'space')
        self.assertEqual(typing_sound.classify_key(Gdk.KEY_KP_Space), 'space')
        self.assertEqual(typing_sound.classify_key(Gdk.KEY_BackSpace), 'delete')
        self.assertEqual(typing_sound.classify_key(Gdk.KEY_Delete), 'delete')
        self.assertEqual(typing_sound.classify_key(Gdk.KEY_KP_Delete), 'delete')
        self.assertEqual(typing_sound.classify_key(Gdk.KEY_Return), 'enter')
        self.assertEqual(typing_sound.classify_key(Gdk.KEY_KP_Enter), 'enter')
        for keyval in (Gdk.KEY_Escape, Gdk.KEY_Tab, Gdk.KEY_Up, Gdk.KEY_Down, Gdk.KEY_Shift_L, Gdk.KEY_F5):
            self.assertIsNone(typing_sound.classify_key(keyval))
        self.assertIsNone(typing_sound.classify_key(Gdk.KEY_f, Gdk.ModifierType.CONTROL_MASK))
        self.assertIsNone(typing_sound.classify_key(Gdk.KEY_c, Gdk.ModifierType.MOD1_MASK))

    def test_respects_setting_toggle_and_rate_limit(self):
        self.state.write_text(json.dumps({'typing_sound': False}))
        self.assertFalse(typing_sound.enabled())
        with patch.object(typing_sound.subprocess, 'run') as run:
            self.assertFalse(typing_sound.play('key', directory=self.cache))
            run.assert_not_called()

        self.state.write_text(json.dumps({'typing_sound': True}))
        self.assertTrue(typing_sound.enabled())
        started = []

        class ImmediateThread:
            def __init__(self, target=None, daemon=False):
                self._target = target
            def start(self):
                started.append(True)
                self._target()

        with patch.object(typing_sound.shutil, 'which', side_effect=lambda name: '/usr/bin/pw-play' if name == 'pw-play' else None), \
             patch.object(typing_sound.time, 'monotonic', side_effect=[10.0, 10.005, 10.050]), \
             patch.object(typing_sound.threading, 'Thread', ImmediateThread), \
             patch.object(typing_sound.subprocess, 'run') as run:
            self.assertTrue(typing_sound.play('key', directory=self.cache))
            self.assertFalse(typing_sound.play('key', directory=self.cache))
            self.assertTrue(typing_sound.play('key', directory=self.cache))
        self.assertEqual(len(started), 2)
        self.assertEqual(run.call_count, 2)
        first_cmd = run.call_args_list[0].args[0]
        second_cmd = run.call_args_list[1].args[0]
        self.assertEqual(first_cmd[0], 'pw-play')
        self.assertIn('--latency=15ms', first_cmd)
        self.assertNotEqual(first_cmd[-1], second_cmd[-1])

    def test_falls_back_to_paplay_and_handles_missing_players(self):
        with patch.object(typing_sound.shutil, 'which', side_effect=lambda name: '/usr/bin/paplay' if name == 'paplay' else None):
            cmd = typing_sound.player_command('/tmp/test.wav')
        self.assertEqual(cmd[0], 'paplay')
        with patch.object(typing_sound.shutil, 'which', return_value=None):
            self.assertIsNone(typing_sound.player_command('/tmp/test.wav'))
            self.assertFalse(typing_sound.play('enter', directory=self.cache))

    def test_independent_levels_and_mute_apply_in_an_open_window(self):
        self.assertEqual(typing_sound.volume(), 55)
        self.state.write_text(json.dumps({'typing_volume': 20, 'button_volume': 75}))
        self.assertEqual(typing_sound.volume('delete'), 20)
        self.assertEqual(typing_sound.volume('button'), 75)
        with patch.object(typing_sound.shutil, 'which', return_value='pw-play'):
            self.assertIn('--volume=0.20', typing_sound.player_command('key.wav', typing_sound.volume()))
        with patch.object(typing_sound.shutil, 'which', side_effect=lambda name: name == 'paplay'):
            self.assertIn('--volume=49152', typing_sound.player_command('click.wav', typing_sound.volume('button')))
        self.state.write_text(json.dumps({'typing_volume': 0, 'button_sound': False}))
        with patch.object(typing_sound, 'player_command') as command:
            self.assertFalse(typing_sound.play('key'))
            self.assertFalse(typing_sound.play('button'))
            command.assert_not_called()
        self.state.write_text(json.dumps({'typing_volume': 'oops', 'button_volume': 210}))
        self.assertEqual(typing_sound.volume('space'), 55)
        self.assertEqual(typing_sound.volume('button'), 100)

    def test_dynamic_buttons_click_once_and_background_updates_are_silent(self):
        gi.require_version('Gtk', '3.0')
        from gi.repository import Gtk
        if not Gtk.init_check()[0]:
            self.skipTest('No GTK display')
        window = Gtk.OffscreenWindow()
        self.addCleanup(window.destroy)
        typing_sound.attach_window(window)
        typing_sound.attach_window(window)
        box = Gtk.Box()
        window.add(box)
        button, toggle = Gtk.Button(), Gtk.ToggleButton()
        for widget in (button, toggle):
            box.add(widget)
        with patch.object(typing_sound, 'play') as play:
            window.show_all()
            toggle.set_active(True)
            button.set_sensitive(False)
            button.clicked()
            play.assert_not_called()
            button.set_sensitive(True)
            button.clicked()
            play.assert_called_once_with('button')

    def test_readonly_or_insensitive_entry_never_plays(self):
        event = Mock(keyval=Gdk.KEY_a, state=0)
        readonly = Mock()
        readonly.get_sensitive.return_value = True
        readonly.get_editable.return_value = False
        insensitive = Mock()
        insensitive.get_sensitive.return_value = False
        insensitive.get_editable.return_value = True
        with patch.object(typing_sound, 'play') as play:
            self.assertFalse(typing_sound._on_key_press(readonly, event))
            self.assertFalse(typing_sound._on_key_press(insensitive, event))
            play.assert_not_called()

    def test_button_samples_and_private_import(self):
        default = typing_sound.playback_path('button', self.cache)
        for name, path in typing_sound.BUTTON_SAMPLES.items():
            self.state.write_text(json.dumps({'button_sample': name}))
            self.assertEqual(typing_sound.playback_path('button'), path)
            self.assertEqual(path.read_bytes()[:4], b'RIFF')
            self.assertNotEqual(typing_sound.playback_path('key-0'), path)
        self.state.write_text(json.dumps({'button_sample': 'custom'}))
        self.assertEqual(typing_sound.playback_path('button', self.cache), default)
        source = self.root / 'a click.wav'
        with wave.open(str(source), 'wb') as wav:
            wav.setparams((1, 2, 8000, 0, 'NONE', 'not compressed'))
            wav.writeframes(b'\x00\x10' * 16000)
        typing_sound.import_button_sound(source)
        source.unlink()
        selected = typing_sound.playback_path('button')
        self.assertEqual(selected.parent, self.state.parent)
        self.assertEqual(selected.stat().st_mode & 0o777, 0o600)
        with wave.open(str(selected)) as wav:
            self.assertEqual(wav.getnframes(), 8000)
        data = selected.read_bytes()
        source.write_bytes(b'not audio')
        with patch.object(typing_sound.shutil, 'which', return_value=None), self.assertRaises(ValueError):
            typing_sound.import_button_sound(source)
        self.assertEqual(selected.read_bytes(), data)

    def test_wave_pulses_on_all_edges_without_painting_the_label(self):
        import cairo
        gi.require_version('Gtk', '3.0')
        import button_wave
        self.assertLessEqual(button_wave.DURATION_US, 200_000)
        frames = set()
        for progress in (0, 0.1, 0.3, 0.55, 0.8, 1):
            image = cairo.ImageSurface(cairo.FORMAT_ARGB32, 180, 56)
            button_wave.draw(cairo.Context(image), 180, 56, 18, progress, (1, 1, 1))
            image.flush()
            data = bytes(image.get_data())
            self.assertEqual(any(data), 0 < progress < 1)
            if 0 < progress < 1:
                for x, y, w, h in [(75, 0, 30, 8), (75, 48, 30, 8), (0, 19, 8, 18), (172, 19, 8, 18)]:
                    self.assertTrue(any(any(data[(row*180+x)*4:(row*180+x+w)*4])
                                        for row in range(y, y+h)))
            for y in range(10, 46):
                self.assertFalse(any(data[(y*180+14)*4:(y*180+166)*4]))
            frames.add(data)
        self.assertEqual(len(frames), 5)

    def test_wave_extends_outside_the_frame_and_cleans_up_on_unmap(self):
        import cairo
        gi.require_version('Gtk', '3.0')
        from gi.repository import Gtk
        import button_wave
        if not Gtk.init_check()[0]:
            self.skipTest('No GTK display')
        window = Gtk.OffscreenWindow()
        self.addCleanup(window.destroy)
        window.set_default_size(260, 130)
        scroll = Gtk.ScrolledWindow()
        window.add(scroll)
        button = Gtk.Button(label='Sample')
        button.set_size_request(160, 48)
        button.set_halign(Gtk.Align.CENTER)
        button.set_valign(Gtk.Align.CENTER)
        css = Gtk.CssProvider()
        css.load_from_data(b'@define-color primary red; button { border-radius: 12px; background: black; }')
        button.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        box = Gtk.Box()
        scroll.add(box)
        box.pack_start(button, True, True, 0)
        window.show_all()
        window.check_resize()
        if not button.get_settings().get_property('gtk-enable-animations'):
            self.skipTest('GTK animations disabled')

        def snapshot():
            image = cairo.ImageSurface(cairo.FORMAT_ARGB32, 260, 130)
            window.draw(cairo.Context(image))
            image.flush()
            return bytes(image.get_data())

        before = snapshot()
        x, y = button.translate_coordinates(window, 0, 0)
        w, h = button.get_allocated_width(), button.get_allocated_height()
        with patch.object(button_wave.GLib, 'get_monotonic_time', return_value=0) as now:
            button_wave.start(button)
            now.return_value = int(button_wave.DURATION_US * 0.18)
            peak = snapshot()
        for row in (y - 2, y + h + 1):
            edge = slice((row*260+x+12)*4, (row*260+x+w-12)*4)
            self.assertNotEqual(before[edge], peak[edge])
        for row in range(y + 1, y + h - 1):
            inside = slice((row*260+x+12)*4, (row*260+x+w-12)*4)
            self.assertEqual(before[inside], peak[inside])
        button.hide()
        self.assertIsNone(button._wave_draw)

    def test_wave_starts_on_press_independent_of_sound_and_obeys_motion(self):
        gi.require_version('Gtk', '3.0')
        from gi.repository import Gtk
        if not Gtk.init_check()[0]:
            self.skipTest('No GTK display')
        window = Gtk.OffscreenWindow()
        self.addCleanup(window.destroy)
        button = Gtk.Button(label='Sample')
        button.connect('button-press-event', lambda *_: True)
        window.add(button)
        typing_sound.attach_window(window)
        window.show_all()
        event = Gdk.Event.new(Gdk.EventType.BUTTON_PRESS)
        event.button.button = 1
        event.button.window = button.get_window()
        event.button.device = window.get_display().get_default_seat().get_pointer()
        with patch('button_wave.start') as start, patch.object(typing_sound, 'play') as play:
            self.state.write_text(json.dumps({'button_sound': False}))
            button.emit('button-press-event', event)
            start.assert_called_once_with(button)
            self.state.write_text(json.dumps({'animations': False}))
            button.emit('button-press-event', event)
            self.assertEqual(start.call_count, 1)
            play.assert_not_called()

    def test_windows_and_update_manifest_wire_typing_sound(self):
        for rel in (
            'config/waybar/popups.py',
            'config/hypr/material/launcher.py',
            'config/hypr/material/wallpaper_picker.py',
            'config/hypr/material/settings.py',
            'config/hypr/material/widgets.py',
        ):
            self.assertIn('typing_sound.attach_window', (HYPR / rel).read_text(), rel)
        manifest = json.loads((HYPR / 'material-update.json').read_text())
        for path in ('typing_sound.py', 'button_wave.py', 'quick_settings.py', 'SERPANTINUM-LICENSE.md',
                     'SERPANTINUM-SOURCES.txt', *(p.name for p in typing_sound.BUTTON_SAMPLES.values())):
            self.assertIn('waybar/' + path, manifest)
        self.assertIsNone(manifest['waybar/typing_sound.py'])


if __name__ == '__main__':
    unittest.main()
