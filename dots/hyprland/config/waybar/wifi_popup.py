"""Wi-Fi overview, traffic and connection controls in the shell's Material style."""
import threading
from gi.repository import Gtk, GLib, Pango
import wifi_status as wifi


def label(text='', style=None):
    widget = Gtk.Label(label=text, xalign=0)
    widget.set_ellipsize(Pango.EllipsizeMode.END)
    widget.set_max_width_chars(48)
    if style:
        widget.get_style_context().add_class(style)
    return widget


class WifiPanel:
    def __init__(self, box):
        self.alive = True
        self.busy = False
        self.data = None
        self.previous = None
        self.device = None
        self.list_signature = None
        box.set_size_request(480, -1)
        toolbar = Gtk.Box(spacing=10)
        toolbar.pack_start(label('Wireless connections', 'muted'), True, True, 0)
        self.toggle = Gtk.Button(label='Wi-Fi')
        self.toggle.connect('clicked', self.toggle_radio)
        toolbar.pack_end(self.toggle, False, False, 0)
        box.pack_start(toolbar, False, False, 0)
        hero = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        hero.get_style_context().add_class('wifi-hero')
        self.name = label('Loading Wi-Fi…', 'wifi-name')
        self.summary = label('', 'muted')
        hero.pack_start(self.name, False, False, 0)
        hero.pack_start(self.summary, False, False, 0)
        self.signal = Gtk.ProgressBar()
        hero.pack_start(self.signal, False, False, 0)
        traffic = Gtk.Box(spacing=16, homogeneous=True)
        self.down = label('↓  —', 'wifi-speed')
        self.up = label('↑  —', 'wifi-speed')
        for widget in (self.down, self.up):
            traffic.pack_start(widget, True, True, 0)
        hero.pack_start(traffic, False, False, 0)
        self.connection = label('', 'muted')
        hero.pack_start(self.connection, False, False, 0)
        box.pack_start(hero, False, False, 0)
        expander = Gtk.Expander(label='Connection details')
        self.details = Gtk.Label(xalign=0, selectable=True, wrap=True)
        self.details.set_max_width_chars(55)
        self.details.set_margin_top(8)
        self.details.set_margin_bottom(8)
        expander.add(self.details)
        box.pack_start(expander, False, False, 0)
        head = Gtk.Box(spacing=12)
        head.pack_start(label('Nearby networks', 'section'), True, True, 0)
        self.rescan = Gtk.Button(label='↻  Scan')
        self.rescan.connect('clicked', lambda _: self.work(wifi.scan, action=True))
        head.pack_end(self.rescan, False, False, 0)
        box.pack_start(head, False, False, 0)
        self.search = Gtk.SearchEntry(placeholder_text='Find a network…')
        self.search.connect('search-changed', lambda _: self.render_networks(force=True))
        box.pack_start(self.search, False, False, 0)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(120)
        scroll.set_max_content_height(230)
        scroll.set_propagate_natural_height(True)
        self.networks = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        scroll.add(self.networks)
        box.pack_start(scroll, True, True, 0)
        self.join = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.join.set_no_show_all(True)
        self.join.get_style_context().add_class('wifi-hero')
        box.pack_start(self.join, False, False, 0)
        self.status = Gtk.Label(xalign=0, wrap=True)
        self.status.set_max_width_chars(55)
        self.status.get_style_context().add_class('muted')
        box.pack_start(self.status, False, False, 0)
        self.toggle.set_sensitive(False)
        self.rescan.set_sensitive(False)
        box.connect('destroy', self.stop)
        self.work()
        self.timer = GLib.timeout_add_seconds(5, self.poll)

    def stop(self, *_):
        self.alive = False
        GLib.source_remove(self.timer)

    def poll(self):
        if not self.alive:
            return False
        if not self.busy:
            self.work()
        return True

    def toggle_radio(self, *_):
        if self.data:
            enabled = not self.data['enabled']
            self.join.hide()
            self.work(lambda: wifi.radio(enabled), action=True)

    def work(self, task=None, action=False):
        if self.busy:
            return
        self.busy = True
        if action:
            self.status.set_text('Working…')
        for widget in (self.toggle, self.rescan, self.networks, self.join):
            widget.set_sensitive(False)
        def worker():
            try:
                if task:
                    task()
                data = wifi.snapshot()
                GLib.idle_add(self.received, data, None, action)
            except (OSError, ValueError, RuntimeError) as error:
                GLib.idle_add(self.received, None, str(error), action)
        threading.Thread(target=worker, daemon=True).start()

    def received(self, data, error, action=False):
        if not self.alive:
            return False
        self.busy = False
        for widget in (self.toggle, self.rescan, self.networks, self.join):
            widget.set_sensitive(True)
        if error:
            self.status.set_text(error)
            if self.data is None:
                self.name.set_text('Wi-Fi unavailable')
            else:
                self.connection.set_text('Update failed · showing last known connection')
            return False
        self.data = data
        active = data['active']
        self.toggle.set_label('Turn off' if data['enabled'] else 'Turn on')
        self.toggle.set_sensitive(bool(data['adapters']))
        self.rescan.set_sensitive(data['enabled'] and bool(data['adapters']))
        self.name.set_text(active['ssid'] if active else ('No Wi-Fi adapter' if not data['adapters'] else 'Not connected' if data['enabled'] else 'Wi-Fi is off'))
        self.name.set_tooltip_text(active['ssid'] if active else None)
        self.summary.set_text(f"{active['signal']}% signal · {active['frequency']} · {active['security']}" if active else 'Choose a nearby network to connect')
        self.signal.set_fraction(active['signal'] / 100 if active else 0)
        speed = wifi.rates(self.previous, data['counters']) if active and self.device == data['device'] else None
        self.previous, self.device = data['counters'], data['device']
        self.down.set_text('↓  ' + wifi.speed(speed[0] if speed else None))
        self.up.set_text('↑  ' + wifi.speed(speed[1] if speed else None))
        self.down.set_tooltip_text('Received traffic on this Wi-Fi adapter')
        self.up.set_tooltip_text('Sent traffic on this Wi-Fi adapter')
        connectivity = data['connectivity'][-1] if data['connectivity'] else 'unknown'
        self.connection.set_text({'full':'Internet available', 'portal':'Network sign-in may be required', 'limited':'Limited connectivity', 'none':'No internet connection', 'unknown':'Internet status unknown'}.get(connectivity, connectivity) + ' · NetworkManager')
        info = data['info']
        lines = ['Adapter  ' + (data['device'] or '—')]
        if active:
            lines += [f"Access point  {active['bssid']}", f"Channel  {active['channel']} · Advertised rate  {active['rate']}"]
        for key, value in info.items():
            if value and value != '--':
                title = 'IPv4' if key.startswith('IP4.ADDRESS') else 'IPv6' if key.startswith('IP6.ADDRESS') else 'DNS' if key.startswith('IP4.DNS') else 'Gateway' if key == 'IP4.GATEWAY' else 'Profile' if key == 'GENERAL.CONNECTION' else 'State'
                lines.append(title + '  ' + value)
        self.details.set_text('\n'.join(lines))
        if action:
            self.status.set_text('Connection settings updated')
        elif not self.status.get_text():
            self.status.set_text('Traffic updates every 5 seconds · select a network to connect')
        self.render_networks()
        return False

    def render_networks(self, force=False):
        if not self.data:
            return
        query = self.search.get_text().casefold()
        rows = [row for row in self.data['rows'] if query in row['ssid'].casefold()]
        signature = [(r['bssid'], r['active'], r['signal'], r['ssid']) for r in rows]
        if not force and signature == self.list_signature:
            return
        self.list_signature = signature
        for child in self.networks.get_children():
            child.destroy()
        for row in rows:
            button = Gtk.Button()
            button.get_style_context().add_class('wifi-network')
            if row['active']:
                button.get_style_context().add_class('wifi-active')
            body = Gtk.Box(spacing=12)
            glyph = label('▂▄▆█' if row['signal'] >= 75 else '▂▄▆' if row['signal'] >= 45 else '▂▄', 'wifi-bars')
            glyph.set_size_request(46, -1)
            body.pack_start(glyph, False, False, 0)
            text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            name = label(row['ssid'])
            name.set_max_width_chars(30)
            text.pack_start(name, False, False, 0)
            text.pack_start(label(('Connected · ' if row['active'] else '') + row['security'] + ' · ' + row['frequency'], 'wifi-caption'), False, False, 0)
            body.pack_start(text, True, True, 0)
            body.pack_end(label(str(row['signal']) + '%', 'muted'), False, False, 0)
            button.add(body)
            button.set_tooltip_text(row['ssid'])
            button.connect('clicked', lambda _, row=row: self.select(row))
            self.networks.pack_start(button, False, False, 0)
        if not rows:
            empty = 'No matching networks' if query else 'Wi-Fi is off' if not self.data['enabled'] else 'No Wi-Fi adapter found' if not self.data['adapters'] else 'No networks found · try Scan'
            self.networks.pack_start(label(empty, 'muted'), False, False, 12)
        self.networks.show_all()

    def select(self, row):
        for child in self.join.get_children():
            child.destroy()
        title = label(row['ssid'])
        self.join.pack_start(title, False, False, 0)
        password = Gtk.Entry(placeholder_text='Password · leave empty for a saved profile')
        password.set_visibility(False)
        if not row['active'] and row['security'] != 'Open' and '802.1X' not in row['security']:
            self.join.pack_start(password, False, False, 0)
        if '802.1X' in row['security']:
            self.join.pack_start(label('Enterprise Wi-Fi requires a configured saved profile.', 'wifi-caption'), False, False, 0)
        buttons = Gtk.Box(spacing=8)
        cancel = Gtk.Button(label='Cancel')
        cancel.connect('clicked', lambda _: (password.set_text(''), self.join.hide()))
        buttons.pack_start(cancel, True, True, 0)
        action = Gtk.Button(label='Disconnect' if row['active'] else 'Connect')
        action.get_style_context().add_class('primary')
        def submit(*_):
            if self.busy:
                return
            secret = password.get_text()
            password.set_text('')
            self.join.hide()
            self.work(lambda: wifi.disconnect(row['device']) if row['active'] else wifi.connect(row, secret), action=True)
        action.connect('clicked', submit)
        password.connect('activate', submit)
        buttons.pack_start(action, True, True, 0)
        self.join.pack_start(buttons, False, False, 0)
        self.join.set_no_show_all(False)
        self.join.show_all()
        self.join.set_no_show_all(True)
        if password.get_parent():
            password.grab_focus()
