"""App activity history. No work outside the lifetime of the open panel."""
import datetime as dt
import sqlite3
import threading

from gi.repository import Gdk, GLib, Gtk
import app_activity as activity
import palettes
from dashboard_ui import styled, pack, label, button, short, color, stat


class ActivityPanel:
    def __init__(self, box, status):
        self.day = dt.date.today()
        self.period = 'day'
        self.data = self.timer = None
        self.closed = self.busy = False
        self.status = status
        self.confirming = False
        self.colors = palettes.PALETTES[palettes.selected()]
        box.set_size_request(464, -1)
        box.connect('destroy', self.close)
        styled(box, 'dashboard')
        tabs = pack(box, styled(Gtk.Box(homogeneous=True, spacing=4), 'clock-tabs'))
        self.tabs = {key: button(tabs, key.title(), lambda k=key: self.select(k, self.day))
                     for key in ('day','week','month')}
        nav = pack(box, Gtk.Box(spacing=6))
        button(nav, '‹', lambda: self.move(-1))
        self.title = label(nav, '', 'dash-heading', True, .5)
        self.next = button(nav, '›', lambda: self.move(1))
        button(nav, 'Today', lambda: self.select('day', dt.date.today()))
        self.stats = pack(box, Gtk.Box(homogeneous=True, spacing=6))
        self.chart = pack(box, Gtk.DrawingArea())
        self.chart.set_size_request(-1, 109)
        self.chart.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.chart.connect('draw', self.draw)
        self.chart.connect('button-press-event', self.choose_day)
        self.chart.set_has_tooltip(True)
        self.chart.connect('query-tooltip', self.tooltip)
        label(box, 'Applications', 'dash-heading')
        scroll = pack(box, Gtk.ScrolledWindow())
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_size_request(-1, 155)
        self.rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        scroll.add(self.rows)
        self.controls = pack(box, Gtk.Box(spacing=6))
        self.switch = button(self.controls, 'Start tracking', self.toggle)
        self.clear = button(self.controls, 'Clear history', self.erase)
        self.cancel = button(self.controls, 'Cancel', self.cancel_erase)
        self.cancel.set_no_show_all(True)
        styled(status, 'dash-sub')
        self.select('day', self.day)

    def close(self, *_):
        self.closed = True
        if self.timer:
            GLib.source_remove(self.timer)

    def move(self, delta):
        start, end = activity.bounds(self.day, self.period)
        self.select(self.period, start-activity.DAY if delta < 0 else end)

    def select(self, period, day):
        if self.busy:
            return
        self.period, self.day = period, min(day, dt.date.today())
        self.cancel_erase()
        self.load()

    def toggle(self):
        self.cancel_erase()
        self.load('pause' if self.data and self.data['enabled'] else 'start')

    def cancel_erase(self):
        self.confirming = False
        self.clear.set_label('Clear history')
        self.cancel.hide()

    def erase(self):
        if self.confirming:
            self.cancel_erase()
            self.load('clear')
        else:
            self.clear.set_label('Delete all days?')
            self.confirming = True
            self.cancel.show()

    def load(self, action=None):
        if self.closed or self.busy:
            return False
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
        self.busy = True
        self.controls.set_sensitive(False)
        def read():
            try:
                if action:
                    activity.configure(action)
                data = activity.summary(self.day, self.period)
            except (OSError, sqlite3.Error):
                data = None
            GLib.idle_add(self.render, data)
        threading.Thread(target=read, daemon=True).start()
        return False

    def refresh(self):
        self.timer = None
        if self.today:
            self.day = dt.date.today()
        return self.load()

    def render(self, data):
        if self.closed:
            return False
        self.busy = False
        self.controls.set_sensitive(True)
        if data is None:
            self.status.set_text('Local history unavailable. Check your state directory.')
            return False
        self.data = data
        start, end = data['start'], data['end']
        self.today = end > dt.date.today()
        self.next.set_sensitive(end <= dt.date.today())
        for name, tab in self.tabs.items():
            ctx = tab.get_style_context()
            (ctx.add_class if name == self.period else ctx.remove_class)('selected')
        self.title.set_text({'day':start.strftime('%a, %d %b %Y'), 'month':start.strftime('%B %Y'),
                             'week':f'{start:%d %b} – {end-activity.DAY:%d %b %Y}'}[self.period])
        for area in (self.rows, self.stats):
            for child in area.get_children():
                child.destroy()
        bars, total = data['bars'], data['total']
        peak = bars.index(max(bars))
        stat(self.stats, activity.duration(total), 'In focus')
        stat(self.stats, str(len(data['apps'])), 'Apps')
        stat(self.stats, self.bucket(peak) if total else '—', 'Peak hour' if self.period == 'day' else 'Busiest day')
        self.chart.queue_draw()
        for name, seconds in data['apps']:
            row = pack(self.rows, styled(Gtk.Box(spacing=10), 'dash-row'))
            short(label(row, name, 'dash-name', True), 19)
            bar = pack(row, Gtk.ProgressBar())
            bar.set_fraction(seconds/total)
            bar.set_valign(Gtk.Align.CENTER)
            label(row, activity.duration(seconds), 'dash-sub')
        if not total:
            label(self.rows, 'No focus time recorded for this period.' if data['enabled'] else
                  'Start tracking to see your most used apps here.', align=.5)
        self.stats.show_all()
        self.rows.show_all()
        self.switch.set_label('Pause' if data['enabled'] else 'Start tracking')
        self.status.set_text(('Recording locally · updates every 15 seconds' if data['enabled'] else 'Tracking paused') +
                             '\nApp names and focus time only · no titles or keystrokes')
        if data['enabled'] and end > dt.date.today():
            self.timer = GLib.timeout_add_seconds(15, self.refresh)
        return False

    def bucket(self, i):
        return f'{i:02}:00' if self.period == 'day' else (self.data['start'] + i*activity.DAY).strftime('%d %b')

    def index(self, x):
        n = len(self.data['bars'])
        return min(n-1, max(0, int(x*n/self.chart.get_allocated_width())))

    def tooltip(self, _, x, y, keyboard, tip):
        if not self.data or self.busy:
            return False
        i = self.index(x)
        tip.set_text(self.bucket(i) + ' · ' + activity.duration(self.data['bars'][i]))
        return True

    def choose_day(self, _, event):
        if self.data and event.button == 1 and self.period != 'day':
            day = self.data['start'] + self.index(event.x)*activity.DAY
            if day <= dt.date.today():
                self.select('day', day)
        return False

    def draw(self, area, cr):
        if not self.data or self.busy:
            return False
        bars = self.data['bars']
        unit = area.get_allocated_width()/len(bars)
        height = area.get_allocated_height()-24
        width = min(unit*.64, 24)
        peak = max(bars) or 1
        cr.set_line_cap(1)
        cr.set_font_size(10)
        for i, amount in enumerate(bars):
            x = (i+.5)*unit
            cr.set_line_width(width)
            for fraction, alpha in ((1, .10), (amount/peak, 1 if amount == peak else .65)):
                if fraction:
                    color(cr, self.colors[3], alpha)
                    cr.move_to(x, height-width/2)
                    cr.line_to(x, height-width/2-fraction*(height-width))
                    cr.stroke()
            if self.period == 'week' or not i % (4 if self.period=='day' else 5):
                name = (self.data['start'] + i*activity.DAY).strftime('%a') if self.period == 'week' else (
                    f'{i:02}' if self.period == 'day' else str(i+1))
                color(cr, self.colors[5])
                cr.move_to(x-cr.text_extents(name).width/2, height+16)
                cr.show_text(name)
        return False
