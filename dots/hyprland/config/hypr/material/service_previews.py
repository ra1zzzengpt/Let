"""Interactive Cairo studio previews for Let Settings Services pages (Server, Weather, GitHub)."""
import hashlib
import math
import time

import cairo
from gi.repository import Gtk
import widgets as widget


def _hex_rgb(value):
    return tuple(int(value[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


def _mix(hex_a, hex_b, weight):
    a, b = _hex_rgb(hex_a), _hex_rgb(hex_b)
    return tuple(x + (y - x) * weight for x, y in zip(a, b))


class _AnimatedStage(Gtk.DrawingArea):
    """Lightweight Cairo stage that ticks smoothly only while mapped and animations are enabled."""
    def __init__(self, palette_fn, anim_fn, width=320, height=320):
        super().__init__()
        self._palette = palette_fn
        self._anim = anim_fn
        self._tick_id = None
        self._pulse_until = 0.0
        self.set_size_request(width, height)
        self.connect('draw', self._on_draw)
        self.connect('map', self._start_tick)
        self.connect('unmap', self._stop_tick)
        self.connect('destroy', self._stop_tick)

    def bump(self):
        self._pulse_until = time.monotonic() + 0.55
        self.queue_draw()

    def _start_tick(self, *_):
        if self._tick_id is not None:
            return
        if not self._anim():
            return

        def step(area, _clock):
            if not area.get_mapped():
                self._tick_id = None
                return False
            area.queue_draw()
            return True

        self._tick_id = self.add_tick_callback(step)

    def _stop_tick(self, *_):
        if self._tick_id is not None:
            self.remove_tick_callback(self._tick_id)
            self._tick_id = None

    def _pulse(self):
        rem = self._pulse_until - time.monotonic()
        return max(0.0, min(1.0, rem / 0.55))

    def _on_draw(self, area, cr):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        if w < 10 or h < 10:
            return False
        t = time.monotonic() if self._anim() else 0.0
        self.render(cr, w, h, self._palette(), t, self._pulse())
        return False

    def render(self, cr, w, h, colors, t, pulse):
        raise NotImplementedError


class ServerRackPreview(_AnimatedStage):
    """Interactive animated mini server rack reacting live to Host, Port, Agent URL and Token."""
    def __init__(self, palette_fn, anim_fn, initial):
        super().__init__(palette_fn, anim_fn, 326, 356)
        self.state = dict(initial)

    def update_state(self, **kwargs):
        self.state.update(kwargs)
        self.bump()

    def render(self, cr, w, h, colors, t, pulse):
        _, surface, raised, accent, fg, muted = colors
        host = str(self.state.get('host', '')).strip()
        user = str(self.state.get('user', '')).strip()
        port_raw = str(self.state.get('port', '')).strip()
        agent = str(self.state.get('agent_url', '')).strip()
        token = str(self.state.get('token', '')).strip()
        has_token_file = bool(self.state.get('has_token_file', False))

        try:
            port_num = int(port_raw)
            port_ok = 1 <= port_num <= 65535
        except (TypeError, ValueError):
            port_num = 0
            port_ok = False
        has_host = bool(host)
        has_agent = agent.startswith(('http://', 'https://')) and len(agent) > 8
        is_tls = agent.startswith('https://')
        has_auth = bool(token) or has_token_file
        online_ready = has_host and port_ok

        # Ambient studio glow behind rack
        grad = cairo.RadialGradient(w * 0.5, h * 0.38, 12, w * 0.5, h * 0.5, max(w, h) * 0.65)
        ar, ag, ab = _hex_rgb(accent)
        sr, sg, sb = _hex_rgb(surface)
        grad.add_color_stop_rgba(0, ar, ag, ab, 0.16 + 0.08 * pulse)
        grad.add_color_stop_rgba(1, sr, sg, sb, 0.0)
        widget.rounded(cr, 0, 0, w, h, 20)
        cr.set_source(grad)
        cr.fill()

        # Rack cabinet frame
        pad = 16
        rx, ry, rw, rh = pad, 14, w - 2 * pad, h - 28
        widget.rounded(cr, rx, ry, rw, rh, 18)
        cr.set_source_rgb(*_mix(surface, '#000000', 0.25))
        cr.fill_preserve()
        cr.set_source_rgba(ar, ag, ab, 0.24 + 0.28 * pulse if online_ready else 0.10)
        cr.set_line_width(1.5)
        cr.stroke()

        # Top ventilation slots & accent status bar
        bar_w = rw - 36
        widget.rounded(cr, rx + 18, ry + 10, bar_w, 4, 2)
        cr.set_source_rgba(ar, ag, ab, (0.65 + 0.35 * math.sin(t * 2.6)) if online_ready else 0.18)
        cr.fill()

        # Side rack mounting rails with screw perforations
        rail_l, rail_r = rx + 10, rx + rw - 18
        for rail_x in (rail_l, rail_r):
            widget.rounded(cr, rail_x, ry + 22, 8, rh - 34, 3)
            widget.color(cr, raised, 0.75)
            cr.fill()
            for sy in range(int(ry + 30), int(ry + rh - 18), 14):
                widget.color(cr, surface, 0.9)
                cr.arc(rail_x + 4, sy, 1.8, 0, math.tau)
                cr.fill()

        # Inner blade bay geometry
        bx = rx + 24
        bw = rw - 48

        def draw_blade(y, bh, active=True):
            widget.rounded(cr, bx, y, bw, bh, 11)
            cr.set_source_rgb(*_mix(raised, surface, 0.35 if active else 0.65))
            cr.fill_preserve()
            widget.color(cr, fg, 0.09 if active else 0.04)
            cr.set_line_width(1)
            cr.stroke()

        # --- BLADE 1: OLED Telemetry & Endpoint Display ---
        y1, h1 = ry + 24, 78
        draw_blade(y1, h1, True)
        # Recessed OLED screen
        widget.rounded(cr, bx + 10, y1 + 10, bw - 20, 34, 7)
        cr.set_source_rgb(*_mix(surface, '#000000', 0.45))
        cr.fill_preserve()
        cr.set_source_rgba(ar, ag, ab, 0.30 + 0.30 * pulse if online_ready else 0.10)
        cr.set_line_width(1)
        cr.stroke()

        # Pulsing endpoint LED
        led_alpha = (0.65 + 0.35 * math.sin(t * 3.8)) if online_ready else 0.30
        cr.set_source_rgba(ar, ag, ab, led_alpha)
        cr.arc(bx + 22, y1 + 27, 4.2, 0, math.tau)
        cr.fill()

        target = f'{user}@{host.rsplit("@", 1)[-1]}' if (user and has_host) else host
        endpoint = f'{target}:{port_num}' if (has_host and port_ok) else (target or 'awaiting host…')
        cr.select_font_face('JetBrains Mono', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(12)
        while len(endpoint) > 6 and cr.text_extents(endpoint).x_advance > bw - 52:
            endpoint = endpoint[:-2] + '…'
        widget.color(cr, fg if has_host else muted, 0.95)
        cr.move_to(bx + 34, y1 + 31)
        cr.show_text(endpoint)

        # Status pills inside Blade 1
        pills = [
            (f'SSH :{port_num}' if port_ok else 'PORT ?', port_ok),
            ('HTTPS' if is_tls else ('AGENT' if has_agent else 'NO AGENT'), has_agent),
            ('TOKEN' if has_auth else 'OPEN', has_auth),
        ]
        px = bx + 10
        for label, lit in pills:
            cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(9.5)
            pw = cr.text_extents(label).x_advance + 14
            widget.rounded(cr, px, y1 + 51, pw, 18, 9)
            widget.color(cr, accent if lit else muted, 0.22 if lit else 0.12)
            cr.fill()
            widget.color(cr, accent if lit else muted, 0.98 if lit else 0.72)
            cr.move_to(px + 7, y1 + 63)
            cr.show_text(label)
            px += pw + 6

        # --- BLADE 2: Compute / Metrics Telemetry Chassis ---
        y2, h2 = y1 + h1 + 10, 68
        draw_blade(y2, h2, has_agent or online_ready)
        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(9)
        widget.color(cr, muted, 0.85)
        cr.move_to(bx + 12, y2 + 17)
        cr.show_text('HOST TELEMETRY  ·  1U')

        # 3 live animated activity bars (CPU / RAM / NET)
        seed = sum(ord(ch) for ch in (host + agent)) or 42
        for i, tag in enumerate(('CPU', 'RAM', 'NET')):
            row_y = y2 + 26 + i * 13
            widget.color(cr, muted, 0.75)
            cr.set_font_size(8.5)
            cr.move_to(bx + 12, row_y + 7)
            cr.show_text(tag)
            track_x, track_w = bx + 42, bw - 68
            widget.rounded(cr, track_x, row_y + 1, track_w, 6, 3)
            widget.color(cr, surface, 0.9)
            cr.fill()
            frac = (0.28 + 0.52 * (0.5 + 0.5 * math.sin(t * (1.7 + i * 0.6) + seed * 0.1 + i * 1.9))) if has_agent else (0.14 if online_ready else 0.05)
            widget.rounded(cr, track_x, row_y + 1, max(8, track_w * frac), 6, 3)
            widget.color(cr, accent if has_agent else muted, 0.92 if has_agent else 0.45)
            cr.fill()
            # Micro LED on right
            blink = 0.45 + 0.55 * abs(math.sin(t * (3.0 + i) + i))
            widget.color(cr, accent if has_agent else muted, blink if has_agent else 0.22)
            cr.arc(bx + bw - 14, row_y + 4, 2.4, 0, math.tau)
            cr.fill()

        # --- BLADE 3: Docker Container Hot-Swap Bays ---
        y3, h3 = y2 + h2 + 10, 74
        draw_blade(y3, h3, has_agent)
        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(9)
        widget.color(cr, muted, 0.85)
        cr.move_to(bx + 12, y3 + 17)
        cr.show_text('DOCKER CONTAINERS  ·  2U')

        bay_gap = 6
        bay_w = (bw - 24 - 3 * bay_gap) / 4
        for i in range(4):
            cx = bx + 12 + i * (bay_w + bay_gap)
            cy = y3 + 25
            widget.rounded(cr, cx, cy, bay_w, 38, 6)
            widget.color(cr, surface, 0.92)
            cr.fill_preserve()
            widget.color(cr, accent if has_agent else fg, 0.25 if has_agent else 0.07)
            cr.set_line_width(1)
            cr.stroke()
            # Vent louvers inside drive/container bay
            for ly in range(3):
                widget.rounded(cr, cx + 6, cy + 8 + ly * 6, bay_w - 12, 2.5, 1.2)
                widget.color(cr, raised, 0.95)
                cr.fill()
            # Bay activity LED
            bay_on = has_agent and (i < 3 or math.sin(t * 2.2) > -0.2)
            led_a = (0.55 + 0.45 * math.sin(t * 4.2 + i * 1.4)) if bay_on else 0.18
            widget.color(cr, accent if bay_on else muted, led_a)
            cr.arc(cx + bay_w - 8, cy + 30, 2.6, 0, math.tau)
            cr.fill()
            # Latch handle
            widget.rounded(cr, cx + 6, cy + 28, bay_w - 22, 4, 2)
            widget.color(cr, fg, 0.22 if has_agent else 0.10)
            cr.fill()

        # --- BLADE 4: Patch Panel & RJ45 Uplink Switch ---
        y4 = y3 + h3 + 10
        h4 = max(44, (ry + rh - 14) - y4)
        draw_blade(y4, h4, online_ready)
        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(8.5)
        widget.color(cr, muted, 0.8)
        cr.move_to(bx + 12, y4 + 15)
        cr.show_text('UPLINK SWITCH')
        for i in range(4):
            px = bx + 12 + i * 24
            py = y4 + 22
            widget.rounded(cr, px, py, 18, 14, 3)
            cr.set_source_rgb(*_mix(surface, '#000000', 0.45))
            cr.fill_preserve()
            widget.color(cr, fg, 0.15)
            cr.set_line_width(0.8)
            cr.stroke()
            active_port = online_ready and (i == 0 or (has_agent and i in (1, 2)))
            blink = 0.4 + 0.6 * abs(math.sin(t * (5.2 + i) + i * 2.1))
            widget.color(cr, accent if active_port else muted, blink if active_port else 0.15)
            cr.arc(px + 14, py + 4, 1.7, 0, math.tau)
            cr.fill()

        # Bottom caption
        status_msg = 'Agent + SSH ready' if (online_ready and has_agent) else ('SSH monitor ready' if online_ready else 'Enter host to activate')
        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(10)
        ext = cr.text_extents(status_msg)
        widget.color(cr, accent if online_ready else muted, 0.9)
        cr.move_to(bx + bw - ext.x_advance - 10, y4 + 32)
        cr.show_text(status_msg)


class WeatherAtlasPreview(_AnimatedStage):
    """Interactive atmospheric horizon + live latitude/longitude radar reticle."""
    def __init__(self, palette_fn, anim_fn, initial):
        super().__init__(palette_fn, anim_fn, 326, 320)
        self.state = dict(initial)

    def update_state(self, **kwargs):
        self.state.update(kwargs)
        self.bump()

    def render(self, cr, w, h, colors, t, pulse):
        _, surface, raised, accent, fg, muted = colors
        city = str(self.state.get('city', '')).strip() or 'Your Location'
        try:
            lat = float(self.state.get('latitude', 0.0))
            lon = float(self.state.get('longitude', 0.0))
            valid = -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0
        except (TypeError, ValueError):
            lat, lon, valid = 0.0, 0.0, False

        # Outer studio stage card
        ar, ag, ab = _hex_rgb(accent)
        sr, sg, sb = _hex_rgb(surface)
        widget.rounded(cr, 8, 8, w - 16, h - 16, 20)
        cr.set_source_rgb(*_mix(surface, '#000000', 0.18))
        cr.fill_preserve()
        cr.set_source_rgba(ar, ag, ab, 0.22 + 0.24 * pulse if valid else 0.10)
        cr.set_line_width(1.4)
        cr.stroke()

        # Top atmospheric sky dome
        sky_x, sky_y, sky_w, sky_h = 20, 20, w - 40, 128
        cr.save()
        widget.rounded(cr, sky_x, sky_y, sky_w, sky_h, 16)
        cr.clip()
        sky = cairo.LinearGradient(sky_x, sky_y, sky_x + sky_w, sky_y + sky_h)
        sky.add_color_stop_rgba(0, ar, ag, ab, 0.24)
        sky.add_color_stop_rgba(1, sr, sg, sb, 0.92)
        cr.set_source(sky)
        cr.paint()

        # Drifting atmospheric clouds & sun/moon medallion
        drift = math.sin(t * 0.7) * 8.0
        is_north = lat >= 0
        icon_x, icon_y = sky_x + 56, sky_y + 56
        widget.color(cr, accent, 0.16)
        widget.flower(cr, icon_x, icon_y, 38, 10, t * 0.18)
        cr.save()
        cr.translate(icon_x, icon_y)
        cr.scale(0.58, 0.58)
        widget.weather_icon(cr, 0, 0, 'partly' if valid else 'cloud', is_north, accent, fg)
        cr.restore()

        # Subtle drifting horizon mist clouds
        for i, (cx, cy, rad) in enumerate(((sky_x + sky_w - 50, sky_y + 34, 18), (sky_x + sky_w - 92, sky_y + 92, 14))):
            widget.color(cr, fg, 0.08)
            cr.arc(cx + drift * (1 if i == 0 else -0.7), cy, rad, 0, math.tau)
            cr.arc(cx + rad * 0.9 + drift * (1 if i == 0 else -0.7), cy + 3, rad * 0.75, 0, math.tau)
            cr.fill()

        # City label & live coordinate badge
        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(20)
        label = city
        while len(label) > 4 and cr.text_extents(label).x_advance > sky_w - 118:
            label = label[:-2] + '…'
        widget.color(cr, fg)
        cr.move_to(sky_x + 106, sky_y + 54)
        cr.show_text(label)

        cr.select_font_face('JetBrains Mono', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(11)
        if valid:
            ns = 'N' if lat >= 0 else 'S'
            ew = 'E' if lon >= 0 else 'W'
            coord_txt = f'{abs(lat):.2f}° {ns} · {abs(lon):.2f}° {ew}'
        else:
            coord_txt = 'Coordinates out of range'
        widget.color(cr, accent if valid else muted, 0.95)
        cr.move_to(sky_x + 106, sky_y + 78)
        cr.show_text(coord_txt)

        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(10.5)
        widget.color(cr, muted, 0.85)
        cr.move_to(sky_x + 106, sky_y + 102)
        cr.show_text('Open-Meteo · 10 min sync')
        cr.restore()

        # Bottom interactive world coordinate grid & pulsing pin
        mx, my, mw, mh = 20, 160, w - 40, h - 180
        widget.rounded(cr, mx, my, mw, mh, 16)
        cr.set_source_rgb(*_mix(raised, surface, 0.45))
        cr.fill_preserve()
        widget.color(cr, fg, 0.08)
        cr.set_line_width(1)
        cr.stroke()

        # Dotted latitude / longitude graticule
        for gx in range(1, 12):
            px = mx + gx * mw / 12
            for gy in range(1, 7):
                py = my + gy * mh / 7
                widget.color(cr, muted, 0.24 if (gx == 6 or gy == 3) else 0.13)
                cr.arc(px, py, 1.3 if (gx == 6 or gy == 3) else 1.0, 0, math.tau)
                cr.fill()

        # Equator & Prime Meridian hairlines
        widget.color(cr, accent, 0.16)
        cr.set_line_width(1)
        cr.move_to(mx + 10, my + mh / 2)
        cr.line_to(mx + mw - 10, my + mh / 2)
        cr.move_to(mx + mw / 2, my + 10)
        cr.line_to(mx + mw / 2, my + mh - 10)
        cr.stroke()

        if valid:
            pin_x = mx + 14 + ((lon + 180.0) / 360.0) * (mw - 28)
            pin_y = my + 14 + ((90.0 - lat) / 180.0) * (mh - 28)

            # Subtle crosshair lines locking onto pin
            widget.color(cr, accent, 0.25)
            cr.set_line_width(1)
            cr.move_to(mx + 8, pin_y); cr.line_to(mx + mw - 8, pin_y)
            cr.move_to(pin_x, my + 8); cr.line_to(pin_x, my + mh - 8)
            cr.stroke()

            # Animated radar ripple rings
            ring_phase = (t * 0.75) % 1.0
            for off in (0.0, 0.5):
                p = (ring_phase + off) % 1.0
                widget.color(cr, accent, (1.0 - p) * 0.55)
                cr.set_line_width(1.6)
                cr.arc(pin_x, pin_y, 5.0 + p * 22.0, 0, math.tau)
                cr.stroke()

            # Crisp glowing pin dot
            widget.color(cr, surface)
            cr.arc(pin_x, pin_y, 6.5, 0, math.tau)
            cr.fill()
            widget.color(cr, accent)
            cr.arc(pin_x, pin_y, 4.5, 0, math.tau)
            cr.fill()

        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(9)
        widget.color(cr, muted, 0.7)
        cr.move_to(mx + 12, my + mh - 10)
        cr.show_text('LIVE COORDINATE LOCK')


class GitHubMatrixPreview(_AnimatedStage):
    """Interactive contribution heatmap & commit timeline reacting live to GitHub username."""
    def __init__(self, palette_fn, anim_fn, initial):
        super().__init__(palette_fn, anim_fn, 326, 304)
        self.state = dict(initial)

    def update_state(self, **kwargs):
        self.state.update(kwargs)
        self.bump()

    def render(self, cr, w, h, colors, t, pulse):
        _, surface, raised, accent, fg, muted = colors
        username = str(self.state.get('username', '')).strip().lstrip('@')
        has_user = bool(username)
        digest = hashlib.sha256((username or 'let-preview').encode()).digest()

        ar, ag, ab = _hex_rgb(accent)
        widget.rounded(cr, 8, 8, w - 16, h - 16, 20)
        cr.set_source_rgb(*_mix(surface, '#000000', 0.18))
        cr.fill_preserve()
        cr.set_source_rgba(ar, ag, ab, 0.22 + 0.25 * pulse if has_user else 0.10)
        cr.set_line_width(1.4)
        cr.stroke()

        # Profile header bar
        hx, hy = 22, 22
        widget.color(cr, accent, 0.22 if has_user else 0.10)
        widget.flower(cr, hx + 22, hy + 22, 22, 8, t * 0.15)
        initials = (username[:2] if has_user else 'GH').upper()
        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(14)
        ext = cr.text_extents(initials)
        widget.color(cr, accent if has_user else muted)
        cr.move_to(hx + 22 - ext.width / 2 - ext.x_bearing, hy + 22 + ext.height / 2)
        cr.show_text(initials)

        handle = f'@{username}' if has_user else '@username'
        cr.set_font_size(17)
        while len(handle) > 5 and cr.text_extents(handle).x_advance > w - 160:
            handle = handle[:-2] + '…'
        widget.color(cr, fg if has_user else muted)
        cr.move_to(hx + 54, hy + 20)
        cr.show_text(handle)

        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(11)
        widget.color(cr, muted, 0.85)
        cr.move_to(hx + 54, hy + 38)
        cr.show_text('Public profile · no token needed' if has_user else 'Enter username to link widgets')

        # Reactive 16x7 contribution heatmap
        gx, gy = 22, 82
        cols, rows = 16, 7
        cell = (w - 44 - (cols - 1) * 4) / cols
        wave = t * 1.4
        for col in range(cols):
            for row in range(rows):
                idx = (col * 7 + row) % len(digest)
                val = ((digest[idx] >> (row % 4)) & 0x0F) / 15.0
                shimmer = 0.5 + 0.5 * math.sin(wave - col * 0.35 + row * 0.25)
                lvl = (val * 0.72 + shimmer * 0.28) if has_user else (0.12 + shimmer * 0.10)
                alpha = 0.10 if lvl < 0.24 else min(0.95, 0.22 + lvl * 0.72)
                cx = gx + col * (cell + 4)
                cy = gy + row * (cell + 4)
                widget.rounded(cr, cx, cy, cell, cell, 3.2)
                widget.color(cr, accent if has_user else muted, alpha)
                cr.fill()

        # Commit graph preview below heatmap
        cy0 = gy + rows * (cell + 4) + 16
        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(9.5)
        widget.color(cr, muted, 0.8)
        cr.move_to(22, cy0)
        cr.show_text('DESKTOP COMMIT FEED PREVIEW')

        # Vertical git graph rail + 3 stylized commit bars
        rail_x = 30
        widget.color(cr, accent, 0.30 if has_user else 0.14)
        cr.set_line_width(1.6)
        cr.move_to(rail_x, cy0 + 16)
        cr.line_to(rail_x, cy0 + 62)
        cr.stroke()

        for i in range(3):
            ry = cy0 + 16 + i * 22
            glow = (0.65 + 0.35 * math.sin(t * 2.5 - i * 0.9)) if has_user else 0.3
            widget.color(cr, accent if has_user else muted, glow)
            cr.arc(rail_x, ry, 3.6, 0, math.tau)
            cr.fill()
            bar_len = 95 + (digest[i + 4] % 95)
            widget.rounded(cr, rail_x + 14, ry - 4, min(w - 68, bar_len), 8, 4)
            widget.color(cr, fg if has_user else muted, 0.20 if has_user else 0.10)
            cr.fill()
            widget.rounded(cr, rail_x + 14, ry + 6, min(w - 92, bar_len * 0.55), 4, 2)
            widget.color(cr, muted, 0.22)
            cr.fill()
