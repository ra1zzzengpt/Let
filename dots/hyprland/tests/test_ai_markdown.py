"""Synthetic Markdown and clipboard checks, without calling the API or wl-copy."""
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/waybar'))
import ai_markdown as md
import message_input


class MarkdownTest(unittest.TestCase):
    def test_blocks_and_inlines(self):
        doc = md.parse('# Заголовок\n\n> **bold _nested_** ~~old~~ `a < b`\n\n'
                       '3. first\n4. second\n   - [x] done\n\n---\n\n'
                       '| A | B |\n|---|---|\n| one | two |')
        self.assertEqual([node.tag for node in doc], ['h1', 'blockquote', 'ol', 'hr', 'table'])
        self.assertEqual(md._inline(doc.find('blockquote/p')),
                         '<b>bold <i>nested</i></b> <s>old</s> <tt>a &lt; b</tt>')
        self.assertEqual(doc.find('ol').get('start'), '3')
        self.assertIsNotNone(doc.find('ol/li/ul/li/input').get('checked'))
        self.assertEqual([cell.text for cell in doc.iter('td')], ['one', 'two'])

    def test_only_safe_links_become_markup(self):
        source = ('<b>literal</b> [file](file:///tmp/file) [js](javascript:alert) '
                  '![alt](https://example.org/never-load) [link](https://example.org/?x=1&y=2)')
        markup = md._inline(md.parse(source).find('p'))
        self.assertIn('&lt;b&gt;literal&lt;/b&gt;', markup)
        self.assertNotIn('file:', markup)
        self.assertNotIn('javascript:', markup)
        self.assertNotIn('never-load', markup)
        self.assertIn('alt', markup)
        self.assertIn('href="https://example.org/?x=1&amp;y=2"', markup)
        self.assertEqual(markup.count('<a '), 1)

    def test_long_fences_tildes_and_unclosed_blocks(self):
        doc = md.parse('````md\n```\n**not bold**\n```\n````\n\n~~~sh\necho ok\n~~~\n\n```\nlast')
        self.assertEqual([code.text for code in doc.iter('code')],
                         ['```\n**not bold**\n```\n', 'echo ok\n', 'last\n'])

    def test_plain_text_fallback_for_missing_parser_or_excessive_tree(self):
        with patch.object(md.c, 'CDLL', side_effect=OSError):
            self.assertIsNone(md.parse('**raw**'))
        self.assertIsNone(md.parse('a' * 128001))
        self.assertIsNone(md.parse('- item\n' * 500))

    def test_clipboard_command_uses_stdin_only(self):
        with patch.object(subprocess, 'run', return_value=Mock(returncode=0)) as run:
            self.assertTrue(message_input.copy_text('secret — синтетика'))
        args, kwargs = run.call_args
        self.assertEqual(args[0], ['wl-copy', '--type', 'text/plain;charset=utf-8'])
        self.assertEqual(kwargs['input'], 'secret — синтетика'.encode())
        self.assertGreater(kwargs['timeout'], 0)

    def test_copy_buttons_keep_original_markdown_and_separate_code(self):
        from ai_popup import ChatPanel
        Gtk = md.Gtk
        if not Gtk.init_check()[0]:
            self.skipTest('No GTK display')
        window = Gtk.OffscreenWindow()
        self.addCleanup(window.destroy)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        window.add(box)
        panel = ChatPanel(window, box, Gtk.Button())
        source = ('**Build**\n\n```makefile\nrun:\n\techo "a & b"  \n```\n\n'
                  '```python\nif x < 2:\n    print("Привет")\n```')
        bubble = panel._message('DeepSeek Flash', source, document=md.parse(source))

        def descendants(widget):
            yield widget
            if isinstance(widget, Gtk.Container):
                for child in widget.get_children():
                    yield from descendants(child)

        buttons = [item for item in descendants(bubble) if isinstance(item, Gtk.Button)]
        self.assertEqual([b.get_label() for b in buttons], ['Copy', 'Copy code', 'Copy code'])
        with patch.object(message_input, 'copy_text', return_value=True) as copy, \
             patch('ai_popup.threading.Thread', side_effect=lambda target, daemon: Mock(start=target)), \
             patch('ai_popup.GLib.idle_add', side_effect=lambda cb, *args: cb(*args)), \
             patch('ai_popup.GLib.timeout_add'):
            for button in buttons:
                button.clicked()
                self.assertEqual(button.get_label(), 'Copied')
        self.assertEqual([call.args[0] for call in copy.call_args_list], [
            source, 'run:\n\techo "a & b"  ', 'if x < 2:\n    print("Привет")',
        ])
        views = [item for item in descendants(bubble) if isinstance(item, Gtk.TextView)]
        self.assertEqual(len(views), 2)
        self.assertTrue(all(not view.get_editable() for view in views))
        if hasattr(views[1].get_buffer(), 'get_language'):
            self.assertEqual(views[1].get_buffer().get_language().get_id(), 'python3')


if __name__ == '__main__':
    unittest.main()
