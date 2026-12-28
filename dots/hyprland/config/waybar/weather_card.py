"""Day forecast, daylight arc and a paged hourly strip for Waybar."""
import datetime as dt
import math
from pathlib import Path
import sys
import threading

import cairo
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GLib, Gtk, Pango
import palettes
import weather
import typing_sound

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'hypr/material'))
from widgets import color, rounded, weather_condition, weather_icon


def _rgb(value):
    return tuple(int(value[i:i + 2], 16) / 255 for i in (1, 3, 5))


def _deg(value):
    return '—' if value is None else f'{round(value)}°'


def _hhmm(stamp):
    try:
        return dt.datetime.fromisoformat(stamp).strftime('%H:%M')
    except (ValueError, TypeError):
        return '—'


def _daylight(now, rise, setting):
    try:
        current, start, end = map(dt.datetime.fromisoformat, (now, rise, setting))
        if start <= current <= end and end > start:
            return (current - start) / (end - start)
    except (ValueError, TypeError):
        pass
    return None


def _day_label(day, index, short=False):
    try:
        date = dt.date.fromisoformat(day.get('date'))
    except (ValueError, TypeError):
        return 'Today' if not index else f'Day {index + 1}'
    if short:
        return 'Today' if not index else date.strftime('%a')
    prefix = ('Today', 'Tomorrow')[index] if index < 2 else date.strftime('%A')
    return f'{prefix} · {date.strftime("%-d %b")}'


def _days(data):
    # An incomplete daily response must not put tomorrow's high beside today's reading.
    days = list(data.get('daily') or [])
    date = (data.get('time') or '')[:10]
    if data and (not days or (date and days[0].get('date') != date)):
        days.insert(0, dict(date=date, slots=data.get('hourly', []), code=data.get('code')))
    return days[:7]


def _text(cr, value, x, y, size, shade, *, bold=False, align=.5, alpha=1):
    cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL,
                        cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(size)
    color(cr, shade, alpha)
    cr.move_to(x - cr.text_extents(value).x_advance * align, y)
    cr.show_text(value)


def _icon(cr, x, y, size, code, day, colors):
    kind, _ = weather_condition(code, day)
    cr.save()
    cr.translate(x, y + (size * .09 if kind in ('cloud', 'partly') else 0))
    cr.scale(size / 100, size / 100)
    weather_icon(cr, 0, 0, kind, day, colors[3], colors[4])
    cr.restore()


HOURS = 6


def _forecast_code(day):
    # Use the same full-day forecast in the hero and the week selector, including code 0.
    return day.get('code') if day.get('code') is not None else day.get('dominant_code')


def _summary(cr, w, data, day, today, colors):
    _, surface, _, accent, fg, muted = colors
    high, low = day.get('high'), day.get('low')
    code = _forecast_code(day)
    if today:
        high = high if high is not None else data.get('high')
        low = low if low is not None else data.get('low')
        if code is None:
            code = data.get('code')
    rise = day.get('sunrise') or (data.get('sunrise') if today else None)
    setting = day.get('sunset') or (data.get('sunset') if today else None)
    progress = _daylight(data.get('time'), rise, setting) if today else None
    cx, cy, rx, ry = w / 2, 115, w * .355, 97
    glow = cairo.RadialGradient(cx, 85, 10, cx, 85, 195)
    glow.add_color_stop_rgba(0, *_rgb(accent), .33)
    glow.add_color_stop_rgba(1, *_rgb(accent), 0)
    cr.set_source(glow)
    cr.paint()
    # A shallow solar path leaves the middle free for the selected day's condition.
    for fraction, opacity in ((1, .19), (progress, .96)):
        if fraction is None:
            continue
        cr.save()
        cr.translate(cx, cy)
        cr.scale(rx, ry)
        # Cairo keeps the outgoing hour label's pen position across save/restore and groups.
        cr.new_sub_path()
        cr.arc(0, 0, 1, math.pi, math.pi * (1 + fraction))
        cr.restore()
        color(cr, accent, opacity)
        cr.set_line_width(3)
        cr.stroke()
    for i in range(25):
        a = i * math.pi / 24
        color(cr, accent, .7 if i % 4 == 0 else .34)
        cr.arc(cx - (rx - 10) * math.cos(a), cy - (ry - 9) * math.sin(a),
               2 if i % 4 == 0 else 1, 0, math.tau)
        cr.fill()
    if progress is not None:
        a = math.pi * progress
        px, py = cx - rx * math.cos(a), cy - ry * math.sin(a)
        for radius, shade, opacity in ((14, accent, .21), (9, surface, 1), (6, accent, 1), (3, fg, 1)):
            color(cr, shade, opacity)
            cr.arc(px, py, radius, 0, math.tau)
            cr.fill()
    for side, stamp, label in ((-1, rise, 'Sunrise'), (1, setting, 'Sunset')):
        x = cx + side * rx
        _text(cr, label, x, 143, 12, muted)
        _text(cr, _hhmm(stamp), x, 164, 17, fg, bold=True)
    kind, desc = weather_condition(code)
    _icon(cr, cx, 89, 106 if kind == 'storm' else 132, code, True, colors)
    value = data.get('temperature') if today else high
    _text(cr, _deg(value), cx, 207, 59, fg, bold=True)
    _text(cr, desc, cx, 232, 17, accent, bold=True)
    _text(cr, 'Now' if today else 'High', cx - 96, 201, 13, muted, align=1)
    limits = f'↑ {_deg(high)}   ↓ {_deg(low)}' if today else f'↓ {_deg(low)}'
    _text(cr, limits, cx + 96, 201, 13, muted, align=0)


