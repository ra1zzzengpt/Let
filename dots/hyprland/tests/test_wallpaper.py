#!/usr/bin/env python3
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import sys

MODULE = Path(__file__).resolve().parents[1]/'config/hypr/material/wallpaper_library.py'
spec = importlib.util.spec_from_file_location('wallpaper_library', MODULE)
lib = importlib.util.module_from_spec(spec); spec.loader.exec_module(lib)

class WallpaperTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name); lib.STATE = self.root/'state'

    def test_folders_favorites_and_unicode_roundtrip(self):
        data = {'folders':[str(self.root/'Обои с пробелами')], 'favorites':['/tmp/пример.jpg'], 'selected':'/tmp/пример.jpg','effect':'theme'}
        lib.save_settings(data)
        self.assertEqual(lib.read_settings(),data)
        self.assertEqual(list(lib.STATE.glob('.settings-*')),[])

    def test_discovery_deduplicates_and_ignores_missing_folders(self):
        (self.root/'photo.jpg').write_bytes(b'fake')
        (self.root/'note.txt').write_text('ignored')
        data = {'folders':[str(self.root),str(self.root),str(self.root/'missing')]}
        paths = lib.discover(data)
        self.assertEqual(paths.count(self.root/'photo.jpg'),1)
        self.assertNotIn(self.root/'note.txt',paths)

    def test_shuffle_and_transition_preferences(self):
        lib.save_settings({'shuffle': [], 'transition': 'unknown'})
        data = lib.read_settings()
        self.assertEqual(data.get('shuffle', 'off'), 'off')
        self.assertEqual(data.get('transition', 'random'), 'random')
        lib.update_preferences(shuffle='30', transition='iris')
        lib.update_preferences(selected='new.png')
        lib.update_preferences(favorites=['favorite.png'])
        data = lib.read_settings()
        self.assertEqual((data['shuffle'], data['transition'], data['selected']), ('30', 'iris', 'new.png'))

    def test_random_skips_current_broken_and_default_and_keeps_saved_turn(self):
        import cairo
        current, broken, good = (self.root/name for name in ('a.png', 'b.png', 'c.png'))
        current.touch()
        broken.write_text('broken')
        cairo.ImageSurface(cairo.FORMAT_RGB24, 3, 5).write_to_png(str(good))
        lib.save_settings({'folders': [str(self.root)], 'selected': str(current), 'shuffle': 'startup',
                           'rotations': {str(good): 90}, 'effect': 'mono', 'transition': 'zoom'})
        with patch.object(lib.random, 'shuffle') as shuffle:
            lib.apply_random('startup')
            shuffle.assert_called_once_with([broken, good])
        data = lib.read_settings()
        self.assertEqual(data['selected'], str(good))
        self.assertEqual((data['effect'], data['transition'], data['shuffle']), ('mono', 'zoom', 'startup'))
        self.assertEqual(lib.load_image(lib.STATE/'source.png').get_width(), 3)
        self.assertEqual(lib.load_image(lib.STATE/'current.png').get_width(), 5)
        # No other valid file: don't fall back to the bundled image or rewrite the current one.
        with patch.object(lib, 'atomic_image') as write:
            lib.apply_random('startup')
            write.assert_not_called()
        self.assertEqual(lib.read_settings(), data)

    def test_shuffle_aborts_on_newer_choice_or_video(self):
        (self.root/'one.png').touch()
        lib.update_preferences(folders=[str(self.root)], shuffle='5', video='video.webm')
        with patch.object(lib, 'discover') as scan:
            lib.apply_random('5')
            scan.assert_not_called()
        lib.set_video()
        with patch.object(lib, 'discover') as scan:
            lib.apply_random('startup')
            scan.assert_not_called()
        for change in ({'selected': 'manual.png'}, {'video': 'video.webm'}, {'shuffle': 'off'}):
            lib.save_settings({'folders': [str(self.root)], 'shuffle': '5'})
            with patch.object(lib, 'load_image', side_effect=lambda _: lib.update_preferences(**change)), \
                    patch.object(lib, '_apply_image') as commit:
                lib.apply_random('5')
                commit.assert_not_called()
        self.assertFalse((lib.STATE/'current.png').exists())

    def test_apply_copies_image_and_keeps_it_after_source_removed(self):
        import shutil
        source = self.root/'source with spaces.png'; shutil.copyfile(lib.DEFAULT,source)
        lib.apply_image(source)
        self.assertEqual(lib.read_settings()['selected'],str(source))
        source.unlink()
        self.assertTrue((lib.STATE/'current.png').read_bytes().startswith(b'\x89PNG'))

    def test_rotation_persists_per_photo_without_modifying_source(self):
        import gi
        gi.require_version('GdkPixbuf', '2.0')
        from gi.repository import GdkPixbuf
        a, b = self.root/'one.png', self.root/'two.png'
        image = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 2, 1)
        image.fill(0xFF0000FF)
        image.new_subpixbuf(1, 0, 1, 1).fill(0x0000FFFF)
        image.savev(str(a), 'png', [], [])
        original = a.read_bytes()
        b.write_bytes(original)

        def check(width, height, first_pixel, name='current.png'):
            saved = lib.load_image(lib.STATE/name)
            self.assertEqual((saved.get_width(), saved.get_height()), (width, height))
            self.assertEqual(saved.get_pixels()[:4], first_pixel)

        red, blue = image.get_pixels()[:4], image.get_pixels()[4:8]
        lib.apply_image(a, 'original', rotation=90)
        check(1, 2, red)
        check(2, 1, red, 'source.png')
        self.assertEqual(a.read_bytes(), original)
        lib.apply_image(b)
        check(2, 1, red)
        lib.apply_image(b, rotation=270)
        check(1, 2, blue)
        lib.apply_image(a)
        check(1, 2, red)
        self.assertEqual(lib.read_settings()['rotations'], {str(a): 90, str(b): 270})
        lib.apply_image(b, rotation=180)
        check(2, 1, blue)
        lib.apply_image(b, rotation=0)
        check(2, 1, red)
        self.assertEqual(lib.read_settings()['rotations'], {str(a): 90})

        lib.apply_image(a)
        a.unlink()
        lib.refresh_effect('mono')
        gray = lib.load_image(lib.STATE/'current.png')
        self.assertEqual(gray.get_height(), 2)
        self.assertEqual(gray.get_pixels()[0], gray.get_pixels()[1])
        lib.refresh_effect('original')
        check(1, 2, red)
        check(2, 1, red, 'source.png')
        (lib.STATE/'source.png').unlink()
        lib.refresh_effect()
        check(1, 2, red)
        check(2, 1, red, 'source.png')

    def test_invalid_rotation_is_not_applied(self):
        lib.save_settings({'rotations': {str(lib.DEFAULT): 45}})
        self.assertNotIn('rotations', lib.read_settings())
        with self.assertRaises(ValueError): lib.apply_image(lib.DEFAULT, rotation=45)
        self.assertFalse((lib.STATE/'current.png').exists())

    def test_video_round_trip_missing_file_stop_and_switch_back(self):
        from unittest.mock import patch, Mock
        clip = self.root/'clip ; test.webm'
        clip.touch()
        with patch.object(lib.shutil, 'which', return_value='/usr/bin/mpvpaper'), \
             patch.object(lib.subprocess, 'run', return_value=Mock(returncode=0, stdout=b'640,480')):
            lib.set_video(clip)
            command = lib.video_command(lib.read_settings()['video'])
            self.assertEqual(command[-2:], ['ALL', str(clip)])
            self.assertIn('no-audio', command[2])
            lib.refresh_effect('mono')
            self.assertEqual(lib.read_settings()['video'], str(clip))
            lib.set_video()
            self.assertNotIn('video', lib.read_settings())
            lib.set_video(clip)
            clip.unlink()
            self.assertIsNone(lib.video_command(str(clip)))
            lib.apply_image(lib.DEFAULT)
            self.assertNotIn('video', lib.read_settings())

    def test_invalid_image_preserves_previous_selection(self):
        lib.apply_image(lib.DEFAULT)
        before = (lib.STATE/'current.png').read_bytes()
        prefs = lib.read_settings()
        bad = self.root/'bad.png'; bad.write_text('not an image')
        with self.assertRaises((ValueError,TypeError)):
            lib.apply_image(bad)
        self.assertEqual(before,(lib.STATE/'current.png').read_bytes())
        self.assertEqual(prefs,lib.read_settings())

    def test_migrate_current_image_and_restore_original(self):
        import gi
        gi.require_version('GdkPixbuf','2.0')
        from gi.repository import GdkPixbuf
        lib.STATE.mkdir()
        original=GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB,True,8,7,3)
        original.fill(0xD0408080)
        original.savev(str(lib.STATE/'current.png'),'png',[],[])
        lib.refresh_effect('mono')
        gray=lib.load_image(lib.STATE/'current.png',7).get_pixels()
        self.assertEqual(gray[0],gray[1]);self.assertEqual(gray[1],gray[2])
        self.assertEqual(gray[3],128)
        lib.refresh_effect('original')
        restored=lib.load_image(lib.STATE/'current.png',7)
        self.assertEqual(restored.get_pixels(),original.get_pixels())
        self.assertEqual(lib.read_settings()['effect'],'original')

    def test_theme_uses_original_and_can_switch_repeatedly(self):
        from unittest.mock import patch
        import gi
        gi.require_version('GdkPixbuf','2.0')
        from gi.repository import GdkPixbuf
        source=self.root/'source.png'
        pixbuf=GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB,False,8,7,3)
        pixbuf.fill(0xB04080FF);pixbuf.savev(str(source),'png',[],[])
        green=('Green','#102010','#203020','#80DD80','#D0FFD0','#aaaaaa')
        blue=('Blue','#101020','#202030','#8080DD','#D0D0FF','#aaaaaa')
        with patch.object(lib,'palette_colors',return_value=green):lib.apply_image(source,'theme')
        first=(lib.STATE/'current.png').read_bytes();untouched=(lib.STATE/'source.png').read_bytes()
        source.unlink()
        with patch.object(lib,'palette_colors',return_value=blue):lib.refresh_effect()
        self.assertNotEqual(first,(lib.STATE/'current.png').read_bytes())
        with patch.object(lib,'palette_colors',return_value=green):lib.refresh_effect()
        self.assertEqual(first,(lib.STATE/'current.png').read_bytes())
        self.assertEqual(untouched,(lib.STATE/'source.png').read_bytes())
        lib.refresh_effect('original')
        restored=lib.load_image(lib.STATE/'current.png',7)
        def pixels(image):
            raw=image.get_pixels();stride=image.get_rowstride();row=image.get_width()*image.get_n_channels()
            return b''.join(raw[y*stride:y*stride+row] for y in range(image.get_height()))
        self.assertEqual(pixels(restored),pixels(pixbuf))

    def test_invalid_effect_does_not_replace_image(self):
        lib.apply_image(lib.DEFAULT,'original')
        before=(lib.STATE/'current.png').read_bytes()
        with self.assertRaises(ValueError):lib.refresh_effect('invalid')
        self.assertEqual(before,(lib.STATE/'current.png').read_bytes())

class RendererTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(sys, 'path', [str(MODULE.parent), *sys.path]):
            import wallpaper
        cls.renderer = wallpaper

    def test_startup_is_once_and_only_on_renderer_start(self):
        dispatch = Mock()
        timer = self.renderer.ShuffleTimer(dispatch)
        timer.sync({'shuffle': 'startup'}, startup=True)
        timer.sync({'shuffle': 'startup'})
        timer.sync({})
        timer.sync({'shuffle': 'startup'})
        dispatch.assert_called_once_with('startup')
        self.assertIsNone(timer.timer)

    def test_only_one_timer_and_video_pauses_it(self):
        dispatch = Mock()
        timer = self.renderer.ShuffleTimer(dispatch)
        with patch.object(self.renderer.GLib, 'timeout_add_seconds', side_effect=[11, 12, 13]) as add, \
                patch.object(self.renderer.GLib, 'source_remove') as remove:
            timer.sync({'shuffle': '5'}, startup=True)
            timer.sync({'shuffle': '5', 'transition': 'zoom'})
            add.assert_called_once_with(300, timer.tick)
            dispatch.assert_not_called()
            self.assertTrue(timer.tick())
            dispatch.assert_called_once_with('5')
            timer.sync({'shuffle': '15'})
            remove.assert_called_once_with(11)
            add.assert_called_with(900, timer.tick)
            timer.sync({'shuffle': '15', 'video': 'clip.webm'})
            remove.assert_called_with(12)
            self.assertIsNone(timer.timer)
            timer.sync({'shuffle': '15'})
            timer.sync({'shuffle': 'off'})
            remove.assert_called_with(13)
            self.assertEqual(add.call_count, 3)

    def test_transitions_render_distinct_frames_and_exact_endpoints(self):
        import cairo
        def surface():
            return cairo.ImageSurface(cairo.FORMAT_ARGB32, 80, 48)
        old, new = surface(), surface()
        cr = cairo.Context(old)
        cr.set_source_rgb(1, 0, 0)
        cr.paint()
        cr = cairo.Context(new)
        cr.set_source_rgb(0, 0, 1)
        cr.paint()
        cr.set_source_rgb(0, 1, 0)
        cr.rectangle(14, 0, 12, 48)
        cr.fill()

        def frame(style, progress):
            out = surface()
            self.renderer.draw_frame(cairo.Context(out), 80, 48, old, new, style, progress)
            return bytes(out.get_data())

        midpoints = set()
        for style in lib.ANIMATIONS:
            self.assertEqual(frame(style, 0), bytes(old.get_data()))
            self.assertEqual(frame(style, 1), bytes(new.get_data()))
            midpoints.add(frame(style, .5))
        self.assertEqual(len(midpoints), len(lib.ANIMATIONS))
        self.assertEqual(frame('off', 0), bytes(new.get_data()))


if __name__ == '__main__': unittest.main()
