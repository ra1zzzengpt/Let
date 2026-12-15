"""Read-only wired status, with synthetic NetworkManager and neighbor cache data."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/waybar'))
import quick_settings as quick
import wifi_status as wifi
from wifi_popup import WifiPanel


ENTRIES = [
    dict(dst='192.0.2.10', lladdr='02:00:00:00:00:aa', state=['REACHABLE']),
    dict(dst='192.0.2.1', lladdr='02:00:00:00:00:01', state=['STALE']),
    dict(dst='2001:db8::10', lladdr='02:00:00:00:00:AA', state=['DELAY']),
]


def sample(wireless=False):
    status = 'bridge0:bridge:connected\nen0:ethernet:connected'
    if wireless:
        status += '\nwlan0:wifi:disconnected'
    with patch.object(wifi, 'run', side_effect=[status, 'IP4.GATEWAY:192.0.2.1', 'connected:full']), \
         patch.object(wifi, 'counters', return_value=(1, 200, 300)), \
         patch.object(wifi, 'link_speed', return_value='1 Gb/s'), \
         patch.object(wifi, 'local_devices', return_value=wifi.neighbors(ENTRIES, {'192.0.2.1'})):
        return wifi.snapshot()


class EthernetTest(unittest.TestCase):
    def test_gateway_first_and_merge_by_mac(self):
        data = sample()
        self.assertTrue(data['wired'])
        self.assertEqual(data['device'], 'en0')
        gateway, host = data['devices']
        self.assertTrue(gateway['gateway'])
        self.assertFalse(gateway['reachable'])
        self.assertTrue(host['reachable'])
        self.assertEqual(host['addresses'], ['192.0.2.10', '2001:db8::10'])

    def test_skip_missing_failed_and_multicast(self):
        entries = [None, {}, dict(ENTRIES[0], state=['FAILED']), dict(ENTRIES[0], state=['INCOMPLETE']),
                   dict(ENTRIES[0], dst='invalid'), dict(ENTRIES[0], lladdr='ff:ff:ff:ff:ff:ff')]
        self.assertEqual(wifi.neighbors(entries, set()), [])

    def test_only_read_selected_interface_and_report_missing_tool(self):
        with patch.object(wifi.subprocess, 'run') as command:
            command.return_value.stdout = '[]'
            self.assertEqual(wifi.local_devices('en0', {}), [])
            self.assertEqual(command.call_args.args[0], ['ip', '-j', 'neigh', 'show', 'dev', 'en0'])
            command.side_effect = FileNotFoundError()
            self.assertIsNone(wifi.local_devices('en0', {}))

    def test_mixed_adapters_show_wifi_without_changing_radios(self):
        status = 'en0:ethernet:connected (externally)\nwlan0:wifi:disconnected'
        with patch.object(wifi, 'run', side_effect=[status, 'disabled', '', 'connected:full']) as run, \
             patch.object(wifi, 'counters', return_value=None), patch.object(wifi, 'local_devices') as cache:
            data = wifi.snapshot(prefer_wifi=True)
            self.assertEqual(run.call_args_list[1].args[0], ['radio', 'wifi'])
            self.assertFalse(data['wired'])
            self.assertEqual(data['ethernet'], 'en0')
            self.assertEqual(data['device'], 'wlan0')
            cache.assert_not_called()

    @unittest.skipUnless(Gtk.init_check()[0], 'GTK display required')
    def test_refresh_and_filter_without_wifi_scan(self):
        window = Gtk.OffscreenWindow()
        self.addCleanup(window.destroy)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        window.add(box)
        with patch.object(WifiPanel, 'work') as work:
            panel = WifiPanel(box)
            window.show_all()
            panel.received(sample(), None)
            self.assertFalse(panel.toolbar.get_visible())
            self.assertEqual(len(panel.networks.get_children()), 2)
            panel.search.set_text('2001:db8')
            panel.render_networks()
            self.assertEqual(len(panel.networks.get_children()), 1)
            self.assertIn('192.0.2.10', panel.networks.get_children()[0].get_tooltip_text())
            work.reset_mock()
            panel.rescan.clicked()
            work.assert_called_once_with()
            panel.received(sample(wireless=True), None)
            self.assertTrue(panel.toolbar.get_visible())
            panel.other_link.clicked()
            self.assertTrue(panel.prefer_wifi)

    @unittest.skipUnless(Gtk.init_check()[0], 'GTK display required')
    def test_ethernet_tile_opens_panel_instead_of_toggling_wifi(self):
        drawer = object.__new__(quick.QuickSettings)
        drawer.app = Mock()
        drawer.channels = []
        tile = drawer.tile('Wi-Fi', 'network-wireless-symbolic', quick.wifi_state)
        self.addCleanup(tile.destroy)
        with patch.object(wifi, 'run', return_value='ethernet:connected:LAN'), \
             patch.object(quick.Channel, 'write') as write:
            drawer.channels[0].show(quick.wifi_state(), False)
            self.assertEqual(tile.title.get_text(), 'Ethernet')
            tile.clicked()
            drawer.app.open_popup.assert_called_once_with('wifi')
            write.assert_not_called()
            drawer.channels[0].show(None, False)
            self.assertEqual(tile.title.get_text(), 'Wi-Fi')
            self.assertFalse(tile.is_sensitive())


if __name__ == '__main__':
    unittest.main()
