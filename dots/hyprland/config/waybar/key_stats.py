#!/usr/bin/env python3
"""Let Key Stats: a standalone Material dashboard for hourly press totals."""
import datetime as dt
from pathlib import Path
import sqlite3
import sys

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_foreign('cairo')
from gi.repository import Gdk, GLib, Gtk

import key_count as keys
import palettes
from activity_chart import Chart
from activity_popup import selected
from dashboard_ui import button, label, pack, styled


def column(spacing=8):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing)


def metric(parent, title):
    card = pack(parent, styled(column(2), 'dash-stat'), True)
    value = label(card, '—', 'dash-value', align=.5)
    label(card, title, 'dash-sub', align=.5)
    return value


class KeyStats:
    def __init__(self, win):
        self.day = self.today = dt.date.today()
        self.period, self.mode = 'day', 'bars'
        self.previous = None
        self.enabled = False
        self.confirming = False
        self.window = win
        box = styled(styled(column(14), 'dashboard'), 'activity')
        box.set_border_width(18)
        win.add(box)
        nav = pack(box, Gtk.Box(spacing=8))
        tabs = pack(nav, styled(Gtk.Box(homogeneous=True, spacing=3), 'clock-tabs'))
        self.tabs = {p: button(tabs, p.title(), lambda k=p: self.select(k, self.day))
                     for p in ('day', 'week', 'month', 'year')}
        button(nav, '‹', lambda: self.move(-1))
        self.date = label(nav, '', 'dash-heading', True, .5)
        self.next = button(nav, '›', lambda: self.move(1))
        button(nav, 'Today', lambda: self.select('day', dt.date.today()))
        stats = pack(box, Gtk.Box(homogeneous=True, spacing=10))
        self.total = metric(stats, 'Selected period')
        self.today_count = metric(stats, 'Today')
        self.rate = metric(stats, 'Last 60 seconds')
        self.all_time = metric(stats, 'All time')
        plot = pack(box, styled(column(), 'activity-plot'), True)
        header = pack(plot, Gtk.Box(spacing=8))
        label(header, 'Key presses', 'dash-heading', True)
        tabs = pack(header, styled(Gtk.Box(homogeneous=True, spacing=3), 'clock-tabs'))
        self.views = {m: button(tabs, m.title(), lambda k=m: self.view(k)) for m in ('grid', 'bars', 'line')}
        self.chart = pack(plot, Chart(palettes.PALETTES[palettes.selected()], self.select, counts=True), True)
        self.chart.set_size_request(480, 150)
        self.caption = label(plot, '', 'dash-sub', align=.5)
        records = pack(box, Gtk.Box(homogeneous=True, spacing=10))
        self.records = [label(pack(records, styled(column(), 'dash-row'), True), '', 'dash-name', align=.5)
                        for _ in range(3)]
        controls = pack(box, Gtk.Box(spacing=6))
        self.status = label(controls, '', 'dash-sub', True)
        self.switch = button(controls, 'Pause', self.toggle)
        self.clear = button(controls, 'Clear history', self.erase)
        self.cancel = button(controls, 'Cancel', self.cancel_erase)
        self.cancel.set_no_show_all(True)
        self.refresh()
        self.timer = GLib.timeout_add_seconds(1, self.refresh)
        win.connect('destroy', lambda *_: GLib.source_remove(self.timer))

    def select(self, period, day):
        self.period, self.day = period, min(day, dt.date.today())
        self.cancel_erase()
        self.refresh()

    def move(self, offset):
        start, end = keys.bounds(self.day, self.period)
        self.select(self.period, start-keys.DAY if offset < 0 else end)

    def view(self, mode):
        self.mode = mode
        self.refresh()

    def toggle(self):
        self.cancel_erase()
        self.refresh('pause' if self.enabled else 'start')

    def cancel_erase(self):
        self.confirming = False
        self.clear.set_label('Clear history')
        self.cancel.hide()

    def erase(self):
        if self.confirming:
            self.cancel_erase()
            self.refresh('clear')
        else:
            self.confirming = True
            self.clear.set_label('Erase all days?')
            self.cancel.show()

    def refresh(self, action=None):
        if self.day == self.today:
            self.day = dt.date.today()
        self.today = dt.date.today()
        try:
            if action:
                keys.configure(action)
            with keys.connect() as db:
                self.enabled, generation = keys.control(db)
                data = keys.summary(db, self.day, self.period)
        except (OSError, sqlite3.Error) as error:
            self.status.set_text(str(error))
            return True
        info = keys.live()
        if info.get('generation') != generation:
            info = {'state': 'Starting…' if action else 'Offline', 'rate': 0}
        state = info['state'] if self.enabled else 'Paused'
        self.status.set_text(state + '   ·   Hourly totals only. No text or key identities.')
        self.switch.set_label('Pause' if self.enabled else 'Resume')
        start, end = data['start'], data['end']
        self.next.set_sensitive(end <= self.today)
        self.date.set_text({'day': f'{start:%a, %d %b %Y}', 'week': f'{start:%d %b} – {end-keys.DAY:%d %b %Y}',
                            'month': f'{start:%B %Y}', 'year': str(start.year)}[self.period])
        self.total.set_text(f"{data['total']:,}")
        self.today_count.set_text(f"{data['today']:,}")
        self.rate.set_text(f"{info['rate']:,}" if state == 'Live' else '—')
        self.all_time.set_text(f"{data['lifetime']:,}")
        date, hour, count = data['peak']
        best, record = data['record']
        self.records[0].set_text(f'Peak hour   {hour:02}:00  ·  {count:,}' if count else 'Peak hour   —')
        self.records[0].set_tooltip_text(date or '')
        self.records[1].set_text(f'Best day   {record:,}' if record else 'Best day   —')
        self.records[1].set_tooltip_text(best or '')
        self.records[2].set_text(f"Current streak   {data['streak']} d")
        caption = 'Per hour' if self.period == 'day' else 'Select a point to explore that period'
        self.caption.set_text(caption if data['total'] else 'No presses recorded in this period')
        current = (start, self.period, data['cells'], self.mode)
        if current != self.previous:
            selected(self.tabs, self.period)
            selected(self.views, self.mode)
            self.chart.update(*current)
            self.previous = current
        return True


def activate(app):
    if app.get_active_window():
        app.get_active_window().present()
        return
    css = Gtk.CssProvider()
    root = Path(__file__).parent
    css.load_from_data((root/'popups.css').read_bytes() + b'\n' + (root/'colors.css').read_bytes() + b'''
        window { border: none; border-radius: 0; }
        headerbar { background: @surface; border: 0; padding: 6px; }
        headerbar button { padding: 5px 10px; }
        .activity .dash-row { background: alpha(@primary,.10); }''')
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    win = Gtk.ApplicationWindow(application=app, title='Let Key Stats')
    win.set_default_size(950, 620)
    header = Gtk.HeaderBar(title='Let Key Stats', show_close_button=True)
    header.pack_start(styled(Gtk.Image.new_from_icon_name('input-keyboard-symbolic', Gtk.IconSize.LARGE_TOOLBAR), 'popup-emblem'))
    win.set_titlebar(header)
    win.panel = KeyStats(win)
    win.show_all()


if __name__ == '__main__':
    GLib.set_application_name('Let Key Stats')
    app = Gtk.Application(application_id='local.homelet.KeyStats')
    app.connect('activate', activate)
    sys.exit(app.run(sys.argv))
