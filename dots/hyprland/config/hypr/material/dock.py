#!/usr/bin/env python3
"""Serpantinum-inspired Material Dock for Hyprland using GTK layer-shell and Cairo."""
import fcntl
import json
import math
import os
from pathlib import Path
import re
import select
import signal
import socket
import subprocess
import sys
import threading
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / 'waybar'))

import dock_config

ADDR_RE = re.compile(r'^0x[0-9a-fA-F]+$')
HYPR_EVENTS = frozenset({
    b'openwindow', b'closewindow', b'activewindowv2', b'movewindow',
    b'movewindowv2', b'workspace', b'workspacev2', b'focusedmon',
    b'focusedmonv2', b'fullscreen', b'monitoradded', b'monitorremoved',
    b'changefloatingmode', b'moveintogroup', b'moveoutofgroup',
})


def _hex_rgb(value):
    value = value.lstrip('#')
    return tuple(int(value[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def _set_color(cr, hex_color, alpha=1.0):
    r, g, b = _hex_rgb(hex_color)
    cr.set_source_rgba(r, g, b, alpha)


def _rounded_rect(cr, x, y, w, h, r):
    r = max(0.0, min(r, w / 2.0, h / 2.0))
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, math.pi * 1.5)
    cr.close_path()


def _flower(cr, cx, cy, radius, petals=6):
    inner = radius * 0.56
    cr.new_sub_path()
    steps = petals * 12
    for i in range(steps + 1):
        angle = (i / steps) * math.tau
        rad = inner + (radius - inner) * (0.5 + 0.5 * math.cos(angle * petals))
        px = cx + math.cos(angle) * rad
        py = cy + math.sin(angle) * rad
        if i == 0:
            cr.move_to(px, py)
        else:
            cr.line_to(px, py)
    cr.close_path()


def _attached_path(cr, x, y, w, h, r, position, shoulder=18.0, rail=4.0):
    """Draw a Serpantinum / Let concave-shouldered edge-attached dock body."""
    r = max(4.0, min(r, w / 2.0, h / 2.0))
    sh = max(0.0, min(shoulder, r, w / 3.0, h / 3.0))
    if position == 'bottom':
        base = y + h - rail
        cr.new_sub_path()
        cr.move_to(x - sh, y + h)
        cr.line_to(x - sh, base)
        if sh > 0:
            cr.arc_negative(x - sh, base - sh, sh, math.pi / 2, 0)
        cr.line_to(x, y + r)
        cr.arc(x + r, y + r, r, math.pi, math.pi * 1.5)
        cr.line_to(x + w - r, y)
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.line_to(x + w, base - sh)
        if sh > 0:
            cr.arc_negative(x + w + sh, base - sh, sh, math.pi, math.pi / 2)
        cr.line_to(x + w + sh, y + h)
        cr.close_path()
    elif position == 'top':
        base = y + rail
        cr.new_sub_path()
        cr.move_to(x - sh, y)
        cr.line_to(x - sh, base)
        if sh > 0:
            cr.arc(x - sh, base + sh, sh, -math.pi / 2, 0)
        cr.line_to(x, y + h - r)
        cr.arc_negative(x + r, y + h - r, r, math.pi, math.pi / 2)
        cr.line_to(x + w - r, y + h)
        cr.arc_negative(x + w - r, y + h - r, r, math.pi / 2, 0)
        cr.line_to(x + w, base + sh)
        if sh > 0:
            cr.arc(x + w + sh, base + sh, sh, math.pi, math.pi * 1.5)
        cr.line_to(x + w + sh, y)
        cr.close_path()
    elif position == 'left':
        base = x + rail
        cr.new_sub_path()
        cr.move_to(x, y - sh)
        cr.line_to(base, y - sh)
        if sh > 0:
            cr.arc_negative(base + sh, y - sh, sh, math.pi, math.pi / 2)
        cr.line_to(x + w - r, y)
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.line_to(x + w, y + h - r)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.line_to(base + sh, y + h)
        if sh > 0:
            cr.arc_negative(base + sh, y + h + sh, sh, -math.pi / 2, math.pi)
        cr.line_to(x, y + h + sh)
        cr.close_path()
    else:  # right
        base = x + w - rail
        cr.new_sub_path()
        cr.move_to(x + w, y - sh)
        cr.line_to(base, y - sh)
        if sh > 0:
            cr.arc(base - sh, y - sh, sh, 0, math.pi / 2)
        cr.line_to(x + r, y)
        cr.arc_negative(x + r, y + r, r, -math.pi / 2, math.pi)
        cr.line_to(x, y + h - r)
        cr.arc_negative(x + r, y + h - r, r, math.pi, math.pi / 2)
        cr.line_to(base - sh, y + h)
        if sh > 0:
            cr.arc(base - sh, y + h + sh, sh, -math.pi / 2, 0)
        cr.line_to(x + w, y + h + sh)
        cr.close_path()


def compute_layout(config, items, max_main=None):
    """Compute pure geometry for slots, dividers, dock pill and window surface.

    Returns a dictionary used by both the live GTK layer-shell daemon and the
    interactive preview canvas in Let Settings.
    """
    position = config.get('position', 'bottom')
    horizontal = position in ('bottom', 'top')
    floating = bool(config.get('floating', True))
    icon_size = int(config.get('icon_size', 44))
    spacing = int(config.get('spacing', 8))
    icon_tiles = bool(config.get('icon_tiles', True))
    show_launcher = bool(config.get('show_launcher', True))
    radius = int(config.get('radius', 22))
    edge_margin = int(config.get('edge_margin', 10)) if floating else 0

    pinned = [it for it in items if it.get('pinned')]
    running = [it for it in items if not it.get('pinned')]

    entries = []
    if show_launcher:
        entries.append({'kind': 'launcher', 'id': '__launcher__', 'name': 'Applications'})
        if pinned or running:
            entries.append({'kind': 'divider'})
    for it in pinned:
        entries.append({'kind': 'app', 'item': it, 'id': it['id'], 'name': it['name']})
    if pinned and running:
        entries.append({'kind': 'divider'})
    for it in running:
        entries.append({'kind': 'app', 'item': it, 'id': it['id'], 'name': it['name']})

    if not entries:
        entries.append({'kind': 'launcher', 'id': '__launcher__', 'name': 'Applications'})

    tile_pad = 6 if icon_tiles else 4
    slot = icon_size + tile_pad * 2
    divider_w = 14
    pad_main = 12
    pad_cross = 10
    indicator_space = 5

    # Shrink icons gently if dock exceeds monitor main axis.
    n_apps = sum(1 for e in entries if e['kind'] != 'divider')
    n_div = sum(1 for e in entries if e['kind'] == 'divider')
    n_gaps = max(0, len(entries) - 1)

    def _measure(cur_slot, cur_spacing):
        return pad_main * 2 + n_apps * cur_slot + n_div * divider_w + n_gaps * cur_spacing

    main_len = _measure(slot, spacing)
    if max_main is not None and main_len > max_main - 24:
        avail = max(120, max_main - 24)
        fixed = pad_main * 2 + n_div * divider_w
        if fixed + n_apps * (20 + tile_pad * 2) > avail:
            tile_pad = max(2, tile_pad - 2)
        per_app_budget = max(16.0, (avail - fixed - n_gaps * max(2, spacing // 2)) / max(1, n_apps))
        icon_size = max(16, min(icon_size, int(per_app_budget - tile_pad * 2)))
        slot = icon_size + tile_pad * 2
        spacing = max(2, min(spacing, int((avail - fixed - n_apps * slot) / max(1, n_gaps))))
        main_len = _measure(slot, spacing)

    cross_len = pad_cross * 2 + slot + indicator_space
    shoulder = 0 if floating else min(18, radius)
    zoom_headroom = 14 if config.get('hover_zoom', True) else 4
    tooltip_headroom = 36

    win_main = main_len + shoulder * 2 + 24
    win_cross = cross_len + edge_margin + zoom_headroom + tooltip_headroom

    if horizontal:
        win_w, win_h = int(math.ceil(win_main)), int(math.ceil(win_cross))
        pill_x = (win_w - main_len) / 2.0
        if position == 'bottom':
            pill_y = win_h - cross_len - edge_margin
        else:
            pill_y = float(edge_margin)
        pill_w, pill_h = float(main_len), float(cross_len)
    else:
        win_w, win_h = int(math.ceil(win_cross)), int(math.ceil(win_main))
        pill_y = (win_h - main_len) / 2.0
        if position == 'left':
            pill_x = float(edge_margin)
        else:
            pill_x = win_w - cross_len - edge_margin
        pill_w, pill_h = float(cross_len), float(main_len)

    # Position each slot and divider along the pill.
    slots = []
    dividers = []
    cursor = (pill_x if horizontal else pill_y) + pad_main
    # Shift icons slightly away from the screen edge to leave room for the running pill.
    if position == 'bottom':
        cross_origin = pill_y + pad_cross - 1
    elif position == 'top':
        cross_origin = pill_y + pad_cross + indicator_space + 1
    elif position == 'left':
        cross_origin = pill_x + pad_cross + indicator_space + 1
    else:
        cross_origin = pill_x + pad_cross - 1

    for entry in entries:
        if entry['kind'] == 'divider':
            if horizontal:
                dividers.append((cursor + divider_w / 2.0, pill_y + 12, cursor + divider_w / 2.0, pill_y + pill_h - 12))
            else:
                dividers.append((pill_x + 12, cursor + divider_w / 2.0, pill_x + pill_w - 12, cursor + divider_w / 2.0))
            cursor += divider_w + spacing
            continue
        if horizontal:
            rect = (cursor, cross_origin, float(slot), float(slot))
        else:
            rect = (cross_origin, cursor, float(slot), float(slot))
        slots.append({**entry, 'rect': rect, 'icon_size': icon_size})
        cursor += slot + spacing

    return {
        'horizontal': horizontal,
        'position': position,
        'floating': floating,
        'win_w': win_w,
        'win_h': win_h,
        'pill': (pill_x, pill_y, pill_w, pill_h),
        'shoulder': shoulder,
        'radius': radius,
        'edge_margin': edge_margin,
        'icon_size': icon_size,
        'slot_size': slot,
        'slots': slots,
        'dividers': dividers,
        'exclusive_zone': int(math.ceil(cross_len + edge_margin + 4)),
    }


def draw_dock(cr, layout, config, colors, icon_resolver, hover_scales=None,
              hovered_index=None, pressed_index=None, hide_progress=0.0):
    """Render the complete dock onto a Cairo context.

    colors: tuple matching palettes.PALETTES[name] -> (name, surface, raised, accent, text, muted)
    hide_progress: 0.0 = fully visible, 1.0 = slid off-edge.
    """
    _, surface_hex, raised_hex, accent_hex, text_hex, muted_hex = colors
    position = layout['position']
    horizontal = layout['horizontal']
    px, py, pw, ph = layout['pill']
    floating = layout['floating']
    radius = layout['radius']
    icon_tiles = bool(config.get('icon_tiles', True))

    # Compute slide translation for autohide.
    slide_dist = (ph if horizontal else pw) + layout['edge_margin'] + 10
    eased = hide_progress * hide_progress * (3.0 - 2.0 * hide_progress)
    tx, ty = 0.0, 0.0
    if position == 'bottom':
        ty = slide_dist * eased
    elif position == 'top':
        ty = -slide_dist * eased
    elif position == 'left':
        tx = -slide_dist * eased
    else:
        tx = slide_dist * eased

    if hide_progress >= 0.995:
        # Subtle 2px accent-tinted edge hint when fully hidden? Keep completely clean like Serpantinum.
        return

    cr.save()
    cr.translate(tx, ty)

    # 1. Dock body surface (floating pill vs concave-shouldered edge-attached).
    if floating:
        _rounded_rect(cr, px, py, pw, ph, radius)
    else:
        _attached_path(cr, px, py, pw, ph, radius, position, shoulder=layout['shoulder'])
    _set_color(cr, surface_hex, 0.94)
    cr.fill_preserve()
    _set_color(cr, text_hex, 0.09 if floating else 0.07)
    cr.set_line_width(1.0)
    cr.stroke()

    # 2. Dividers between launcher / pinned / running.
    if layout['dividers']:
        _set_color(cr, text_hex, 0.14)
        cr.set_line_width(1.5)
        cr.set_line_cap(1)  # CAIRO_LINE_CAP_ROUND
        for x1, y1, x2, y2 in layout['dividers']:
            cr.move_to(x1, y1)
            cr.line_to(x2, y2)
        cr.stroke()

    # 3. Slots (launcher + apps).
    hover_scales = hover_scales or {}
    for idx, slot in enumerate(layout['slots']):
        sx, sy, sw, sh = slot['rect']
        cx, cy = sx + sw / 2.0, sy + sh / 2.0
        scale = hover_scales.get(idx, 1.0)
        if pressed_index == idx:
            scale *= 0.92

        lift = (scale - 1.0) * 34.0 if config.get('hover_zoom', True) else 0.0
        lx, ly = 0.0, 0.0
        if position == 'bottom':
            ly = -lift
        elif position == 'top':
            ly = lift
        elif position == 'left':
            lx = lift
        else:
            lx = -lift

        item = slot.get('item')
        is_launcher = slot['kind'] == 'launcher'
        is_active = bool(item and item.get('active'))
        win_count = len(item.get('windows', ())) if item else 0
        is_hovered = hovered_index == idx

        cr.save()
        cr.translate(cx + lx, cy + ly)
        cr.scale(scale, scale)

        # Optional squircle tile behind each icon (Serpantinum distinctPills).
        tile_r = min(14.0, sw * 0.28)
        if icon_tiles or is_active or is_hovered:
            _rounded_rect(cr, -sw / 2.0, -sh / 2.0, sw, sh, tile_r)
            if is_active:
                _set_color(cr, accent_hex, 0.22)
                cr.fill_preserve()
                _set_color(cr, accent_hex, 0.45)
                cr.set_line_width(1.1)
                cr.stroke()
            elif is_hovered:
                _set_color(cr, accent_hex if is_launcher else raised_hex, 0.28 if is_launcher else 0.95)
                cr.fill_preserve()
                _set_color(cr, text_hex, 0.14)
                cr.set_line_width(1.0)
                cr.stroke()
            elif icon_tiles:
                _set_color(cr, raised_hex, 0.82)
                cr.fill()

        # Icon graphic.
        icon_px = slot['icon_size']
        if is_launcher:
            _set_color(cr, accent_hex, 1.0)
            _flower(cr, 0.0, 0.0, icon_px * 0.40, petals=6)
            cr.fill()
            _set_color(cr, surface_hex, 1.0)
            cr.arc(0.0, 0.0, icon_px * 0.13, 0, math.tau)
            cr.fill()
        else:
            rendered = icon_resolver(item, icon_px) if icon_resolver else None
            if rendered is not None:
                rendered(cr, -icon_px / 2.0, -icon_px / 2.0, icon_px)
            else:
                # Crisp geometric monogram fallback when no icon theme entry exists.
                r_box = icon_px * 0.44
                _rounded_rect(cr, -r_box, -r_box, r_box * 2, r_box * 2, r_box * 0.42)
                _set_color(cr, accent_hex if is_active else raised_hex, 0.95)
                cr.fill()
                initial = (slot['name'][:1] or '?').upper()
                cr.select_font_face('Google Sans', 0, 1)
                cr.set_font_size(icon_px * 0.44)
                ext = cr.text_extents(initial)
                _set_color(cr, surface_hex if is_active else text_hex, 1.0)
                cr.move_to(-(ext.width / 2.0 + ext.x_bearing), -(ext.height / 2.0 + ext.y_bearing))
                cr.show_text(initial)

        cr.restore()

        # Running / active indicator on the screen-edge side of the slot (fixed baseline).
        if win_count > 0:
            _draw_indicator(cr, sx, sy, sw, sh, position, is_active, win_count, accent_hex, muted_hex)

    # 4. Crisp pill tooltip for hovered item (never obscured, never shows window titles).
    if hovered_index is not None and 0 <= hovered_index < len(layout['slots']) and hide_progress < 0.05:
        slot = layout['slots'][hovered_index]
        label = slot['name']
        item = slot.get('item')
        if item and len(item.get('windows', ())) > 1:
            label = f"{label} ({len(item['windows'])})"
        _draw_tooltip(cr, slot['rect'], layout, label, surface_hex, text_hex, accent_hex)

    cr.restore()


def _draw_indicator(cr, sx, sy, sw, sh, position, is_active, count, accent_hex, muted_hex):
    dots = min(3, count)
    if is_active:
        pill_long = min(18.0, sw * 0.36)
        pill_thick = 3.5
        _set_color(cr, accent_hex, 1.0)
        if position == 'bottom':
            _rounded_rect(cr, sx + (sw - pill_long) / 2.0, sy + sh + 3.0, pill_long, pill_thick, pill_thick / 2.0)
        elif position == 'top':
            _rounded_rect(cr, sx + (sw - pill_long) / 2.0, sy - 3.0 - pill_thick, pill_long, pill_thick, pill_thick / 2.0)
        elif position == 'left':
            _rounded_rect(cr, sx - 3.0 - pill_thick, sy + (sh - pill_long) / 2.0, pill_thick, pill_long, pill_thick / 2.0)
        else:
            _rounded_rect(cr, sx + sw + 3.0, sy + (sh - pill_long) / 2.0, pill_thick, pill_long, pill_thick / 2.0)
        cr.fill()
    else:
        dot_r = 2.0
        gap = 6.5
        span = (dots - 1) * gap
        _set_color(cr, muted_hex, 0.85)
        for i in range(dots):
            off = -span / 2.0 + i * gap
            if position == 'bottom':
                cr.arc(sx + sw / 2.0 + off, sy + sh + 4.7, dot_r, 0, math.tau)
            elif position == 'top':
                cr.arc(sx + sw / 2.0 + off, sy - 4.7, dot_r, 0, math.tau)
            elif position == 'left':
                cr.arc(sx - 4.7, sy + sh / 2.0 + off, dot_r, 0, math.tau)
            else:
                cr.arc(sx + sw + 4.7, sy + sh / 2.0 + off, dot_r, 0, math.tau)
            cr.fill()


def _draw_tooltip(cr, slot_rect, layout, label, surface_hex, text_hex, accent_hex):
    sx, sy, sw, sh = slot_rect
    position = layout['position']
    px, py, pw, ph = layout['pill']
    cr.select_font_face('Google Sans', 0, 1)
    cr.set_font_size(12.0)
    ext = cr.text_extents(label)
    tw = ext.width + 20.0
    th = 26.0
    if position == 'bottom':
        tx = max(6.0, min(layout['win_w'] - tw - 6.0, sx + sw / 2.0 - tw / 2.0))
        ty = py - th - 8.0
    elif position == 'top':
        tx = max(6.0, min(layout['win_w'] - tw - 6.0, sx + sw / 2.0 - tw / 2.0))
        ty = py + ph + 8.0
    elif position == 'left':
        tx = px + pw + 8.0
        ty = max(6.0, min(layout['win_h'] - th - 6.0, sy + sh / 2.0 - th / 2.0))
    else:
        tx = px - tw - 8.0
        ty = max(6.0, min(layout['win_h'] - th - 6.0, sy + sh / 2.0 - th / 2.0))

    _rounded_rect(cr, tx, ty, tw, th, 11.0)
    _set_color(cr, surface_hex, 0.96)
    cr.fill_preserve()
    _set_color(cr, accent_hex, 0.30)
    cr.set_line_width(1.0)
    cr.stroke()
    _set_color(cr, text_hex, 1.0)
    cr.move_to(tx + 10.0 - ext.x_bearing, ty + (th - ext.height) / 2.0 - ext.y_bearing)
    cr.show_text(label)


def _run_daemon():
    import gi
    gi.require_version('Gtk', '3.0')
    gi.require_version('Gdk', '3.0')
    gi.require_version('GdkPixbuf', '2.0')
    gi.require_version('GtkLayerShell', '0.1')
    gi.require_foreign('cairo')
    from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell as Layer
    import cairo
    import palettes
    import system_settings
    import typing_sound

    runtime_dir = Path(os.environ.get('XDG_RUNTIME_DIR', '/tmp'))
    lock_path = runtime_dir / 'homelet-material-dock.lock'
    lock_file = lock_path.open('w')
    try:
        fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return

    initial_cfg = dock_config.load()
    if not initial_cfg.get('enabled', True):
        return

    def hypr_query(kind):
        out = subprocess.check_output(['hyprctl', '-j', kind], text=True, timeout=2)
        return json.loads(out)

    def hypr_dispatch(*args):
        def _worker():
            try:
                subprocess.run(['hyprctl', 'dispatch', *args], capture_output=True, timeout=3)
            except (OSError, subprocess.SubprocessError):
                pass
        threading.Thread(target=_worker, daemon=True).start()

    def launch_desktop(desktop_id):
        if not desktop_id:
            return
        try:
            app_info = Gio.DesktopAppInfo.new(desktop_id + '.desktop')
            if app_info:
                app_info.launch([], None)
        except Exception:
            pass

    class IconCache:
        def __init__(self):
            self.cache = {}
            self.theme = Gtk.IconTheme.get_default()
            if self.theme:
                self.theme.connect('changed', lambda *_: self.cache.clear())

        def resolve(self, item, size, scale_factor=1):
            if not item or not self.theme:
                return None
            px = max(16, int(round(size * scale_factor)))
            key = (item.get('id'), item.get('wm_class'), px)
            if key in self.cache:
                return self.cache[key]
            gicon = item.get('icon')
            pixbuf = None
            candidates = []
            if gicon is not None:
                candidates.append(gicon)
            names = []
            for raw in (item.get('desktop_id'), item.get('wm_class'), item.get('id')):
                if not raw:
                    continue
                low = str(raw).casefold().removesuffix('.desktop')
                short = low.split('.')[-1]
                for name in (raw, low, short):
                    if name and re.fullmatch(r'[\w.-]+', name) and name not in names:
                        names.append(name)
            if names:
                candidates.append(Gio.ThemedIcon.new_from_names(names))
            for cand in candidates:
                info = self.theme.lookup_by_gicon(cand, px, Gtk.IconLookupFlags.FORCE_SIZE)
                if info:
                    try:
                        pixbuf = info.load_icon()
                        break
                    except GLib.Error:
                        pass
            if pixbuf is None:
                self.cache[key] = None
                return None

            def painter(cr, x, y, draw_size, pb=pixbuf):
                pw, ph = pb.get_width(), pb.get_height()
                if pw <= 0 or ph <= 0:
                    return
                cr.save()
                factor = min(draw_size / pw, draw_size / ph)
                ox = x + (draw_size - pw * factor) / 2.0
                oy = y + (draw_size - ph * factor) / 2.0
                cr.translate(ox, oy)
                cr.scale(factor, factor)
                Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
                cr.paint()
                cr.restore()

            if len(self.cache) > 128:
                self.cache.clear()
            self.cache[key] = painter
            return painter

    class HyprlandWatcher:
        def __init__(self, on_snapshot):
            self.on_snapshot = on_snapshot
            self.stop_event = threading.Event()
            self.thread = threading.Thread(target=self._run, daemon=True)

        def start(self):
            self.thread.start()

        def stop(self):
            self.stop_event.set()

        def _fetch(self):
            try:
                clients = hypr_query('clients')
                monitors = hypr_query('monitors')
                active = hypr_query('activewindow')
                active_addr = active.get('address') if isinstance(active, dict) else None
                GLib.idle_add(self.on_snapshot, clients, monitors, active_addr)
            except (OSError, ValueError, subprocess.SubprocessError):
                pass

        def _run(self):
            self._fetch()
            sig = os.environ.get('HYPRLAND_INSTANCE_SIGNATURE')
            sock_path = Path(os.environ.get('XDG_RUNTIME_DIR', '/tmp')) / 'hypr' / (sig or '') / '.socket2.sock'
            while not self.stop_event.is_set():
                if not sig or not sock_path.exists():
                    if self.stop_event.wait(2.5):
                        return
                    self._fetch()
                    continue
                try:
                    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                        sock.connect(str(sock_path))
                        sock.setblocking(False)
                        pending = b''
                        next_resync = time.monotonic() + 3.0
                        dirty_at = None
                        while not self.stop_event.is_set():
                            now = time.monotonic()
                            timeout = max(0.05, min(0.5, next_resync - now))
                            if dirty_at is not None:
                                timeout = min(timeout, max(0.01, dirty_at - now))
                            ready, _, _ = select.select([sock], [], [], timeout)
                            if ready:
                                chunk = sock.recv(65536)
                                if not chunk:
                                    break
                                lines = (pending + chunk).split(b'\n')
                                pending = lines.pop()
                                if any(line.partition(b'>>')[0] in HYPR_EVENTS for line in lines):
                                    dirty_at = time.monotonic() + 0.04
                            now = time.monotonic()
                            if (dirty_at is not None and now >= dirty_at) or now >= next_resync:
                                dirty_at = None
                                next_resync = now + 3.0
                                self._fetch()
                except OSError:
                    if self.stop_event.wait(1.0):
                        return

    class DockSurface:
        def __init__(self, app, monitor, connector):
            self.app = app
            self.monitor = monitor
            self.connector = connector
            self.layout = None
            self.items = []
            self.hovered_index = None
            self.pressed_index = None
            self.pointer_inside = False
            self.menu_open = False
            self.hover_scales = {}
            self.hide_progress = 0.0
            self.hide_target = 0.0
            self.hide_timer = None
            self.tick_id = None
            self.last_frame = None
            self.cycle_offsets = {}

            win = Gtk.Window()
            self.win = win
            win.set_title('Let Dock')
            win.set_decorated(False)
            win.set_resizable(False)
            win.set_accept_focus(False)
            visual = win.get_screen().get_rgba_visual()
            if visual:
                win.set_visual(visual)
            win.set_app_paintable(True)

            Layer.init_for_window(win)
            Layer.set_namespace(win, 'homelet-dock')
            Layer.set_monitor(win, monitor)
            Layer.set_keyboard_mode(win, Layer.KeyboardMode.NONE)

            area = Gtk.DrawingArea()
            self.area = area
            area.add_events(
                Gdk.EventMask.POINTER_MOTION_MASK
                | Gdk.EventMask.ENTER_NOTIFY_MASK
                | Gdk.EventMask.LEAVE_NOTIFY_MASK
                | Gdk.EventMask.BUTTON_PRESS_MASK
                | Gdk.EventMask.BUTTON_RELEASE_MASK
                | Gdk.EventMask.SCROLL_MASK
            )
            area.connect('draw', self._on_draw)
            area.connect('motion-notify-event', self._on_motion)
            area.connect('enter-notify-event', self._on_enter)
            area.connect('leave-notify-event', self._on_leave)
            area.connect('button-press-event', self._on_press)
            area.connect('button-release-event', self._on_release)
            win.add(area)
            win.connect('realize', lambda *_: self._update_input_region())
            win.connect('destroy', self._on_destroy)

            self.apply_config()
            self.rebuild_items()
            win.show_all()

        def _on_destroy(self, *_):
            if self.hide_timer:
                GLib.source_remove(self.hide_timer)
                self.hide_timer = None
            if self.tick_id:
                self.area.remove_tick_callback(self.tick_id)
                self.tick_id = None

        def destroy(self):
            self.win.destroy()

        def _monitor_bounds(self):
            geom = self.monitor.get_geometry()
            return max(320, geom.width), max(240, geom.height)

        def apply_config(self):
            cfg = self.app.config
            pos = cfg['position']
            Layer.set_layer(self.win, Layer.Layer.TOP if cfg['on_top'] else Layer.Layer.BOTTOM)
            for edge in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
                Layer.set_anchor(self.win, edge, False)
                Layer.set_margin(self.win, edge, 0)
            edge_map = {
                'bottom': Layer.Edge.BOTTOM,
                'top': Layer.Edge.TOP,
                'left': Layer.Edge.LEFT,
                'right': Layer.Edge.RIGHT,
            }
            Layer.set_anchor(self.win, edge_map[pos], True)
            self.rebuild_items()

        def rebuild_items(self):
            cfg = self.app.config
            self.items = dock_config.build_items(
                cfg,
                self.app.clients,
                active_address=self.app.active_address,
                active_workspaces=self.app.active_workspaces,
                monitor_name=self.connector,
                catalog=self.app.catalog,
            )
            mw, mh = self._monitor_bounds()
            max_main = mw if cfg['position'] in ('bottom', 'top') else mh
            self.layout = compute_layout(cfg, self.items, max_main=max_main)
            self.area.set_size_request(self.layout['win_w'], self.layout['win_h'])
            self.win.resize(self.layout['win_w'], self.layout['win_h'])
            if cfg['exclusive'] and cfg['autohide'] == 'never':
                Layer.set_exclusive_zone(self.win, self.layout['exclusive_zone'])
            else:
                Layer.set_exclusive_zone(self.win, 0)
            if self.hovered_index is not None and self.hovered_index >= len(self.layout['slots']):
                self.hovered_index = None
            self.evaluate_autohide()
            self._update_input_region()
            self.area.queue_draw()

        def evaluate_autohide(self):
            cfg = self.app.config
            if self.pointer_inside or self.menu_open:
                self._cancel_hide_timer()
                self._set_hide_target(0.0)
                return
            mon_info = self.app.monitors_by_name.get(self.connector)
            _, _, pw, ph = self.layout['pill']
            want_hide = dock_config.should_hide(cfg, mon_info, (pw, ph), self.app.clients)
            if want_hide:
                if self.hide_target < 0.5 and self.hide_timer is None:
                    delay = int(cfg.get('autohide_delay', 800))
                    self.hide_timer = GLib.timeout_add(delay, self._trigger_hide)
            else:
                self._cancel_hide_timer()
                self._set_hide_target(0.0)

        def _cancel_hide_timer(self):
            if self.hide_timer is not None:
                GLib.source_remove(self.hide_timer)
                self.hide_timer = None

        def _trigger_hide(self):
            self.hide_timer = None
            if not self.pointer_inside and not self.menu_open:
                self._set_hide_target(1.0)
            return False

        def _set_hide_target(self, target):
            self.hide_target = float(target)
            if not self.app.animations_enabled:
                self.hide_progress = self.hide_target
                self._update_input_region()
                self.area.queue_draw()
                return
            self._ensure_tick()

        def _ensure_tick(self):
            if self.tick_id is None:
                self.last_frame = None
                self.tick_id = self.area.add_tick_callback(self._tick)

        def _tick(self, _, clock):
            now = clock.get_frame_time() / 1_000_000.0
            dt = 1.0 / 60.0 if self.last_frame is None else min(0.05, max(0.001, now - self.last_frame))
            self.last_frame = now
            active = False

            # Smooth hide slide (~220ms).
            diff = self.hide_target - self.hide_progress
            if abs(diff) > 0.004:
                step = min(abs(diff), dt * 4.8)
                self.hide_progress += math.copysign(step, diff)
                active = True
            else:
                self.hide_progress = self.hide_target

            # Smooth hover zoom with subtle neighbor falloff.
            zoom_on = bool(self.app.config.get('hover_zoom', True)) and self.app.animations_enabled
            for idx in range(len(self.layout['slots'])):
                target_scale = 1.0
                if zoom_on and self.hovered_index is not None and self.hide_progress < 0.2:
                    dist = abs(idx - self.hovered_index)
                    if dist == 0:
                        target_scale = 1.18
                    elif dist == 1:
                        target_scale = 1.07
                cur = self.hover_scales.get(idx, 1.0)
                sdiff = target_scale - cur
                if abs(sdiff) > 0.003:
                    self.hover_scales[idx] = cur + sdiff * min(1.0, dt * 16.0)
                    active = True
                else:
                    self.hover_scales[idx] = target_scale

            self._update_input_region()
            self.area.queue_draw()
            if not active:
                self.tick_id = None
                return False
            return True

        def _update_input_region(self):
            gdk_win = self.win.get_window()
            if gdk_win is None or self.layout is None:
                return
            pos = self.layout['position']
            w, h = self.layout['win_w'], self.layout['win_h']
            px, py, pw, ph = self.layout['pill']
            sh = self.layout['shoulder']
            region = cairo.Region()
            # Always keep a thin 5px edge trigger along the dock's span so autohide reveals reliably.
            trig = 5
            if pos == 'bottom':
                region.union(cairo.RectangleInt(int(px - sh), h - trig, int(pw + sh * 2), trig))
            elif pos == 'top':
                region.union(cairo.RectangleInt(int(px - sh), 0, int(pw + sh * 2), trig))
            elif pos == 'left':
                region.union(cairo.RectangleInt(0, int(py - sh), trig, int(ph + sh * 2)))
            else:
                region.union(cairo.RectangleInt(w - trig, int(py - sh), trig, int(ph + sh * 2)))

            if self.hide_progress < 0.85:
                pad = 6
                if pos == 'bottom':
                    region.union(cairo.RectangleInt(int(px - sh), int(py - pad), int(pw + sh * 2), int(h - py + pad)))
                elif pos == 'top':
                    region.union(cairo.RectangleInt(int(px - sh), 0, int(pw + sh * 2), int(py + ph + pad)))
                elif pos == 'left':
                    region.union(cairo.RectangleInt(0, int(py - sh), int(px + pw + pad), int(ph + sh * 2)))
                else:
                    region.union(cairo.RectangleInt(int(px - pad), int(py - sh), int(w - px + pad), int(ph + sh * 2)))

            gdk_win.input_shape_combine_region(region, 0, 0)

        def _hit_slot(self, x, y):
            if not self.layout or self.hide_progress > 0.35:
                return None
            margin = 4.0
            for idx, slot in enumerate(self.layout['slots']):
                sx, sy, sw, sh = slot['rect']
                if sx - margin <= x <= sx + sw + margin and sy - margin <= y <= sy + sh + margin:
                    return idx
            return None

        def _on_enter(self, _, event):
            self.pointer_inside = True
            self._cancel_hide_timer()
            self._set_hide_target(0.0)
            self._update_hover(event.x, event.y)
            return False

        def _on_leave(self, _, event):
            if event.detail == Gdk.NotifyType.INFERIOR:
                return False
            self.pointer_inside = False
            self.hovered_index = None
            self.pressed_index = None
            if self.app.animations_enabled:
                self._ensure_tick()
            else:
                self.hover_scales.clear()
                self.area.queue_draw()
            self.evaluate_autohide()
            return False

        def _on_motion(self, _, event):
            self.pointer_inside = True
            if self.hide_target > 0.5:
                self._cancel_hide_timer()
                self._set_hide_target(0.0)
            self._update_hover(event.x, event.y)
            return False

        def _update_hover(self, x, y):
            hit = self._hit_slot(x, y)
            if hit != self.hovered_index:
                self.hovered_index = hit
                if self.app.animations_enabled:
                    self._ensure_tick()
                else:
                    self.hover_scales = {hit: 1.12} if (hit is not None and self.app.config.get('hover_zoom', True)) else {}
                    self.area.queue_draw()

        def _on_press(self, _, event):
            hit = self._hit_slot(event.x, event.y)
            if hit is None:
                if event.button == 3:
                    self._open_dock_menu(event)
                return False
            self.pressed_index = hit
            self.area.queue_draw()
            if event.button == 3:
                typing_sound.play('button')
                self._open_slot_menu(self.layout['slots'][hit], event)
                self.pressed_index = None
                self.area.queue_draw()
            return True

        def _on_release(self, _, event):
            hit = self._hit_slot(event.x, event.y)
            pressed = self.pressed_index
            self.pressed_index = None
            self.area.queue_draw()
            if hit is None or hit != pressed:
                return False
            slot = self.layout['slots'][hit]
            if event.button == 1:
                typing_sound.play('button')
                self._activate_slot(slot, event)
            elif event.button == 2:
                typing_sound.play('button')
                if slot['kind'] == 'launcher':
                    self._launch_app_search()
                elif slot['item'].get('desktop_id'):
                    launch_desktop(slot['item']['desktop_id'])
            return True

        def _launch_app_search(self):
            subprocess.Popen(
                [sys.executable, str(HERE / 'launcher.py')],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )

        def _open_settings(self):
            subprocess.Popen(
                [sys.executable, str(HERE / 'settings.py'), '--page', 'dock'],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )

        def _focus_window(self, address):
            if address and ADDR_RE.fullmatch(address):
                hypr_dispatch('focuswindow', f'address:{address}')

        def _close_window(self, address):
            if address and ADDR_RE.fullmatch(address):
                hypr_dispatch('closewindow', f'address:{address}')

        def _activate_slot(self, slot, event):
            if slot['kind'] == 'launcher':
                self._launch_app_search()
                return
            item = slot['item']
            windows = item.get('windows') or []
            if not windows:
                launch_desktop(item.get('desktop_id'))
                return
            if len(windows) == 1:
                self._focus_window(windows[0]['address'])
                return
            action = self.app.config.get('click_action', 'cycle')
            if action == 'picker':
                self._open_slot_menu(slot, event, windows_only=True)
                return
            if action == 'focus':
                self._focus_window(windows[0]['address'])
                return
            # Cycle cleanly through open instances of this app.
            focused_idx = next((i for i, w in enumerate(windows) if w.get('focused')), None)
            if focused_idx is not None:
                target = windows[(focused_idx + 1) % len(windows)]
            else:
                offset = self.cycle_offsets.get(item['id'], 0) % len(windows)
                target = windows[offset]
                self.cycle_offsets[item['id']] = (offset + 1) % len(windows)
            self._focus_window(target['address'])

        def _show_menu(self, menu, event):
            self.menu_open = True
            self._cancel_hide_timer()
            self._set_hide_target(0.0)

            def on_done(*_):
                self.menu_open = False
                self.evaluate_autohide()

            menu.connect('deactivate', on_done)
            menu.connect('cancel', on_done)
            menu.show_all()
            menu.popup_at_pointer(event)

        def _open_dock_menu(self, event):
            menu = Gtk.Menu()
            menu.get_style_context().add_class('dock-menu')
            settings_item = Gtk.MenuItem(label='Dock settings…')
            settings_item.connect('activate', lambda *_: self._open_settings())
            menu.append(settings_item)
            self._show_menu(menu, event)

        def _open_slot_menu(self, slot, event, windows_only=False):
            menu = Gtk.Menu()
            menu.get_style_context().add_class('dock-menu')
            if slot['kind'] == 'launcher':
                open_item = Gtk.MenuItem(label='Open application search')
                open_item.connect('activate', lambda *_: self._launch_app_search())
                menu.append(open_item)
                menu.append(Gtk.SeparatorMenuItem())
                settings_item = Gtk.MenuItem(label='Dock settings…')
                settings_item.connect('activate', lambda *_: self._open_settings())
                menu.append(settings_item)
                self._show_menu(menu, event)
                return

            item = slot['item']
            header = Gtk.MenuItem(label=item['name'])
            header.set_sensitive(False)
            menu.append(header)

            windows = item.get('windows') or []
            if windows:
                menu.append(Gtk.SeparatorMenuItem())
                for idx, win in enumerate(windows, 1):
                    ws = win.get('workspace')
                    tag = f'Window {idx} · Workspace {ws}' if ws else f'Window {idx}'
                    if win.get('focused'):
                        tag += '  ●'
                    row = Gtk.MenuItem(label=tag)
                    row.connect('activate', lambda _, a=win['address']: self._focus_window(a))
                    menu.append(row)

            if not windows_only:
                menu.append(Gtk.SeparatorMenuItem())
                desktop_id = item.get('desktop_id')
                if desktop_id:
                    new_win = Gtk.MenuItem(label='New window' if windows else 'Launch')
                    new_win.connect('activate', lambda *_: launch_desktop(desktop_id))
                    menu.append(new_win)
                pin_id = desktop_id or item.get('id')
                if item.get('pinned'):
                    unpin = Gtk.MenuItem(label='Unpin from dock')
                    unpin.connect('activate', lambda *_: self._mutate_pin(pin_id, False))
                    menu.append(unpin)
                elif dock_config.normalize_desktop_id(pin_id):
                    pin = Gtk.MenuItem(label='Pin to dock')
                    pin.connect('activate', lambda *_: self._mutate_pin(pin_id, True))
                    menu.append(pin)
                if windows:
                    close_label = 'Close all windows' if len(windows) > 1 else 'Close window'
                    close_all = Gtk.MenuItem(label=close_label)
                    close_all.connect('activate', lambda *_: [self._close_window(w['address']) for w in windows])
                    menu.append(close_all)
                menu.append(Gtk.SeparatorMenuItem())
                settings_item = Gtk.MenuItem(label='Dock settings…')
                settings_item.connect('activate', lambda *_: self._open_settings())
                menu.append(settings_item)

            self._show_menu(menu, event)

        def _mutate_pin(self, desktop_id, pin):
            try:
                if pin:
                    self.app.config = dock_config.pin_app(desktop_id, catalog=self.app.catalog)
                else:
                    self.app.config = dock_config.unpin_app(desktop_id, catalog=self.app.catalog)
                self.app.refresh_surfaces()
            except ValueError:
                pass

        def _on_draw(self, widget, cr):
            cr.set_operator(cairo.OPERATOR_SOURCE)
            cr.set_source_rgba(0, 0, 0, 0)
            cr.paint()
            cr.set_operator(cairo.OPERATOR_OVER)
            scale_factor = max(1, widget.get_scale_factor())
            draw_dock(
                cr,
                self.layout,
                self.app.config,
                self.app.colors,
                icon_resolver=lambda item, px: self.app.icons.resolve(item, px, scale_factor),
                hover_scales=self.hover_scales,
                hovered_index=self.hovered_index,
                pressed_index=self.pressed_index,
                hide_progress=self.hide_progress,
            )
            return True

    class DockApp:
        def __init__(self):
            self.display = Gdk.Display.get_default()
            self.screen = Gdk.Screen.get_default()
            self.catalog = dock_config.installed_catalog()
            self.config = dock_config.load(catalog=self.catalog)
            self.colors = palettes.PALETTES[palettes.selected()]
            self.animations_enabled = self._read_animations()
            self.icons = IconCache()
            self.clients = []
            self.monitors_by_name = {}
            self.active_workspaces = {}
            self.active_address = None
            self.surfaces = {}
            self.css = Gtk.CssProvider()
            self._apply_css()
            Gtk.StyleContext.add_provider_for_screen(
                self.screen, self.css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

            self.watcher = HyprlandWatcher(self.on_snapshot)
            self.watcher.start()

            self._sync_monitors()
            self.display.connect('monitor-added', lambda *_: self._sync_monitors())
            self.display.connect('monitor-removed', lambda *_: self._sync_monitors())

            dock_config.STATE_DIR.mkdir(parents=True, exist_ok=True)
            self._reload_timer = None
            self._file_monitor = Gio.File.new_for_path(str(dock_config.STATE_DIR)).monitor_directory(
                Gio.FileMonitorFlags.NONE, None
            )
            self._file_monitor.connect('changed', self._on_state_changed)

            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGHUP, self._on_sighup)
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, self._quit)
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, self._quit)

        def _read_animations(self):
            try:
                return bool(system_settings.read().get('animations', True))
            except Exception:
                return True

        def _apply_css(self):
            _, surface, raised, accent, text, muted = self.colors
            data = f'''
                window {{ background: transparent; }}
                menu.dock-menu {{
                    background: {surface};
                    color: {text};
                    border: 1px solid alpha({text}, 0.12);
                    border-radius: 16px;
                    padding: 6px;
                }}
                menu.dock-menu menuitem {{
                    border-radius: 10px;
                    padding: 6px 12px;
                    color: {text};
                    font-family: "Google Sans", "Noto Sans", sans-serif;
                    font-size: 13px;
                }}
                menu.dock-menu menuitem:hover {{
                    background: alpha({accent}, 0.20);
                    color: {text};
                }}
                menu.dock-menu menuitem:disabled {{
                    color: {muted};
                    font-weight: bold;
                }}
                menu.dock-menu separator {{
                    background: alpha({text}, 0.08);
                    margin: 4px 8px;
                    min-height: 1px;
                }}
            '''
            self.css.load_from_data(data.encode('utf-8'))

        def _connector_for(self, index):
            try:
                return self.screen.get_monitor_plug_name(index) or f'monitor-{index}'
            except Exception:
                return f'monitor-{index}'

        def _wanted_monitors(self):
            mode = self.config.get('monitor', 'all')
            n = self.display.get_n_monitors()
            monitors = [(self.display.get_monitor(i), self._connector_for(i)) for i in range(n)]
            if not monitors:
                return []
            if mode == 'all':
                return monitors
            if mode == 'primary':
                primary = self.display.get_primary_monitor()
                if primary is not None:
                    for mon, name in monitors:
                        if mon == primary:
                            return [(mon, name)]
                focused_name = next(
                    (name for name, info in self.monitors_by_name.items() if info.get('focused')),
                    None,
                )
                if focused_name:
                    for mon, name in monitors:
                        if name == focused_name:
                            return [(mon, name)]
                return [monitors[0]]
            matched = [(mon, name) for mon, name in monitors if name == mode]
            return matched if matched else [monitors[0]]

        def _sync_monitors(self):
            wanted = self._wanted_monitors()
            wanted_set = {mon for mon, _ in wanted}
            for mon in list(self.surfaces):
                if mon not in wanted_set:
                    self.surfaces.pop(mon).destroy()
            for mon, connector in wanted:
                if mon not in self.surfaces:
                    self.surfaces[mon] = DockSurface(self, mon, connector)
                else:
                    self.surfaces[mon].connector = connector
                    self.surfaces[mon].apply_config()

        def refresh_surfaces(self):
            self._sync_monitors()
            for surf in self.surfaces.values():
                surf.rebuild_items()

        def on_snapshot(self, clients, monitors, active_address):
            self.clients = clients or []
            self.monitors_by_name = {m['name']: m for m in (monitors or []) if isinstance(m, dict) and m.get('name')}
            self.active_workspaces = {
                name: (info.get('activeWorkspace') or {}).get('id')
                for name, info in self.monitors_by_name.items()
            }
            self.active_address = active_address
            for surf in self.surfaces.values():
                surf.rebuild_items()
            return False

        def reload(self):
            self.catalog = dock_config.installed_catalog()
            self.config = dock_config.load(catalog=self.catalog)
            if not self.config.get('enabled', True):
                self._quit()
                return
            self.colors = palettes.PALETTES[palettes.selected()]
            self.animations_enabled = self._read_animations()
            self._apply_css()
            self.refresh_surfaces()

        def _on_sighup(self):
            self.reload()
            return True

        def _on_state_changed(self, _monitor, file, other, _event):
            names = {f.get_basename() for f in (file, other) if f is not None}
            if not (names & {'dock.json', 'palette.json', 'system.json'}):
                return
            if self._reload_timer is not None:
                GLib.source_remove(self._reload_timer)

            def _apply():
                self._reload_timer = None
                self.reload()
                return False

            self._reload_timer = GLib.timeout_add(80, _apply)

        def _quit(self):
            self.watcher.stop()
            for surf in list(self.surfaces.values()):
                surf.destroy()
            self.surfaces.clear()
            Gtk.main_quit()
            return False

    app = DockApp()
    try:
        Gtk.main()
    finally:
        app.watcher.stop()
        lock_file.close()


if __name__ == '__main__':
    _run_daemon()
