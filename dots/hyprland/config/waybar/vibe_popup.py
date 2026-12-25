"""A centered record and a pair of speakers driven by the stereo output."""
import math
import threading
import time

import cairo
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GdkPixbuf', '2.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango, PangoCairo

from dashboard_ui import color
from material_surface import flower
import palettes
import typing_sound
from vibe_audio import OutputMonitor, SILENCE, default_monitor
import vibe_media as media

WIDTH, HEIGHT = 1040, 520
FOOTER = 184
LINE_STEP = 66
SLIDE_SECONDS = .32
BLACK = '#090a0c'


def circle(cr, radius, shade, alpha=1):
    cr.arc(0, 0, radius, 0, math.tau)
    color(cr, shade, alpha)
    cr.fill()


def ring(cr, radius, shade, alpha, width=1):
    cr.arc(0, 0, radius, 0, math.tau)
    cr.set_line_width(width)
    color(cr, shade, alpha)
    cr.stroke()


def gradient(cr, pattern, stops):
    for offset, shade, opacity in stops:
        color(cr, shade, opacity)
        pattern.add_color_stop_rgba(offset, *cr.get_source().get_rgba())
    cr.set_source(pattern)


def light_colors(cover, accent):
    """Sample the two edges and center; keep dark artwork luminous."""
    if not cover:
        return [accent] * 3
    pixels = cover.scale_simple(3, 1, GdkPixbuf.InterpType.BILINEAR)
    data = pixels.get_pixels()
    shades = []
    for i in range(3):
        start = i * pixels.get_n_channels()
        rgb = data[start:start + 3]
        if max(rgb) < 30:
            shades.append(accent)
        else:
            gain = max(1., 212 / max(rgb))
            shades.append('#' + ''.join(f'{round(c * gain):02x}' for c in rgb))
    return shades


def speaker_light(shade):
    # A soft low-resolution halo is cheap to composite at audio frame rate.
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 184, 256)
    cr = cairo.Context(surface)
    cr.translate(92, 128)
    cr.scale(92, 128)
    gradient(cr, cairo.RadialGradient(0, 0, 0, 0, 0, 1),
             [(0, shade, .88), (.64, shade, .72), (.84, shade, .29), (1, shade, 0)])
    cr.paint()
    return surface


def driver(cr, y, radius, level, colors):
    _, surface, raised, accent, text, _ = colors
    cr.save()
    cr.translate(0, y)
    cr.scale(radius / 60, radius / 60)
    circle(cr, 61, BLACK)
    ring(cr, 60, text, .24)
    ring(cr, 55, accent, .35 + level * .65, 2 + level * 3)
    # The surround flexes further than the cabinet on each kick.
    cr.scale(.82 + .22 * level, .82 + .22 * level)
    cr.arc(0, 0, 51, 0, math.tau)
    gradient(cr, cairo.LinearGradient(-12, -50, 12, 50),
             [(0, raised, 1), (.16, BLACK, 1), (.82, surface, 1), (1, accent, .46)])
    cr.fill()
    ring(cr, 44, BLACK, .9, 3)
    circle(cr, 24, BLACK)
    cr.arc(0, 0, 21, 0, math.tau)
    gradient(cr, cairo.RadialGradient(-6, -10, 1, 0, 0, 23),
             [(0, text, .52), (.45, accent, .26), (1, BLACK, 1)])
    cr.fill()
    cr.restore()


def speaker(cr, side, level, colors):
    _, surface, raised, accent, text, _ = colors
    cr.save()
    cr.translate(side * (335 + 12 * level), -10 * level)
    cr.rotate(side * .075 * level)
    size = 1.32 + .38 * level
    cr.scale(size, size)
    for x, y, start in [(50, -100, -1), (50, 100, 0), (-50, 100, 1), (-50, -100, 2)]:
        cr.arc(x, y, 25, start * math.pi / 2, (start + 1) * math.pi / 2)
    cr.close_path()
    gradient(cr, cairo.LinearGradient(-65, -120, 65, 120),
             [(0, raised, 1), (.56, surface, 1), (1, BLACK, 1)])
    cr.fill_preserve()
    color(cr, accent, .32 + .3 * level)
    cr.set_line_width(2)
    cr.stroke()
    for x in (-58, 58):
        for y in (-107, 107):
            cr.arc(x, y, 2, 0, math.tau)
            color(cr, text, .35)
            cr.fill()
    driver(cr, -70, 33, level * .72, colors)
    driver(cr, 35, 60, level, colors)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_width(4)
    cr.move_to(-12, 109)
    cr.line_to(12, 109)
    color(cr, accent, .45 + .55 * level)
    cr.stroke()
    cr.restore()


