"""Theme-tinted G435 turntable, USB output details and the shared playback mixer."""
import math
from pathlib import Path
import re
import threading

import cairo
from gi.repository import GdkPixbuf, GLib, Gtk

from audio_popup import AudioPanel
from headset_view import HeadsetView
from wifi_popup import label
from wireless_battery import G435_IDS, g435, g435_output


def audio_format(spec):
    match = re.fullmatch(r'\S+ (\d+)ch (\d+)Hz', spec or '')
    if not match:
        return '—'
    channels, rate = match.groups()
    layout = {'1': 'Mono', '2': 'Stereo'}.get(channels, f'{channels} channels')
    return f'{layout} · {int(rate) / 1000:g} kHz'


def detail(box, icon, caption, value='—'):
    row = Gtk.Box(spacing=12)
    symbol = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.LARGE_TOOLBAR)
    symbol.set_pixel_size(20)
    symbol.get_style_context().add_class('headset-symbol')
    row.pack_start(symbol, False, False, 0)
    titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    titles.pack_start(label(caption, 'muted'), False, False, 0)
    text = label(value, 'headset-detail')
    titles.pack_start(text, False, False, 0)
    row.pack_start(titles, True, True, 0)
    box.pack_start(row, False, False, 0)
    return text


class HeadsetCard(AudioPanel):
    def __init__(self, window, box, close, monitor):
        self.window = window
        self.charge_timer = None
        self.level = None
        geometry = monitor.get_geometry() if monitor else None
        width, height = (geometry.width, geometry.height) if geometry else (1280, 800)
        narrow = width < 1040
        # Reserve space for the device details and, on wide displays, the mixer.
        side_space = 340 if narrow else 750
        self.size = max(300, min(424, width - side_space, height - 160))
        box.get_style_context().add_class('headset-panel')
        device = Gtk.Box(spacing=24, valign=Gtk.Align.CENTER)
        info = self.information()
        if width >= 620:
            device.pack_start(info, True, True, 0)
        else:
            device.set_halign(Gtk.Align.CENTER)
        device.pack_start(self.turntable(), False, False, 0)
        mixer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        toolbar = Gtk.Box(spacing=8)
        toolbar.pack_end(close, False, False, 0)
        if narrow:
            pages = Gtk.Stack()
            pages.add_titled(device, 'device', 'G435')
            if width < 620:
                pages.add_titled(info, 'info', 'Details')
            pages.add_titled(mixer, 'mixer', 'Sound')
            switcher = Gtk.StackSwitcher(stack=pages)
            switcher.get_style_context().add_class('headset-tabs')
            toolbar.pack_start(switcher, False, False, 0)
            box.pack_start(toolbar, False, False, 0)
            box.pack_start(pages, True, True, 0)
        else:
            columns = Gtk.Box(spacing=32)
            columns.pack_start(device, True, True, 0)
            columns.pack_start(mixer, False, False, 0)
            box.pack_start(columns, True, True, 0)
            toolbar.pack_start(label('Sound', 'battery-estimate'), True, True, 0)
            mixer.pack_start(toolbar, False, False, 0)
        super().__init__(mixer, window.get_application(), compact=True)
        self.scroll.set_max_content_height(max(100, min(190, height - 470)))
        self.refresh()

    def information(self):
        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20, valign=Gtk.Align.CENTER)
        info.set_size_request(208, -1)
        info.set_margin_start(16)
        title = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        title.pack_start(label('Logitech', 'battery-estimate'), False, False, 0)
        title.pack_start(label('G435', 'headset-name'), False, False, 0)
        info.pack_start(title, False, False, 0)
        detail(info, 'network-wireless-symbolic', 'USB receiver', 'LIGHTSPEED')
        self.connection = detail(info, 'audio-headphones-symbolic', 'Output', 'Loading…')
        self.format = detail(info, 'audio-x-generic-symbolic', 'Audio format')
        self.shortcut = Gtk.Button(label='Use G435')
        self.shortcut.get_style_context().add_class('primary')
        self.shortcut.set_no_show_all(True)
        self.shortcut.connect('clicked', self.use_headset)
        info.pack_start(self.shortcut, False, False, 0)
        return info

    def turntable(self):
        stage = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, valign=Gtk.Align.CENTER)
        dial = Gtk.Overlay()
        self.preview = Gtk.Stack()
        self.preview.set_size_request(self.size, self.size)
        self.preview.connect('draw', self.draw_dial)
        view = HeadsetView(self.fallback)
        self.preview.add_named(view, 'model')
        dial.add(self.preview)
        self.battery = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER, valign=Gtk.Align.END)
        self.battery.get_style_context().add_class('headset-charge')
        self.battery_icon = Gtk.Image.new_from_icon_name('battery-missing-symbolic', Gtk.IconSize.MENU)
        self.battery.pack_start(self.battery_icon, False, False, 0)
        self.charge = Gtk.Label(label='—')
        self.battery.pack_start(self.charge, False, False, 0)
        dial.add_overlay(self.battery)
        stage.pack_start(dial, False, False, 0)
        self.hint = Gtk.Label(label='Drag to rotate  ·  Scroll to zoom  ·  Double-click to reset')
        self.hint.get_style_context().add_class('wifi-caption')
        stage.pack_start(self.hint, False, False, 0)
        return stage

    def draw_dial(self, widget, cr):
        style = widget.get_style_context()
        found, color = style.lookup_color('primary')
        if not found:
            color = style.get_color(style.get_state())
        rgb = color.red, color.green, color.blue
        cr.save()
        cr.translate(widget.get_allocated_width() / 2, widget.get_allocated_height() / 2)
        radius = self.size * .44
        glow = cairo.RadialGradient(0, -radius * .35, 0, 0, 0, radius)
        glow.add_color_stop_rgba(0, *rgb, .36)
        glow.add_color_stop_rgba(.75, *rgb, .14)
        glow.add_color_stop_rgba(1, *rgb, .07)
        cr.set_source(glow)
        cr.arc(0, 0, radius, 0, math.tau)
        cr.fill()
        # The opening at six o'clock leaves room for the numeric reading.
        gap = math.asin(60 / radius)
        start = math.pi / 2 + gap
        sweep = math.tau - 2 * gap
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_width(9)
        cr.set_source_rgba(*rgb, .15)
        cr.arc(0, 0, radius + 14, start, start + sweep)
        cr.stroke()
        if self.level:
            cr.set_source_rgb(*rgb)
            cr.arc(0, 0, radius + 14, start, start + sweep * self.level / 100)
            cr.stroke()
        cr.restore()
        return False

    def fallback(self):
        # Switch after GLArea realization, not during GTK's show_all traversal.
        GLib.idle_add(self.show_image)

    def show_image(self):
        if self.alive and not self.preview.get_child_by_name('image'):
            path = Path(__file__).with_name('g435.png')
            size = int(self.size * .72)
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), size, size, True)
            self.preview.add_named(Gtk.Image.new_from_pixbuf(pixbuf), 'image')
            self.preview.show_all()
            self.preview.set_visible_child_name('image')
            self.hint.set_text('Logitech G435 LIGHTSPEED')

    def use_headset(self, *_):
        output = g435_output(self.data)
        if output and self.outputs.set_active_id(output['name']):
            self.change_output()

    def output_label(self, row):
        if row.get('usb_id') in G435_IDS:
            return row['title'].replace('G435 Wireless Gaming Headset', 'G435')
        return super().output_label(row)

    def render(self, data):
        super().render(data)
        output = g435_output(data)
        active = output is not None and output == data['default']
        self.shortcut.set_visible(bool(output and not active))
        self.output_title.set_visible(not active)
        status = 'Available' if output else 'Unavailable'
        if active:
            status = 'Default output'
            if output['mute']:
                status = 'Muted'
            elif output['state'] == 'RUNNING':
                status = 'Playing'
        self.connection.set_text(status)
        self.format.set_text(audio_format(output.get('sample_spec') if output else None))

    def stop(self, *_):
        super().stop()
        if self.charge_timer:
            GLib.source_remove(self.charge_timer)

    def refresh(self):
        # A sampler on another monitor may still be holding the file lock.
        def read():
            GLib.idle_add(self.update_charge, g435(cache_only=True))

        self.charge_timer = None
        threading.Thread(target=read, daemon=True).start()
        return False

    def update_charge(self, sample):
        if not self.alive:
            return False
        if sample is None:
            self.window.destroy()  # Receiver removed.
            return False
        level, note = sample
        self.level = level
        self.preview.queue_draw()
        text = '—' if level is None else f'{level}%'
        state = 'missing'
        if level is not None:
            for limit, icon in ((15, 'caution'), (35, 'low'), (75, 'good'), (100, 'full')):
                if level <= limit:
                    state = icon
                    break
        self.battery_icon.set_from_icon_name(f'battery-{state}-symbolic', Gtk.IconSize.MENU)
        self.charge.set_text(text)
        self.battery.set_tooltip_text(f'Battery: {text} · {note}')
        self.battery.get_accessible().set_name(f'G435 battery: {text}')
        self.charge_timer = GLib.timeout_add_seconds(15, self.refresh)
        return False