def _slots(data, day, today):
    slots = day.get('slots') or (data.get('hourly') if today else []) or []
    date = day.get('date')
    return [s for s in slots if not date or (s.get('time') or '')[:10] == date]


def _current_hour(slots, now):
    return next((i for i, s in enumerate(slots) if now and (s.get('time') or '')[:13] == now[:13]), -1)


def _hours(cr, w, slots, start, now, colors, shift):
    _, surface, raised, accent, fg, muted = colors
    if not slots:
        _text(cr, 'Hourly forecast unavailable', w / 2, 303, 14, muted)
        return
    step = (w - 94) / HOURS
    active = _current_hour(slots, now)
    visible = slots[start:start + HOURS]
    cr.save()
    cr.rectangle(42, 238, w - 84, 125)
    cr.clip()
    for i, slot in enumerate(visible):
        x = w / 2 + (i - (len(visible) - 1) / 2) * step + shift
        arc = x * 2 / w - 1
        current = i + start == active
        cr.save()
        cr.translate(x, 306 - 15 * arc ** 2)
        cr.rotate(-arc * .10)
        rounded(cr, -(step - 8) / 2, -54, step - 8, 108, 24)
        color(cr, accent if current else surface, .26 if current else .84)
        cr.fill_preserve()
        color(cr, accent if current else fg, .84 if current else .09)
        cr.set_line_width(1.5 if current else 1)
        cr.stroke()
        _text(cr, _hhmm(slot.get('time')), 0, -34, 12, accent if current else muted, bold=True)
        _icon(cr, 0, -12, 31, slot.get('code'), slot.get('day', True), colors)
        _text(cr, _deg(slot.get('temperature')), 0, 24, 19, fg, bold=True)
        rain = slot.get('rain')
        _text(cr, f'{rain:.0f}%' if rain is not None else '—', 0, 42, 11, accent, bold=True)
        cr.restore()
    cr.restore()


def _metrics(cr, w, data, day, today, colors):
    _, surface, raised, accent, fg, muted = colors
    wind = data.get('wind') if today else day.get('wind_max')
    humidity = data.get('humidity') if today else day.get('humidity_avg')
    feels = data.get('apparent') if today else day.get('apparent_high')
    rain = day.get('rain')
    items = [('Wind' if today else 'Peak wind', f'{wind:.1f} m/s' if wind is not None else '—'),
             ('Humidity' if today else 'Avg humidity', f'{humidity:.0f}%' if humidity is not None else '—'),
             ('Rain chance', f'{rain:.0f}%' if rain is not None else '—'),
             ('Feels like' if today else 'Feels high', _deg(feels))]
    for i, (name, value) in enumerate(items):
        cell = (w - 24) / 4
        x = i * (cell + 8)
        rounded(cr, x, 0, cell, 61, 18)
        color(cr, raised)
        cr.fill()
        _text(cr, value, x + cell / 2, 26, 17, accent, bold=True)
        _text(cr, name, x + cell / 2, 46, 12, muted)
    details = []
    if today and data.get('pressure') is not None:
        details.append(f'{data["pressure"]:.0f} hPa')
    if today and data.get('cloud_cover') is not None:
        details.append(f'Clouds {data["cloud_cover"]:.0f}%')
    if day.get('uv_max') is not None:
        details.append(f'UV {day["uv_max"]:.1f}')
    _text(cr, '   ·   '.join(details), 6, 82, 11.5, muted, align=0)
    _text(cr, 'Open-Meteo', w - 6, 82, 11.5, muted, align=1)


