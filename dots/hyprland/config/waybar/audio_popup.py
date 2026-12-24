"""A responsive audio mixer with coalesced, serialized volume writes."""
import threading
from gi.repository import Gtk, GLib, Pango
import audio_mixer as audio
from wifi_popup import label


class AudioPanel:
    def __init__(self, box, app=None, *, compact=False, capture=False, streams_page=None):
        self.capture = capture
        self.endpoint, self.stream = ('source', 'source-output') if capture else ('sink', 'sink-input')
        self.compact = compact
        self.app = app
        self.alive = True
        self.busy = False
        self.pending = {}
        self.debounce = None
        self.dragging = set()
        self.data = None
        self.rows = {}
        self.topology = None
        self.output_names = None
        box.set_size_request(400 if compact else 490, -1)
        hero = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        hero.get_style_context().add_class('audio-hero')
        heading = Gtk.Box(spacing=16)
        self.icon = Gtk.Image.new_from_icon_name('audio-volume-high-symbolic', Gtk.IconSize.DIALOG)
        self.icon.set_pixel_size(42)
        heading.pack_start(self.icon, False, False, 4)
        self.percent = label('—', 'volume-value')
        heading.pack_start(self.percent, True, True, 0)
        self.mute = Gtk.Button(label='Mute')
        self.mute.connect('clicked', self.toggle_master)
        heading.pack_end(self.mute, False, False, 0)
        hero.pack_start(heading, False, False, 0)
        self.output_title = label('Loading audio…', 'muted')
        hero.pack_start(self.output_title, False, False, 0)
        self.master = self.slider(('master',), self.master_changed)
        hero.pack_start(self.master, False, False, 0)
        box.pack_start(hero, False, False, 0)
        output_row = Gtk.Box(spacing=8)
        self.outputs = Gtk.ComboBoxText()
        self.outputs.set_hexpand(True)
        if compact:
            self.output_title.set_max_width_chars(44)
            self.outputs.connect('changed', lambda combo: combo.set_tooltip_text(combo.get_active_text()))
            cell = self.outputs.get_cells()[0]
            cell.set_property('ellipsize', Pango.EllipsizeMode.MIDDLE)
            cell.set_property('max-width-chars', 34)
        output_row.pack_start(self.outputs, True, True, 0)
        self.use_output = Gtk.Button(label='Use input' if capture else 'Use output')
        self.use_output.connect('clicked', self.change_output)
        output_row.pack_end(self.use_output, False, False, 0)
        box.pack_start(output_row, False, False, 0)
        self.move_apps = Gtk.CheckButton(label='Move playing apps from the previous output')
        self.move_apps.set_active(True)
        if not capture:
            box.pack_start(self.move_apps, False, False, 0)
        if streams_page is None:
            box.pack_start(label('Microphone streams' if capture else 'Applications', 'section'), False, False, 0)
        scroll = Gtk.ScrolledWindow()
        self.scroll = scroll
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(100)
        scroll.set_max_content_height(190 if compact else 320)
        scroll.set_propagate_natural_height(True)
        self.apps_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        scroll.add(self.apps_box)
        stream_host = box if streams_page is None else streams_page
        stream_host.pack_start(scroll, True, True, 0)
        self.status = Gtk.Label(xalign=0, wrap=True)
        self.status.set_max_width_chars(45 if compact else 55)
        self.status.get_style_context().add_class('muted')
        box.pack_start(self.status, False, False, 0)
        self.syncing = False
        self.master.set_sensitive(False)
        self.mute.set_sensitive(False)
        box.connect('destroy', self.stop)
        self.timer = GLib.timeout_add_seconds(2, self.poll)
        self.pump()

    def slider(self, key, callback):
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 150, 1)
        scale.set_draw_value(False)
        scale.add_mark(100, Gtk.PositionType.BOTTOM, None)
        scale.connect('button-press-event', lambda *_: self.dragging.add(key) or False)
        scale.connect('button-release-event', lambda *_: self.dragging.discard(key) or False)
        scale.connect('value-changed', callback)
        return scale

    def queue(self, key, task):
        self.pending[key] = task
        if self.debounce:
            GLib.source_remove(self.debounce)
        self.debounce = GLib.timeout_add(70, self.flush)

    def flush(self):
        self.debounce = None
        self.pump()
        return False

    def pump(self):
        if self.busy or (not self.alive and not self.pending):
            return
        self.busy = True
        tasks = list(self.pending.values())
        self.pending.clear()
        if self.app:
            self.app.hold()
        def worker():
            error = None
            for task in tasks:
                try:
                    task()
                except (ValueError, RuntimeError) as exc:
                    error = str(exc)
            try:
                snapshot = audio.input_snapshot if self.capture else audio.snapshot
                data = snapshot() if self.alive else None
            except (ValueError, RuntimeError) as exc:
                data = None
                error = str(exc)
            GLib.idle_add(self.received, data, error)
        threading.Thread(target=worker, daemon=True).start()

    def received(self, data, error):
        self.busy = False
        if self.alive:
            if error:
                self.status.set_text(error)
            elif data:
                amplified = data['default'] and (data['default']['volume'] or 0) > 100
                self.status.set_text('Above 100% amplifies audio' if amplified else
                                     '' if self.compact else 'Only apps with playback streams appear here')
            if self.compact:
                self.status.set_visible(bool(self.status.get_text()))
            if data:
                self.render(data)
        # Flush the last slider position even if the popup closed while a write was running.
        if self.pending:
            self.pump()
        if self.app:
            self.app.release()
        return False

    def poll(self):
        if not self.alive:
            return False
        if not self.busy and not self.pending and not self.dragging:
            self.pump()
        return True

    def stop(self, *_):
        self.alive = False
        GLib.source_remove(self.timer)
        if self.debounce:
            GLib.source_remove(self.debounce)
            self.debounce = None
        if self.pending:
            self.pump()

    def master_changed(self, scale):
        if self.syncing or not self.data or not self.data['default']:
            return
        row = self.data['default']
        value = round(scale.get_value())
        self.percent.set_text(f'{value}%')
        self.queue(('master',), lambda: audio.set_volume(self.endpoint, row['name'], value))

    def toggle_master(self, *_):
        if self.data and self.data['default']:
            row = self.data['default']
            self.queue(('master-mute',), lambda: audio.set_mute(self.endpoint, row['name'], not row['mute']))

    def change_output(self, *_):
        name = self.outputs.get_active_id()
        move = self.move_apps.get_active()
        if name:
            self.queue(('output',), lambda: audio.set_input(name) if self.capture else audio.set_output(name, move))

    def app_changed(self, scale, ident):
        if self.syncing:
            return
        value = round(scale.get_value())
        self.rows[ident]['percent'].set_text(f'{value}%')
        self.queue(('app', ident), lambda: audio.set_volume(self.stream, ident, value))

    def app_mute(self, _, ident):
        row = next((r for r in self.data['apps'] if r['index'] == ident), None)
        if row:
            self.queue(('mute', ident), lambda: audio.set_mute(self.stream, ident, not row['mute']))

    def output_label(self, row):
        return row['title']

    def render(self, data):
        previous = self.data and self.data['default']
        self.data = data
        if self.compact:
            self.scroll.set_min_content_height(90 if data['apps'] else 40)
        else:
            self.scroll.set_min_content_height(min(300, max(100, len(data['apps']) * 104)))
        self.syncing = True
        try:
            main = data['default']
            self.master.set_sensitive(bool(main and main['volume'] is not None))
            self.mute.set_sensitive(main is not None)
            if ('master',) not in self.dragging and ('master',) not in self.pending:
                value = main['volume'] if main else None
                self.master.set_value(value or 0)
                self.percent.set_text(f'{value}%' if value is not None else '—')
            self.output_title.set_text(main['title'] if main else ('No microphone available' if self.capture else 'No audio output available'))
            self.output_title.set_tooltip_text(self.output_title.get_text())
            muted = main and main['mute']
            self.mute.set_label('Unmute' if muted else 'Mute')
            prefix = 'microphone-sensitivity' if self.capture else 'audio-volume'
            self.icon.set_from_icon_name(prefix + ('-muted-symbolic' if muted else '-high-symbolic'), Gtk.IconSize.DIALOG)
            names = [(row['name'], self.output_label(row)) for row in data['outputs']]
            selected = self.outputs.get_active_id()
            if names != self.output_names:
                self.output_names = names
                self.outputs.remove_all()
                for name, title in names:
                    self.outputs.append(name, title)
                if not self.outputs.set_active_id(selected or '') and main:
                    self.outputs.set_active_id(main['name'])
            if main and (not previous or previous['name'] != main['name']):
                self.outputs.set_active_id(main['name'])
            self.use_output.set_sensitive(bool(names))
            topology = [(r['index'], r['name'], r['title'], r['icon']) for r in data['apps']]
            if topology != self.topology and not self.dragging:
                self.topology = topology
                self.rows.clear()
                for child in self.apps_box.get_children():
                    child.destroy()
                for row in data['apps']:
                    ident = row['index']
                    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                    card.get_style_context().add_class('audio-app')
                    line = Gtk.Box(spacing=10)
                    icon = Gtk.Image.new_from_icon_name(row['icon'], Gtk.IconSize.LARGE_TOOLBAR)
                    if self.compact:
                        icon.set_pixel_size(28)
                    line.pack_start(icon, False, False, 0)
                    titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                    name = label(row['name']);name.set_max_width_chars(30)
                    title = label(row['title'], 'wifi-caption');title.set_max_width_chars(38)
                    titles.pack_start(name, False, False, 0);titles.pack_start(title, False, False, 0)
                    line.pack_start(titles, True, True, 0)
                    percent = label('', 'audio-app-percent')
                    line.pack_start(percent, False, False, 0)
                    mute = Gtk.Button(label='Mute')
                    mute.get_style_context().add_class('audio-app-mute')
                    mute.connect('clicked', self.app_mute, ident)
                    line.pack_end(mute, False, False, 0)
                    card.pack_start(line, False, False, 0)
                    scale = self.slider(('app', ident), lambda scale, ident=ident: self.app_changed(scale, ident))
                    scale.get_style_context().add_class('audio-app-scale')
                    card.pack_start(scale, False, False, 0)
                    self.rows[ident] = dict(scale=scale, percent=percent, mute=mute)
                    self.apps_box.pack_start(card, False, False, 0)
                if not data['apps']:
                    hint = 'No microphone streams.' if self.capture else 'Start music or a video to control its volume here.'
                    self.apps_box.pack_start(label(hint, 'muted'), False, False, 16)
                self.apps_box.show_all()
            for row in data['apps']:
                controls = self.rows.get(row['index'])
                if not controls:
                    continue
                key = ('app', row['index'])
                if key not in self.dragging and key not in self.pending:
                    controls['scale'].set_value(row['volume'] or 0)
                    controls['percent'].set_text(f"{row['volume']}%" if row['volume'] is not None else '—')
                controls['scale'].set_sensitive(row['writable'] and row['volume'] is not None)
                controls['mute'].set_label('Unmute' if row['mute'] else 'Mute')
        finally:
            self.syncing = False