def vinyl(cr, colors):
    _, _, _, accent, text, _ = colors
    circle(cr, 169, BLACK)
    ring(cr, 168, text, .38, 1.5)
    for i in range(18):
        ring(cr, 164 - i * 2.7, accent, .20 if i % 5 == 0 else .1, .85)
    cr.save()
    cr.arc(0, 0, 166, 0, math.tau)
    cr.clip()
    gradient(cr, cairo.LinearGradient(-134, -97, 134, 97),
             [(0, text, 0), (.37, text, .025), (.48, text, .22), (.52, text, .12),
              (.56, text, .17), (.69, text, .015), (1, text, 0)])
    cr.paint()
    cr.restore()
    circle(cr, 115, BLACK)
    ring(cr, 112, accent, .76, 2)


def label(cr, colors, cover, angle):
    _, surface, _, accent, text, _ = colors
    cr.save()
    cr.rotate(angle)
    circle(cr, 110, accent)
    if cover:
        cr.arc(0, 0, 110, 0, math.tau)
        cr.clip()
        w, h = cover.get_width(), cover.get_height()
        scale = 220 / min(w, h)
        cr.scale(scale, scale)
        Gdk.cairo_set_source_pixbuf(cr, cover, -w / 2, -h / 2)
        cr.paint()
    else:
        color(cr, surface, .15)
        flower(cr, 0, 0, 100, 8, .2)
        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(32)
        color(cr, surface)
        cr.move_to(-cr.text_extents('Let').x_advance / 2, -37)
        cr.show_text('Let')
        ring(cr, 78, surface, .35, 1.5)
    cr.restore()
    circle(cr, 11, text, .85)
    circle(cr, 9, BLACK)
    circle(cr, 4, accent)


def text_layout(cr, value, size, width, lines):
    layout = PangoCairo.create_layout(cr)
    font = Pango.FontDescription('Google Sans Bold' if size > 15 else 'Google Sans')
    font.set_absolute_size(size * Pango.SCALE)
    layout.set_font_description(font)
    layout.set_text(value, -1)
    layout.set_width(width * Pango.SCALE)
    layout.set_wrap(Pango.WrapMode.WORD_CHAR)
    layout.set_height(-lines)
    layout.set_ellipsize(Pango.EllipsizeMode.END)
    layout.set_alignment(Pango.Alignment.CENTER)
    return layout


def caption(cr, value, y, size, shade):
    color(cr, shade)
    cr.move_to(-195, y)
    PangoCairo.show_layout(cr, text_layout(cr, value, size, 390, 1))


