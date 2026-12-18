"""App activity history. No work outside the lifetime of the open panel."""
import datetime as dt
import sqlite3
import threading

from gi.repository import GLib, Gtk
import app_activity as activity
import activity_apps
import palettes
from activity_chart import Chart, bucket_label
from dashboard_ui import styled, pack, label, button, short, stat


def selected(buttons, key):
    for name, item in buttons.items():
        ctx = item.get_style_context()
        (ctx.add_class if name == key else ctx.remove_class)('selected')


class ActivityPanel:
    def __init__(self, box, status, screen=None):
        self.day = dt.date.today()
        self.period = 'week'
        self.mode = 'grid'
        self.data = self.timer = self.focus = None
        self.closed = self.busy = self.confirming = False
        self.status = styled(status, 'dash-sub')
        self.colors = palettes.PALETTES[palettes.selected()]
        width = min(1060, screen.width-32) if screen else 1060
        height = min(656, screen.height-88) if screen else 656
        stacked = width < 800 and screen.height >= 820
        compact = not stacked and (width < 840 or height < 540)
        if compact:
            styled(box, 'compact-activity')
        box.set_size_request(width, height)
        box.connect('destroy', self.close)
        styled(styled(box, 'dashboard'), 'activity')
        nav = pack(box, Gtk.Box(spacing=8))
        tabs = pack(nav, styled(Gtk.Box(homogeneous=True, spacing=4), 'clock-tabs'))
        self.tabs = {key: button(tabs, key.title(), lambda k=key: self.select(k, self.day))
                     for key in ('day', 'week', 'month', 'year')}
        if stacked or width < 690:
            nav = pack(box, Gtk.Box(spacing=6))
        self.prev = button(nav, '‹', lambda: self.move(-1))
        self.title = label(nav, '', 'dash-heading', True, .5)
        self.next = button(nav, '›', lambda: self.move(1))
        button(nav, 'Today', lambda: self.select('day', dt.date.today()))
        self.stats = pack(box, Gtk.Box(homogeneous=True, spacing=10))
        body = pack(box, Gtk.Box(spacing=12, orientation=Gtk.Orientation.VERTICAL if stacked
                                 else Gtk.Orientation.HORIZONTAL), True)
        plot = pack(body, styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8), 'activity-plot'), True)
        top = pack(plot, Gtk.Box(spacing=8))
        self.heading = short(label(top, 'All apps', 'dash-heading', True), 24)
        modes = pack(top, styled(Gtk.Box(homogeneous=True, spacing=2), 'clock-tabs'))
        self.modes = {key: button(modes, text, lambda k=key: self.view(k))
                      for key, text in [('grid', 'Grid'), ('bars', 'Bars'), ('line', 'Line')]}
        self.chart = pack(plot, Chart(self.colors, self.select), True)
        self.chart.set_size_request(-1, 115 if compact else 128)
        self.caption = short(label(plot, '', 'dash-sub', align=.5), 72)
        apps = pack(body, Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6))
        apps.set_size_request(-1 if stacked else min(354, width//3), -1)
        app_header = pack(apps, Gtk.Box(spacing=6))
        label(app_header, 'Applications', 'dash-heading', True)
        self.reset = button(app_header, 'All apps', lambda: self.filter(None))
        self.scroll = pack(apps, Gtk.ScrolledWindow(), True)
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scroll.set_size_request(-1, 130 if stacked else 160)
        self.rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        self.scroll.add(self.rows)
        self.controls = pack(box, Gtk.Box(spacing=6))
        pack(self.controls, status, True)
        self.switch = button(self.controls, 'Pause', self.toggle)
        self.clear = button(self.controls, 'Clear history', self.erase)
        self.cancel = button(self.controls, 'Cancel', self.cancel_erase)
        self.cancel.set_no_show_all(True)
        self.select(self.period, self.day)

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
        self.scroll.get_vadjustment().set_value(0)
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
                data = activity_apps.describe(activity.summary(self.day, self.period))
            except (OSError, sqlite3.Error, GLib.Error):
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
            # Never filter an earlier result with a different period's geometry.
            self.data = None
            self.status.set_text('Local history unavailable. Check your state directory.')
            self.switch.set_sensitive(False)
            self.clear.set_sensitive(False)
            return False
        self.switch.set_sensitive(True)
        self.clear.set_sensitive(True)
        self.data = data
        start, end = data['start'], data['end']
        today = dt.date.today()
        self.today = end > today
        self.next.set_sensitive(end <= today)
        self.prev.set_sensitive(start > today-365*activity.DAY)
        selected(self.tabs, self.period)
        self.title.set_text({'day': start.strftime('%a, %d %b %Y'), 'month': start.strftime('%B %Y'),
                             'year': str(start.year), 'week': f'{start:%d %b} – {end-activity.DAY:%d %b %Y}'}[self.period])
        for area in (self.rows, self.stats):
            for child in area.get_children():
                child.destroy()
        bars, total = data['bars'], data['total']
        peak = bucket_label(start, self.period, bars.index(max(bars))) if total else '—'
        stat(self.stats, activity.duration(total), 'In focus')
        stat(self.stats, str(len(data['apps'])), 'Applications')
        stat(self.stats, peak, {'day': 'Peak hour', 'year': 'Busiest month'}.get(self.period, 'Busiest day'))
        active = sum(value > 0 for value in (data['cells'] if self.period == 'year' else bars))
        stat(self.stats, str(active), 'Active hours' if self.period == 'day' else 'Active days')
        self.buttons = {}
        for raw, seconds in data['apps']:
            name, icon = data.get('metadata', {}).get(raw, (raw, None))
            item = pack(self.rows, styled(Gtk.Button(), 'dash-row'))
            item.connect('clicked', lambda _, key=raw: self.filter(key))
            item.set_tooltip_text('Show focus time for ' + name)
            self.buttons[raw] = item
            row = Gtk.Box(spacing=10)
            item.add(row)
            image = Gtk.Image.new_from_gicon(icon, Gtk.IconSize.DND) if icon else Gtk.Image()
            image.set_pixel_size(32)
            pack(row, image)
            details = pack(row, Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6), True)
            line = pack(details, Gtk.Box(spacing=6))
            short(label(line, name, 'dash-name', True), 20)
            label(line, activity.duration(seconds), 'dash-badge')
            label(line, f'{seconds/total:.0%}', 'dash-sub')
            bar = pack(details, Gtk.ProgressBar())
            bar.set_fraction(seconds/total)
        if not total:
            label(self.rows, 'No focus time recorded.' if data['enabled'] else
                  'Resume tracking to see your apps.', align=.5)
        if self.focus not in self.buttons:
            self.focus = None
        self.view(self.mode)
        self.stats.show_all()
        self.rows.show_all()
        self.switch.set_label('Pause' if data['enabled'] else 'Resume')
        status = 'Recording locally' if data['enabled'] else 'Tracking paused'
        if self.today and data['enabled']:
            status += '  ·  15 s refresh'
        self.status.set_text(status + '\nApp classes and focus time only')
        if data['enabled'] and self.today:
            self.timer = GLib.timeout_add_seconds(15, self.refresh)
        return False

    def filter(self, raw):
        if not self.busy:
            self.focus = None if self.focus == raw else raw
            self.view(self.mode)

    def view(self, mode):
        if self.busy or not self.data:
            return
        self.mode = mode
        selected(self.modes, mode)
        selected(self.buttons, self.focus)
        self.reset.set_sensitive(self.focus is not None)
        data = self.data
        cells = data['series'][self.focus] if self.focus else data['cells']
        name = data.get('metadata', {}).get(self.focus, (self.focus, None))[0] or 'All apps'
        self.heading.set_text(f'{name}  ·  {activity.duration(sum(cells))}')
        self.heading.set_tooltip_text(self.heading.get_text())
        self.chart.update(data['start'], self.period, cells, mode)
        if mode == 'grid':
            hint = {'day': 'Each full square = 10 minutes in focus',
                    'week': 'One square per hour  ·  Brighter means more time in focus',
                    'month': 'Daily focus time  ·  Select a day for its hourly view',
                    'year': 'One square per day  ·  History retained for 365 days'}[self.period]
        else:
            hint = {'day': 'Focus time by hour', 'year': 'Select a month to explore its days'}.get(
                self.period, 'Select a day for its hourly view')
        self.caption.set_text(hint)
        self.caption.set_tooltip_text(hint)
