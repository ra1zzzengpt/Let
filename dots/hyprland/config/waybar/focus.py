"""One Pomodoro at a time. Only systemd runs while the clock is closed."""
from contextlib import contextmanager
from datetime import date
import fcntl
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import uuid

import notifications
from timekeeper import execute

PRESETS = {15: 3, 25: 5, 50: 10}
ERRORS = (OSError, ValueError, RuntimeError, subprocess.SubprocessError)


def directory():
    return Path(os.environ['XDG_RUNTIME_DIR']) / 'minimal-hyprland'


def state():
    try:
        data = json.loads((directory() / 'focus.json').read_text())
    except FileNotFoundError:
        data = {'session': None}
    if data.get('day') != date.today().isoformat():
        data.update(day=date.today().isoformat(), count=0, minutes=0)
    return data


@contextmanager
def locked():
    # The clock, Waybar status command and systemd can all race at expiry.
    directory().mkdir(mode=0o700, parents=True, exist_ok=True)
    with (directory() / 'focus.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield state()


def save(data):
    with tempfile.NamedTemporaryFile(mode='w', dir=directory(), delete=False) as stream:
        json.dump(data, stream)
    Path(stream.name).replace(directory() / 'focus.json')


def schedule(phase, minutes, deadline):
    unit = 'let-focus-' + uuid.uuid4().hex
    execute(['systemd-run', '--user', '--quiet', '--collect', '--unit=' + unit,
             '--on-calendar=@' + str(deadline), '--timer-property=AccuracySec=1s',
             '--timer-property=WakeSystem=false', '--', sys.executable,
             str(Path(__file__).absolute()), unit])
    return dict(unit=unit, phase=phase, minutes=minutes, deadline=deadline)


def unschedule(session):
    # A callback already dispatched is harmless: it must match the saved unit.
    execute(['systemctl', '--user', 'stop', session['unit'] + '.timer'], allow_missing=True)


def start(minutes):
    if minutes not in PRESETS:
        raise ValueError('Choose a focus preset.')
    with locked() as data:
        if data['session']:
            raise ValueError('Finish the current session first.')
        session = schedule('focus', minutes, math.ceil(time.time()) + minutes * 60)
        try:
            data['session'] = session
            save(data)
            notifications.mako('mode', '-a', notifications.FOCUS)
        except ERRORS:
            data['session'] = None
            save(data)
            unschedule(session)
            raise
    notifications.refresh_bars()


def finish(unit, cancel=False):
    with locked() as data:
        current = data['session']
        if not current or current['unit'] != unit:
            return
        working = current['phase'] == 'focus'
        if working:
            notifications.mako('mode', '-r', notifications.FOCUS)
        data['session'] = None
        title, body = 'Break finished', 'Ready for another focus session?'
        if working and not cancel:
            minutes = current['minutes']
            if date.fromtimestamp(current['deadline']) == date.today():
                data['count'] += 1
                data['minutes'] += minutes
            title, body = 'Focus complete', f'{minutes} minutes done.'
            deadline = current['deadline'] + PRESETS[minutes] * 60
            if deadline > time.time():
                try:
                    data['session'] = schedule('break', minutes, deadline)
                    body += f' Take a {PRESETS[minutes]} minute break.'
                except ERRORS:
                    body += ' Break timer unavailable.'
        save(data)
    notifications.refresh_bars()
    if cancel:
        unschedule(current)
    else:
        execute(['notify-send', '--app-name=Let Focus', title, body])


def reconcile(modes):
    """Repair the private mode after Mako restarts or an expiry was missed."""
    current = state()['session']
    if current and current['deadline'] <= time.time():
        finish(current['unit'])
    elif (notifications.FOCUS in modes) != bool(current and current['phase'] == 'focus'):
        with locked() as data:
            current = data['session']
            enable = current and current['phase'] == 'focus'
            notifications.mako('mode', '-a' if enable else '-r', notifications.FOCUS)
    else:
        return modes
    return notifications.mako('mode').splitlines()


if __name__ == '__main__':
    finish(sys.argv[1])
