"""Interactive multi-monitor layout studio and Hyprland display persistence."""
import copy
import json
import math
import re
import time

import settings_backend as backend

OUTPUT_RE = re.compile(r'^[A-Za-z0-9_.:-]+$')
MODE_RE = re.compile(r'^(\d+)x(\d+)@(\d+(?:\.\d+)?)(?:Hz)?$', re.IGNORECASE)
TRANSFORM_ANGLES = (0, 90, 180, 270)
VRR_LABELS = (
    (0, 'Off'),
    (1, 'Always on'),
    (2, 'Fullscreen only'),
    (3, 'Fullscreen video / game'),
)
SCALE_PRESETS = (1.0, 1.25, 1.5, 1.75, 2.0)


def is_rotated(transform):
    return int(transform or 0) in (1, 3, 5, 7)


def transform_parts(transform):
    t = int(transform or 0) % 8
    return (t % 4) * 90, t >= 4


def make_transform(angle, flipped=False):
    step = (int(angle) // 90) % 4
    return (4 if flipped else 0) + step


def parse_mode(text):
    match = MODE_RE.fullmatch(str(text or '').strip())
    if not match:
        return None
    w, h, hz = int(match.group(1)), int(match.group(2)), float(match.group(3))
    if not (320 <= w <= 15360 and 200 <= h <= 15360 and 20.0 <= hz <= 1000.0):
        return None
    return w, h, hz


def available_modes(raw):
    """Return sorted [(width, height, [hz_desc, ...]), ...] for a monitor JSON dict."""
    grouped = {}
    preferred = None
    for idx, entry in enumerate(raw.get('availableModes') or []):
        parsed = parse_mode(entry)
        if not parsed:
            continue
        w, h, hz = parsed
        if idx == 0:
            preferred = parsed
        bucket = grouped.setdefault((w, h), [])
        if not any(abs(existing - hz) < 0.05 for existing in bucket):
            bucket.append(hz)

    cur_w = int(raw.get('width') or 1920)
    cur_h = int(raw.get('height') or 1080)
    cur_hz = float(raw.get('refreshRate') or 60.0)
    if cur_w >= 320 and cur_h >= 200 and cur_hz >= 20.0:
        bucket = grouped.setdefault((cur_w, cur_h), [])
        if not any(abs(existing - cur_hz) < 0.05 for existing in bucket):
            bucket.append(cur_hz)
        if preferred is None:
            preferred = (cur_w, cur_h, cur_hz)

    rows = []
    for (w, h), rates in sorted(grouped.items(), key=lambda kv: (kv[0][0] * kv[0][1], kv[0][0], kv[0][1]), reverse=True):
        rows.append((w, h, sorted(rates, reverse=True)))
    return rows, preferred


def draft_from_monitors(raw_monitors):
    """Normalize `hyprctl monitors all -j` output into mutable editor dicts."""
    result = []
    for raw in raw_monitors or []:
        name = str(raw.get('name') or '').strip()
        if not name or not OUTPUT_RE.fullmatch(name):
            continue
        modes, preferred = available_modes(raw)
        w = int(raw.get('width') or (preferred[0] if preferred else 1920))
        h = int(raw.get('height') or (preferred[1] if preferred else 1080))
        hz = float(raw.get('refreshRate') or (preferred[2] if preferred else 60.0))
        if modes and not any(mw == w and mh == h for mw, mh, _ in modes):
            w, h, hz = preferred or (modes[0][0], modes[0][1], modes[0][2][0])
        elif modes:
            rates = next(r for mw, mh, r in modes if mw == w and mh == h)
            hz = min(rates, key=lambda r: abs(r - hz))
        scale = float(raw.get('scale') or 1.0)
        if not math.isfinite(scale) or scale < 0.5 or scale > 4.0:
            scale = 1.0
        vrr_raw = raw.get('vrr', 0)
        vrr = int(vrr_raw) if isinstance(vrr_raw, (int, bool)) else 0
        vrr = max(0, min(3, vrr))
        fmt = str(raw.get('currentFormat') or '')
        bitdepth = 10 if '2101010' in fmt or '10' in fmt and 'RGB' in fmt.upper() else 8
        desc = str(raw.get('description') or '').strip()
        make = str(raw.get('make') or '').strip()
        model = str(raw.get('model') or '').strip()
        subtitle = ' '.join(p for p in (make, model) if p) or desc or name
        result.append({
            'name': name,
            'description': desc,
            'subtitle': subtitle,
            'width': w,
            'height': h,
            'refresh': round(hz, 3),
            'x': int(raw.get('x') or 0),
            'y': int(raw.get('y') or 0),
            'scale': round(scale, 2),
            'transform': int(raw.get('transform') or 0) % 8,
            'vrr': vrr,
            'bitdepth': bitdepth,
            'disabled': bool(raw.get('disabled', False)),
            'focused': bool(raw.get('focused', False)),
            'modes': modes,
            'preferred': preferred,
        })
    result.sort(key=lambda m: (m['disabled'], m['x'], m['y'], m['name']))
    return result


def logical_size(mon):
    """Return logical (width, height) in Hyprland global cursor coordinates."""
    w = int(mon['width'])
    h = int(mon['height'])
    if is_rotated(mon.get('transform', 0)):
        w, h = h, w
    scale = max(0.5, float(mon.get('scale', 1.0)))
    return max(1, round(w / scale)), max(1, round(h / scale))


def rect(mon):
    lw, lh = logical_size(mon)
    return int(mon['x']), int(mon['y']), lw, lh


def overlap_area(r1, r2):
    x1, y1, w1, h1 = r1
    x2, y2, w2, h2 = r2
    ox = min(x1 + w1, x2 + w2) - max(x1, x2)
    oy = min(y1 + h1, y2 + h2) - max(y1, y2)
    return max(0, ox) * max(0, oy)


def shared_edge(r1, r2, tolerance=1):
    """Return ('v', x, y0, y1) or ('h', y, x0, x1) where cursor crosses between two monitors."""
    x1, y1, w1, h1 = r1
    x2, y2, w2, h2 = r2
    if overlap_area(r1, r2) > 0:
        return None
    if abs((x1 + w1) - x2) <= tolerance or abs((x2 + w2) - x1) <= tolerance:
        y0, y1_ = max(y1, y2), min(y1 + h1, y2 + h2)
        if y1_ - y0 > 0:
            edge_x = (x1 + w1) if abs((x1 + w1) - x2) <= tolerance else x1
            return ('v', edge_x, y0, y1_)
    if abs((y1 + h1) - y2) <= tolerance or abs((y2 + h2) - y1) <= tolerance:
        x0, x1_ = max(x1, x2), min(x1 + w1, x2 + w2)
        if x1_ - x0 > 0:
            edge_y = (y1 + h1) if abs((y1 + h1) - y2) <= tolerance else y1
            return ('h', edge_y, x0, x1_)
    return None


def layout_issues(monitors):
    """Inspect active displays for overlaps, cursor gaps, and shared cursor edges."""
    active = [m for m in monitors if not m.get('disabled')]
    rects = {m['name']: rect(m) for m in active}
    overlaps = []
    bridges = []
    adj = {m['name']: set() for m in active}
    for i in range(len(active)):
        for j in range(i + 1, len(active)):
            a, b = active[i]['name'], active[j]['name']
            ra, rb = rects[a], rects[b]
            if overlap_area(ra, rb) > 0:
                overlaps.append((a, b))
            edge = shared_edge(ra, rb, tolerance=0)
            if edge is not None:
                bridges.append((a, b, edge))
                adj[a].add(b)
                adj[b].add(a)

    disconnected = []
    if len(active) > 1:
        start = next((m['name'] for m in active if m.get('focused')), active[0]['name'])
        seen = {start}
        stack = [start]
        while stack:
            cur = stack.pop()
            for nxt in adj[cur]:
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        disconnected = [m['name'] for m in active if m['name'] not in seen]
    return {'overlaps': overlaps, 'disconnected': disconnected, 'bridges': bridges}


def normalize_origin(monitors):
    """Shift active displays so the bounding box starts at (0, 0)."""
    active = [m for m in monitors if not m.get('disabled')]
    if not active:
        return
    min_x = min(int(m['x']) for m in active)
    min_y = min(int(m['y']) for m in active)
    if min_x == 0 and min_y == 0:
        return
    for mon in active:
        mon['x'] = int(mon['x']) - min_x
        mon['y'] = int(mon['y']) - min_y


def snap_drag(monitors, moving_name, raw_x, raw_y, threshold=56):
    """Snap a dragged monitor to sibling edges and alignment lines."""
    moving = next((m for m in monitors if m['name'] == moving_name), None)
    if not moving:
        return round(raw_x), round(raw_y), []
    mw, mh = logical_size(moving)
    others = [m for m in monitors if m['name'] != moving_name and not m.get('disabled')]
    x, y = float(raw_x), float(raw_y)
    best_dx, snap_x, guide_x = threshold + 1, None, None
    best_dy, snap_y, guide_y = threshold + 1, None, None

    for other in others:
        ox, oy, ow, oh = rect(other)
        # Candidate X alignments: touch left/right, align left/right/center
        x_candidates = (
            (ox - mw, ox),
            (ox + ow, ox + ow),
            (ox, ox),
            (ox + ow - mw, ox + ow),
            (ox + (ow - mw) / 2.0, ox + ow / 2.0),
        )
        for cand_x, line_x in x_candidates:
            d = abs(x - cand_x)
            if d <= threshold and d < best_dx:
                best_dx, snap_x, guide_x = d, cand_x, line_x

        y_candidates = (
            (oy - mh, oy),
            (oy + oh, oy + oh),
            (oy, oy),
            (oy + oh - mh, oy + oh),
            (oy + (oh - mh) / 2.0, oy + oh / 2.0),
        )
        for cand_y, line_y in y_candidates:
            d = abs(y - cand_y)
            if d <= threshold and d < best_dy:
                best_dy, snap_y, guide_y = d, cand_y, line_y

    guides = []
    if snap_x is not None:
        x = snap_x
        guides.append(('v', round(guide_x)))
    if snap_y is not None:
        y = snap_y
        guides.append(('h', round(guide_y)))
    return round(x), round(y), guides


def _best_touch_position(moving_w, moving_h, cur_x, cur_y, placed_rects):
    """Find the closest non-overlapping position touching at least one placed display."""
    candidates = []
    for ox, oy, ow, oh in placed_rects:
        # Clamp along the tangent axis so at least a comfortable overlap strip exists for cursor travel.
        min_overlap_y = min(moving_h, oh, 80)
        min_overlap_x = min(moving_w, ow, 80)
        clamped_y = max(oy - moving_h + min_overlap_y, min(oy + oh - min_overlap_y, cur_y))
        clamped_x = max(ox - moving_w + min_overlap_x, min(ox + ow - min_overlap_x, cur_x))
        # Left & right attachments (also include clean top/center/bottom alignments).
        for tx in (ox - moving_w, ox + ow):
            for ty in (clamped_y, oy, oy + round((oh - moving_h) / 2), oy + oh - moving_h):
                candidates.append((round(tx), round(ty)))
        # Top & bottom attachments.
        for ty in (oy - moving_h, oy + oh):
            for tx in (clamped_x, ox, ox + round((ow - moving_w) / 2), ox + ow - moving_w):
                candidates.append((round(tx), round(ty)))

    best = None
    best_dist = float('inf')
    for cx, cy in candidates:
        cand = (cx, cy, moving_w, moving_h)
        if any(overlap_area(cand, other) > 0 for other in placed_rects):
            continue
        if not any(shared_edge(cand, other, tolerance=0) is not None for other in placed_rects):
            continue
        dist = (cx - cur_x) ** 2 + (cy - cur_y) ** 2
        if dist < best_dist:
            best_dist = dist
            best = (cx, cy)
    if best is not None:
        return best
    # Fallback: place immediately to the right of the rightmost display.
    max_x = max(ox + ow for ox, _, ow, _ in placed_rects)
    return max_x, placed_rects[0][1]


def resolve_layout(monitors, anchor_name=None, keep_touching=True):
    """Eliminate overlaps and (when keep_touching) cursor gaps, then normalize to (0, 0)."""
    active = [m for m in monitors if not m.get('disabled')]
    if len(active) <= 1:
        normalize_origin(monitors)
        return

    issues = layout_issues(active)
    if not issues['overlaps'] and (not keep_touching or not issues['disconnected']):
        normalize_origin(monitors)
        return

    # Place anchor (or focused/first) first, then attach remaining displays in order of proximity.
    ordered = list(active)
    if anchor_name and any(m['name'] == anchor_name for m in ordered):
        ordered.sort(key=lambda m: (0 if m['name'] == anchor_name else 1, m['x'], m['y'], m['name']))
    else:
        ordered.sort(key=lambda m: (0 if m.get('focused') else 1, m['x'], m['y'], m['name']))

    placed = [ordered[0]]
    remaining = ordered[1:]
    while remaining:
        placed_rects = [rect(m) for m in placed]
        # Pick the remaining display closest to the already-placed cluster.
        def cluster_dist(mon):
            mx, my, mw, mh = rect(mon)
            mcx, mcy = mx + mw / 2, my + mh / 2
            return min((mcx - (ox + ow / 2)) ** 2 + (mcy - (oy + oh / 2)) ** 2 for ox, oy, ow, oh in placed_rects)

        remaining.sort(key=cluster_dist)
        mon = remaining.pop(0)
        mx, my, mw, mh = rect(mon)
        has_overlap = any(overlap_area((mx, my, mw, mh), pr) > 0 for pr in placed_rects)
        touches = any(shared_edge((mx, my, mw, mh), pr, tolerance=0) is not None for pr in placed_rects)
        if has_overlap or (keep_touching and not touches):
            nx, ny = _best_touch_position(mw, mh, mx, my, placed_rects)
            mon['x'], mon['y'] = nx, ny
        placed.append(mon)
    normalize_origin(monitors)


def arrange_row(monitors, vertical=False):
    """Neatly line up active displays horizontally or vertically with centered alignment."""
    active = [m for m in monitors if not m.get('disabled')]
    if not active:
        return
    if vertical:
        active.sort(key=lambda m: (m['y'], m['x'], m['name']))
        max_w = max(logical_size(m)[0] for m in active)
        cursor_y = 0
        for mon in active:
            lw, lh = logical_size(mon)
            mon['x'] = round((max_w - lw) / 2)
            mon['y'] = cursor_y
            cursor_y += lh
    else:
        active.sort(key=lambda m: (m['x'], m['y'], m['name']))
        max_h = max(logical_size(m)[1] for m in active)
        cursor_x = 0
        for mon in active:
            lw, lh = logical_size(mon)
            mon['x'] = cursor_x
            mon['y'] = round((max_h - lh) / 2)
            cursor_x += lw
    normalize_origin(monitors)


def rotate_monitor(monitors, name, delta_steps=1, keep_touching=True):
    """Rotate a monitor by multiples of 90° around its center and re-resolve cursor edges."""
    mon = next((m for m in monitors if m['name'] == name), None)
    if not mon:
        return
    old_w, old_h = logical_size(mon)
    cx, cy = mon['x'] + old_w / 2.0, mon['y'] + old_h / 2.0
    angle, flipped = transform_parts(mon.get('transform', 0))
    mon['transform'] = make_transform(angle + delta_steps * 90, flipped)
    new_w, new_h = logical_size(mon)
    mon['x'] = round(cx - new_w / 2.0)
    mon['y'] = round(cy - new_h / 2.0)
    resolve_layout(monitors, anchor_name=name, keep_touching=keep_touching)


def spec_for_monitor(mon):
    """Validate and build the canonical rule dict for one monitor."""
    name = str(mon.get('name') or '').strip()
    if not OUTPUT_RE.fullmatch(name):
        raise ValueError(f'Invalid display output name: {name!r}')
    if mon.get('disabled'):
        return {'disabled': True}
    w = int(mon['width'])
    h = int(mon['height'])
    hz = float(mon['refresh'])
    scale = float(mon['scale'])
    x = int(mon['x'])
    y = int(mon['y'])
    transform = int(mon.get('transform', 0))
    vrr = int(mon.get('vrr', 0))
    bitdepth = int(mon.get('bitdepth', 8))
    if not (320 <= w <= 15360 and 200 <= h <= 15360):
        raise ValueError(f'{name}: resolution out of range')
    if not (math.isfinite(hz) and 20.0 <= hz <= 1000.0):
        raise ValueError(f'{name}: refresh rate out of range')
    if not (math.isfinite(scale) and 0.5 <= scale <= 4.0):
        raise ValueError(f'{name}: scale must be between 0.5 and 4.0')
    if not (-32768 <= x <= 32768 and -32768 <= y <= 32768):
        raise ValueError(f'{name}: position out of range')
    if not (0 <= transform <= 7):
        raise ValueError(f'{name}: invalid rotation transform')
    if not (0 <= vrr <= 3):
        raise ValueError(f'{name}: invalid VRR mode')
    if bitdepth not in (8, 10):
        raise ValueError(f'{name}: bitdepth must be 8 or 10')
    spec = {
        'disabled': False,
        'mode': f'{w}x{h}@{hz:.3f}',
        'position': f'{x}x{y}',
        'scale': round(scale, 4),
        'transform': transform,
        'vrr': vrr,
    }
    if bitdepth == 10:
        spec['bitdepth'] = 10
    return spec


def validate_layout(monitors):
    """Validate an entire monitor layout and return {name: spec}."""
    if not monitors:
        raise ValueError('No displays to configure')
    specs = {}
    for mon in monitors:
        name = str(mon.get('name') or '').strip()
        if name in specs:
            raise ValueError(f'Duplicate display {name}')
        specs[name] = spec_for_monitor(mon)
    if not any(not spec['disabled'] for spec in specs.values()):
        raise ValueError('At least one display must remain enabled')
    return specs


def _lua_table(specs):
    parts = ['{']
    for name in sorted(specs):
        spec = specs[name]
        fields = [f'disabled = {"true" if spec["disabled"] else "false"}']
        if not spec['disabled']:
            fields.append(f'mode = "{spec["mode"]}"')
            fields.append(f'position = "{spec["position"]}"')
            fields.append(f'scale = {spec["scale"]:g}')
            fields.append(f'transform = {spec["transform"]}')
            fields.append(f'vrr = {spec["vrr"]}')
            if spec.get('bitdepth') == 10:
                fields.append('bitdepth = 10')
        parts.append(f'  ["{name}"] = {{ {", ".join(fields)} }},')
    parts.append('}')
    return '\n'.join(parts)


def render_lua(monitors):
    specs = validate_layout(monitors)
    return '-- Generated by Let Settings -> Displays.\nreturn ' + _lua_table(specs) + '\n'


def save_state(monitors):
    specs = validate_layout(monitors)
    backend.atomic(
        backend.STATE / 'displays.json',
        (json.dumps(specs, indent=2, sort_keys=True) + '\n').encode(),
    )
    backend.atomic(backend.STATE / 'displays.lua', render_lua(monitors).encode())
    scales = backend.scales()
    for name, spec in specs.items():
        if not spec['disabled'] and 0.75 <= spec['scale'] <= 3.0:
            scales[name] = spec['scale']
    backend.atomic(
        backend.STATE / 'display-scales.conf',
        ''.join(f'{k} {v:g}\n' for k, v in sorted(scales.items())).encode(),
    )
    return specs


def clear_saved_state():
    for filename in ('displays.json', 'displays.lua', 'display-scales.conf'):
        (backend.STATE / filename).unlink(missing_ok=True)


def _eval_displays(specs):
    # Compact single-line Lua expression for `hyprctl eval`.
    lua_expr = 'homelet_apply_displays(' + _lua_table(specs).replace('\n', ' ') + ')'
    reply = backend.run(['hyprctl', 'eval', lua_expr])
    if 'error' in reply.lower():
        raise RuntimeError(reply)
    return reply


def apply_layout(monitors, previous=None, *, persist=True):
    """Apply monitor layout live in Hyprland, rolling back on any failure."""
    specs = validate_layout(monitors)
    prev_specs = validate_layout(previous) if previous else None
    _eval_displays(specs)
    try:
        time.sleep(0.35)
        live = backend.monitors_all()
        live_enabled = [m for m in live if not m.get('disabled')]
        if not live_enabled:
            raise RuntimeError('Hyprland reported no active displays after applying layout')
        if persist:
            save_state(monitors)
    except Exception:
        if prev_specs:
            try:
                _eval_displays(prev_specs)
            except Exception:
                pass
        raise
    return specs


def snapshot_signature(monitors):
    """Stable comparison tuple for dirty-state detection."""
    sig = []
    for mon in sorted(monitors, key=lambda m: m['name']):
        sig.append((
            mon['name'],
            bool(mon['disabled']),
            int(mon['width']),
            int(mon['height']),
            round(float(mon['refresh']), 2),
            int(mon['x']),
            int(mon['y']),
            round(float(mon['scale']), 2),
            int(mon['transform']),
            int(mon['vrr']),
            int(mon.get('bitdepth', 8)),
        ))
    return tuple(sig)


# ---------------------------------------------------------------------------
# Interactive GTK3 + Cairo Monitors Studio UI
# ---------------------------------------------------------------------------

def _hex_rgb(value):
    return tuple(int(value[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


def _rounded(cr, x, y, w, h, r):
    r = min(r, max(0.0, w / 2.0), max(0.0, h / 2.0))
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def _create_canvas_class():
    import cairo
    from gi.repository import Gdk, Gtk

    class DisplayCanvas(Gtk.DrawingArea):
        """Interactive multi-monitor drag-and-drop canvas with cursor bridge indicators."""

        def __init__(self, palette_fn, on_select, on_change, keep_touching_fn):
            super().__init__()
            self._palette = palette_fn
            self._on_select = on_select
            self._on_change = on_change
            self._keep_touching = keep_touching_fn
            self.monitors = []
            self.selected = None
            self.hover = None
            self.drag = None  # (name, grab_dx, grab_dy, start_x, start_y)
            self.guides = []
            self.set_size_request(-1, 300)
            self.add_events(
                Gdk.EventMask.BUTTON_PRESS_MASK
                | Gdk.EventMask.BUTTON_RELEASE_MASK
                | Gdk.EventMask.POINTER_MOTION_MASK
                | Gdk.EventMask.LEAVE_NOTIFY_MASK
            )
            self.connect('draw', self._on_draw)
            self.connect('button-press-event', self._on_press)
            self.connect('motion-notify-event', self._on_motion)
            self.connect('button-release-event', self._on_release)
            self.connect('leave-notify-event', self._on_leave)

        def set_state(self, monitors, selected):
            self.monitors = monitors
            self.selected = selected
            self.queue_draw()

        def _layout_boxes(self):
            """Return list of (mon, rx, ry, rw, rh) including parked disabled displays."""
            active = [m for m in self.monitors if not m.get('disabled')]
            disabled = [m for m in self.monitors if m.get('disabled')]
            boxes = []
            for mon in active:
                x, y, lw, lh = rect(mon)
                boxes.append((mon, float(x), float(y), float(lw), float(lh)))
            if disabled:
                if boxes:
                    max_x = max(x + w for _, x, _, w, _ in boxes) + 260.0
                    top_y = min(y for _, _, y, _, _ in boxes)
                else:
                    max_x, top_y = 0.0, 0.0
                cy = top_y
                for mon in disabled:
                    lw, lh = logical_size(mon)
                    boxes.append((mon, max_x, cy, float(lw), float(lh)))
                    cy += lh + 180.0
            return boxes

        def _viewport(self, w, h, boxes):
            if not boxes:
                return 0.1, w / 2.0, h / 2.0
            min_x = min(x for _, x, _, _, _ in boxes)
            min_y = min(y for _, _, y, _, _ in boxes)
            max_x = max(x + bw for _, x, _, bw, _ in boxes)
            max_y = max(y + bh for _, _, y, _, bh in boxes)
            span_x = max(1200.0, max_x - min_x)
            span_y = max(720.0, max_y - min_y)
            pad = 44.0
            scale = min((w - 2 * pad) / span_x, (h - 2 * pad) / span_y)
            scale = max(0.035, min(0.24, scale))
            cx = (min_x + max_x) / 2.0
            cy = (min_y + max_y) / 2.0
            ox = w / 2.0 - cx * scale
            oy = h / 2.0 - cy * scale
            return scale, ox, oy

        def _screen_to_world(self, sx, sy):
            w, h = self.get_allocated_width(), self.get_allocated_height()
            boxes = self._layout_boxes()
            scale, ox, oy = self._viewport(w, h, boxes)
            return (sx - ox) / scale, (sy - oy) / scale

        def _hit(self, sx, sy):
            w, h = self.get_allocated_width(), self.get_allocated_height()
            boxes = self._layout_boxes()
            scale, ox, oy = self._viewport(w, h, boxes)
            wx, wy = (sx - ox) / scale, (sy - oy) / scale
            # Prefer currently selected display when overlapping.
            ordered = sorted(boxes, key=lambda b: 0 if b[0]['name'] == self.selected else 1)
            for mon, bx, by, bw, bh in ordered:
                if bx <= wx <= bx + bw and by <= wy <= by + bh:
                    return mon, wx, wy
            return None, wx, wy

        def _on_press(self, _, event):
            if event.button != 1:
                return False
            mon, wx, wy = self._hit(event.x, event.y)
            if not mon:
                return False
            self.selected = mon['name']
            self._on_select(mon['name'])
            if not mon.get('disabled') and len([m for m in self.monitors if not m.get('disabled')]) > 1:
                self.drag = (mon['name'], wx - mon['x'], wy - mon['y'], mon['x'], mon['y'])
            self.queue_draw()
            return True

        def _on_motion(self, _, event):
            if self.drag:
                name, grab_dx, grab_dy, _, _ = self.drag
                wx, wy = self._screen_to_world(event.x, event.y)
                nx, ny, guides = snap_drag(self.monitors, name, wx - grab_dx, wy - grab_dy)
                mon = next((m for m in self.monitors if m['name'] == name), None)
                if mon and (mon['x'] != nx or mon['y'] != ny):
                    mon['x'], mon['y'] = nx, ny
                    self.guides = guides
                    self._on_change(live_drag=True)
                    self.queue_draw()
                else:
                    self.guides = guides
                    self.queue_draw()
                return True
            mon, _, _ = self._hit(event.x, event.y)
            new_hover = mon['name'] if mon else None
            if new_hover != self.hover:
                self.hover = new_hover
                self.queue_draw()
            return False

        def _on_release(self, _, event):
            if not self.drag or event.button != 1:
                return False
            name = self.drag[0]
            self.drag = None
            self.guides = []
            resolve_layout(self.monitors, anchor_name=name, keep_touching=self._keep_touching())
            self._on_change(live_drag=False)
            self.queue_draw()
            return True

        def _on_leave(self, *_):
            if self.hover is not None and not self.drag:
                self.hover = None
                self.queue_draw()
            return False

        def _draw_orientation_edge(self, cr, x, y, w, h, transform, accent, alpha):
            """Highlight the physical top edge of the panel so rotation is immediately clear."""
            angle, flipped = transform_parts(transform)
            cr.set_source_rgba(*accent, alpha)
            bar = 4.0
            inset = 16.0
            if angle == 0:
                _rounded(cr, x + inset, y + 4, max(12, w - 2 * inset), bar, 2)
                cr.fill()
            elif angle == 90:
                _rounded(cr, x + 4, y + inset, bar, max(12, h - 2 * inset), 2)
                cr.fill()
            elif angle == 180:
                _rounded(cr, x + inset, y + h - 4 - bar, max(12, w - 2 * inset), bar, 2)
                cr.fill()
            elif angle == 270:
                _rounded(cr, x + w - 4 - bar, y + inset, bar, max(12, h - 2 * inset), 2)
                cr.fill()
            if flipped:
                cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                cr.set_font_size(9.5)
                txt = 'FLIP'
                ext = cr.text_extents(txt)
                cr.move_to(x + w - ext.x_advance - 10, y + 18)
                cr.show_text(txt)

        def _on_draw(self, area, cr):
            w, h = area.get_allocated_width(), area.get_allocated_height()
            if w < 20 or h < 20:
                return False
            _, surface, raised, accent, fg, muted = self._palette()
            sr, sg, sb = _hex_rgb(surface)
            rr, rg, rb = _hex_rgb(raised)
            ar, ag, ab = _hex_rgb(accent)
            fr, fg_, fb = _hex_rgb(fg)
            mr, mg, mb = _hex_rgb(muted)

            # Studio backdrop card
            _rounded(cr, 0, 0, w, h, 20)
            cr.clip()
            bg = cairo.LinearGradient(0, 0, w, h)
            bg.add_color_stop_rgba(0, sr * 0.72, sg * 0.72, sb * 0.72, 1.0)
            bg.add_color_stop_rgba(1, rr * 0.65, rg * 0.65, rb * 0.65, 1.0)
            cr.set_source(bg)
            cr.paint()

            # Subtle coordinate dot grid
            cr.set_source_rgba(fr, fg_, fb, 0.065)
            step = 24
            for gx in range(step, w, step):
                for gy in range(step, h, step):
                    cr.arc(gx, gy, 1.0, 0, math.tau)
                    cr.fill()

            boxes = self._layout_boxes()
            if not boxes:
                cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
                cr.set_font_size(13)
                cr.set_source_rgba(mr, mg, mb, 0.85)
                msg = 'No displays detected'
                ext = cr.text_extents(msg)
                cr.move_to((w - ext.x_advance) / 2, h / 2)
                cr.show_text(msg)
                return False

            scale, ox, oy = self._viewport(w, h, boxes)
            issues = layout_issues(self.monitors)
            overlap_names = {n for pair in issues['overlaps'] for n in pair}
            disconnected_names = set(issues['disconnected'])

            # Snap guide lines while dragging
            if self.guides:
                cr.save()
                cr.set_dash([5.0, 4.0])
                cr.set_line_width(1.2)
                cr.set_source_rgba(ar, ag, ab, 0.65)
                for axis, coord in self.guides:
                    if axis == 'v':
                        sx = ox + coord * scale
                        cr.move_to(sx, 10)
                        cr.line_to(sx, h - 10)
                    else:
                        sy = oy + coord * scale
                        cr.move_to(10, sy)
                        cr.line_to(w - 10, sy)
                    cr.stroke()
                cr.restore()

            # Draw monitors (selected on top)
            ordered = sorted(boxes, key=lambda b: 1 if b[0]['name'] == self.selected else 0)
            for mon, bx, by, bw, bh in ordered:
                sx, sy = ox + bx * scale, oy + by * scale
                sw, sh = max(44.0, bw * scale), max(38.0, bh * scale)
                is_sel = mon['name'] == self.selected
                is_hov = mon['name'] == self.hover
                is_dis = bool(mon.get('disabled'))
                has_err = mon['name'] in overlap_names or mon['name'] in disconnected_names

                # Panel surface
                _rounded(cr, sx, sy, sw, sh, 12)
                if is_dis:
                    cr.set_source_rgba(sr, sg, sb, 0.50)
                elif is_sel:
                    fill = cairo.LinearGradient(sx, sy, sx, sy + sh)
                    fill.add_color_stop_rgba(0, rr * 1.15, rg * 1.15, rb * 1.15, 0.96)
                    fill.add_color_stop_rgba(1, sr * 1.05, sg * 1.05, sb * 1.05, 0.96)
                    cr.set_source(fill)
                else:
                    cr.set_source_rgba(rr, rg, rb, 0.88 if is_hov else 0.76)
                cr.fill_preserve()

                # Border stroke
                cr.save()
                if is_dis:
                    cr.set_dash([5.0, 4.0])
                    cr.set_source_rgba(mr, mg, mb, 0.45)
                    cr.set_line_width(1.4)
                elif has_err:
                    cr.set_source_rgba(0.95, 0.44, 0.44, 0.92)
                    cr.set_line_width(2.2 if is_sel else 1.8)
                elif is_sel:
                    cr.set_source_rgba(ar, ag, ab, 0.96)
                    cr.set_line_width(2.4)
                else:
                    cr.set_source_rgba(fr, fg_, fb, 0.30 if is_hov else 0.16)
                    cr.set_line_width(1.4)
                cr.stroke()
                cr.restore()

                # Top edge orientation marker
                if not is_dis:
                    self._draw_orientation_edge(
                        cr, sx, sy, sw, sh, mon.get('transform', 0),
                        (ar, ag, ab) if is_sel else (fr, fg_, fb),
                        0.85 if is_sel else 0.25,
                    )

                # Monitor labels (clipped cleanly inside panel)
                cr.save()
                _rounded(cr, sx + 4, sy + 4, sw - 8, sh - 8, 8)
                cr.clip()
                angle, _ = transform_parts(mon.get('transform', 0))
                lw, lh = logical_size(mon)
                title = mon['name']
                line2 = 'DISABLED' if is_dis else f"{mon['width']}×{mon['height']} · {mon['refresh']:.0f}Hz"
                line3 = '' if is_dis else f"{mon['scale']:g}× · {lw}×{lh}" + (f' · {angle}°' if angle else '')
                line4 = '' if is_dis else f"({mon['x']}, {mon['y']})"

                cy = sy + sh / 2.0
                cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                cr.set_font_size(14 if sw > 130 else 11.5)
                ext1 = cr.text_extents(title)
                cr.set_source_rgba(ar, ag, ab, 1.0) if (is_sel and not is_dis) else cr.set_source_rgba(fr, fg_, fb, 0.55 if is_dis else 0.94)
                cr.move_to(sx + (sw - ext1.x_advance) / 2, cy - (12 if sh > 95 else 3))
                cr.show_text(title)

                cr.select_font_face('JetBrains Mono', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
                cr.set_font_size(10.5 if sw > 135 else 9.0)
                ext2 = cr.text_extents(line2)
                cr.set_source_rgba(mr, mg, mb, 0.92 if not is_dis else 0.65)
                cr.move_to(sx + (sw - ext2.x_advance) / 2, cy + (5 if sh > 95 else 11))
                cr.show_text(line2)

                if line3 and sh > 88 and sw > 110:
                    cr.set_font_size(9.5)
                    ext3 = cr.text_extents(line3)
                    cr.set_source_rgba(mr, mg, mb, 0.72)
                    cr.move_to(sx + (sw - ext3.x_advance) / 2, cy + 20)
                    cr.show_text(line3)

                if line4 and sh > 118 and sw > 120:
                    cr.set_font_size(9.0)
                    ext4 = cr.text_extents(line4)
                    cr.set_source_rgba(mr, mg, mb, 0.55)
                    cr.move_to(sx + (sw - ext4.x_advance) / 2, cy + 34)
                    cr.show_text(line4)
                cr.restore()

            # Cursor transition bridges on shared touching edges
            for _, _, edge in issues['bridges']:
                kind = edge[0]
                if kind == 'v':
                    _, ex, y0, y1 = edge
                    sx = ox + ex * scale
                    sy0, sy1 = oy + y0 * scale + 8, oy + y1 * scale - 8
                    if sy1 > sy0:
                        cr.set_source_rgba(0.36, 0.90, 0.54, 0.92)
                        cr.set_line_width(3.0)
                        cr.move_to(sx, sy0)
                        cr.line_to(sx, sy1)
                        cr.stroke()
                        mid_y = (sy0 + sy1) / 2.0
                        _rounded(cr, sx - 11, mid_y - 9, 22, 18, 9)
                        cr.set_source_rgba(0.10, 0.22, 0.14, 0.94)
                        cr.fill_preserve()
                        cr.set_source_rgba(0.36, 0.90, 0.54, 0.92)
                        cr.set_line_width(1.2)
                        cr.stroke()
                        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                        cr.set_font_size(10)
                        ext = cr.text_extents('↔')
                        cr.move_to(sx - ext.x_advance / 2, mid_y + 3.5)
                        cr.show_text('↔')
                else:
                    _, ey, x0, x1 = edge
                    sy = oy + ey * scale
                    sx0, sx1 = ox + x0 * scale + 8, ox + x1 * scale - 8
                    if sx1 > sx0:
                        cr.set_source_rgba(0.36, 0.90, 0.54, 0.92)
                        cr.set_line_width(3.0)
                        cr.move_to(sx0, sy)
                        cr.line_to(sx1, sy)
                        cr.stroke()
                        mid_x = (sx0 + sx1) / 2.0
                        _rounded(cr, mid_x - 10, sy - 10, 20, 20, 10)
                        cr.set_source_rgba(0.10, 0.22, 0.14, 0.94)
                        cr.fill_preserve()
                        cr.set_source_rgba(0.36, 0.90, 0.54, 0.92)
                        cr.set_line_width(1.2)
                        cr.stroke()
                        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                        cr.set_font_size(10)
                        ext = cr.text_extents('↕')
                        cr.move_to(mid_x - ext.x_advance / 2, sy + 3.5)
                        cr.show_text('↕')

            # Top-left studio legend badge
            active_count = sum(1 for m in self.monitors if not m.get('disabled'))
            cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            cr.set_font_size(10.5)
            if active_count > 1:
                if issues['overlaps']:
                    hint = 'Overlap detected — drag or click Snap to fix cursor path'
                    cr.set_source_rgba(0.95, 0.48, 0.48, 0.95)
                elif issues['disconnected']:
                    hint = 'Gap between displays — cursor cannot cross disconnected edges'
                    cr.set_source_rgba(0.96, 0.72, 0.36, 0.95)
                else:
                    hint = 'Drag displays to arrange · Green edges show cursor crossing paths'
                    cr.set_source_rgba(mr, mg, mb, 0.78)
            else:
                hint = 'Bar marks top edge · Rotate or change resolution, refresh rate & scale below'
                cr.set_source_rgba(mr, mg, mb, 0.72)
            cr.move_to(16, 22)
            cr.show_text(hint)
            return False

    return DisplayCanvas


def build_page(app):
    """Build the interactive Displays Studio page inside Let Settings."""
    from gi.repository import GLib, Gtk

    app.heading(
        'Displays',
        'Arrange, rotate and tune resolution, refresh rate, scale and VRR for every display.',
    )

    try:
        raw_monitors = backend.monitors_all()
        error = None
    except Exception:
        raw_monitors, error = app.read_monitors()

    if not raw_monitors:
        card, inner = app.card()
        inner.pack_start(
            app.label(error or 'No Hyprland displays detected.', 'muted'),
            False, False, 0,
        )
        refresh = app.button('Refresh displays', lambda *_: app.show_page('displays'))
        inner.pack_start(refresh, False, False, 0)
        app.content.pack_start(card, False, False, 0)
        return

    original = draft_from_monitors(raw_monitors)
    draft = copy.deepcopy(original)
    original_sig = snapshot_signature(original)
    focused = next((m['name'] for m in draft if m.get('focused') and not m.get('disabled')), draft[0]['name'])
    state = {'selected': focused, 'syncing': False, 'keep_touching': True}

    def current():
        return next((m for m in draft if m['name'] == state['selected']), draft[0])

    # --- Studio Canvas Card ---
    canvas_card, canvas_inner = app.card(pad=16, spacing=12)

    # Top bar: display selector chips + quick arrangement tools
    top_bar = Gtk.Box(spacing=8)
    chip_box = Gtk.Box(spacing=6)
    top_bar.pack_start(chip_box, True, True, 0)

    quick_tools = Gtk.Box(spacing=6)
    rot_l = app.button('↺ −90°', lambda *_: do_rotate(-1), 'pill-btn')
    rot_r = app.button('↻ +90°', lambda *_: do_rotate(1), 'pill-btn')
    align_h = app.button('Align ↔', lambda *_: do_arrange(False), 'pill-btn')
    align_v = app.button('Align ↕', lambda *_: do_arrange(True), 'pill-btn')
    snap_btn = app.button('Snap', lambda *_: do_snap(), 'pill-btn')
    refresh_btn = app.button('Refresh', lambda *_: app.show_page('displays'), 'pill-btn')
    for b in (rot_l, rot_r, align_h, align_v, snap_btn, refresh_btn):
        quick_tools.pack_start(b, False, False, 0)
    top_bar.pack_end(quick_tools, False, False, 0)
    canvas_inner.pack_start(top_bar, False, False, 0)

    DisplayCanvas = _create_canvas_class()
    canvas = DisplayCanvas(
        lambda: app.colors,
        lambda name: select_display(name),
        lambda live_drag=False: on_canvas_changed(live_drag),
        lambda: state['keep_touching'],
    )
    canvas_inner.pack_start(canvas, False, False, 0)

    # Touching toggle + cursor path status line under canvas
    canvas_foot = Gtk.Box(spacing=12)
    touch_check = Gtk.CheckButton(label='Auto-snap edges so cursor crosses cleanly')
    touch_check.set_active(True)
    canvas_foot.pack_start(touch_check, False, False, 0)
    cursor_badge = Gtk.Label(xalign=1)
    cursor_badge.get_style_context().add_class('badge-pill')
    canvas_foot.pack_end(cursor_badge, False, False, 0)
    canvas_inner.pack_start(canvas_foot, False, False, 0)
    app.content.pack_start(canvas_card, False, False, 0)

    # --- Selected Display Inspector Card ---
    insp_card, insp_inner = app.card(pad=18, spacing=14)
    insp_head = Gtk.Box(spacing=10)
    head_text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    title_lbl = app.label('', 'card-title')
    sub_lbl = app.label('', 'row-desc')
    head_text.pack_start(title_lbl, False, False, 0)
    head_text.pack_start(sub_lbl, False, False, 0)
    insp_head.pack_start(head_text, True, True, 0)

    status_pill = Gtk.Label()
    status_pill.get_style_context().add_class('badge-pill')
    enable_lbl = app.label('Enabled', 'row-desc')
    enable_switch = Gtk.Switch()
    enable_switch.set_valign(Gtk.Align.CENTER)
    insp_head.pack_end(enable_switch, False, False, 0)
    insp_head.pack_end(enable_lbl, False, False, 0)
    insp_head.pack_end(status_pill, False, False, 0)
    insp_inner.pack_start(insp_head, False, False, 0)
    insp_inner.pack_start(app.divider(), False, False, 0)

    # Two-column grid of controls
    grid = Gtk.Grid(column_spacing=20, row_spacing=12, column_homogeneous=True)
    insp_inner.pack_start(grid, False, False, 0)

    def field(label_text, desc_text, widget):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        box.pack_start(app.label(label_text, 'row-title'), False, False, 0)
        if desc_text:
            box.pack_start(app.label(desc_text, 'row-desc'), False, False, 0)
        box.pack_start(widget, False, False, 0)
        return box

    # 1. Resolution
    res_combo = Gtk.ComboBoxText()
    grid.attach(field('Resolution', 'Native & supported display modes', res_combo), 0, 0, 1, 1)

    # 2. Refresh rate
    hz_combo = Gtk.ComboBoxText()
    grid.attach(field('Refresh rate', 'Supported frame rates for selected resolution', hz_combo), 1, 0, 1, 1)

    # 3. Scale (presets + spin)
    scale_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    scale_chips = Gtk.Box(spacing=6)
    scale_buttons = {}
    for preset in SCALE_PRESETS:
        btn = Gtk.Button(label=f'{preset:g}×')
        btn.get_style_context().add_class('pill-btn')
        scale_chips.pack_start(btn, False, False, 0)
        scale_buttons[preset] = btn
    scale_spin = Gtk.SpinButton.new_with_range(0.50, 3.00, 0.05)
    scale_spin.set_digits(2)
    scale_wrap.pack_start(scale_chips, False, False, 0)
    scale_wrap.pack_start(scale_spin, False, False, 0)
    grid.attach(field('Display scale', 'Adjusts logical size and UI sharpness', scale_wrap), 0, 1, 1, 1)

    # 4. Rotation & Flip
    rot_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    rot_seg = Gtk.Box(spacing=6)
    rot_buttons = {}
    for angle in TRANSFORM_ANGLES:
        btn = Gtk.Button(label=f'{angle}°')
        btn.get_style_context().add_class('pill-btn')
        rot_seg.pack_start(btn, True, True, 0)
        rot_buttons[angle] = btn
    flip_check = Gtk.CheckButton(label='Mirror / flip image horizontally')
    rot_wrap.pack_start(rot_seg, False, False, 0)
    rot_wrap.pack_start(flip_check, False, False, 0)
    grid.attach(field('Orientation', 'Rotate panel (updates logical dimensions)', rot_wrap), 1, 1, 1, 1)

    # 5. Position X / Y
    pos_row = Gtk.Box(spacing=8)
    x_spin = Gtk.SpinButton.new_with_range(-16384, 16384, 1)
    y_spin = Gtk.SpinButton.new_with_range(-16384, 16384, 1)
    pos_row.pack_start(app.label('X', 'row-desc'), False, False, 0)
    pos_row.pack_start(x_spin, True, True, 0)
    pos_row.pack_start(app.label('Y', 'row-desc'), False, False, 0)
    pos_row.pack_start(y_spin, True, True, 0)
    grid.attach(field('Position', 'Logical coordinates in global cursor space', pos_row), 0, 2, 1, 1)

    # 6. VRR + Bitdepth
    adv_row = Gtk.Box(spacing=8)
    vrr_combo = Gtk.ComboBoxText()
    for code, label in VRR_LABELS:
        vrr_combo.append(str(code), label)
    depth_combo = Gtk.ComboBoxText()
    depth_combo.append('8', '8-bit')
    depth_combo.append('10', '10-bit')
    adv_row.pack_start(vrr_combo, True, True, 0)
    adv_row.pack_start(depth_combo, False, False, 0)
    grid.attach(field('Adaptive Sync (VRR) & Color', 'Variable refresh rate and color depth', adv_row), 1, 2, 1, 1)

    app.content.pack_start(insp_card, False, False, 0)

    # --- Apply / Discard Action Bar ---
    action_card, action_inner = app.card(pad=14, spacing=10)
    action_bar = Gtk.Box(spacing=10)
    dirty_lbl = app.label('Layout matches active Hyprland configuration.', 'row-desc')
    action_bar.pack_start(dirty_lbl, True, True, 0)
    discard_btn = app.button('Discard', lambda *_: do_discard(), 'pill-btn')
    apply_btn = app.button('Apply layout', lambda *_: do_apply(), 'primary-btn')
    action_bar.pack_end(apply_btn, False, False, 0)
    action_bar.pack_end(discard_btn, False, False, 0)
    action_inner.pack_start(action_bar, False, False, 0)
    app.content.pack_start(action_card, False, False, 0)

    # --- Synchronization helpers ---
    chip_buttons = {}

    def rebuild_chips():
        for child in chip_box.get_children():
            child.destroy()
        chip_buttons.clear()
        for mon in draft:
            tag = mon['name'] + (' (off)' if mon['disabled'] else '')
            btn = Gtk.Button(label=tag)
            btn.get_style_context().add_class('pill-btn')
            if mon['name'] == state['selected']:
                btn.get_style_context().add_class('display-chip-active')
            btn.connect('clicked', lambda _, n=mon['name']: select_display(n))
            chip_box.pack_start(btn, False, False, 0)
            chip_buttons[mon['name']] = btn
        chip_box.show_all()

    def populate_hz(mon):
        hz_combo.remove_all()
        rates = next((r for w, h, r in mon['modes'] if w == mon['width'] and h == mon['height']), [mon['refresh']])
        best_idx = 0
        best_diff = float('inf')
        pref = mon.get('preferred')
        for idx, rate in enumerate(rates):
            star = ' ★' if pref and pref[0] == mon['width'] and pref[1] == mon['height'] and abs(pref[2] - rate) < 0.05 else ''
            hz_combo.append(f'{rate:.3f}', f'{rate:.2f} Hz{star}')
            diff = abs(rate - mon['refresh'])
            if diff < best_diff:
                best_diff = diff
                best_idx = idx
        hz_combo.set_active(best_idx)

    def sync_ui(coords_only=False):
        state['syncing'] = True
        try:
            mon = current()
            lw, lh = logical_size(mon)
            active_list = [m for m in draft if not m['disabled']]
            multi = len(active_list) > 1
            for btn in (align_h, align_v, snap_btn):
                btn.set_sensitive(multi)

            issues = layout_issues(draft)
            if not multi:
                cursor_badge.set_text('Single display')
            elif issues['overlaps']:
                cursor_badge.set_text('Overlap — click Snap')
            elif issues['disconnected']:
                cursor_badge.set_text('Gap — click Snap')
            else:
                cursor_badge.set_text(f"{len(issues['bridges'])} cursor crossing" + ('' if len(issues['bridges']) == 1 else 's'))

            dirty = snapshot_signature(draft) != original_sig
            discard_btn.set_sensitive(dirty)
            apply_btn.set_sensitive(dirty)
            if dirty:
                dirty_lbl.set_text('Unsaved display changes — click Apply layout (15s safety revert).')
            else:
                dirty_lbl.set_text('Layout matches active Hyprland configuration.')

            if coords_only:
                x_spin.set_value(mon['x'])
                y_spin.set_value(mon['y'])
                canvas.set_state(draft, state['selected'])
                return

            rebuild_chips()
            title_lbl.set_text(mon['name'])
            sub_lbl.set_text(f"{mon['subtitle']}  ·  logical {lw} × {lh}")
            angle, flipped = transform_parts(mon['transform'])
            if mon['disabled']:
                status_pill.set_text('Disabled')
            else:
                rot_txt = f' · {angle}°' if angle else ''
                status_pill.set_text(f"{mon['width']}×{mon['height']} @ {mon['refresh']:.0f} Hz{rot_txt}")

            enable_switch.set_active(not mon['disabled'])
            # Never allow disabling the sole active display.
            enable_switch.set_sensitive(mon['disabled'] or len(active_list) > 1)

            enabled = not mon['disabled']
            for widget in (res_combo, hz_combo, scale_spin, flip_check, x_spin, y_spin, vrr_combo, depth_combo, rot_l, rot_r):
                widget.set_sensitive(enabled)
            for btn in (*scale_buttons.values(), *rot_buttons.values()):
                btn.set_sensitive(enabled)

            res_combo.remove_all()
            res_idx = 0
            pref = mon.get('preferred')
            for idx, (mw, mh, rates) in enumerate(mon['modes']):
                star = ' ★' if pref and pref[0] == mw and pref[1] == mh else ''
                res_combo.append(f'{mw}x{mh}', f'{mw} × {mh}  (max {rates[0]:.0f} Hz){star}')
                if mw == mon['width'] and mh == mon['height']:
                    res_idx = idx
            res_combo.set_active(res_idx)
            populate_hz(mon)

            scale_spin.set_value(mon['scale'])
            for preset, btn in scale_buttons.items():
                ctx = btn.get_style_context()
                if abs(mon['scale'] - preset) < 0.015:
                    ctx.add_class('display-chip-active')
                else:
                    ctx.remove_class('display-chip-active')

            for ang, btn in rot_buttons.items():
                ctx = btn.get_style_context()
                if ang == angle:
                    ctx.add_class('display-chip-active')
                else:
                    ctx.remove_class('display-chip-active')
            flip_check.set_active(flipped)

            x_spin.set_value(mon['x'])
            y_spin.set_value(mon['y'])
            vrr_combo.set_active_id(str(mon['vrr']))
            depth_combo.set_active_id(str(mon.get('bitdepth', 8)))

            canvas.set_state(draft, state['selected'])
        finally:
            state['syncing'] = False

    def select_display(name):
        if state['selected'] != name:
            state['selected'] = name
            sync_ui()

    def on_canvas_changed(live_drag=False):
        sync_ui(coords_only=live_drag)

    def do_rotate(delta):
        mon = current()
        if mon['disabled']:
            return
        rotate_monitor(draft, mon['name'], delta, keep_touching=state['keep_touching'])
        sync_ui()

    def do_arrange(vertical):
        arrange_row(draft, vertical=vertical)
        sync_ui()

    def do_snap():
        resolve_layout(draft, anchor_name=state['selected'], keep_touching=True)
        sync_ui()

    def do_discard():
        draft[:] = copy.deepcopy(original)
        sync_ui()

    # --- Control event handlers ---
    def on_touch_toggled(btn):
        state['keep_touching'] = btn.get_active()
        if state['keep_touching']:
            resolve_layout(draft, anchor_name=state['selected'], keep_touching=True)
            sync_ui()

    def on_enable_toggled(sw, _):
        if state['syncing']:
            return
        mon = current()
        want_disabled = not sw.get_active()
        if want_disabled and sum(1 for m in draft if not m['disabled']) <= 1:
            sync_ui()
            return
        mon['disabled'] = want_disabled
        if not want_disabled:
            resolve_layout(draft, anchor_name=mon['name'], keep_touching=state['keep_touching'])
        else:
            normalize_origin(draft)
        sync_ui()

    def on_res_changed(_):
        if state['syncing']:
            return
        mon = current()
        res_id = res_combo.get_active_id()
        if not res_id or 'x' not in res_id:
            return
        mw, mh = (int(p) for p in res_id.split('x', 1))
        mon['width'], mon['height'] = mw, mh
        rates = next((r for w, h, r in mon['modes'] if w == mw and h == mh), [60.0])
        mon['refresh'] = round(rates[0], 3)
        resolve_layout(draft, anchor_name=mon['name'], keep_touching=state['keep_touching'])
        sync_ui()

    def on_hz_changed(_):
        if state['syncing']:
            return
        hz_id = hz_combo.get_active_id()
        if not hz_id:
            return
        current()['refresh'] = round(float(hz_id), 3)
        sync_ui()

    def set_scale_val(val):
        mon = current()
        mon['scale'] = round(float(val), 2)
        resolve_layout(draft, anchor_name=mon['name'], keep_touching=state['keep_touching'])
        sync_ui()

    def on_scale_spin(_):
        if state['syncing']:
            return
        set_scale_val(scale_spin.get_value())

    def set_angle(angle):
        mon = current()
        _, flipped = transform_parts(mon['transform'])
        old_w, old_h = logical_size(mon)
        cx, cy = mon['x'] + old_w / 2.0, mon['y'] + old_h / 2.0
        mon['transform'] = make_transform(angle, flipped)
        new_w, new_h = logical_size(mon)
        mon['x'] = round(cx - new_w / 2.0)
        mon['y'] = round(cy - new_h / 2.0)
        resolve_layout(draft, anchor_name=mon['name'], keep_touching=state['keep_touching'])
        sync_ui()

    def on_flip_toggled(btn):
        if state['syncing']:
            return
        mon = current()
        angle, _ = transform_parts(mon['transform'])
        mon['transform'] = make_transform(angle, btn.get_active())
        sync_ui()

    def on_pos_changed(_):
        if state['syncing']:
            return
        mon = current()
        mon['x'] = int(x_spin.get_value())
        mon['y'] = int(y_spin.get_value())
        sync_ui(coords_only=True)

    def on_vrr_changed(_):
        if state['syncing']:
            return
        vrr_id = vrr_combo.get_active_id()
        if vrr_id is not None:
            current()['vrr'] = int(vrr_id)
            sync_ui()

    def on_depth_changed(_):
        if state['syncing']:
            return
        depth_id = depth_combo.get_active_id()
        if depth_id is not None:
            current()['bitdepth'] = int(depth_id)
            sync_ui()

    touch_check.connect('toggled', on_touch_toggled)
    enable_switch.connect('notify::active', on_enable_toggled)
    res_combo.connect('changed', on_res_changed)
    hz_combo.connect('changed', on_hz_changed)
    scale_spin.connect('value-changed', on_scale_spin)
    for preset, btn in scale_buttons.items():
        btn.connect('clicked', lambda _, p=preset: set_scale_val(p))
    for angle, btn in rot_buttons.items():
        btn.connect('clicked', lambda _, a=angle: set_angle(a))
    flip_check.connect('toggled', on_flip_toggled)
    x_spin.connect('value-changed', on_pos_changed)
    y_spin.connect('value-changed', on_pos_changed)
    vrr_combo.connect('changed', on_vrr_changed)
    depth_combo.connect('changed', on_depth_changed)

    def confirm_and_persist(applied_copy, previous_copy):
        """Show a 15-second confirmation dialog; automatically revert on timeout or cancel."""
        dialog = Gtk.Dialog(title='Keep display settings?', transient_for=app.window, modal=True)
        dialog.set_default_size(400, -1)
        dialog.add_button('Revert now', Gtk.ResponseType.CANCEL)
        keep_btn = dialog.add_button('Keep changes', Gtk.ResponseType.OK)
        keep_btn.get_style_context().add_class('primary-btn')
        area = dialog.get_content_area()
        area.set_border_width(18)
        area.set_spacing(10)
        area.pack_start(app.label('Keep these display settings?', 'card-title'), False, False, 0)
        countdown = [15]
        msg = app.label('Settings will automatically revert in 15 seconds if not confirmed.', 'row-desc')
        msg.set_line_wrap(True)
        area.pack_start(msg, False, False, 0)
        dialog.show_all()

        timer_id = [None]

        def tick():
            countdown[0] -= 1
            if countdown[0] <= 0:
                timer_id[0] = None
                dialog.response(Gtk.ResponseType.CANCEL)
                return False
            msg.set_text(f'Settings will automatically revert in {countdown[0]} seconds if not confirmed.')
            return True

        timer_id[0] = GLib.timeout_add_seconds(1, tick)
        response = dialog.run()
        if timer_id[0] is not None:
            GLib.source_remove(timer_id[0])
        dialog.destroy()

        if response == Gtk.ResponseType.OK:
            def persist_task():
                save_state(applied_copy)
            app.work(
                persist_task,
                'Display layout saved.',
                done=lambda *_: app.show_page('displays'),
            )
        else:
            def revert_task():
                apply_layout(previous_copy, persist=False)
            app.work(
                revert_task,
                'Reverted to previous display layout.',
                done=lambda *_: app.show_page('displays'),
            )

    def do_apply():
        if state['keep_touching']:
            resolve_layout(draft, anchor_name=state['selected'], keep_touching=True)
        else:
            normalize_origin(draft)
        sync_ui()
        applied_copy = copy.deepcopy(draft)
        previous_copy = copy.deepcopy(original)

        def apply_task():
            apply_layout(applied_copy, previous=previous_copy, persist=False)

        app.work(
            apply_task,
            'Display layout applied — confirm to keep.',
            done=lambda *_: confirm_and_persist(applied_copy, previous_copy),
        )

    sync_ui()
