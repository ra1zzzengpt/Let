"""Soft tactile typing and button feedback for Let popups, launcher and Settings."""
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

DEFAULT_VOLUME = 55
KEY_VARIANTS = 4
_SPECS = {
    'key-0': (540.0, 155.0, 0.018, 0.22, 11),
    'key-1': (565.0, 162.0, 0.018, 0.21, 23),
    'key-2': (520.0, 150.0, 0.019, 0.22, 37),
    'key-3': (585.0, 168.0, 0.017, 0.21, 53),
    'space': (380.0, 112.0, 0.024, 0.24, 71),
    'delete': (430.0, 125.0, 0.020, 0.20, 89),
    'button': (1980.0, 770.0, 0.006, 0.32, 127),
    'enter': (640.0, 175.0, 0.023, 0.25, 103),
}

_CACHE_LOCK = threading.Lock()
_PLAY_LOCK = threading.Lock()
_SLOTS = threading.Semaphore(MAX_CONCURRENT)
_LAST_PLAYED = 0.0
_KEY_INDEX = 0
_STATE_CACHE = (None, None, {})
_BUTTON_HOOKS = []


def cache_dir():
    """Return the per-user SFX cache directory."""
    return Path(os.getenv('XDG_CACHE_HOME', Path.home() / '.cache')) / 'homelet' / 'sfx'


def state_path():
    """Shared Let system settings, also read by already-open popups."""
    return Path(os.getenv('XDG_STATE_HOME', Path.home() / '.local/state')) / 'homelet' / 'system.json'


def _settings():
    global _STATE_CACHE
    path = state_path()
    try:
        stat = path.stat()
    except OSError:
        return {}
    stamp = (stat.st_ino, stat.st_mtime_ns)
    if _STATE_CACHE[:2] != (path, stamp):
        try:
            data = json.loads(path.read_text())
        except (OSError, ValueError):
            data = {}
        _STATE_CACHE = (path, stamp, data if isinstance(data, dict) else {})
    return _STATE_CACHE[2]


def volume(kind='key'):
    data = _settings()
    group = 'button' if kind == 'button' else 'typing'
    if not data.get(group + '_sound', True):
        return 0
    try:
        return max(0, min(100, int(data.get(group + '_volume', DEFAULT_VOLUME))))
    except (TypeError, ValueError, OverflowError):
        return DEFAULT_VOLUME


def enabled():
    return volume() > 0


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


def _sample_path(name, directory):
    root = Path(directory) if directory is not None else cache_dir()
    return root / f'{name}-{VERSION}.wav'


def ensure_samples(directory=None):
    """Create cached keystroke WAV files once and return a mapping of sample name to path."""
    root = Path(directory) if directory is not None else cache_dir()
    paths = {name: _sample_path(name, root) for name in _SPECS}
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


BUTTON_SAMPLES = {
    'serpantinum': Path(__file__).with_name('serpantinum-click.wav'),
    'serpantinum-quick': Path(__file__).with_name('serpantinum-quick.wav'),
}


def custom_path():
    return state_path().with_name('button-custom.wav')


def import_button_sound(source):
    """Keep a bounded local PCM copy; an invalid replacement leaves the old click intact."""
    source = Path(source)
    if not source.is_file() or source.stat().st_size > 16 * 1024 * 1024:
        raise ValueError('Choose a local sound file of up to 16 MB.')
    try:
        with wave.open(str(source), 'rb') as wav:
            rate, channels, width = wav.getframerate(), wav.getnchannels(), wav.getsampwidth()
            if channels not in (1, 2) or not 8000 <= rate <= 192000 or width not in (1, 2, 3, 4):
                raise wave.Error('Unsupported PCM format')
            frames = wav.readframes(rate)
    except (wave.Error, EOFError):
        if not shutil.which('ffmpeg'):
            raise ValueError('Choose a PCM WAV or install FFmpeg for other formats.') from None
        rate, channels, width = SAMPLE_RATE, 1, 2
        # Decode local bytes only. Do not follow playlists or open URLs.
        with source.open('rb') as stream:
            result = subprocess.run([
                'ffmpeg', '-v', 'error', '-nostdin', '-protocol_whitelist', 'pipe',
                '-i', 'pipe:0', '-vn', '-t', '1', '-ac', '1', '-ar', str(rate),
                '-f', 's16le', 'pipe:1',
            ], stdin=stream, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=6)
        frames = result.stdout if not result.returncode else b''
    if not frames or len(frames) % (channels * width):
        raise ValueError('Cannot decode this sound. Try a short PCM WAV file.')
    target = custom_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=target.parent, prefix='.click-')
    try:
        with os.fdopen(fd, 'wb') as stream, wave.open(stream, 'wb') as out:
            out.setparams((channels, width, rate, 0, 'NONE', 'not compressed'))
            out.writeframes(frames)
        os.replace(temporary, target)
    finally:
        Path(temporary).unlink(missing_ok=True)


