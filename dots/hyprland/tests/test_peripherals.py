"""Mouse profiles and shortcuts without writing to the live desktop."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')

CONFIG = Path(__file__).resolve().parents[1] / 'config'
sys.path[:0] = [str(CONFIG / 'waybar'), str(CONFIG / 'hypr/material')]
import keybinds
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
