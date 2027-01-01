"""Local wallpaper preferences, discovery and atomic image selection."""
import fcntl
import json
import random
import shutil
import subprocess
import sys
from contextlib import contextmanager
import os
from pathlib import Path
import tempfile

VIDEO_EXTENSIONS = {'.mp4', '.mkv', '.webm', '.mov', '.m4v'}
EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp', '.bmp'}
STATE = Path(os.getenv('XDG_STATE_HOME', Path.home()/'.local/state'))/'homelet/wallpaper'
DEFAULT = Path(__file__).with_name('wallpaper.png')
EFFECTS = {'original': 'Original', 'mono': 'Black & white', 'theme': 'Theme colors'}

SHUFFLE = {'off': 'Off', 'startup': 'On startup', '1': 'Every minute', '5': 'Every 5 minutes',
           '15': 'Every 15 minutes', '30': 'Every 30 minutes', '60': 'Every hour',
           '180': 'Every 3 hours', '360': 'Every 6 hours', '720': 'Every 12 hours', '1440': 'Every day'}
ANIMATIONS = {'fade': 'Crossfade', 'zoom': 'Zoom', 'wipe': 'Diagonal wipe', 'iris': 'Circle'}
TRANSITIONS = {'random': 'Random', **ANIMATIONS, 'off': 'Off'}


def read_settings():
    try:
        data = json.loads((STATE/'settings.json').read_text())
        if not isinstance(data, dict): raise ValueError('Invalid preferences')
    except (OSError, ValueError):
        data = {}
    folders = data.get('folders', [str(Path.home()/'Pictures/Wallpapers')])
    if not isinstance(folders, list): folders = [str(Path.home()/'Pictures/Wallpapers')]
    favorites = data.get('favorites', [])
    if not isinstance(favorites, list): favorites = []
    rotations = data.get('rotations', {})
    if not isinstance(rotations, dict): rotations = {}
    rotations = {path: angle for path, angle in rotations.items() if angle in (90, 180, 270)}
    options = {key: data[key] for key, choices in (('shuffle', SHUFFLE), ('transition', TRANSITIONS))
               if isinstance(data.get(key), str) and data[key] in choices}
    return {**options, 'folders': [p for p in folders if isinstance(p, str)],
            'favorites': [p for p in favorites if isinstance(p, str)],
            **({'rotations': rotations} if rotations else {}),
            **({'video': data['video']} if isinstance(data.get('video'), str) else {}),
            'selected': data['selected'] if isinstance(data.get('selected'), str) else str(DEFAULT),
            'effect': data.get('effect') if data.get('effect') in EFFECTS else 'theme'}


def save_settings(data):
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, name = tempfile.mkstemp(dir=STATE, prefix='.settings-')
    try:
        with os.fdopen(fd, 'w') as f: json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(name, STATE/'settings.json')
    finally:
        Path(name).unlink(missing_ok=True)


def discover(data):
    default = DEFAULT.resolve()
    paths = {default}
    for folder in data['folders']:
        try:
            paths.update(p.resolve() for p in Path(folder).expanduser().iterdir()
                         if p.is_file() and p.suffix.lower() in EXTENSIONS)
        except OSError:
            continue
    return sorted(paths, key=lambda p: (p != default, p.name.casefold(), str(p)))


@contextmanager
def image_lock():
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (STATE/'.image.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def update_preferences(**changes):
    # Merge only the edited controls: a timer may have changed the selection
    # while the picker was open or while we waited for the image lock.
    with image_lock():
        data = read_settings()
        data.update(changes)
        save_settings(data)
        return data


def atomic_image(pixbuf, target):
    fd, name = tempfile.mkstemp(dir=STATE, prefix='.wallpaper-', suffix='.png'); os.close(fd)
    try:
        pixbuf.savev(name, 'png', [], [])
        os.replace(name, target)
    finally:
        Path(name).unlink(missing_ok=True)


def load_image(path, size=5120):
    import gi
    gi.require_version('GdkPixbuf', '2.0')
    from gi.repository import GdkPixbuf
    info = GdkPixbuf.Pixbuf.get_file_info(str(path))
    if not info or not info[0] or info[1] * info[2] > 80_000_000:
        raise ValueError('Unsupported image or image larger than 80 megapixels')
    size=min(size,max(info[1],info[2]))
    return GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), size, size, True).apply_embedded_orientation()


def palette_colors():
    folder=str(Path(__file__).resolve().parents[2]/'waybar')
    if folder not in sys.path:sys.path.insert(0,folder)
    import palettes
    return palettes.PALETTES[palettes.selected()]


def rotate_image(pixbuf, rotation):
    """Rotate clockwise relative to the image's embedded orientation."""
    if not rotation: return pixbuf
    from gi.repository import GdkPixbuf
    # GdkPixbuf counts degrees counterclockwise.
    return pixbuf.rotate_simple(GdkPixbuf.PixbufRotation((-rotation) % 360))


