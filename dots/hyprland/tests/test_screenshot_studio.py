import io
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import cairo
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'config/hypr/material'))
import screenshot_studio as studio
from shot_canvas import Canvas, Gesture


def pixels(image):
    out = io.BytesIO()
    image.write_to_png(out)
    return Image.open(out).convert('RGB')


class StudioTests(unittest.TestCase):
    def setUp(self):
        image = cairo.ImageSurface(cairo.FORMAT_RGB24, 160, 80)
        cr = cairo.Context(image)
        cr.set_source_rgb(1, 1, 1)
        cr.rectangle(0, 0, 80, 80); cr.fill()
        self.canvas = Canvas(image)

    def edit(self, tool):
        self.canvas.commit(Gesture(tool, [(119, 70), (40, 10)], (1, 0, 0), 5, 'Тест'))

    def test_blur_and_pixelate_only_selection(self):
        for tool in ('Blur', 'Pixel'):
            self.edit(tool)
            result = pixels(self.canvas.image)
            self.assertEqual(result.getpixel((79, 9)), (255,)*3)
            self.assertEqual(result.getpixel((80, 70)), (0,)*3)
            self.assertTrue(0 < result.getpixel((79, 50))[0] < 255)
            self.canvas.undo()

    def test_crop_history_frame_and_flat_export(self):
        self.edit('Cover'); self.edit('Crop')
        self.assertEqual(self.canvas.size, (79, 60))
        self.assertEqual(pixels(self.canvas.image).getcolors(), [(79*60, (255, 0, 0))])
        self.edit('Frame')
        expected = pixels(self.canvas.image)
        self.assertGreater(expected.width, 79)
        self.canvas.undo(); self.canvas.undo(); self.canvas.redo(); self.canvas.redo()
        self.assertEqual(pixels(self.canvas.image), expected)
        self.canvas.undo(); self.edit('Box')
        self.assertFalse(self.canvas.undone)
        with tempfile.TemporaryDirectory() as folder, patch.object(studio.GLib, 'get_user_special_dir', return_value=folder):
            path = studio.save_png(self.canvas.image)
            self.assertEqual(path.parent, Path(folder)/'Screenshots')
            with Image.open(path) as saved:
                self.assertEqual(saved.convert('RGB'), pixels(self.canvas.image))
        with patch.object(studio.subprocess, 'run') as run:
            studio.copy_png(self.canvas.image)
            self.assertEqual(Image.open(io.BytesIO(run.call_args.kwargs['input'])).convert('RGB'), pixels(self.canvas.image))

    def test_cancel_never_captures_or_copies(self):
        with patch.object(studio.subprocess, 'run', return_value=SimpleNamespace(stdout='', returncode=1)) as run, \
             patch.object(studio.subprocess, 'check_output') as grab:
            self.assertIsNone(studio.capture())
            self.assertEqual(run.call_count, 1)
            grab.assert_not_called()

    def test_region_passed_as_single_argument(self):
        png = io.BytesIO(); self.canvas.image.write_to_png(png)
        with patch.object(studio.subprocess, 'run', return_value=SimpleNamespace(stdout='-80,2 160x80\n', returncode=0)), \
             patch.object(studio.subprocess, 'check_output', return_value=png.getvalue()) as grab:
            self.assertEqual(studio.capture().get_width(), 160)
            self.assertEqual(grab.call_args.args[0], ['grim', '-g', '-80,2 160x80', '-'])

    def test_drawing_and_undo(self):
        before = pixels(self.canvas.image)
        for tool in ('Pen', 'Marker', 'Box', 'Oval', 'Arrow', 'Text'):
            self.edit(tool)
            self.assertNotEqual(pixels(self.canvas.image), before, tool)
            self.canvas.undo()
            self.assertEqual(pixels(self.canvas.image), before)

    @unittest.skipUnless(studio.Gtk.init_check()[0], 'GTK display required')
    def test_editor_uses_native_coordinates(self):
        editor = studio.Studio(self.canvas.image)
        self.addCleanup(editor.destroy)
        x, y, scale = editor.transform()
        self.assertEqual(editor.point(SimpleNamespace(x=x+80*scale, y=y+40*scale)), (80, 40))
        self.assertIsNone(editor.point(SimpleNamespace(x=x-1, y=y)))
        editor.frame_button.clicked()
        self.assertFalse(editor.frame_button.get_sensitive())
        editor.undo.clicked()
        self.assertEqual(editor.canvas.size, (160,80))


if __name__ == '__main__':
    unittest.main()
