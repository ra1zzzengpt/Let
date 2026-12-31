"""Offline map checks. The GTK test runs under a private Broadway display."""
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT/'config'
sys.path.insert(0, str(CONFIG/'waybar'))
sys.path.insert(0, str(CONFIG/'hypr/material'))
import keybinds
import map_data as maps
import palettes


class MapTest(unittest.TestCase):
    def test_stock_shortcut_and_updater(self):
        with patch.object(keybinds, 'CONFIG', CONFIG):
            action = keybinds.stock_binds()['super + m']
        self.assertEqual(action['command'], 'python3 "${XDG_CONFIG_HOME:-$HOME/.config}/waybar/popups.py" map')
        manifest = json.loads((ROOT/'material-update.json').read_text())
        for name in ('waybar/map_popup.py', 'waybar/map_data.py'):
            self.assertIsNone(manifest[name])

    def test_zoom_stays_under_cursor_and_pan_wraps(self):
        v = maps.View()
        v.width, v.height = 980, 520
        before = v.point(57, 123)
        v.scale(4, 57, 123)
        for a, b in zip(before, v.point(57, 123)):
            self.assertAlmostEqual(a, b)
        v.pan(3*v.size, 2*v.size)
        self.assertEqual(v.y, 0)
        v.scale(50, 490, 260)
        self.assertEqual(v.zoom, maps.MAX_ZOOM)
        v.scale(-50, 490, 260)
        tiles = list(v.tiles())
        self.assertTrue(tiles)
        for (z, col, row), x, y in tiles:
            self.assertTrue(0 <= col < 1 << z and 0 <= row < 1 << z)
            self.assertTrue(-256 < x < v.width and -256 < y < v.height)

    def test_projection_and_date_line(self):
        for lat, lon in ((0, 0), (55.75, 37.6), (-80, -179)):
            a, b = maps.unproject(*maps.project(lat, lon))
            self.assertAlmostEqual(a, lat)
            self.assertAlmostEqual(b, lon)
        v = maps.View()
        v.width, v.height = 800, 360
        v.fit([maps.project(50, 179.9), maps.project(50, -179.9)])
        self.assertGreater(v.zoom, 9)
        self.assertAlmostEqual(abs(maps.unproject(v.x, v.y)[1]), 180)

    def test_coordinates_and_search(self):
        self.assertEqual(maps.coordinates('55.75, 37.62').point, maps.project(55.75, 37.62))
        self.assertIsNone(maps.coordinates('Москва, Арбат 10'))
        for query in ('100,0', '50 182'):
            with self.assertRaises(ValueError):
                maps.coordinates(query)
        rows = [None, dict(lat='nan', lon='1', display_name='bad'),
                dict(lat='55.75', lon='37.62', display_name='Москва', boundingbox=['55', '56', '37', '38'])]
        with patch.object(maps, 'service', return_value=rows) as api:
            hits = maps.search('Москва & район')
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0].bounds[0], maps.project(55, 37))
            self.assertEqual(parse_qs(urlsplit(api.call_args.args[1]).query)['q'], ['Москва & район'])
            api.return_value = dict(display_name='Nearest road', lat=12, lon=34)
            self.assertEqual(maps.address(hits[0]).point, hits[0].point)

    def test_route_coordinate_order_and_validation(self):
        start, end = maps.coordinates('52, 13'), maps.coordinates('53, 14')
        route = dict(distance=300, duration=120, geometry=dict(coordinates=[[13, 52], [14, 53]]))
        with patch.object(maps, 'service', return_value={'routes': [route]}) as api:
            self.assertEqual(maps.drive(start, end).points, [start.point, end.point])
            self.assertIn('13.000000,52.000000;14.000000,53.000000', api.call_args.args[1])
            route['duration'] = 'inf'
            with self.assertRaises(ValueError):
                maps.drive(start, end)

    def test_lookup_rate_limit(self):
        with patch.object(maps, '_last', {}), patch.object(maps, 'request', return_value=b'[]') as get:
            maps.search('Paris')
            with self.assertRaises(maps.RateLimited):
                maps.address(maps.coordinates('1, 2'))
            self.assertEqual(get.call_count, 1)

    def test_tile_cache_palette_and_stale_fallback(self):
        png = io.BytesIO()
        Image.new('RGB', (256, 256), 'white').save(png, 'PNG')
        with tempfile.TemporaryDirectory() as tmp, patch.object(maps, 'CACHE', Path(tmp)), \
                patch.object(maps, 'request', return_value=png.getvalue()) as get:
            key = (3, 5, 6)
            themed, original = maps.tile_pixels(key, palettes.PALETTES['forest'])
            self.assertNotEqual(themed, original)
            self.assertEqual(maps.tile(key).tobytes(), original)
            get.assert_called_once_with('https://tile.openstreetmap.org/3/5/6.png', 512_000)
            get.side_effect = TimeoutError
            with patch.object(maps.time, 'time', return_value=time.time()+9*86400):
                self.assertEqual(maps.tile(key).tobytes(), original)
            self.assertEqual(get.call_count, 2)
        with self.assertRaises(ValueError):
            tiny = io.BytesIO()
            Image.new('RGB', (1, 1)).save(tiny, 'PNG')
            maps.decode(tiny.getvalue())

    @unittest.skipUnless(os.getenv('GDK_BACKEND') == 'broadway', 'needs isolated GTK Broadway')
    def test_dashboard(self):
        import popups
        from map_popup import Gtk, Gdk, MapPanel

        def pump():
            until = time.monotonic()+.2
            while time.monotonic() < until:
                while Gtk.events_pending():
                    Gtk.main_iteration()
                time.sleep(.005)

        css = Gtk.CssProvider()
        css.load_from_data(popups.CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        win = Gtk.Window()
        win.set_resizable(False)
        self.addCleanup(win.destroy)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_border_width(20)
        win.add(box)
        monitor = SimpleNamespace(get_geometry=lambda: SimpleNamespace(width=640, height=480))
        with patch.object(maps, 'tile', return_value=Image.new('RGB', (256, 256))), \
                patch.object(maps, 'service', return_value=[]) as api, patch.object(palettes, 'selected', return_value='mono'):
            panel = MapPanel(win, box, Gtk.Button(label='×'), monitor)
            win.show_all()
            pump()
            c = panel.canvas
            self.assertTrue(c.images)
            panel.entry.set_text('Berlin')
            pump()
            api.assert_not_called()
            panel.matches([maps.Place('Berlin', 52, 13), maps.Place('Berlin, USA', 40, -74)])
            pump()
            self.assertGreater(c.view.height, 180)
            self.assertLessEqual(win.get_size().width, 640)
            panel.start()
            panel.entry.set_text('53, 14')
            panel.entry.emit('activate')
            self.assertTrue(panel.drive.get_sensitive())
            panel.show_route(maps.Route([c.start.point, c.pin.point], 140000, 5400))
            pump()
            self.assertIn('1 h 30 min', panel.info.get_text())
            panel.clear()
            event = SimpleNamespace(x=100, y=100, button=1, type=Gdk.EventType.BUTTON_PRESS)
            c.press(c, event)
            c.release(c, event)
            self.assertTrue(panel.address.get_visible())
            panel.entry.set_text('London')
            api.return_value = [dict(lat='51', lon='0', display_name='London')]
            panel.search()
            panel.clear()
            pump()
            self.assertIsNone(c.pin)
            win.destroy()
            self.assertTrue(c.closed)


if __name__ == '__main__':
    unittest.main()
