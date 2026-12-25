#!/usr/bin/env python3
"""Arrange or launch the development session on Hyprland workspaces 1–4."""
import argparse
from dataclasses import dataclass, replace
import fcntl
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import time


@dataclass(frozen=True)
class App:
    name: str
    workspace: int
    classes: tuple[str, ...]
    executables: tuple[str, ...]
    args: tuple[str, ...] = ()


APPS = (
    App('CLion', 1, ('jetbrains-clion',), ('clion',
        '~/.local/share/JetBrains/Toolbox/scripts/clion',
        '~/.local/share/JetBrains/Toolbox/apps/clion/bin/clion')),
    App('RustRover', 2, ('jetbrains-rustrover',), ('rustrover',
        '~/.local/share/JetBrains/Toolbox/scripts/rustrover',
        '~/.local/share/JetBrains/Toolbox/apps/rustrover/bin/rustrover')),
    App('Zen', 3, ('zen', 'zen-browser', 'zen-alpha', 'zen-beta'), ('zen-browser', 'zen')),
    App('Telegram', 3, ('telegramdesktop', 'org.telegram.desktop', 'telegram-desktop', 'telegram'),
        ('Telegram', 'telegram-desktop')),
    App('Kitty', 4, ('kitty',), ('kitty',)),
    App('WezTerm', 4, ('org.wezfurlong.wezterm', 'wezterm'), ('wezterm',), ('start', '--always-new-process')),
)


def parse_apps(data):
    registry = {app.name: app for app in APPS}
    registry['Firefox'] = App('Firefox', 3, ('firefox', 'firefox-esr', 'org.mozilla.firefox'), ('firefox',))
    if not isinstance(data, dict) or not isinstance(data.get('apps'), list):
        raise ValueError('Session must contain an apps list')
    result, seen = [], set()
    for row in data['apps']:
        name = str(row.get('name', '')).strip()
        workspace = int(row.get('workspace', 1))
        if not name or name in seen or not 1 <= workspace <= 99:
            raise ValueError('Use unique application names and workspaces 1–99')
        seen.add(name)
        if 'command' in row:
            command_text = str(row['command']).strip()
            if any(c in command_text for c in ('\n', '\r', '\0')):
                raise ValueError('Command must be a single line')
            argv = shlex.split(command_text)
            classes = row.get('classes', [])
            if not argv or not isinstance(classes, list) or not classes or not all(isinstance(c, str) and c.strip() for c in classes):
                raise ValueError('Custom applications need a command and at least one window class')
            result.append(App(name, workspace, tuple(c.strip().casefold() for c in classes), (argv[0],), tuple(argv[1:])))
        elif name in registry:
            result.append(replace(registry[name], workspace=workspace))
        else:
            raise ValueError('Custom application needs a command: ' + name)
    return tuple(result)


def configured_apps():
    path = Path(__file__).with_name('session.json')
    return parse_apps(json.loads(path.read_text())) if path.exists() else APPS


def command(app):
    for candidate in app.executables:
        path = shutil.which(os.path.expanduser(candidate))
        if path:
            return [path, *app.args]
    return None


def lua_string(value):
    # Lua long strings avoid interpreting quotes, Unicode or shell escapes as Lua code.
    equals = ''
    while ']' + equals + ']' in value:
        equals += '='
    return '[' + equals + '[' + value + ']' + equals + ']'


def hypr(*args):
    result = subprocess.run(['hyprctl', *args], capture_output=True, text=True, timeout=5, check=True)
    if args[0] == 'dispatch' and result.stdout.strip().lower() != 'ok':
        raise RuntimeError(result.stdout.strip() or 'Hyprland rejected the command')
    return result.stdout


def clients():
    result = json.loads(hypr('-j', 'clients'))
    if not isinstance(result, list):
        raise ValueError('Unexpected Hyprland client list')
    return result


def matches(app, window):
    return window.get('mapped', True) and any(
        str(window.get(key, '')).casefold() in app.classes for key in ('class', 'initialClass'))