class Vibe:
    def __init__(self, box, close, monitor):
        self.colors = palettes.PALETTES[palettes.selected()]
        self.audio = OutputMonitor()
        self.levels = SILENCE
        self.angle = 0.
        self.playing = False
        self.cover = self.background = None
        self.title = self.artist = ''
        self.track = {}
        self.loading = set()
        self.lyrics = media.Lyrics()
        self.line = self.cursor = 0
        self.slide = None
        self.area = Gtk.DrawingArea()
        self.geometry = monitor.get_geometry() if monitor else None
        self.resize()
        self.area.add_events(Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK)
        self.area.connect('scroll-event', self.scroll)
        self.area.connect('draw', self.draw)
        box.set_border_width(0)
        overlay = Gtk.Overlay()
        box.add(overlay)
        overlay.add(self.area)
        close.set_valign(Gtk.Align.START)
        close.set_margin_top(14)
        close.set_margin_end(14)
        overlay.add_overlay(close)
        box.connect('destroy', self.stop)
        self.motion = (box.get_settings().get_property('gtk-enable-animations') and
                       typing_sound._settings().get('animations', True))
        self.last = time.monotonic()
        self.timer = GLib.timeout_add(16 if self.motion else 100, self.tick)
        if self.motion:
            # Non-daemon so even closing the last popup reaps parec.
            threading.Thread(target=self.audio.run, daemon=False).start()
        threading.Thread(target=self.watch, daemon=True).start()

    def resize(self):
        self.height = HEIGHT + (FOOTER if self.lyrics.lines else 0)
        g = self.geometry
        scale = min(1, (g.width - 32) / WIDTH, (g.height - 32) / self.height) if g else 1
        self.area.set_size_request(round(WIDTH * scale), round(self.height * scale))

    def watch(self):
        refresh = 0
        while not self.audio.closed.is_set():
            if self.motion and time.monotonic() >= refresh:
                self.audio.source = default_monitor()
                refresh = time.monotonic() + 2
            track = media.sample()
            GLib.idle_add(self.update, track)
            self.audio.closed.wait(.45)

    def update(self, track):
        if self.audio.closed.is_set():
            return
        self.playing = track.get('status') == 'playing'
        self.position = track.get('position')
        self.stamp = track.get('stamp', 0.)
        # Do not restart lookups for position changes, seeking or pause/resume.
        identity = {k: v for k, v in track.items() if k not in ('status', 'position', 'stamp')}
        if self.track == identity:
            self.sync_line(self.stamp)
            return
        self.track = identity
        self.title, self.artist = track.get('title', ''), track.get('artist', '')
        self.background = self.cover = None
        self.lyrics = media.Lyrics(track.get('text', ''))
        self.reset_lines(self.stamp)
        self.resize()
        self.area.get_accessible().set_name(' · '.join(filter(None, ('Let Vibe', self.title, self.artist))))
        self.area.queue_draw()
        self.fetch('cover', media.cover)
        self.fetch('lyrics', media.lyrics)

    def fetch(self, kind, lookup):
        # One worker per resource. If the user skips rapidly, only the most
        # recent track is requested when the previous lookup completes.
        if not self.track or kind in self.loading:
            return
        track = self.track
        self.loading.add(kind)

        def load():
            result = None
            try:
                result = lookup(track)
            finally:
                GLib.idle_add(self.received, track, kind, lookup, result)

        threading.Thread(target=load, daemon=True).start()

    def received(self, track, kind, lookup, result):
        self.loading.discard(kind)
        if self.audio.closed.is_set():
            return
        if track is not self.track:
            self.fetch(kind, lookup)
            return
        if result is None:
            return
        if kind == 'cover':
            self.cover = result
        else:
            self.lyrics = result
            self.reset_lines(time.monotonic())
            self.resize()
        self.background = None
        self.area.queue_draw()

    def reset_lines(self, now):
        self.slide = None
        self.line = self.cursor = 0
        self.sync_line(now, animate=False)

    def move_line(self, index, now, animate=True):
        if self.line == index:
            return
        # Never scroll through unrelated lyrics on a seek or a new track.
        if self.motion and animate and abs(index - self.line) == 1:
            duration = SLIDE_SECONDS
            times = self.lyrics.times
            if 0 <= index < len(times) - 1:
                duration = min(duration, (times[index + 1] - times[index]) / 2)
            self.slide = (now, self.cursor, duration)
        else:
            self.cursor = index
            self.slide = None
        self.line = index
        self.area.queue_draw()

    def sync_line(self, now, animate=True):
        if not self.lyrics.times or self.position is None:
            return
        elapsed = max(0., now - self.stamp) if self.playing else 0.
        index = self.lyrics.index(self.position + elapsed)
        self.move_line(index, now, animate and self.playing and index > self.line)

    def scroll(self, area, event):
        if not self.lyrics.lines or (self.lyrics.times and self.position is not None):
            return False
        if event.direction == Gdk.ScrollDirection.SMOOTH:
            if not event.delta_y:
                return False
            down = event.delta_y > 0
        else:
            down = event.direction == Gdk.ScrollDirection.DOWN
        index = max(0, min(len(self.lyrics.lines) - 1, self.line + (1 if down else -1)))
        self.move_line(index, time.monotonic())
        return True

    def advance_slide(self, now):
        start, origin, duration = self.slide
        progress = min(1., max(0., (now - start) / duration)) if duration else 1.
        self.cursor = self.line + (origin - self.line) * (1 - progress) ** 3
        if progress == 1:
            self.slide = None
        self.area.queue_draw()

    def tick(self):
        now = time.monotonic()
        self.sync_line(now)
        if not self.motion:
            return True
        if self.slide:
            self.advance_slide(now)
        levels = self.audio.levels(now)
        if self.playing:
            self.angle = (self.angle + (now - self.last) * math.tau / 22) % math.tau
        self.last = now
        if self.playing or levels != self.levels:
            self.levels = levels
            self.area.queue_draw()
        return True

    def backdrop(self, scale):
        # Grooves, lighting and text are static until the cover or track changes.
        _, _, _, accent, text, muted = self.colors
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, math.ceil(WIDTH * scale), math.ceil(self.height * scale))
        surface.set_device_scale(scale, scale)
        cr = cairo.Context(surface)
        cr.translate(WIDTH / 2, HEIGHT / 2)
        # Fade the cover's colors into the shared rounded popup surface.
        fade = cairo.RadialGradient(0, 0, 60, 0, 0, 440)
        fade.add_color_stop_rgba(0, 0, 0, 0, .36)
        fade.add_color_stop_rgba(1, 0, 0, 0, 0)
        if self.cover:
            blur = self.cover.scale_simple(12, 12, GdkPixbuf.InterpType.BILINEAR)
            Gdk.cairo_set_source_pixbuf(cr, blur, 0, 0)
            tint = cr.get_source()
            tint.set_extend(cairo.EXTEND_PAD)
            tint.set_matrix(cairo.Matrix(xx=12 / WIDTH, yy=12 / HEIGHT, x0=6, y0=6))
        else:
            color(cr, accent, .65)
        cr.mask(fade)
        left, center, right = light_colors(self.cover, accent)
        self.lights = speaker_light(left), speaker_light(right)
        # Keep the glow behind the record and out of the track captions.
        cr.save()
        cr.scale(1.18, 1)
        gradient(cr, cairo.RadialGradient(0, -12, 125, 0, -12, 245),
                 [(0, center, .62), (.37, center, .42), (.72, center, .11), (1, center, 0)])
        cr.paint()
        cr.restore()
        vinyl(cr, self.colors)
        caption(cr, self.title, 177, 19, text)
        caption(cr, self.artist, 202, 14, muted)
        if self.lyrics.lines:
            color(cr, accent, .16)
            cr.rectangle(-355, HEIGHT / 2 - 16, 710, 1)
            cr.fill()
        return surface

    def draw_lyrics(self, cr):
        # Keep the active baseline anchored. Scale a single wrapped layout per
        # line so words never reflow halfway through a transition.
        cr.save()
        cr.rectangle(-WIDTH / 2, HEIGHT / 2 - 14, WIDTH, FOOTER + 14)
        cr.clip()
        first = math.floor(self.cursor)
        for i in range(max(0, first - 1), min(len(self.lyrics.lines), first + 3)):
            offset = i - self.cursor
            distance = abs(offset)
            focus = max(0., 1 - distance)
            dim = .72 if offset > 0 else .42
            alpha = (dim + (1 - dim) * focus) * min(1., 2 - distance)
            if alpha <= 0 or not self.lyrics.lines[i]:
                continue
            layout = text_layout(cr, self.lyrics.lines[i], 28, 920, 2)
            size = .73 + .27 * focus
            cr.save()
            cr.translate(0, HEIGHT / 2 + 83 + LINE_STEP * offset)
            cr.scale(size, size)
            cr.move_to(-460, -layout.get_size()[1] / (2 * Pango.SCALE))
            color(cr, self.colors[4], alpha)
            PangoCairo.show_layout(cr, layout)
            cr.restore()
        cr.restore()

    def draw(self, area, cr):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        cr.save()
        scale = min(w / WIDTH, h / self.height)
        cr.translate(w / 2, h / 2 - (self.height - HEIGHT) * scale / 2)
        cr.scale(scale, scale)
        density = scale * area.get_scale_factor()
        if not self.background or self.background.get_device_scale()[0] != density:
            self.background = self.backdrop(density)
        cr.set_source_surface(self.background, -WIDTH / 2, -HEIGHT / 2)
        cr.paint()
        label(cr, self.colors, self.cover, self.angle)
        for side, level, light in zip((-1, 1), self.levels, self.lights):
            cr.save()
            cr.translate(side * 335, 0)
            cr.scale(2, 2)
            cr.set_source_surface(light, -92, -128)
            cr.paint_with_alpha(.36 + .64 * level)
            cr.restore()
            speaker(cr, side, level, self.colors)
        if self.lyrics.lines:
            self.draw_lyrics(cr)
        cr.restore()
        return False

    def stop(self, *_):
        self.audio.closed.set()
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
