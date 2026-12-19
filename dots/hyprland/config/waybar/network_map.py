"""Waybar's Ethernet page: a cached dot atlas with animated TCP flow arcs."""
import math
import random
import time

import cairo
from gi.repository import Gdk, GLib, Gtk

from dashboard_ui import color, label, pack, short, styled
import palettes
import typing_sound
from wifi_status import speed


def point(lon, lat, w, h):
    return (lon+180)/360*w, max(0, min(1, (90-lat)/150))*h


def inland_codes(atlas):
    # Require the destination and all eight adjacent dots to be land.
    dots = atlas['dots']
    w, h = len(dots[0]), len(dots)
    for code, (_, lon, lat) in atlas['countries'].items():
        x, y = map(int, point(lon, lat, w, h))
        if 0 < x < w-1 and 0 < y < h-1 and all(row[x-1:x+2] == '###' for row in dots[y-1:y+2]):
            yield code


def curve(start, end, t):
    x, y = start
    dx, dy = end[0]-x, end[1]-y
    distance = math.hypot(dx, dy)
    # Nearby countries need a visible bend too, including a same-country loop.
    lift = min(104, 30+distance*.18, max(0, min(y, end[1])-8))
    side = 4*t*(1-t)
    if distance < 45:
        x += 38*side*(1-2*t)
    return x+t*dx, y+t*dy-side*lift


def dot(cr, x, y, radius, shade, alpha=1):
    color(cr, shade, alpha)
    cr.arc(x, y, radius, 0, math.tau)
    cr.fill()