def move(app, window):
    address = window.get('address', '')
    if not re.fullmatch(r'0x[0-9a-fA-F]+', address):
        raise ValueError('Invalid Hyprland window address')
    if window.get('workspace', {}).get('id') != app.workspace:
        hypr('dispatch', 'hl.dsp.window.move({ window = ' + lua_string('address:' + address)
             + f', workspace = {app.workspace}, follow = false }})')


def spawn(app, argv):
    shell_command = shlex.join(argv)
    hypr('dispatch', 'hl.dsp.exec_cmd(' + lua_string(shell_command)
         + ', { workspace = ' + lua_string(f'{app.workspace} silent') + ', no_initial_focus = true })')


def arrange():
    active = json.loads(hypr('-j', 'activeworkspace'))['id']
    if not isinstance(active, int) or not 1 <= active <= 100:
        raise ValueError('Select a numbered workspace before starting a session')
    offset = (active - 1) // 10 * 10

    def local_windows():
        return [w for w in clients() if offset < w.get('workspace', {}).get('id', 0) <= offset + 10
                and not w.get('pinned')]

    windows = local_windows()
    launched, placed, seen = [], set(), set()
    problems = []
    for app in APPS:
        # Legacy explicit destinations above 10 remain absolute. Only run
        # those entries when their own space is selected.
        if app.workspace <= 10:
            app = replace(app, workspace=offset + app.workspace)
        elif not offset < app.workspace <= offset + 10:
            continue
        existing = [w for w in windows if matches(app, w)]
        if existing:
            for window in existing:
                try:
                    move(app, window)
                    placed.add(window['address'])
                except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                    problems.append(f'{app.name}: could not move window ({exc})')
            continue
        argv = command(app)
        if argv is None:
            problems.append(f'{app.name}: executable not found')
            continue
        try:
            spawn(app, argv)
            launched.append(app)
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            problems.append(f'{app.name}: launch failed ({exc})')

    # PID-based exec rules can miss single-instance apps and launcher wrappers.
    # Correct new windows by class for a bounded startup period, then exit.
    deadline = time.monotonic() + 90
    settled_since = None
    while launched and time.monotonic() < deadline:
        try:
            windows = local_windows()
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            problems.append(f'Window placement interrupted: {exc}')
            break
        for app in launched:
            for window in windows:
                if not matches(app, window):
                    continue
                # Never keep dragging an already placed window back if the user moves it.
                if window.get('address') in placed:
                    continue
                try:
                    move(app, window)
                    placed.add(window['address'])
                    seen.add(app.name)
                    settled_since = None
                except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                    pass  # The window may have closed between query and dispatch.
        if all(app.name in seen for app in launched):
            if settled_since is None:
                settled_since = time.monotonic()
            if time.monotonic() - settled_since >= 5:
                break
        time.sleep(0.5)
    for app in launched:
        if app.name not in seen:
            problems.append(f'{app.name}: no matching window appeared within the startup check')
    return problems


def notify(message):
    print(message, file=sys.stderr)
    try:
        subprocess.run(['notify-send', '-a', 'Workspace session', 'Workspace launcher', message],
                       capture_output=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        pass


def main():
    global APPS
    APPS = configured_apps()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Show resolved commands without launching or moving windows')
    args = parser.parse_args()
    if args.check:
        missing = False
        for app in APPS:
            argv = command(app)
            print(f'{app.workspace}: {app.name}: {shlex.join(argv) if argv else "NOT FOUND"}')
            missing |= argv is None
        return int(missing)
    runtime = os.environ.get('XDG_RUNTIME_DIR')
    if not runtime or not os.environ.get('HYPRLAND_INSTANCE_SIGNATURE'):
        raise RuntimeError('Run this button inside your Hyprland session')
    directory = Path(runtime)/'minimal-hyprland'
    directory.mkdir(mode=0o700, exist_ok=True)
    with (directory/'workspace-session.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        problems = arrange()
        if problems:
            notify('\n'.join(problems))
            return 1
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as exc:
        notify(f'Could not arrange workspaces: {exc}')
        sys.exit(1)
