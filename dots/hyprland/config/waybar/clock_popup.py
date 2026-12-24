"""Local clock, calendar, world times, timer, stopwatch and focus for the Waybar time popup."""
import calendar
from datetime import datetime, timezone, timedelta
import math
import subprocess
import threading
import time
try:
    from zoneinfo import ZoneInfo
except ImportError:
    ZoneInfo = None

import cairo
from gi.repository import Gtk, GLib, Pango
import focus
import palettes
from timekeeper import Timekeeper, duration_text


WORLD_ZONES = (
    ('UTC', 'UTC', 0),
    ('London', 'Europe/London', 0),
    ('New York', 'America/New_York', -5),
    ('Tokyo', 'Asia/Tokyo', 9),
)


def _zone_time(now_utc, tz_name, fallback_offset):
    if ZoneInfo is not None:
        try:
            return now_utc.astimezone(ZoneInfo(tz_name)).strftime('%H:%M')
        except Exception:
            pass
    return (now_utc + timedelta(hours=fallback_offset)).strftime('%H:%M')


def draw_day_progress(cr, w, h, now, colors):
    """Draw Day & Year progress card with crisp markers."""
    _, surface, raised, accent, fg, muted = colors
    ar, ag, ab = (int(accent[i:i + 2], 16) / 255 for i in (1, 3, 5))

    def ink(hex_c, a=1.0):
        cr.set_source_rgba(*(int(hex_c[i:i + 2], 16) / 255 for i in (1, 3, 5)), a)

    def rrect(x, y, rw, rh, rad):
        cr.new_sub_path()
        for cx, cy, a in ((x+rw-rad, y+rad, -math.pi/2), (x+rw-rad, y+rh-rad, 0),
                          (x+rad, y+rh-rad, math.pi/2), (x+rad, y+rad, math.pi)):
            cr.arc(cx, cy, rad, a, a + math.pi/2)
        cr.close_path()

    rrect(0, 0, w, h, 18)
    ink(raised); cr.fill_preserve()
    ink(fg, .06); cr.set_line_width(1); cr.stroke()

    elapsed_s = now.hour * 3600 + now.minute * 60 + now.second
    frac = elapsed_s / 86400.0
    rem_s = max(0, 86400 - elapsed_s)
    rem_h, rem_m = divmod(rem_s // 60, 60)
    iso_week = now.isocalendar().week
    yday = now.timetuple().tm_yday
    ydays = 366 if calendar.isleap(now.year) else 365

    cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(10)
    ink(muted); cr.move_to(14, 20); cr.show_text(f'DAY PROGRESS  ·  W{iso_week:02d}  ·  {yday}/{ydays}')

    pct_txt = f'{frac * 100:.0f}%'
    ext = cr.text_extents(pct_txt)
    ink(accent); cr.move_to(w - 14 - ext.x_advance, 20); cr.show_text(pct_txt)

    # Progress bar track with 6h/12h/18h dividers
    bx, by, bw, bh = 14, 30, w - 28, 10
    rrect(bx, by, bw, bh, 5)
    ink(surface); cr.fill()
    fill_w = max(8, bw * frac)
    rrect(bx, by, fill_w, bh, 5)
    g = cairo.LinearGradient(bx, 0, bx + fill_w, 0)
    g.add_color_stop_rgba(0, ar, ag, ab, .55)
    g.add_color_stop_rgba(1, ar, ag, ab, 1.0)
    cr.set_source(g); cr.fill()

    for q in (0.25, 0.5, 0.75):
        qx = bx + bw * q
        ink(surface, .7); cr.set_line_width(1.2)
        cr.move_to(qx, by); cr.line_to(qx, by + bh); cr.stroke()

    cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(10.5)
    ink(muted); cr.move_to(14, h - 10); cr.show_text(f'{rem_h}h {rem_m:02d}m left today')
    tz_label = now.astimezone().tzname() or ''
    if tz_label:
        ext = cr.text_extents(tz_label)
        ink(muted, .8); cr.move_to(w - 14 - ext.x_advance, h - 10); cr.show_text(tz_label)


def draw_mini_calendar(cr, w, h, now, colors):
    """Draw a compact current-month calendar grid inside the Clock Hub."""
    _, surface, raised, accent, fg, muted = colors

    def ink(hex_c, a=1.0):
        cr.set_source_rgba(*(int(hex_c[i:i + 2], 16) / 255 for i in (1, 3, 5)), a)

    def rrect(x, y, rw, rh, rad):
        cr.new_sub_path()
        for cx, cy, a in ((x+rw-rad, y+rad, -math.pi/2), (x+rw-rad, y+rh-rad, 0),
                          (x+rad, y+rh-rad, math.pi/2), (x+rad, y+rad, math.pi)):
            cr.arc(cx, cy, rad, a, a + math.pi/2)
        cr.close_path()

    rrect(0, 0, w, h, 18)
    ink(raised); cr.fill_preserve()
    ink(fg, .06); cr.set_line_width(1); cr.stroke()

    cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(11.5)
    ink(fg); cr.move_to(14, 22); cr.show_text(now.strftime('%B %Y'))

    cols = ('M', 'T', 'W', 'T', 'F', 'S', 'S')
    pad_x = 14
    col_w = (w - 2 * pad_x) / 7
    cr.set_font_size(9.5)
    for i, ch in enumerate(cols):
        cx = pad_x + (i + 0.5) * col_w
        ext = cr.text_extents(ch)
        ink(accent if i >= 5 else muted, .85)
        cr.move_to(cx - ext.width / 2 - ext.x_bearing, 39)
        cr.show_text(ch)

    weeks = calendar.Calendar().monthdayscalendar(now.year, now.month)
    row_h = (h - 50) / max(5, len(weeks))
    for r, week in enumerate(weeks):
        cy = 50 + r * row_h + row_h / 2
        for c, day in enumerate(week):
            if not day:
                continue
            cx = pad_x + (c + 0.5) * col_w
            is_today = (day == now.day)
            if is_today:
                ink(accent)
                cr.arc(cx, cy - 3.5, min(11, row_h * 0.48), 0, math.tau)
                cr.fill()
            cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL,
                                cairo.FONT_WEIGHT_BOLD if is_today else cairo.FONT_WEIGHT_NORMAL)
            cr.set_font_size(11)
            txt = str(day)
            ext = cr.text_extents(txt)
            ink(surface if is_today else (fg if c < 5 else muted), 1.0 if is_today else 0.92)
            cr.move_to(cx - ext.width / 2 - ext.x_bearing, cy)
            cr.show_text(txt)


