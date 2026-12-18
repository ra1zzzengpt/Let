"""Offline Ethernet map tests with synthetic NetworkManager and TCP_INFO samples."""
from pathlib import Path
from ipaddress import ip_address
from types import SimpleNamespace
import cairo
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
import network_flows as flows


def sample(wireless=False, prefer_wifi=None):
    status = 'bridge0:bridge:connected\nen0:ethernet:connected'
    if wireless:
        status += '\nwlan0:wifi:connected'
    with patch.object(wifi, 'default_device', return_value='en0'), \
         patch.object(wifi, 'run', side_effect=[status, 'IP4.ADDRESS[1]:192.0.2.1/24'] if not prefer_wifi
                      else [status, 'disabled', '', 'connected:full']), \
         patch.object(wifi, 'counters', return_value=(1, 200, 300)):
        return wifi.snapshot(prefer_wifi)


class EthernetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.countries = flows.Countries()

    def reader(self):
        with patch.object(flows, 'Countries', return_value=self.countries), \
             patch.object(flows, 'origin', return_value=(10, 52, 'Weather location')):
            return flows.Traffic()

    def test_offline_range_boundaries(self):
        for addr, country in [('1.0.0.255','AU'), ('1.0.1.0','CN'), ('8.8.8.8','US'), ('::','ZZ')]:
            self.assertEqual(self.countries.lookup(ip_address(addr)), country)
        self.assertNotEqual(self.countries.lookup(ip_address('2606:4700:4700::1111')), 'ZZ')

    def test_only_ethernet_public_peers_and_directional_deltas(self):
        reader = self.reader()
        data = sample()
        local = flows.addresses(data['info'])
        self.assertEqual(local, {ip_address('192.0.2.1')})
        text = """0 0 192.0.2.1:1234 8.8.8.8:443 cubic bytes_sent:20 bytes_received:99
0 0 [::ffff:192.0.2.1]:2323 [::ffff:8.8.8.8]:443 cubic bytes_sent:3
0 0 192.0.2.2:111 1.0.0.1:443 cubic bytes_sent:4
0 0 192.0.2.1:222 10.1.1.1:123 cubic bytes_received:99
0 0 192.0.2.1:22 224.1.1.1:111 cubic
malformed"""
        with patch.object(flows.subprocess, 'run') as command, patch.object(wifi, 'counters', return_value=None):
            command.return_value.stdout = text
            first = reader.sample('en0', local)
            self.assertEqual(first['routes'], [('US',2,False,False)])
            self.assertEqual(command.call_args.args[0], ['ss','-HtnOi','state','established'])
            command.return_value.stdout = text.replace('received:99', 'received:200')
            self.assertEqual(reader.sample('en0', local)['routes'], [('US',2,True,False)])
            command.return_value.stdout = text.replace('sent:3', 'sent:8')
            self.assertEqual(reader.sample('en0', local)['routes'], [('US',2,True,True)])
            self.assertEqual(reader.sample('en1', local)['routes'], [('US',2,False,False)])
        self.assertNotIn('8.8.8.8', str(first))

    def test_ipv6_and_illustrations_are_not_reported_as_real(self):
        reader = self.reader()
        rows = flows.sockets('0 0 [2001:db8::1]:101 [2606:4700:4700::1111]:443 cubic bytes_received:88',
                             {ip_address('2001:db8::1')})
        self.assertEqual(reader.aggregate(rows, None, 1)['connections'], 1)
        with patch.object(flows.subprocess, 'run', side_effect=FileNotFoundError), \
             patch.object(wifi, 'counters', side_effect=[(1,0,0), (2,120,0), (3,120,0)]):
            local = flows.addresses({'IP4.ADDRESS[1]':'192.0.2.1/24'})
            self.assertFalse(reader.sample('en0',local)['demo'])
            demo = reader.sample('en0',local)
            self.assertTrue(demo['demo'])
            self.assertEqual(demo['connections'], 0)
            self.assertTrue(all(down and not up for _,_,down,up in demo['routes']))
            self.assertFalse(reader.sample('en0',local)['routes'])

    def test_tunnel_endpoints_only_for_default_ethernet(self):
        with patch.object(wifi, 'default_device', return_value='en0'), patch.object(flows.subprocess, 'run') as command:
            command.return_value.stdout = '''[
                {"linkinfo":{"info_kind":"wireguard"}, "addr_info":[{"scope":"global","local":"10.5.0.2"}]},
                {"linkinfo":{"info_kind":"bridge"}, "addr_info":[{"scope":"global","local":"10.2.0.5"}]}]
            '''
            self.assertFalse(flows.tunnel_addresses('en1'))
            command.assert_not_called()
            tunnel = flows.tunnel_addresses('en0')
            self.assertEqual(tunnel, {ip_address('10.5.0.2')})
            rows = flows.sockets('0 0 10.5.0.2:111 8.8.8.8:443 cubic bytes_sent:33', tunnel)
            result = self.reader().aggregate(rows, None, 1, tunnel)
            self.assertTrue(result['vpn'])
            self.assertFalse(result['demo'])
            self.assertEqual(result['connections'], 1)

    def test_default_route_prefers_active_wifi_over_other_wired_link(self):
        status = 'en0:ethernet:connected\nwlan0:wifi:connected'
        with patch.object(wifi, 'run', side_effect=[status, 'disabled', '', 'connected:full']), \
             patch.object(wifi.subprocess, 'run') as route, patch.object(wifi, 'counters', return_value=None):
            route.return_value.stdout = '[{"dev":"en0","metric":900},{"dev":"wlan0","metric":5}]'
            data = wifi.snapshot()
            self.assertFalse(data['wired'])
            self.assertEqual(data['ethernet'], 'en0')
            self.assertEqual(data['device'], 'wlan0')

    @unittest.skipUnless(Gtk.init_check()[0], 'GTK display required')
    def test_larp_uses_land_and_returns_to_latest_sample(self):
        import network_map
        reader = self.reader()
        chart = network_map.NetworkMap(None)
        self.addCleanup(chart.destroy)
        data = reader.aggregate([], None, 1)
        chart.update(reader, data)
        self.assertFalse(chart.larp.get_active())
        chart.larp.clicked()
        before = set(chart.simulated)
        data.update(routes=[('US', 1, True, False)], connections=1, countries=1, vpn=True)
        chart.update(reader, data)
        self.assertEqual(len(chart.routes), 36)
        self.assertEqual(len(before.intersection(chart.simulated)), 32)
        self.assertIn('LARP', chart.mode.get_text())
        self.assertNotIn('VPN', chart.mode.get_text())
        dots = reader.atlas['dots']
        for code in chart.inland:
            _, lon, lat = reader.atlas['countries'][code]
            x, y = network_map.point(lon, lat, len(dots[0]), len(dots))
            self.assertEqual(dots[int(y)][int(x)], '#')
        chart.larp.clicked()
        self.assertEqual(chart.routes, data['routes'])
        self.assertIn('VPN', chart.mode.get_text())
        self.assertFalse(chart.demo)

    @unittest.skipUnless(Gtk.init_check()[0], 'GTK display required')
    def test_map_only_on_wired_and_stop_animation_on_switch(self):
        window = Gtk.OffscreenWindow()
        self.addCleanup(window.destroy)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        window.add(box)
        reader = self.reader()
        with patch.object(WifiPanel, 'work'):
            panel = WifiPanel(box, SimpleNamespace(width=1280, height=800))
            window.show_all()
            result = reader.aggregate([], (40,70), 1)
            panel.received(sample(), None, traffic=reader, result=result)
            self.assertFalse(panel.wireless.get_visible())
            self.assertFalse(panel.toolbar.get_visible())
            chart = panel.map
            chart.motion = True
            chart.update(reader, result)
            self.assertIsNotNone(chart.timer)
            self.assertIn('simulated', chart.mode.get_text())
            surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 800, 360)
            area = SimpleNamespace(get_allocated_width=lambda:800, get_allocated_height=lambda:360)
            chart.draw_map(area, cairo.Context(surface))
            self.assertEqual(len(chart.targets), 5)
            panel.received(sample(True), None, traffic=reader, result=result)
            self.assertTrue(panel.toolbar.get_visible())
            panel.other_link.clicked()
            self.assertTrue(panel.prefer_wifi)
            panel.received(sample(True, True), None)
            self.assertTrue(panel.wireless.get_visible())
            self.assertIsNone(chart.timer)
            self.assertIsNone(panel.map)
            self.assertIsNone(panel.traffic)
            window.destroy()
            self.assertFalse(panel.received(sample(), None, traffic=reader, result=result))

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
