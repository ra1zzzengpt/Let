#!/usr/bin/env python3
import importlib.util
from pathlib import Path
import tempfile
import unittest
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

if __name__ == '__main__': unittest.main()
