"""A click-to-dismiss G435 charge card. Waybar owns all receiver queries."""
import math
from pathlib import Path
import threading

import cairo
from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo

from wireless_battery import g435


class HeadsetCard:
    SIZE = 260

    def __init__(self, window):
        self.window = window
        self.image = cairo.ImageSurface.create_from_png(str(Path(__file__).with_name('g435.png')))
        self.level = None
        self.timer = None
        window.set_size_request(self.SIZE, self.SIZE)
        window.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        window.connect('button-press-event', lambda win, event: win.destroy())
        window.connect('draw', self.draw)
        window.connect('destroy', self.stop)
        self.refresh()

    def stop(self, window):
        self.window = None
        if self.timer:
            GLib.source_remove(self.timer)

    def refresh(self):
        # A sampler on another monitor may still be holding the file lock.
        def read():
            GLib.idle_add(self.update, g435(cache_only=True))

        self.timer = None
        threading.Thread(target=read, daemon=True).start()
        return False

    def update(self, sample):
        if self.window is None:
            return False
        if sample is None:
            self.window.destroy()  # Receiver removed.
            return False
        self.level, _ = sample
        self.window.get_accessible().set_name('G435 · ' + self.label())
        self.window.queue_draw()
        self.timer = GLib.timeout_add_seconds(15, self.refresh)
        return False

    def label(self):
        return '—' if self.level is None else f'{self.level}%'

    def draw(self, window, cr):
        width, height = window.get_allocated_width(), window.get_allocated_height()
        style = window.get_style_context()
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        Gtk.render_background(style, cr, 0, 0, width, height)
        Gtk.render_frame(style, cr, 0, 0, width, height)
        cr.translate(width / 2, height / 2)
        halo = cairo.RadialGradient(0, -8, 10, 0, -8, 114)
        halo.add_color_stop_rgba(0, .8, .86, 1, .24)
        halo.add_color_stop_rgba(1, .8, .86, 1, 0)
        cr.set_source(halo)
        cr.paint()

        # Match the G435's exposed cable, switching to coral at Waybar's low threshold.
        start, sweep = math.radians(120), math.radians(300)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_width(5)
        cr.arc(0, 0, 108, start, start + sweep)
        cr.set_source_rgba(1, 1, 1, .12)
        cr.stroke()
        if self.level:
            cr.arc(0, 0, 108, start, start + sweep * self.level / 100)
            cr.set_source_rgb(*((1, .47, .4) if self.level <= 15 else (.83, .96, .31)))
            cr.stroke()

        cr.save()
        cr.translate(-96, -104)
        scale = 192 / self.image.get_width()
        cr.scale(scale, scale)
        cr.set_source_surface(self.image)
        cr.get_source().set_filter(cairo.FILTER_BEST)
        cr.paint()
        cr.restore()
        layout = window.create_pango_layout(self.label())
        layout.set_font_description(Pango.FontDescription('Google Sans Bold 30px'))
        ink, _ = layout.get_pixel_extents()
        cr.move_to(-ink.x - ink.width / 2, 96 - ink.y - ink.height / 2)
        Gdk.cairo_set_source_rgba(cr, style.get_color(Gtk.StateFlags.NORMAL))
        PangoCairo.show_layout(cr, layout)
        return True
