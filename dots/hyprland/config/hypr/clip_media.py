"""Local media inspection, crop mapping, FFmpeg preview helpers and non-destructive exports."""
from dataclasses import dataclass
import json
import math
from pathlib import Path
import subprocess


@dataclass(frozen=True)
class Video:
    path: Path
    width: int
    height: int
    duration: float
    audio: bool


def probe(path):
    path = path.resolve(strict=True)
    if not path.is_file():
        raise ValueError('Choose a local video file.')
    result = subprocess.run(['ffprobe', '-v', 'error', '-protocol_whitelist', 'file',
                             '-show_entries', 'stream=codec_type,width,height:stream_side_data=rotation:format=duration',
                             '-of', 'json', str(path)], capture_output=True, timeout=15, check=True)
    data = json.loads(result.stdout)
    streams = data.get('streams', [])
    video = next((s for s in streams if s['codec_type'] == 'video'), None)
    duration = float(data.get('format', {}).get('duration', 0))
    if not video or not math.isfinite(duration) or duration <= 0 or min(video.get('width', 0), video.get('height', 0)) < 2:
        raise ValueError('No playable video found.')
    width, height = video['width'], video['height']
    if any(item.get('rotation', 0) % 180 for item in video.get('side_data_list', [])):
        width, height = height, width
    return Video(path, width, height, duration, any(s['codec_type'] == 'audio' for s in streams))


def viewport(video, width, height):
    scale = min(width / video.width, height / video.height)
    left = (width - video.width * scale) / 2
    top = (height - video.height * scale) / 2
    return left, top, scale


def preview_size(video, max_width=960, max_height=540):
    """Choose an even preview buffer size that preserves aspect ratio without upscaling."""
    scale = min(1.0, max_width / max(1, video.width), max_height / max(1, video.height))
    w = max(2, int(round(video.width * scale)) // 2 * 2)
    h = max(2, int(round(video.height * scale)) // 2 * 2)
    return w, h


def frame_args(video, timestamp, size):
    """FFmpeg arguments to decode a single Cairo-compatible BGRA frame."""
    t = max(0.0, min(max(0.0, video.duration - 0.04), float(timestamp)))
    w, h = size
    return ['ffmpeg', '-nostdin', '-v', 'error', '-protocol_whitelist', 'file',
            '-ss', f'{t:.4f}', '-i', str(video.path), '-map', '0:v:0',
            '-frames:v', '1', '-vf', f'scale={w}:{h}:flags=fast_bilinear',
            '-f', 'rawvideo', '-pix_fmt', 'bgra', 'pipe:1']


def stream_args(video, start, size, fps=30):
    """FFmpeg arguments to stream real-time Cairo-compatible BGRA frames."""
    t = max(0.0, min(video.duration, float(start)))
    w, h = size
    return ['ffmpeg', '-nostdin', '-v', 'error', '-protocol_whitelist', 'file',
            '-ss', f'{t:.4f}', '-i', str(video.path), '-map', '0:v:0',
            '-vf', f'fps={fps},scale={w}:{h}:flags=fast_bilinear',
            '-f', 'rawvideo', '-pix_fmt', 'bgra', 'pipe:1']


def audio_args(video, start):
    """FFmpeg arguments to stream 48 kHz stereo s16le PCM for preview playback."""
    t = max(0.0, min(video.duration, float(start)))
    return ['ffmpeg', '-nostdin', '-v', 'error', '-protocol_whitelist', 'file',
            '-ss', f'{t:.4f}', '-i', str(video.path), '-map', '0:a:0', '-vn',
            '-f', 's16le', '-ac', '2', '-ar', '48000', 'pipe:1']


def decode_frame(video, timestamp, size, timeout=6):
    """Decode one BGRA frame synchronously; returns exact byte buffer or None."""
    w, h = size
    expected = w * h * 4
    try:
        res = subprocess.run(frame_args(video, timestamp, size), stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    if res.returncode != 0 or len(res.stdout) < expected:
        return None
    return bytearray(res.stdout[:expected])


def crop_box(video, size, start, end):
    """Convert a drag in the letterboxed player to an even, bounded source rectangle."""
    left, top, scale = viewport(video, *size)
    def point(p):
        return (int(min(video.width, max(0, (p[0] - left) / scale))) // 2 * 2,
                int(min(video.height, max(0, (p[1] - top) / scale))) // 2 * 2)
    x, y = point(start)
    u, v = point(end)
    if abs(u - x) < 2 or abs(v - y) < 2:
        return None
    return min(x, u), min(y, v), abs(u - x), abs(v - y)


def export_args(video, target, start, end, crop=None, mute=False):
    if not 0 <= start < end <= video.duration:
        raise ValueError('Choose a non-empty time range.')
    args = ['ffmpeg', '-nostdin', '-v', 'error', '-y', '-protocol_whitelist', 'file',
            '-ss', f'{start:.6f}', '-i', str(video.path), '-t', f'{end - start:.6f}',
            '-map', '0:v:0', '-map_metadata', '-1', '-map_chapters', '-1']
    filters = []
    if crop:
        x, y, w, h = crop
        if min(x, y) < 0 or min(w, h) < 2 or x + w > video.width or y + h > video.height:
            raise ValueError('Crop is outside the frame.')
        filters.append(f'crop={w}:{h}:{x}:{y}')
    if target.suffix == '.gif':
        filters.extend(['fps=12', r'scale=min(720\,iw):-1:flags=lanczos',
                        'split[a][b];[a]palettegen=stats_mode=single[p];[b][p]paletteuse=new=1:dither=bayer'])
        args += ['-an', '-loop', '0']
    elif target.suffix == '.mp4':
        filters.append('pad=ceil(iw/2)*2:ceil(ih/2)*2')
        args += ['-c:v', 'libx264', '-crf', '19', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-movflags', '+faststart']
        if video.audio and not mute:
            args += ['-map', '0:a:0', '-c:a', 'aac', '-b:a', '160k']
        else:
            args.append('-an')
    else:
        raise ValueError('Choose MP4 or GIF.')
    return args + ['-vf', ','.join(filters), str(target)]
