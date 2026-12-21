"""Right-hand system drawer: clock, notification controls and Mako history."""
from collections import deque
import datetime as dt
import subprocess
import threading
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, GLib, Gdk, Pango
import notification_history as history
import typing_sound
from quick_settings import QuickSettings, Tile
from dashboard_ui import pack, styled, label, short


class SwipeCard(Gtk.EventBox):
    """Move the painted card, not the scroll area's layout or hit targets."""
    def __init__(self, card, dismiss):
        super().__init__()
        self.add(card)
        self.set_visible_window(False)
        self.dismiss = dismiss
        self.offset = 0
        self.horizontal = self.removing = False
        self.frame = self.scroll_end = None
        self.drag = Gtk.GestureDrag.new(self)
        self.drag.set_button(1)
        self.drag.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        self.drag.connect('drag-update', self.move)
        self.drag.connect('drag-end', self.release)
        self.drag.connect('cancel', self.cancel)
        self.add_events(Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK)
        self.connect('scroll-event', self.scroll)
        self.connect('destroy', self.stop)

    def do_draw(self, cr):
        cr.save()
        cr.translate(self.offset, 0)
        Gtk.EventBox.do_draw(self, cr)
        cr.restore()
        return False

    def stop(self, *_):
        if self.frame:
            self.remove_tick_callback(self.frame)
            self.frame = None
        if self.scroll_end:
            GLib.source_remove(self.scroll_end)
            self.scroll_end = None

    def shift(self, x):
        width = max(1, self.get_allocated_width())
        self.offset = max(-width, min(width, x))
        self.set_opacity(1 - .9 * abs(self.offset) / width)
        self.queue_draw()

    def move(self, drag, x, y):
        if self.removing:
            return
        if not self.horizontal:
            if max(abs(x), abs(y)) < 9:
                return
            if abs(x) <= 1.3 * abs(y):
                drag.set_state(Gtk.EventSequenceState.DENIED)
                return
            self.stop()
            self.horizontal = True
            drag.set_state(Gtk.EventSequenceState.CLAIMED)
        self.shift(x)

    def cancel(self, *_):
        if self.horizontal:
            self.horizontal = False
            self.settle(False)

    def release(self, drag, x, y):
        if self.horizontal:
            self.horizontal = False
            self.shift(x)
            self.finish()

    def scroll(self, widget, event):
        # Two-finger horizontal touchpad motion. Pass vertical scroll through.
        smooth, dx, dy = event.get_scroll_deltas()
        if not smooth or self.removing or self.horizontal or abs(dx) <= 1.5 * abs(dy):
            return False
        self.stop()
        self.shift(self.offset - dx * 36)
        self.scroll_end = GLib.timeout_add(130, self.finish)
        return True

    def finish(self):
        self.scroll_end = None
        self.settle(abs(self.offset) >= max(52, self.get_allocated_width() * .28))
        return False

    def settle(self, remove):
        start = self.offset
        end = (1 if start > 0 else -1) * self.get_allocated_width() if remove else 0
        if remove:
            self.removing = True
            self.dismiss()
        if (not self.get_mapped() or not self.get_settings().get_property('gtk-enable-animations')
                or not typing_sound._settings().get('animations', True)):
            self.shift(end)
            return
        began = GLib.get_monotonic_time()

        def animate(widget, clock):
            t = min(1, max(0, (clock.get_frame_time() - began) / 140000))
            self.shift(end + (start - end) * (1 - t)**3)
            if t >= 1:
                self.frame = None
                return False
            return True

        self.frame = self.add_tick_callback(animate)


