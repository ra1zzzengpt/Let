"""Compact system drawer controls. All device queries and writes run off GTK."""
import subprocess
import threading

from gi.repository import Gio, GLib, Gtk, Pango

import audio_mixer as audio
import bluetooth_status as bluez
import media_player
import mullvad_status as vpn
import wifi_status as wifi


OPEN_NETWORK = object()


def wifi_state():
    devices = wifi.run(['-t', '-f', 'TYPE,STATE,CONNECTION', 'device', 'status'])
    rows = [wifi.fields(line) for line in devices.splitlines()]
    if any(len(row) == 3 and row[0] == 'ethernet' and wifi.wired_connected(row[1]) for row in rows):
        return True, 'Local devices', OPEN_NETWORK
    rows = [row for row in rows if row[0] == 'wifi']
    if not rows:
        return None
    enabled = wifi.run(['radio', 'wifi']) == 'enabled'
    network = next((row[2] for row in rows if len(row) == 3 and row[1] == 'connected'), '')
    return enabled, network or ('On' if enabled else 'Off'), lambda: wifi.radio(not enabled)


def bluetooth_state():
    objects = bluez.call('/', 'org.freedesktop.DBus.ObjectManager', 'GetManagedObjects').unpack()[0]
    data = bluez.unpack_devices(objects)
    if not data['adapters']:
        return None
    adapter = data['adapters'][0]
    enabled = adapter['powered']
    count = sum(d['connected'] for d in data['devices'] if d['adapter'] == adapter['path'])
    detail = f'{count} connected' if count else ('On' if enabled else 'Off')
    return enabled, detail, lambda: bluez.power(adapter['path'], not enabled)


def vpn_state():
    data = vpn.status()
    state = data['state']
    if state == 'connected':
        country = ((data.get('details') or {}).get('location') or {}).get('country')
        return True, country or 'Connected', lambda: vpn.action('disconnect')
    if state == 'disconnected':
        blocked = (data.get('details') or {}).get('locked_down')
        return False, 'Lockdown' if blocked else 'Off', lambda: vpn.action('connect')
    return False, state.capitalize(), None


class Channel:
    """Serialize writes per device, coalescing slider values even while polling."""
    def __init__(self, app, read, show):
        self.app, self.read, self.show = app, read, show
        self.busy = self.closed = self.dragging = False
        self.pending = {}
        self.delay = None

    def write(self, action, key='toggle', debounce=False):
        if self.closed:
            return
        self.pending[key] = action
        if self.delay:
            GLib.source_remove(self.delay)
            self.delay = None
        if debounce:
            self.delay = GLib.timeout_add(60, self.flush)
        else:
            self.flush()

    def flush(self):
        self.delay = None
        self.poll()
        return False

    def poll(self):
        if self.busy or self.delay or (not self.pending and (self.closed or self.dragging)):
            return
        self.busy = True
        tasks = list(self.pending.values())
        self.pending.clear()
        if self.app:
            self.app.hold()

        def worker():
            value = None
            try:
                for task in tasks:
                    task()
                if not self.closed:
                    value = self.read()
            except (OSError, RuntimeError, ValueError, KeyError, TypeError, GLib.Error, subprocess.SubprocessError):
                pass
            GLib.idle_add(self.finish, value, bool(tasks))

        threading.Thread(target=worker, daemon=True).start()

    def finish(self, value, wrote):
        self.busy = False
        try:
            if self.pending:
                self.poll()
            elif not self.closed and not self.dragging:
                self.show(value, wrote and value is None)
        finally:
            if self.app:
                self.app.release()
        return False

    def close(self):
        self.closed = True
        if self.delay:
            GLib.source_remove(self.delay)
            self.flush()


def label(text, style):
    item = Gtk.Label(label=text, xalign=0)
    item.set_ellipsize(Pango.EllipsizeMode.END)
    item.get_style_context().add_class(style)
    return item