def draw_dial(cr, width, height, now, colors):
    """Draw a sculpted 12-lobed Material face with date pill, layered hands and orbiting second orb."""
    _, surface, raised, accent, text, muted = colors

    def ink(color, alpha=1):
        rgb = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
        cr.set_source_rgba(*rgb, alpha)

    def dot(x, y, radius):
        cr.arc(x, y, radius, 0, math.tau)
        cr.fill()

    def pill(x, y, w, h, r):
        cr.new_sub_path()
        for cx, cy, a in ((x+w-r, y+r, -math.pi/2), (x+w-r, y+h-r, 0), (x+r, y+h-r, math.pi/2), (x+r, y+r, math.pi)):
            cr.arc(cx, cy, r, a, a + math.pi/2)
        cr.close_path()

    cr.save()
    cr.translate(width / 2, height / 2)
    scale = min(width, height) / 280
    cr.scale(scale, scale)

    # 12-lobed scalloped dial body with subtle radial highlight & accent rim
    for i in range(361):
        angle = math.radians(i)
        radius = 131 + 5.5 * math.cos(angle * 12)
        cr.line_to(radius * math.cos(angle), radius * math.sin(angle))
    cr.close_path()
    ink(raised)
    cr.fill_preserve()
    grad = cairo.RadialGradient(0, -44, 12, 0, 0, 136)
    ar, ag, ab = (int(accent[i:i + 2], 16) / 255 for i in (1, 3, 5))
    grad.add_color_stop_rgba(0, ar, ag, ab, .15)
    grad.add_color_stop_rgba(1, ar, ag, ab, .03)
    cr.set_source(grad)
    cr.fill_preserve()
    ink(accent, .36)
    cr.set_line_width(2)
    cr.stroke()

    # Subtle inner chapter ring
    ink(accent, .18)
    cr.set_line_width(1.2)
    cr.arc(0, 0, 118, 0, math.tau)
    cr.stroke()

    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(25)
    for tick in range(60):
        angle = math.tau * tick / 60
        x, y = math.sin(angle), -math.cos(angle)
        if tick % 15 == 0:
            value = str(tick // 5 or 12)
            bx, by, w, h, *_ = cr.text_extents(value)
            ink(text)
            cr.move_to(x * 92 - bx - w / 2, y * 92 - by - h / 2)
            cr.show_text(value)
        elif tick % 5 == 0:
            cr.save(); cr.rotate(angle)
            ink(accent, .9)
            cr.set_line_width(4.2)
            cr.move_to(0, -96); cr.line_to(0, -106); cr.stroke()
            cr.restore()
        else:
            ink(muted, .42)
            dot(x * 110, y * 110, 1.3)

    # Compact date pill inside lower dial
    date_txt = now.strftime('%a %d').upper()
    cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(11)
    dw = cr.text_extents(date_txt).x_advance + 16
    ink(surface, .72); pill(-dw / 2, 34, dw, 21, 10.5); cr.fill()
    ink(accent, .32); cr.set_line_width(1); pill(-dw / 2, 34, dw, 21, 10.5); cr.stroke()
    ink(accent)
    ext = cr.text_extents(date_txt)
    cr.move_to(-ext.width / 2 - ext.x_bearing, 48.5)
    cr.show_text(date_txt)

    minute = now.minute + now.second / 60
    hour = now.hour % 12 + minute / 60

    # Sculpted hour hand with subtle inner highlight spine
    cr.save(); cr.rotate(math.tau * hour / 12)
    ink(surface, .45); cr.set_line_width(20); cr.move_to(0, 8); cr.line_to(0, -54); cr.stroke()
    ink(text); cr.set_line_width(16); cr.move_to(0, 8); cr.line_to(0, -54); cr.stroke()
    ink(accent, .6); cr.set_line_width(3.4); cr.move_to(0, -10); cr.line_to(0, -45); cr.stroke()
    cr.restore()

    # Tapered minute hand
    cr.save(); cr.rotate(math.tau * minute / 60)
    ink(surface, .45); cr.set_line_width(13); cr.move_to(0, 10); cr.line_to(0, -80); cr.stroke()
    ink(accent); cr.set_line_width(9); cr.move_to(0, 10); cr.line_to(0, -80); cr.stroke()
    ink(text, .85); cr.set_line_width(2.6); cr.move_to(0, -60); cr.line_to(0, -76); cr.stroke()
    cr.restore()

    # Second hand + glowing orb riding the outer chapter track
    cr.save()
    cr.rotate(math.tau * now.second / 60)
    ink(accent, .9)
    cr.set_line_width(2.2)
    cr.move_to(0, 20)
    cr.line_to(0, -88)
    cr.stroke()
    ink(accent, .28); dot(0, -110, 9)
    ink(accent); dot(0, -110, 5.2)
    ink(text); dot(0, -110, 2.0)
    cr.restore()

    ink(surface); dot(0, 0, 8)
    ink(accent); dot(0, 0, 5)
    ink(text); dot(0, 0, 2)
    cr.restore()


class ClockPanel:
    def __init__(self, box, status, keeper=None):
        self.keeper = keeper or Timekeeper()
        self.status = status
        self.colors = palettes.PALETTES[palettes.selected()]
        self.now = None
        box.get_style_context().add_class('clock-panel')
        box.set_size_request(648, -1)
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(160)
        self.stack.set_homogeneous(False)
        # StackSwitcher emits clicked while GTK is still constructing its radio
        # buttons. The global feedback hook can release those floating widgets.
        self.tabs = Gtk.Box(homogeneous=True, spacing=4)
        self.tabs.get_style_context().add_class('clock-tabs')
        box.pack_start(self.tabs, False, False, 0)
        box.pack_start(self.stack, False, False, 0)

        # Spacious two-column Clock Hub: sculpted analog dial + digital on left,
        # day progress + mini month calendar + world clocks + active strip on right.
        clock = Gtk.Box(spacing=16)
        clock_left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        clock_left.set_valign(Gtk.Align.CENTER)
        self.dial = Gtk.DrawingArea()
        self.dial.set_size_request(264, 264)
        self.dial.connect('draw', lambda area, cr: draw_dial(
            cr, area.get_allocated_width(), area.get_allocated_height(), self.now, self.colors))
        clock_left.pack_start(self.dial, False, False, 0)

        time_row = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER)
        self.digital = Gtk.Label()
        self.digital.get_style_context().add_class('clock-local-time')
        self.seconds_lbl = Gtk.Label()
        self.seconds_lbl.get_style_context().add_class('clock-seconds')
        self.seconds_lbl.set_valign(Gtk.Align.END)
        self.seconds_lbl.set_margin_bottom(5)
        time_row.pack_start(self.digital, False, False, 0)
        time_row.pack_start(self.seconds_lbl, False, False, 0)
        clock_left.pack_start(time_row, False, False, 0)

        self.date = Gtk.Label()
        self.date.set_halign(Gtk.Align.CENTER)
        self.date.get_style_context().add_class('clock-date')
        clock_left.pack_start(self.date, False, False, 2)
        clock.pack_start(clock_left, False, False, 0)

        clock_right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.day_progress = Gtk.DrawingArea()
        self.day_progress.set_size_request(336, 62)
        self.day_progress.connect('draw', lambda area, cr: draw_day_progress(
            cr, area.get_allocated_width(), area.get_allocated_height(), self.now, self.colors))
        clock_right.pack_start(self.day_progress, False, False, 0)

        self.mini_cal = Gtk.DrawingArea()
        self.mini_cal.set_size_request(336, 174)
        self.mini_cal.connect('draw', lambda area, cr: draw_mini_calendar(
            cr, area.get_allocated_width(), area.get_allocated_height(), self.now, self.colors))
        clock_right.pack_start(self.mini_cal, False, False, 0)

        # World Clocks strip (4 compact tiles)
        world_row = Gtk.Box(spacing=8, homogeneous=True)
        self.world_labels = []
        for city, tz_name, offset in WORLD_ZONES:
            tile = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            tile.get_style_context().add_class('clock-world-tile')
            c_lbl = Gtk.Label(label=city)
            c_lbl.get_style_context().add_class('clock-caption')
            t_lbl = Gtk.Label(label='--:--')
            t_lbl.get_style_context().add_class('clock-world-time')
            tile.pack_start(c_lbl, False, False, 0)
            tile.pack_start(t_lbl, False, False, 0)
            world_row.pack_start(tile, True, True, 0)
            self.world_labels.append((t_lbl, tz_name, offset))
        clock_right.pack_start(world_row, False, False, 0)

        # Live summary strip for any active timer / stopwatch / focus session
        self.active_summary = Gtk.Button()
        self.active_summary.get_style_context().add_class('clock-active-pill')
        self.active_summary.connect('clicked', lambda *_: self.stack.set_visible_child_name(self._active_target))
        self._active_target = 'focus'
        clock_right.pack_start(self.active_summary, False, False, 0)

        clock.pack_start(clock_right, True, True, 0)

        timer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        watch = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        pomodoro = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for name, page in (('clock', clock), ('timer', timer), ('stopwatch', watch), ('focus', pomodoro)):
            self.stack.add_named(page, name)
            button = Gtk.Button(label=name.title())
            button.connect('clicked', lambda _, key=name: self.stack.set_visible_child_name(key))
            self.tabs.pack_start(button, True, True, 0)
        self.stack.connect('notify::visible-child', self.sync_tabs)
        self.countdown, self.timer_caption = self.hero(timer, 'READY TO START')
        self.elapsed, self.watch_caption = self.hero(watch, 'READY TO START')

        self.presets = Gtk.Box(spacing=8, homogeneous=True)
        for value in (5, 15, 25, 45):
            button = Gtk.Button(label=f'{value} min')
            button.get_style_context().add_class('clock-preset')
            button.connect('clicked', lambda _, value=value: self.set_duration(value))
            self.presets.pack_start(button, True, True, 0)
        timer.pack_start(self.presets, False, False, 0)
        self.inputs = Gtk.Box(spacing=12, homogeneous=True)
        self.minutes = self.duration_field(self.inputs, 'Minutes', 1439, 5)
        self.seconds = self.duration_field(self.inputs, 'Seconds', 59, 0)
        self.minutes.connect('value-changed', lambda *_: self.update())
        self.seconds.connect('value-changed', lambda *_: self.update())
        timer.pack_start(self.inputs, False, False, 0)
        note = Gtk.Label(label='Timers notify you even after this panel is closed.', wrap=True)
        note.get_style_context().add_class('clock-note')
        timer.pack_end(note, False, False, 0)
        self.start, self.cancel = self.controls(timer, 'Start timer', 'Reset')
        self.start.connect('clicked', lambda _: self.action(lambda: self.keeper.start_timer(self.duration())))
        self.cancel.connect('clicked', lambda _: self.action(self.keeper.cancel_timer))

        note = Gtk.Label(label='Keep your pace.\nThe stopwatch continues when you close this panel.', wrap=True, justify=Gtk.Justification.CENTER)
        note.get_style_context().add_class('clock-note')
        note.set_max_width_chars(40)
        watch.pack_start(note, True, True, 0)
        self.toggle, self.reset = self.controls(watch, 'Start', 'Reset')
        self.toggle.connect('clicked', lambda _: self.action(self.keeper.toggle_stopwatch))
        self.reset.connect('clicked', lambda _: self.action(self.keeper.reset_stopwatch))
        self.focus_minutes = 25
        self.focus_busy = False
        self.focus_digits, self.focus_caption = self.hero(pomodoro, 'FOCUS')
        self.focus_progress = Gtk.ProgressBar()
        self.focus_digits.get_parent().pack_start(self.focus_progress, False, False, 0)
        self.focus_presets = Gtk.Box(spacing=8, homogeneous=True)
        for minutes, rest in focus.PRESETS.items():
            button = Gtk.Button(label=f'{minutes} / {rest} min')
            button.get_style_context().add_class('clock-preset')
            button.connect('clicked', lambda _, value=minutes: self.select_focus(value))
            self.focus_presets.pack_start(button, True, True, 0)
        pomodoro.pack_start(self.focus_presets, False, False, 0)
        self.focus_note = Gtk.Label()
        self.focus_note.get_style_context().add_class('clock-note')
        pomodoro.pack_start(self.focus_note, False, False, 0)
        self.focus_stats = Gtk.Label()
        self.focus_stats.get_style_context().add_class('clock-caption')
        pomodoro.pack_start(self.focus_stats, False, False, 0)
        self.focus_start, self.focus_stop = self.controls(pomodoro, 'Start focus', 'End session')
        self.focus_start.connect('clicked', lambda _: self.focus_action(True))
        self.focus_stop.connect('clicked', lambda _: self.focus_action(False))
        self.tick()
        if self.focus_session:
            self.stack.show_all()
            self.stack.set_visible_child_name('focus')
        box.connect('destroy', self.stop)

    def select_focus(self, minutes):
        self.focus_minutes = minutes
        self.update_focus()

    def focus_action(self, start):
        if self.focus_busy or (not start and not self.focus_session):
            return
        self.focus_busy = True
        session, minutes = self.focus_session, self.focus_minutes
        self.update_focus()

        def done(message):
            if self.source:
                self.status.set_text(message)
                self.focus_busy = False
                self.update_focus()
            return GLib.SOURCE_REMOVE

        def worker():
            try:
                if start:
                    focus.start(minutes)
                else:
                    focus.finish(session['unit'], cancel=True)
                message = ''
            except focus.ERRORS:
                message = 'Could not change Focus. Check Mako and user systemd.'
            GLib.idle_add(done, message)

        threading.Thread(target=worker).start()

    def update_focus(self):
        data = focus.state()
        self.focus_session = session = data['session']
        if session:
            self.focus_minutes = session['minutes']
        resting = session and session['phase'] == 'break'
        minutes = self.focus_minutes
        rest = focus.PRESETS[minutes]
        total = (rest if resting else minutes) * 60
        remaining = max(0, math.ceil(session['deadline'] - time.time())) if session else total
        self.focus_digits.set_text(duration_text(remaining)[3:])
        self.focus_caption.set_text('BREAK' if resting else 'FOCUSING' if session else 'FOCUS')
        self.focus_progress.set_fraction(max(0, 1 - remaining / total))
        self.focus_note.set_text('Focus silence is off. Take a moment away from the screen.' if resting else
                                 f'{minutes} min with notifications silenced, then a {rest} min break.')
        self.focus_stats.set_text(f"Today  ·  {data['count']} completed  ·  {data['minutes']} min focused")
        for value, button in zip(focus.PRESETS, self.focus_presets.get_children()):
            style = button.get_style_context()
            (style.add_class if value == minutes else style.remove_class)('primary')
        self.focus_presets.set_sensitive(not session and not self.focus_busy)
        self.focus_start.set_sensitive(not session and not self.focus_busy)
        self.focus_stop.set_label('Skip break' if resting else 'End session')
        self.focus_stop.set_sensitive(bool(session) and not self.focus_busy)

    def sync_tabs(self, stack, *_):
        current = stack.get_visible_child()
        for button, page in zip(self.tabs.get_children(), stack.get_children()):
            if page == current:
                button.set_state_flags(Gtk.StateFlags.CHECKED, False)
            else:
                button.unset_state_flags(Gtk.StateFlags.CHECKED)

    def hero(self, parent, caption):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        card.get_style_context().add_class('clock-hero')
        label = Gtk.Label(label=caption)
        label.get_style_context().add_class('clock-caption')
        card.pack_start(label, False, False, 0)
        digits = Gtk.Label(label='00:00:00')
        digits.get_style_context().add_class('clock-digits')
        attributes = Pango.AttrList()
        attributes.insert(Pango.attr_font_features_new('tnum'))
        digits.set_attributes(attributes)
        card.pack_start(digits, False, False, 0)
        parent.pack_start(card, False, False, 0)
        return digits, label

    def duration_field(self, parent, title, maximum, initial):
        field = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        label = Gtk.Label(label=title, xalign=0)
        label.get_style_context().add_class('clock-caption')
        field.pack_start(label, False, False, 0)
        spin = Gtk.SpinButton.new_with_range(0, maximum, 1)
        spin.set_numeric(True)
        spin.set_update_policy(Gtk.SpinButtonUpdatePolicy.IF_VALID)
        spin.set_width_chars(3)
        spin.set_alignment(0.5)
        spin.set_value(initial)
        field.pack_start(spin, False, False, 0)
        parent.pack_start(field, True, True, 0)
        return spin

    def controls(self, parent, primary, secondary):
        controls = Gtk.Box(spacing=10, homogeneous=True)
        first, second = Gtk.Button(label=primary), Gtk.Button(label=secondary)
        first.get_style_context().add_class('primary')
        controls.pack_start(first, True, True, 0)
        controls.pack_start(second, True, True, 0)
        parent.pack_end(controls, False, False, 0)
        return first, second

    def duration(self):
        return self.minutes.get_value_as_int() * 60 + self.seconds.get_value_as_int()

    def set_duration(self, minutes):
        self.minutes.set_value(minutes)
        self.seconds.set_value(0)

    def tick(self):
        self.now = datetime.now()
        self.digital.set_text(self.now.strftime('%H:%M'))
        self.seconds_lbl.set_text(self.now.strftime(':%S'))
        self.date.set_text(self.now.strftime('%A, %-d %B'))
        self.dial.queue_draw()
        self.day_progress.queue_draw()
        self.mini_cal.queue_draw()
        now_utc = self.now.astimezone(timezone.utc)
        for lbl, tz_name, offset in self.world_labels:
            lbl.set_text(_zone_time(now_utc, tz_name, offset))
        self.update_focus()
        self.update()
        # Update quick status chip on Clock tab
        parts = []
        target = 'focus'
        if getattr(self, 'focus_session', None):
            parts.append(f"Focus {self.focus_digits.get_text()}")
            target = 'focus'
        if self.keeper.remaining():
            parts.append(f"Timer {duration_text(self.keeper.remaining())}")
            target = 'timer'
        if self.keeper.data['stopwatch']['started'] is not None:
            parts.append(f"Stopwatch {duration_text(self.keeper.elapsed())}")
            target = 'stopwatch'
        self._active_target = target
        self.active_summary.set_label('  ·  '.join(parts) if parts else 'Start a Focus session or Timer →')
        # Align the next frame to wall time, including after suspend/resume.
        self.source = GLib.timeout_add(1000 - self.now.microsecond // 1000, self.tick)
        return GLib.SOURCE_REMOVE

    def update(self):
        remaining = self.keeper.remaining()
        timer = self.keeper.data['timer']
        self.countdown.set_text(duration_text(remaining if timer else self.duration()))
        self.timer_caption.set_text('TIME REMAINING' if remaining else 'FINISHED' if timer else 'READY TO START')
        self.start.set_sensitive(not remaining and self.duration() > 0)
        self.inputs.set_sensitive(not remaining)
        self.presets.set_sensitive(not remaining)
        self.cancel.set_sensitive(timer is not None)
        elapsed = self.keeper.elapsed()
        running = self.keeper.data['stopwatch']['started'] is not None
        self.elapsed.set_text(duration_text(elapsed))
        self.watch_caption.set_text('RUNNING' if running else 'PAUSED' if elapsed else 'READY TO START')
        self.toggle.set_label('Pause' if running else 'Resume' if elapsed else 'Start')
        self.reset.set_sensitive(running or elapsed > 0)

    def action(self, callback):
        try:
            callback()
            self.status.set_text('')
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
            self.status.set_text(str(error))
        self.update()

    def stop(self, *_):
        if self.source:
            GLib.source_remove(self.source)
            self.source = None
