"""Mullvad VPN control using the installed Mullvad emblem tinted to the active Let palette."""
import io
import math
from pathlib import Path
import subprocess
import threading
import time

import cairo
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, GLib, Pango
import mullvad_status as vpn
import palettes
import typing_sound

QUICK_CODES = ('se', 'de', 'nl', 'ch', 'us', 'gb', 'fi', 'jp')
ICON_CANDIDATES = (
    Path('/usr/share/icons/hicolor/512x512/apps/mullvad-vpn.png'),
    Path('/usr/share/icons/hicolor/256x256/apps/mullvad-vpn.png'),
    Path('/usr/share/icons/hicolor/128x128/apps/mullvad-vpn.png'),
    Path('/usr/share/pixmaps/mullvad-vpn.png'),
)
_LOGO_CACHE = {}


def _rgb(value):
    clean = str(value or '#c5c5c5').lstrip('#')
    if len(clean) != 6:
        clean = 'c5c5c5'
    return tuple(int(clean[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def _rgb255(value):
    clean = str(value or '#c5c5c5').lstrip('#')
    if len(clean) != 6:
        clean = 'c5c5c5'
    return tuple(int(clean[i:i + 2], 16) for i in (0, 2, 4))


def _mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def _mix255(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def _protocol_label(details):
    endpoint = details.get('endpoint') if isinstance(details, dict) else None
    raw = str((endpoint or {}).get('tunnel_type') or '').strip().lower()
    if not raw:
        return ''
    if 'wireguard' in raw or raw == 'wg':
        return 'WireGuard'
    if 'openvpn' in raw:
        return 'OpenVPN'
    return raw.capitalize()


def presentation(data):
    state = data.get('state', 'unknown')
    details = data.get('details')
    details = details if isinstance(details, dict) else {}
    location = details.get('location') or {}
    country = str(location.get('country') or '')
    city = str(location.get('city') or '')
    relay = str(location.get('hostname') or '')
    protocol = _protocol_label(details)
    locked = bool(details.get('locked_down'))
    states = {
        'connected': ('Connected', country or 'Mullvad VPN', 'Disconnect', 'disconnect'),
        'disconnected': ('Internet blocked' if locked else 'Not connected', 'Mullvad VPN', 'Connect', 'connect'),
        'connecting': ('Connecting…', country or 'Mullvad VPN', 'Cancel connection', 'disconnect'),
        'disconnecting': ('Disconnecting…', 'Mullvad VPN', 'Please wait', None),
        'error': ('Connection failed', 'Mullvad VPN', 'Try again', 'connect'),
    }
    label, title, button, action = states.get(state, ('Status unavailable', 'Mullvad VPN', 'Retry', None))
    detail = (city if state == 'connected' else
              'Choose a location below' if state == 'disconnected' else '')
    return dict(
        state=state,
        status=label,
        title=title,
        detail=detail,
        button=button,
        action=action,
        country=country,
        relay=relay if state == 'connected' else '',
        protocol=protocol if state == 'connected' else '',
        locked_down=locked,
    )


def find_mullvad_icon():
    """Return the official locally installed Mullvad VPN icon path if present."""
    for candidate in ICON_CANDIDATES:
        if candidate.is_file():
            return candidate
    try:
        theme = Gtk.IconTheme.get_default()
        if theme is not None:
            info = theme.lookup_icon('mullvad-vpn', 256, 0)
            if info:
                path = Path(info.get_filename())
                if path.suffix.lower() == '.png' and path.is_file():
                    return path
    except Exception:
        pass
    return None


def tint_mullvad_image(source_path, colors, active=True, pixel_size=192):
    """Map the original Mullvad icon's luminance ramp cleanly onto the selected Let palette."""
    from PIL import Image

    _, surface_hex, raised_hex, accent_hex, text_hex, muted_hex = colors
    surface = _rgb255(surface_hex)
    raised = _rgb255(raised_hex)
    accent = _rgb255(accent_hex)
    text = _rgb255(text_hex)
    muted = _rgb255(muted_hex)

    # Original Mullvad PNG luminance zones:
    # ~0.14 dark navy bg/outline -> deep palette surface
    # ~0.55 mole fur             -> rich mid-tone
    # ~0.83 yellow hard hat      -> vibrant palette accent (or calm muted when off)
    # ~0.98 white headlamp lens  -> crisp bright text highlight
    dark = _mix255(surface, (0, 0, 0), 0.24)
    if active:
        fur = _mix255(raised, accent, 0.36)
        hat = accent
        lens = _mix255(text, (255, 255, 255), 0.55)
    else:
        fur = _mix255(surface, muted, 0.38)
        hat = _mix255(raised, muted, 0.64)
        lens = _mix255(raised, text, 0.50)

    stops = ((0.14, dark), (0.55, fur), (0.83, hat), (0.98, lens))
    r_lut, g_lut, b_lut = [], [], []
    for index in range(256):
        val = index / 255.0
        if val <= stops[0][0]:
            col = stops[0][1]
        elif val >= stops[-1][0]:
            col = stops[-1][1]
        else:
            col = stops[-1][1]
            for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
                if p0 <= val <= p1:
                    col = _mix255(c0, c1, (val - p0) / (p1 - p0))
                    break
        r_lut.append(col[0])
        g_lut.append(col[1])
        b_lut.append(col[2])

    with Image.open(source_path) as raw:
        img = raw.convert('RGBA').resize((pixel_size, pixel_size), Image.Resampling.LANCZOS)
    alpha = img.getchannel('A')
    lum = img.convert('L')
    return Image.merge('RGBA', (lum.point(r_lut), lum.point(g_lut), lum.point(b_lut), alpha))


def _tinted_surface(colors, active, pixel_size, icon_path=None):
    path = icon_path if icon_path is not None else find_mullvad_icon()
    if path is None:
        return None
    key = (str(path), colors, bool(active), int(pixel_size))
    cached = _LOGO_CACHE.get(key)
    if cached is not None:
        return cached
    try:
        try:
            tinted = tint_mullvad_image(path, colors, active=active, pixel_size=pixel_size)
        except ImportError:
            # Pillow is only needed for tinting, never for the VPN controls.
            surface = cairo.ImageSurface.create_from_png(str(path))
        else:
            buf = io.BytesIO()
            tinted.save(buf, format='PNG')
            buf.seek(0)
            surface = cairo.ImageSurface.create_from_png(buf)
        if len(_LOGO_CACHE) > 24:
            _LOGO_CACHE.clear()
        _LOGO_CACHE[key] = surface
        return surface
    except (OSError, ValueError, cairo.Error):
        return None


def draw_mullvad_stage(cr, width, height, colors, state='disconnected', locked_down=False, phase=0.0, icon_path=None):
    """Paint the hero emblem stage: ambient radar contours + palette-tinted original Mullvad logo."""
    _, surface_hex, raised_hex, accent_hex, text_hex, muted_hex = colors
    surface = _rgb(surface_hex)
    raised = _rgb(raised_hex)
    accent = _rgb(accent_hex)
    muted = _rgb(muted_hex)

    connected = state == 'connected'
    transitioning = state in ('connecting', 'disconnecting')
    errored = state == 'error'

    cx, cy = width / 2.0, height / 2.0
    logo_d = min(width, height) * 0.72
    logo_r = logo_d / 2.0

    cr.save()
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)

    # 1. Soft radial aura & subtle concentric tunnel rings behind the medallion.
    if connected or transitioning:
        pulse = 0.86 + 0.14 * math.sin(phase * 2.4) if transitioning else 1.0
        aura = cairo.RadialGradient(cx, cy, logo_r * 0.65, cx, cy, min(width, height) * 0.68)
        aura.add_color_stop_rgba(0.0, *accent, 0.24 * pulse)
        aura.add_color_stop_rgba(0.65, *accent, 0.07 * pulse)
        aura.add_color_stop_rgba(1.0, *accent, 0.0)
        cr.set_source(aura)
        cr.rectangle(0, 0, width, height)
        cr.fill()

    ring_col = accent if (connected or transitioning) else muted
    for offset, alpha in ((14, 0.14 if connected else 0.07), (28, 0.08 if connected else 0.04), (44, 0.045 if connected else 0.02)):
        cr.set_source_rgba(*ring_col, alpha)
        cr.set_line_width(1.1)
        cr.arc(cx, cy, logo_r + offset, 0, math.tau)
        cr.stroke()

    # 2. Original Mullvad PNG logo tinted to the active Let palette (or crisp fallback).
    px = max(96, int(round(logo_d * 2)))
    logo_surface = _tinted_surface(colors, active=(connected or transitioning), pixel_size=px, icon_path=icon_path)
    if logo_surface is not None:
        cr.save()
        cr.translate(cx - logo_r, cy - logo_r)
        scale = logo_d / logo_surface.get_width()
        cr.scale(scale, scale)
        cr.set_source_surface(logo_surface, 0, 0)
        cr.paint()
        cr.restore()
    else:
        cr.set_source_rgb(*surface)
        cr.arc(cx, cy, logo_r, 0, math.tau)
        cr.fill()
        cr.set_source_rgb(*(accent if connected else muted))
        cr.set_line_width(2.6)
        s = logo_r * 0.48
        cr.move_to(cx, cy - s * 1.15)
        cr.line_to(cx + s, cy - s * 0.65)
        cr.line_to(cx + s * 0.85, cy + s * 0.35)
        cr.curve_to(cx + s * 0.72, cy + s * 0.85, cx + s * 0.32, cy + s * 1.1, cx, cy + s * 1.25)
        cr.curve_to(cx - s * 0.32, cy + s * 1.1, cx - s * 0.72, cy + s * 0.85, cx - s * 0.85, cy + s * 0.35)
        cr.line_to(cx - s, cy - s * 0.65)
        cr.close_path()
        cr.stroke()

    # 3. Clean outer status ring hugging the circular logo.
    ring_r = logo_r + 1.5
    if connected:
        cr.set_source_rgb(*accent)
        cr.set_line_width(2.4)
        cr.arc(cx, cy, ring_r, 0, math.tau)
        cr.stroke()
    elif transitioning:
        cr.set_source_rgba(*muted, 0.25)
        cr.set_line_width(2.2)
        cr.arc(cx, cy, ring_r, 0, math.tau)
        cr.stroke()
        cr.set_source_rgb(*accent)
        cr.set_line_width(2.8)
        start = phase * 4.0
        cr.arc(cx, cy, ring_r, start, start + math.pi * 0.72)
        cr.stroke()
    else:
        cr.set_source_rgba(*muted, 0.36 if not errored else 0.62)
        cr.set_line_width(1.8)
        if errored:
            cr.set_dash([5.0, 4.0])
        cr.arc(cx, cy, ring_r, 0, math.tau)
        cr.stroke()
        cr.set_dash([])

    # 4. Crisp status micro-badge on bottom-right perimeter (connected / lockdown / error).
    if connected or locked_down or errored:
        bx = cx + logo_r * 0.72
        by = cy + logo_r * 0.72
        br = max(9.5, logo_r * 0.22)
        cr.set_source_rgb(*raised)
        cr.arc(bx, by, br + 2.8, 0, math.tau)
        cr.fill()
        cr.set_source_rgb(*(accent if (connected or locked_down) else muted))
        cr.arc(bx, by, br, 0, math.tau)
        cr.fill()
        cr.set_source_rgb(*surface)
        cr.set_line_width(2.1)
        if connected:
            cr.move_to(bx - br * 0.42, by + br * 0.04)
            cr.line_to(bx - br * 0.10, by + br * 0.36)
            cr.line_to(bx + br * 0.44, by - br * 0.30)
            cr.stroke()
        elif locked_down:
            cr.rectangle(bx - br * 0.38, by - br * 0.04, br * 0.76, br * 0.54)
            cr.fill()
            cr.set_line_width(1.7)
            cr.arc(bx, by - br * 0.12, br * 0.26, math.pi, math.tau)
            cr.stroke()
        else:
            cr.move_to(bx, by - br * 0.38)
            cr.line_to(bx, by + br * 0.08)
            cr.stroke()
            cr.arc(bx, by + br * 0.38, br * 0.12, 0, math.tau)
            cr.fill()

    cr.restore()


class VPNPanel:
    def __init__(self, box, window, header=None):
        self.window = window
        self.alive = True
        self.busy = False
        self.acting = False
        self.pending = None
        self.data = {}
        self.selected = None
        self.loaded = False
        self.rows = []
        self.quick_buttons = {}
        self.last_error = False
        self.anim_timer = None
        self.anim_start = time.monotonic()

        box.set_size_request(356, -1)

        # Unified top bar: brand + live status pill alongside the window close button.
        top = header if header is not None else Gtk.Box(spacing=8)
        brand = Gtk.Label(label='Mullvad VPN', xalign=0)
        brand.get_style_context().add_class('vpn-brand')
        top.pack_start(brand, False, False, 0)

        self.pill = Gtk.Box(spacing=5)
        self.pill.set_valign(Gtk.Align.CENTER)
        self.pill.get_style_context().add_class('vpn-pill')
        self.pill_dot = Gtk.Label(label='●')
        self.pill_dot.get_style_context().add_class('vpn-pill-dot')
        self.state_label = Gtk.Label(label='Reading…', xalign=0)
        self.pill.pack_start(self.pill_dot, False, False, 0)
        self.pill.pack_start(self.state_label, False, False, 0)
        top.pack_start(self.pill, False, False, 0)
        if header is None:
            box.pack_start(top, False, False, 0)

        # Centered hero showcase card with the tinted original Mullvad logo.
        stage = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        stage.get_style_context().add_class('vpn-stage')
        self.hero_card = stage

        icon = Gtk.DrawingArea()
        icon.set_size_request(316, 134)
        icon.connect('draw', self.draw_stage)
        self.icon = icon
        stage.pack_start(icon, False, False, 0)

        self.title = Gtk.Label(label='Mullvad VPN', xalign=0.5)
        self.title.set_ellipsize(Pango.EllipsizeMode.END)
        self.title.get_style_context().add_class('vpn-country')
        stage.pack_start(self.title, False, False, 0)

        self.detail = Gtk.Label(xalign=0.5)
        self.detail.set_ellipsize(Pango.EllipsizeMode.END)
        self.detail.get_style_context().add_class('muted')
        stage.pack_start(self.detail, False, False, 0)

        self.meta_row = Gtk.Box(spacing=6)
        self.meta_row.set_halign(Gtk.Align.CENTER)
        self.meta_row.set_margin_top(4)
        self.meta_row.set_no_show_all(True)
        self.proto_chip = Gtk.Label(xalign=0.5)
        self.proto_chip.get_style_context().add_class('vpn-meta-chip')
        self.relay_chip = Gtk.Label(xalign=0.5)
        self.relay_chip.set_ellipsize(Pango.EllipsizeMode.END)
        self.relay_chip.set_max_width_chars(22)
        self.relay_chip.get_style_context().add_class('vpn-meta-chip')
        self.meta_row.pack_start(self.proto_chip, False, False, 0)
        self.meta_row.pack_start(self.relay_chip, False, False, 0)
        stage.pack_start(self.meta_row, False, False, 0)

        box.pack_start(stage, False, False, 0)

        # Primary CTA + optional reconnect
        actions = Gtk.Box(spacing=8)
        self.main = Gtk.Button(label='Please wait')
        self.main.get_style_context().add_class('primary')
        self.main.get_style_context().add_class('vpn-main-btn')
        self.main.connect('clicked', self.toggle)
        actions.pack_start(self.main, True, True, 0)

        self.reconnect = Gtk.Button(label='↻')
        self.reconnect.set_tooltip_text('Reconnect to a fresh relay')
        self.reconnect.get_style_context().add_class('vpn-icon-btn')
        self.reconnect.connect('clicked', lambda *_: self.request('reconnect'))
        self.reconnect.set_no_show_all(True)
        actions.pack_start(self.reconnect, False, False, 0)

        self.spinner = Gtk.Spinner()
        actions.pack_start(self.spinner, False, False, 0)
        box.pack_start(actions, False, False, 0)

        # Expandable location selector
        self.location = Gtk.Button()
        self.location.get_style_context().add_class('location-toggle')
        loc_inner = Gtk.Box(spacing=8)
        self.loc_label = Gtk.Label(label='Change location', xalign=0)
        self.loc_badge = Gtk.Label(label='', xalign=1)
        self.loc_badge.get_style_context().add_class('vpn-code-badge')
        self.loc_badge.set_no_show_all(True)
        self.loc_chevron = Gtk.Label(label='▾')
        self.loc_chevron.get_style_context().add_class('muted')
        loc_inner.pack_start(self.loc_label, True, True, 0)
        loc_inner.pack_start(self.loc_badge, False, False, 0)
        loc_inner.pack_end(self.loc_chevron, False, False, 0)
        self.location.add(loc_inner)
        box.pack_start(self.location, False, False, 0)

        self.picker = Gtk.Revealer()
        self.picker.set_transition_duration(170)
        self.picker.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.location.connect('clicked', self.toggle_picker)
        box.pack_start(self.picker, False, False, 0)

        inside = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        inside.get_style_context().add_class('vpn-picker-card')
        self.picker.add(inside)

        self.quick_bar = Gtk.Box(spacing=6)
        self.quick_bar.set_homogeneous(True)
        self.quick_bar.set_no_show_all(True)
        inside.pack_start(self.quick_bar, False, False, 0)

        search = Gtk.SearchEntry()
        search.set_placeholder_text('Search countries or ISO code…')
        self.search = search
        inside.pack_start(search, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(176)
        scroll.set_max_content_height(176)
        self.list = Gtk.ListBox()
        self.list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.list.get_style_context().add_class('country-list')
        scroll.add(self.list)
        self.list.set_filter_func(
            lambda row: (search.get_text().casefold() in row.country[1].casefold()
                         or search.get_text().casefold() in row.country[0])
        )
        search.connect('search-changed', lambda *_: self.list.invalidate_filter())
        self.list.connect('row-selected', self.choose)
        self.list.connect('row-activated', self.activate_row)
        inside.pack_start(scroll, False, False, 0)

        self.apply = Gtk.Button(label='Select a country')
        self.apply.set_sensitive(False)
        self.apply.get_style_context().add_class('primary')
        self.apply.connect('clicked', lambda *_: self.request('country', self.selected[0]) if self.selected else None)
        inside.pack_start(self.apply, False, False, 0)

        self.error = Gtk.Label(xalign=0, wrap=True)
        self.error.set_max_width_chars(40)
        self.error.get_style_context().add_class('muted')
        self.error.set_no_show_all(True)
        box.pack_start(self.error, False, False, 0)

        self.main.set_sensitive(False)
        self.timer = GLib.timeout_add_seconds(3, self.poll)
        window.connect('destroy', self.close)
        self.request()

    def toggle_picker(self, *_):
        opening = not self.picker.get_reveal_child()
        self.picker.set_reveal_child(opening)
        self.loc_chevron.set_text('▴' if opening else '▾')
        if opening:
            self.search.grab_focus()

    def draw_stage(self, area, cr):
        colors = palettes.PALETTES[palettes.selected()]
        view = presentation(self.data)
        phase = time.monotonic() - self.anim_start
        w = max(120, area.get_allocated_width())
        h = max(120, area.get_allocated_height())
        draw_mullvad_stage(
            cr,
            w,
            h,
            colors,
            state=view['state'],
            locked_down=view['locked_down'],
            phase=phase,
        )
        return False

    def sync_animation(self, state):
        animated = state in ('connecting', 'disconnecting') and typing_sound._settings().get('animations', True)
        if animated and self.anim_timer is None:
            self.anim_timer = GLib.timeout_add(33, self._tick_anim)
        elif not animated and self.anim_timer is not None:
            GLib.source_remove(self.anim_timer)
            self.anim_timer = None

    def _tick_anim(self):
        if not self.alive:
            self.anim_timer = None
            return False
        self.icon.queue_draw()
        return True

    def choose(self, _, row):
        self.selected = row.country if row else None
        self.update_controls()

    def activate_row(self, _, row):
        if row and not self.acting:
            self.selected = row.country
            self.request('country', row.country[0])

    def _sync_pill_style(self, view):
        ctx = self.pill.get_style_context()
        hero_ctx = self.hero_card.get_style_context()
        for cls in ('vpn-pill-on', 'vpn-pill-busy', 'vpn-pill-warn'):
            ctx.remove_class(cls)
        if view['state'] == 'connected':
            ctx.add_class('vpn-pill-on')
            hero_ctx.add_class('vpn-stage-connected')
        else:
            hero_ctx.remove_class('vpn-stage-connected')
            if view['state'] in ('connecting', 'disconnecting'):
                ctx.add_class('vpn-pill-busy')
            elif view['state'] == 'error' or view['locked_down']:
                ctx.add_class('vpn-pill-warn')

        main_ctx = self.main.get_style_context()
        if view['state'] == 'connected' and not self.last_error:
            main_ctx.remove_class('primary')
            main_ctx.add_class('vpn-disconnect')
        else:
            main_ctx.remove_class('vpn-disconnect')
            main_ctx.add_class('primary')

    def update_controls(self):
        view = presentation(self.data)
        self._sync_pill_style(view)
        self.sync_animation(view['state'])
        self.main.set_label('Retry' if self.last_error else view['button'])
        self.main.set_sensitive(not self.acting and (
            self.last_error or view['action'] is not None or view['state'] == 'unknown'
        ))
        self.reconnect.set_visible(view['state'] == 'connected')
        self.reconnect.set_sensitive(not self.acting and not self.last_error)
        self.apply.set_label('Connect to ' + self.selected[1] if self.selected else 'Select a country')
        self.apply.set_sensitive(self.selected is not None and not self.acting)
        self.location.set_sensitive(self.loaded and not self.acting)
        for btn in self.quick_buttons.values():
            btn.set_sensitive(not self.acting)
        if self.acting or view['state'] in ('connecting', 'disconnecting'):
            self.spinner.start()
        else:
            self.spinner.stop()

    def toggle(self, *_):
        self.request(None if self.last_error else presentation(self.data)['action'])

    def poll(self):
        self.request()
        return self.alive

    def request(self, action=None, country=None):
        if not self.alive:
            return
        if self.busy:
            if action:
                self.pending = (action, country)
                self.acting = True
                self.update_controls()
            return
        self.busy = True
        self.acting = bool(action)
        self.update_controls()
        need_rows = not self.loaded

        def worker():
            data = None
            rows = None
            error = ''
            try:
                if action:
                    vpn.action(action, country)
                data = vpn.status()
                if need_rows:
                    rows = vpn.countries()
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                error = str(exc)
            GLib.idle_add(self.received, data, rows, error)

        threading.Thread(target=worker, daemon=True).start()

    def _populate_countries(self, rows):
        by_code = {code: name for code, name in rows}
        quick = [(code, by_code[code]) for code in QUICK_CODES if code in by_code][:5]
        if quick:
            for code, name in quick:
                btn = Gtk.Button(label=code.upper())
                btn.set_tooltip_text(f'Connect to {name}')
                btn.get_style_context().add_class('vpn-quick-chip')
                btn.connect('clicked', lambda _, c=code: self.request('country', c))
                self.quick_bar.pack_start(btn, True, True, 0)
                self.quick_buttons[code] = btn
            self.quick_bar.set_no_show_all(False)
            self.quick_bar.show_all()

        for code, name in rows:
            row = Gtk.ListBoxRow()
            row.country = (code, name)
            inner = Gtk.Box(spacing=10)
            inner.set_margin_start(10)
            inner.set_margin_end(10)
            inner.set_margin_top(7)
            inner.set_margin_bottom(7)

            badge = Gtk.Label(label=code.upper())
            badge.get_style_context().add_class('vpn-code-badge')
            inner.pack_start(badge, False, False, 0)

            name_lbl = Gtk.Label(label=name, xalign=0)
            name_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            inner.pack_start(name_lbl, True, True, 0)

            dot = Gtk.Label(label='●')
            dot.get_style_context().add_class('vpn-active-dot')
            dot.set_no_show_all(True)
            row.active_dot = dot
            inner.pack_end(dot, False, False, 0)

            row.add(inner)
            self.list.add(row)
            self.rows.append(row)
        self.list.show_all()

    def _sync_active_country_markers(self, current_country):
        matched_code = ''
        for row in self.rows:
            is_cur = bool(current_country and row.country[1] == current_country)
            row.active_dot.set_visible(is_cur)
            if is_cur:
                matched_code = row.country[0]
        if matched_code:
            self.loc_badge.set_text(matched_code.upper())
            self.loc_badge.show()
        else:
            self.loc_badge.hide()
        for code, btn in self.quick_buttons.items():
            ctx = btn.get_style_context()
            (ctx.add_class if code == matched_code else ctx.remove_class)('vpn-quick-active')

    def received(self, data, rows, error):
        if not self.alive:
            return False
        self.busy = False
        self.acting = False
        self.last_error = data is None
        if data is not None:
            self.data = data
            view = presentation(data)
            self.state_label.set_text(view['status'])
            self.title.set_text(view['title'])
            self.detail.set_text(view['detail'])
            self.detail.set_visible(bool(view['detail']))

            has_meta = bool(view['protocol'] or view['relay'])
            self.proto_chip.set_text(view['protocol'])
            self.proto_chip.set_visible(bool(view['protocol']))
            self.relay_chip.set_text(view['relay'])
            self.relay_chip.set_visible(bool(view['relay']))
            self.meta_row.set_visible(has_meta)
        else:
            self.state_label.set_text('Unavailable')
            self.meta_row.hide()

        if rows is not None:
            self.loaded = True
            self._populate_countries(rows)
            current = presentation(self.data)['country']
            row = next((r for r in self.rows if r.country[1] == current), None)
            if row:
                self.list.select_row(row)

        if self.loaded:
            self._sync_active_country_markers(presentation(self.data)['country'])

        self.error.set_text(error)
        self.error.set_visible(bool(error))
        self.icon.queue_draw()
        self.update_controls()
        if self.pending:
            action, country = self.pending
            self.pending = None
            self.request(action, country)
        return False

    def close(self, *_):
        self.alive = False
        self.pending = None
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
        if self.anim_timer is not None:
            GLib.source_remove(self.anim_timer)
            self.anim_timer = None
