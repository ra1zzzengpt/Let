"""G435 shortcut, model controls and mixer integration without a live receiver."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, Gtk

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/waybar'))
import audio_mixer as audio
from headset_popup import HeadsetCard, audio_format
from headset_view import HeadsetView
from wireless_battery import g435_output


def snapshot(default='speakers'):
    sinks = [{'index': 1, 'name': 'speakers'},
             {'index': 2, 'name': 'bluez_output.G435', 'description': 'G435'},
             {'index': 3, 'name': 'renamed', 'sample_specification': 's16le 2ch 48000Hz', 'properties': {
                 'device.vendor.id': '0x046d', 'device.product.id': '0x0ACB'}}]
    return audio.normalize({'default_sink_name': default}, sinks, [])


class Receiver(unittest.TestCase):
    def test_audio_format(self):
        self.assertEqual(audio_format('float32le 2ch 44100Hz'), 'Stereo · 44.1 kHz')
        self.assertEqual(audio_format('s16le 1ch 16000Hz'), 'Mono · 16 kHz')
        for missing in (None, '', 'unknown'):
            self.assertEqual(audio_format(missing), '—')

    def test_select_by_usb_not_title(self):
        data = snapshot()
        self.assertEqual(g435_output(data)['name'], 'renamed')
        data['outputs'].pop()
        self.assertIsNone(g435_output(data))

    def test_ambiguous_outputs_need_manual_selection(self):
        data = snapshot()
        second = {'name': 'other', 'usb_id': audio.usb_id({
            'device.vendor.id': '046d', 'device.product.id': '0adf'})}
        data['outputs'].append(second)
        self.assertIsNone(g435_output(data))
        data['default'] = second
        self.assertIs(g435_output(data), second)


@unittest.skipUnless(Gtk.init_check()[0], 'GTK display unavailable')
class HeadsetControls(unittest.TestCase):
    def test_camera_drag_limits_and_reset(self):
        view = HeadsetView(self.fail)
        self.addCleanup(view.destroy)
        initial = view.yaw, view.pitch, view.zoom
        view.press(None, SimpleNamespace(button=1, type=Gdk.EventType.BUTTON_PRESS, x=10, y=12))
        view.motion(None, SimpleNamespace(x=100, y=1000))
        view.drop(None, None)
        self.assertNotEqual(view.yaw, initial[0])
        self.assertLess(view.pitch, 1.57)
        view.scroll(None, SimpleNamespace(direction=Gdk.ScrollDirection.SMOOTH, delta_y=-100))
        self.assertGreater(view.zoom, 1)
        self.assertLess(view.zoom, 2)
        self.assertTrue(view.key(None, SimpleNamespace(keyval=Gdk.KEY_Home)))
        self.assertEqual((view.yaw, view.pitch, view.zoom), initial)
        self.assertFalse(view.key(None, SimpleNamespace(keyval=Gdk.KEY_Escape)))

    def test_narrow_layout_retains_sound_and_unknown_battery(self):
        window = Gtk.Window()
        self.addCleanup(window.destroy)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        window.add(box)
        monitor = SimpleNamespace(get_geometry=lambda: SimpleNamespace(width=720, height=800))
        with patch.object(HeadsetCard, 'refresh'), patch('audio_popup.AudioPanel.pump'):
            card = HeadsetCard(window, box, Gtk.Button(), monitor)
        pages = next(child for child in box if isinstance(child, Gtk.Stack))
        self.assertTrue(card.preview.is_ancestor(pages.get_child_by_name('device')))
        self.assertTrue(card.master.is_ancestor(pages.get_child_by_name('mixer')))
        card.update_charge((None, 'No recent reading'))
        self.assertIsNone(card.level)
        self.assertEqual(card.charge.get_text(), '—')
        self.assertIn('No recent reading', card.battery.get_tooltip_text())

    def test_quick_switch_respects_move_toggle_and_no_implicit_writes(self):
        window = Gtk.Window()
        self.addCleanup(window.destroy)
        box = Gtk.Box()
        window.add(box)
        with patch.object(HeadsetCard, 'refresh'), patch('audio_popup.AudioPanel.pump'):
            card = HeadsetCard(window, box, Gtk.Button(), None)
        card.show_image()
        self.assertEqual(card.preview.get_visible_child_name(), 'image')
        card.render(snapshot())
        self.assertEqual(card.format.get_text(), 'Stereo · 48 kHz')
        self.assertTrue(card.output_title.get_visible())
        self.assertFalse(card.pending)
        self.assertTrue(card.shortcut.get_visible())
        card.move_apps.set_active(False)
        card.shortcut.clicked()
        with patch.object(audio, 'set_output') as switch:
            card.pending.pop(('output',))()
            switch.assert_called_once_with('renamed', False)
        card.render(snapshot('renamed'))
        self.assertFalse(card.shortcut.get_visible())
        self.assertFalse(card.output_title.get_visible())
        self.assertIn('Default output', card.connection.get_text())
        card.update_charge((0, 'estimate'))
        self.assertEqual(card.charge.get_text(), '0%')
        card.update_charge(None)
        self.assertFalse(card.alive)


if __name__ == '__main__':
    unittest.main()
