"""Interactive, palette-aware map inside the shared Let dashboard surface."""
from collections import OrderedDict
import math
import threading

import cairo
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from dashboard_ui import button, color, label, pack, short, styled
import map_data as maps
import palettes


def rounded(cr, x, y, w, h, r):
    cr.new_sub_path()
    for i, (cx, cy) in enumerate(((w-r, r), (w-r, h-r), (r, h-r), (r, r))):
        cr.arc(x+cx, y+cy, r, (i-1)*math.pi/2, i*math.pi/2)
    cr.close_path()


class MapCanvas(Gtk.DrawingArea):
    def __init__(self, locate, status):
        super().__init__()
        self.locate, self.status = locate, status
        self.colors = palettes.PALETTES[palettes.selected()]
        self.view = maps.View()
        self.original = self.closed = False
        self.images = OrderedDict()
        self.visible = []
        self.pending, self.failed = set(), set()
        self.timer = self.drag = None
        self.scroll_delta = 0
        self.pin = self.start = self.route = None
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.BUTTON1_MOTION_MASK | Gdk.EventMask.SCROLL_MASK |
                        Gdk.EventMask.SMOOTH_SCROLL_MASK)
        self.connect('size-allocate', self.resize)
        self.connect('draw', self.draw_map)
        self.connect('scroll-event', self.scroll)
        self.connect('button-press-event', self.press)
        self.connect('button-release-event', self.release)
        self.connect('motion-notify-event', self.motion)
        self.connect('key-press-event', self.key)
        self.connect('destroy', self.close)

    def close(self, *_):
        self.closed = True
        if self.timer:
            GLib.source_remove(self.timer)
        self.images.clear()

    def resize(self, _, rect):
        if (rect.width, rect.height) != (self.view.width, self.view.height):
            self.view.width, self.view.height = rect.width, rect.height
            self.refresh()

    def refresh(self):
        self.visible = list(self.view.tiles())
        self.failed.intersection_update(key for key, _, _ in self.visible)
        self.queue_draw()
        if self.timer:
            GLib.source_remove(self.timer)
        self.timer = GLib.timeout_add(100, self.load)

    def load(self):
        self.timer = None
        # Recompute demand instead of queuing work for every intermediate frame.
        v = self.view
        for key, _, _ in sorted(self.visible, key=lambda t: math.hypot(
                t[1]+128-v.width/2, t[2]+128-v.height/2)):
            if len(self.pending) >= 3:
                break
            if key not in self.images and key not in self.failed and key not in self.pending:
                self.pending.add(key)
                threading.Thread(target=self.fetch, args=(key,), daemon=True).start()
        self.status(bool(self.failed), bool(self.pending))
        return False

    def fetch(self, key):
        try:
            pixels = maps.tile_pixels(key, self.colors)
        except maps.NETWORK_ERRORS:
            pixels = None
        GLib.idle_add(self.received, key, pixels)

    def received(self, key, pixels):
        if self.closed:
            return False
        self.pending.remove(key)
        if pixels:
            self.images[key] = tuple(GdkPixbuf.Pixbuf.new_from_bytes(
                GLib.Bytes.new(data), GdkPixbuf.Colorspace.RGB, False, 8,
                maps.TILE, maps.TILE, 3*maps.TILE) for data in pixels)
            if len(self.images) > 64:
                self.images.popitem(last=False)
        elif any(k == key for k, _, _ in self.visible):
            self.failed.add(key)
        self.queue_draw()
        if not self.timer:
            self.load()
        return False

    def zoom(self, delta, event=None):
        x, y = (event.x, event.y) if event else (self.view.width/2, self.view.height/2)
        self.view.scale(delta, x, y)
        self.refresh()

    def scroll(self, _, event):
        if event.direction == Gdk.ScrollDirection.SMOOTH:
            self.scroll_delta -= event.delta_y
            if abs(self.scroll_delta) >= 1:
                self.zoom(1 if self.scroll_delta > 0 else -1, event)
                self.scroll_delta = 0
        elif event.direction in (Gdk.ScrollDirection.UP, Gdk.ScrollDirection.DOWN):
            self.zoom(1 if event.direction == Gdk.ScrollDirection.UP else -1, event)
        return True

    def key(self, _, event):
        moves = {Gdk.KEY_Left: (80, 0), Gdk.KEY_Right: (-80, 0),
                 Gdk.KEY_Up: (0, 80), Gdk.KEY_Down: (0, -80)}
        if event.keyval in moves:
            self.view.pan(*moves[event.keyval])
            self.refresh()
        elif event.keyval in (Gdk.KEY_plus, Gdk.KEY_equal, Gdk.KEY_KP_Add):
            self.zoom(1)
        elif event.keyval in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
            self.zoom(-1)
        else:
            return False
        return True

    def press(self, _, event):
        self.grab_focus()
        if event.button == 1:
            if event.type == Gdk.EventType.DOUBLE_BUTTON_PRESS:
                self.drag = None
                self.zoom(1, event)
            else:
                self.drag = (event.x, event.y, False)
        return True

    def motion(self, _, event):
        if self.drag:
            x, y, moving = self.drag
            dx, dy = event.x-x, event.y-y
            if moving or math.hypot(dx, dy) >= 4:
                self.drag = (event.x, event.y, True)
                self.view.pan(dx, dy)
                self.refresh()
        return True

    def release(self, _, event):
        if event.button == 1 and self.drag:
            if not self.drag[2]:
                x, y = self.view.point(event.x, event.y)
                if 0 <= y <= 1:
                    self.locate(maps.Place('Dropped pin', *maps.unproject(x, y), named=False), False)
            self.drag = None
        return True

    def paint_tile(self, cr, key, x, y):
        z, col, row = key
        # Use an already displayed parent as a temporary preview while zooming.
        for depth in range(min(4, z)):
            parent = (z-depth, col >> depth, row >> depth)
            if parent not in self.images:
                continue
            self.images.move_to_end(parent)
            scale = 1 << depth
            cr.save()
            cr.rectangle(x, y, maps.TILE, maps.TILE)
            cr.clip()
            cr.translate(x-col%scale*maps.TILE, y-row%scale*maps.TILE)
            cr.scale(scale, scale)
            Gdk.cairo_set_source_pixbuf(cr, self.images[parent][self.original], 0, 0)
            cr.get_source().set_extend(cairo.EXTEND_PAD)
            cr.paint()
            cr.restore()
            return
        color(cr, self.colors[3], .10)
        cr.rectangle(x, y, maps.TILE, maps.TILE)
        cr.set_line_width(1)
        cr.stroke()

    def paint_marks(self, cr):
        v = self.view
        _, surface, _, accent, text, _ = self.colors
        origin = v.width/2-v.x*v.size
        top = v.height/2-v.y*v.size
        # Draw the same overlays on each visible copy at world zoom.
        for copy in range(-1, 3):
            left = origin+copy*v.size
            if self.route:
                cr.set_line_join(cairo.LINE_JOIN_ROUND)
                cr.set_line_cap(cairo.LINE_CAP_ROUND)
                first = self.route.points[0][0]
                for x, y in self.route.points:
                    cr.line_to(left+(first+maps.wrapped(x-first))*v.size, top+y*v.size)
                color(cr, surface)
                cr.set_line_width(8)
                cr.stroke_preserve()
                color(cr, accent)
                cr.set_line_width(4)
                cr.stroke()
            for place in (self.start, self.pin):
                if not place:
                    continue
                u, t = place.point
                x, y = left+u*v.size, top+t*v.size
                if not (-18 < x < v.width+18 and -18 < y < v.height+40):
                    continue
                if place is self.pin:
                    cr.move_to(x, y)
                    cr.arc(x, y-19, 12, 2.6, math.tau+.54)
                    cr.close_path()
                    y -= 19
                else:
                    cr.arc(x, y, 9, 0, math.tau)
                color(cr, text if place is self.start else accent)
                cr.fill_preserve()
                color(cr, surface)
                cr.set_line_width(3)
                cr.stroke()
                cr.arc(x, y, 4, 0, math.tau)
                cr.fill()

    def draw_map(self, _, cr):
        v = self.view
        cr.save()
        rounded(cr, 0, 0, v.width, v.height, 22)
        cr.clip()
        color(cr, self.colors[2])
        cr.paint()
        for key, x, y in self.visible:
            self.paint_tile(cr, key, x, y)
        self.paint_marks(cr)
        # Metric scale at the viewport's centre latitude.
        lat, _ = maps.unproject(v.x, v.y)
        mpp = 40075017*math.cos(math.radians(lat))/v.size
        unit = 10**math.floor(math.log10(mpp*100))
        metres = max(i*unit for i in (1, 2, 5) if i*unit <= mpp*100)
        scale = f'{metres/1000:g} km' if metres >= 1000 else f'{metres:g} m'
        rounded(cr, 12, v.height-52, 124, 40, 13)
        color(cr, self.colors[1], .94)
        cr.fill()
        color(cr, self.colors[4])
        cr.select_font_face('Noto Sans')
        cr.set_font_size(11)
        cr.move_to(24, v.height-34)
        cr.show_text(f'{scale}   ·   Z{v.zoom}')
        cr.set_line_width(2)
        cr.move_to(24, v.height-27)
        cr.rel_line_to(0, 4)
        cr.rel_line_to(metres/mpp, 0)
        cr.rel_line_to(0, -4)
        cr.stroke()
        cr.restore()
        return False


