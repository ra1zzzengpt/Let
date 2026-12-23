"""Mouse profiles and microphone controls without writing to the live desktop."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gtk

CONFIG = Path(__file__).resolve().parents[1] / 'config'
sys.path[:0] = [str(CONFIG / 'waybar'), str(CONFIG / 'hypr/material')]
import audio_mixer as audio
import keybinds
from microphone_popup import MicrophonePanel
import mouse_settings as mouse
import system_settings as system


class Mouse(unittest.TestCase):
    def test_device_selection(self):
        r5 = 'attack-shark-r5-ultra-mouse'
        names = ['usb-pointer', r5+'-consumer-control-1', 'keychron-keychron-q11-mouse',
                 'elan-touchpad', r5, r5, 'ydotoold-virtual-device-1']
        self.assertEqual(mouse.pointers({'mice': [{'name': n} for n in names]}), [r5, 'usb-pointer'])

    def test_profile_reset_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(system, STORE=Path(tmp)/'system.json',
                LUA=Path(tmp)/'system.lua', IDLE=Path(tmp)/'idle'), patch.object(system, '_reload') as reload, \
                patch.object(system, '_restart_idle') as idle:
            system.update_mouse('usb-pointer', {'speed': 26, 'scroll': 130, 'left': True})
            system.update_mouse('second', {'speed': -200, 'acceleration': True})
            self.assertIn('sensitivity = -1', system.LUA.read_text())
            self.assertIn('accel_profile = "adaptive"', system.LUA.read_text())
            system.update_mouse('second', None)
            before = system.LUA.read_text()
            self.assertNotIn('second', before)
            self.assertIn('sensitivity = 0.26, scroll_factor = 1.3', before)
            reload.side_effect = ValueError('rejected')
            with self.assertRaises(ValueError):
                system.update_mouse('usb-pointer', None)
            self.assertEqual(system.LUA.read_text(), before)
            self.assertTrue(system.read()['mice']['usb-pointer']['left'])
            self.assertFalse(system.IDLE.exists())
            idle.assert_not_called()
            with self.assertRaises(ValueError):
                system.update_mouse('bad"name', {})

    def test_plain_clicks_and_scrolling_stay_available(self):
        for key in ('mouse:275', 'mouse:276'):
            self.assertEqual(keybinds.combo(keybinds._prepare([], key, 'true')), key)
        for key in ('mouse:272', 'mouse:273', 'mouse:274', 'mouse_up', 'mouse_down'):
            with self.assertRaises(ValueError):
                keybinds._prepare([], key, 'true')
            self.assertEqual(keybinds._prepare(['SUPER'], key, 'true')['key'], key)


def inputs(name):
    sources = [{'index': 1, 'name': 'g435'}, {'index': 2, 'name': 'desk', 'mute': True,
                'properties': {'device.vendor.id': '0x3142', 'device.product.id': '0xA010'}},
               {'index': 3, 'name': 'speakers.monitor'}, {'index': 4, 'name': 'USB_FIFINE'}]
    streams = [{'index': 7, 'source': 2}, {'index': 8, 'source': 3}]
    return audio.normalize({'default_source_name': name}, sources, streams, capture=True)


class Microphone(unittest.TestCase):
    def test_monitors_and_loopback_streams_excluded(self):
        data = inputs('desk')
        self.assertEqual([o['fifine'] for o in data['outputs']], [False, True, True])
        self.assertEqual([s['index'] for s in data['apps']], [7])
        self.assertIsNone(inputs('speakers.monitor')['default'])

    def test_capture_commands_never_control_playback(self):
        with patch.object(audio, 'input_snapshot', return_value=inputs('desk')), patch.object(audio, 'run') as run:
            with self.assertRaises(ValueError):
                audio.set_input('gone')
            run.assert_not_called()
            audio.set_input('g435')
            audio.set_volume('source', 'desk', 80)
            audio.set_mute('source-output', 7, True)
            self.assertEqual([call.args for call in run.call_args_list], [
                ('set-default-source', 'g435'), ('set-source-volume', 'desk', '80%'),
                ('set-source-output-mute', '7', '1')])

    @unittest.skipUnless(Gtk.init_check()[0], 'GTK display unavailable')
    def test_model_follows_default_mic_without_writes(self):
        win = Gtk.Window()
        self.addCleanup(win.destroy)
        box = Gtk.Box()
        win.add(box)
        with patch('audio_popup.AudioPanel.pump'), patch('audio_popup.AudioPanel.queue') as queue:
            panel = MicrophonePanel(win, box, Gtk.Button(), None)
            panel.render(inputs('g435'))
            self.assertIsNone(panel.stage)
            panel.render(inputs('desk'))
            self.assertTrue(panel.stage.get_visible())
            self.assertEqual(panel.stage.view.feature, 1)
            panel.render(inputs('g435'))
            self.assertFalse(panel.stage.get_visible())
            self.assertEqual(panel.outputs.get_active_id(), 'g435')
            panel.render(inputs('gone'))
            self.assertFalse(panel.mute.get_sensitive())
            queue.assert_not_called()
