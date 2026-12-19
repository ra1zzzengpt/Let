"""Right-hand system drawer: clock, notification controls and Mako history."""
import datetime as dt
import subprocess
import threading
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, GLib, Pango
import notification_history as history
from quick_settings import QuickSettings, Tile
from dashboard_ui import pack, styled, label, short


class SystemPanel:
    def __init__(self, box, window, backlight, center=False):
        self.alive = True
        self.busy = False
        self.pending = self.last = self.quick = None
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
        self.clear = styled(Gtk.Button(label='Dismiss active'), 'notification-action')
        self.clear.set_sensitive(False)
        self.clear.connect('clicked', lambda *_: self.request('dismiss_all'))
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

    def request(self,action=None,ident=None):
        if not self.alive:return
        if self.busy:
            if action:self.pending=(action,ident)
            return
        self.busy=True
        if action:self.dnd.set_sensitive(False);self.clear.set_sensitive(False)
        def worker():
            error='';data=None
            try:
                if action:history.action(action,ident)
                data=history.snapshot()
            except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):
                error='Notifications unavailable. Check that Mako is running.'
            GLib.idle_add(self.received,data,error)
        threading.Thread(target=worker,daemon=True).start()

    def received(self, data, error):
        if not self.alive:
            return False
        self.busy = False
        self.error.set_text(error)
        paused = bool(data and data['paused'])
        detail = 'On' if paused else 'Off'
        if data and data.get('focus'):
            detail += ' · Focus active'
        self.dnd.update(paused, detail if data else 'Unavailable', data is not None)
        self.clear.set_sensitive(data is not None and data['active_count'] > 0)
        if data is not None and data['rows'] != self.last:
            self.last = data['rows']
            self.render()
        if self.pending:
            action, ident = self.pending
            self.pending = None
            self.request(action, ident)
        return False

    def render(self, *_):
        if not self.alive or self.last is None:
            return
        for child in self.items.get_children():
            child.destroy()
        count = len(self.last)
        if self.center:
            query = self.search.get_text()
            # Dismiss-all is global in Mako; don't offer it for a search subset.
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
        if row['active']:
            actions = pack(card, Gtk.Box(spacing=6))
            for name in ('dismiss', 'open'):
                if name == 'open' and not row['open']:
                    continue
                button = styled(Gtk.Button(label=name.title()), 'notification-action')
                button.connect('clicked', lambda _, action=name: self.request(action, row['id']))
                actions.pack_end(button, False, False, 0)
        return card

    def close(self, *_):
        if self.quick:
            self.quick.close()
        self.alive = False
        self.pending = None
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