def playback_path(name, directory=None):
    if name == 'button':
        choice = _settings().get('button_sample')
        if isinstance(choice, str):
            path = custom_path() if choice == 'custom' else BUTTON_SAMPLES.get(choice)
            if path and path.is_file():
                return path
    return _sample_path(name, directory)


def player_command(path, percent=DEFAULT_VOLUME):
    """Return a low-latency PipeWire or PulseAudio playback command, or None."""
    if shutil.which('pw-play'):
        return ['pw-play', '--media-role=Notification', '--latency=15ms', f'--volume={percent / 100:.2f}', str(path)]
    if shutil.which('paplay'):
        return ['paplay', '--latency-msec=20', f'--volume={round(65536 * percent / 100)}', '--property=media.role=event', str(path)]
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
    percent = volume(kind)
    if not percent:
        return False
    now = time.monotonic()
    with _PLAY_LOCK:
        if now - _LAST_PLAYED < MIN_INTERVAL:
            return False
        sample_name = _pick_sample(kind)
        _LAST_PLAYED = now
    path = playback_path(sample_name, directory)
    command = player_command(path, percent)
    if not command or not _SLOTS.acquire(blocking=False):
        return False

    def worker():
        try:
            if not path.is_file() or path.stat().st_size <= 44:
                ensure_samples(directory)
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

    # A button may close the last window. Let its short sound finish on exit.
    threading.Thread(target=worker, daemon=False).start()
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


def animate(widget):
    if _settings().get('animations', True):
        import button_wave
        button_wave.start(widget)


def _on_press(widget, event):
    from gi.repository import Gtk
    if (isinstance(widget, (Gtk.Button, Gtk.Switch)) and event.get_button()[1] == 1
            and widget.get_mapped() and widget.is_sensitive()
            and getattr(widget.get_toplevel(), '_homelet_feedback', False)):
        animate(widget)
    return True


def _on_button(widget, *args):
    from gi.repository import Gdk, Gtk
    # ToggleButton.set_active() also emits clicked during background refreshes.
    if (widget.get_mapped() and widget.is_sensitive()
            and getattr(widget.get_toplevel(), '_homelet_feedback', False)
            and (not isinstance(widget, Gtk.ToggleButton) or Gtk.get_current_event() is not None)):
        target = args[0] if isinstance(widget, Gtk.ListBox) else widget
        # Keyboard activation and row selection need feedback too.
        # A long pointer press can already have finished its pulse by release.
        event = Gtk.get_current_event()
        released = event and event.type == Gdk.EventType.BUTTON_RELEASE and isinstance(widget, Gtk.Button)
        if target and not released and not getattr(target, '_wave_draw', None):
            animate(target)
        play('button')
    return True  # Keep the emission hook; do not consume the widget signal.


def attach_window(window):
    """Bind editable fields and actions, including controls created after opening."""
    from gi.repository import GObject, Gtk
    if window is None or getattr(window, '_homelet_feedback', False):
        return
    window._homelet_feedback = True
    bind_editable(window.get_focus())
    window.connect('set-focus', lambda _win, focus: bind_editable(focus))
    if not _BUTTON_HOOKS:
        _BUTTON_HOOKS.append(GObject.add_emission_hook(Gtk.Widget, 'button-press-event', _on_press))
        for cls, signal in ((Gtk.Button, 'clicked'), (Gtk.ListBox, 'row-activated')):
            # GTK registers signals lazily, when the widget class is initialized.
            GObject.TypeClass.get(cls)
            _BUTTON_HOOKS.append(GObject.add_emission_hook(cls, signal, _on_button))
