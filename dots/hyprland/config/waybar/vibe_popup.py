"""Full-screen Let Vibe stage: color-graded Spotify art, 2.5D speakers, shatter impact & animated lyrics."""
import math
import random
import threading
import time

import cairo
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GdkPixbuf', '2.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango, PangoCairo
from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps

from dashboard_ui import color
import palettes
import typing_sound
from vibe_audio import OutputMonitor, SILENCE, SILENCE_BANDS, default_monitor
import vibe_media as media
import vibe_sfx

WIDTH, HEIGHT = 1920, 1080
SLIDE_SECONDS = .40
BLACK = '#050608'

# Simultaneous drop & shatter choreography timings (seconds after first rendered frame).
DROP_START = 0.08
DROP_DURATION = 0.26
IMPACT_TIME = DROP_START + DROP_DURATION
DROP_START_L = DROP_START_R = DROP_START
IMPACT_L = IMPACT_R = IMPACT_TIME
LYRICS_REVEAL_START = IMPACT_TIME + 0.05
LYRICS_REVEAL_DURATION = 0.44
SPEAKER_OFFSET_X = 0.338


def _hex_to_rgb(shade):
    s = shade.lstrip('#')
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def _rgb_to_hex(r, g, b):
    return f'#{max(0, min(255, round(r))):02x}{max(0, min(255, round(g))):02x}{max(0, min(255, round(b))):02x}'


def _mix_hex(a, b, t):
    r1, g1, b1 = _hex_to_rgb(a)
    r2, g2, b2 = _hex_to_rgb(b)
    return _rgb_to_hex(r1 + (r2 - r1) * t, g1 + (g2 - g1) * t, b1 + (b2 - b1) * t)


def circle(cr, radius, shade, alpha=1.0):
    cr.arc(0, 0, radius, 0, math.tau)
    color(cr, shade, alpha)
    cr.fill()


def ring(cr, radius, shade, alpha, width=1.0):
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
    """Sample left, center, right aura shades from cover art; keep dark art luminous."""
    if not cover:
        return [accent] * 3
    pixels = cover.scale_simple(3, 1, GdkPixbuf.InterpType.BILINEAR)
    data = pixels.get_pixels()
    shades = []
    for i in range(3):
        start = i * pixels.get_n_channels()
        rgb = data[start:start + 3]
        mx = max(rgb)
        if mx < 28:
            shades.append(accent)
        else:
            mn = min(rgb)
            avg = (rgb[0] + rgb[1] + rgb[2]) / 3.0
            boosted = [max(0.0, avg + (c - avg) * 1.24) for c in rgb]
            bmx = max(boosted) or 1.0
            gain = max(1.0, 224.0 / bmx) if mx < 224 else 234.0 / bmx
            if mx - mn < 12:
                gain = max(1.0, 212.0 / mx)
                boosted = list(rgb)
            shades.append(_rgb_to_hex(boosted[0] * gain, boosted[1] * gain, boosted[2] * gain))
    return shades


def _pixbuf_to_pil(pixbuf):
    w, h = pixbuf.get_width(), pixbuf.get_height()
    stride = pixbuf.get_rowstride()
    channels = pixbuf.get_n_channels()
    mode = 'RGBA' if channels == 4 else 'RGB'
    img = Image.frombytes(mode, (w, h), pixbuf.get_pixels(), 'raw', mode, stride, 1)
    return img.convert('RGB')


def _pil_to_bgra(image):
    """Convert PIL image to premultiplied Cairo BGRA bytes (safe to run off the GTK thread)."""
    rgba = image.convert('RGBA')
    r, g, b, a = rgba.split()
    bgra = Image.merge('RGBA', (b, g, r, a))
    return rgba.width, rgba.height, bytearray(bgra.tobytes())


def _pil_to_surface(image):
    w, h, buf = _pil_to_bgra(image)
    return cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, w, h)


def grade_cover(cover, width, height, aura_colors):
    """Build a color-graded, bloomed, cinema-toned full-bleed PIL image from cover art."""
    src = _pixbuf_to_pil(cover)
    # 720px working width is indistinguishable after atmospheric blur & twice as fast.
    scale = min(1.0, 720.0 / max(1, width))
    gw = max(64, int(round(width * scale)))
    gh = max(64, int(round(height * scale)))
    fitted = ImageOps.fit(src, (gw, gh), method=Image.Resampling.LANCZOS, centering=(0.5, 0.48))

    # Crisp-yet-dreamy lens softness + atmospheric optical bloom.
    base = fitted.filter(ImageFilter.GaussianBlur(radius=max(1.2, gw * 0.0036)))
    bloom = fitted.filter(ImageFilter.GaussianBlur(radius=max(5.0, gw * 0.022)))
    bloom = ImageEnhance.Color(bloom).enhance(1.32)
    bloom = ImageEnhance.Brightness(bloom).enhance(0.76)
    graded = Image.blend(base, ImageChops.screen(base, bloom), 0.26)

    # Rich moody concert color grade: deep shadows, rich chroma, controlled highlight ceiling.
    graded = ImageEnhance.Color(graded).enhance(1.22)
    graded = ImageEnhance.Contrast(graded).enhance(1.20)
    graded = ImageEnhance.Brightness(graded).enhance(0.72)

    # Filmic split-tone S-curve with subtle obsidian shadow tint from cover hue.
    cr, cg, cb = _hex_to_rgb(aura_colors[1])
    tint = (cr / 255.0, cg / 255.0, cb / 255.0)
    lut = []
    for ch in range(3):
        shadow_lift = 3.0 + tint[ch] * 6.0
        high_bias = 0.93 + tint[ch] * 0.08
        for i in range(256):
            x = i / 255.0
            s = x * x * (3.0 - 2.0 * x)
            y = (0.30 * x + 0.70 * s) * 238.0 * high_bias + shadow_lift * (1.0 - x) ** 2
            lut.append(max(0, min(255, int(round(y)))))
    graded = graded.point(lut)

    # Subtle 35mm cinema grain to eliminate gradient banding and add tactile depth.
    noise = Image.effect_noise((gw, gh), 14.0).convert('RGB')
    return Image.blend(graded, noise, 0.035)


