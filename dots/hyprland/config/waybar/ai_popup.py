"""Resizable DeepSeek Flash drawer with private local conversation history."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3
import threading

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango

import ai_chat
import ai_history
import ai_markdown
from dashboard_ui import button, label, pack, styled
import message_input
import translator


# Closing and reopening can overlap a request. Queue the new panel's restore
# after that request commits, and never let a late write resurrect a cleared chat.
JOBS = ThreadPoolExecutor(max_workers=1, thread_name_prefix='ai-chat')
COMPACT_WIDTH = 420
WIDE_WIDTH = 960


def pixbuf(size, rgb):
    width, height = size
    return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(rgb), GdkPixbuf.Colorspace.RGB,
                                           False, 8, width, height, width * 3)


def wrapped(parent, text, style):
    item = label(parent, text, style)
    item.set_line_wrap(True)
    item.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    item.set_max_width_chars(40)
    return item


class ChatPanel:
    def __init__(self, win, box, close, monitor=None):
        self.win = win
        self.monitor = monitor
        self.width = COMPACT_WIDTH
        self.loaded = False
        self.before = None
        self.closed = self.busy = self.copying = False
        self.generation = 0
        self.chooser = None
        self.history = []
        self.image = self.thumbnail = None
        styled(box, 'ai-chat')
        header = pack(box, Gtk.Box(spacing=6))
        title = pack(header, Gtk.Box(orientation=Gtk.Orientation.VERTICAL), True)
        label(title, 'AI Chat', 'popup-heading')
        label(title, 'DeepSeek Flash', 'ai-author')
        self.expand_btn = styled(button(header, '↔', self.toggle_width), 'ai-expand')
        self._resize(COMPACT_WIDTH)
        if isinstance(box.get_parent(), Gtk.Overlay):
            self._resize_grip(box.get_parent())
        self.clear_btn = button(header, 'Clear', self.clear)
        self.clear_btn.set_tooltip_text('Delete this conversation and its saved images')
        button(header, 'Settings', self.settings).set_tooltip_text('Set the shared DeepSeek API key')
        pack(header, close)

        scroll = pack(box, Gtk.ScrolledWindow(), True)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.messages = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        scroll.add(self.messages)
        self.earlier = button(self.messages, 'Load earlier messages', self.restore)
        self.earlier.show_all()
        self.earlier.set_no_show_all(True)
        self.earlier.hide()
        self.scroll = scroll.get_vadjustment()
        self.messages.connect('size-allocate', self._scroll_end)
        self.follow = None
        self.welcome = pack(self.messages, styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                                                          spacing=8), 'ai-message'))
        label(self.welcome, 'Ask a question', 'popup-heading')
        wrapped(self.welcome, 'Type a message, paste a screenshot with Ctrl+V or attach an image.', 'ai-body')
        wrapped(self.welcome, 'Messages and images are sent to DeepSeek when you press Send. '
                'A local copy is saved until you press Clear.', 'muted')

        self.status = wrapped(box, '', 'ai-status')
        self.composer = pack(box, styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8), 'ai-composer'))
        self.attachment = pack(self.composer, Gtk.Box(spacing=6))
        self.preview = pack(self.attachment, Gtk.Image(), True)
        button(self.attachment, 'Remove', self.remove_image)
        self.attachment.show_all()
        self.attachment.set_no_show_all(True)
        self.attachment.hide()
        editor = pack(self.composer, Gtk.ScrolledWindow())
        editor.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        editor.set_min_content_height(72)
        self.view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False)
        self.view.get_accessible().set_name('Message DeepSeek')
        self.buffer = self.view.get_buffer()
        editor.add(self.view)
        self.view.connect('key-press-event', self._key)
        self.view.connect('paste-clipboard', self.paste)
        actions = pack(self.composer, Gtk.Box(spacing=6))
        button(actions, 'File', self.choose_file).set_tooltip_text('Attach an image file')
        button(actions, 'Paste image', self.paste).set_tooltip_text('Paste a clipboard image (Ctrl+V)')
        self.spinner = pack(actions, Gtk.Spinner(), True)
        self.send_btn = styled(button(actions, 'Send', self.send), 'ai-send')
        self.send_btn.set_tooltip_text('Enter to send · Shift+Enter for a new line')
        self.buffer.connect('changed', self._sync)
        win.connect('destroy', self.close)
        win.connect('map', self._mapped)
        self._sync()
        self._hint()

    def _mapped(self, *_):
        # The file chooser temporarily unmaps the window, not the conversation.
        if not self.loaded:
            self.loaded = True
            self.restore()
        self.view.grab_focus()

    def _resize(self, width):
        available = self.monitor.get_workarea().width if self.monitor else 1280
        limit = max(240, available - 16)
        self.width = min(limit, max(COMPACT_WIDTH, round(width)))
        self.win.set_size_request(self.width, -1)
        wide = self.width > COMPACT_WIDTH
        self.expand_btn.set_label('⇤' if wide else '↔')
        action = 'Restore compact width' if wide else 'Expand chat'
        self.expand_btn.set_tooltip_text(action + ' · Drag the right edge to resize')
        self.expand_btn.get_accessible().set_name(action)
        self.expand_btn.set_sensitive(limit > COMPACT_WIDTH)

    def toggle_width(self):
        self._resize(COMPACT_WIDTH if self.width > COMPACT_WIDTH else WIDE_WIDTH)

    def _resize_grip(self, overlay):
        grip = Gtk.EventBox()
        grip.set_halign(Gtk.Align.END)
        grip.set_size_request(14, -1)
        grip.set_tooltip_text('Drag to resize the chat')
        bar = styled(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), 'ai-grip')
        bar.set_halign(Gtk.Align.CENTER)
        bar.set_valign(Gtk.Align.CENTER)
        grip.add(bar)
        overlay.add_overlay(grip)
        grip.connect('realize', lambda w: w.get_window().set_cursor(
            Gdk.Cursor.new_from_name(w.get_display(), 'ew-resize')))
        # Measure in the fixed overlay's coordinates, not the moving handle's.
        self.drag = Gtk.GestureDrag.new(overlay)
        self.drag.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        self.drag.set_button(1)

        def drag_begin(gesture, x, _y):
            if x < overlay.get_allocated_width() - grip.get_allocated_width():
                gesture.set_state(Gtk.EventSequenceState.DENIED)
                return
            gesture.set_state(Gtk.EventSequenceState.CLAIMED)
            self.drag_origin = self.width

        def drag_update(gesture, dx, _dy):
            if gesture.is_recognized():
                self._resize(self.drag_origin + dx)

        self.drag.connect('drag-begin', drag_begin)
        self.drag.connect('drag-update', drag_update)

    def restore(self):
        if self.closed or self.busy:
            return
        before = self.before

        def read():
            try:
                rows, cursor = ai_history.page(before)
                context, turns = [], []
                for question, jpeg, answer in rows:
                    image = ai_chat.preview(jpeg) if jpeg else None
                    turns.append((question, image, answer, ai_markdown.parse(answer)))
                    if before is None:
                        url = ai_chat.image_url(jpeg) if jpeg else None
                        context.extend((ai_chat.user_message(question, url),
                                        {'role': 'assistant', 'content': answer}))
                return turns, cursor, context
            except (OSError, sqlite3.Error, ValueError):
                raise translator.TranslationError('Could not read the saved chat.') from None

        def done(result, error):
            if error:
                return
            turns, self.before, context = result
            if before is None:
                self.history = context
            self.earlier.set_visible(self.before is not None)
            # Keep the header button and welcome as the first two children.
            for i, (question, image, answer, document) in enumerate(turns):
                user = self._message('You', question, pixbuf(*image) if image else None)
                reply = self._message('DeepSeek Flash', answer, document=document)
                if before is not None:
                    self.messages.reorder_child(user, 2 + i * 2)
                    self.messages.reorder_child(reply, 3 + i * 2)
            if before is not None and turns:
                self.follow = self.messages.get_children()[2]

        self._run('Loading chat…', read, done)

    def _hint(self):
        self.status.set_text('Enter to send  ·  Shift+Enter for a new line')

    def _sync(self, *_):
        length = self.buffer.get_char_count()
        self.send_btn.set_sensitive(not self.busy and length <= ai_chat.MAX_TEXT and
                                    (length > 0 or self.image is not None))
        self.clear_btn.set_sensitive(not self.busy)
        self.earlier.set_sensitive(not self.busy)
        if length > ai_chat.MAX_TEXT:
            self.status.set_text(f'Message too long. Maximum: {ai_chat.MAX_TEXT:,} characters.')
        elif self.status.get_text().startswith('Message too long.'):
            self._hint()

    def _key(self, _view, event):
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_ISO_Enter):
            if not event.state & Gdk.ModifierType.SHIFT_MASK:
                self.send()
                return True
        return False

    def _scroll_end(self, *_):
        # Keep the start of long replies visible instead of jumping to the last line.
        if self.follow is not None:
            self.scroll.set_value(self.follow.get_allocation().y)
            self.follow = None

    def _copy_button(self, parent, title, text):
        item = styled(button(parent, title, lambda: self._copy(item, title, text)), 'ai-copy')
        item.set_tooltip_text('Copy the original Markdown' if title == 'Copy' else 'Copy only this code block')
        item.set_sensitive(bool(text))

    def _copy(self, item, title, text):
        if self.closed or self.copying:
            return
        self.copying = True
        app = self.win.get_application() if isinstance(self.win, Gtk.ApplicationWindow) else None
        if app:
            app.hold()

        def reset():
            if not self.closed and item.get_parent():
                item.set_label(title)
                item.set_sensitive(True)
            return False

        def finish(ok):
            self.copying = False
            if app:
                app.release()
            if self.closed or not item.get_parent():
                return False
            if not ok:
                try:
                    Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(text, -1)
                    ok = True
                except Exception:
                    pass
            item.set_label('Copied' if ok else 'Failed')
            item.set_sensitive(False)
            GLib.timeout_add(1400, reset)
            return False

        def worker():
            GLib.idle_add(finish, message_input.copy_text(text))

        threading.Thread(target=worker, daemon=True).start()

    def _message(self, author, text, preview=None, document=None):
        self.welcome.hide()
        bubble = pack(self.messages, styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6), 'ai-message'))
        if author == 'You':
            styled(bubble, 'ai-user')
            bubble.set_margin_start(24)
        else:
            bubble.set_margin_end(24)
        header = pack(bubble, Gtk.Box(spacing=6))
        label(header, author, 'ai-author', True)
        if author != 'You':
            self._copy_button(header, 'Copy', text)
        if preview is not None:
            pack(bubble, Gtk.Image.new_from_pixbuf(preview))
        if document is not None:
            ai_markdown.render(bubble, document, self._copy_button)
        elif text:
            wrapped(bubble, text, 'ai-body').set_selectable(True)
        self.follow = bubble
        bubble.show_all()
        return bubble

    def _run(self, status, task, done):
        self.busy = True
        self.generation += 1
        self.composer.set_sensitive(False)
        self.spinner.start()
        self.status.set_text(status)
        self._sync()
        app = self.win.get_application() if isinstance(self.win, Gtk.ApplicationWindow) else None
        if app:
            app.hold()

        def worker():
            try:
                result, error = task(), None
            except translator.TranslationError as exc:
                result, error = None, str(exc)
            except Exception:
                result, error = None, 'Could not complete the request. Try again.'
            GLib.idle_add(finish, result, error)

        def finish(result, error):
            if app:
                app.release()
            if self.closed:
                return False
            self.busy = False
            self.spinner.stop()
            self.composer.set_sensitive(True)
            self._hint()
            done(result, error)
            if error:
                self.status.set_text(error)
            self._sync()
            self.view.grab_focus()
            return False

        JOBS.submit(worker)

    def send(self):
        if self.closed or self.busy or not self.send_btn.get_sensitive():
            return
        text = self.buffer.get_text(*self.buffer.get_bounds(), False)
        image, thumbnail, history = self.image, self.thumbnail, self.history
        if not text.strip() and image is None:
            return
        pending = self._message('You', text, thumbnail)
        self.buffer.set_text('')
        self.remove_image()

        def request():
            messages = ai_chat.reply(history, text, image)
            answer = messages[-1]['content']
            try:
                ai_history.append(text, image, answer)
                saved = True
            except (OSError, sqlite3.Error):
                saved = False
            return messages, ai_markdown.parse(answer), saved

        def done(result, error):
            if error:
                self.follow = None
                pending.destroy()
                self.welcome.set_visible(not self.history)
                self.buffer.set_text(text)
                self._set_image(image, thumbnail)
                return
            self.history, document, saved = result
            if not saved:
                self.status.set_text('Reply received, but it could not be saved locally.')
            self._message('DeepSeek Flash', self.history[-1]['content'], document=document)

        self._run('Waiting for DeepSeek…', request, done)

    def paste(self, view=None):
        self.generation += 1
        gen = self.generation
        message_input.paste(view, lambda: not self.closed and not self.busy and gen == self.generation,
                            self.attach, self.status.set_text)

    def choose_file(self):
        if self.closed or self.busy or self.chooser:
            return
        self.generation += 1
        chooser = Gtk.FileChooserNative.new('Attach an image', None, Gtk.FileChooserAction.OPEN, 'Attach', 'Cancel')
        chooser.set_local_only(True)
        images = Gtk.FileFilter()
        images.set_name('Images')
        for mime in message_input.IMAGE_TYPES:
            images.add_mime_type(mime)
        chooser.add_filter(images)
        self.chooser = chooser

        def selected(dialog, response):
            filename = dialog.get_filename() if response == Gtk.ResponseType.ACCEPT else None
            self.chooser = None
            dialog.destroy()
            if not self.closed:
                self.win.show()
                if filename:
                    self.attach(Path(filename))

        chooser.connect('response', selected)
        # Release the layer surface's exclusive keyboard focus for the native chooser.
        self.win.hide()
        chooser.show()

    def attach(self, source):
        if self.closed or self.busy:
            return

        def done(prepared, error):
            if not error:
                url, size, rgb = prepared
                self._set_image(url, pixbuf(size, rgb))

        self._run('Preparing image…', lambda: ai_chat.prepare_image(source), done)

    def _set_image(self, image, thumbnail):
        self.image, self.thumbnail = image, thumbnail
        self.preview.set_from_pixbuf(thumbnail)
        self.attachment.set_visible(image is not None)
        self._sync()

    def remove_image(self):
        self.generation += 1
        self._set_image(None, None)

    def clear(self):
        if self.busy or self.closed:
            return

        def erase():
            try:
                ai_history.clear()
            except OSError:
                raise translator.TranslationError('Could not delete the saved chat.') from None

        def done(_result, error):
            if error:
                return
            self.history = []
            self.before = self.follow = None
            self.earlier.hide()
            for child in self.messages.get_children():
                if child not in (self.welcome, self.earlier):
                    child.destroy()
            self.welcome.show()
            self.buffer.set_text('')
            self.remove_image()

        self._run('Clearing chat…', erase, done)

    def settings(self):
        try:
            message_input.open_settings('ai')
        except OSError:
            self.status.set_text('Could not open Let Settings.')
            return
        self.win.destroy()

    def close(self, *_):
        self.closed = True
        self.follow = None
        if self.chooser:
            self.chooser.destroy()
        self.history = []
        self.image = self.thumbnail = None
