"""Read MPRIS metadata on demand, without starting players or requesting remote art."""
from functools import lru_cache
import math
from pathlib import Path
import subprocess
from urllib.parse import unquote, urlsplit

from media_player import select_player

FIELDS = ('playerInstance', 'status', 'title', 'artist', 'position', 'mpris:length', 'mpris:artUrl')
FORMAT = '\x1f'.join('{{'+name+'}}' for name in FIELDS) + '\x1e'


def seconds(raw):
    try:
        value = float(raw)/1_000_000
    except ValueError:
        return None
    return value if math.isfinite(value) and value >= 0 else None


def track(output):
    players = []
    for line in output.split('\x1e'):
        fields = line.strip('\r\n').split('\x1f')
        if len(fields) != len(FIELDS):
            continue
        instance, status, title, artist, position, length, art = fields
        players.append(dict(instance=instance, status=status.lower(), title=' '.join(title.split())[:300],
                            artist=' '.join(artist.split())[:300], position=seconds(position),
                            length=seconds(length), art=art))
    return select_player(players) or {}


@lru_cache(maxsize=4)
def thumbnail(path, modified):
    import gi
    gi.require_version('GdkPixbuf', '2.0')
    from gi.repository import GdkPixbuf, GLib
    try:
        info = GdkPixbuf.Pixbuf.get_file_info(str(path))
        if info and info[0] and info[1]*info[2] <= 25_000_000:
            return GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), 300, 300, True)
    except GLib.Error:
        pass
    return None


def cover(url):
    try:
        parts = urlsplit(url)
        if parts.scheme != 'file' or parts.netloc not in ('', 'localhost'):
            return None
        path = Path(unquote(parts.path))
        if path.is_absolute() and path.is_file():
            details = path.stat()
            if 0 < details.st_size <= 12*1024**2:
                return thumbnail(path, details.st_mtime_ns)
    except (ValueError, OSError):
        pass
    return None


def sample():
    try:
        result = subprocess.run(['playerctl', '--all-players', '--format', FORMAT, 'metadata'],
                                capture_output=True, text=True, errors='replace', timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        return {'error': 'Player unavailable'}
    data = track(result.stdout)
    if data:
        data['cover'] = cover(data.pop('art'))
    return data
