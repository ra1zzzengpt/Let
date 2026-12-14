"""Cliphist storage adapter. Clipboard contents never enter logs or shell commands."""
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile

CACHE = Path(os.getenv('XDG_CACHE_HOME', Path.home() / '.cache')) / 'minimal-hyprland'
PINS = Path(os.getenv('XDG_STATE_HOME', Path.home() / '.local/state')) / 'homelet/clipboard-pins'
MAX_BYTES = 20 * 1024 * 1024


def command(action, data=None):
    CACHE.mkdir(parents=True, exist_ok=True, mode=0o700)
    result = subprocess.run(['cliphist', '-db-path', str(CACHE / 'clipboard.db'), '-max-items', '200', '-min-store-length', '1', '-preview-width', '1000', action], input=data, capture_output=True, timeout=8)
    if result.returncode:
        raise RuntimeError('Clipboard history is unavailable')
    return result.stdout


def mime(data):
    if data.startswith(b'\x89PNG\r\n\x1a\n'): return 'image/png'
    if data.startswith(b'\xff\xd8\xff'): return 'image/jpeg'
    if data.startswith((b'GIF87a', b'GIF89a')): return 'image/gif'
    if data.startswith(b'RIFF') and data[8:12] == b'WEBP': return 'image/webp'
    if data.startswith(b'BM'): return 'image/bmp'
    return 'text/plain;charset=utf-8'


def pin_path(key):
    if not re.fullmatch('[a-f0-9]{64}', key):
        raise ValueError('Invalid pinned entry')
    return PINS / key


def decode(row):
    if row.get('pin'):
        data = pin_path(row['pin']).read_bytes()
    else:
        data = command('decode', row['raw'].encode())
    if len(data) > MAX_BYTES:
        raise ValueError('This entry is too large to preview or pin (20 MB limit)')
    return data


def pin(row):
    data = decode(row)
    key = hashlib.sha256(data).hexdigest()
    PINS.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, temporary = tempfile.mkstemp(dir=PINS, prefix='.pin-')
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
        os.replace(temporary, pin_path(key))
    finally:
        Path(temporary).unlink(missing_ok=True)


def remove(row):
    if row.get('pin'):
        pin_path(row['pin']).unlink(missing_ok=True)
    else:
        command('delete', row['raw'].encode())


def copy(row):
    data = decode(row)
    # Decode successfully before touching the current selection.
    # wl-copy forks a selection owner which inherits stdout/stderr. Pipes here
    # make communicate() wait for that owner, even after copying succeeds.
    with tempfile.TemporaryFile() as errors:
        result = subprocess.run(['wl-copy', '--type', mime(data)], input=data,
                                stdout=subprocess.DEVNULL, stderr=errors, timeout=8)
    if result.returncode:
        raise RuntimeError('Could not copy this entry')


def entries():
    rows = []
    if PINS.exists():
        for path in sorted(PINS.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            if not re.fullmatch('[a-f0-9]{64}', path.name):
                continue
            with path.open('rb') as stream:
                sample = stream.read(1024)
            image = mime(sample).startswith('image/')
            rows.append({'pin': path.name, 'image': image, 'preview': 'Pinned image' if image else sample.decode('utf-8', errors='replace'), 'raw': ''})
    if (CACHE / 'clipboard.db').exists():
        for raw in command('list').decode('utf-8', errors='replace').splitlines():
            ident, sep, preview = raw.partition('\t')
            if sep and ident.isdigit():
                rows.append({'raw': raw, 'pin': None, 'preview': preview, 'image': preview.startswith('[[ binary data ')})
    return rows
