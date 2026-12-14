"""Battery charge, remaining-time estimates and explicit power-profile selection."""
import threading
from gi.repository import Gtk, GLib
import battery_status as battery
import palettes
from wifi_popup import label

PROFILES = [('power-saver', 'Power saver', 'Longer battery life'), ('balanced', 'Balanced', 'Everyday use'), ('performance', 'Performance', 'Maximum speed')]


class BatteryPanel:
    def __init__(self, box):
        self.alive = True
        self.busy = False
        self.data = None
        self.colors = palettes.PALETTES[palettes.selected()]
        box.set_size_request(490, -1)
        hero = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        hero.get_style_context().add_class('battery-hero')
        row = Gtk.Box(spacing=16)
        self.gauge = Gtk.DrawingArea()
        self.gauge.set_size_request(100, 66)
        self.gauge.connect('draw', self.draw_gauge)
        row.pack_start(self.gauge, False, False, 0)
        self.percent = label('—', 'volume-value')
        row.pack_start(self.percent, True, True, 0)
        hero.pack_start(row, False, False, 0)
        self.estimate = label('Reading battery…', 'battery-estimate')
        self.state = label('', 'muted')
        hero.pack_start(self.estimate, False, False, 0)
        hero.pack_start(self.state, False, False, 0)
        box.pack_start(hero, False, False, 0)
        metrics = Gtk.Box(spacing=8, homogeneous=True)
        self.metrics = {}
        for key, title in [('rate', 'Battery draw'), ('health', 'Health'), ('capacity', 'Full capacity')]:
            column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            column.get_style_context().add_class('battery-metric')
            caption = label(title, 'wifi-caption')
            value = label('—', 'battery-value')
            column.pack_start(caption, False, False, 0)
            column.pack_start(value, False, False, 0)
            metrics.pack_start(column, True, True, 0)
            self.metrics[key] = (caption, value)
        box.pack_start(metrics, False, False, 0)
        box.pack_start(label('Power mode', 'section'), False, False, 0)
        modes = Gtk.Box(spacing=6, homogeneous=True)
        self.buttons = {}
        for key, title, description in PROFILES:
            button = Gtk.Button()
            button.get_style_context().add_class('battery-profile')
            column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
            column.pack_start(label(title), False, False, 0)
            column.pack_start(label(description, 'wifi-caption'), False, False, 0)
            button.add(column)
            button.set_sensitive(False)
            button.connect('clicked', lambda _, key=key: self.refresh(key))
            modes.pack_start(button, True, True, 0)
            self.buttons[key] = button
        box.pack_start(modes, False, False, 0)
        self.profile_note = Gtk.Label(xalign=0, wrap=True)
        self.profile_note.set_max_width_chars(55)
        self.profile_note.get_style_context().add_class('muted')
        box.pack_start(self.profile_note, False, False, 0)
        details = Gtk.Expander(label='Battery details')
        self.details = Gtk.Label(xalign=0, wrap=True, selectable=True)
        self.details.set_max_width_chars(55)
        self.details.set_margin_top(10)
        details.add(self.details)
        box.pack_start(details, False, False, 0)
        self.status = Gtk.Label(xalign=0, wrap=True)
        self.status.set_max_width_chars(55)
        self.status.get_style_context().add_class('muted')
        box.pack_start(self.status, False, False, 0)
        self.timer = GLib.timeout_add_seconds(15, self.poll)
        box.connect('destroy', self.stop)
        self.refresh()

    def stop(self, *_):
        self.alive = False
        GLib.source_remove(self.timer)

    def poll(self):
        if self.alive:
            self.refresh()
        return self.alive

    def refresh(self, profile=None):
        if self.busy:
            return
        self.busy = True
        if profile:
            self.status.set_text('Changing power mode…')
        for button in self.buttons.values():
            button.set_sensitive(False)
        def worker():
            error = None
            try:
                if profile:
                    battery.set_profile(profile)
            except (ValueError, RuntimeError) as exc:
                error = str(exc)
            try:
                data = battery.snapshot()
            except (ValueError, TypeError, KeyError) as exc:
                data = None
                error = 'Battery data unavailable'
            GLib.idle_add(self.received, data, error)
        threading.Thread(target=worker, daemon=True).start()

    def received(self, data, error):
        if not self.alive:
            return False
        self.busy = False
        if data:
            self.data = data
        if not self.data:
            self.status.set_text(error or 'Power information unavailable')
            return False
        info = self.data['battery']
        profiles = self.data['profiles']
        percentage = info['percentage'] if info and info['present'] else None
        self.percent.set_text(f'{percentage:.0f}%' if percentage is not None else '—')
        if not info or not info['present']:
            self.estimate.set_text('Battery unavailable' if not info else 'No battery detected')
            self.state.set_text(self.data.get('error') or 'Power profiles are still available on supported systems')
        else:
            state = info['state']
            if state in (1, 2):
                self.estimate.set_text(('≈ ' + info['time'] + (' remaining' if state == 2 else ' until full')) if info['time'] else 'Calculating remaining time…')
            else:
                self.estimate.set_text(info['status'])
            self.state.set_text(info['status'] + (' · Battery power' if info['on_battery'] else ' · Plugged in'))
        def value(key, suffix, digits=1):
            number = info.get(key) if info and info['present'] else None
            return f'{number:.{digits}f}{suffix}' if number is not None else '—'
        self.metrics['rate'][0].set_text('Charging power' if info and info['state'] == 1 else 'Battery draw')
        self.metrics['rate'][1].set_text(value('rate', ' W'))
        self.metrics['health'][1].set_text(value('health', '%', 0))
        self.metrics['health'][1].set_tooltip_text('Current full capacity compared with design capacity')
        self.metrics['capacity'][1].set_text(value('full', ' Wh'))
        for key, button in self.buttons.items():
            available = bool(profiles and key in profiles['available'] and not (key == 'performance' and profiles['inhibited']))
            button.set_sensitive(available)
            context = button.get_style_context()
            if profiles and profiles['active'] == key:
                context.add_class('battery-profile-active')
            else:
                context.remove_class('battery-profile-active')
            button.set_tooltip_text('Active power mode' if profiles and profiles['active'] == key else 'Select this mode' if available else 'Not available on this system')
        if not profiles:
            self.profile_note.set_text('Power modes require power-profiles-daemon or a compatible service.')
        else:
            active = next((title for key, title, _ in PROFILES if key == profiles['active']), profiles['active'])
            reason = profiles['inhibited'] or profiles['degraded']
            reason = {'lap-detected':'Device is on a lap', 'high-operating-temperature':'High operating temperature'}.get(reason, reason.replace('-', ' '))
            note = 'Current mode: ' + active
            if reason:
                note += ' · Performance limited: ' + reason
            if profiles['holds']:
                note += f" · {profiles['holds']} application request(s)"
            self.profile_note.set_text(note)
        lines = []
        if info and info['present']:
            if info['energy'] is not None:
                lines.append(f"Stored energy  {info['energy']:.1f} Wh")
            for index, cell in enumerate(info['batteries']):
                lines.append(str(cell.get('Model') or cell.get('NativePath') or f'Battery {index+1}'))
                full = battery.number(cell.get('EnergyFull'), True)
                design = battery.number(cell.get('EnergyFullDesign'), True)
                if full and design:
                    lines.append(f'  Full / design  {full:.1f} / {design:.1f} Wh')
                cycles = battery.number(cell.get('ChargeCycles'))
                if cycles is not None:
                    lines.append(f'  Charge cycles  {int(cycles)}')
                voltage = battery.number(cell.get('Voltage'), True)
                if voltage:
                    lines.append(f'  Voltage  {voltage:.2f} V')
                if cell.get('ChargeThresholdEnabled'):
                    end = battery.number(cell.get('ChargeEndThreshold'), True)
                    if end:
                        lines.append(f'  Charging limit  {end:.0f}%')
        self.details.set_text('\n'.join(lines) or 'No additional battery data')
        self.status.set_text(error or 'Remaining time is an estimate and changes with workload.')
        self.gauge.queue_draw()
        return False

    def draw_gauge(self, widget, cr):
        from popups import rounded_rect, rgb
        info = self.data.get('battery') if self.data else None
        value = info['percentage'] / 100 if info and info['percentage'] is not None else 0
        cr.set_source_rgb(*rgb(self.colors[3]));cr.set_line_width(3)
        rounded_rect(cr, 4, 12, 82, 44, 12);cr.stroke()
        rounded_rect(cr, 90, 25, 6, 18, 3);cr.fill()
        if value > 0:
            rounded_rect(cr, 10, 18, max(2, 70*value), 32, min(7, 35*value));cr.fill()
        if info and info['state'] == 1:
            cr.set_source_rgb(*rgb(self.colors[1]))
            cr.move_to(48, 20);cr.line_to(35, 36);cr.line_to(44, 36)
            cr.line_to(40, 49);cr.line_to(55, 31);cr.line_to(46, 31);cr.close_path();cr.fill()
        return False
