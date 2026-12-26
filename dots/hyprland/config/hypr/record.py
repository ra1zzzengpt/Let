#!/usr/bin/env python3
"""Toggle a Let Clips capture with optional system sound and microphone."""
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
import tempfile
import time


EDITOR = Path(__file__).with_name('clips.py')
VIDEO_SUFFIXES = ('.mkv', '.mp4', '.webm', '.mov')
DEFAULT_PREFS = {'audio': True, 'mic': True}
SAFE_DEVICE = re.compile(r'[A-Za-z0-9_.:-]+')


def state_path():
    return Path(os.getenv('XDG_STATE_HOME', Path.home() / '.local/state')) / 'homelet' / 'clips.json'


def load_prefs():
    prefs = dict(DEFAULT_PREFS)
    try:
        data = json.loads(state_path().read_text())
        if isinstance(data, dict):
            for key in ('audio', 'mic'):
                if isinstance(data.get(key), bool):
                    prefs[key] = data[key]
    except (OSError, ValueError):
        pass
    return prefs


def save_prefs(audio=None, mic=None):
    prefs = load_prefs()
    if audio is not None:
        prefs['audio'] = bool(audio)
    if mic is not None:
        prefs['mic'] = bool(mic)
    target = state_path()
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix='.clips-', suffix='.json')
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(prefs, stream)
            stream.write('\n')
        os.replace(tmp, target)
    finally:
        Path(tmp).unlink(missing_ok=True)
    return prefs


def videos(folder):
    home = Path.home()
    try:
        base = subprocess.check_output(['xdg-user-dir', 'VIDEOS'], text=True, timeout=3).strip()
    except (OSError, subprocess.SubprocessError):
        base = ''
    candidate = Path(base) if base and Path(base).is_absolute() else None
    # xdg-user-dir returns $HOME when XDG_VIDEOS_DIR is unset; keep recordings inside ~/Videos.
    root = candidate if (candidate and candidate != home) else (home / 'Videos')
    directory = root / folder
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    return directory


def short_path(path):
    path = Path(path)
    try:
        return '~/' + str(path.relative_to(Path.home()))
    except ValueError:
        return str(path)


def latest_recording():
    """Return the newest recording from ~/Videos/Recordings (or legacy ~/Recordings)."""
    folders = [videos('Recordings')]
    legacy = Path.home() / 'Recordings'
    if legacy.is_dir() and legacy not in folders:
        folders.append(legacy)
    best = None
    best_mtime = -1.0
    for folder in folders:
        try:
            for item in folder.iterdir():
                if item.is_file() and item.suffix.lower() in VIDEO_SUFFIXES and item.stat().st_size > 0:
                    mtime = item.stat().st_mtime
                    if mtime > best_mtime:
                        best_mtime = mtime
                        best = item
        except OSError:
            continue
    return best


