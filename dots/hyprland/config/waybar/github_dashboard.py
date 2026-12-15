"""One Cairo contribution map plus on-demand, cached GitHub sections."""
import datetime as dt
import re
import threading
from gi.repository import GLib, Gtk

import github_activity
import github_commits
import palettes
from dashboard_ui import pack, styled, short, stat, label, button, color

SECTIONS = {'commits':'Commits', 'repositories':'Repos', 'pulls':'Open PRs', 'issues':'Issues'}


class Dashboard:
    def __init__(self, box, status, username):
        if not isinstance(username, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}', username):
            raise ValueError('Check your username in Settings → GitHub.')
        self.username = username
        self.status = styled(status, 'dash-sub')
        self.closed = False
        self.loaded = {}
        self.days = {}
        self.colors = palettes.PALETTES[palettes.selected()]
        self.today = dt.date.today()
        self.start = self.today - dt.timedelta(days=self.today.weekday()+7*52)
        box.set_size_request(564, -1)
        styled(box, 'dashboard')
        box.connect('destroy', self.close)
        top = pack(box, Gtk.Box(spacing=8))
        profile = pack(top, Gtk.LinkButton.new_with_label('https://github.com/'+username, '@'+username))
        styled(profile, 'dash-row')
        self.fresh = label(top, 'Loading calendar…', 'dash-sub', True, 1)
        self.stats = pack(box, Gtk.Box(homogeneous=True, spacing=6))
        for name in ('Streak', 'Best · year', 'Active · 30 days'):
            stat(self.stats,'—',name)
        chart = pack(box, Gtk.DrawingArea())
        chart.set_size_request(-1, 94)
        chart.connect('draw', self.draw)
        chart.set_has_tooltip(True)
        chart.connect('query-tooltip', self.tooltip)
        self.chart = chart
        tabs = pack(box, styled(Gtk.Box(homogeneous=True, spacing=4), 'clock-tabs'))
        self.tabs = {key: button(tabs, text, lambda k=key: self.select(k)) for key,text in SECTIONS.items()}
        self.scroll = pack(box, Gtk.ScrolledWindow())
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scroll.set_size_request(-1, 242)
        self.listing = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        self.scroll.add(self.listing)
        self.fetch('calendar')
        self.select('commits')

    def close(self, *_):
        self.closed = True

    def fetch(self, section):
        self.loaded[section] = None
        def worker():
            try:
                if section == 'calendar':
                    raw, stale = github_activity.load(self.username)
                    result = github_activity.activity(raw['days'], self.today)
                else:
                    result, stale = github_commits.load(self.username, section)
            except (OSError, ValueError, TypeError, KeyError, AttributeError):
                result, stale = None, False
            GLib.idle_add(self.publish, section, result, stale)
        threading.Thread(target=worker, daemon=True).start()

    def publish(self, section, result, stale):
        if self.closed:
            return False
        if section == 'calendar':
            if not result:
                self.fresh.set_text('Calendar unavailable')
                return False
            self.days = result['days']
            self.fresh.set_text('Cached · offline' if stale else 'Past year · contributions')
            for child in self.stats.get_children():
                child.destroy()
            stat(self.stats, f"{result['streak']}d", 'Current streak')
            stat(self.stats, f"{result['best']}d", 'Best · year')
            stat(self.stats, str(result['active_days']), 'Active · 30 days')
            self.stats.show_all()
            self.chart.queue_draw()
        else:
            self.loaded[section] = (result, stale)
            if self.section == section:
                self.select(section)
        return False

    def select(self, key):
        self.section = key
        for name, tab in self.tabs.items():
            ctx = tab.get_style_context()
            (ctx.add_class if key == name else ctx.remove_class)('selected')
        self.scroll.get_vadjustment().set_value(0)
        for child in self.listing.get_children():
            child.destroy()
        if key not in self.loaded:
            self.fetch(key)
        if self.loaded[key] is None:
            self.status.set_text('Loading…')
            return
        rows, stale = self.loaded[key]
        if rows is None:
            self.status.set_text('Unavailable · check connection or GitHub rate limit')
            return
        info = {'commits':'Latest public commits', 'repositories':'Recently pushed repositories',
                'pulls':'Open pull requests by you', 'issues':'Open issues by you'}[key]
        self.status.set_text(('Cached · offline · ' if stale else '')+info)
        if not rows:
            label(self.listing, 'No public results', align=.5)
        for row in rows:
            if not re.fullmatch(r'https://github\.com/[^\s]+', row['url']):
                continue
            link = pack(self.listing, styled(Gtk.LinkButton(uri=row['url']), 'dash-row'))
            if link.get_child():
                link.remove(link.get_child())
            line = Gtk.Box(spacing=10)
            link.add(line)
            labels = pack(line, Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2), True)
            short(label(labels, ' '.join(row['title'].split()), 'dash-name'), 48)
            short(label(labels, f"{row['repo']}  ·  {row['date']}", 'dash-sub'), 48)
            label(line, row['sha'], 'dash-badge')
        self.listing.show_all()

    def tooltip(self, area, x, y, keyboard, tip):
        if y < 20:
            return False
        day = self.start + dt.timedelta(days=7*int(x*53/area.get_allocated_width()) + (y-20)//10)
        level = self.days.get(day.isoformat())
        if level is None:
            return False
        tip.set_text(f'{day:%a, %d %b %Y} · Activity level {level}/4')
        return True

    def draw(self, area, cr):
        step = area.get_allocated_width()/53
        cr.set_font_size(10)
        cr.set_line_cap(1)
        cr.set_line_width(min(7.5, step*.78))
        for i in range(53*7):
            day = self.start + dt.timedelta(days=i)
            if day > self.today:
                break
            x, y = (i//7+.5)*step, 25+(i%7)*10
            if day.day == 1 and x < area.get_allocated_width()-22:
                color(cr, self.colors[5])
                cr.move_to(x-3, 12)
                cr.show_text(day.strftime('%b'))
            level = self.days.get(day.isoformat())
            if level is not None:
                color(cr, self.colors[3], (.13, .32, .53, .76, 1)[level])
                cr.move_to(x, y-1)
                cr.line_to(x, y+1)
                cr.stroke()
        return False
