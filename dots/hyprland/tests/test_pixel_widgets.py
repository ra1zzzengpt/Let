"""Render real gallery/desktop faces at supported scale limits, without a window."""
from pathlib import Path
import sys
import types
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'config/hypr/material'))
import widgets as w


class PixelFaces(unittest.TestCase):
    def render(self, kind, feeds=None, metrics=None):
        view = object.__new__(w.Surface)
        view.app = types.SimpleNamespace(colors=w.palettes.PALETTES['lavender'],
            feeds=types.SimpleNamespace(data=feeds or {}), metric_data=metrics or {},
            metric_fraction=lambda key: (metrics or {}).get(key, {}).get('fraction'))
        _, width, height = w.layouts.SPECS[kind]
        frames = []
        for scale in (.7, 2):
            image = w.cairo.ImageSurface(w.cairo.FORMAT_ARGB32, int(width*scale)+20, int(height*scale)+20)
            cr = w.cairo.Context(image)
            cr.translate(10, 10)
            cr.scale(scale, scale)
            view.draw_item(cr, width, height, {'kind': kind})
            image.flush()
            pixels = bytes(image.get_data())
            self.assertTrue(any(pixels))
            self.assertEqual(pixels[:4], bytes(4))
            self.assertEqual(pixels[-4:], bytes(4))
            frames.append(pixels)
        return frames

    def test_analog_clock_follows_minute(self):
        from unittest.mock import patch
        import datetime
        t = datetime.datetime(2026, 12, 17, 11, 59)
        with patch.object(w.dt, 'datetime') as clock:
            clock.now.return_value = t
            before = self.render('analog_clock')
            clock.now.return_value = t + datetime.timedelta(minutes=1)
            self.assertNotEqual(before, self.render('analog_clock'))

    def test_gpu_thermometer(self):
        sample = {'value':'65°', 'detail':'card0 · edge', 'fraction':.65}
        self.assertNotEqual(self.render('gpu_temperature'), self.render('gpu_temperature', metrics={'gpu_temperature':sample}))

    def test_music_selection_and_cover(self):
        import widget_music as music
        output = 'paused-app|Paused|Paused title|Artist|0|0|;player|Playing|Title|Artist|123000000|246000000|;'
        row = music.track(output.replace('|', chr(31)).replace(';', chr(30)))
        self.assertEqual(row['title'], 'Title')
        self.assertEqual(row['position'], 123)
        self.assertIsNone(music.cover('https://example.com/image.png'))
        row['cover'] = music.cover((w.HERE/'petal.png').as_uri())
        self.assertIsNotNone(row['cover'])
        self.assertNotEqual(self.render('music_player'), self.render('music_player', {'music':row}))

    def test_uptime(self):
        self.assertEqual(w.FAMILIES['system_uptime'], 'uptime')
        self.assertNotEqual(self.render('system_uptime'), self.render('system_uptime', {'uptime':{'seconds':90061}}))

    def test_network_graph(self):
        self.assertEqual(w.FAMILIES['network_graph'], 'network')
        sample = {'rx': 2048, 'tx': 600, 'history': {'rx':[0,None,2048], 'tx':[123,200,600]}}
        self.assertNotEqual(self.render('network_graph'), self.render('network_graph', {'network':sample}))


if __name__ == '__main__': unittest.main()
