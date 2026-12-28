"""Run with GTK 3 on an isolated Broadway display. No ADB or desktop session needed."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import cairo

APPS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APPS / name) for name in ('pixel-updater', 'pixel-watch-updater')]
import pixel_updater as phone
import pixel_watch_updater as watch
from gi.repository import Gtk
from pixel_studio import DeviceStudio, draw_dial, popup


@unittest.skipUnless(Gtk.init_check()[0], 'GTK display unavailable')
class StudioTests(unittest.TestCase):
    def test_overlay_centers_without_anchors_and_guards_busy_work(self):
        win = Gtk.Window()
        self.addCleanup(win.destroy)
        monitor = Mock()
        monitor.get_geometry.return_value = Mock(width=960, height=610)
        with patch.object(popup, 'Layer') as layer, \
                patch.object(popup.popup_position, 'capture', return_value=None), \
                patch.object(popup.popup_position, 'resolve_monitor', return_value=monitor):
            panel = popup.UpdaterPopup(win, Gtk.Box(), 1080, 666)
            layer.set_namespace.assert_called_once_with(win, 'minimal-popup')
            layer.set_exclusive_zone.assert_called_once_with(win, -1)
            layer.set_layer.assert_called_once_with(win, layer.Layer.OVERLAY)
            layer.set_anchor.assert_not_called()
            self.assertEqual(tuple(panel.frame.get_size_request()), (920, 570))
            closed = Mock()
            win.connect('destroy', closed)
            panel.activate_again(True)
            closed.assert_not_called()
            dialog = Mock()
            dialog.run.return_value = Gtk.ResponseType.CANCEL
            self.assertIsNone(panel.choose(dialog))
            layer.set_monitor.assert_called_with(dialog, monitor)
            dialog.destroy.assert_called_once()
            panel.activate_again(False)
            closed.assert_called_once()

    def test_device_states(self):
        for module, app_class in ((phone, phone.PixelUpdaterApp), (watch, watch.PixelWatchUpdaterApp)):
            with self.subTest(app=app_class.__name__), tempfile.TemporaryDirectory() as state, \
                    patch.dict(os.environ, XDG_STATE_HOME=state):
                app = app_class()
                app._load_css()
                stage = app._build_left_studio()
                initial = [value.get_text() for _, value in stage.fields]
                self.assertEqual(len(initial), 3)
                self.assertEqual(stage.charge.get_text(), '—')
                stage.finish_buttons['Theme'].clicked()
                self.assertEqual(stage.view.finish, 4.)
                if module is watch:
                    self.assertEqual(module.load_ui_state()['finish'], 'Theme')
                details = module.adb.DeviceDetails('test', model='Google Pixel Test', android_version='16',
                                                  sdk_int='36', security_patch='2026-03-01', device_codename='demo',
                                                  battery_level=0, charging=True)
                stage.update_device(details)
                self.assertEqual(stage.title.get_text(), 'Pixel Test')
                self.assertEqual(stage.charge.get_text(), '0%')
                self.assertEqual([v.get_text() for _, v in stage.fields], ['16 · API 36', '2026-03-01', 'demo'])
                details.battery_level = 81
                stage.update_device(details)
                self.assertEqual(stage.level, 81)
                stage.update_device(None)
                self.assertIsNone(stage.level)
                self.assertEqual(stage.charge.get_text(), '—')
                self.assertEqual([v.get_text() for _, v in stage.fields], initial)
                self.assertEqual(stage.title.get_text(), stage.model)
                stage._show_fallback()
                self.assertFalse(stage.poses.get_sensitive())
                self.assertFalse(stage.finishes.get_sensitive())
                stage.destroy()

    def test_static_rendering(self):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 340, 300)
        cr = cairo.Context(surface)
        for level in (None, 0, 50, 100):
            draw_dial(cr, 340, 300, (.8, .9, .7), level)
        for name in ('pixel10pro.png', 'pixelwatch4.png'):
            image = Gtk.DrawingArea()
            cr.save()
            DeviceStudio._draw_preview(image, cr, Path(__file__).with_name(name))
            cr.restore()
            self.assertEqual(image._preview.get_width(), 512)


if __name__ == '__main__':
    unittest.main()
