#!/usr/bin/env python3
"""Publish workspace state to Waybar on Hyprland socket events."""
import app_activity
import fcntl
import html
import json
import os
from pathlib import Path
import select
import signal
import socket
import subprocess
import time
import tempfile

# Waybar keeps the pill state in each module. Events push updates immediately,
# but a missed realtime signal or a Waybar restart would leave a pill stale
# until the next workspace change, so re-send every module periodically.
RESYNC_SECONDS = 3

STATE = Path(os.getenv('XDG_STATE_HOME', Path.home()/'.local/state'))/'homelet/workspaces.json'
ICONS = {'firefox': '', 'zen': '󰖟', 'chrom': '', 'kitty': '', 'wezterm': '',
         'alacritty': '', 'foot': '', 'terminal': '', 'telegram': '',
         'discord': '', 'code': '󰨞', 'clion': '\ue78e', 'rustrover': '',
         'idea': '', 'steam': '', 'spotify': '', 'nautilus': '',
         'thunar': '', 'dolphin': '', 'mpv': '', 'obs': ''}
DEFAULT_ICON = ''

# Each workspace icon has TURN_FRAMES pre-rotated glyphs in workspace-turn.ttf.
# The supplementary-plane private-use block avoids colliding with Nerd Fonts
# and other icon fonts; tools/workspace_turn_font.py builds the font from these
# same constants.
TURN_FRAMES = 48
TURN_SECONDS = 0.42
TURN_TICKS = round(60 * TURN_SECONDS)
TURN_BASE = 0x100000
TURN_ICONS = tuple(sorted(set(ICONS.values()) | {DEFAULT_ICON}))
TURN_INDEX = {icon: index for index, icon in enumerate(TURN_ICONS)}


NAMES = STATE.with_name('workspace-names.json')


def workspace_names():
    try:
        data = json.loads(NAMES.read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {i: data[str(i)].strip() for i in range(1, 101)
            if isinstance(data.get(str(i)), str) and data[str(i)].strip()
            and data[str(i)].isprintable() and len(data[str(i)]) <= 32}


def rename(number, name):
    name = name.strip()
    if not 1 <= number <= 100 or len(name) > 32 or not name.isprintable():
        raise ValueError('Invalid workspace name or number')
    names = workspace_names()
    if name:
        names[number] = name
    else:
        names.pop(number, None)
    NAMES.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=NAMES.parent, mode='w', delete=False) as stream:
        path = Path(stream.name)
        try:
            json.dump(names, stream, ensure_ascii=False)
            stream.flush()
            path.replace(NAMES)
        finally:
            path.unlink(missing_ok=True)
    return names


def app_icon(name):
    key = name.casefold()
    return next((icon for part, icon in ICONS.items() if part in key), DEFAULT_ICON)


def display_mode():
    try:
        mode = json.loads(STATE.read_text()).get('mode')
        return mode if mode in ('numbers', 'icons', 'mixed') else 'numbers'
    except (OSError, ValueError, AttributeError):
        return 'numbers'


def rotated_icon(icon, frame):
    index = TURN_INDEX.get(icon, TURN_INDEX[DEFAULT_ICON])
    return chr(TURN_BASE + index * TURN_FRAMES + frame % TURN_FRAMES)


def space_offset(active):
    return (active - 1) // 10 * 10 if isinstance(active, int) and 1 <= active <= 100 else 0


def payload(number, active, windows, mode, frame=None, alias=None):
    windows = [w for w in windows if w.get('mapped', True) and w.get('workspace', {}).get('id') == number]
    state = 'active' if number == active else 'occupied' if windows else 'empty'
    icons = []
    names = []
    for window in windows:
        name = str(window.get('class') or window.get('initialClass') or 'Application')
        names.append(name)
        icons.append(app_icon(name))
    slot = number - space_offset(number)
    label = str(slot % 10)
    if icons and mode != 'numbers':
        shown = icons[:6]
        if frame is not None and number == active and mode == 'icons':
            shown = [rotated_icon(icon, frame) for icon in shown]
        label = ('%s  ' % (slot % 10) if mode == 'mixed' else '') + ' '.join(shown)
        if len(icons) > 6:
            label += ' +%d' % (len(icons)-6)
    classes = [state]
    if mode != 'numbers' and state == 'active':
        classes.append('pill')  # Keep the same silhouette on an empty desktop.
    if mode != 'numbers' and windows:
        classes.append('apps')
        if len(windows) > 2:
            classes.append('expanded')
    title = f'Space {space_offset(number) // 10 + 1} · Workspace {slot}' + (' · ' + alias if alias else '')
    tooltip = title + ('\n' + '\n'.join(names) if names else ' · Empty')
    return {'text': label, 'class': classes, 'tooltip': html.escape(tooltip + '\nRight-click for overview')}


def query(name):
    return json.loads(subprocess.check_output(['hyprctl', '-j', name], timeout=3))


