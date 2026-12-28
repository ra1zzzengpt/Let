"""Shared, palette-driven device card for the two Let Pixel updaters."""
import math
from pathlib import Path

import cairo
from gi.repository import Gdk, GLib, Gtk, Pango


def studio_css():
    return Path(__file__).with_name('studio.css').read_text()


def styled(widget, *classes):
    for name in classes:
        widget.get_style_context().add_class(name)
    return widget


def set_selected(buttons, active_key):
    for key, btn in buttons.items():
        ctx = btn.get_style_context()
        if key == active_key:
            ctx.add_class('selected')
        else:
            ctx.remove_class('selected')


def draw_dial(cr, width, height, rgb, level):
    """Leave the six o'clock sector open for the battery readout."""
    radius = min(width, height) / 2 - 7
    if radius <= 0:
        return
    cr.save()
    cr.translate(width / 2, height / 2)
    glow = cairo.RadialGradient(0, -radius * .32, 0, 0, 0, radius)
    for stop, alpha in ((0, .38), (.72, .12), (1, .05)):
        glow.add_color_stop_rgba(stop, *rgb, alpha)
    cr.set_source(glow)
    cr.arc(0, 0, radius, 0, math.tau)
    cr.fill()

    gap = math.asin(min(.72, 58 / radius))
    start = math.pi / 2 + gap
    sweep = math.tau - 2 * gap
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    for i in range(41):
        a = start + sweep * i / 40
        outer = radius - 10
        inner = outer - (7 if i % 5 == 0 else 3)
        cr.set_source_rgba(*rgb, .42 if i % 5 == 0 else .2)
        cr.set_line_width(1.6)
        cr.move_to(inner * math.cos(a), inner * math.sin(a))
        cr.line_to(outer * math.cos(a), outer * math.sin(a))
        cr.stroke()
    cr.set_line_width(7)
    cr.set_source_rgba(*rgb, .16)
    cr.arc(0, 0, radius, start, start + sweep)
    cr.stroke()
    if level:
        cr.set_source_rgb(*rgb)
        cr.arc(0, 0, radius, start, start + sweep * level / 100)
        cr.stroke()
    cr.restore()


