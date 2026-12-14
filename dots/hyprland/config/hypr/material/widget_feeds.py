"""Demand-driven shared feeds. Workers never touch GTK or publish after shutdown."""
import datetime as dt
import json
import math
from pathlib import Path
import threading
import time

import github_activity
import github_commits
import server_status

FAMILIES = {'github_activity':'github', 'github_streak':'github',
            'server':'server', 'server_network':'server', 'server_containers':'server',
            'network':'network', 'uptime':'uptime'}
INTERVALS = {'github':600, 'commits':600, 'server':10, 'network':5, 'uptime':30}
CONFIG = Path(__file__).resolve().parents[2]/'waybar'


def number(value):
    if isinstance(value, bool): return None
    try: value = float(value)
    except (ValueError, TypeError): return None
    return value if math.isfinite(value) and value >= 0 else None


def activity(days, today=None):
    today = today or dt.date.today()
    clean = {}
    for key, value in days.items():
        try: day = dt.date.fromisoformat(key)
        except (ValueError, TypeError): continue
        if day <= today and isinstance(value, int) and 0 <= value <= 4:
            clean[day.isoformat()] = value
    # GitHub counts all contributions, not just commits; levels are not counts.
    cursor = today if clean.get(today.isoformat(), 0) else today-dt.timedelta(days=1)
    streak = 0
    while clean.get(cursor.isoformat(), 0):
        streak += 1
        cursor -= dt.timedelta(days=1)
    recent = [clean.get((today-dt.timedelta(days=i)).isoformat()) for i in range(30)]
    return {'days':clean, 'streak':streak, 'active_days':sum(bool(v) for v in recent),
            'observed_days':sum(v is not None for v in recent)}


def counters():
    result = {}
    for line in Path('/proc/net/dev').read_text().splitlines()[2:]:
        name, _, raw = line.partition(':')
        name = name.strip(); fields = raw.split()
        if name != 'lo' and len(fields) >= 16:
            result[name] = (int(fields[0]), int(fields[8]))
    return result


def rates(previous, current, seconds):
    if previous is None or seconds <= 0: return None, None
    common = current.keys() & previous.keys()
    if not common: return None, None
    return tuple(sum(max(0,current[key][i]-previous[key][i]) for key in common)/seconds for i in (0,1))


class Feeds:
    def __init__(self, dispatch, changed):
        self.dispatch, self.changed = dispatch, changed
        self.data, self.updated, self.busy, self.stamps = {}, {}, set(), {}
        self.closed = False
        self.previous = None
        self.sample_time = 0
        self.history = {}

    def sync(self, kinds):
        wanted = {FAMILIES[kind] for kind in kinds if kind in FAMILIES}
        if 'github_activity' in kinds:
            wanted.add('commits')
        now = time.monotonic()
        for family in wanted:
            filename = {'github':'github.json','commits':'github.json','server':'ssh.json'}.get(family)
            if filename:
                try: stamp = (CONFIG/filename).stat().st_mtime_ns
                except OSError: stamp = None
                if self.stamps.get(family) != stamp:
                    self.updated.pop(family, None)
                    self.stamps[family] = stamp
            if self.closed or family in self.busy or now-self.updated.get(family, -1e9) < INTERVALS[family]:
                continue
            self.busy.add(family)
            threading.Thread(target=self.worker, args=(family,), daemon=True).start()

    def worker(self, family):
        try: result = self.collect(family)
        except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, RuntimeError) as error:
            result = {'error': 'Configure GitHub in Settings' if family in ('github','commits') and isinstance(error, FileNotFoundError)
                      else 'Configure Server in Settings' if family=='server' and isinstance(error, FileNotFoundError)
                      else 'Unavailable · check '+ ('Settings → GitHub' if family in ('github','commits') else 'Settings → Server' if family=='server' else 'system data')}
        if not self.closed: self.dispatch(self.publish, family, result)

    def publish(self, family, result):
        self.busy.discard(family)
        if self.closed: return False
        self.updated[family] = time.monotonic()
        self.data[family] = result
        self.changed()
        return False

    def collect(self, family):
        if family == 'github':
            username = json.loads((CONFIG/'github.json').read_text())['username']
            saved, stale = github_activity.load(username)
            return {**activity(saved['days']), 'username':username, 'stale':stale}
        if family == 'commits':
            username = json.loads((CONFIG/'github.json').read_text())['username']
            rows, stale = github_commits.load(username)
            return {'username': username, 'rows': rows, 'stale': stale}
        if family == 'server':
            config = server_status.load_config(CONFIG/'ssh.json')
            # Keep malformed/partial readings unknown, never turn them into zero.
            result = server_status.fetch(config)
            result['label'] = (result.get('host') or {}).get('hostname') or config.get('host') or 'Server'
            return result
        if family == 'uptime':
            return {'seconds':number(Path('/proc/uptime').read_text().split()[0])}
        if family == 'network':
            current, now = counters(), time.monotonic()
            rx, tx = rates(self.previous, current, now-self.sample_time)
            self.previous, self.sample_time = current, now
            for key, value in [('rx',rx),('tx',tx)]:
                self.history[key] = (self.history.get(key, []) + [value])[-40:]
            return {'rx':rx, 'tx':tx, 'history':dict(self.history), 'interfaces':len(current)}
        raise ValueError('Unknown feed')

    def stop(self):
        self.closed = True