class Waybar:
    """Keep the existing per-module RT signals without forking pkill every frame."""
    def __init__(self, directory):
        self.directory = directory
        self.handles = []
        self.locked = False

    def resync(self):
        for handle in self.handles:
            os.close(handle)
        self.handles.clear()
        result = subprocess.run(['pgrep', '-u', str(os.getuid()), '-l', '-x', 'waybar|hyprlock'],
                                capture_output=True, text=True, timeout=2)
        self.locked = False
        for line in result.stdout.splitlines():
            pid, name = line.split(maxsplit=1)
            if name == "hyprlock":
                self.locked = True
                continue
            try:
                self.handles.append(os.pidfd_open(int(pid)))
            except ProcessLookupError:
                pass

    def publish(self, number, data, force=False):
        path = self.directory / f'workspace-{number}.json'
        content = json.dumps(data, ensure_ascii=False) + '\n'
        if not path.exists() or path.read_text() != content:
            temp = path.with_suffix('.tmp')
            temp.write_text(content)
            temp.replace(path)
        elif not force:
            return
        for handle in self.handles:
            try:
                signal.pidfd_send_signal(handle, signal.SIGRTMIN + 10 + number)
            except ProcessLookupError:
                pass  # Waybar exited; resync will pick up its replacement.


class IconTurn:
    """One clock for the active pill. Each glyph turns around its own center."""
    def __init__(self):
        self.focus = None
        self.started = None

    def update(self, workspace, windows, mode, now):
        active = workspace.get('id')
        apps = [w for w in windows if w.get('mapped', True) and w.get('workspace', {}).get('id') == active]
        focused = next((w.get('address') for w in apps if w.get('focusHistoryID') == 0),
                       workspace.get('lastwindow'))
        previous, self.focus = self.focus, (active, focused)
        if mode != 'icons' or not apps or active not in range(1, 101):
            self.started = None
        elif previous is not None and previous != self.focus:
            self.started = now

    def sample(self, now):
        """Return the glyph angle index and next wakeup, skipping overdue ticks."""
        if self.started is None or now >= self.started + TURN_SECONDS:
            self.started = None
            return None, None
        progress = (now - self.started) / TURN_SECONDS
        # Smoothstep accelerates out of rest and settles upright without bouncing.
        angle = progress * progress * (3 - 2 * progress)
        frame = round(angle * TURN_FRAMES) % TURN_FRAMES
        tick = int(progress * TURN_TICKS) + 1
        return frame, self.started + tick * TURN_SECONDS / TURN_TICKS


EVENTS = {b'workspace', b'workspacev2', b'focusedmon', b'focusedmonv2', b'activewindowv2',
          b'openwindow', b'closewindow', b'movewindow', b'movewindowv2',
          b'createworkspace', b'destroyworkspace'}


def publish_space(bar, active, windows, mode, frame, aliases, refresh, force):
    # Signal numbers always refer to local buttons, never absolute Hyprland IDs.
    offset = space_offset(active)
    if refresh:
        group = offset // 10 + 1
        bar.publish(0, {'text': f'<span font_desc="Symbols Nerd Font Mono 11">󰌨</span> {group}', 'class': 'space',
                        'tooltip': f'Space {group} · Super+Ctrl+1…0\nClick for overview · Scroll to switch spaces'}, force=force)
    for slot in range(1, 11) if refresh else (active - offset,):
        number = offset + slot
        data = payload(number, active, windows, mode, frame, aliases.get(number))
        bar.publish(slot, data, force=force)


def watch(sock, bar, tracker):
    pending = b''
    turn = IconTurn()
    deadline = wake = 0
    while True:
        changed = False
        if select.select([sock], [], [], max(0, wake - time.monotonic()))[0]:
            chunk = sock.recv(65536)
            if not chunk:
                return
            lines = (pending + chunk).split(b'\n')
            pending = lines.pop()
            changed = any(line.partition(b'>>')[0] in EVENTS for line in lines)
            if not changed and time.monotonic() < wake:
                continue
        due = time.monotonic() >= deadline
        if due:
            bar.resync()
            aliases = workspace_names()
            deadline = time.monotonic() + RESYNC_SECONDS
        if due or changed:
            workspace = query('activeworkspace')
            active = workspace.get('id')
            windows = query('clients')
            tracker.sample(workspace, windows, bar.locked, due)
            mode = display_mode()
            turn.update(workspace, windows, mode, time.monotonic())
        frame, tick = turn.sample(time.monotonic())
        # A focus change must also reset the previous pill. Between events only
        # the active pill needs updates, including its final ordinary glyphs.
        publish_space(bar, active, windows, mode, frame, aliases, due or changed, due)
        wake = min(deadline, tick) if tick is not None else deadline


def terminate(*_):
    # Unwind the socket loop and save the current batch before releasing the lock.
    raise SystemExit(0)


def main():
    runtime = Path(os.environ['XDG_RUNTIME_DIR'])
    directory = runtime/'minimal-hyprland'
    directory.mkdir(mode=0o700, exist_ok=True)
    with (directory/'workspaces.lock').open('w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        socket_path = runtime/'hypr'/os.environ['HYPRLAND_INSTANCE_SIGNATURE']/'.socket2.sock'
        bar = Waybar(directory)
        signal.signal(signal.SIGTERM, terminate)
        while True:
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                    sock.connect(str(socket_path))
                    tracker = app_activity.Tracker()
                    try:
                        watch(sock, bar, tracker)
                    finally:
                        tracker.close()
            except (OSError, ValueError, subprocess.SubprocessError):
                time.sleep(2)


if __name__ == '__main__':
    main()