class Tile(Gtk.Button):
    def __init__(self, title, icon):
        super().__init__()
        self.get_style_context().add_class('quick-tile')
        row = Gtk.Box(spacing=10)
        self.icon = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.LARGE_TOOLBAR)
        row.pack_start(self.icon, False, False, 0)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.title = label(title, 'notification-title')
        text.pack_start(self.title, False, False, 0)
        self.detail = label('…', 'muted')
        text.pack_start(self.detail, False, False, 0)
        row.pack_start(text, True, True, 0)
        self.add(row)
        self.set_sensitive(False)
        self.get_accessible().set_name(title)

    def update(self, active, detail, enabled):
        style = self.get_style_context()
        (style.add_class if active else style.remove_class)('quick-on')
        self.detail.set_text(detail)
        self.set_tooltip_text(detail)
        self.set_sensitive(enabled)


class QuickSettings:
    def __init__(self, box, app, backlight):
        self.app = app
        self.channels = []
        grid = Gtk.Grid(column_homogeneous=True, column_spacing=8, row_spacing=8)
        box.pack_start(grid, False, False, 0)
        for i, (name, icon, read) in enumerate((
                ('Wi-Fi', 'network-wireless-symbolic', wifi_state),
                ('Bluetooth', 'bluetooth-symbolic', bluetooth_state),
                ('Mullvad VPN', 'network-vpn-symbolic', vpn_state))):
            grid.attach(self.tile(name, icon, read), i % 2, i // 2, 1, 1)
        self.dnd = Tile('Do not disturb', 'notifications-disabled-symbolic')
        grid.attach(self.dnd, 1, 1, 1, 1)
        self.slider(box, 'Volume', lambda: audio.snapshot()['default'])
        self.slider(box, 'Brightness', backlight)
        self.media(box)

    def channel(self, read, show):
        channel = Channel(self.app, read, show)
        self.channels.append(channel)
        return channel

    def tile(self, title, icon, read):
        tile = Tile(title, icon)
        action = None

        def show(value, failed):
            nonlocal action
            active, detail, action = value or (False, 'Failed' if failed else 'Unavailable', None)
            if read is wifi_state:
                wired = action is OPEN_NETWORK
                tile.title.set_text('Ethernet' if wired else title)
                tile.get_accessible().set_name(tile.title.get_text())
                tile.icon.set_from_icon_name('network-wired-symbolic' if wired else icon, Gtk.IconSize.LARGE_TOOLBAR)
            tile.update(active, detail, action is not None)

        def clicked(_):
            if action is OPEN_NETWORK:
                self.app.open_popup('wifi')
            elif action:
                tile.set_sensitive(False)
                channel.write(action)

        channel = self.channel(read, show)
        tile.connect('clicked', clicked)
        return tile

    def slider(self, box, title, read):
        volume = title == 'Volume'
        row = Gtk.Box(spacing=10)
        icon = Gtk.Image.new_from_icon_name('audio-volume-high-symbolic' if volume else
                                            'display-brightness-symbolic', Gtk.IconSize.BUTTON)
        if volume:
            mute = Gtk.Button(image=icon, sensitive=False)
            mute.get_style_context().add_class('quick-control')
            row.pack_start(mute, False, False, 0)
        else:
            icon.set_size_request(36, -1)
            row.pack_start(icon, False, False, 0)
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0 if volume else 1, 100, 1)
        scale.set_draw_value(False)
        scale.set_sensitive(False)
        scale.get_accessible().set_name(title)
        scale.set_tooltip_text(title)
        scale.get_style_context().add_class('quick-scale')
        row.pack_start(scale, True, True, 0)
        percent = Gtk.Label(label='—', xalign=1, width_chars=5)
        row.pack_end(percent, False, False, 0)
        box.pack_start(row, False, False, 0)
        device = None
        muted = False

        def show(data, failed):
            nonlocal device, muted
            if volume:
                mute.set_sensitive(bool(data and data['volume'] is not None))
                muted = bool(data and data['mute'])
                icon.set_from_icon_name('audio-volume-muted-symbolic' if muted else
                                        'audio-volume-high-symbolic', Gtk.IconSize.BUTTON)
                mute.set_tooltip_text('Unmute' if muted else 'Mute')
            if not data or (volume and data['volume'] is None):
                device = None
                scale.set_sensitive(False)
                percent.set_text('Error' if failed else '—')
                return
            device, level = (data['name'], data['volume']) if volume else data
            scale.set_sensitive(True)
            with scale.handler_block(handler):
                scale.set_value(level)
            percent.set_text(f'{level}%')

        def changed(widget):
            if not device:
                return
            value, target = round(widget.get_value()), device
            percent.set_text(f'{value}%')
            if volume:
                action = lambda: audio.set_volume('sink', target, value)
            else:
                action = lambda: subprocess.run(['brightnessctl', '-d', target, 'set', f'{value}%'],
                                                capture_output=True, timeout=4, check=True)
            channel.write(action, 'level', debounce=True)

        def toggle(button):
            if device:
                button.set_sensitive(False)
                target, state = device, not muted
                channel.write(lambda: audio.set_mute('sink', target, state))

        channel = self.channel(read, show)
        if volume:
            mute.connect('clicked', toggle)
        handler = scale.connect('value-changed', changed)
        scale.connect('button-press-event', lambda *_: setattr(channel, 'dragging', True) or False)
        scale.connect('button-release-event', lambda *_: setattr(channel, 'dragging', False) or False)

    def media(self, box):
        row = Gtk.Box(spacing=6)
        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        title, artist = label('', 'notification-title'), label('', 'muted')
        info.add(title)
        info.add(artist)
        row.pack_start(info, True, True, 6)
        controls = {}
        player = None

        def show(data, failed):
            nonlocal player
            player = data
            row.set_visible(bool(data))
            if not data:
                return
            title.set_text(data.get('title') or 'Media')
            artist.set_text(data.get('artist') or data.get('player') or data['instance'])
            playing = data['status'] == 'playing'
            toggle = controls['play-pause']
            toggle.set_sensitive(data.get('can_toggle', False))
            toggle.set_tooltip_text('Pause' if playing else 'Play')
            toggle.get_image().set_from_icon_name('media-playback-pause-symbolic' if playing else
                                                  'media-playback-start-symbolic', Gtk.IconSize.BUTTON)

        def clicked(_, command):
            if player:
                name = player['instance']
                channel.write(lambda: subprocess.run(['playerctl', '--player=' + name, command],
                                                     check=True, capture_output=True, timeout=4))

        channel = self.channel(media_player.read_state, show)
        # The Waybar MPRIS watcher publishes atomically, slightly after playerctl returns.
        try:
            source = Gio.File.new_for_path(str(media_player.state_path()))
            self.media_watch = source.monitor_file(Gio.FileMonitorFlags.NONE, None)
            self.media_watch.connect('changed', lambda *_: channel.poll())
        except (OSError, GLib.Error):
            self.media_watch = None  # The drawer timer still refreshes the player.
        for cmd, icon in (('previous', 'skip-backward'), ('play-pause', 'playback-start'), ('next', 'skip-forward')):
            image = Gtk.Image.new_from_icon_name('media-' + icon + '-symbolic', Gtk.IconSize.BUTTON)
            button = Gtk.Button(image=image, tooltip_text=cmd.capitalize())
            button.get_style_context().add_class('quick-control')
            button.connect('clicked', clicked, cmd)
            controls[cmd] = button
            row.pack_start(button, False, False, 0)
        box.pack_start(row, False, False, 0)
        row.show_all()
        row.set_no_show_all(True)
        row.hide()

    def poll(self):
        for channel in self.channels:
            channel.poll()

    def close(self):
        if self.media_watch:
            self.media_watch.cancel()
        for channel in self.channels:
            channel.close()