class NetworkMap(Gtk.Box):
    def __init__(self, screen):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        _, self.bg, self.surface, self.primary, self.ink, self.muted = palettes.PALETTES[palettes.selected()]
        width = min(1020, screen.width-64) if screen else 1020
        height = min(round(width*.43), screen.height-345) if screen else 435
        self.set_size_request(width, -1)
        self.base = self.timer = self.atlas = self.hover = None
        self.targets = []
        self.routes = []
        self.live = None
        self.simulated = {}
        self.motion = typing_sound._settings().get('animations', True) and self.get_settings().get_property('gtk-enable-animations')
        self.canvas = pack(self, Gtk.DrawingArea(), True)
        self.canvas.set_size_request(-1, max(190, height))
        self.canvas.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.canvas.connect('draw', self.draw_map)
        self.canvas.connect('motion-notify-event', self.motion_at)
        self.canvas.connect('leave-notify-event', lambda *_: self.highlight(None))
        self.connect('unmap', self.stop)
        self.connect('destroy', self.stop)
        row = pack(self, Gtk.Box(spacing=10))
        self.down = label(row, '↓  —', 'wifi-speed')
        self.up = label(row, '↑  —', 'wifi-speed')
        self.mode = short(label(row, '', 'network-badge', True, .5), 46)
        self.places = short(label(self, '', 'dash-name', align=.5), 92)
        footer = pack(self, Gtk.Box(spacing=6))
        self.note = short(label(footer, '', 'wifi-caption', True), 90)
        label(footer, 'IP geolocation by DB-IP', 'wifi-caption').set_tooltip_text(
            'https://db-ip.com/ · IP to Country Lite · CC BY 4.0\nMap: Natural Earth')

        self.larp = pack(footer, styled(Gtk.ToggleButton(label='LARP'), 'network-larp'))
        self.larp.set_tooltip_text('Simulate busy connections on land · click again for live traffic')
        self.larp.connect('toggled', self.toggle_larp)

    def toggle_larp(self, *_):
        self.simulated.clear()
        if self.live is not None:
            self.show_routes()

    def larp_routes(self):
        # Keep most arcs stable between samples so packets can finish their trip.
        available = [c for c in self.inland if c not in self.simulated]
        if self.simulated:
            for code in random.sample(list(self.simulated), min(4, len(self.simulated), len(available))):
                del self.simulated[code]
        for code in random.sample(available, min(36-len(self.simulated), len(available))):
            direction = random.randrange(3)
            self.simulated[code] = (code, random.randint(3, 42), direction != 0, direction != 1)
        return list(self.simulated.values())

    def stop(self, *_):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None

    def update(self, traffic, result):
        if self.atlas is not traffic.atlas:
            self.inland = list(inland_codes(traffic.atlas))
        self.atlas, self.home = traffic.atlas, traffic.home
        self.live = result
        down, up = result['rates'] or (None, None)
        self.down.set_text('↓  '+speed(down))
        self.up.set_text('↑  '+speed(up))
        self.show_routes()

    def show_routes(self):
        result = self.live
        larp = self.larp.get_active()
        self.routes = self.larp_routes() if larp else result['routes']
        self.demo = larp or result['demo']
        if larp:
            count = sum(route[1] for route in self.routes)
            status = f'LARP  ·  {count} simulated connections  ·  {len(self.routes)} countries'
        elif self.demo:
            status = 'Illustration  ·  simulated destinations'
        elif self.routes:
            count, places = result['connections'], result['countries']
            status = f"{count} TCP connection{'s' if count != 1 else ''}  ·  {places} {'country' if places == 1 else 'countries'}"
        else:
            status = 'Waiting for public TCP traffic'
        if not larp and result.get('vpn'):
            status += '  ·  Includes VPN'
        self.mode.set_text(status)
        self.mode.set_tooltip_text(status)
        places = '   ·   '.join(self.atlas['countries'][code][0] for code, *_ in self.routes)
        self.places.set_text(places or 'No mapped connections yet')
        self.places.set_tooltip_text(places or None)
        legend = ('Illustrative paths only' if self.demo else
                  'Bright: TCP activity   ·   Dim: open connections   ·   Estimated countries')
        note = self.home[2] + '  ·  ' + legend
        self.note.set_text(note)
        self.note.set_tooltip_text(note)
        if self.hover not in {r[0] for r in self.routes}:
            self.hover = None
        animated = self.motion and bool(self.routes)
        if animated and not self.timer:
            self.timer = GLib.timeout_add(33, self.tick)
        elif not animated:
            self.stop()
        self.canvas.queue_draw()

    def tick(self):
        self.canvas.queue_draw()
        return True

    def motion_at(self, _, event):
        nearest = min(((math.hypot(event.x-x, event.y-y), code) for x, y, code in self.targets),
                      default=(100, None))
        self.highlight(nearest[1] if nearest[0] < 16 else None)

    def highlight(self, code):
        if self.hover != code:
            self.hover = code
            self.canvas.queue_draw()

    def background(self, w, h):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        cr = cairo.Context(surface)
        radius = 23
        for i, (x, y) in enumerate(((w-radius, radius), (w-radius, h-radius),
                                    (radius, h-radius), (radius, radius))):
            cr.arc(x, y, radius, (i-1)*math.pi/2, i*math.pi/2)
        cr.clip()
        color(cr, self.surface)
        cr.paint()
        step = w/len(self.atlas['dots'][0])
        for row, line in enumerate(self.atlas['dots']):
            for col, land in enumerate(line):
                if land == '#':
                    dot(cr, (col+.5)*step, (row+.5)*h/len(self.atlas['dots']),
                        .32*min(step, h/len(self.atlas['dots'])), self.primary, .34)
        cr.set_line_width(.6)
        color(cr, self.primary, .1)
        for longitude in range(-150, 180, 30):
            x, _ = point(longitude, 0, w, h)
            cr.move_to(x, 0); cr.line_to(x, h)
        for latitude in range(-30, 90, 30):
            _, y = point(0, latitude, w, h)
            cr.move_to(0, y); cr.line_to(w, y)
        cr.stroke()
        return surface

    def badge(self, cr, x, y, text, w, h):
        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(12)
        length = cr.text_extents(text).x_advance
        x = max(13, min(w-length-13, x-length/2))
        y = y-22 if y > 40 else min(h-14, y+22)
        cr.set_line_width(21)
        color(cr, self.bg, .97)
        cr.move_to(x, y); cr.line_to(x+length, y); cr.stroke()
        color(cr, self.ink)
        cr.move_to(x, y+4); cr.show_text(text); cr.new_path()

    def draw_map(self, canvas, cr):
        if not self.atlas:
            return False
        w, h = canvas.get_allocated_width(), canvas.get_allocated_height()
        if not self.base or self.base.get_width() != w or self.base.get_height() != h:
            self.base = self.background(w, h)
        cr.set_source_surface(self.base, 0, 0); cr.paint()
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        home = point(*self.home[:2], w, h)
        clock = time.monotonic() if self.motion else 0
        self.targets.clear()
        caption = (*home, 'You' if not self.home[2].startswith('Illustrative') else 'Origin')
        larp = self.larp.get_active()
        for code, count, down, up in self.routes:
            name, lon, lat = self.atlas['countries'][code]
            end = point(lon, lat, w, h)
            self.targets.append((*end, code))
            selected = self.hover == code
            if selected:
                detail = f'{count} simulated' if larp else 'illustration' if self.demo else f'{count} TCP'
                caption = (*end, f'{name} · {detail}')
            color(cr, self.primary, .95 if selected else .58 if down or up else .3)
            cr.set_line_width(2 if selected else .85 if larp else 1.25)
            cr.set_dash([4, 5] if self.demo and not larp else [])
            cr.move_to(*home)
            for i in range(1, 41):
                cr.line_to(*curve(home, end, i/40))
            cr.stroke()
            cr.set_dash([])
            dot(cr, *end, 9 if selected else 7, self.primary, .27)
            dot(cr, *end, 4, self.bg)
            dot(cr, *end, 2.8, self.primary)
            period = 1.1 + count*.025 if larp else 2.1
            phase = (clock/period + (ord(code[0])*31+ord(code[1]))*.137) % 1
            if not (up or down):
                # Subtle heartbeat for an open connection, not measured data.
                t = .5 + .5*math.sin(clock*.94 + ord(code[0])*7 + ord(code[1]))
                dot(cr, *curve(home, end, t), 2.4, self.primary, .55)
            if not self.motion:
                continue
            for incoming, active in enumerate((up, down)):
                if not active:
                    continue
                t = (phase+.33*incoming) % 1
                shade = self.ink if incoming else self.primary
                for i in range(6, -1, -1):
                    progress = max(0, t-i*.009)
                    pos = curve(home, end, 1-progress if incoming else progress)
                    if not i:
                        dot(cr, *pos, 7, shade, .2)
                    dot(cr, *pos, 3.2-i*.35, shade, 1-i*.14)
        dot(cr, *home, 13+2*math.sin(4*clock), self.primary, .24)
        dot(cr, *home, 8, self.bg)
        dot(cr, *home, 6, self.primary)
        dot(cr, *home, 3, self.bg)
        self.badge(cr, *caption, w, h)
        return False
