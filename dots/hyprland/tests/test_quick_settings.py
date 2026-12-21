"""Exercise the drawer with isolated GTK widgets and synthetic service data."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/waybar'))
import quick_settings as quick
import system_panel


class QuickSettingsTest(unittest.TestCase):
    @unittest.skipUnless(Gtk.init_check()[0], 'No GTK display')
    @patch.object(system_panel.SystemPanel, 'tick', return_value=True)
    def test_notification_center_groups_search_and_focus(self, tick):
        window = Gtk.OffscreenWindow()
        self.addCleanup(window.destroy)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        window.add(box)
        panel = system_panel.SystemPanel(box, window, None, center=True)
        rows = system_panel.history.normalize(
            [{'id': 3, 'app_name': 'Chat', 'summary': 'Привет'}],
            [{'id': 2, 'app_name': 'Music'}, {'id': 1, 'app_name': 'Chat', 'body': 'News'}])
        panel.received({'paused': False, 'focus': True, 'active_count': 1, 'rows': rows}, '')
        window.show_all()
        self.assertEqual(len(panel.items.get_children()), 2)
        first = panel.items.get_children()[0]
        self.assertEqual(len(first.get_child().get_children()), 2)
        self.assertIn('Focus active', panel.dnd.detail.get_text())
        first.set_expanded(False)
        panel.active_only.set_active(True)
        self.assertFalse(panel.items.get_children()[0].get_expanded())
        self.assertEqual(panel.count.get_text(), '1')
        for query, count in [('привет', '1'), ('News', '0')]:
            panel.search.set_text(query)
            panel.render()
            self.assertEqual(panel.count.get_text(), count)
            self.assertFalse(panel.clear.get_visible())
        panel.active_only.set_active(False)
        self.assertEqual(panel.count.get_text(), '1')
        panel.search.set_text('')
        panel.render()
        self.assertTrue(panel.clear.get_visible())
        self.assertEqual(panel.count.get_text(), '3')

        with patch.object(panel, 'request') as request:
            panel.clear.clicked()
            request.assert_called_once_with('remove', (None, {1, 2, 3}))
            panel.active_only.set_active(True)
            panel.clear.clicked()
            request.assert_called_with('remove', (None, {3}))

    @unittest.skipUnless(Gtk.init_check()[0], 'No GTK display')
    def test_swipe_threshold_direction_and_scroll(self):
        for dx in (-135, 135):
            win = Gtk.OffscreenWindow()
            self.addCleanup(win.destroy)
            win.set_default_size(360, 120)
            dismiss = Mock()
            item = system_panel.SwipeCard(Gtk.Label(label='Test'), dismiss)
            win.add(item)
            win.show_all()
            surface = item.get_window()
            for x, y in [(10, 0), (12, 72), (dx, 2)]:
                dismiss.assert_not_called()
                for kind in (Gdk.EventType.BUTTON_PRESS, Gdk.EventType.MOTION_NOTIFY, Gdk.EventType.BUTTON_RELEASE):
                    event = Gdk.Event.new(kind)
                    event.window = surface
                    event.set_device(surface.get_display().get_default_seat().get_pointer())
                    event.x, event.y = (160, 30) if kind == Gdk.EventType.BUTTON_PRESS else (160+x, 30+y)
                    event.state = Gdk.ModifierType.BUTTON1_MASK
                    if kind != Gdk.EventType.MOTION_NOTIFY:
                        event.button = 1
                    item.drag.handle_event(event)
            dismiss.assert_called_once_with()

    def test_radio_actions_only_run_on_explicit_selection(self):
        with patch.object(quick.wifi, 'run', side_effect=[r'wifi:connected:Lab\:east', 'enabled']), \
             patch.object(quick.wifi, 'radio') as radio:
            on, name, action = quick.wifi_state()
            self.assertTrue(on)
            self.assertEqual(name, 'Lab:east')
            radio.assert_not_called()
            action()
            radio.assert_called_once_with(False)
        with patch.object(quick.bluez, 'call') as call, patch.object(quick.bluez, 'power') as power:
            call.return_value.unpack.return_value = ({'/hci0': {quick.bluez.ADAPTER: {'Powered': False}}},)
            on, _, action = quick.bluetooth_state()
            self.assertFalse(on)
            power.assert_not_called()
            action()
            power.assert_called_once_with('/hci0', True)
        with patch.object(quick.vpn, 'status', return_value={'state': 'connecting'}) as state, \
             patch.object(quick.vpn, 'action') as vpn:
            self.assertIsNone(quick.vpn_state()[2])
            state.return_value = {'state': 'connected', 'details': {'location': {'country': 'Finland'}}}
            on, name, action = quick.vpn_state()
            self.assertEqual((on, name), (True, 'Finland'))
            vpn.assert_not_called()
            action()
            vpn.assert_called_once_with('disconnect')

    def test_missing_devices(self):
        with patch.object(quick.wifi, 'run', return_value='ethernet:disconnected:'):
            self.assertIsNone(quick.wifi_state())
        with patch.object(quick.bluez, 'call') as call:
            call.return_value.unpack.return_value = ({},)
            self.assertIsNone(quick.bluetooth_state())

    def test_latest_value_survives_a_busy_channel_closing(self):
        app, read, show, first, last = (Mock() for _ in range(5))
        channel = quick.Channel(app, read, show)
        workers = []
        with patch.object(quick.threading, 'Thread', side_effect=lambda target, daemon: Mock(start=lambda: workers.append(target))), \
             patch.object(quick.GLib, 'idle_add', side_effect=lambda fn, *args: fn(*args)):
            channel.poll()
            channel.write(first, 'level', True)
            channel.write(last, 'level', True)
            channel.close()
            while workers:
                workers.pop(0)()
        last.assert_called_once_with()
        first.assert_not_called()
        show.assert_not_called()
        read.assert_not_called()
        self.assertEqual(app.hold.call_count, app.release.call_count)

    @unittest.skipUnless(Gtk.init_check()[0], 'No GTK display')
    def test_drawer_refresh_is_silent_and_controls_target_the_displayed_devices(self):
        window = Gtk.OffscreenWindow()
        self.addCleanup(window.destroy)
        window.set_size_request(420, 510)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        window.add(box)
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(quick.media_player, 'state_path', return_value=Path(tmp) / 'test.json'), \
             patch.object(system_panel.SystemPanel, 'tick', return_value=True), \
             patch.object(quick.Channel, 'write') as write, patch.object(quick.audio, 'set_volume') as volume, \
             patch.object(quick.subprocess, 'run') as command:
            panel = system_panel.SystemPanel(box, window, Mock())
            panel.received({'paused': False, 'active_count': 0, 'rows': []}, '')
            window.show_all()
            audio, brightness, media = panel.quick.channels[-3:]
            audio.show({'name': 'mock-sink', 'volume': 45, 'mute': False}, False)
            brightness.show(('mock-display', 65), False)
            media.show({'instance': 'demo', 'title': 'Track', 'status': 'playing'}, False)
            write.assert_not_called()
            command.assert_not_called()
            body = box.get_children()[1].get_child().get_child()
            sliders = [w for row in body.get_children() if isinstance(row, Gtk.Box)
                       for w in row.get_children() if isinstance(w, Gtk.Scale)]
            self.assertEqual([s.get_value() for s in sliders], [45, 65])
            sliders[0].set_value(34)
            write.call_args.args[0]()
            volume.assert_called_once_with('sink', 'mock-sink', 34)
            sliders[1].set_value(78)
            write.call_args.args[0]()
            self.assertEqual(command.call_args.args[0], ['brightnessctl', '-d', 'mock-display', 'set', '78%'])
            brightness.show(None, False)
            self.assertFalse(sliders[1].get_sensitive())
            self.assertTrue(sliders[0].get_sensitive())
            window.destroy()
            self.assertTrue(all(c.closed for c in panel.quick.channels))


if __name__ == '__main__':
    unittest.main()
