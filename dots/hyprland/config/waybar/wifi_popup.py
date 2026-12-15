"""Ethernet and Wi-Fi overview, traffic and connection controls in the shell's Material style."""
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
        self.prefer_wifi = False
        self.previous = None
        self.device = None
        self.list_signature = None
        box.set_size_request(480, -1)
        self.toolbar = toolbar = Gtk.Box(spacing=10)
        self.link_type = label('Wireless connections', 'muted')
        toolbar.pack_start(self.link_type, True, True, 0)
        self.other_link = Gtk.Button()
        self.other_link.connect('clicked', self.switch_link)
        toolbar.pack_start(self.other_link, False, False, 0)
        self.toggle = Gtk.Button(label='Wi-Fi')
        self.toggle.connect('clicked', self.toggle_radio)
        toolbar.pack_end(self.toggle, False, False, 0)
        box.pack_start(toolbar, False, False, 0)
        hero = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        hero.get_style_context().add_class('wifi-hero')
        identity = Gtk.Box(spacing=12)
        self.icon = Gtk.Image.new_from_icon_name('network-wired-symbolic', Gtk.IconSize.LARGE_TOOLBAR)
        self.icon.get_style_context().add_class('network-icon')
        identity.pack_start(self.icon, False, False, 0)
        title = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        self.name = label('Loading network…', 'wifi-name')
        self.summary = label('', 'muted')
        title.pack_start(self.name, False, False, 0)
        title.pack_start(self.summary, False, False, 0)
        identity.pack_start(title, True, True, 0)
        self.link_speed = label('', 'network-badge')
        self.link_speed.set_valign(Gtk.Align.CENTER)
        identity.pack_end(self.link_speed, False, False, 0)
        hero.pack_start(identity, False, False, 0)
        self.signal = Gtk.ProgressBar()
        hero.pack_start(self.signal, False, False, 0)
        traffic = Gtk.Box(spacing=8, homogeneous=True)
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
        self.section = label('', 'notification-title')
        head.pack_start(self.section, True, True, 0)
        self.rescan = Gtk.Button(label='↻  Scan')
        self.rescan.connect('clicked', self.refresh)
        head.pack_end(self.rescan, False, False, 0)
        box.pack_start(head, False, False, 0)
        self.search = Gtk.SearchEntry(placeholder_text='Find a network…')
        self.search.connect('search-changed', lambda _: self.render_networks(force=True))
        box.pack_start(self.search, False, False, 0)
        self.scroll = scroll = Gtk.ScrolledWindow()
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
        self.status.get_style_context().add_class('wifi-caption')
        box.pack_start(self.status, False, False, 0)
        self.toolbar.set_no_show_all(True)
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

    def switch_link(self, *_):
        if self.data and not self.busy:
            self.prefer_wifi = self.data['wired']
            self.work()

    def refresh(self, *_):
        if self.data and self.data['wired']:
            self.work()
        elif self.data and self.data['adapters'] and self.data['enabled']:
            self.work(wifi.scan, action=True)

    def toggle_radio(self, *_):
        if self.data and not self.data['wired']:
            enabled = not self.data['enabled']
            self.join.hide()
            self.work(lambda: wifi.radio(enabled), action=True)

    def work(self, task=None, action=False):
        if self.busy:
            return
        self.busy = True
        prefer_wifi = self.prefer_wifi
        if action:
            self.status.set_text('Working…')
            for widget in (self.toolbar, self.rescan, self.networks, self.join):
                widget.set_sensitive(False)
        def worker():
            try:
                if task:
                    task()
                data = wifi.snapshot(prefer_wifi)
                GLib.idle_add(self.received, data, None, action)
            except (OSError, ValueError, RuntimeError) as error:
                GLib.idle_add(self.received, None, str(error), action)
        threading.Thread(target=worker, daemon=True).start()

    def received(self, data, error, action=False):
        if not self.alive:
            return False
        self.busy = False
        for widget in (self.toolbar, self.networks, self.join):
            widget.set_sensitive(True)
        if error:
            self.status.set_text(error)
            if self.data:
                self.rescan.set_sensitive(self.data['wired'] or self.data['enabled'])
            if self.data is None:
                self.name.set_text('Network unavailable')
            else:
                self.connection.set_text('Update failed · showing last known connection')
            return False
        wired = data['wired']
        changed = not self.data or self.data['wired'] != wired or self.device != data['device']
        if changed:
            self.join.hide()
            for child in self.join.get_children():
                child.destroy()
            self.scroll.set_min_content_height(184 if wired else 120)
            self.search.set_text('')
            self.search.set_placeholder_text('Find an IP or MAC address…' if wired else 'Find a network…')
            self.status.set_text('')
        self.data = data
        active = data['active']
        self.toolbar.set_visible(bool(data['adapters']))
        self.link_type.set_text('Wired connection' if wired else 'Wireless connections')
        self.link_type.show()
        self.other_link.set_label('Show Wi-Fi' if wired else 'Show Ethernet')
        self.other_link.set_visible(bool(data['ethernet']))
        self.toggle.set_visible(not wired)
        self.toggle.set_label('Turn off' if data['enabled'] else 'Turn on')
        self.rescan.set_label('↻  Refresh' if wired else '↻  Scan')
        self.rescan.set_sensitive(wired or (data['enabled'] and bool(data['adapters'])))
        self.signal.set_visible(not wired and bool(data['adapters']))
        self.link_speed.set_visible(bool(data['link_speed']))
        self.link_speed.set_text(data['link_speed'] or '')
        self.icon.set_from_icon_name('network-wired-symbolic' if wired else 'network-wireless-symbolic',
                                     Gtk.IconSize.LARGE_TOOLBAR)
        if wired:
            self.name.set_text('Ethernet')
            address = data['info'].get('IP4.ADDRESS[1]') or data['info'].get('IP6.ADDRESS[1]')
            self.summary.set_text(' · '.join(filter(None, (data['device'], address))))
            self.name.set_tooltip_text(data['info'].get('GENERAL.CONNECTION'))
        else:
            self.section.set_text('Nearby networks')
            self.name.set_text(active['ssid'] if active else ('No Wi-Fi adapter' if not data['adapters'] else 'Not connected' if data['enabled'] else 'Wi-Fi is off'))
            self.name.set_tooltip_text(active['ssid'] if active else None)
            self.summary.set_text(f"{active['signal']}% signal · {active['frequency']} · {active['security']}" if active else 'Choose a nearby network to connect')
            self.signal.set_fraction(active['signal'] / 100 if active else 0)
        speed = wifi.rates(self.previous, data['counters']) if (wired or active) and not changed else None
        self.previous, self.device = data['counters'], data['device']
        self.down.set_text('↓  ' + wifi.speed(speed[0] if speed else None))
        self.up.set_text('↑  ' + wifi.speed(speed[1] if speed else None))
        self.down.set_tooltip_text('Received traffic on this adapter')
        self.up.set_tooltip_text('Sent traffic on this adapter')
        connectivity = data['connectivity'][-1] if data['connectivity'] else 'unknown'
        self.connection.set_text({'full':'Internet available', 'portal':'Network sign-in may be required', 'limited':'Limited connectivity', 'none':'No internet connection', 'unknown':'Internet status unknown'}.get(connectivity, connectivity) + ' · NetworkManager')
        info = data['info']
        lines = ['Adapter  ' + (data['device'] or '—')]
        if active:
            lines += [f"Access point  {active['bssid']}", f"Channel  {active['channel']} · Advertised rate  {active['rate']}"]
        for key, value in info.items():
            if value and value != '--':
                title = 'IPv4' if key.startswith('IP4.ADDRESS') else 'IPv6' if key.startswith('IP6.ADDRESS') else 'DNS' if key.startswith('IP4.DNS') else 'Gateway' if key.endswith('.GATEWAY') else 'Profile' if key == 'GENERAL.CONNECTION' else 'State'
                lines.append(title + '  ' + value)
        self.details.set_text('\n'.join(lines))
        if wired:
            self.status.set_text('Known to this PC · updated every 5 seconds\nCached devices may no longer be online.')
        elif action:
            self.status.set_text('Connection settings updated')
        elif not self.status.get_text():
            self.status.set_text('Traffic updates every 5 seconds · select a network to connect')
        self.render_networks()
        return False

    def render_networks(self, force=False):
        if not self.data:
            return
        query = self.search.get_text().strip().casefold()
        if self.data['wired']:
            return self.render_devices(query, force)
        rows = [row for row in self.data['rows'] if query in row['ssid'].casefold()]
        signature = ('wifi', self.data['enabled'], bool(self.data['adapters']), rows)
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

    def render_devices(self, query, force):
        devices = self.data['devices']
        rows = [r for r in devices or [] if query in r['mac'] or any(query in ip for ip in r['addresses'])]
        signature = ('ethernet', devices is None, rows, query)
        if not force and signature == self.list_signature:
            return
        self.list_signature = signature
        self.section.set_text('Local devices' if devices is None else f'Local devices  ·  {len(rows)}')
        for child in self.networks.get_children():
            child.destroy()
        for row in rows:
            card = Gtk.Box(spacing=12)
            card.get_style_context().add_class('network-device')
            icon = 'network-transmit-receive-symbolic' if row['gateway'] else 'computer-symbolic'
            image = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.LARGE_TOOLBAR)
            image.get_style_context().add_class('network-device-icon')
            card.pack_start(image, False, False, 0)
            body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            ip = next((ip for ip in row['addresses'] if query in ip), row['addresses'][0])
            title = label(('Gateway  ·  ' if row['gateway'] else '') + ip, 'notification-title')
            title.set_max_width_chars(25)
            body.pack_start(title, False, False, 0)
            body.pack_start(label(row['mac'].upper(), 'wifi-caption'), False, False, 0)
            card.pack_start(body, True, True, 0)
            tag = label('Reachable' if row['reachable'] else 'Cached', 'network-badge' if row['reachable'] else 'muted')
            tag.set_valign(Gtk.Align.CENTER)
            card.pack_end(tag, False, False, 0)
            card.set_tooltip_text('\n'.join(row['addresses']))
            self.networks.pack_start(card, False, False, 0)
        if not rows:
            empty = ('Device cache unavailable' if devices is None else 'No matching devices' if query
                     else 'No devices in the local cache yet')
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