def notify(message):
    try:
        subprocess.Popen(['notify-send', '--app-name=Let Clips', 'Let Clips', message],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def default_sink():
    try:
        sink = subprocess.check_output(['pactl', 'get-default-sink'], text=True, timeout=4).strip()
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None
    return sink if SAFE_DEVICE.fullmatch(sink) else None


def default_microphone():
    try:
        source = subprocess.check_output(['pactl', 'get-default-source'], text=True, timeout=4).strip()
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None
    # Ignore sink monitors so we never double-record desktop output as a microphone.
    if not source or source.endswith('.monitor') or not SAFE_DEVICE.fullmatch(source):
        return None
    return source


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


def command(path, screen, region, audio=False, mic=False, sink=None, mic_source=None):
    args = ['wf-recorder', '-o', screen, '--no-dmabuf', '-D', '-r', '30', '-c', 'libx264',
            '-p', 'preset=veryfast', '-p', 'crf=19', '-x', 'yuv420p',
            '-F', 'pad=ceil(iw/2)*2:ceil(ih/2)*2', '-f', str(path)]
    if region:
        args.extend(['-g', region])
    if audio:
        dev = sink if sink is not None else default_sink()
        if not dev:
            raise ValueError('No system audio output available.')
        args += ['--audio=' + dev + '.monitor', '-C', 'aac']
    elif mic:
        dev = mic_source if mic_source is not None else default_microphone()
        if not dev:
            raise ValueError('No microphone input available.')
        args += ['--audio=' + dev, '-C', 'aac']
    return args


def mic_command(path, source):
    """FFmpeg companion command to record the microphone alongside system sound."""
    return ['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'pulse', '-i', source,
            '-ac', '2', '-ar', '48000', '-c:a', 'flac', str(path)]


def merge_mic(video_path, mic_path):
    """Mix companion microphone FLAC into the recorded MKV without re-encoding video."""
    video_path = Path(video_path)
    mic_path = Path(mic_path)
    if not mic_path.is_file() or not mic_path.stat().st_size:
        mic_path.unlink(missing_ok=True)
        return False
    merged = video_path.with_name('.mix-' + video_path.name)
    try:
        mix_args = [
            'ffmpeg', '-nostdin', '-v', 'error', '-y', '-protocol_whitelist', 'file',
            '-i', str(video_path), '-i', str(mic_path),
            '-map', '0:v:0', '-c:v', 'copy',
            '-filter_complex', '[0:a:0][1:a:0]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[a]',
            '-map', '[a]', '-c:a', 'aac', '-b:a', '192k', str(merged),
        ]
        res = subprocess.run(mix_args, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
        if res.returncode != 0 or not merged.is_file() or not merged.stat().st_size:
            # Fallback if video had no system audio track: attach mic track directly.
            fallback = [
                'ffmpeg', '-nostdin', '-v', 'error', '-y', '-protocol_whitelist', 'file',
                '-i', str(video_path), '-i', str(mic_path),
                '-map', '0:v:0', '-c:v', 'copy', '-map', '1:a:0', '-c:a', 'aac', '-b:a', '192k',
                '-shortest', str(merged),
            ]
            res = subprocess.run(fallback, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
        if res.returncode == 0 and merged.is_file() and merged.stat().st_size > 0:
            os.replace(merged, video_path)
            return True
    except (OSError, subprocess.SubprocessError):
        pass
    finally:
        merged.unlink(missing_ok=True)
        mic_path.unlink(missing_ok=True)
    return False


def _stop_child(child, timeout=15):
    if child is None or child.poll() is not None:
        return
    child.send_signal(signal.SIGINT)
    try:
        child.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait(timeout=3)


def capture(control, endpoint, args, companion_args=None):
    companion = None
    with subprocess.Popen(args, stdin=subprocess.DEVNULL) as child:
        try:
            if companion_args:
                try:
                    companion = subprocess.Popen(companion_args, stdin=subprocess.DEVNULL,
                                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except OSError:
                    companion = None
            control.bind(str(endpoint))
            while child.poll() is None:
                if select.select([control], [], [], .25)[0] and control.recv(16) == b'stop':
                    break
        finally:
            if child.poll() is None:
                child.send_signal(signal.SIGINT)  # let wf-recorder flush the container
            if companion is not None and companion.poll() is None:
                companion.send_signal(signal.SIGINT)
            try:
                if child.poll() is None:
                    try:
                        child.wait(timeout=15)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        raise
            finally:
                _stop_child(companion, timeout=10)
                endpoint.unlink(missing_ok=True)
    return child.returncode


def _resolve_audio_sources(audio, mic, explicit_audio, explicit_mic):
    sink = default_sink() if audio else None
    if audio and not sink:
        if explicit_audio:
            raise ValueError('No system audio output available.')
        audio = False
    mic_src = default_microphone() if mic else None
    if mic and not mic_src:
        if explicit_mic:
            raise ValueError('No microphone input available.')
        mic = False
    return audio, mic, sink, mic_src


def toggle(mode, audio=None, mic=None):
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
        prefs = load_prefs()
        explicit_audio = audio is not None
        explicit_mic = mic is not None
        want_audio = prefs['audio'] if audio is None else bool(audio)
        want_mic = prefs['mic'] if mic is None else bool(mic)
        want_audio, want_mic, sink, mic_src = _resolve_audio_sources(
            want_audio, want_mic, explicit_audio, explicit_mic)

        monitors = json.loads(subprocess.check_output(['hyprctl', '-j', 'monitors'], text=True, timeout=4))
        screen = output(monitors, region)
        name = time.strftime('Recording-%Y%m%d-%H%M%S-') + str(time.time_ns() % 1000000000)
        path = videos('Recordings') / (name + '.mkv')
        mic_path = path.with_name('.' + name + '-mic.flac') if (want_audio and want_mic) else None
        companion = mic_command(mic_path, mic_src) if mic_path else None

        labels = []
        if want_audio:
            labels.append('system')
        if want_mic:
            labels.append('mic')
        suffix = f' ({" + ".join(labels)})' if labels else ''
        notify(f'Recording {screen}{suffix}… Press Super+Shift+R or click REC to stop.')

        args = command(path, screen, region, audio=want_audio, mic=want_mic, sink=sink, mic_source=mic_src)
        result = capture(control, endpoint, args, companion_args=companion)
        if not path.exists() or not path.stat().st_size:
            path.unlink(missing_ok=True)
            if mic_path:
                mic_path.unlink(missing_ok=True)
            raise RuntimeError('No video captured. Check wf-recorder and the selected display.')
        if result not in (0, 130, -signal.SIGINT):
            if mic_path:
                mic_path.unlink(missing_ok=True)
            raise RuntimeError(f'Recording interrupted. Check {short_path(path)}')
        if mic_path:
            merge_mic(path, mic_path)
    notify(f'Saved to {short_path(path)}')
    # Release the session lock before opening the editor.
    subprocess.Popen([sys.executable, str(EDITOR), str(path)], start_new_session=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('region', 'full', 'stop'))
    parser.add_argument('--audio', action=argparse.BooleanOptionalAction, default=None,
                        help='Record system output audio (defaults to Let Clips preference)')
    parser.add_argument('--mic', action=argparse.BooleanOptionalAction, default=None,
                        help='Record default microphone audio (defaults to Let Clips preference)')
    args = parser.parse_args()
    os.umask(0o077)
    try:
        toggle(args.mode, args.audio, args.mic)
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as error:
        notify(str(error))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
