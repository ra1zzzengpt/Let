"""Local clock, timer and stopwatch for the Waybar time popup."""
from datetime import datetime
import math
import subprocess
import threading
import time

import cairo
from gi.repository import Gtk, GLib, Pango
import focus
import palettes
from timekeeper import Timekeeper, duration_text


def draw_dial(cr, width, height, now, colors):
    """Draw a 12-lobed face with each crest aligned to an hour."""
    _, surface, raised, accent, text, muted = colors

    def ink(color, alpha=1):
        rgb = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
        cr.set_source_rgba(*rgb, alpha)

    def dot(x, y, radius):
        cr.arc(x, y, radius, 0, math.tau)
        cr.fill()

    cr.save()
    cr.translate(width / 2, height / 2)
    scale = min(width, height) / 280
    cr.scale(scale, scale)
    for i in range(360):
        angle = math.radians(i)
        radius = 132 + 5 * math.cos(angle * 12)
        cr.line_to(radius * math.cos(angle), radius * math.sin(angle))
    cr.close_path()
    ink(raised)
    cr.fill_preserve()
    ink(accent, .08)
    cr.fill()

    cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(25)
    for tick in range(60):
        angle = math.tau * tick / 60
        x, y = math.sin(angle), -math.cos(angle)
        if tick % 15 == 0:
            value = str(tick // 5 or 12)
            bx, by, w, h, *_ = cr.text_extents(value)
            ink(text)
            cr.move_to(x * 95 - bx - w / 2, y * 95 - by - h / 2)
            cr.show_text(value)
        elif tick % 5 == 0:
            ink(accent)
            dot(x * 95, y * 95, 4)
        ink(muted, .65 if tick % 5 == 0 else .32)
        dot(x * 116, y * 116, 2 if tick % 5 == 0 else 1.15)

    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    minute = now.minute + now.second / 60
    hour = now.hour % 12 + minute / 60
    for turn, length, weight, color in ((hour / 12, 52, 16, text),
                                        (minute / 60, 77, 9, accent)):
        angle = math.tau * turn
        cr.move_to(0, 0)
        cr.line_to(length * math.sin(angle), -length * math.cos(angle))
        ink(color)
        cr.set_line_width(weight)
        cr.stroke()

    # The second hand ends on the minute track without crossing the numerals.
    cr.rotate(math.tau * now.second / 60)
    ink(accent)
    cr.set_line_width(2)
    cr.move_to(0, 18)
    cr.line_to(0, -79)
    cr.stroke()
    dot(0, -116, 6)
    ink(surface)
    dot(0, 0, 6)
    ink(accent)
    dot(0, 0, 3)
    cr.restore()


class ClockPanel:
    def __init__(self, box, status, keeper=None):
        self.keeper = keeper or Timekeeper()
        self.status = status
        box.get_style_context().add_class('clock-panel')
        box.set_size_request(440, -1)
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(160)
        self.stack.set_homogeneous(True)
        # StackSwitcher emits clicked while GTK is still constructing its radio
        # buttons. The global feedback hook can release those floating widgets.
        self.tabs = Gtk.Box(homogeneous=True, spacing=4)
        self.tabs.get_style_context().add_class('clock-tabs')
        box.pack_start(self.tabs, False, False, 0)
        box.pack_start(self.stack, False, False, 0)
        clock = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.dial = Gtk.DrawingArea()
        self.dial.set_size_request(268, 268)
        colors = palettes.PALETTES[palettes.selected()]
        self.dial.connect('draw', lambda area, cr: draw_dial(
            cr, area.get_allocated_width(), area.get_allocated_height(), self.now, colors))
        clock.pack_start(self.dial, True, True, 0)
        summary = Gtk.Box(spacing=14, halign=Gtk.Align.CENTER)
        self.digital = Gtk.Label()
        self.digital.get_style_context().add_class('clock-local-time')
        self.date = Gtk.Label()
        self.date.get_style_context().add_class('clock-date')
        summary.pack_start(self.digital, False, False, 0)
        summary.pack_start(self.date, False, False, 0)
        clock.pack_start(summary, False, False, 4)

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
        self.date.set_text(self.now.strftime('%A, %-d %B'))
        self.dial.queue_draw()
        self.update_focus()
        self.update()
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
