"""Synthetic Flash requests and drawer tests. Never use the session clipboard or API."""
import base64
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from PIL import Image

CONFIG = Path(__file__).resolve().parents[1] / 'config'
sys.path.insert(0, str(CONFIG / 'waybar'))
import ai_chat
import ai_history
import translator


def screenshot():
    out = io.BytesIO()
    Image.new('RGBA', (256, 96), 'red').save(out, 'PNG')
    return out.getvalue()


class ChatTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, XDG_STATE_HOME=tmp.name, XDG_CONFIG_HOME=tmp.name)
        env.start()
        self.addCleanup(env.stop)

    def test_flash_native_vision_and_follow_up(self):
        translator.save_api_key('sk-synthetic-test')
        response = {'choices': [{'message': {'content': 'A red rectangle'}}]}
        requests = []

        def fake(request, timeout):
            self.assertGreater(timeout, 0)
            self.assertEqual(request.full_url, translator.DEEPSEEK_ENDPOINT)
            self.assertNotIn('Authorization', request.headers)
            self.assertEqual(request.get_header('Authorization'), 'Bearer sk-synthetic-test')
            self.assertNotIn(b'sk-synthetic-test', request.data)
            requests.append(json.loads(request.data))
            return io.BytesIO(json.dumps(response).encode())

        image, size, rgb = ai_chat.prepare_image(screenshot())
        self.assertEqual(len(rgb), size[0] * size[1] * 3)
        self.assertLessEqual(size[0], 128)
        self.assertTrue(image.startswith('data:image/jpeg;base64,'))
        with Image.open(io.BytesIO(base64.b64decode(image.split(',')[1]))) as decoded:
            self.assertEqual(decoded.size, (256, 96))
        with patch.object(translator._request, 'urlopen', side_effect=fake):
            history = ai_chat.reply([], 'What is this?', image)
            ai_chat.reply(history, 'What colour?', None)
        self.assertEqual(requests[0]['model'], 'deepseek-flash')
        self.assertEqual(requests[0]['messages'], [{'role': 'user', 'content': [
            {'type': 'text', 'text': 'What is this?'},
            {'type': 'image_url', 'image_url': {'url': image}},
        ]}])
        self.assertEqual(requests[1]['messages'], history + [{'role': 'user', 'content': 'What colour?'}])
        self.assertEqual(history[-1], {'role': 'assistant', 'content': 'A red rectangle'})
        self.assertEqual([p.name for p in (self.root / 'homelet').iterdir()], ['translator.token'])

    def test_no_request_without_key_or_valid_message(self):
        with patch.object(translator._request, 'urlopen') as api:
            for text in ('Hi', '   ', 'x' * (ai_chat.MAX_TEXT + 1)):
                with self.assertRaises(translator.TranslationError):
                    ai_chat.reply([], text, None)
            api.assert_not_called()

    def test_file_validation_and_bounded_context(self):
        path = self.root / 'test.png'
        path.write_bytes(screenshot())
        url, *_ = ai_chat.prepare_image(path)
        with self.assertRaises(translator.TranslationError):
            ai_chat.prepare_image(b'invalid image')
        with patch.object(ai_chat, 'MAX_IMAGE_BYTES', 1), self.assertRaises(translator.TranslationError):
            ai_chat.prepare_image(path)
        history = []
        with patch.object(ai_chat, 'deepseek_completion', return_value='OK'):
            for _ in range(10):
                history = ai_chat.reply(history, '', url)
            self.assertEqual(len(history), ai_chat.MAX_CONTEXT_IMAGES * 2)
            for _ in range(20):
                history = ai_chat.reply(history, 'next', None)
            self.assertEqual(len(history), (ai_chat.MAX_TURNS + 1) * 2)
            self.assertEqual(history[0]['role'], 'user')

    def panel(self):
        import ai_popup as ui
        if not ui.Gtk.init_check()[0]:
            self.skipTest('No GTK display')
        self.ui = ui
        win = ui.Gtk.OffscreenWindow()
        self.addCleanup(win.destroy)
        box = ui.Gtk.Box(orientation=ui.Gtk.Orientation.VERTICAL)
        overlay = ui.Gtk.Overlay()
        overlay.add(box)
        win.add(overlay)
        panel = ui.ChatPanel(win, box, ui.Gtk.Button())
        with patch.object(ui.JOBS, 'submit', side_effect=lambda work: work()), \
             patch.object(ui.GLib, 'idle_add', side_effect=lambda cb, *args: cb(*args)):
            win.show_all()
        return panel

    def test_preview_before_send_restore_on_error_and_clear(self):
        panel = self.panel()
        clip, selection = Mock(), Mock()
        target = self.ui.Gdk.Atom.intern('image/png', False)
        clip.request_targets.side_effect = lambda cb: cb(clip, [target], 1, None)
        clip.request_contents.side_effect = lambda atom, cb, arg: cb(clip, selection, arg)
        selection.get_data.return_value = screenshot()
        selection.get_length.return_value = len(selection.get_data.return_value)
        with patch.object(self.ui.Gtk.Clipboard, 'get', return_value=clip), \
             patch.object(self.ui.JOBS, 'submit', side_effect=lambda work: work()), \
             patch.object(self.ui.GLib, 'idle_add', side_effect=lambda cb, *args: cb(*args)), \
             patch.object(ai_chat, 'deepseek_completion', side_effect=[translator.TranslationError('failed'), 'OK']) as api:
            panel.view.emit('paste-clipboard')
            self.assertTrue(panel.attachment.get_visible())
            api.assert_not_called()
            panel.buffer.set_text('question')
            panel.send()
            self.assertFalse(panel.history)
            self.assertTrue(panel.image)
            self.assertEqual(panel.buffer.get_char_count(), 8)
            panel.send()
            self.assertEqual(panel.history[-1]['content'], 'OK')
            self.assertFalse(panel.attachment.get_visible())
            panel.clear()
            self.assertEqual(panel.history, [])

    def test_closed_window_ignores_late_completion_and_blocks_duplicate_sends(self):
        panel = self.panel()
        panel.buffer.set_text('first')
        with patch.object(self.ui.JOBS, 'submit') as submit, \
             patch.object(self.ui.GLib, 'idle_add') as idle, \
             patch.object(ai_chat, 'deepseek_completion', return_value='late'):
            panel.send()
            panel.send()
            submit.assert_called_once()
            panel.win.destroy()
            submit.call_args.args[0]()
            finish, *args = idle.call_args.args
            finish(*args)
            self.assertEqual(panel.history, [])

        reopened = self.panel()
        self.assertEqual(reopened.history[-1]['content'], 'late')

    def test_resize_toggle_and_monitor_bounds(self):
        panel = self.panel()
        panel.monitor = Mock()
        panel.monitor.get_workarea.return_value.width = 1200
        panel.expand_btn.clicked()
        self.assertEqual(panel.win.get_size_request().width, 960)
        panel.expand_btn.clicked()
        self.assertEqual(panel.win.get_size_request().width, 420)
        panel._resize(630)
        self.assertEqual(panel.width, 630)
        panel._resize(2000)
        self.assertEqual(panel.width, 1184)
        panel._resize(50)
        self.assertEqual(panel.width, 420)
        panel.monitor.get_workarea.return_value.width = 380
        panel._resize(900)
        self.assertEqual(panel.width, 364)

    def test_persistent_history_with_images_markdown_and_clear(self):
        translator.save_api_key('sk-synthetic-test')
        url, *_ = ai_chat.prepare_image(screenshot())
        for i in range(ai_chat.MAX_TURNS + 2):
            ai_history.append(str(i), url if i == 5 else None, '**answer**')
        path = ai_history.path()
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(b'sk-synthetic-test', path.read_bytes())
        with patch.object(ai_chat, 'deepseek_completion') as api:
            panel = self.panel()
            self.assertEqual(panel.history[0]['content'], '2')
            self.assertEqual(panel.history[6], ai_chat.user_message('5', url))
            self.assertTrue(panel.earlier.get_visible())
            self.assertIn('answer', [w.get_text() for w in panel.messages.get_children()[-1].get_children()
                                     if isinstance(w, self.ui.Gtk.Label)])
            with patch.object(self.ui.JOBS, 'submit', side_effect=lambda work: work()), \
                 patch.object(self.ui.GLib, 'idle_add', side_effect=lambda cb, *args: cb(*args)):
                panel.earlier.clicked()
                self.assertFalse(panel.earlier.get_visible())
                self.assertEqual(len(panel.messages.get_children()), 2 + 2 * (ai_chat.MAX_TURNS + 2))
                self.assertEqual(panel.history[0]['content'], '2')
                panel.clear()
                self.assertFalse(panel.history)
            api.assert_not_called()
        self.assertFalse(path.exists())
        self.assertTrue(translator.has_api_key())
        self.assertEqual(self.panel().history, [])

    def test_storage_error_does_not_repeat_or_lose_successful_reply(self):
        panel = self.panel()
        panel.buffer.set_text('question')
        with patch.object(self.ui.JOBS, 'submit', side_effect=lambda work: work()), \
             patch.object(self.ui.GLib, 'idle_add', side_effect=lambda cb, *args: cb(*args)), \
             patch.object(ai_history, 'append', side_effect=OSError('private')), \
             patch.object(ai_chat, 'deepseek_completion', return_value='answer') as api:
            panel.send()
            api.assert_called_once()
            self.assertEqual(panel.history[-1]['content'], 'answer')
            self.assertIn('could not be saved', panel.status.get_text())
            self.assertNotIn('private', panel.status.get_text())

    def test_left_anchor_and_existing_right_drawer(self):
        import popups
        position = popups.popup_position
        edge = popups.Layer.Edge
        with patch.object(position, 'resolve_monitor', return_value=None), \
             patch.object(popups.Layer, 'set_anchor') as anchor, \
             patch.object(popups.Layer, 'set_exclusive_zone'), patch.object(popups.Layer, 'set_margin'):
            for left in (True, False):
                win = Mock()
                position.attach_drawer(win, None, left=left)
                anchor.assert_any_call(win, edge.LEFT, left)
                anchor.assert_any_call(win, edge.RIGHT, not left)
                anchor.reset_mock()
        self.assertIn('"SUPER + Z"', (CONFIG / 'hypr/material/bindings.lua').read_text())
        self.assertIn('"^homelet-ai-panel$" }, animation = "slide left"',
                      (CONFIG / 'hypr/config/settings.lua').read_text())


if __name__ == '__main__':
    unittest.main()