class MapPanel:
    def __init__(self, win, box, close, monitor):
        screen = monitor.get_geometry() if monitor else None
        width = min(1060, screen.width-32) if screen else 1060
        height = min(656, screen.height-(40 if screen.height < 550 else 88)) if screen else 656
        narrow = width < 560
        self.generation = 0
        styled(styled(styled(box, 'dashboard'), 'activity'), 'maps')
        box.set_size_request(width, height)
        top = pack(box, Gtk.Box(spacing=8))
        self.entry = pack(top, Gtk.SearchEntry(), True)
        self.entry.set_width_chars(10)
        self.entry.set_max_length(240)
        self.entry.set_placeholder_text('Search places, addresses or coordinates')
        self.entry.set_tooltip_text('Enter to search OpenStreetMap · Ctrl+F to focus')
        self.entry.connect('activate', lambda _: self.search())
        styled(button(top, 'Search', self.search), 'primary')
        if narrow:
            pack(top, close)
            top = pack(box, Gtk.Box(spacing=8))
        tabs = pack(top, styled(Gtk.Box(homogeneous=True, spacing=2), 'clock-tabs'))
        self.styles = [button(tabs, text, lambda i=i: self.style(i))
                       for i, text in enumerate(('Let', 'Original'))]
        button(top, 'World', self.world)
        if not narrow:
            pack(top, close)
        body = pack(box, Gtk.Box(spacing=10, orientation=Gtk.Orientation.VERTICAL if narrow
                                 else Gtk.Orientation.HORIZONTAL), True)
        overlay = pack(body, Gtk.Overlay(), True)
        self.canvas = MapCanvas(self.select, self.tile_status)
        overlay.add(self.canvas)
        controls = styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4), 'map-zoom')
        controls.set_halign(Gtk.Align.END)
        controls.set_valign(Gtk.Align.END)
        overlay.add_overlay(controls)
        for text, step in (('+', 1), ('−', -1)):
            button(controls, text, lambda n=step: self.canvas.zoom(n))
        self.results = pack(body, Gtk.ScrolledWindow())
        self.results.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.results.set_size_request(-1 if narrow else min(290, width//3), 100 if narrow else -1)
        self.rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.results.add(self.rows)
        self.results.set_no_show_all(True)
        self.results.get_child().show()
        bottom = pack(box, Gtk.Box(spacing=8))
        details = pack(bottom, Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2), True)
        self.name = short(label(details, '', 'dash-heading'), 12)
        self.info = short(label(details, '', 'dash-sub'), 16)
        if narrow:
            bottom = pack(box, Gtk.Box(spacing=6))
        self.info.set_selectable(True)
        self.address = button(bottom, 'Address', self.lookup)
        self.address.set_no_show_all(True)
        self.address.set_tooltip_text('Look up the pin’s address with Nominatim')
        self.from_here = button(bottom, 'From here', self.start)
        self.drive = styled(button(bottom, 'Drive here', self.directions), 'primary')
        self.drive.set_tooltip_text('Send both pins to OSRM for a driving route')
        button(bottom, 'Clear', self.clear)
        footer = pack(box, Gtk.Box(spacing=6))
        self.loading = short(label(footer, '', 'dash-sub', True), 12)
        self.retry = button(footer, 'Retry', self.reload)
        self.retry.set_no_show_all(True)
        credit = label(footer, '', 'dash-sub')
        credit.set_markup('<a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>')
        self.entry.connect('changed', self.edited)
        win.connect('key-press-event', self.shortcut)
        win.set_focus(self.entry)
        self.style(0)
        self.clear()

    def style(self, index):
        self.canvas.original = bool(index)
        for i, item in enumerate(self.styles):
            ctx = item.get_style_context()
            (ctx.add_class if index == i else ctx.remove_class)('selected')
        self.canvas.queue_draw()

    def shortcut(self, _, event):
        if event.state & Gdk.ModifierType.CONTROL_MASK and event.keyval == Gdk.KEY_f:
            self.entry.grab_focus()
            self.entry.select_region(0, -1)
            return True
        return False

    def tile_status(self, failed, busy):
        self.retry.set_visible(failed)
        text = 'Some tiles unavailable' if failed else 'Loading map…' if busy else 'Search by Nominatim  ·  Routes by OSRM'
        self.loading.set_text(text)
        self.loading.set_tooltip_text(text)

    def reload(self):
        self.canvas.failed.clear()
        self.canvas.refresh()

    def world(self):
        self.canvas.view.world()
        self.canvas.refresh()
        self.canvas.grab_focus()

    def clear(self):
        self.generation += 1
        self.canvas.pin = self.canvas.start = self.canvas.route = None
        self.entry.set_text('')
        self.results.hide()
        self.describe()

    def describe(self, message=None):
        c = self.canvas
        self.address.set_sensitive(True)
        self.address.set_visible(bool(c.pin and not c.pin.named and not c.route))
        self.from_here.set_sensitive(c.pin is not None and c.pin != c.start)
        self.drive.set_sensitive(bool(c.start and c.pin and c.start.point != c.pin.point))
        name = c.pin.name if c.pin else 'Choose a destination' if c.start else 'Explore the map'
        info = c.pin.coords if c.pin else 'Drag to move  ·  Scroll to zoom  ·  Click to drop a pin'
        if c.start:
            info = 'From ' + c.start.name.split(',')[0] + '  ·  ' + (c.pin or c.start).coords
        if c.route:
            minutes = max(1, round(c.route.seconds/60))
            duration = f'{minutes//60} h {minutes%60} min' if minutes >= 60 else f'{minutes} min'
            info = f'Driving  ·  {c.route.distance/1000:.1f} km  ·  ~{duration}  ·  OSRM'
        for item, text in ((self.name, name), (self.info, message or info)):
            item.set_text(text)
            item.set_tooltip_text(text)
        self.canvas.queue_draw()

    def select(self, place, center=True):
        self.generation += 1
        self.canvas.pin, self.canvas.route = place, None
        if center:
            v = self.canvas.view
            v.fit(place.bounds or [place.point], center=place.point)
            self.canvas.refresh()
        for row in self.rows.get_children():
            ctx = row.get_style_context()
            (ctx.add_class if row.place == place else ctx.remove_class)('selected')
        self.describe()
        self.canvas.grab_focus()

    def start(self):
        self.generation += 1
        self.canvas.start = self.canvas.pin
        self.canvas.route = self.canvas.pin = None
        self.results.hide()
        self.entry.set_text('')
        self.entry.grab_focus()
        self.describe()

    def lookup(self):
        self.generation += 1
        self.describe('Looking up the address…')
        self.address.set_sensitive(False)
        self.work(maps.address, (self.canvas.pin,), lambda p: self.select(p, False),
                  'No address available here.')

    def edited(self, entry):
        # Do not let an older query steal focus or move the map while typing.
        self.generation += 1
        self.results.hide()
        self.describe()

    def search(self):
        query = self.entry.get_text().strip()
        if not query:
            self.entry.grab_focus()
            return
        self.generation += 1
        self.results.hide()
        try:
            place = maps.coordinates(query)
        except ValueError:
            self.describe('Check latitude and longitude (decimal degrees).')
            return
        if place:
            self.select(place)
            return
        self.describe('Searching OpenStreetMap…')
        self.work(maps.search, (query,), self.matches, 'Search unavailable. Try again later.')

    def matches(self, places):
        if not places:
            self.describe('No matches. Try a place name with a city or country.')
            return
        for row in self.rows.get_children():
            row.destroy()
        if len(places) > 1:
            for place in places:
                row = pack(self.rows, styled(Gtk.Button(), 'dash-row'))
                row.place = place
                row.set_tooltip_text(place.name)
                row.connect('clicked', lambda _, p=place: self.select(p))
                lines = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
                row.add(lines)
                title, _, rest = place.name.partition(', ')
                short(label(lines, title, 'dash-name'), 12)
                short(label(lines, rest or place.coords, 'dash-sub'), 14)
            self.rows.show_all()
            self.results.get_vadjustment().set_value(0)
            self.results.show()
        self.select(places[0])

    def directions(self):
        self.generation += 1
        self.describe('Finding a driving route…')
        self.drive.set_sensitive(False)
        self.work(maps.drive, (self.canvas.start, self.canvas.pin), self.show_route,
                  'No driving route available. Check the pins or try again later.')

    def show_route(self, route):
        self.results.hide()
        c = self.canvas
        c.route = route
        c.view.fit([c.start.point, *route.points, c.pin.point])
        c.refresh()
        self.describe()

    def work(self, job, args, done, failure):
        generation = self.generation

        def finish(result, error=failure):
            if not self.canvas.closed and generation == self.generation:
                if result is None:
                    self.describe(error)
                else:
                    done(result)
            return False

        def run():
            try:
                result = job(*args)
            except maps.RateLimited:
                GLib.idle_add(finish, None, 'Please wait a second before trying again.')
                return
            except maps.NETWORK_ERRORS + (KeyError, IndexError, TypeError, AttributeError, RecursionError):
                result = None
            GLib.idle_add(finish, result)
        threading.Thread(target=run, daemon=True).start()
