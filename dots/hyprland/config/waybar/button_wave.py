"""Pulse the entire rounded outline of a pressed GTK control."""
import math

import cairo
from gi.repository import GLib

DURATION_US = 175_000
MAX_HEIGHT = 2.4
PAD = math.ceil(MAX_HEIGHT + 1)


def contour(width, height, radius, inset):
    """Clockwise line/arc segments with arc-length coordinates and outward normals."""
    w, h = width - 2 * inset, height - 2 * inset
    r = min(w / 2, h / 2, max(0.5, radius - inset))
    x, y = inset + r, inset
    distance = 0
    for dx, dy, length in ((1, 0, w - 2*r), (0, 1, h - 2*r),
                           (-1, 0, w - 2*r), (0, -1, h - 2*r)):
        distance += length
        yield distance, x, y, dx, dy, length, 0
        x, y = x + dx * length, y + dy * length
        arc = math.pi * r / 2
        distance += arc
        yield distance, x, y, dx, dy, arc, r
        x, y = x + (dx - dy) * r, y + (dx + dy) * r


def draw(cr, width, height, radius, progress, color):
    if not 0 < progress < 1 or min(width, height) < 10:
        return
    # Rise together in ~30 ms, then settle back without travelling along the edge.
    attack = 0.18
    phase = min(progress / attack, (1 - progress) / (1 - attack))
    pulse = math.sin(phase * math.pi / 2) ** 2
    amplitude = min(MAX_HEIGHT, min(width, height) / 16) * pulse
    segments = tuple(contour(width, height, radius, 0))
    perimeter = segments[-1][0]
    cycles = max(3, round(perimeter / 19))
    steps = cycles * 16
    cr.save()
    cr.new_path()
    cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    cr.set_source_rgba(*color, math.sqrt(pulse))
    for i in range(steps):
        t = perimeter * i / steps
        for stop, x, y, dx, dy, length, r in segments:
            if t <= stop:
                break
        u = t - stop + length
        wave = 0.3 + amplitude * (1 - math.cos(math.tau * cycles * i / steps)) / 2
        if r:
            forward = (r + wave) * math.sin(u / r)
            outward = (r + wave) * math.cos(u / r) - r
        else:
            forward, outward = u, wave
        cr.line_to(x + dx * forward + dy * outward, y + dy * forward - dx * outward)
    cr.close_path()
    # The inner edge stays on the one-pixel frame. Only the outer edge ripples.
    cr.new_sub_path()
    angle = -math.pi / 2
    for _, x, y, dx, dy, _, r in contour(width, height, radius, 1):
        if r:
            cr.arc(x - dy*r, y + dx*r, r, angle, angle + math.pi / 2)
            angle += math.pi / 2
    cr.close_path()
    cr.fill()
    cr.restore()


def start(widget):
    if not widget.get_settings().get_property('gtk-enable-animations'):
        return
    widget._wave_start = GLib.get_monotonic_time()
    if getattr(widget, '_wave_draw', None):
        return  # Restart the existing frame callback on a rapid second press.
    # GTK clips the control's draw signal to its own allocation. Paint above
    # the children but inside the scrollable area, without changing hit boxes.
    from gi.repository import Gtk
    host = widget.get_ancestor(Gtk.ScrolledWindow) or widget.get_toplevel()
    style = widget.get_style_context()
    found, accent = style.lookup_color('primary')

    def bounds():
        xy = widget.translate_coordinates(host, 0, 0)
        if xy is not None:
            return (*xy, widget.get_allocated_width(), widget.get_allocated_height())

    def invalidate(rect):
        if rect:
            x, y, w, h = rect
            host.queue_draw_area(x - PAD, y - PAD, w + 2*PAD, h + 2*PAD)

    def paint(_, cr):
        rect = bounds()
        if not rect:
            return False
        x, y, w, h = rect
        state = widget.get_state_flags()
        # The pressed CSS state can animate the corner radius during the pulse.
        radius = style.get_property('border-radius', state)
        fg = accent if found else style.get_color(state)
        progress = (GLib.get_monotonic_time() - widget._wave_start) / DURATION_US
        cr.save()
        cr.translate(x, y)
        draw(cr, w, h, radius, progress, (fg.red, fg.green, fg.blue))
        cr.restore()
        return False

    def finish():
        host.disconnect(widget._wave_draw)
        widget._wave_draw = None
        widget.disconnect(unmap_id)
        invalidate(previous)

    def unmap(button):
        button.remove_tick_callback(tick_id)
        finish()

    def tick(button, clock):
        nonlocal previous
        if clock.get_frame_time() - button._wave_start >= DURATION_US:
            finish()
            return False
        current = bounds()
        if current != previous:
            invalidate(previous)
        previous = current
        invalidate(current)
        return True

    widget._wave_draw = host.connect_after('draw', paint)
    unmap_id = widget.connect('unmap', unmap)
    tick_id = widget.add_tick_callback(tick)
    previous = bounds()
    invalidate(previous)
