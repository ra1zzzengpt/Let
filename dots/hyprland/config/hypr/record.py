#!/usr/bin/env python3
"""Toggle a Let Clips capture. Only the owner of the recorder can signal it."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import select
import signal
import socket
import subprocess
import sys
import time


EDITOR = Path(__file__).with_name('clips.py')


def videos(folder):
    try:
        base = subprocess.check_output(['xdg-user-dir', 'VIDEOS'], text=True, timeout=3).strip()
    except (OSError, subprocess.SubprocessError):
        base = ''
    directory = (Path(base) if base and Path(base).is_absolute() else Path.home() / 'Videos') / folder
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    return directory


def notify(message):
    subprocess.Popen(['notify-send', '--app-name=Let Clips', 'Let Clips', message])


def output(monitors, region):
    if region:
        match = re.fullmatch(r'(-?\d+),(-?\d+) (\d+)x(\d+)', region)
        if not match:
            raise ValueError('Invalid screen selection.')
        x, y, w, h = map(int, match.groups())
        if min(w, h) < 2:
            raise ValueError('Select a larger region.')
    for screen in monitors:
        if not region:
            if screen.get('focused'):
                return screen['name']
            continue
        width, height = screen['width'], screen['height']
        if screen.get('transform', 0) % 2:
            width, height = height, width
        if (0 <= x - screen['x'] <= round(width / screen['scale']) - w and
                0 <= y - screen['y'] <= round(height / screen['scale']) - h):
            return screen['name']
    raise ValueError('Select an area within one display.' if region else 'No active display.')


def command(path, screen, region, audio):
    args = ['wf-recorder', '-o', screen, '-D', '-r', '30', '-c', 'libx264',
            '-p', 'preset=veryfast', '-p', 'crf=19', '-x', 'yuv420p',
            '-F', 'pad=ceil(iw/2)*2:ceil(ih/2)*2', '-f', str(path)]
    if region:
        args.extend(['-g', region])
    if audio:
        sink = subprocess.check_output(['pactl', 'get-default-sink'], text=True, timeout=4).strip()
        if not sink:
            raise ValueError('No system audio output available.')
        args += ['--audio=' + sink + '.monitor', '-C', 'aac']
    return args


def capture(control, endpoint, args):
    with subprocess.Popen(args, stdin=subprocess.DEVNULL) as child:
        try:
            control.bind(str(endpoint))
            while child.poll() is None:
                if select.select([control], [], [], .25)[0] and control.recv(16) == b'stop':
                    break
        finally:
            if child.poll() is None:
                child.send_signal(signal.SIGINT)  # let wf-recorder flush the container
                try:
                    child.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    child.kill()
                    raise
            endpoint.unlink(missing_ok=True)
    return child.returncode


def toggle(mode, audio=False):
    runtime = Path(os.environ['XDG_RUNTIME_DIR']) / 'minimal-hyprland'
    runtime.mkdir(mode=0o700, parents=True, exist_ok=True)
    endpoint = runtime / 'record.sock'
    with (runtime / 'record.lock').open('a') as lock, socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as control:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            # Never signal a PID from disk, or unrelated wf-recorder instances.
            if endpoint.exists():
                control.settimeout(1)
                control.sendto(b'stop', str(endpoint))
            return
        endpoint.unlink(missing_ok=True)
        if mode == 'stop':
            return
        region = ''
        if mode == 'region':
            selection = subprocess.run(['slurp', '-d'], text=True, stdout=subprocess.PIPE)
            region = selection.stdout.strip()
            if selection.returncode or not region:
                return
        monitors = json.loads(subprocess.check_output(['hyprctl', '-j', 'monitors'], text=True, timeout=4))
        screen = output(monitors, region)
        name = time.strftime('Recording-%Y%m%d-%H%M%S-') + str(time.time_ns() % 1000000000)
        path = videos('Recordings') / (name + '.mkv')
        result = capture(control, endpoint, command(path, screen, region, audio))
        if not path.exists() or not path.stat().st_size:
            path.unlink(missing_ok=True)
            raise RuntimeError('No video captured. Check wf-recorder and the selected display.')
        if result not in (0, 130, -signal.SIGINT):
            raise RuntimeError(f'Recording interrupted. Check {path}')
    # Release the session lock before opening the editor.
    subprocess.Popen([sys.executable, str(EDITOR), str(path)], start_new_session=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('region', 'full', 'stop'))
    parser.add_argument('--audio', action='store_true', help='Record system output, not the microphone')
    args = parser.parse_args()
    os.umask(0o077)
    try:
        toggle(args.mode, args.audio)
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as error:
        notify(str(error))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