def _day_cell(area, cr, day, index, bounds, colors):
    w = area.get_allocated_width()
    _, _, _, accent, fg, muted = colors
    low, high = day.get('low'), day.get('high')
    _text(cr, _day_label(day, index, short=True), w / 2, 15, 12, fg, bold=True)
    _icon(cr, w / 2, 34, 24, _forecast_code(day), True, colors)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_width(4)
    color(cr, muted, .22)
    cr.move_to(6, 53)
    cr.line_to(w - 6, 53)
    cr.stroke()
    if low is not None and high is not None:
        minimum, maximum = bounds
        scale = (w - 12) / max(1, maximum - minimum)
        color(cr, accent)
        cr.move_to(6 + (low - minimum) * scale, 53)
        cr.line_to(6 + (high - minimum) * scale, 53)
        cr.stroke()
    _text(cr, _deg(high), w / 2 - 2, 74, 11, fg, bold=True, align=1)
    _text(cr, _deg(low), w / 2 + 2, 74, 11, muted, align=0)
    return False


class WeatherCard:
    def __init__(self, box, window, header):
        self.colors = palettes.PALETTES[palettes.selected()]
        self.window = window
        self.data = {}
        self.days = []
        self.buttons = []
        self.day = 0
        self.previous = None
        self.progress = 1
        self.tick_id = None
        self.offline = False
        self.alive = True
        box.set_spacing(12)
        header.pack_start(Gtk.Image.new_from_icon_name('mark-location-symbolic', Gtk.IconSize.BUTTON), False, False, 4)
        self.city = Gtk.Label(label='Weather', xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=16)
        self.city.get_style_context().add_class('popup-heading')
        header.pack_start(self.city, True, True, 0)
        self.date = Gtk.Label()
        self.date.set_size_request(152, -1)
        self.date.get_style_context().add_class('weather-date')
        self.back = self.arrow('previous', -1)
        self.forward = self.arrow('next', 1)
        for child in (self.back, self.date, self.forward):
            header.pack_start(child, False, False, 0)
        self.stage = Gtk.DrawingArea()
        self.stage.set_size_request(560, 374)
        self.stage.connect('draw', self.draw)
        self.stage.set_tooltip_text('Local time · Temperature · Chance of precipitation')
        self.hours = []
        self.starts = []
        overlay = Gtk.Overlay()
        overlay.add(self.stage)
        self.hour_buttons = []
        for name, direction in (('previous', -1), ('next', 1)):
            button = Gtk.Button.new_from_icon_name('go-' + name + '-symbolic', Gtk.IconSize.BUTTON)
            button.set_tooltip_text('Earlier hours' if direction < 0 else 'Later hours')
            button.get_style_context().add_class('weather-nav-btn')
            button.set_halign(Gtk.Align.START if direction < 0 else Gtk.Align.END)
            button.set_valign(Gtk.Align.END)
            button.set_margin_bottom(56)
            button.set_margin_start(6)
            button.set_margin_end(6)
            button.set_no_show_all(True)
            button.connect('clicked', lambda _, d=direction: self.page_hours(d))
            overlay.add_overlay(button)
            self.hour_buttons.append(button)
        box.pack_start(overlay, False, False, 0)
        self.week = Gtk.Box(spacing=6, homogeneous=True)
        self.week.get_style_context().add_class('weather-week')
        box.pack_start(self.week, False, False, 0)
        self.details = Gtk.DrawingArea()
        self.details.set_size_request(-1, 86)
        self.details.set_no_show_all(True)
        self.details.connect('draw', self.draw_details)
        box.pack_start(self.details, False, False, 0)
        self.key_handler = window.connect('key-press-event', self.key)
        box.connect('destroy', self.stop)
        threading.Thread(target=self.fetch, daemon=True).start()

    def arrow(self, icon, direction):
        button = Gtk.Button.new_from_icon_name('go-' + icon + '-symbolic', Gtk.IconSize.BUTTON)
        button.set_valign(Gtk.Align.CENTER)
        button.set_tooltip_text('Previous day (←)' if direction < 0 else 'Next day (→)')
        button.get_style_context().add_class('weather-nav-btn')
        button.connect('clicked', lambda _: self.select(self.day + direction))
        button.set_sensitive(False)
        return button

    def fetch(self):
        try:
            data = weather.weather(details=True)
        except weather.ERRORS:
            data = {}
        GLib.idle_add(self.received, data)

    def received(self, data):
        if not self.alive:
            return
        self.offline = not data
        self.data = data
        self.days = _days(data)
        self.city.set_text(data.get('city') or 'Weather')
        self.city.set_tooltip_text(self.city.get_text())
        values = [day[key] for day in self.days for key in ('low', 'high') if day.get(key) is not None]
        bounds = min(values, default=0), max(values, default=1)
        for index, day in enumerate(self.days):
            slots = _slots(data, day, index == 0)
            self.hours.append(slots)
            start = _current_hour(slots, data.get('time')) if index == 0 else 0
            self.starts.append(max(0, min(start, len(slots) - HOURS)))
            button = Gtk.Button()
            description = f'{_day_label(day, index)} · High {_deg(day.get("high"))} · Low {_deg(day.get("low"))}'
            button.set_tooltip_text(description)
            button.get_accessible().set_name(description)
            cell = Gtk.DrawingArea()
            cell.set_size_request(-1, 80)
            cell.connect('draw', _day_cell, day, index, bounds, self.colors)
            button.add(cell)
            button.connect('clicked', lambda _, i=index: self.select(i))
            self.week.pack_start(button, True, True, 0)
            self.buttons.append(button)
        self.week.show_all()
        self.week.set_visible(len(self.days) > 1)
        self.details.set_visible(bool(data))
        self.sync_nav()
        self.stage.queue_draw()

    def key(self, _, event):
        if event.keyval not in (Gdk.KEY_Left, Gdk.KEY_Right):
            return False
        self.select(self.day + (1 if event.keyval == Gdk.KEY_Right else -1))
        return True

    def page_hours(self, direction):
        limit = len(self.hours[self.day]) - HOURS
        self.starts[self.day] = max(0, min(limit, self.starts[self.day] + direction * HOURS))
        self.sync_nav()
        self.stage.queue_draw()

    def sync_nav(self):
        self.back.set_sensitive(self.day > 0)
        self.forward.set_sensitive(self.day + 1 < len(self.days))
        if self.days:
            self.date.set_text(_day_label(self.days[self.day], self.day))
            count, start = len(self.hours[self.day]), self.starts[self.day]
            for i, button in enumerate(self.hour_buttons):
                button.set_visible(count > HOURS)
                button.set_sensitive(start + HOURS < count if i else start > 0)
        for index, button in enumerate(self.buttons):
            if index == self.day:
                button.set_state_flags(Gtk.StateFlags.CHECKED, False)
            else:
                button.unset_state_flags(Gtk.StateFlags.CHECKED)

    def select(self, index):
        if not 0 <= index < len(self.days) or index == self.day:
            return
        if self.tick_id is not None:
            self.stage.remove_tick_callback(self.tick_id)
            self.tick_id = None
        self.previous, self.day = self.day, index
        self.sync_nav()
        self.details.queue_draw()
        if (self.stage.get_mapped() and self.stage.get_settings().get_property('gtk-enable-animations')
                and typing_sound._settings().get('animations', True)):
            self.start = GLib.get_monotonic_time()
            self.progress = 0
            self.tick_id = self.stage.add_tick_callback(self.tick)
        else:
            self.previous = None
            self.progress = 1
        self.stage.queue_draw()

    def tick(self, area, clock):
        t = min(1, max(0, (clock.get_frame_time() - self.start) / 360_000))
        self.progress = 1 - (1 - t) ** 3
        area.queue_draw()
        if t >= 1:
            self.previous = self.tick_id = None
            return False
        return True

    def draw(self, area, cr):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        _, surface, raised, accent, fg, muted = self.colors
        cr.save()
        rounded(cr, 0, 0, w, h, 26)
        cr.clip()
        gradient = cairo.LinearGradient(0, 0, w, h)
        gradient.add_color_stop_rgba(0, *_rgb(raised), 1)
        gradient.add_color_stop_rgba(.75, *_rgb(accent), .07)
        gradient.add_color_stop_rgba(1, *_rgb(raised), .94)
        cr.set_source(gradient)
        cr.paint()
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        if self.days:
            p = self.progress
            direction = 1 if self.previous is None or self.day > self.previous else -1
            for idx, offset in ((self.previous, -p), (self.day, 1 - p)):
                if idx is None or abs(offset) >= 1:
                    continue
                if p < 1:
                    cr.push_group()
                _summary(cr, w, self.data, self.days[idx], idx == 0, self.colors)
                if p < 1:
                    cr.pop_group_to_source()
                    cr.paint_with_alpha(1 - abs(offset))
                _hours(cr, w, self.hours[idx], self.starts[idx], self.data.get('time') if not idx else None,
                       self.colors, direction * offset * w)
        else:
            _icon(cr, w / 2, 106, 92, 3 if self.offline else 2, True, self.colors)
            _text(cr, 'Weather unavailable' if self.offline else 'Loading forecast…', w / 2, 190, 20, fg, bold=True)
            if self.offline:
                _text(cr, 'Check your connection and weather location.', w / 2, 219, 13, muted)
        cr.restore()
        return False

    def draw_details(self, area, cr):
        if self.days:
            _metrics(cr, area.get_allocated_width(), self.data, self.days[self.day], self.day == 0, self.colors)
        return False

    def stop(self, *_):
        self.alive = False
        if self.tick_id is not None:
            self.stage.remove_tick_callback(self.tick_id)
        if self.window.handler_is_connected(self.key_handler):
            self.window.disconnect(self.key_handler)


def add_weather(box, window, header):
    WeatherCard(box, window, header)
