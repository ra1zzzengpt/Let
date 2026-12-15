"""Soft tactile keystroke feedback for Let popups, launcher and Settings."""
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import wave

SAMPLE_RATE = 48000
TAIL_FRAMES = int(SAMPLE_RATE * 0.085)
MIN_INTERVAL = 0.025
MAX_CONCURRENT = 4
VERSION = 'v1'

KEY_VARIANTS = 4
_SPECS = {
    'key-0': (540.0, 155.0, 0.018, 0.22, 11),
    'key-1': (565.0, 162.0, 0.018, 0.21, 23),
    'key-2': (520.0, 150.0, 0.019, 0.22, 37),
    'key-3': (585.0, 168.0, 0.017, 0.21, 53),
    'space': (380.0, 112.0, 0.024, 0.24, 71),
    'delete': (430.0, 125.0, 0.020, 0.20, 89),
    'enter': (640.0, 175.0, 0.023, 0.25, 103),
}

_CACHE_LOCK = threading.Lock()
_PLAY_LOCK = threading.Lock()
_SLOTS = threading.Semaphore(MAX_CONCURRENT)
_LAST_PLAYED = 0.0
_KEY_INDEX = 0
_STATE_CACHE = (None, None, True)


def cache_dir():
    """Return the per-user SFX cache directory."""
    return Path(os.getenv('XDG_CACHE_HOME', Path.home() / '.cache')) / 'homelet' / 'sfx'


def state_path():
    """Return the system settings JSON path used to check whether typing SFX is enabled."""
    return Path(os.getenv('XDG_STATE_HOME', Path.home() / '.local/state')) / 'homelet' / 'system.json'


def enabled():
    """Read typing_sound from system.json with stat-based caching; defaults to True."""
    global _STATE_CACHE
    path = state_path()
    try:
        mtime = path.stat().st_mtime_ns
    except OSError:
        _STATE_CACHE = (path, None, True)
        return True
    cached_path, cached_mtime, cached_value = _STATE_CACHE
    if cached_path == path and cached_mtime == mtime:
        return cached_value
    try:
        data = json.loads(path.read_text())
        value = bool(data.get('typing_sound', True)) if isinstance(data, dict) else True
    except (OSError, ValueError):
        value = True
    _STATE_CACHE = (path, mtime, value)
    return value


def synthesize(start_hz, end_hz, duration, amplitude, seed):
    """Synthesize a short damped tactile key press followed by trailing silence."""
    active_frames = max(1, int(SAMPLE_RATE * duration))
    samples = bytearray()
    phase = 0.0
    click_phase = 0.0
    noise_state = (seed * 1103515245 + 12345) & 0x7FFFFFFF
    decay_tau = duration * 0.28
    click_tau = 0.0014
    for index in range(active_frames):
        t = index / SAMPLE_RATE
        progress = index / active_frames
        freq = end_hz + (start_hz - end_hz) * math.exp(-progress * 4.5)
        phase += math.tau * freq / SAMPLE_RATE
        click_phase += math.tau * (start_hz * 3.8) / SAMPLE_RATE
        noise_state = (noise_state * 1103515245 + 12345) & 0x7FFFFFFF
        noise = ((noise_state / 0x3FFFFFFF) - 1.0)
        body = math.sin(phase) * math.exp(-t / decay_tau)
        transient = (0.55 * math.sin(click_phase) + 0.45 * noise) * math.exp(-t / click_tau)
        value = amplitude * (0.78 * body + 0.34 * transient)
        pcm = max(-32767, min(32767, int(round(value * 32767))))
        samples.extend(struct.pack('<h', pcm))
    samples.extend(b'\x00\x00' * TAIL_FRAMES)
    return bytes(samples)