def speaker_light(shade):
    """Pre-rendered soft luminous halo for cheap additive stereo glow."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 220, 260)
    cr = cairo.Context(surface)
    cr.translate(110, 130)
    cr.scale(110, 130)
    gradient(cr, cairo.RadialGradient(0, 0, 0, 0, 0, 1),
             [(0, shade, .86), (.34, shade, .48), (.68, shade, .14), (1, shade, 0)])
    cr.paint()
    return surface


def _poly(cr, points):
    cr.move_to(*points[0])
    for x, y in points[1:]:
        cr.line_to(x, y)
    cr.close_path()


def _make_cracks(side, seed):
    """Deterministic tapering fractured-glass web radiating from speaker landing base."""
    rng = random.Random(seed)
    branches = []
    rays = 13
    for i in range(rays):
        angle = (i / rays) * math.tau + rng.uniform(-0.18, 0.18)
        # Keep cracks concentrated around the speaker impact perimeter without crossing center.
        reach_bias = 0.78 if (math.cos(angle) * side < 0) else 1.05
        pts = [(0.0, 0.0)]
        r = 0.0
        steps = rng.randint(5, 8)
        for s in range(steps):
            r += rng.uniform(22.0, 44.0) * reach_bias * (1.0 + s * 0.08)
            angle += rng.uniform(-0.22, 0.22)
            pts.append((math.cos(angle) * r, math.sin(angle) * r * 0.62))
        branches.append((pts, rng.uniform(1.6, 2.6)))
        if len(pts) >= 4:
            fork_idx = rng.randint(1, len(pts) - 3)
            fx, fy = pts[fork_idx]
            fa = angle + rng.choice((-1, 1)) * rng.uniform(0.32, 0.78)
            fpts = [(fx, fy)]
            for _ in range(rng.randint(2, 4)):
                step = rng.uniform(16.0, 34.0)
                fx += math.cos(fa) * step
                fy += math.sin(fa) * step * 0.68
                fa += rng.uniform(-0.20, 0.20)
                fpts.append((fx, fy))
            branches.append((fpts, rng.uniform(0.9, 1.4)))

    # Concentric spiderweb glass rings near the impact epicenter.
    rings = []
    for rad in (44.0, 92.0, 148.0):
        segs = []
        for i in range(rays):
            if rng.random() < 0.74:
                a1 = (i / rays) * math.tau + rng.uniform(-0.08, 0.08)
                a2 = ((i + 1) / rays) * math.tau + rng.uniform(-0.08, 0.08)
                r1 = rad * rng.uniform(0.88, 1.12)
                r2 = rad * rng.uniform(0.88, 1.12)
                segs.append(((math.cos(a1) * r1, math.sin(a1) * r1 * 0.60),
                             (math.cos(a2) * r2, math.sin(a2) * r2 * 0.60)))
        rings.append(segs)
    return branches, rings


CRACKS_L = _make_cracks(-1, 104729)
CRACKS_R = _make_cracks(1, 224737)


def _spawn_shards(cx, cy, side, accent, count=38, seed=1):
    """Spawn flying razor-sharp glass shards and impact sparks at a landing point."""
    rng = random.Random(seed)
    shards = []
    for i in range(count):
        is_spark = i >= count - 14
        # Burst outward & upward from the speaker's impact zone.
        angle = rng.uniform(-math.pi * 0.95, math.pi * 0.25)
        speed = rng.uniform(340.0, 1120.0) if not is_spark else rng.uniform(480.0, 1480.0)
        vx = math.cos(angle) * speed - side * rng.uniform(50.0, 260.0)
        vy = math.sin(angle) * speed - rng.uniform(220.0, 560.0)
        size = rng.uniform(7.0, 22.0) if not is_spark else rng.uniform(2.2, 5.0)
        verts = []
        if not is_spark:
            n = rng.choice((3, 3, 4))
            for k in range(n):
                va = (k / n) * math.tau + rng.uniform(-0.35, 0.35)
                vr = size * rng.uniform(0.42, 1.18)
                verts.append((math.cos(va) * vr, math.sin(va) * vr * rng.uniform(0.35, 0.92)))
        shards.append({
            'x': cx + rng.uniform(-95.0, 95.0),
            'y': cy + rng.uniform(-65.0, 55.0),
            'vx': vx,
            'vy': vy,
            'rot': rng.uniform(0.0, math.tau),
            'vrot': rng.uniform(-15.0, 15.0),
            'life': rng.uniform(0.58, 1.18) if not is_spark else rng.uniform(0.30, 0.68),
            'age': 0.0,
            'size': size,
            'verts': verts,
            'spark': is_spark,
            'shade': '#ffffff' if rng.random() < 0.52 else accent,
        })
    return shards


CRACK_HALF_W, CRACK_HALF_H = 380, 260


def _build_crack_surface(cracks, accent):
    """Pre-bake the tapering fractured-glass web once so fading costs <0.5 ms/frame."""
    branches, rings = cracks
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, CRACK_HALF_W * 2, CRACK_HALF_H * 2)
    cr = cairo.Context(surf)
    cr.translate(CRACK_HALF_W, CRACK_HALF_H)
    cr.set_line_cap(cairo.LINE_CAP_BUTT)
    cr.set_line_join(cairo.LINE_JOIN_MITER)

    for pts, base_w in branches:
        total = max(1, len(pts) - 1)
        for idx in range(total):
            frac = 1.0 - idx / total
            seg_w = max(0.35, base_w * (frac ** 1.35))
            seg_a = 0.28 + 0.72 * frac
            p1, p2 = pts[idx], pts[idx + 1]

            cr.save()
            cr.set_operator(cairo.OPERATOR_ADD)
            cr.move_to(*p1)
            cr.line_to(*p2)
            color(cr, accent, min(0.85, seg_a * 0.48))
            cr.set_line_width(seg_w * 2.5)
            cr.stroke()
            cr.restore()

            cr.move_to(*p1)
            cr.line_to(*p2)
            color(cr, '#ffffff', min(1.0, seg_a * 0.90))
            cr.set_line_width(seg_w * 0.80)
            cr.stroke()

    for r_idx, segs in enumerate(rings):
        r_alpha = max(0.05, 0.70 - r_idx * 0.16)
        for p1, p2 in segs:
            cr.move_to(*p1)
            cr.line_to(*p2)
        color(cr, '#ffffff', r_alpha)
        cr.set_line_width(max(0.55, 1.15 - r_idx * 0.25))
        cr.stroke()

    return surf


def draw_cracks(cr, cx, cy, scale, age, accent, cracks, cached=None, flash_halo=None):
    """Composite pre-baked tapering glass shatter fractures with a brief impact flash."""
    if age < 0.0 or age > 2.2:
        return
    fade = (1.0 - age / 2.2) ** 1.65
    flash = math.exp(-age * 10.0)
    surf = cached if cached is not None else _build_crack_surface(cracks, accent)

    cr.save()
    cr.translate(cx, cy)
    cr.scale(scale, scale)
    cr.save()
    cr.rectangle(-CRACK_HALF_W, -CRACK_HALF_H, CRACK_HALF_W * 2, CRACK_HALF_H * 2)
    cr.clip()
    cr.set_source_surface(surf, -CRACK_HALF_W, -CRACK_HALF_H)
    cr.get_source().set_filter(cairo.FILTER_FAST)
    cr.paint_with_alpha(min(1.0, fade + flash * 0.45))
    cr.restore()

    if flash > 0.02 and flash_halo is not None:
        cr.save()
        cr.set_operator(cairo.OPERATOR_ADD)
        cr.scale(2.2, 1.1)
        cr.rectangle(-110, -130, 220, 260)
        cr.clip()
        cr.set_source_surface(flash_halo, -110, -130)
        cr.get_source().set_filter(cairo.FILTER_FAST)
        cr.paint_with_alpha(min(1.0, flash * 0.92))
        cr.restore()
    cr.restore()


def _build_driver_sprites(side, glow_shade, highlight):
    """Pre-render 2x crisp cone & glossy 3D dust-cap sprites for 60+ fps excursion animation."""
    # Cone + surround sprite (radius 64 in local units, rendered at 2x).
    cone_r = 68
    cone_surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, cone_r * 4, cone_r * 4)
    cone_surf.set_device_scale(2.0, 2.0)
    cr = cairo.Context(cone_surf)
    cr.translate(cone_r, cone_r)

    # Ribbed rubber surround.
    cr.arc(0, 0, 60.0, 0, math.tau)
    gradient(cr, cairo.LinearGradient(-side * 42.0, -54.0, side * 48.0, 54.0),
             [(0.0, '#2a2e38', 1.0), (0.28, '#0b0c10', 1.0), (0.72, '#181b22', 1.0),
              (1.0, glow_shade, 0.56)])
    cr.fill()
    ring(cr, 54.0, '#050608', 0.9, 3.2)
    ring(cr, 50.0, '#ffffff', 0.18, 1.0)

    # Woven metallic cone.
    cr.arc(0, 0, 48.0, 0, math.tau)
    gradient(cr, cairo.RadialGradient(-side * 10.0, -14.0, 4.0, 0.0, 0.0, 50.0),
             [(0.0, '#2c303c', 1.0), (0.45, '#12141a', 1.0), (0.82, '#08090c', 1.0),
              (1.0, glow_shade, 0.72)])
    cr.fill()
    for gr in (34.0, 40.0, 45.0):
        ring(cr, gr, '#ffffff', 0.07, 0.8)
    cr.save()
    cr.arc(0, 0, 47.0, 0, math.tau)
    cr.clip()
    gradient(cr, cairo.LinearGradient(-44.0, -34.0, 44.0, 34.0),
             [(0.0, '#ffffff', 0.0), (0.44, '#ffffff', 0.03), (0.50, '#ffffff', 0.25),
              (0.56, '#ffffff', 0.02), (1.0, '#ffffff', 0.0)])
    cr.paint()
    cr.restore()
    ring(cr, 26.0, '#040507', 0.95, 2.5)

    # Glossy 3D domed dust-cap sprite (rendered at 2x).
    cap_r = 28
    cap_surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, cap_r * 4, cap_r * 4)
    cap_surf.set_device_scale(2.0, 2.0)
    ccr = cairo.Context(cap_surf)
    ccr.translate(cap_r, cap_r)
    circle(ccr, 23.0, '#07080b')
    ccr.arc(0, 0, 21.5, 0, math.tau)
    gradient(ccr, cairo.RadialGradient(-side * 6.0 - 4.0, -8.0, 1.5, 0.0, 0.0, 23.0),
             [(0.0, highlight, 0.90),
              (0.32, glow_shade, 0.65),
              (0.75, '#111319', 1.0),
              (1.0, '#050608', 1.0)])
    ccr.fill()
    ring(ccr, 21.5, '#ffffff', 0.26, 1.0)

    # Horn tweeter bullet sprite (rendered at 2x).
    tw_r = 20
    tw_surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, tw_r * 4, tw_r * 4)
    tw_surf.set_device_scale(2.0, 2.0)
    tcr = cairo.Context(tw_surf)
    tcr.translate(tw_r, tw_r)
    tcr.arc(0, 0, 13.5, 0, math.tau)
    gradient(tcr, cairo.RadialGradient(-side * 3.0 - 2.0, -4.0, 1.0, 0.0, 0.0, 14.5),
             [(0.0, '#ffffff', 0.94), (0.45, highlight, 0.68), (1.0, '#0b0d12', 1.0)])
    tcr.fill()

    return cone_surf, cap_surf, tw_surf


def _driver_3d(cr, y, radius, excursion, glow_level, side, accent, sprites):
    """Draw a recessed 2.5D acoustic driver popping forward along its 3D normal."""
    cone_surf, cap_surf, _ = sprites
    cr.save()
    cr.translate(0.0, y)
    cr.scale(radius / 68.0, radius / 68.0)

    # Audio-reactive outer flange neon ring.
    ring(cr, 66.5, accent, 0.24 + 0.72 * glow_level, 2.0 + 3.0 * excursion)

    # Dynamic 3D protruding cone + surround lunging forward along inward normal (-side).
    pop = excursion * 14.0
    cone_scale = 0.88 + 0.22 * excursion
    cr.save()
    cr.translate(-side * pop, -excursion * 2.2)
    cr.scale(cone_scale, cone_scale)

    if excursion > 0.30:
        cr.save()
        cr.set_operator(cairo.OPERATOR_ADD)
        ring(cr, 55.0 + excursion * 15.0, accent, (excursion - 0.30) * 0.74, 2.5)
        cr.restore()

    cr.set_source_surface(cone_surf, -68, -68)
    cr.get_source().set_filter(cairo.FILTER_FAST)
    cr.rectangle(-68, -68, 136, 136)
    cr.fill()

    # Live inner voice-coil neon halo.
    if glow_level > 0.04:
        cr.save()
        cr.set_operator(cairo.OPERATOR_ADD)
        ring(cr, 27.0, accent, 0.25 + 0.75 * glow_level, 2.2 + 2.4 * excursion)
        cr.restore()

    # Glossy 3D domed dust cap popping even slightly further out in 3D space.
    cr.translate(-side * excursion * 4.8, 0.0)
    cr.set_source_surface(cap_surf, -28, -28)
    cr.get_source().set_filter(cairo.FILTER_FAST)
    cr.rectangle(-28, -28, 56, 56)
    cr.fill()
    cr.restore()
    cr.restore()


def _tweeter_3d(cr, y, high_level, side, accent, sprites):
    """Draw the protruding horn tweeter phase plug & treble shimmer."""
    _, _, tw_surf = sprites
    cr.save()
    cr.translate(0.0, y)
    pop = high_level * 6.0
    cr.translate(-side * pop, 0.0)
    if high_level > 0.08:
        cr.save()
        cr.set_operator(cairo.OPERATOR_ADD)
        ring(cr, 18.0 + 10.0 * high_level, accent, high_level * 0.65, 2.4)
        circle(cr, 15.0 + 8.0 * high_level, accent, high_level * 0.36)
        cr.restore()
    s = 0.94 + 0.16 * high_level
    cr.scale(s, s)
    cr.set_source_surface(tw_surf, -20, -20)
    cr.get_source().set_filter(cairo.FILTER_FAST)
    cr.rectangle(-20, -20, 40, 40)
    cr.fill()
    cr.restore()


def _build_cabinet_surface(side, glow_shade, text='#e3e3e3'):
    """Pre-render static 2.5D monolith shell + recessed driver cavities & tweeter horn."""
    pad_x, pad_y = 220, 280
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, pad_x * 2, pad_y * 2)
    cr = cairo.Context(surf)
    cr.translate(pad_x, pad_y)
    s = side
    fot = (s * 96.0, -214.0)
    fit = (-s * 88.0, -198.0)
    fib = (-s * 88.0, 198.0)
    fob = (s * 96.0, 214.0)

    bot = (s * 156.0, -230.0)
    bit = (-s * 22.0, -216.0)
    bob = (s * 156.0, 188.0)

    # Seamless soft floor shadow directly beneath the cabinet base.
    cr.save()
    cr.translate(s * 20.0, 226.0)
    cr.scale(1.45, 0.34)
    gradient(cr, cairo.RadialGradient(0, 0, 12, 0, 0, 165),
             [(0.0, '#000000', 0.72), (0.58, '#000000', 0.30), (1.0, '#000000', 0.0)])
    cr.arc(0, 0, 165, 0, math.tau)
    cr.fill()
    cr.restore()

    # 1. 3D Top Crown Face.
    _poly(cr, (fot, fit, bit, bot))
    gradient(cr, cairo.LinearGradient(s * 150.0, -232.0, -s * 60.0, -196.0),
             [(0.0, '#0e1016', 1.0), (0.48, '#232834', 1.0), (1.0, glow_shade, 0.42)])
    cr.fill_preserve()
    color(cr, '#ffffff', 0.22)
    cr.set_line_width(1.2)
    cr.stroke()

    # 2. 3D Outer Side Monolith Wall (brushed metal + acoustic ribs).
    _poly(cr, (fot, bot, bob, fob))
    gradient(cr, cairo.LinearGradient(s * 96.0, -40.0, s * 156.0, 30.0),
             [(0.0, '#202430', 1.0), (0.35, '#111319', 1.0), (0.85, '#090a0e', 1.0), (1.0, '#050608', 1.0)])
    cr.fill_preserve()
    color(cr, '#ffffff', 0.14)
    cr.set_line_width(1.2)
    cr.stroke()

    cr.save()
    _poly(cr, (fot, bot, bob, fob))
    cr.clip()
    for i in range(-7, 8):
        ry = i * 24.0
        cr.move_to(s * 104.0, ry + 4.0)
        cr.line_to(s * 148.0, ry - 8.0)
        color(cr, '#ffffff', 0.08)
        cr.set_line_width(1.2)
        cr.stroke()
    cr.move_to(s * 101.0, -214.0)
    cr.line_to(s * 101.0, 214.0)
    color(cr, glow_shade, 0.34)
    cr.set_line_width(3.0)
    cr.stroke()
    cr.restore()

    # 3. Front Baffle Face (deep carbon chassis with perspective taper).
    _poly(cr, (fot, fit, fib, fob))
    gradient(cr, cairo.LinearGradient(s * 96.0, -210.0, -s * 88.0, 210.0),
             [(0.0, '#222631', 1.0), (0.28, '#13161d', 1.0), (0.72, '#0a0c10', 1.0), (1.0, '#151822', 1.0)])
    cr.fill()

    # Inner recessed acoustic frame.
    ifot = (s * 84.0, -200.0)
    ifit = (-s * 77.0, -186.0)
    ifib = (-s * 77.0, 186.0)
    ifob = (s * 84.0, 200.0)
    _poly(cr, (ifot, ifit, ifib, ifob))
    color(cr, '#06070a', 0.74)
    cr.fill_preserve()
    color(cr, '#ffffff', 0.12)
    cr.set_line_width(1.1)
    cr.stroke()

    for bx, by in ((s * 89.0, -205.0), (-s * 81.0, -191.0), (-s * 81.0, 191.0), (s * 89.0, 205.0)):
        cr.arc(bx, by, 2.6, 0, math.tau)
        color(cr, '#d8dce6', 0.48)
        cr.fill()

    # Pre-bake static recessed horn housing, woofer flanges, cavities & bass port slot.
    cr.save()
    cr.translate(s * 4.0, 0.0)
    cr.transform(cairo.Matrix(xx=0.90, yx=-s * 0.075, xy=0.0, yy=1.0, x0=0.0, y0=0.0))

    # Recessed tweeter horn waveguide.
    cr.save()
    cr.translate(0.0, -138.0)
    cr.scale(1.38, 0.84)
    circle(cr, 38.0, '#07080b', 0.96)
    gradient(cr, cairo.RadialGradient(-s * 8.0, -10.0, 4.0, 0.0, 0.0, 38.0),
             [(0.0, '#050608', 1.0), (0.65, '#141720', 1.0), (0.92, '#282d3a', 1.0),
              (1.0, glow_shade, 0.55)])
    cr.arc(0, 0, 36.0, 0, math.tau)
    cr.fill()
    ring(cr, 36.0, '#ffffff', 0.22, 1.4)
    ring(cr, 24.0, glow_shade, 0.36, 1.4)
    cr.restore()

    # Recessed mid-woofer and subwoofer mounting flanges + deep cavities.
    for dy, rad, bolts in ((-38.0, 44.0, False), (88.0, 68.0, True)):
        cr.save()
        cr.translate(0.0, dy)
        cr.scale(rad / 68.0, rad / 68.0)
        circle(cr, 72.0, '#07080b', 0.96)
        ring(cr, 71.0, '#ffffff', 0.20, 1.6)
        if bolts:
            for i in range(6):
                a = i * math.tau / 6.0 + math.pi / 6.0
                cr.arc(math.cos(a) * 69.0, math.sin(a) * 69.0, 2.0, 0, math.tau)
                color(cr, text, 0.38)
                cr.fill()
        gradient(cr, cairo.RadialGradient(s * 6.0, -8.0, 12.0, 0.0, 0.0, 64.0),
                 [(0.0, '#040507', 1.0), (0.78, '#0c0e13', 1.0), (1.0, '#1e222c', 0.95)])
        cr.arc(0, 0, 63.0, 0, math.tau)
        cr.fill()
        cr.restore()

    # Slotted bass reflex port cavity.
    cr.rectangle(-38.0, 169.0, 76.0, 13.0)
    color(cr, '#030406', 0.98)
    cr.fill()
    cr.restore()

    return surf


def _build_speaker_assets(side, glow_shade, text='#e3e3e3'):
    highlight = _mix_hex(glow_shade, '#ffffff', 0.58)
    return _build_cabinet_surface(side, glow_shade, text), _build_driver_sprites(side, glow_shade, highlight)


def draw_speaker_3d(cr, side, level, band, glow_shade, colors, now, drop_state,
                    bass_shake=True, assets=None):
    """Render a towering 2.5D studio monolith speaker with real-time audio destruction."""
    bass, mid, high, kick = band
    _, _, _, _, text, _ = colors
    highlight = _mix_hex(glow_shade, '#ffffff', 0.58)
    drop_y, drop_tilt, squash_x, squash_y, drop_alpha = drop_state
    if drop_alpha <= 0.01:
        return

    # Explosive audio-reactive cabinet recoil, scaling & chassis rattle (stays framed cleanly).
    energy = min(1.0, level * 0.55 + bass * 0.45 + kick * 0.55)
    recoil_x = side * (6.0 * level + 11.0 * bass + 10.0 * kick)
    recoil_y = -(8.0 * level + 16.0 * bass + 15.0 * kick)
    audio_rot = side * (0.040 * level + 0.072 * bass + 0.068 * kick)
    audio_sx = 1.0 + 0.072 * bass + 0.072 * kick + 0.025 * level
    audio_sy = 1.0 + 0.052 * bass + 0.048 * kick + 0.025 * level

    rattle_x = rattle_y = 0.0
    if bass_shake and (energy > 0.30 or kick > 0.20):
        r = max(0.0, energy - 0.25) * 8.0 + kick * 9.5
        phase_off = 0.0 if side < 0 else 1.9
        rattle_x = math.sin(now * 103.0 + phase_off) * r
        rattle_y = math.cos(now * 137.0 + phase_off) * r * 0.72

    cr.save()
    cr.translate(recoil_x + rattle_x, drop_y + recoil_y + rattle_y)
    cr.rotate(drop_tilt + audio_rot)
    cr.scale(squash_x * audio_sx, squash_y * audio_sy)

    s = side
    fot = (s * 96.0, -214.0)
    fit = (-s * 88.0, -198.0)
    fib = (-s * 88.0, 198.0)
    fob = (s * 96.0, 214.0)

    cabinet, sprites = assets if assets is not None else _build_speaker_assets(s, glow_shade, text)
    cr.save()
    cr.set_source_surface(cabinet, -220, -280)
    cr.get_source().set_filter(cairo.FILTER_FAST)
    cr.rectangle(-220, -280, 440, 560)
    cr.fill()
    cr.restore()

    # Live audio-reactive front bezel outline glow.
    _poly(cr, (fot, fit, fib, fob))
    color(cr, glow_shade, 0.34 + 0.56 * energy)
    cr.set_line_width(2.0)
    cr.stroke()

    # Glowing vertical neon LED light-guides along both edges of front baffle.
    cr.save()
    cr.set_operator(cairo.OPERATOR_ADD)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    strip_power = 0.24 + 0.76 * min(1.0, level * 0.65 + bass * 0.5 + kick * 0.6)
    for (p1, p2, w_mult) in (((s * 91.0, -172.0), (s * 91.0, 172.0), 1.0),
                             ((-s * 83.0, -162.0), (-s * 83.0, 162.0), 1.35)):
        cr.move_to(*p1)
        cr.line_to(*p2)
        color(cr, glow_shade, strip_power * 0.40)
        cr.set_line_width(8.0 * w_mult)
        cr.stroke()
        cr.move_to(*p1)
        cr.line_to(*p2)
        color(cr, highlight, strip_power * 0.92)
        cr.set_line_width(2.2 * w_mult)
        cr.stroke()
    cr.restore()

    # Perspective-aligned live 2.5D acoustic drivers.
    cr.save()
    cr.translate(s * 4.0, 0.0)
    cr.transform(cairo.Matrix(xx=0.90, yx=-s * 0.075, xy=0.0, yy=1.0, x0=0.0, y0=0.0))

    _tweeter_3d(cr, -138.0, min(1.0, high * 0.85 + level * 0.25), s, glow_shade, sprites)
    _driver_3d(cr, -38.0, 44.0, min(1.0, mid * 0.72 + level * 0.35 + kick * 0.28),
               min(1.0, mid * 0.75 + level * 0.35), s, glow_shade, sprites)
    _driver_3d(cr, 88.0, 68.0, min(1.0, bass * 0.85 + kick * 0.65 + level * 0.25),
               min(1.0, bass * 0.75 + kick * 0.65), s, glow_shade, sprites)

    # Bottom Slotted Bass Reflex Port sub-bass flare.
    port_glow = min(1.0, bass * 0.8 + kick * 0.85 + level * 0.2)
    if port_glow > 0.04:
        cr.save()
        cr.set_operator(cairo.OPERATOR_ADD)
        gradient(cr, cairo.LinearGradient(-38.0, 175.0, 38.0, 175.0),
                 [(0.0, glow_shade, 0.0), (0.22, glow_shade, port_glow * 0.85),
                  (0.5, highlight, port_glow), (0.78, glow_shade, port_glow * 0.85), (1.0, glow_shade, 0.0)])
        cr.rectangle(-36.0, 172.0, 72.0, 7.0)
        cr.fill()
        cr.restore()
    cr.restore()

    # Specular rim highlight along leading 3D cabinet corner.
    cr.move_to(*fot)
    cr.line_to(*fob)
    color(cr, '#ffffff', 0.22 + 0.36 * energy)
    cr.set_line_width(1.6)
    cr.stroke()

    cr.restore()


def text_layout(cr, value, size, width, lines, weight='Bold'):
    layout = PangoCairo.create_layout(cr)
    desc = f'Google Sans {weight}' if weight else 'Google Sans'
    font = Pango.FontDescription(desc)
    font.set_absolute_size(max(8, size) * Pango.SCALE)
    layout.set_font_description(font)
    layout.set_text(value, -1)
    layout.set_width(max(40, int(width)) * Pango.SCALE)
    layout.set_wrap(Pango.WrapMode.WORD_CHAR)
    layout.set_height(-lines)
    layout.set_ellipsize(Pango.EllipsizeMode.END)
    layout.set_alignment(Pango.Alignment.CENTER)
    return layout


def _build_stage_bundle(cover, colors, w, h, scale):
    """Build full backdrop + stereo lights + 2.5D cabinets + crack webs (thread-safe Cairo)."""
    _, surface_hex, _, accent, text_hex, _ = colors
    aura_colors = light_colors(cover, accent)
    left_c, center_c, right_c = aura_colors
    lights = (speaker_light(left_c), speaker_light(center_c), speaker_light(right_c))
    cabinets = (_build_speaker_assets(-1, left_c, text_hex),
                _build_speaker_assets(1, right_c, text_hex))
    crack_surfaces = (_build_crack_surface(CRACKS_L, left_c),
                      _build_crack_surface(CRACKS_R, right_c))

    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, max(1, math.ceil(w * scale)), max(1, math.ceil(h * scale)))
    surf.set_device_scale(scale, scale)
    cr = cairo.Context(surf)

    color(cr, BLACK)
    cr.paint()

    if cover:
        graded = grade_cover(cover, w, h, aura_colors)
        img_surf = _pil_to_surface(graded)
        cr.save()
        cr.scale(w / graded.width, h / graded.height)
        cr.set_source_surface(img_surf, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_BILINEAR)
        cr.paint()
        cr.restore()
    else:
        cr.save()
        cr.translate(w / 2, h / 2)
        cr.scale(w * 0.65, h * 0.65)
        gradient(cr, cairo.RadialGradient(0, 0, 0, 0, 0, 1),
                 [(0.0, center_c, 0.24), (0.45, surface_hex, 0.20), (1.0, BLACK, 1.0)])
        cr.paint()
        cr.restore()

    # 1. Elliptical perimeter vignette dimming all edges smoothly into obsidian.
    cr.save()
    cr.translate(w / 2, h / 2)
    cr.scale(w * 0.56, h * 0.60)
    gradient(cr, cairo.RadialGradient(0, 0, 0.20, 0, 0, 1.15),
             [(0.0, BLACK, 0.06), (0.48, BLACK, 0.26), (0.76, BLACK, 0.62), (1.0, BLACK, 0.92)])
    cr.paint()
    cr.restore()

    # 2. Side-stage shadow drapes framing the 2.5D speakers.
    gradient(cr, cairo.LinearGradient(0, 0, w, 0),
             [(0.0, BLACK, 0.78), (0.20, BLACK, 0.34), (0.35, BLACK, 0.0),
              (0.65, BLACK, 0.0), (0.80, BLACK, 0.34), (1.0, BLACK, 0.78)])
    cr.paint()

    # 3. Top & bottom cinema fade.
    gradient(cr, cairo.LinearGradient(0, 0, 0, h),
             [(0.0, BLACK, 0.80), (0.18, BLACK, 0.16), (0.50, BLACK, 0.0),
              (0.82, BLACK, 0.18), (1.0, BLACK, 0.88)])
    cr.paint()

    # 4. Soft center contrast scrim behind lyrics (zero box edges, crisp contrast on bright art).
    cr.save()
    cr.translate(w / 2, h * 0.52)
    cr.scale(w * 0.36, h * 0.44)
    gradient(cr, cairo.RadialGradient(0, 0, 0, 0, 0, 1),
             [(0.0, BLACK, 0.52), (0.56, BLACK, 0.30), (1.0, BLACK, 0.0)])
    cr.paint()
    cr.restore()

    return (w, h, scale), surf, aura_colors, lights, cabinets, crack_surfaces


class Vibe:
    def __init__(self, box, close, monitor):
        self._init_state(monitor)
        self.area = Gtk.DrawingArea()
        self.resize()
        self.area.add_events(Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK)
        self.area.connect('scroll-event', self.scroll)
        self.area.connect('draw', self.draw)
        box.set_border_width(0)
        overlay = Gtk.Overlay()
        box.pack_start(overlay, True, True, 0)
        overlay.add(self.area)
        close.set_valign(Gtk.Align.START)
        close.set_margin_top(20)
        close.set_margin_end(20)
        overlay.add_overlay(close)
        box.connect('destroy', self.stop)
        self.motion = (box.get_settings().get_property('gtk-enable-animations') and
                       typing_sound._settings().get('animations', True))
        # Start drop clock on the first actually painted frame so GTK/Wayland map never skips frames.
        self.start_time = None if self.motion else time.monotonic()
        self.last = time.monotonic()
        if self.motion:
            if not vibe_sfx.shatter_path().is_file():
                threading.Thread(target=vibe_sfx.ensure_shatter_wav, daemon=True).start()
            # Non-daemon so even closing the last popup reaps parec.
            threading.Thread(target=self.audio.run, daemon=False).start()
            # Lock animation to Wayland/GTK VSync instead of an unsynchronized 16ms timer.
            self._tick_id = self.area.add_tick_callback(self._on_frame)
            self.timer = None
        else:
            self._impact_l_done = self._impact_r_done = self._sfx_fired = True
            self._tick_id = None
            self.timer = GLib.timeout_add(100, self.tick)
        threading.Thread(target=self.watch, daemon=True).start()

    def _on_frame(self, widget, clock):
        if self.audio.closed.is_set():
            return False
        self.tick()
        return True

    def _init_state(self, monitor=None):
        self.colors = palettes.PALETTES[palettes.selected()]
        self.audio = OutputMonitor()
        self.levels = SILENCE
        self.bands = SILENCE_BANDS
        self.angle = 0.
        self.playing = False
        self.position = None
        self.duration = None
        self.stamp = 0.
        self.cover = self.background = None
        self._graded_cover = None
        self._pending_cover = None
        self.aura_colors = [self.colors[3]] * 3
        self.lights = None
        self.cabinets = None
        self.crack_surfaces = None
        self._assets_aura = None
        self.title = self.artist = ''
        self.track = {}
        self.loading = set()
        self.lyrics = media.Lyrics()
        self.line = self.cursor = 0
        self.slide = None
        self.line_pulse = 0.
        self.geometry = monitor.get_geometry() if monitor else None
        self.motion = True
        self.start_time = time.monotonic()
        self.last = self.start_time
        self.timer = None
        self._tick_id = None
        self._impact_l_done = False
        self._impact_r_done = False
        self._sfx_fired = False
        self._shake = 0.
        self._last_shock_l = 0.
        self._last_shock_r = 0.
        self.shards = []
        self.shockwaves = []
        self._bg_key = None

    def resize(self):
        g = self.geometry
        self.width = g.width if g else WIDTH
        self.height = g.height if g else HEIGHT
        if hasattr(self, 'area') and self.area is not None:
            self.area.set_size_request(self.width, self.height)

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
        self.duration = track.get('length')
        self.stamp = track.get('stamp', 0.)
        identity = {k: v for k, v in track.items() if k not in ('status', 'position', 'stamp')}
        if self.track == identity:
            self.sync_line(self.stamp)
            return
        self.track = identity
        self.title, self.artist = track.get('title', ''), track.get('artist', '')
        self.background = self.cover = self._graded_cover = self._pending_cover = None
        self.lyrics = media.Lyrics(track.get('text', ''))
        self.reset_lines(self.stamp)
        self.area.get_accessible().set_name(' · '.join(filter(None, ('Let Vibe', self.title, self.artist))))
        self.area.queue_draw()
        self.fetch('cover', media.cover)
        self.fetch('lyrics', media.lyrics)

    def fetch(self, kind, lookup):
        if not self.track or kind in self.loading:
            return
        track = self.track
        target_w = self.area.get_allocated_width() or self.width
        target_h = self.area.get_allocated_height() or self.height
        scale = self.area.get_scale_factor() or 1
        colors = self.colors
        self.loading.add(kind)

        def load():
            result = None
            prepared = None
            try:
                result = lookup(track)
                # Build the entire Cairo backdrop & speaker bundle off the GTK main thread.
                if kind == 'cover' and result is not None:
                    prepared = _build_stage_bundle(result, colors, target_w, target_h, scale)
            finally:
                GLib.idle_add(self.received, track, kind, lookup, result, prepared)

        threading.Thread(target=load, daemon=True).start()

    def _apply_cover(self, cover, prepared):
        self.cover = cover
        self._pending_cover = None
        if prepared is not None:
            key, surf, aura_colors, lights, cabinets, crack_surfaces = prepared
            self._bg_key = key
            self.background = surf
            self.aura_colors = aura_colors
            self.lights = lights
            self.cabinets = cabinets
            self.crack_surfaces = crack_surfaces
            self._assets_aura = tuple(aura_colors)
        else:
            self.background = None

    def received(self, track, kind, lookup, result, prepared=None):
        self.loading.discard(kind)
        if self.audio.closed.is_set():
            return
        if track is not self.track:
            self.fetch(kind, lookup)
            return
        if result is None:
            return
        if kind == 'cover':
            # Prepared bundle swaps in ~0.01 ms with zero main-thread stutter!
            self._apply_cover(result, prepared)
        else:
            self.lyrics = result
            self.reset_lines(time.monotonic())
        self.area.queue_draw()

    def reset_lines(self, now):
        self.slide = None
        self.line = self.cursor = 0
        self.line_pulse = 0.
        self.sync_line(now, animate=False)

    def move_line(self, index, now, animate=True):
        if self.line == index:
            return
        if self.motion and animate and abs(index - self.line) == 1:
            duration = SLIDE_SECONDS
            times = self.lyrics.times
            if 0 <= index < len(times) - 1:
                duration = min(duration, max(0.12, (times[index + 1] - times[index]) / 2))
            self.slide = (now, self.cursor, duration)
            self.line_pulse = 1.0
        else:
            self.cursor = index
            self.slide = None
            self.line_pulse = 0.65 if self.motion else 0.0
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
        ease = 1.0 - (1.0 - progress) ** 3.6
        self.cursor = origin + (self.line - origin) * ease
        if progress >= 1.0:
            self.cursor = float(self.line)
            self.slide = None
        self.area.queue_draw()

    def _trigger_impact(self, side, w, h):
        sx = w * (0.5 + side * SPEAKER_OFFSET_X)
        sy = h * 0.72
        accent = self.aura_colors[0 if side < 0 else 2]
        self._shake = max(self._shake, 1.0)
        self.shards.extend(_spawn_shards(sx, sy, side, accent, count=38,
                                         seed=9001 if side < 0 else 9002))
        self.shockwaves.append({
            'x': sx, 'y': sy, 'r': 32.0, 'max_r': min(w, h) * 0.44,
            'age': 0.0, 'life': 0.58, 'shade': accent, 'width': 5.5, 'flash': True,
        })
        if not self._sfx_fired:
            self._sfx_fired = True
            vibe_sfx.play_shatter()

    def _speaker_drop_state(self, side, elapsed, h):
        if not self.motion:
            return 0.0, 0.0, 1.0, 1.0, 1.0
        if elapsed < DROP_START:
            return -h * 1.25, -side * 0.16, 0.94, 1.08, 0.0
        if elapsed < IMPACT_TIME:
            u = (elapsed - DROP_START) / DROP_DURATION
            dy = -h * 1.22 * (1.0 - u ** 2.35)
            tilt = -side * 0.14 * (1.0 - u)
            stretch = 1.0 + 0.10 * u
            return dy, tilt, 1.0 / math.sqrt(stretch), stretch, min(1.0, u * 3.5)
        dt = elapsed - IMPACT_TIME
        if dt < 0.55:
            decay = math.exp(-dt * 9.5)
            osc = math.cos(dt * 34.0)
            squash = 0.13 * decay * osc
            bounce_y = -24.0 * math.exp(-dt * 10.5) * abs(math.sin(dt * 19.0))
            tilt = side * 0.085 * decay * math.sin(dt * 28.0)
            return bounce_y, tilt, 1.0 + squash, 1.0 - squash * 0.85, 1.0
        return 0.0, 0.0, 1.0, 1.0, 1.0

    def _advance_fx(self, now, dt, w, h):
        if self.start_time is None:
            return True
        elapsed = max(0.0, now - self.start_time)
        active = False

        if self.motion:
            if not self._impact_l_done and elapsed >= IMPACT_TIME:
                if self._pending_cover is not None:
                    self._apply_cover(*self._pending_cover)
                self._impact_l_done = True
                self._impact_r_done = True
                self._trigger_impact(-1, w, h)
                self._trigger_impact(1, w, h)
            if elapsed < LYRICS_REVEAL_START + LYRICS_REVEAL_DURATION + 1.8:
                active = True

        if self._shake > 0.004:
            self._shake *= math.exp(-dt * 7.8)
            active = True
        else:
            self._shake = 0.0

        if self.line_pulse > 0.004:
            self.line_pulse *= math.exp(-dt * 5.2)
            active = True
        else:
            self.line_pulse = 0.0

        # Audio-driven kick shockwaves & energetic edge sparks.
        if self.motion and self._impact_r_done:
            for side, band, last_attr in ((-1, self.bands[0], '_last_shock_l'),
                                          (1, self.bands[1], '_last_shock_r')):
                _, _, _, kick = band
                if kick > 0.46 and now - getattr(self, last_attr) > 0.16:
                    setattr(self, last_attr, now)
                    sx = w * (0.5 + side * SPEAKER_OFFSET_X)
                    sy = h * 0.58
                    accent = self.aura_colors[0 if side < 0 else 2]
                    self.shockwaves.append({
                        'x': sx, 'y': sy, 'r': 42.0,
                        'max_r': min(w, h) * (0.24 + 0.16 * kick),
                        'age': 0.0, 'life': 0.40, 'shade': accent,
                        'width': 2.4 + 3.2 * kick, 'flash': False,
                    })
                    if kick > 0.62 and len(self.shards) < 90:
                        self.shards.extend(_spawn_shards(
                            sx, sy, side, accent, count=5, seed=int(now * 1000) & 0xFFFF))

        if self.shards:
            kept = []
            for p in self.shards:
                p['age'] += dt
                if p['age'] < p['life']:
                    p['vy'] += 1650.0 * dt
                    p['vx'] *= math.exp(-dt * 1.15)
                    p['x'] += p['vx'] * dt
                    p['y'] += p['vy'] * dt
                    p['rot'] += p['vrot'] * dt
                    kept.append(p)
            self.shards = kept
            active = True

        if self.shockwaves:
            self.shockwaves = [sw for sw in self.shockwaves
                               if not (sw.__setitem__('age', sw['age'] + dt) or sw['age'] >= sw['life'])]
            active = True

        return active

    def tick(self):
        now = time.monotonic()
        dt = max(0.001, min(0.05, now - self.last))
        self.sync_line(now)
        if not self.motion:
            self.last = now
            return True
        needs_draw = False
        if self.slide:
            self.advance_slide(now)
            needs_draw = True
        levels = self.audio.levels(now)
        bands = self.audio.bands(now)
        if self.playing:
            self.angle = (self.angle + dt * math.tau / 22) % math.tau
        self.last = now
        w = self.area.get_allocated_width() or self.width
        h = self.area.get_allocated_height() or self.height
        fx_active = self._advance_fx(now, dt, w, h)
        if self.playing or levels != self.levels or bands != self.bands or fx_active:
            self.levels = levels
            self.bands = bands
            needs_draw = True
        if needs_draw:
            self.area.queue_draw()
        return True

    def backdrop(self, w, h, scale):
        """Synchronous fallback builder for initial empty state or resize."""
        _, surf, aura_colors, lights, cabinets, crack_surfaces = _build_stage_bundle(
            self.cover, self.colors, w, h, scale)
        self.aura_colors = aura_colors
        self.lights = lights
        self.cabinets = cabinets
        self.crack_surfaces = crack_surfaces
        self._assets_aura = tuple(aura_colors)
        return surf

    def _draw_header(self, cr, w, h, reveal, center_c):
        if reveal <= 0.01 or (not self.title and not self.artist):
            return
        unit = min(w / 1920.0, h / 1080.0)
        top_y = h * 0.052 - (1.0 - reveal) * 18.0
        max_w = w * 0.42

        cr.save()
        if self.title:
            t_size = max(14.0, 23.0 * unit)
            layout = text_layout(cr, self.title, t_size, max_w, 1, 'Bold')
            cr.move_to(w / 2 - max_w / 2, top_y + 2)
            color(cr, BLACK, 0.60 * reveal)
            PangoCairo.show_layout(cr, layout)
            cr.move_to(w / 2 - max_w / 2, top_y)
            color(cr, '#ffffff', 0.94 * reveal)
            PangoCairo.show_layout(cr, layout)
            top_y += layout.get_size()[1] / Pango.SCALE + 4.0 * unit

        if self.artist:
            a_size = max(11.0, 16.0 * unit)
            layout = text_layout(cr, self.artist, a_size, max_w, 1, 'Medium')
            cr.move_to(w / 2 - max_w / 2, top_y + 1.5)
            color(cr, BLACK, 0.50 * reveal)
            PangoCairo.show_layout(cr, layout)
            cr.move_to(w / 2 - max_w / 2, top_y)
            color(cr, _mix_hex(center_c, '#ffffff', 0.72), 0.84 * reveal)
            PangoCairo.show_layout(cr, layout)
            top_y += layout.get_size()[1] / Pango.SCALE + 12.0 * unit

        if self.duration and self.duration > 0 and self.position is not None:
            now = time.monotonic()
            pos = self.position + (max(0.0, now - self.stamp) if self.playing else 0.0)
            frac = max(0.0, min(1.0, pos / self.duration))
            bar_w = min(280.0 * unit, w * 0.24)
            bar_h = max(2.0, 2.8 * unit)
            bx = w / 2 - bar_w / 2
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_line_width(bar_h)
            cr.move_to(bx, top_y)
            cr.line_to(bx + bar_w, top_y)
            color(cr, '#ffffff', 0.18 * reveal)
            cr.stroke()
            if frac > 0.002:
                cr.move_to(bx, top_y)
                cr.line_to(bx + bar_w * frac, top_y)
                color(cr, _mix_hex(center_c, '#ffffff', 0.58), 0.92 * reveal)
                cr.stroke()
                cr.save()
                cr.set_operator(cairo.OPERATOR_ADD)
                cr.arc(bx + bar_w * frac, top_y, bar_h * 2.2, 0, math.tau)
                color(cr, center_c, 0.65 * reveal)
                cr.fill()
                cr.restore()
        cr.restore()

    def _draw_center_hero(self, cr, w, h, reveal, center_c, kick_avg):
        """Centered bold title/artist & subtle harmonic aura when no lyrics exist."""
        if reveal <= 0.01:
            return
        unit = min(w / 1920.0, h / 1080.0)
        max_w = w * 0.42
        cy = h * 0.50 + (1.0 - reveal) * 26.0
        title = self.title or 'Let Vibe'
        artist = self.artist or 'Play a track to feel the stage'
        breath = 1.0 + 0.025 * kick_avg

        cr.save()
        cr.translate(w / 2, cy)
        cr.scale(breath, breath)

        t_size = max(22.0, 52.0 * unit)
        t_lay = text_layout(cr, title, t_size, max_w, 2, 'Bold')
        th = t_lay.get_size()[1] / Pango.SCALE

        cr.save()
        cr.set_operator(cairo.OPERATOR_ADD)
        gradient(cr, cairo.RadialGradient(0, -10, 10, 0, -10, max_w * 0.46),
                 [(0.0, center_c, 0.22 * reveal), (1.0, center_c, 0.0)])
        cr.arc(0, -10, max_w * 0.46, 0, math.tau)
        cr.fill()
        cr.restore()

        cr.move_to(-max_w / 2, -th * 0.85 + 3.5)
        color(cr, BLACK, 0.65 * reveal)
        PangoCairo.show_layout(cr, t_lay)
        cr.move_to(-max_w / 2, -th * 0.85)
        color(cr, '#ffffff', 0.96 * reveal)
        PangoCairo.show_layout(cr, t_lay)

        a_size = max(14.0, 23.0 * unit)
        a_lay = text_layout(cr, artist, a_size, max_w, 2, 'Medium')
        cr.move_to(-max_w / 2, th * 0.26 + 2.5)
        color(cr, BLACK, 0.50 * reveal)
        PangoCairo.show_layout(cr, a_lay)
        cr.move_to(-max_w / 2, th * 0.26)
        color(cr, _mix_hex(center_c, '#ffffff', 0.72), 0.86 * reveal)
        PangoCairo.show_layout(cr, a_lay)
        cr.restore()

    def draw_lyrics(self, cr, w, h, reveal, center_c, kick_avg, now, halo=None):
        """Render large centered animated lyrics with smooth vertical slide, scale & glow."""
        if reveal <= 0.01:
            return
        unit = min(w / 1920.0, h / 1080.0)
        stage_top = h * 0.17
        stage_h = h * 0.72
        center_y = h * 0.525 + (1.0 - reveal) * 32.0
        max_w = w * 0.42
        step = max(68.0, 118.0 * unit)
        base_font = max(21.0, 46.0 * unit)

        cr.save()
        cr.rectangle(w / 2 - max_w * 0.58, stage_top, max_w * 1.16, stage_h)
        cr.clip()

        first = math.floor(self.cursor)
        for i in range(max(0, first - 2), min(len(self.lyrics.lines), first + 4)):
            offset = i - self.cursor
            distance = abs(offset)
            if distance > 2.6:
                continue
            focus = max(0.0, 1.0 - distance) ** 1.45
            edge_fade = max(0.0, min(1.0, (2.55 - distance) / 0.95))
            dim = 0.56 if offset > 0 else 0.36
            alpha = (dim + (1.0 - dim) * focus) * edge_fade * reveal
            if alpha <= 0.01:
                continue

            line_text = self.lyrics.lines[i]
            y_pos = center_y + step * offset
            if offset != 0:
                y_pos += math.copysign(15.0 * unit * min(1.0, distance), offset)

            if not line_text:
                if focus > 0.35:
                    cr.save()
                    cr.translate(w / 2, y_pos)
                    for d in (-1, 0, 1):
                        wave = 0.5 + 0.5 * math.sin(now * 4.2 - d * 0.9)
                        r = (4.5 + 2.8 * wave + 2.0 * kick_avg) * unit
                        cr.arc(d * 24.0 * unit, 0, r, 0, math.tau)
                        color(cr, _mix_hex(center_c, '#ffffff', 0.68), alpha * (0.45 + 0.55 * wave))
                        cr.fill()
                    cr.restore()
                continue

            layout = text_layout(cr, line_text, base_font, max_w, 3, 'Bold')
            lh = layout.get_size()[1] / Pango.SCALE

            pop = (0.045 * self.line_pulse + 0.016 * kick_avg) * focus
            scale = 0.68 + 0.32 * focus + pop

            cr.save()
            cr.translate(w / 2, y_pos)
            cr.scale(scale, scale)

            if focus > 0.25 and halo is not None:
                cr.save()
                cr.set_operator(cairo.OPERATOR_ADD)
                halo_a = (0.18 + 0.20 * self.line_pulse + 0.12 * kick_avg) * focus * reveal
                cr.scale(max_w * 0.50 / 110.0, max_w * 0.18 / 130.0)
                cr.rectangle(-110, -130, 220, 260)
                cr.clip()
                cr.set_source_surface(halo, -110, -130)
                cr.get_source().set_filter(cairo.FILTER_FAST)
                cr.paint_with_alpha(halo_a)
                cr.restore()

            # Clean subtle depth shadow scaled to focus so dim lines stay crisp, never muddy.
            shadow_a = min(0.75, alpha * (0.28 + 0.50 * focus))
            cr.move_to(-max_w / 2, -lh / 2 + (2.0 + 1.8 * focus) * unit)
            color(cr, BLACK, shadow_a)
            PangoCairo.show_layout(cr, layout)

            if focus > 0.5:
                cr.save()
                cr.set_operator(cairo.OPERATOR_ADD)
                cr.move_to(-max_w / 2, -lh / 2)
                color(cr, center_c, (0.22 + 0.24 * self.line_pulse) * focus * reveal)
                PangoCairo.show_layout(cr, layout)
                cr.restore()

            cr.move_to(-max_w / 2, -lh / 2)
            color(cr, '#ffffff', alpha)
            PangoCairo.show_layout(cr, layout)
            cr.restore()
        cr.restore()

    def _draw_shockwaves(self, cr):
        if not self.shockwaves:
            return
        cr.save()
        cr.set_operator(cairo.OPERATOR_ADD)
        for sw in self.shockwaves:
            u = sw['age'] / sw['life']
            ease = 1.0 - (1.0 - u) ** 2.6
            r = sw['r'] + (sw['max_r'] - sw['r']) * ease
            alpha = (1.0 - u) ** 1.8
            cr.save()
            cr.translate(sw['x'], sw['y'])
            ring(cr, r, sw['shade'], alpha * (0.68 if sw['flash'] else 0.42),
                 max(1.0, sw['width'] * (1.0 - u * 0.65)))
            ring(cr, r * 0.94, '#ffffff', alpha * (0.50 if sw['flash'] else 0.20),
                 max(0.8, sw['width'] * 0.35))
            cr.restore()
        cr.restore()

    def _draw_shards(self, cr):
        if not self.shards:
            return
        for p in self.shards:
            u = p['age'] / p['life']
            alpha = (1.0 - u) ** 1.35
            if alpha <= 0.02:
                continue
            cr.save()
            cr.translate(p['x'], p['y'])
            cr.rotate(p['rot'])
            if p['spark']:
                cr.set_operator(cairo.OPERATOR_ADD)
                cr.arc(0, 0, p['size'] * (1.0 - u * 0.4), 0, math.tau)
                color(cr, p['shade'], alpha * 0.95)
                cr.fill()
            else:
                glint = abs(math.cos(p['rot'] * 1.7))
                _poly(cr, p['verts'])
                color(cr, p['shade'], alpha * (0.28 + 0.56 * glint))
                cr.fill_preserve()
                color(cr, '#ffffff', alpha * (0.58 + 0.42 * glint))
                cr.set_line_width(1.1)
                cr.stroke()
            cr.restore()

    def draw(self, area, cr):
        w = max(1, area.get_allocated_width())
        h = max(1, area.get_allocated_height())
        scale_factor = area.get_scale_factor() or 1
        now = time.monotonic()

        bg_key = (w, h, scale_factor)
        if not self.background or self._bg_key != bg_key:
            self.background = self.backdrop(w, h, scale_factor)
            self._bg_key = bg_key

        # Start animation clock right after the very first frame builds its cached surfaces.
        if self.start_time is None:
            self.start_time = time.monotonic()
            self.last = self.start_time
            now = self.start_time
        elapsed = max(0.0, now - self.start_time)

        l_band, r_band = self.bands
        l_lvl, r_lvl = self.levels
        bass_avg = (l_band[0] + r_band[0]) * 0.5
        kick_avg = (l_band[3] + r_band[3]) * 0.5
        mid_avg = (l_band[1] + r_band[1]) * 0.5

        # Camera earthquake shake from speaker impacts + heavy bass hits.
        shake_mag = self._shake * 19.0 + (kick_avg * 7.0 if kick_avg > 0.36 else 0.0)
        shake_x = math.sin(now * 92.0) * shake_mag if (self.motion and shake_mag > 0.2) else 0.0
        shake_y = math.cos(now * 119.0) * shake_mag * 0.85 if (self.motion and shake_mag > 0.2) else 0.0

        # 1. Fullscreen color-graded Spotify cover with subtle bass zoom pump.
        cr.save()
        bg_zoom = 1.02 + (0.028 * bass_avg + 0.020 * kick_avg if self.motion else 0.0)
        cr.translate(w / 2 + shake_x * 0.65, h / 2 + shake_y * 0.65)
        cr.scale(bg_zoom, bg_zoom)
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_surface(self.background, -w / 2, -h / 2)
        cr.get_source().set_filter(cairo.FILTER_FAST)
        cr.paint()
        cr.restore()

        if self.motion and elapsed < 0.16:
            color(cr, BLACK, 1.0 - elapsed / 0.16)
            cr.paint()

        # 2. Focused stereo luminous rim halos behind speakers (keeps cover colors rich!).
        left_light, center_light, right_light = self.lights
        left_c, center_c, right_c = self.aura_colors
        unit = min(w / 1920.0, h / 1080.0)
        speaker_scale = max(0.32, min(w * 0.175 / 168.0, h * 0.68 / 460.0))

        cr.save()
        cr.translate(shake_x, shake_y)

        cr.save()
        cr.set_operator(cairo.OPERATOR_ADD)
        for side, lvl, band, halo in ((-1, l_lvl, l_band, left_light), (1, r_lvl, r_band, right_light)):
            glow_a = min(0.62, 0.16 + 0.26 * lvl + 0.22 * band[0] + 0.20 * band[3])
            cr.save()
            cr.translate(w * (0.5 + side * SPEAKER_OFFSET_X), h * 0.53)
            glow_s = speaker_scale * (1.72 + 0.36 * band[0] + 0.24 * band[3])
            cr.scale(glow_s, glow_s * 1.18)
            cr.rectangle(-110, -130, 220, 260)
            cr.clip()
            cr.set_source_surface(halo, -110, -130)
            cr.get_source().set_filter(cairo.FILTER_FAST)
            cr.paint_with_alpha(glow_a)
            cr.restore()

        cr.save()
        cr.translate(w / 2, h * 0.52)
        cs = max(w, h) / 480.0 * (1.0 + 0.12 * mid_avg + 0.08 * kick_avg)
        cr.scale(cs * 1.05, cs * 0.78)
        cr.rectangle(-110, -130, 220, 260)
        cr.clip()
        cr.set_source_surface(center_light, -110, -130)
        cr.get_source().set_filter(cairo.FILTER_FAST)
        cr.paint_with_alpha(min(0.24, 0.06 + 0.10 * mid_avg + 0.09 * kick_avg))
        cr.restore()
        cr.restore()

        # 3. Pre-baked impact fracture cracks around each speaker's landing zone.
        if self.motion and elapsed >= IMPACT_TIME:
            crack_l, crack_r = self.crack_surfaces or (None, None)
            age = elapsed - IMPACT_TIME
            draw_cracks(cr, w * (0.5 - SPEAKER_OFFSET_X), h * 0.72, speaker_scale * 1.0,
                        age, left_c, CRACKS_L, cached=crack_l, flash_halo=left_light)
            draw_cracks(cr, w * (0.5 + SPEAKER_OFFSET_X), h * 0.72, speaker_scale * 1.0,
                        age, right_c, CRACKS_R, cached=crack_r, flash_halo=right_light)

        # 4. Acoustic pressure shockwaves.
        self._draw_shockwaves(cr)

        # 5. Towering 2.5D Stereo Speakers (left & right).
        cab_l, cab_r = self.cabinets or (None, None)
        for side, lvl, band, shade, assets in ((-1, l_lvl, l_band, left_c, cab_l),
                                               (1, r_lvl, r_band, right_c, cab_r)):
            drop_state = self._speaker_drop_state(side, elapsed, h)
            cr.save()
            cr.translate(w * (0.5 + side * SPEAKER_OFFSET_X), h * 0.53)
            cr.scale(speaker_scale, speaker_scale)
            draw_speaker_3d(cr, side, lvl, band, shade, self.colors, now, drop_state,
                            bass_shake=self.motion, assets=assets)
            cr.restore()

        # 6. Flying glass shards & energy sparks.
        self._draw_shards(cr)

        cr.restore()  # End camera shake transform so text stays razor sharp.

        # 7. Centered Track Header & Animated Lyrics Stage.
        if self.motion:
            rev_u = max(0.0, min(1.0, (elapsed - LYRICS_REVEAL_START) / LYRICS_REVEAL_DURATION))
            reveal = 1.0 - (1.0 - rev_u) ** 3.0
        else:
            reveal = 1.0

        if self.lyrics.lines:
            self._draw_header(cr, w, h, reveal, center_c)
            self.draw_lyrics(cr, w, h, reveal, center_c, kick_avg, now, halo=center_light)
        else:
            self._draw_center_hero(cr, w, h, reveal, center_c, kick_avg)

        if reveal > 0.5 and h >= 400:
            hint_layout = text_layout(cr, 'LET VIBE', max(9.0, 11.0 * unit), 180, 1, 'Bold')
            cr.move_to(w / 2 - 90, h - max(22.0, 30.0 * unit))
            color(cr, '#ffffff', 0.16 * reveal)
            PangoCairo.show_layout(cr, hint_layout)

        return False

    def stop(self, *_):
        self.audio.closed.set()
        if self._tick_id and hasattr(self.area, 'remove_tick_callback'):
            self.area.remove_tick_callback(self._tick_id)
            self._tick_id = None
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