class SystemPanel:
    def __init__(self, box, window, backlight, center=False):
        self.alive = True
        self.busy = False
        self.slide_until = 0
        self.app = window.get_application()
        self.pending = deque()
        self.last = self.quick = self.service = None
        self.ids = self.active_ids = set()
        self.center = center
        self.collapsed = set()
        if center:
            self.dnd = pack(box, Tile('Do not disturb', 'notifications-disabled-symbolic'))
            self.search = pack(box, Gtk.SearchEntry(placeholder_text='Search apps and messages'))
            self.search.connect('search-changed', self.render)
            self.search.grab_focus()
        else:
            clock = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            self.time = label(clock, '', 'drawer-clock')
            self.date = label(clock, '')
            box.pack_start(clock, False, False, 8)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(90)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        scroll.add(body)
        if not center:
            pack(box, scroll, True)
            self.quick = QuickSettings(body, window.get_application(), backlight)
            self.dnd = self.quick.dnd
        self.dnd.connect('clicked', lambda *_: self.request('dnd'))
        header = pack(box if center else body, Gtk.Box(spacing=8))
        if center:
            self.active_only = pack(header, Gtk.ToggleButton(label='Active only'))
            self.active_only.connect('toggled', self.render)
            pack(box, scroll, True)
        else:
            label(header, 'Notifications', 'section')
        self.count = label(header, '')
        self.clear = styled(Gtk.Button(label='Clear all'), 'notification-action')
        self.clear.set_sensitive(False)
        self.clear.connect('clicked', self.clear_all)
        header.pack_end(self.clear, False, False, 0)
        self.items = pack(body, Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8))
        self.error = label(box, '')
        self.error.set_line_wrap(True)
        self.error.set_max_width_chars(40)
        self.timer = GLib.timeout_add_seconds(2 if center else 5, self.tick)
        window.connect('destroy', self.close)
        self.tick()

    def tick(self):
        if self.quick:
            now = dt.datetime.now()
            self.time.set_text(now.strftime('%H:%M'))
            self.date.set_text(now.strftime('%A, %d %B'))
            self.quick.poll()
        self.request()
        return self.alive

    def clear_ids(self):
        return self.active_ids if self.center and self.active_only.get_active() else self.ids

    def clear_all(self, *_):
        if self.center and self.search.get_text().strip():
            return
        ids = self.clear_ids()
        if ids:
            self.request('remove', (self.service, ids))

    def request(self, action=None, ident=None):
        if not self.alive and not action:
            return
        if self.busy:
            if action:
                self.pending.append((action, ident))
            return
        self.busy = True
        if self.app:
            self.app.hold()
        if action and self.alive:
            self.dnd.set_sensitive(False)
            self.clear.set_sensitive(False)

        def worker():
            error, data = '', None
            try:
                if action:
                    history.action(action, ident)
                if self.alive:
                    data = history.snapshot()
            except (OSError, ValueError, RuntimeError, GLib.Error, subprocess.SubprocessError):
                error = 'Notifications unavailable. Check that Mako is running.'
            GLib.idle_add(self.received, data, error)

        threading.Thread(target=worker, daemon=True).start()

    def received(self, data, error):
        # Do not destroy a card halfway through its outgoing animation.
        delay = (self.slide_until - GLib.get_monotonic_time()) // 1000
        if self.alive and delay > 0 and not self.pending:
            GLib.timeout_add(delay + 1, self.received, data, error)
            return False
        if self.busy and self.app:
            self.app.release()
        self.busy = False
        if self.pending:
            self.request(*self.pending.popleft())
            return False
        if not self.alive:
            return False
        self.error.set_text(error)
        paused = bool(data and data['paused'])
        detail = 'On' if paused else 'Off'
        if data and data.get('focus'):
            detail += ' · Focus active'
        self.dnd.update(paused, detail if data else 'Unavailable', data is not None)
        if data is not None:
            self.service = data.get('owner')
            self.ids = data.get('ids', {r['id'] for r in data['rows']})
            self.active_ids = data.get('active_ids', {r['id'] for r in data['rows'] if r['active']})
            self.clear.set_sensitive(bool(self.clear_ids()))
            if data['rows'] != self.last:
                self.last = data['rows']
                self.render()
        else:
            self.clear.set_sensitive(False)
            self.render()  # restore swiped cards if the operation failed
        return False

    def render(self, *_):
        if not self.alive or self.last is None:
            return
        for child in self.items.get_children():
            child.destroy()
        count = len(self.last)
        if self.center:
            query = self.search.get_text()
            self.clear.set_sensitive(bool(self.clear_ids()) and not self.busy)
            self.clear.set_label('Clear active' if self.active_only.get_active() else 'Clear all')
            self.clear.set_no_show_all(bool(query.strip()))
            self.clear.set_visible(not query.strip())
            groups = history.grouped(self.last, query, self.active_only.get_active())
            count = sum(map(len, groups.values()))
            for app, rows in groups.items():
                group = pack(self.items, Gtk.Expander())
                heading = Gtk.Box(spacing=8)
                short(label(heading, app, 'notification-title', True), 26)
                label(heading, str(len(rows)), 'notification-count')
                group.set_label_widget(heading)
                group.set_expanded(app not in self.collapsed)
                group.connect('notify::expanded', self.expand, app)
                cards = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=6)
                group.add(cards)
                for row in rows:
                    pack(cards, self.card(row))
        else:
            for row in self.last:
                pack(self.items, self.card(row))
        self.count.set_text(str(count))
        if not count:
            empty = pack(self.items, Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=32))
            label(empty, '⌕' if self.last else '✓', 'empty-notifications', align=.5)
            label(empty, 'No matches' if self.last else 'All caught up', 'notification-title', align=.5)
            label(empty, 'Try another filter.' if self.last else 'Your recent notifications will appear here.', align=.5)
        self.items.show_all()

    def expand(self, group, _, app):
        if group.get_expanded():
            self.collapsed.discard(app)
        else:
            self.collapsed.add(app)

    def card(self, row):
        card = styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6), 'notification-card')
        header = pack(card, Gtk.Box(spacing=8))
        if not self.center:
            short(label(header, row['app'], 'eyebrow', True))
        label(header, 'Active' if row['active'] else 'Recent', 'eyebrow')
        for field, style in [('summary', 'notification-title'), ('body', 'muted')]:
            if row[field]:
                text = label(card, row[field], style)
                text.set_line_wrap(True)
                text.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
                text.set_max_width_chars(34)
                if field == 'body' and not self.center:
                    text.set_lines(4)
                    text.set_ellipsize(Pango.EllipsizeMode.END)

        def dismiss(*buttons):
            if not buttons:
                self.slide_until = GLib.get_monotonic_time() + 140000
            self.request('remove', (self.service, {row['id']}))

        close = styled(Gtk.Button(label='×'), 'notification-action')
        close.set_tooltip_text('Dismiss · swipe left or right')
        close.get_accessible().set_name('Dismiss notification')
        close.connect('clicked', dismiss)
        header.pack_end(close, False, False, 0)
        if row['open']:
            button = styled(Gtk.Button(label='Open'), 'notification-action')
            button.connect('clicked', lambda _: self.request('open', row['id']))
            button.set_halign(Gtk.Align.END)
            pack(card, button)
        return SwipeCard(card, dismiss)

    def close(self, *_):
        if self.quick:
            self.quick.close()
        self.alive = False
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
