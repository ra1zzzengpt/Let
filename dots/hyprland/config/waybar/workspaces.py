#!/usr/bin/env python3
"""Publish workspace state to Waybar on Hyprland socket events."""
import fcntl
import json
import os
from pathlib import Path
import socket
import subprocess
import time

# Waybar keeps the pill state in each module. Events push updates immediately,
# but a missed realtime signal or a Waybar restart would leave a pill stale
# until the next workspace change, so re-send every module periodically.
RESYNC_SECONDS = 3

STATE = Path(os.getenv('XDG_STATE_HOME', Path.home()/'.local/state'))/'homelet/workspaces.json'
ICONS = {'firefox': '', 'zen': '󰖟', 'chrom': '', 'kitty': '', 'wezterm': '',
         'alacritty': '', 'foot': '', 'terminal': '', 'telegram': '',
         'discord': '', 'code': '󰨞', 'clion': '', 'rustrover': '',
         'idea': '', 'steam': '', 'spotify': '', 'nautilus': '',
         'thunar': '', 'dolphin': '', 'mpv': '', 'obs': ''}


def display_mode():
    try:
        mode = json.loads(STATE.read_text()).get('mode')
        return mode if mode in ('numbers', 'icons', 'mixed') else 'numbers'
    except (OSError, ValueError, AttributeError):
        return 'numbers'


def payload(number, active, windows, mode):
    windows = [w for w in windows if w.get('mapped', True) and w.get('workspace', {}).get('id') == number]
    state = 'active' if number == active else 'occupied' if windows else 'empty'
    icons = []
    names = []
    for window in windows:
        name = str(window.get('class') or window.get('initialClass') or 'Application')
        names.append(name)
        icons.append(next((icon for key, icon in ICONS.items() if key in name.casefold()), ''))
    label = str(number)
    if icons and mode != 'numbers':
        label = ('%s  ' % number if mode == 'mixed' else '') + ' '.join(icons[:6])
        if len(icons) > 6:
            label += ' +%d' % (len(icons)-6)
    classes = [state]
    if mode != 'numbers' and windows:
        classes.append('apps')
        if len(windows) > 2:
            classes.append('expanded')
    import html
    return {'text': label, 'class': classes, 'tooltip': html.escape('Workspace %s' % number + ('\n' + '\n'.join(names) if names else ' · Empty'))}


def query(name):
    return json.loads(subprocess.check_output(['hyprctl', '-j', name], timeout=3))


def notify(number):
    subprocess.run(['pkill', '-u', str(os.getuid()), f'-RTMIN+{number + 10}', '-x', 'waybar'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def refresh():
    active = query('activeworkspace').get('id')
    windows = query('clients')
    mode = display_mode()
    for number in range(1, 10):
        path = directory / f'workspace-{number}.json'
        content = json.dumps(payload(number, active, windows, mode)) + '\n'
        if path.exists() and path.read_text() == content:
            continue
        temp = path.with_suffix('.tmp')
        temp.write_text(content)
        temp.replace(path)
        notify(number)


def main():
    global directory
    runtime = Path(os.environ['XDG_RUNTIME_DIR'])
    directory = runtime/'minimal-hyprland'
    directory.mkdir(mode=0o700, exist_ok=True)
    with (directory/'workspaces.lock').open('w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        socket_path = runtime/'hypr'/os.environ['HYPRLAND_INSTANCE_SIGNATURE']/'.socket2.sock'
        import select
        while True:
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                    sock.connect(str(socket_path))
                    deadline = 0
                    pending = b''
                    events = {'workspace', 'workspacev2', 'focusedmon', 'focusedmonv2',
                              'openwindow', 'closewindow', 'movewindow', 'movewindowv2',
                              'createworkspace', 'destroyworkspace'}
                    while True:
                        changed = False
                        if select.select([sock], [], [], max(0, deadline-time.monotonic()))[0]:
                            chunk = sock.recv(65536)
                            if not chunk: break
                            pending += chunk
                            lines = pending.split(b'\n')
                            pending = lines.pop()
                            changed = any(line.partition(b'>>')[0].decode(errors='replace') in events for line in lines)
                        due = time.monotonic() >= deadline
                        if due or changed: refresh()
                        if due:
                            # Re-send even unchanged data after a Waybar restart.
                            for number in range(1, 10): notify(number)
                            deadline = time.monotonic()+RESYNC_SECONDS
            except (OSError, ValueError, subprocess.SubprocessError):
                time.sleep(2)


if __name__ == '__main__':
    main()
