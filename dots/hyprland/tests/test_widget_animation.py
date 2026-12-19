#!/usr/bin/env python3
"""Animation lifecycle and transparent rendering without touching desktop state."""
from pathlib import Path
import sys
import time
import types
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/hypr/material'))
import widgets as w

class AnimationTest(unittest.TestCase):
    def app(self):
        app=w.Widgets()
        self.addCleanup(lambda: w.GLib.source_remove(app.animation_timer) if app.animation_timer else None)
        return app

    def test_timer_stops_when_last_live_widget_removed(self):
        app=self.app();items=[{'kind':'sparkles'}]
        view=types.SimpleNamespace(items=items,area=types.SimpleNamespace(queue_draw_area=lambda *args:None),rect=lambda item:(0,0,180,180))
        app.views={'test':view};app.ensure_animation()
        self.assertIsNotNone(app.animation_timer)
        self.assertTrue(app.animate())
        items.clear();app.ensure_animation()
        self.assertIsNone(app.animation_timer)

    def test_bubble_clock_matches_reference_across_scales(self):
        from PIL import Image, ImageChops
        w.font_setup()
        view = object.__new__(w.Surface)
        view.app = types.SimpleNamespace(colors=w.palettes.PALETTES['lavender'])
        _, width, height = w.layouts.SPECS['clock']
        now = w.dt.datetime(2026, 1, 1, 8, 20)

        def silhouette(image):
            # Compare the ink, not the wallpaper, palette, JPEG noise or antialiasing.
            mask = image.convert('L').point(lambda value: 255 if value > 80 else 0)
            return mask.crop(mask.getbbox()).resize((192, 216), Image.Resampling.NEAREST)

        with Image.open(Path(__file__).resolve().parents[3] / 'apps/wear-os/watchfaces/clock.jpg') as reference:
            expected = silhouette(reference)
        for lock in (False, True):
            view.lock = lock
            for scale in (.7, 1, 1.25, 2):
                with self.subTest(lock=lock, scale=scale):
                    size = round(width*scale), round(height*scale)
                    image = w.cairo.ImageSurface(w.cairo.FORMAT_ARGB32, *size)
                    cr = w.cairo.Context(image)
                    cr.scale(scale, scale)
                    with patch.object(w, 'text') as caption:
                        view.draw_clock(cr, width, height, now)
                        self.assertEqual(caption.call_count, int(not lock))
                    pixels = Image.frombytes('RGBA', size, bytes(image.get_data()), 'raw', 'BGRA')
                    x1, y1, x2, y2 = pixels.getbbox()
                    self.assertGreater(min(x1, y1, size[0]-x2, size[1]-y2), 0)
                    diff = ImageChops.difference(silhouette(pixels), expected)
                    self.assertLess(diff.histogram()[255] / (diff.width*diff.height), .08)

    def test_activity_widget_uses_shared_data_and_preserves_transparency(self):
        data = {'enabled': True, 'bars': [0]*23+[3600], 'total': 3600,
                'apps': [('Example App',2400), ('Browser',1200)]}
        view = object.__new__(w.Surface)
        view.app = types.SimpleNamespace(colors=w.palettes.PALETTES['burgundy'],
                                         feeds=types.SimpleNamespace(data={'apps':data}))
        _, width, height = w.layouts.SPECS['app_activity']
        for scale in (.7, 1, 2):
            image = w.cairo.ImageSurface(w.cairo.FORMAT_ARGB32, int(width*scale), int(height*scale))
            cr = w.cairo.Context(image)
            cr.scale(scale, scale)
            view.draw_information(cr,width,height,'app_activity')
            image.flush()
            pixels = bytes(image.get_data())
            self.assertEqual(pixels[:4],bytes(4))
            self.assertTrue(any(pixels[len(pixels)//2:]))

    def test_weather_faces_transparent_and_render_partial_readings(self):
        colors = w.palettes.PALETTES['forest']
        for panel in (True, False):
            for data in ({}, {'temperature': -20, 'city': 'A' * 100, 'hourly': [
                    {'time': '2026-12-18T21:00', 'temperature': 0, 'rain': 25, 'code': 71}]}):
                image = w.cairo.ImageSurface(w.cairo.FORMAT_ARGB32, 300, 240 if panel else 190)
                w.weather_face(w.cairo.Context(image), data, colors, offline=True, panel=panel)
                pixels = bytes(image.get_data())
                self.assertEqual(pixels[:4], bytes(4))
                self.assertTrue(any(pixels[image.get_stride()*100:]))

    def test_weather_retries_after_startup_failure_and_retains_last_reading(self):
        app = self.app()
        reading = {'temperature': 7}
        with patch.object(w.time, 'monotonic', return_value=100):
            app.got_weather(None, True)
            self.assertEqual(app.weather_due, 105)
            app.got_weather(None, True)
            self.assertEqual(app.weather_due, 110)
            app.got_weather(reading, False)
            self.assertEqual(app.weather_due, 700)
            app.got_weather(None, True)
            self.assertEqual(app.weather_due, 105)
            self.assertTrue(app.weather_offline)
            self.assertEqual(app.weather_data, reading)

    def test_metric_interpolation_and_unknown_reading(self):
        app=self.app();app.metric_data={'cpu':{'fraction':.8}}
        app.metric_previous={'cpu':.2};app.metric_transition=100
        with patch.object(w.time,'monotonic',return_value=100):self.assertAlmostEqual(app.metric_fraction('cpu'),.2)
        with patch.object(w.time,'monotonic',return_value=100.4):self.assertTrue(.2<app.metric_fraction('cpu')<.8)
        with patch.object(w.time,'monotonic',return_value=101):self.assertAlmostEqual(app.metric_fraction('cpu'),.8)
        app.metric_data['cpu']['fraction']=None
        self.assertIsNone(app.metric_fraction('cpu'))

    def test_live_shapes_change_without_opaque_background(self):
        view=object.__new__(w.Surface);view.app=types.SimpleNamespace(colors=w.palettes.PALETTES['sage'])
        for kind in w.LIVE_KINDS:
            frames=[]
            for stamp in (10,15):
                image=w.cairo.ImageSurface(w.cairo.FORMAT_ARGB32,180,180)
                with patch.object(w.time,'monotonic',return_value=stamp):view.draw_live(w.cairo.Context(image),180,180,{'kind':kind,'id':'stable'})
                image.flush();frame=bytes(image.get_data());frames.append(frame)
                self.assertEqual(frame[:4],b'\x00'*4)
                self.assertNotEqual(frame,b'\x00'*len(frame))
            self.assertNotEqual(*frames)

    def test_animation_override_round_trips_and_controls_frames(self):
        view=object.__new__(w.Surface);view.app=types.SimpleNamespace(colors=w.palettes.PALETTES['sage'])
        for kind in w.LIVE_KINDS | w.STATIC_KINDS:
            for animated in (False, True):
                item=w.layouts.normalize({'kind':kind,'animated':animated})
                self.assertEqual(w.layouts.normalize(item)['animated'],animated)
                frames=[]
                for stamp in (10,15):
                    image=w.cairo.ImageSurface(w.cairo.FORMAT_ARGB32,180,180)
                    with patch.object(w.time,'monotonic',return_value=stamp):
                        view.draw_live(w.cairo.Context(image),180,180,item)
                    image.flush();frames.append(bytes(image.get_data()))
                self.assertEqual(frames[0] != frames[1],animated,kind)

    def test_command_opens_requested_monitor(self):
        app=self.app();app.monitors={'eDP-1':object(),'DP-1':object()}
        calls=[]
        app.begin_edit=lambda name,lock=False:calls.append(('edit',name,lock))
        app.choose_monitor=lambda lock=False:calls.append(('choose',lock))
        invocation=types.SimpleNamespace(get_arguments=lambda:['widgets.py','edit','cpu','--monitor','eDP-1'])
        self.assertEqual(app.command(None,invocation),0)
        self.assertEqual(calls,[('edit','eDP-1',False)])
        self.assertEqual(app.pending_kind,'cpu')

    def test_command_falls_back_when_monitor_is_missing(self):
        app=self.app();app.monitors={'eDP-1':object()}
        calls=[]
        app.begin_edit=lambda name,lock=False:calls.append(('edit',name,lock))
        app.choose_monitor=lambda lock=False:calls.append(('choose',lock))
        invocation=types.SimpleNamespace(get_arguments=lambda:['widgets.py','lock-edit','date','--monitor','HDMI-A-1'])
        app.command(None,invocation)
        self.assertEqual(calls,[('choose',True)])
        self.assertEqual(app.pending_kind,'date')

    def test_static_shapes_do_not_animate(self):
        app=self.app();app.views={'test':types.SimpleNamespace(items=[{'kind':'diamond'}])}
        app.ensure_animation();self.assertIsNone(app.animation_timer)
        view=object.__new__(w.Surface);view.app=types.SimpleNamespace(colors=w.palettes.PALETTES['forest'])
        for kind in w.STATIC_KINDS:
            frames=[]
            for stamp in (10,15):
                image=w.cairo.ImageSurface(w.cairo.FORMAT_ARGB32,180,180)
                with patch.object(w.time,'monotonic',return_value=stamp):view.draw_live(w.cairo.Context(image),180,180,{'kind':kind,'id':'static'})
                image.flush();frames.append(bytes(image.get_data()))
            self.assertEqual(*frames)
            self.assertNotEqual(frames[0],b'\x00'*len(frames[0]))

if __name__=='__main__':unittest.main()