class DeviceStudio(Gtk.Box):
    def __init__(self, view_class, *, preview, model, link, specs, poses, finishes,
                 swatches, accent, finish='Obsidian', on_finish=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        styled(self, 'studio-card')
        self.set_size_request(392, -1)
        self.model, self.specs = model, specs
        self.level = None
        self.accent = self._rgb(accent)
        top = Gtk.Box(spacing=8)
        self.title = styled(Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END), 'studio-title')
        top.pack_start(self.title, True, True, 0)
        top.pack_end(styled(Gtk.Label(label=link, valign=Gtk.Align.CENTER), 'studio-link'), False, False, 0)
        self.pack_start(top, False, False, 0)

        # Keep the dial out of the expensive GL frame cache. Only redraw it on charge changes.
        dial = Gtk.Overlay()
        self.backdrop = Gtk.DrawingArea()
        self.backdrop.set_size_request(340, 272)
        self.backdrop.connect('draw', self._draw)
        dial.add(self.backdrop)
        self.stack = Gtk.Stack(margin_top=10, margin_bottom=30)
        self.view = view_class(lambda: GLib.idle_add(self._show_fallback, priority=GLib.PRIORITY_HIGH_IDLE))
        self.stack.add_named(self.view, 'model')
        image = Gtk.DrawingArea()
        image.connect('draw', self._draw_preview, Path(__file__).with_name(preview))
        self.stack.add_named(image, 'image')
        dial.add_overlay(self.stack)
        self.battery = styled(Gtk.Box(spacing=5, halign=Gtk.Align.CENTER, valign=Gtk.Align.END), 'studio-charge')
        self.icon = Gtk.Image()
        self.charge = Gtk.Label()
        self.battery.add(self.icon)
        self.battery.add(self.charge)
        dial.add_overlay(self.battery)
        self.pack_start(dial, True, True, 0)

        info = styled(Gtk.Box(homogeneous=True, spacing=4), 'studio-info')
        self.fields = []
        for _ in specs:
            cell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            label = styled(Gtk.Label(), 'hint-text')
            value = styled(Gtk.Label(ellipsize=Pango.EllipsizeMode.END), 'studio-value')
            cell.add(label)
            cell.add(value)
            info.pack_start(cell, True, True, 0)
            self.fields.append((label, value))
        self.pack_start(info, False, False, 0)
        self.update_device(None)

        self.poses = styled(Gtk.Box(homogeneous=True, spacing=3), 'pill-tabs')
        self.pose_buttons = {}
        for key, text in poses:
            btn = Gtk.Button(label=text)
            btn.connect('clicked', lambda _, k=key: self.select_pose(k))
            self.poses.pack_start(btn, True, True, 0)
            self.pose_buttons[key] = btn
        set_selected(self.pose_buttons, poses[0][0])
        self.pack_start(self.poses, False, False, 0)

        self.finishes = Gtk.Box(spacing=7)
        self.finish = styled(Gtk.Label(xalign=0), 'studio-value')
        self.finishes.pack_start(self.finish, True, True, 4)
        self.finish_buttons = {}
        self.finish_ids = dict(finishes)
        self.on_finish = on_finish
        for name in self.finish_ids:
            button = styled(Gtk.Button(), 'studio-swatch')
            button.set_tooltip_text(name)
            button.get_accessible().set_name(name)
            dot = Gtk.DrawingArea()
            dot.set_size_request(24, 24)
            dot.connect('draw', self._swatch, self._rgb(swatches[name] or accent))
            button.add(dot)
            button.connect('clicked', lambda _, n=name: self._select_finish(n))
            self.finishes.pack_start(button, False, False, 0)
            self.finish_buttons[name] = button
        self._select_finish(finish, save=False)
        self.pack_start(self.finishes, False, False, 0)

    @staticmethod
    def _draw_preview(widget, cr, path):
        # Pre-rendered using each app's own fragment shader and default camera.
        if not hasattr(widget, '_preview'):
            widget._preview = cairo.ImageSurface.create_from_png(str(path))
        image = widget._preview
        w, h = widget.get_allocated_width(), widget.get_allocated_height()
        size = min(w, h)
        cr.translate((w - size) / 2, (h - size) / 2)
        cr.scale(size / image.get_width(), size / image.get_height())
        cr.set_source_surface(image)
        cr.paint()

    def _show_fallback(self):
        self.stack.set_visible_child_name('image')
        self.poses.set_sensitive(False)
        self.finishes.set_sensitive(False)
        self.finish.set_text('Static preview')
        return False

    @staticmethod
    def _rgb(value):
        color = Gdk.RGBA()
        color.parse(value)
        return color.red, color.green, color.blue

    @staticmethod
    def _swatch(widget, cr, rgb):
        cr.arc(widget.get_allocated_width() / 2, widget.get_allocated_height() / 2, 10, 0, math.tau)
        cr.set_source_rgb(*rgb)
        cr.fill_preserve()
        cr.set_source_rgba(1, 1, 1, .25)
        cr.set_line_width(1)
        cr.stroke()

    def _draw(self, widget, cr):
        draw_dial(cr, widget.get_allocated_width(), widget.get_allocated_height(), self.accent, self.level)

    def select_pose(self, key):
        set_selected(self.pose_buttons, key)
        self.view.set_pose(key, animate=True)

    def _select_finish(self, name, save=True):
        set_selected(self.finish_buttons, name)
        self.finish.set_text(name)
        self.view.set_finish(self.finish_ids[name])
        if save and self.on_finish:
            self.on_finish(name)

    def update_device(self, details):
        # Preview hardware specs are not live readings. Never retain a previous device's data.
        model = (details.model if details else '') or self.model
        self.title.set_text(model.removeprefix('Google '))
        self.title.set_tooltip_text(model)
        facts = self.specs
        if details:
            system = ' · '.join(filter(None, (details.android_version,
                                              f'API {details.sdk_int}' if details.sdk_int else '')))
            facts = (('Android', system), ('Security patch', details.security_patch),
                     ('Codename', details.device_codename))
        for (label, value), (caption, text) in zip(self.fields, facts):
            label.set_text(caption)
            value.set_text(text or '—')
            value.set_tooltip_text(text or None)

        level = details.battery_level if details else None
        if level != self.level:
            self.level = level
            self.backdrop.queue_draw()
        charging = bool(details and details.charging)
        if level is None:
            icon = 'missing'
        else:
            icon = next(name for limit, name in ((15, 'caution'), (35, 'low'), (75, 'good'), (100, 'full'))
                        if level <= limit)
            if charging:
                icon += '-charging'
        self.icon.set_from_icon_name(f'battery-{icon}-symbolic', Gtk.IconSize.BUTTON)
        text = f'{level}%' if level is not None else '—'
        self.charge.set_text(text)
        description = ('Charging' if charging else 'Battery') + ': ' + text
        self.battery.set_tooltip_text(description)
        self.battery.get_accessible().set_name(description)
