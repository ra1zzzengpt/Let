"""Searchable text and image history, with lazy previews and durable pins."""
import threading
from gi.repository import Gtk, GLib, Gdk, GdkPixbuf, Pango
import clipboard_history as history


class ClipboardPanel:
    def __init__(self, box, window):
        self.window = window
        self.alive = True
        self.generation = 0
        self.rows = []
        self.cursor = -1
        self.buttons = []
        self.loading = False
        self.thumbnails = {}
        box.set_size_request(520, -1)
        search = Gtk.SearchEntry(placeholder_text='Search clipboard…')
        self.search = search
        box.pack_start(search, False, False, 0)
        toolbar = Gtk.Box(spacing=8)
        self.filter = Gtk.ComboBoxText()
        for key in ('All', 'Text', 'Images', 'Pinned'):
            self.filter.append_text(key)
        self.filter.set_active(0)
        self.filter.set_focus_on_click(False)
        toolbar.pack_start(self.filter, True, True, 0)
        refresh = Gtk.Button(label='Refresh')
        refresh.connect('clicked', lambda _: self.refresh())
        toolbar.pack_end(refresh, False, False, 0)
        box.pack_start(toolbar, False, False, 0)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(300)
        scroll.set_max_content_height(480)
        scroll.set_propagate_natural_height(True)
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        scroll.add(self.list)
        box.pack_start(scroll, True, True, 0)
        self.status = Gtk.Label(xalign=0, wrap=True)
        self.status.get_style_context().add_class('muted')
        box.pack_start(self.status, False, False, 0)
        search.connect('search-changed', lambda _: self.render())
        search.connect('activate', self.copy_first)
        window.connect('key-press-event', self.navigate)
        self.filter.connect('changed', lambda _: self.render())
        box.connect('destroy', self.stop)
        GLib.idle_add(search.grab_focus)
        self.refresh()

    def stop(self, *_):
        self.alive = False
        self.generation += 1
        self.thumbnails.clear()

    def work(self, task, done):
        if self.loading:
            return
        self.loading = True
        self.list.set_sensitive(False)
        def finish(result, error):
            if not self.alive:
                return False
            self.loading = False
            self.list.set_sensitive(True)
            if error:
                self.status.set_text(error)
            else:
                done(result)
            return False
        def worker():
            try:
                result = task()
                GLib.idle_add(finish, result, None)
            except Exception as error:
                # Backend errors contain no clipboard payload.
                GLib.idle_add(finish, None, str(error))
        threading.Thread(target=worker, daemon=True).start()

    def refresh(self):
        self.status.set_text('Loading…')
        def received(rows):
            self.rows = rows
            self.render()
        self.work(history.entries, received)

    def selected(self):
        query = self.search.get_text().casefold().strip()
        mode = self.filter.get_active_text()
        return [row for row in self.rows if query in row['preview'].casefold()
                and (mode != 'Images' or row['image']) and (mode != 'Text' or not row['image'])
                and (mode != 'Pinned' or row['pin'])]

    def copy_first(self, *_):
        rows = self.selected()
        if rows:
            self.copy(rows[max(0, min(self.cursor, len(rows) - 1))])

    def navigate(self, widget, event):
        if event.keyval not in (Gdk.KEY_Up, Gdk.KEY_Down):
            return False
        if self.buttons:
            focused = self.window.get_focus()
            if focused in self.buttons:
                self.cursor = self.buttons.index(focused)
            self.cursor = max(0, min(len(self.buttons) - 1, self.cursor + (1 if event.keyval == Gdk.KEY_Down else -1)))
            self.buttons[self.cursor].grab_focus()
        return True

    def copy(self, row):
        self.work(lambda: history.copy(row), lambda _: self.window.destroy())

    def change(self, row, action):
        self.work(lambda: (action(row), history.entries())[1], self.received)

    def received(self, rows):
        self.rows = rows
        self.render()

    def render(self):
        if not self.alive:
            return
        self.generation += 1
        generation = self.generation
        for child in self.list.get_children():
            child.destroy()
        rows = self.selected()
        self.status.set_text(f'{len(rows)} entries · ↑/↓ select · Enter copies and closes' if rows else 'Nothing here yet. Copy text or an image to get started.')
        self.cursor = -1
        self.buttons = []
        pending = []
        for row in rows[:200]:
            line = Gtk.Box(spacing=8)
            line.get_style_context().add_class('clipboard-entry')
            copy_button = Gtk.Button()
            self.buttons.append(copy_button)
            body = Gtk.Box(spacing=12)
            body.set_border_width(6)
            if row['image']:
                image = Gtk.Image.new_from_icon_name('image-x-generic', Gtk.IconSize.DIALOG)
                image.set_size_request(96, 64)
                body.pack_start(image, False, False, 0)
                key = row['pin'] or row['raw']
                if key in self.thumbnails:
                    image.set_from_pixbuf(self.thumbnails[key])
                else:
                    pending.append((row, image, key))
            caption = row['preview']
            if row['image'] and caption.startswith('[[ binary data '):
                caption = 'Image · ' + caption.removeprefix('[[ binary data ').removesuffix(' ]]')
            label = Gtk.Label(label=('★  ' if row['pin'] else '') + caption, xalign=0)
            label.set_ellipsize(Pango.EllipsizeMode.END)
            label.set_max_width_chars(38)
            label.set_lines(3)
            label.set_line_wrap(True)
            body.pack_start(label, True, True, 0)
            copy_button.add(body)
            copy_button.set_tooltip_text('Copy to clipboard')
            copy_button.connect('clicked', lambda _, row=row: self.copy(row))
            line.pack_start(copy_button, True, True, 0)
            actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            actions.set_valign(Gtk.Align.CENTER)
            if not row['pin']:
                pin = Gtk.Button(label='☆')
                pin.set_tooltip_text('Keep in pinned entries')
                pin.connect('clicked', lambda _, row=row: self.change(row, history.pin))
                actions.pack_start(pin, False, False, 0)
            delete = Gtk.Button(label='×')
            delete.set_tooltip_text('Unpin' if row['pin'] else 'Delete from history')
            delete.connect('clicked', lambda _, row=row: self.change(row, history.remove))
            actions.pack_start(delete, False, False, 0)
            line.pack_end(actions, False, False, 0)
            self.list.pack_start(line, False, False, 0)
        self.list.show_all()
        # One sequential preview worker, cancelled on filtering/close; no per-row processes in GTK.
        def previews():
            for row, image, key in pending:
                if not self.alive or generation != self.generation:
                    break
                try:
                    data = history.decode(row)
                    loader = GdkPixbuf.PixbufLoader()
                    loader.connect('size-prepared', lambda loader, w, h: loader.set_size(max(1, round(w * min(96 / w, 64 / h))), max(1, round(h * min(96 / w, 64 / h)))))
                    loader.write(data)
                    loader.close()
                    pixbuf = loader.get_pixbuf()
                    GLib.idle_add(self.thumbnail, generation, image, key, pixbuf)
                except Exception:
                    pass
        if pending:
            threading.Thread(target=previews, daemon=True).start()

    def thumbnail(self, generation, image, key, pixbuf):
        if self.alive and generation == self.generation and pixbuf:
            self.thumbnails[key] = pixbuf
            image.set_from_pixbuf(pixbuf)
        return False
