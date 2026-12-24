"""Popup placement without opening windows or moving the user's pointer."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch, Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/waybar'))
import popup_position as p


class PositionTest(unittest.TestCase):
    def test_center_and_edges(self):
        self.assertEqual(p.left_margin(600,400,1920),400)
        self.assertEqual(p.left_margin(10,400,1920),8)
        self.assertEqual(p.left_margin(1910,400,1920),1512)
        self.assertEqual(p.left_margin(100,400,300),8)

    def test_scaled_monitor_with_negative_origin(self):
        monitors=[dict(name='DP-1',x=-1920,y=0,width=3840,height=2160,scale=2)]
        with patch.object(p.subprocess,'check_output',side_effect=[json.dumps({'x':-1000,'y':20}),json.dumps(monitors)]):
            origin=p.capture()
        self.assertEqual(origin['name'],'DP-1')
        self.assertEqual(origin['width'],1920)
        self.assertEqual(origin['x'],920)

    def test_rotated_monitor(self):
        monitors=[dict(name='DP-2',x=0,y=0,width=1920,height=1080,scale=1,transform=1)]
        with patch.object(p.subprocess,'check_output',side_effect=[json.dumps({'x':1000,'y':1500}),json.dumps(monitors)]):
            self.assertEqual(p.capture()['width'],1080)

    def test_unavailable_compositor(self):
        with patch.object(p.subprocess,'check_output',side_effect=subprocess.TimeoutExpired('hyprctl',1)):
            self.assertIsNone(p.capture())
        self.assertIn('--anchor=top',p.fuzzel_args(None))

    def test_connection_menus_use_clicked_output(self):
        with patch.object(p, 'bar_position', return_value='top'):
            args=p.fuzzel_args({'name':'DP-1','x':1900,'width':1920})
            self.assertIn('--output=DP-1',args)
            self.assertIn('--x-margin=1452',args)
            self.assertIn('--anchor=top-left',args)
        with patch.object(p, 'bar_position', return_value='bottom'):
            args=p.fuzzel_args({'name':'DP-1','x':960,'width':1920})
            self.assertIn('--anchor=bottom-left',args)
        with patch.object(p, 'bar_position', return_value='right'):
            args=p.fuzzel_args({'name':'DP-1','x':1900,'y':400,'width':1920,'height':1080})
            self.assertIn('--anchor=top-right',args)
            self.assertIn('--x-margin=8',args)
        with patch.object(p, 'bar_position', return_value='left'):
            args=p.fuzzel_args(None)
            self.assertIn('--anchor=left',args)

    def test_three_outputs_mixed_scale_and_rotation(self):
        monitors = [
            dict(name='DP-1', x=-2560, y=0, width=3840, height=2160, scale=1.5),
            dict(name='DP-2', x=0, y=0, width=2560, height=1440, scale=1, focused=True),
            dict(name='HDMI-A-1', x=2560, y=-300, width=1920, height=1080,
                 scale=1, transform=1),
        ]
        for cursor, expected in [((-2000, 100), 'DP-1'), ((100, 100), 'DP-2'),
                                 ((3000, 1500), 'HDMI-A-1'), ((-100, -500), 'DP-2')]:
            with self.subTest(cursor=cursor), patch.object(p.subprocess, 'check_output',
                    side_effect=[json.dumps(dict(zip(('x', 'y'), cursor))), json.dumps(monitors)]):
                self.assertEqual(p.capture()['name'], expected)

    def test_connector_wins_over_different_gdk_coordinates(self):
        monitors = [object(), object(), object()]
        display = Mock()
        display.get_n_monitors.return_value = 3
        display.get_monitor.side_effect = monitors.__getitem__
        screen = Mock()
        screen.get_monitor_plug_name.side_effect = ['DP-2', 'HDMI-A-1', 'DP-1'].__getitem__
        origin = dict(name='DP-1', global_x=-2000, global_y=100)
        self.assertIs(p.resolve_monitor(origin, display, screen), monitors[2])
        display.get_monitor_at_point.assert_not_called()
        # Disconnect/reconnect may reorder indices, but the connector stays stable.
        screen.get_monitor_plug_name.side_effect = ['DP-1', 'DP-2', 'HDMI-A-1'].__getitem__
        self.assertIs(p.resolve_monitor(origin, display, screen), monitors[0])

    def test_no_monitors_and_missing_origin(self):
        display, screen = Mock(), Mock()
        display.get_n_monitors.return_value = 0
        self.assertIsNone(p.resolve_monitor(None, display, screen))
        display.get_n_monitors.return_value = 1
        display.get_primary_monitor.return_value = None
        self.assertIs(p.resolve_monitor(None, display, screen), display.get_monitor(0))

    def test_toggle_only_on_same_monitor_and_hotplug_cleanup(self):
        import gi
        gi.require_version('Gdk', '3.0')
        gi.require_version('GtkLayerShell', '0.1')
        from gi.repository import Gdk, GtkLayerShell as Layer
        window, monitor, other, display = Mock(), Mock(), Mock(), Mock()
        with patch.object(Layer, 'get_monitor', return_value=monitor):
            self.assertTrue(p.toggle_here(window, monitor))
            self.assertFalse(p.toggle_here(window, other))
            self.assertFalse(p.toggle_here(None, monitor))
        with patch.object(Gdk.Display, 'get_default', return_value=display), \
                patch.object(Layer, 'set_monitor') as set_monitor:
            p.bind_monitor(window, monitor)
        set_monitor.assert_called_once_with(window, monitor)
        removed = display.connect.call_args.args[1]
        removed(display, other)
        window.destroy.assert_not_called()
        removed(display, monitor)
        window.destroy.assert_called_once()
        window.connect.call_args.args[1](window)
        display.disconnect.assert_called_once_with(display.connect.return_value)


if __name__=='__main__':unittest.main()