def transform(pixbuf, effect, colors=None):
    """Luminance LUTs in C-backed byte operations; never modify the original."""
    if effect not in EFFECTS: raise ValueError('Unknown wallpaper effect')
    if effect == 'original': return pixbuf
    from gi.repository import GdkPixbuf, GLib
    gray = pixbuf.copy(); pixbuf.saturate_and_pixelate(gray, 0, False)
    if effect == 'mono': return gray
    colors = colors or palette_colors()
    # Monochrome really is monochrome, with the original luminance preserved.
    if colors[3][1:3].lower() == colors[3][3:5].lower() == colors[3][5:7].lower(): return gray
    rgb = lambda value: tuple(int(value[i:i+2],16) for i in (1,3,5))
    stops = [(0,(0,0,0)), (32,rgb(colors[1])), (192,rgb(colors[3])), (255,rgb(colors[4]))]
    tables = [bytearray(256) for _ in range(3)]
    for (lo,a),(hi,b) in zip(stops,stops[1:]):
        for value in range(lo,hi+1):
            for channel in range(3):tables[channel][value]=round(a[channel]+(b[channel]-a[channel])*(value-lo)/(hi-lo))
    width,height,n=gray.get_width(),gray.get_height(),gray.get_n_channels()
    stride=gray.get_rowstride();raw=gray.get_pixels()
    packed=b''.join(raw[y*stride:y*stride+width*n] for y in range(height))
    output=bytearray(packed)
    for channel in range(3):output[channel::n]=packed[channel::n].translate(bytes(tables[channel]))
    return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(output)),GdkPixbuf.Colorspace.RGB,gray.get_has_alpha(),8,width,height,width*n)


def video_command(path):
    if not path or not Path(path).is_absolute() or not Path(path).is_file():
        return None
    player = shutil.which('mpvpaper')
    if not player or Path(path).suffix.lower() not in VIDEO_EXTENSIONS:
        return None
    return [player, '-o', 'no-audio no-terminal no-config no-osc no-input-default-bindings loop-file=inf panscan=1.0', 'ALL', str(path)]


def set_video(path=None):
    if path:
        path = Path(path).resolve()
        if not shutil.which('mpvpaper') or not shutil.which('ffprobe'):
            raise ValueError('Install mpvpaper and ffmpeg to use video wallpapers.')
        if not video_command(path):
            raise ValueError('Choose a local MP4, MKV, MOV or WebM video.')
        probe = subprocess.run(['ffprobe', '-v', 'error', '-protocol_whitelist', 'file',
                                '-select_streams', 'V:0', '-show_entries', 'stream=width,height',
                                '-of', 'csv=p=0', str(path)], capture_output=True, timeout=12)
        if probe.returncode or not probe.stdout.strip():
            raise ValueError('Could not read a video track in this file.')
    with image_lock():
        data = read_settings()
        if path:
            data['video'] = str(path)
        else:
            data.pop('video', None)
        save_settings(data)


def apply_image(path, effect=None, rotation=None):
    path = Path(path).resolve()
    with image_lock():
        data = read_settings()
        if rotation is None: rotation = data.get('rotations', {}).get(str(path), 0)
        if rotation not in (0, 90, 180, 270): raise ValueError('Invalid wallpaper rotation')
        _apply_image(data, path, load_image(path), effect or data['effect'], rotation)


def _apply_image(data, path, source, mode, rotation):
    """Commit a decoded image under image_lock, for both manual and random picks."""
    rendered = rotate_image(transform(source, mode), rotation)
    # Independent untouched copy survives deleting the original file.
    atomic_image(source, STATE/'source.png')
    atomic_image(rendered, STATE/'current.png')
    data.pop('video', None)
    if rotation: data.setdefault('rotations', {})[str(path)] = rotation
    else: data.get('rotations', {}).pop(str(path), None)
    data.update(selected=str(path), effect=mode)
    save_settings(data)


def apply_random(mode):
    """Try the configured folders in random order, never the bundled fallback."""
    from gi.repository import GLib
    before = read_settings()
    if mode == 'off' or before.get('shuffle') != mode or before.get('video'):
        return
    excluded = {DEFAULT.resolve(), Path(before['selected'])}
    candidates = [p for p in discover(before) if p not in excluded]
    random.shuffle(candidates)
    for path in candidates:
        try:
            source = load_image(path)
        except (OSError, ValueError, TypeError, GLib.Error):
            continue  # A broken or removed file shouldn't stop the slideshow.
        with image_lock():
            data = read_settings()
            # Scanning and decoding can be slow. A newer manual choice wins.
            if data.get('video') or data.get('shuffle') != mode or data['selected'] != before['selected']:
                return
            rotation = data.get('rotations', {}).get(str(path), 0)
            _apply_image(data, path, source, data['effect'], rotation)
            return


def refresh_effect(effect=None):
    with image_lock():
        data = read_settings(); mode = effect or data['effect']
        if mode not in EFFECTS: raise ValueError('Unknown wallpaper effect')
        rotation = data.get('rotations', {}).get(data['selected'], 0)
        source = STATE/'source.png'
        if not source.exists():
            # Migrate old installs from the current visible wallpaper, not a new default.
            source = STATE/'current.png' if (STATE/'current.png').exists() else DEFAULT
        pixbuf = load_image(source)
        if source == STATE/'current.png' and rotation:
            # A recovered current.png already includes the saved turn.
            pixbuf = rotate_image(pixbuf, -rotation)
        rendered = rotate_image(transform(pixbuf, mode), rotation)
        if not (STATE/'source.png').exists():atomic_image(pixbuf, STATE/'source.png')
        atomic_image(rendered, STATE/'current.png')
        data=read_settings();data['effect'] = mode; save_settings(data)


if __name__ == '__main__':
    refresh_effect()
