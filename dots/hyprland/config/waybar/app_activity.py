"""Local foreground time. Persist only app class, local date, hour and duration."""
from collections import defaultdict
from contextlib import closing, contextmanager
import datetime as dt
import os
from pathlib import Path
import sqlite3
import time

DB = Path(os.getenv('XDG_STATE_HOME', Path.home()/'.local/state'))/'homelet/activity.sqlite3'
DAY = dt.timedelta(days=1)


def duration(seconds):
    minutes = int(seconds // 60)
    if minutes < 1:
        return '<1m' if seconds else '0m'
    return f'{minutes//60}h {minutes%60:02}m' if minutes >= 60 else f'{minutes}m'


def bounds(day, period):
    if period == 'year':
        return dt.date(day.year, 1, 1), dt.date(day.year+1, 1, 1)
    if period == 'week':
        start = day - DAY*day.weekday()
        return start, start + DAY*7
    if period == 'month':
        start = day.replace(day=1)
        return start, (start + DAY*31).replace(day=1)
    return day, day + DAY


@contextmanager
def connect(initialize=False):
    if initialize:
        DB.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not DB.exists():
            DB.touch(mode=0o600, exist_ok=True)
    with closing(sqlite3.connect(DB, timeout=.2)) as db, db:
        if initialize:
            # Bootstrap once, never reactivate a user who switched tracking off.
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS control (enabled INTEGER, generation INTEGER)')
            db.execute('''CREATE TABLE IF NOT EXISTS usage (day TEXT, hour INTEGER, app TEXT,
                          seconds REAL NOT NULL, PRIMARY KEY(day,hour,app)) WITHOUT ROWID''')
            db.execute('INSERT INTO control SELECT 1,0 WHERE NOT EXISTS (SELECT 1 FROM control)')
        yield db


def enabled():
    """Read the same preference as the publisher, without querying app history."""
    if not DB.is_file():
        return True
    with connect() as db:
        return bool(db.execute('SELECT enabled FROM control').fetchone()[0])


def configure(action):
    if action not in ('start', 'pause', 'clear'):
        raise ValueError('Unknown activity action')
    with connect(initialize=True) as db:
        if action == 'clear':
            db.execute('UPDATE control SET generation=generation+1')
            db.execute('DELETE FROM usage')
        else:
            db.execute('UPDATE control SET enabled=?, generation=generation+1 WHERE enabled<>?',
                       (action == 'start', action == 'start'))


def focused(workspace, windows):
    for w in windows:
        if w.get('focusHistoryID') != 0 or w.get('hidden') or not w.get('mapped', True):
            continue
        space = w.get('workspace', {}).get('id')
        if space != workspace.get('id') and not (w.get('pinned') or (space or 0) < 0):
            continue
        if workspace.get('lastwindow') in ('0x0', '') and not w.get('pinned') and space == workspace.get('id'):
            continue
        name = w.get('initialClass') or w.get('class') or ''
        return ' '.join(name.split())[:100] or None
    return None


class Tracker:
    """Use the workspace publisher's existing 3 s resync, never the animation tick."""
    def __init__(self):
        self.previous = self.generation = None
        self.pending = defaultdict(float)
        self.last_flush = 0
        self.pruned = None
        self.initialized = False

    def sample(self, workspace, windows, locked, resync):
        try:
            if resync:
                with connect(initialize=not self.initialized or not DB.is_file()) as db:
                    row = db.execute('SELECT generation FROM control WHERE enabled=1').fetchone()
                self.initialized = True
                generation = row[0] if row else None
                if generation != self.generation:
                    self.generation = generation
                    self.previous = None
                    self.pending.clear()
            if self.generation is None:
                return
            self.record(None if locked else focused(workspace, windows), time.time(), time.monotonic())
        except (OSError, sqlite3.Error):
            # Statistics must never interrupt workspace updates or grow unbounded.
            self.previous = None
            self.pending.clear()
            self.generation = None
            self.initialized = False

    def close(self):
        """Keep the last partial batch across a socket disconnect or session reload."""
        try:
            self.flush(dt.date.today())
        except (OSError, sqlite3.Error):
            pass
        self.previous = None
        self.pending.clear()

    def record(self, app, wall, mono):
        previous, self.previous = self.previous, (app, wall, mono)
        if previous and previous[0] and app:
            name, start, before = previous
            elapsed = mono - before
            # Don't bridge suspend, session changes, clock jumps or lost events.
            if 0 < elapsed <= 8 and abs(wall-start-elapsed) < .5:
                local = dt.datetime.fromtimestamp(start)
                first = min(elapsed, 3600-local.minute*60-local.second-local.microsecond/1e6)
                self.pending[local.date().isoformat(), local.hour, name] += first
                if elapsed > first:
                    after = dt.datetime.fromtimestamp(start + elapsed)
                    self.pending[after.date().isoformat(), after.hour, name] += elapsed-first
        if self.pending and (not app or mono-self.last_flush >= 15):
            self.flush(dt.date.fromtimestamp(wall))
            self.last_flush = mono

    def flush(self, today):
        if not self.pending or not DB.is_file():
            return
        with connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT generation FROM control WHERE enabled=1').fetchone() == (self.generation,):
                db.executemany('''INSERT INTO usage VALUES(?,?,?,?) ON CONFLICT(day,hour,app)
                                  DO UPDATE SET seconds=seconds+excluded.seconds''',
                               ((*key, amount) for key, amount in self.pending.items()))
                if self.pruned != today:
                    db.execute('DELETE FROM usage WHERE day < ?', ((today-365*DAY).isoformat(),))
                    self.pruned = today
        self.pending.clear()


def buckets(start, period, cells):
    """Collapse the heatmap into hourly, daily or monthly graph values."""
    if period == 'week':
        return [sum(cells[i:i+24]) for i in range(0, len(cells), 24)]
    if period == 'year':
        months = [0.] * 12
        for i, seconds in enumerate(cells):
            months[(start + i*DAY).month-1] += seconds
        return months
    return cells


def summary(day, period='day'):
    start, end = bounds(day, period)
    hourly = period in ('day', 'week')
    cells = [0.] * ((end-start).days * (24 if hourly else 1))
    series = defaultdict(lambda: [0.] * len(cells))
    enabled = True
    if DB.is_file():
        with connect() as db:
            enabled = bool(db.execute('SELECT enabled FROM control').fetchone()[0])
            for date, hour, app, seconds in db.execute(
                    'SELECT day,hour,app,seconds FROM usage WHERE day>=? AND day<?',
                    (start.isoformat(), end.isoformat())):
                offset = (dt.date.fromisoformat(date)-start).days
                index = offset*24 + hour if hourly else offset
                cells[index] += seconds
                series[app][index] += seconds
    apps = [(name, sum(values)) for name, values in series.items()]
    return dict(enabled=enabled, total=sum(cells), bars=buckets(start, period, cells),
                start=start, end=end, cells=cells, series=dict(series),
                apps=sorted(apps, key=lambda row: -row[1]))
