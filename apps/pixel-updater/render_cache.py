"""Disk and memory caching for Pixel 10 Pro OpenGL shader binaries and high-detail rendered frames."""
import hashlib
import os
from pathlib import Path
import struct
import tempfile
import zlib

MAX_DISK_FRAMES = 48
MAX_PROGRAM_BINS = 6


def cache_root():
    base = Path(os.getenv('XDG_CACHE_HOME', Path.home() / '.cache'))
    return base / 'homelet' / 'pixel-updater'


def shader_digest(*sources):
    hasher = hashlib.sha256()
    for src in sources:
        hasher.update(src if isinstance(src, bytes) else src.encode())
        hasher.update(b'\x00')
    return hasher.hexdigest()[:16]


def _atomic_write(path, payload):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix='.tmp-')
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(payload)
        os.replace(tmp_path, path)
    finally:
        tmp_path.unlink(missing_ok=True)


def _prune(directory, pattern, limit):
    if not directory.is_dir():
        return
    files = sorted(directory.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True)
    for stale in files[limit:]:
        stale.unlink(missing_ok=True)


def program_binary_path(digest, gl_identity, root=None):
    ident_hash = hashlib.sha256(gl_identity.encode('utf-8', errors='replace')).hexdigest()[:12]
    base = Path(root) if root else cache_root()
    return base / 'shaders' / f'pixel10pro-{digest}-{ident_hash}.bin'


def load_program_binary(digest, gl_identity, root=None):
    path = program_binary_path(digest, gl_identity, root)
    if not path.is_file():
        return None
    try:
        raw = path.read_bytes()
        if len(raw) < 8:
            return None
        fmt, length = struct.unpack_from('<II', raw, 0)
        blob = raw[8:]
        if len(blob) != length:
            return None
        return fmt, blob
    except OSError:
        return None


def save_program_binary(digest, gl_identity, fmt, blob, root=None):
    if not blob:
        return
    path = program_binary_path(digest, gl_identity, root)
    payload = struct.pack('<II', int(fmt), len(blob)) + bytes(blob)
    try:
        _atomic_write(path, payload)
        _prune(path.parent, 'pixel10pro-*.bin', MAX_PROGRAM_BINS)
    except OSError:
        pass


def frame_cache_key(digest, width, height, yaw, pitch, zoom, state, finish, accent_rgb):
    r, g, b = (int(round(max(0.0, min(1.0, c)) * 255)) for c in accent_rgb)
    raw = (
        f'{digest}:{int(width)}x{int(height)}:'
        f'{yaw:.4f}:{pitch:.4f}:{zoom:.4f}:'
        f's{int(round(state))}:f{int(round(finish))}:'
        f'{r:02x}{g:02x}{b:02x}'
    )
    return hashlib.sha256(raw.encode()).hexdigest()[:24]


def frame_path(key, root=None):
    base = Path(root) if root else cache_root()
    return base / 'frames' / f'{key}.rgba.z'


def load_frame(key, expected_width, expected_height, root=None):
    """Return raw premultiplied RGBA bytes if cached on disk with matching dimensions."""
    path = frame_path(key, root)
    if not path.is_file():
        return None
    try:
        compressed = path.read_bytes()
        if len(compressed) < 8:
            return None
        w, h = struct.unpack_from('<II', compressed, 0)
        if w != expected_width or h != expected_height:
            return None
        rgba = zlib.decompress(compressed[8:])
        if len(rgba) != w * h * 4:
            return None
        # Touch mtime for LRU retention
        try:
            os.utime(path, None)
        except OSError:
            pass
        return rgba
    except (OSError, zlib.error, struct.error):
        return None


def save_frame(key, width, height, rgba_bytes, root=None):
    """Compress and persist a high-detail RGBA frame atomically to the disk cache."""
    expected = int(width) * int(height) * 4
    if len(rgba_bytes) != expected:
        return
    path = frame_path(key, root)
    payload = struct.pack('<II', int(width), int(height)) + zlib.compress(rgba_bytes, level=3)
    try:
        _atomic_write(path, payload)
        _prune(path.parent, '*.rgba.z', MAX_DISK_FRAMES)
    except OSError:
        pass
