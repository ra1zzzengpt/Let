"""Bluetooth overview and interactive pairing, alive only while the popup is open."""
import threading
from gi.repository import Gtk, GLib
import bluetooth_status as bt
from bluetooth_agent import Agent
from wifi_popup import label


class BluetoothPanel:
    def __init__(self, box):
        self.alive = True
        self.busy = False
        self.data = None
        self.selected = None
        self.signature = None
        self.stopped = threading.Event()
        box.set_size_request(490, -1)
        hero = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        hero.get_style_context().add_class('wifi-hero')
        self.title = label('Bluetooth', 'wifi-name')
        self.summary = label('Loading devices…', 'muted')
        hero.pack_start(self.title, False, False, 0)
        hero.pack_start(self.summary, False, False, 0)
        controls = Gtk.Box(spacing=8)
        self.adapters = Gtk.ComboBoxText()
        self.adapters.connect('changed', self.adapter_changed)
        controls.pack_start(self.adapters, True, True, 0)
        self.power = Gtk.Button(label='Turn on')
        self.power.connect('clicked', self.toggle_power)
        controls.pack_end(self.power, False, False, 0)
        hero.pack_start(controls, False, False, 0)
        box.pack_start(hero, False, False, 0)
        tools = Gtk.Box(spacing=8)
        self.search = Gtk.SearchEntry(placeholder_text='Find a device…')
        self.search.connect('search-changed', lambda _: self.render_devices(force=True))
        tools.pack_start(self.search, True, True, 0)
        self.scan = Gtk.Button(label='↻  Scan')
        self.scan.connect('clicked', self.start_scan)
        tools.pack_end(self.scan, False, False, 0)
        box.pack_start(tools, False, False, 0)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(180)
        scroll.set_max_content_height(300)
        scroll.set_propagate_natural_height(True)
        self.devices = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        scroll.add(self.devices)
        box.pack_start(scroll, True, True, 0)
        self.detail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.detail.set_no_show_all(True)
        self.detail.get_style_context().add_class('wifi-hero')
        box.pack_start(self.detail, False, False, 0)
        self.pairing = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.pairing.set_no_show_all(True)
        self.pairing.get_style_context().add_class('wifi-hero')
        box.pack_start(self.pairing, False, False, 0)
        self.status = Gtk.Label(xalign=0, wrap=True)
        self.status.set_max_width_chars(55)
        self.status.get_style_context().add_class('muted')
        box.pack_start(self.status, False, False, 0)
        self.agent = Agent(self.prompt, self.agent_changed)
        self.timer = GLib.timeout_add_seconds(5, self.poll)
        box.connect('destroy', self.stop)
        self.work()

    def agent_changed(self, message):
        if self.alive:
            self.status.set_text(message)
        return False

    def stop(self, *_):
        self.alive = False
        self.stopped.set()
        GLib.source_remove(self.timer)
        self.agent.close()

    def adapter(self):
        return next((row for row in (self.data or {}).get('adapters', []) if row['path'] == self.adapters.get_active_id()), None)

    def adapter_changed(self, *_):
        self.detail.hide()
        self.selected = None
        self.render_devices(force=True)

    def toggle_power(self, *_):
        adapter = self.adapter()
        if adapter:
            self.detail.hide()
            self.work(lambda: bt.power(adapter['path'], not adapter['powered']), 'Updating Bluetooth…')

    def start_scan(self, *_):
        adapter = self.adapter()
        if not adapter:
            return
        def scan():
            bt.call(adapter['path'], bt.ADAPTER, 'StartDiscovery')
            try:
                self.stopped.wait(8)
            finally:
                bt.call(adapter['path'], bt.ADAPTER, 'StopDiscovery')
        self.work(scan, 'Scanning for 8 seconds · put your device in pairing mode')

    def poll(self):
        if not self.alive:
            return False
        if not self.busy:
            self.work()
        return True

    def work(self, task=None, message=None):
        if self.busy:
            return
        self.busy = True
        if message:
            self.status.set_text(message)
        for widget in (self.power, self.scan, self.adapters, self.devices, self.detail):
            widget.set_sensitive(False)
        def worker():
            try:
                if task:
                    task()
                if not self.stopped.is_set():
                    GLib.idle_add(self.received, bt.snapshot(), None, task is not None)
            except (GLib.Error, OSError, RuntimeError, ValueError) as error:
                text = str(error) if isinstance(error, (ValueError, RuntimeError)) else 'Bluetooth request failed. Check that the device is awake and in range, then try again.'
                GLib.idle_add(self.received, None, text, task is not None)
        threading.Thread(target=worker, daemon=True).start()

    def received(self, data, error, action=False):
        if not self.alive:
            return False
        self.busy = False
        for widget in (self.power, self.scan, self.adapters, self.devices, self.detail):
            widget.set_sensitive(True)
        if action:
            self.agent.target = None
            self.agent.reject()
            self.pairing.hide()
        if error:
            self.status.set_text(error)
            if self.data is None:
                self.summary.set_text('Bluetooth service unavailable')
                self.power.set_sensitive(False)
                self.scan.set_sensitive(False)
            return False
        old = [(r['path'], r['name']) for r in (self.data or {}).get('adapters', [])]
        new = [(r['path'], r['name']) for r in data['adapters']]
        current = self.adapters.get_active_id()
        self.data = data
        if old != new:
            self.adapters.remove_all()
            for path, name in new:
                self.adapters.append(path, name)
            if not self.adapters.set_active_id(current or ''):
                preferred = next((r['path'] for r in data['adapters'] if r['powered']), new[0][0] if new else None)
                if preferred:
                    self.adapters.set_active_id(preferred)
        if action:
            self.status.set_text('Updated')
            self.detail.hide()
            self.selected = None
        self.render_devices()
        return False

    def render_devices(self, force=False):
        if not self.data:
            return
        adapter = self.adapter()
        rows = [r for r in self.data['devices'] if adapter and r['adapter'] == adapter['path']]
        connected = sum(row['connected'] for row in rows)
        powered = bool(adapter and adapter['powered'])
        self.title.set_text('Bluetooth' if powered else 'Bluetooth is off' if adapter else 'No Bluetooth adapter')
        self.summary.set_text(f'{connected} connected · {sum(r["paired"] for r in rows)} paired' if powered else 'Turn on Bluetooth to connect your devices' if adapter else 'Connect an adapter to get started')
        self.power.set_label('Turn off' if powered else 'Turn on')
        self.power.set_sensitive(bool(adapter) and not self.busy)
        self.scan.set_sensitive(powered and not self.busy)
        query = self.search.get_text().casefold()
        rows = [row for row in rows if query in row['name'].casefold() or query in row['address'].casefold()]
        signature = repr(rows) + str(powered)
        if not force and signature == self.signature:
            return
        self.signature = signature
        for child in self.devices.get_children():
            child.destroy()
        for row in rows:
            button = Gtk.Button()
            button.get_style_context().add_class('wifi-network')
            if row['connected']:
                button.get_style_context().add_class('wifi-active')
            body = Gtk.Box(spacing=12)
            icon = Gtk.Image.new_from_icon_name(row['icon'], Gtk.IconSize.DIALOG)
            icon.set_pixel_size(28)
            body.pack_start(icon, False, False, 0)
            text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            name = label(row['name'])
            name.set_max_width_chars(30)
            text.pack_start(name, False, False, 0)
            state = 'Connected' if row['connected'] else 'Paired' if row['paired'] else 'Nearby'
            if row['blocked']:
                state += ' · Blocked'
            text.pack_start(label(state, 'wifi-caption'), False, False, 0)
            body.pack_start(text, True, True, 0)
            if row['battery'] is not None and row['connected']:
                battery = label(str(row['battery']) + '%', 'bt-battery')
                battery.set_tooltip_text('Battery reported by the device')
                body.pack_end(battery, False, False, 0)
            else:
                body.pack_end(label('›', 'muted'), False, False, 0)
            button.add(body)
            button.connect('clicked', lambda _, row=row: self.select(row))
            button.set_sensitive(powered)
            self.devices.pack_start(button, False, False, 0)
        if not rows:
            self.devices.pack_start(label('No matching devices' if query else 'No devices yet · try Scan', 'muted'), False, False, 12)
        self.devices.show_all()

    def select(self, row):
        self.selected = row
        for child in self.detail.get_children():
            child.destroy()
        self.detail.pack_start(label(row['name']), False, False, 0)
        info = row['address'] + (' · Trusted' if row['trusted'] else '')
        if row['rssi'] is not None:
            info += f" · {row['rssi']} dBm"
        self.detail.pack_start(label(info, 'wifi-caption'), False, False, 0)
        controls = Gtk.Box(spacing=8)
        action = Gtk.Button(label='Disconnect' if row['connected'] else 'Connect' if row['paired'] else 'Pair & connect')
        action.get_style_context().add_class('primary')
        action.connect('clicked', lambda _: self.connect_device(row))
        controls.pack_start(action, True, True, 0)
        if row['paired']:
            forget = Gtk.Button(label='Forget…')
            forget.connect('clicked', lambda _: self.confirm_forget(row))
            controls.pack_start(forget, False, False, 0)
        close = Gtk.Button(label='×')
        close.connect('clicked', lambda _: self.detail.hide())
        controls.pack_end(close, False, False, 0)
        self.detail.pack_start(controls, False, False, 0)
        audio = self.data['audio'].get(row['address'].upper()) if row['connected'] else None
        if audio and audio['options']:
            self.detail.pack_start(label('Audio profile', 'wifi-caption'), False, False, 0)
            profiles = Gtk.ComboBoxText()
            for name, description in audio['options']:
                profiles.append(name, description)
            profiles.set_active_id(audio['active'] or '')
            apply = Gtk.Button(label='Apply profile')
            def apply_profile(_):
                value = profiles.get_active_id()
                if value:
                    self.work(lambda: bt.set_profile(audio['name'], value), 'Switching audio profile…')
            apply.connect('clicked', apply_profile)
            self.detail.pack_start(profiles, False, False, 0)
            self.detail.pack_start(apply, False, False, 0)
        self.detail.set_no_show_all(False)
        self.detail.show_all()
        self.detail.set_no_show_all(True)

    def confirm_forget(self, row):
        for child in self.detail.get_children():
            child.destroy()
        self.detail.pack_start(label('Forget ' + row['name'] + '?'), False, False, 0)
        self.detail.pack_start(label('You will need to pair this device again.', 'wifi-caption'), False, False, 0)
        buttons = Gtk.Box(spacing=8)
        for title, action in [('Cancel', lambda _: self.select(row)), ('Forget device', lambda _: self.work(lambda: bt.forget(row), 'Removing device…'))]:
            button = Gtk.Button(label=title)
            button.connect('clicked', action)
            buttons.pack_start(button, True, True, 0)
        self.detail.pack_start(buttons, False, False, 0)
        self.detail.show_all()

    def connect_device(self, row):
        if self.busy:
            return
        if row['blocked']:
            self.status.set_text('This device is blocked. Unblock it in your Bluetooth manager first.')
            return
        if not row['paired'] and not self.agent.ready:
            self.status.set_text('Pairing agent is not ready. Reopen Bluetooth and try again.')
            return
        if not row['paired']:
            self.agent.target = row['path']
        def action():
            if row['connected']:
                bt.disconnect(row['path'])
                return
            if not row['paired']:
                bt.call(row['path'], bt.DEVICE, 'Pair', timeout=90000)
            if not self.stopped.is_set():
                bt.connect(row['path'])
        self.work(action, 'Disconnecting…' if row['connected'] else 'Pairing… watch for a code below' if not row['paired'] else 'Connecting…')

    def prompt(self, method, values):
        if not self.alive:
            return
        for child in self.pairing.get_children():
            child.destroy()
        if method is None:
            self.pairing.hide()
            return
        name = self.selected['name'] if self.selected else 'device'
        self.pairing.pack_start(label('Pair with ' + name), False, False, 0)
        entry = None
        if method in ('RequestPinCode', 'RequestPasskey'):
            self.pairing.pack_start(label('Enter the code shown on the device', 'wifi-caption'), False, False, 0)
            entry = Gtk.Entry()
            entry.set_max_length(16 if method == 'RequestPinCode' else 6)
            self.pairing.pack_start(entry, False, False, 0)
        elif method in ('RequestConfirmation', 'DisplayPasskey', 'DisplayPinCode'):
            code = str(values[1]) if method == 'DisplayPinCode' else f'{values[1]:06d}'
            self.pairing.pack_start(label(code, 'wifi-name'), False, False, 0)
            self.pairing.pack_start(label('Does this code match your device?' if method == 'RequestConfirmation' else 'Type this code on the device, then press Enter.', 'wifi-caption'), False, False, 0)
        else:
            self.pairing.pack_start(label('Allow this device to pair or use its Bluetooth service?', 'wifi-caption'), False, False, 0)
        buttons = Gtk.Box(spacing=8)
        def answer(accepted):
            try:
                self.agent.answer(method, accepted, entry.get_text() if entry else '')
                if entry:
                    entry.set_text('')
                self.pairing.hide()
                if not accepted and self.agent.target:
                    target = self.agent.target
                    threading.Thread(target=self.cancel_pair, args=(target,), daemon=True).start()
            except ValueError as error:
                self.status.set_text(str(error))
        cancel = Gtk.Button(label='Cancel')
        cancel.connect('clicked', lambda _: answer(False))
        buttons.pack_start(cancel, True, True, 0)
        if not method.startswith('Display'):
            accept = Gtk.Button(label='Confirm')
            accept.get_style_context().add_class('primary')
            accept.connect('clicked', lambda _: answer(True))
            buttons.pack_start(accept, True, True, 0)
            if entry:
                entry.connect('activate', lambda _: answer(True))
        self.pairing.pack_start(buttons, False, False, 0)
        self.pairing.set_no_show_all(False)
        self.pairing.show_all()
        self.pairing.set_no_show_all(True)
        if entry:
            entry.grab_focus()

    @staticmethod
    def cancel_pair(target):
        try:
            bt.call(target, bt.DEVICE, 'CancelPairing')
        except GLib.Error:
            pass
