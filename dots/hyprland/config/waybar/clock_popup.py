"""Timer and stopwatch cards sharing the panel's Material styling."""
import subprocess
from gi.repository import Gtk, GLib, Pango
from timekeeper import Timekeeper, duration_text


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
        switcher = Gtk.StackSwitcher(stack=self.stack)
        switcher.set_homogeneous(True)
        switcher.get_style_context().add_class('clock-tabs')
        box.pack_start(switcher, False, False, 0)
        box.pack_start(self.stack, False, False, 0)
        timer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        watch = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.stack.add_titled(timer, 'timer', 'Timer')
        self.stack.add_titled(watch, 'stopwatch', 'Stopwatch')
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
        footer = Gtk.Label(label='Timers notify you even after this panel is closed.', wrap=True)
        footer.get_style_context().add_class('clock-note')
        box.pack_start(footer, False, False, 4)
        self.update()
        self.source = GLib.timeout_add_seconds(1, self.update)
        box.connect('destroy', self.stop)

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
        return True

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
