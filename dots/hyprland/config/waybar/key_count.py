#!/usr/bin/env python3
"""One Waybar writer per session. Only hourly press totals go to disk."""
from collections import deque
from contextlib import closing, contextmanager
import datetime as dt
import fcntl
import json
import os
from pathlib import Path
import secrets
import select
import socket
import sqlite3
import time

from app_activity import bounds, DAY

DB = Path(os.getenv('XDG_STATE_HOME', Path.home()/'.local/state'))/'homelet/key-stats.sqlite3'
SESSION = Path(os.getenv('XDG_RUNTIME_DIR', '/run/user/'+str(os.getuid())))/'hypr'/os.getenv('HYPRLAND_INSTANCE_SIGNATURE', '')


@contextmanager
def connect():
    DB.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not DB.exists():
        DB.touch(mode=0o600, exist_ok=True)
    with closing(sqlite3.connect(DB, timeout=.5)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS control (id INTEGER PRIMARY KEY, enabled INTEGER, generation INTEGER)')
        db.execute('INSERT OR IGNORE INTO control VALUES(1,1,0)')
        db.execute('''CREATE TABLE IF NOT EXISTS counts (day TEXT, hour INTEGER, presses INTEGER,
                      PRIMARY KEY(day,hour)) WITHOUT ROWID''')
        db.commit()
        yield db


def control(db):
    return db.execute('SELECT enabled,generation FROM control WHERE id=1').fetchone()


def configure(action):
    with connect() as db:
        if action == 'clear':
            db.execute('UPDATE control SET generation=generation+1')
            db.execute('DELETE FROM counts')
        elif action in ('pause', 'start'):
            db.execute('UPDATE control SET enabled=?,generation=generation+1', (action == 'start',))
        else:
            raise ValueError(action)


def summary(db, day, period):
    start, end = bounds(day, period)
    hourly = period in ('day', 'week')
    cells = [0] * ((end-start).days * (24 if hourly else 1))
    rows = db.execute('SELECT day,hour,presses FROM counts WHERE day>=? AND day<?',
                      (start.isoformat(), end.isoformat())).fetchall()
    for stamp, hour, amount in rows:
        offset = (dt.date.fromisoformat(stamp)-start).days
        cells[offset*24 + hour if hourly else offset] += amount
    peak = max(rows, key=lambda row: row[2], default=(None, None, 0))
    days = db.execute('SELECT day,sum(presses) FROM counts GROUP BY day ORDER BY day DESC').fetchall()
    today = dt.date.today()
    streak = 0
    if days:
        cursor = min(today, dt.date.fromisoformat(days[0][0]))
        if cursor >= today-DAY:
            for stamp, _ in days:
                if stamp != (cursor-streak*DAY).isoformat():
                    break
                streak += 1
    return dict(start=start, end=end, cells=cells, peak=peak, total=sum(cells), streak=streak,
                today=dict(days).get(today.isoformat(), 0), lifetime=sum(n for _, n in days),
                record=max(days, key=lambda row: row[1], default=(None, 0)))


def unlocked():
    # Check the actual session lock, not the focused app or keyboard layout.
    try:
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(.3)
            sock.connect(str(SESSION/'.socket.sock'))
            sock.sendall(b'j/locked')
            return json.loads(sock.recv(512))['locked'] is False
    except (OSError, KeyError, ValueError, TypeError):
        return False


def write(path, text):
    temp = path.with_suffix('.new')
    temp.write_text(text)
    temp.replace(path)


def live():
    try:
        path = SESSION/'let-keys.json'
        if time.time()-path.stat().st_mtime < 4:
            return json.loads(path.read_text())
    except (OSError, ValueError):
        pass
    return {'state': 'Offline', 'rate': 0, 'today': 0}


class Counter:
    def __init__(self):
        self.lease = SESSION/'let-keys.lease'
        self.count = SESSION/'let-keys.count'
        self.recent = deque()
        self.token = self.generation = None
        self.last = 0

    def reset(self):
        self.lease.unlink(missing_ok=True)
        self.count.unlink(missing_ok=True)
        self.token = None
        self.last = 0
        self.recent.clear()

    def sample(self, db, now, mono):
        enabled, generation = control(db)
        if generation != self.generation:
            self.reset()
            self.generation = generation
        if not enabled or not unlocked():
            if self.token:
                self.reset()
            state = 'Paused' if not enabled else 'Locked'
        else:
            if not self.token:
                self.token = secrets.token_hex(8)
            write(self.lease, f'{self.token} {int(time.time())+3}')
            state = 'Waiting for Hyprland'
            try:
                token, number = self.count.read_text().split()
                if token == self.token and number.isdecimal():
                    state = 'Live'
                    value = int(number)
                    delta = value - self.last
                    if delta > 0:
                        with db:
                            db.execute('BEGIN IMMEDIATE')
                            if control(db) != (1, generation):
                                self.reset()
                                return
                            db.execute('''INSERT INTO counts VALUES(?,?,?) ON CONFLICT(day,hour)
                                          DO UPDATE SET presses=presses+excluded.presses''',
                                       (now.date().isoformat(), now.hour, delta))
                        self.recent.append((mono, delta))
                    self.last = value
            except (FileNotFoundError, ValueError):
                pass
        while self.recent and mono-self.recent[0][0] >= 60:
            self.recent.popleft()
        today = db.execute('SELECT coalesce(sum(presses),0) FROM counts WHERE day=?',
                           (now.date().isoformat(),)).fetchone()[0]
        write(SESSION/'let-keys.json', json.dumps(dict(state=state, today=today, generation=generation,
              rate=sum(n for _, n in self.recent))))


def payload(info):
    state, n = info['state'], info['today']
    text = str(n) if n < 10000 else f'{n/1000:.1f}k'
    if state != 'Live':
        text = 'Ⅱ' if state == 'Paused' else '…'
    return {'text': ' '+text, 'class': state.split()[0].lower(),
            'tooltip': f"Let Key Stats · {state}\n{n:,} presses today\n{info['rate']:,} in the last minute"}


def watch():
    # A custom module runs once per output. Followers only display the snapshot.
    with (SESSION/'let-keys.lock').open('a') as guard, connect() as db:
        writer = previous = None
        output = select.poll()
        output.register(1, select.POLLERR | select.POLLHUP)
        while not output.poll(0):
            if not writer:
                try:
                    fcntl.flock(guard, fcntl.LOCK_NB | fcntl.LOCK_EX)
                    writer = Counter()
                except BlockingIOError:
                    pass
            if writer:
                writer.sample(db, dt.datetime.now(), time.monotonic())
            item = payload(live())
            if item != previous:
                print(json.dumps(item, ensure_ascii=False), flush=True)
                previous = item
            time.sleep(1)


if __name__ == '__main__':
    watch()
