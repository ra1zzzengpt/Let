#!/usr/bin/env python3
"""Generate an original vector TrueType font (let_inflate.ttf) for Let's Pixel Inflate digits.

Uses the repository's original mathematical bubble-digit geometry (0-9), extracts
subpixel iso-contours, fits smooth cubic Bezier splines, converts them to
TrueType quadratic curves via fontTools, and builds a compact numeric TTF.
"""
import math
from pathlib import Path

import cairo
import numpy as np
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

ROOT = Path(__file__).resolve().parents[1]
OUT_FONT = ROOT / 'bubble/src/main/res/font/let_inflate.ttf'

UPM = 1000


def _rounded(cr, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def draw_inflate_digit(cr, digit):
    """Draw a puffy Pixel Inflate-style digit (0-9) in a centered 120-unit grid."""
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_operator(cairo.OPERATOR_OVER)
    cr.set_source_rgba(1, 1, 1, 1)

    if digit == '0':
        cr.save()
        cr.scale(54, 59)
        cr.arc(0, 0, 1, 0, math.tau)
        cr.restore()
        cr.fill()
        cr.set_operator(cairo.OPERATOR_CLEAR)
        _rounded(cr, -12, -21.5, 24, 43, 12)
        cr.fill()
        cr.set_operator(cairo.OPERATOR_OVER)
        return

    if digit == '1':
        cr.set_line_width(39.0)
        cr.move_to(-23, -21)
        cr.line_to(7, -39.5)
        cr.line_to(7, 39.5)
        cr.stroke()
    elif digit == '2':
        cr.set_line_width(35.0)
        cr.move_to(-27, -25)
        cr.curve_to(-22, -43, 5, -45, 21, -35)
        cr.curve_to(33, -27, 30, -9, 13, 6)
        cr.curve_to(-4, 20, -18, 30, -28, 41.5)
        cr.line_to(27, 41.5)
        cr.stroke()
    elif digit == '3':
        cr.set_line_width(33.5)
        cr.move_to(-25, -32)
        cr.curve_to(-12, -44, 19, -44, 26, -28)
        cr.curve_to(31, -15, 16, -4, -4, -3)
        cr.curve_to(20, -2, 34, 11, 29, 27)
        cr.curve_to(23, 43, -10, 45, -28, 32)
        cr.stroke()
    elif digit == '4':
        cr.set_line_width(30.5)
        cr.move_to(16, 43)
        cr.line_to(16, -42)
        cr.line_to(-32, 15)
        cr.line_to(33, 15)
        cr.stroke()
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.move_to(2, -7)
        cr.line_to(2, 1)
        cr.line_to(-5, 1)
        cr.close_path()
        cr.set_line_width(4.0)
        cr.stroke_preserve()
        cr.fill()
        cr.set_operator(cairo.OPERATOR_OVER)
    elif digit == '5':
        cr.set_line_width(33.5)
        cr.move_to(24, -41.5)
        cr.line_to(-20, -41.5)
        cr.line_to(-24, -10)
        cr.curve_to(-6, -16, 22, -10, 29, 9)
        cr.curve_to(34, 27, 19, 43, -3, 42)
        cr.curve_to(-16, 42, -25, 37, -29, 31)
        cr.stroke()
    elif digit == '6':
        cr.set_line_width(34.5)
        cr.move_to(12, -41.5)
        cr.curve_to(-14, -35, -30, -12, -30, 14)
        cr.curve_to(-30, 34, -15, 42, 2, 42)
        cr.curve_to(22, 42, 31, 29, 30, 14)
        cr.curve_to(29, -2, 14, -10, -2, -9)
        cr.curve_to(-16, -8, -26, 1, -30, 13)
        cr.stroke()
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.save()
        cr.translate(0.5, 16.5)
        cr.scale(11.5, 10.5)
        cr.arc(0, 0, 1, 0, math.tau)
        cr.restore()
        cr.fill()
        cr.set_operator(cairo.OPERATOR_OVER)
    elif digit == '7':
        cr.set_line_width(37.0)
        cr.move_to(-29, -40.5)
        cr.line_to(28, -40.5)
        cr.curve_to(16, -14, 2, 12, -9, 40.5)
        cr.stroke()
    elif digit == '8':
        cr.save()
        cr.translate(0, -27)
        cr.scale(44, 32.5)
        cr.arc(0, 0, 1, 0, math.tau)
        cr.restore()
        cr.fill()
        cr.save()
        cr.translate(0, 21)
        cr.scale(49, 38)
        cr.arc(0, 0, 1, 0, math.tau)
        cr.restore()
        cr.fill()
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.save()
        cr.translate(0, -27)
        cr.scale(11.5, 11.5)
        cr.arc(0, 0, 1, 0, math.tau)
        cr.restore()
        cr.fill()
        cr.save()
        cr.translate(0, 21)
        cr.scale(13.5, 12.5)
        cr.arc(0, 0, 1, 0, math.tau)
        cr.restore()
        cr.fill()
        cr.set_operator(cairo.OPERATOR_OVER)
    elif digit == '9':
        cr.save()
        cr.rotate(math.pi)
        draw_inflate_digit(cr, '6')
        cr.restore()


def render_alpha(digit, size=1024, grid_span=156.0):
    """Render digit onto a square alpha float grid [0..1]."""
    surf = cairo.ImageSurface(cairo.FORMAT_A8, size, size)
    cr = cairo.Context(surf)
    cr.translate(size / 2, size / 2)
    cr.scale(size / grid_span, size / grid_span)
    draw_inflate_digit(cr, digit)
    surf.flush()
    stride = surf.get_stride()
    buf = np.frombuffer(surf.get_data(), dtype=np.uint8).reshape((size, stride))
    return buf[:, :size].astype(np.float64) / 255.0


def marching_squares(field, level=0.5):
    """Extract closed subpixel iso-contours from a 2D scalar field.

    Orientation: for a positive island (value >= level inside), contours wind
    counter-clockwise in image coordinates (y down), which becomes clockwise in
    font coordinates (y up) — the TrueType outer-contour convention! Holes wind
    the opposite way automatically.
    """
    h, w = field.shape
    v00 = field[:-1, :-1]
    v10 = field[:-1, 1:]
    v11 = field[1:, 1:]
    v01 = field[1:, :-1]

    b0 = (v00 >= level).astype(np.uint8)
    b1 = (v10 >= level).astype(np.uint8)
    b2 = (v11 >= level).astype(np.uint8)
    b3 = (v01 >= level).astype(np.uint8)
    cases = b0 | (b1 << 1) | (b2 << 2) | (b3 << 3)

    # Edge indices per cell (y, x):
    # 0: top    (x, y) -> (x+1, y)
    # 1: right  (x+1, y) -> (x+1, y+1)
    # 2: bottom (x, y+1) -> (x+1, y+1)
    # 3: left   (x, y) -> (x, y+1)
    # Directed segments (e_from, e_to) keep the inside (>= level) on the LEFT in y-down coords.
    table = {
        1: [(3, 0)],
        2: [(0, 1)],
        3: [(3, 1)],
        4: [(1, 2)],
        5: [(3, 0), (1, 2)],
        6: [(0, 2)],
        7: [(3, 2)],
        8: [(2, 3)],
        9: [(2, 0)],
        10: [(0, 1), (2, 3)],
        11: [(2, 1)],
        12: [(1, 3)],
        13: [(1, 0)],
        14: [(0, 3)],
    }

    def edge_key(y, x, e):
        if e == 0:
            return ('h', y, x)
        if e == 2:
            return ('h', y + 1, x)
        if e == 3:
            return ('v', y, x)
        return ('v', y, x + 1)

    def edge_pos(key):
        kind, y, x = key
        if kind == 'h':
            a, b = field[y, x], field[y, x + 1]
            t = 0.5 if a == b else (level - a) / (b - a)
            return (x + float(np.clip(t, 0.0, 1.0)), float(y))
        a, b = field[y, x], field[y + 1, x]
        t = 0.5 if a == b else (level - a) / (b - a)
        return (float(x), y + float(np.clip(t, 0.0, 1.0)))

    next_map = {}
    ys, xs = np.nonzero((cases != 0) & (cases != 15))
    for y, x in zip(ys.tolist(), xs.tolist()):
        c = int(cases[y, x])
        segs = table[c]
        if c in (5, 10):
            avg = 0.25 * (field[y, x] + field[y, x + 1] + field[y + 1, x + 1] + field[y + 1, x])
            if c == 5 and avg >= level:
                segs = [(3, 2), (1, 0)]
            elif c == 10 and avg >= level:
                segs = [(0, 3), (2, 1)]
        for e0, e1 in segs:
            k0 = edge_key(y, x, e0)
            k1 = edge_key(y, x, e1)
            next_map[k0] = k1

    visited = set()
    loops = []
    for start in list(next_map.keys()):
        if start in visited:
            continue
        loop = []
        cur = start
        while cur not in visited:
            visited.add(cur)
            loop.append(edge_pos(cur))
            cur = next_map.get(cur)
            if cur is None:
                break
        if len(loop) >= 12 and cur == start:
            loops.append(np.asarray(loop, dtype=np.float64))
    return loops


def smooth_closed(pts, passes=4):
    """Apply light Laplacian smoothing to remove 1-px raster staircase noise."""
    p = pts.copy()
    for _ in range(passes):
        p = 0.25 * np.roll(p, 1, axis=0) + 0.5 * p + 0.25 * np.roll(p, -1, axis=0)
    return p


def find_corners(pts, window=14, angle_deg=38.0):
    """Detect sharp corners along a closed dense polyline."""
    n = len(pts)
    if n < window * 4:
        return []
    prev_v = pts - np.roll(pts, window, axis=0)
    next_v = np.roll(pts, -window, axis=0) - pts
    n1 = np.linalg.norm(prev_v, axis=1) + 1e-9
    n2 = np.linalg.norm(next_v, axis=1) + 1e-9
    cos_a = np.clip(np.sum(prev_v * next_v, axis=1) / (n1 * n2), -1.0, 1.0)
    angles = np.degrees(np.arccos(cos_a))
    corners = []
    i = 0
    while i < n:
        if angles[i] >= angle_deg:
            # Local maximum in window
            best = i
            j = i + 1
            while j < n and angles[j] >= angle_deg * 0.7:
                if angles[j] > angles[best]:
                    best = j
                j += 1
            corners.append(best)
            i = j + window // 2
        else:
            i += 1
    return corners


def _chord_params(pts):
    diffs = np.diff(pts, axis=0)
    seg = np.linalg.norm(diffs, axis=1)
    u = np.concatenate([[0.0], np.cumsum(seg)])
    if u[-1] > 0:
        u /= u[-1]
    return u


def _eval_cubic(p0, p1, p2, p3, u):
    om = 1.0 - u
    return (
        (om**3)[:, None] * p0
        + (3 * om**2 * u)[:, None] * p1
        + (3 * om * u**2)[:, None] * p2
        + (u**3)[:, None] * p3
    )


def _fit_single_cubic(pts, t0, t1):
    u = _chord_params(pts)
    p0, p3 = pts[0], pts[-1]
    n = len(pts)
    if n == 2:
        d = np.linalg.norm(p3 - p0) / 3.0
        return (p0, p0 + t0 * d, p3 + t1 * d, p3)
    om = 1.0 - u
    a1 = (3.0 * om**2 * u)[:, None] * t0[None, :]
    a2 = (3.0 * om * u**2)[:, None] * t1[None, :]
    c00 = float(np.sum(a1 * a1))
    c01 = float(np.sum(a1 * a2))
    c11 = float(np.sum(a2 * a2))
    rhs = pts - ((om**3 + 3.0 * om**2 * u)[:, None] * p0 + (3.0 * om * u**2 + u**3)[:, None] * p3)
    x0 = float(np.sum(a1 * rhs))
    x1 = float(np.sum(a2 * rhs))
    det = c00 * c11 - c01 * c01
    chord = float(np.linalg.norm(p3 - p0))
    if abs(det) < 1e-6:
        alpha1 = alpha2 = chord / 3.0
    else:
        alpha1 = (c11 * x0 - c01 * x1) / det
        alpha2 = (c00 * x1 - c01 * x0) / det
    if alpha1 < 1e-4 * chord or alpha2 < 1e-4 * chord or alpha1 > chord * 1.5 or alpha2 > chord * 1.5:
        alpha1 = alpha2 = chord / 3.0
    return (p0, p0 + t0 * alpha1, p3 + t1 * alpha2, p3)


def _fit_cubic_chain(pts, t0, t1, max_err):
    bez = _fit_single_cubic(pts, t0, t1)
    u = _chord_params(pts)
    est = _eval_cubic(*bez, u)
    errs = np.linalg.norm(pts - est, axis=1)
    split = int(np.argmax(errs))
    if errs[split] <= max_err or len(pts) <= 6:
        return [bez]
    split = max(2, min(len(pts) - 3, split))
    mid_t = pts[split + 1] - pts[split - 1]
    norm = np.linalg.norm(mid_t)
    mid_t = mid_t / norm if norm > 1e-9 else (pts[-1] - pts[0]) / max(1e-9, np.linalg.norm(pts[-1] - pts[0]))
    left = _fit_cubic_chain(pts[:split + 1], t0, -mid_t, max_err)
    right = _fit_cubic_chain(pts[split:], mid_t, t1, max_err)
    return left + right


def fit_closed_cubics(pts, max_err=1.6):
    """Fit a closed polyline into a list of smooth cubic Bezier segments."""
    n = len(pts)
    corners = find_corners(pts)
    if not corners:
        # Split smooth loop at 4 extrema (top, right, bottom, left) for crisp TT extrema
        anchors = sorted({
            int(np.argmin(pts[:, 1])),
            int(np.argmax(pts[:, 0])),
            int(np.argmax(pts[:, 1])),
            int(np.argmin(pts[:, 0])),
        })
        if len(anchors) < 2:
            anchors = [0, n // 2]
        smooth_anchor = set(anchors)
    else:
        anchors = sorted(set(corners))
        smooth_anchor = set()

    cubics = []
    m = len(anchors)
    for k in range(m):
        i0 = anchors[k]
        i1 = anchors[(k + 1) % m]
        if i1 > i0:
            seg = pts[i0:i1 + 1]
        else:
            seg = np.vstack([pts[i0:], pts[:i1 + 1]])
        if len(seg) < 3:
            continue
        span = min(8, len(seg) - 1)
        if i0 in smooth_anchor:
            v0 = pts[(i0 + span) % n] - pts[(i0 - span) % n]
        else:
            v0 = seg[span] - seg[0]
        if i1 in smooth_anchor:
            v1 = pts[(i1 - span) % n] - pts[(i1 + span) % n]
        else:
            v1 = seg[-1 - span] - seg[-1]
        t0 = v0 / max(1e-9, np.linalg.norm(v0))
        t1 = v1 / max(1e-9, np.linalg.norm(v1))
        cubics.extend(_fit_cubic_chain(seg, t0, t1, max_err))
    return cubics


def signed_area(pts):
    x, y = pts[:, 0], pts[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def build_font(output=OUT_FONT):
    size = 1024
    grid_span = 156.0
    # Compute global vertical bounds across 0-9 in Cairo coords so all digits share identical scale
    raw_loops = {}
    all_y = []
    for d in '0123456789':
        field = render_alpha(d, size=size, grid_span=grid_span)
        loops = marching_squares(field, 0.5)
        raw_loops[d] = loops
        for loop in loops:
            all_y.append(loop[:, 1])
    y_min = min(float(a.min()) for a in all_y)
    y_max = max(float(a.max()) for a in all_y)
    glyph_h_px = y_max - y_min

    # Map digit height cleanly into 880 UPM (baseline at 0, cap height 880, tiny padding for tight centering)
    cap_height = 880.0
    scale = cap_height / glyph_h_px
    adv_width = 860

    glyph_order = ['.notdef', 'space', 'zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine']
    names = {'0': 'zero', '1': 'one', '2': 'two', '3': 'three', '4': 'four',
             '5': 'five', '6': 'six', '7': 'seven', '8': 'eight', '9': 'nine'}
    cmap = {32: 'space'}
    for d, gname in names.items():
        cmap[ord(d)] = gname

    glyf_table = {}
    metrics = {}

    # Empty .notdef and space
    for empty_name, width in (('.notdef', 500), ('space', 320)):
        pen = TTGlyphPen(None)
        glyf_table[empty_name] = pen.glyph()
        metrics[empty_name] = (width, 0)

    for d, gname in names.items():
        loops = raw_loops[d]
        # Horizontal bounds of this digit for clean centering in adv_width
        xs = np.concatenate([lp[:, 0] for lp in loops])
        cx_px = 0.5 * (float(xs.min()) + float(xs.max()))
        cy_px = 0.5 * (y_min + y_max)

        # Convert image coords (y down) to font coords (y up, centered in adv_width, baseline 0..cap_height)
        tt_pen = TTGlyphPen(None)
        cu2qu_pen = Cu2QuPen(tt_pen, max_err=1.5, reverse_direction=False)

        for loop in loops:
            sm = smooth_closed(loop, passes=4)
            fx = (sm[:, 0] - cx_px) * scale + adv_width * 0.5
            fy = (cy_px - sm[:, 1]) * scale + cap_height * 0.5
            fpts = np.column_stack([fx, fy])

            # Fit smooth cubics in font units
            cubics = fit_closed_cubics(fpts, max_err=2.2)
            if not cubics:
                continue
            p0 = cubics[0][0]
            cu2qu_pen.moveTo((round(p0[0]), round(p0[1])))
            for _, c1, c2, p3 in cubics:
                cu2qu_pen.curveTo(
                    (round(c1[0]), round(c1[1])),
                    (round(c2[0]), round(c2[1])),
                    (round(p3[0]), round(p3[1])),
                )
            cu2qu_pen.closePath()

        glyph = tt_pen.glyph()
        glyph.recalcBounds(None)
        glyf_table[gname] = glyph
        lsb = glyph.xMin if glyph.numberOfContours > 0 else 0
        # Narrower advance slightly for '1' so pairing looks natural, while staying centered in its box
        metrics[gname] = (adv_width, lsb)

    ascent = round(cap_height + 24)
    descent = -24

    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(glyph_order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyf_table)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=ascent, descent=descent, lineGap=0)
    fb.setupNameTable({
        'familyName': 'Let Inflate',
        'styleName': 'Regular',
        'uniqueFontIdentifier': 'LetInflate-1.0',
        'fullName': 'Let Inflate',
        'psName': 'LetInflate',
        'version': 'Version 1.0',
    })
    fb.setupOS2(
        version=4,
        sTypoAscender=ascent,
        sTypoDescender=descent,
        sTypoLineGap=0,
        usWinAscent=ascent,
        usWinDescent=-descent,
        fsSelection=1 << 6 | 1 << 7,
    )
    fb.setupPost()
    output.parent.mkdir(parents=True, exist_ok=True)
    fb.save(output)
    print(f'Saved {output} ({output.stat().st_size} bytes)')


if __name__ == '__main__':
    build_font()