def ensure_samples(directory=None):
    """Create cached keystroke WAV files once and return a mapping of sample name to path."""
    root = Path(directory) if directory is not None else cache_dir()
    paths = {name: root / f'{name}-{VERSION}.wav' for name in _SPECS}
    if all(path.is_file() and path.stat().st_size > 44 for path in paths.values()):
        return paths
    with _CACHE_LOCK:
        root.mkdir(parents=True, exist_ok=True)
        for name, spec in _SPECS.items():
            target = paths[name]
            if target.is_file() and target.stat().st_size > 44:
                continue
            frames = synthesize(*spec)
            fd, temporary = tempfile.mkstemp(dir=root, prefix=f'.{name}-', suffix='.wav')
            try:
                os.close(fd)
                with wave.open(temporary, 'wb') as wav:
                    wav.setnchannels(1)
                    wav.setsampwidth(2)
                    wav.setframerate(SAMPLE_RATE)
                    wav.writeframes(frames)
                os.replace(temporary, target)
            finally:
                Path(temporary).unlink(missing_ok=True)
    return paths


def player_command(path):
    """Return a low-latency PipeWire or PulseAudio playback command, or None."""
    if shutil.which('pw-play'):
        return ['pw-play', '--media-role=Notification', '--latency=15ms', '--volume=0.55', str(path)]
    if shutil.which('paplay'):
        return ['paplay', '--latency-msec=20', '--volume=36044', '--property=media.role=event', str(path)]
    return None


def _pick_sample(kind):
    global _KEY_INDEX
    if kind == 'key':
        name = f'key-{_KEY_INDEX % KEY_VARIANTS}'
        _KEY_INDEX += 1
        return name
    return kind if kind in _SPECS else 'key-0'


def play(kind='key', directory=None):
    """Play a soft keystroke sound asynchronously if enabled and not rate-limited."""
    global _LAST_PLAYED
    if not enabled():
        return False
    now = time.monotonic()
    with _PLAY_LOCK:
        if now - _LAST_PLAYED < MIN_INTERVAL:
            return False
        sample_name = _pick_sample(kind)
        _LAST_PLAYED = now
    try:
        path = ensure_samples(directory)[sample_name]
    except OSError:
        return False
    command = player_command(path)
    if not command or not _SLOTS.acquire(blocking=False):
        return False

    def worker():
        try:
            subprocess.run(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=2,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            pass
        finally:
            _SLOTS.release()

    threading.Thread(target=worker, daemon=True).start()
    return True


def classify_key(keyval, state=0):
    """Classify a GDK key event into 'key', 'space', 'delete', 'enter', or None."""
    from gi.repository import Gdk
    ignored_mods = (
        Gdk.ModifierType.CONTROL_MASK
        | Gdk.ModifierType.MOD1_MASK
        | Gdk.ModifierType.SUPER_MASK
        | Gdk.ModifierType.META_MASK
    )
    if state & ignored_mods:
        return None
    if keyval in (Gdk.KEY_BackSpace, Gdk.KEY_Delete, Gdk.KEY_KP_Delete):
        return 'delete'
    if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_ISO_Enter):
        return 'enter'
    if keyval in (Gdk.KEY_space, Gdk.KEY_KP_Space):
        return 'space'
    codepoint = Gdk.keyval_to_unicode(keyval)
    if codepoint >= 32 and codepoint != 127:
        return 'key'
    return None


def _on_key_press(widget, event):
    if not widget.get_sensitive():
        return False
    if hasattr(widget, 'get_editable') and not widget.get_editable():
        return False
    kind = classify_key(event.keyval, event.state)
    if kind:
        play(kind)
    return False


def bind_editable(widget):
    """Attach typing sound feedback to a Gtk.Editable widget at most once."""
    from gi.repository import Gtk
    if widget is None or not isinstance(widget, Gtk.Editable):
        return False
    if getattr(widget, '_homelet_typing_bound', False):
        return False
    widget._homelet_typing_bound = True
    # Keep the Python wrapper alive until widget destruction so the flag persists.
    widget.connect('key-press-event', _on_key_press)
    widget.connect('destroy', lambda w: setattr(w, '_homelet_typing_bound', False))
    return True


def attach_window(window):
    """Automatically bind typing sound feedback to focused editable widgets in a Gtk.Window."""
    if window is None:
        return
    bind_editable(window.get_focus())
    window.connect('set-focus', lambda _win, focus: bind_editable(focus))
