"""Procedural stereo speaker-drop & glass-shatter impact SFX for Let Vibe."""
from array import array
import math
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import threading
import wave

SAMPLE_RATE = 48000
DURATION = 1.32
VERSION = 'v2'
SECOND_IMPACT_DELAY = 0.0  # Both left and right speakers slam simultaneously.

_CACHE_LOCK = threading.Lock()
_PLAY_SLOT = threading.Semaphore(2)


def cache_dir():
    return Path(os.getenv('XDG_CACHE_HOME', Path.home() / '.cache')) / 'homelet' / 'sfx'


def shatter_path(directory=None):
    root = Path(directory) if directory is not None else cache_dir()
    return root / f'vibe-shatter-{VERSION}.wav'


def _pan_gains(pan):
    """Equal-power stereo panning for pan in [-1, 1]."""
    angle = (max(-1., min(1., pan)) + 1.) * (math.pi / 4.)
    return math.cos(angle), math.sin(angle)


def synthesize_shatter():
    """Synthesize a simultaneous dual-impact sub-slam + wide stereo glass shatter."""
    total = int(SAMPLE_RATE * DURATION)
    left = array('f', [0.0]) * total
    right = array('f', [0.0]) * total
    tau = math.tau
    inv_rate = 1.0 / SAMPLE_RATE

    def add_impact(start_sec, pan, scale, seed, pitch_mul=1.0):
        rng = random.Random(seed)
        start = int(start_sec * SAMPLE_RATE)
        lg, rg = _pan_gains(pan)

        # 1. Massive sub-bass floor slam + cabinet thud (0..0.44s).
        sub_len = min(total - start, int(SAMPLE_RATE * 0.44))
        phase = 0.0
        body_p1 = body_p2 = 0.0
        prev_n = 0.0
        for i in range(sub_len):
            t = i * inv_rate
            freq = (29.0 + 138.0 * math.exp(-t * 27.0)) * pitch_mul
            phase += tau * freq * inv_rate
            env = (1.0 - math.exp(-t * 700.0)) * math.exp(-t * 6.2)
            sub = math.tanh(math.sin(phase) * 2.25) * env * 0.62

            body_p1 += tau * (164.0 * pitch_mul) * inv_rate
            body_p2 += tau * (292.0 / pitch_mul) * inv_rate
            body = (math.sin(body_p1) * 0.6 + math.sin(body_p2) * 0.4) * math.exp(-t * 34.0) * 0.28

            # Sharp brittle glass-fracture crack right at impact (first 65 ms).
            crack = 0.0
            if t < 0.065:
                n = rng.uniform(-1.0, 1.0)
                hp = n - prev_n * 0.88
                prev_n = n
                burst = math.exp(-t * 56.0) + 0.58 * math.exp(-((t - 0.015) / 0.008) ** 2)
                crack = hp * burst * 0.60

            sig = (sub + body + crack) * scale
            idx = start + i
            left[idx] += sig * lg
            right[idx] += sig * rg

        # 2. Bright initial fracture glass modes (ringing crack).
        crack_modes = (2680.0, 3540.0, 4690.0, 6120.0, 7850.0, 9640.0)
        for mode_hz in crack_modes:
            f = mode_hz * pitch_mul * rng.uniform(0.95, 1.05)
            delay = int(rng.uniform(0.0, 0.014) * SAMPLE_RATE)
            dur = min(total - start - delay, int(SAMPLE_RATE * rng.uniform(0.06, 0.14)))
            if dur <= 0:
                continue
            decay = rng.uniform(28.0, 48.0)
            amp = rng.uniform(0.055, 0.105) * scale
            mlg, mrg = _pan_gains(pan + rng.uniform(-0.35, 0.35))
            w = tau * f * inv_rate
            ph = rng.uniform(0.0, tau)
            base = start + delay
            for i in range(dur):
                t = i * inv_rate
                s = math.sin(ph + w * i) * math.exp(-t * decay) * amp
                idx = base + i
                left[idx] += s * mlg
                right[idx] += s * mrg

        # 3. Cascading glass shards & crystal tinkling bounces across stereo field.
        for k in range(30):
            if k < 13:
                offset = rng.uniform(0.008, 0.18)
                f1 = rng.uniform(2200.0, 7600.0)
                decay = rng.uniform(16.0, 34.0)
                amp = rng.uniform(0.052, 0.110) * scale
                s_pan = pan + rng.uniform(-0.55, 0.55)
            else:
                offset = rng.uniform(0.16, 0.88)
                f1 = rng.uniform(4200.0, 11800.0)
                decay = rng.uniform(22.0, 52.0)
                amp = rng.uniform(0.024, 0.066) * scale * (1.0 - offset * 0.55)
                s_pan = rng.uniform(-0.94, 0.94)
            base = start + int(offset * SAMPLE_RATE)
            dur = min(total - base, int(SAMPLE_RATE * min(0.20, 4.6 / decay)))
            if dur <= 0:
                continue
            f2 = f1 * rng.uniform(1.31, 1.67) + rng.uniform(40.0, 190.0)
            w1 = tau * f1 * inv_rate
            w2 = tau * f2 * inv_rate
            ph1 = rng.uniform(0.0, tau)
            ph2 = rng.uniform(0.0, tau)
            slg, srg = _pan_gains(s_pan)
            for i in range(dur):
                t = i * inv_rate
                attack = 1.0 if i > 10 else i * 0.1
                env = attack * math.exp(-t * decay) * amp
                click = rng.uniform(-0.35, 0.35) * math.exp(-t * 320.0) * amp if i < 160 else 0.0
                s = (0.62 * math.sin(ph1 + w1 * i) + 0.38 * math.sin(ph2 + w2 * i)) * env + click
                idx = base + i
                left[idx] += s * slg
                right[idx] += s * srg

    # Both speakers slam simultaneously with distinct L/R stereo character & shard scatter.
    add_impact(0.0, -0.74, 0.96, 20261226, pitch_mul=0.985)
    add_impact(SECOND_IMPACT_DELAY, 0.74, 0.96, 20261299, pitch_mul=1.015)

    fade_samples = int(SAMPLE_RATE * 0.09)
    fade_start = total - fade_samples
    pcm = array('h', [0]) * (total * 2)
    for i in range(total):
        fade = 1.0 if i < fade_start else (total - i) / fade_samples
        lv = math.tanh(left[i] * 1.12) * 0.88 * fade
        rv = math.tanh(right[i] * 1.12) * 0.88 * fade
        pcm[i * 2] = max(-32767, min(32767, int(round(lv * 32767))))
        pcm[i * 2 + 1] = max(-32767, min(32767, int(round(rv * 32767))))
    return pcm.tobytes()


def ensure_shatter_wav(directory=None):
    """Ensure the cached shatter WAV exists and return its path."""
    target = shatter_path(directory)
    if target.is_file() and target.stat().st_size > 44:
        return target
    with _CACHE_LOCK:
        if target.is_file() and target.stat().st_size > 44:
            return target
        target.parent.mkdir(parents=True, exist_ok=True)
        frames = synthesize_shatter()
        fd, temporary = tempfile.mkstemp(dir=target.parent, prefix='.vibe-shatter-', suffix='.wav')
        try:
            os.close(fd)
            with wave.open(temporary, 'wb') as wav:
                wav.setnchannels(2)
                wav.setsampwidth(2)
                wav.setframerate(SAMPLE_RATE)
                wav.writeframes(frames)
            os.replace(temporary, target)
        finally:
            Path(temporary).unlink(missing_ok=True)
    return target


def player_command(path, volume=0.84):
    volume = max(0.0, min(1.0, float(volume)))
    if shutil.which('pw-play'):
        return ['pw-play', '--media-role=Music', '--latency=15ms', f'--volume={volume:.2f}', str(path)]
    if shutil.which('paplay'):
        return ['paplay', '--latency-msec=20', f'--volume={round(65536 * volume)}',
                '--property=media.role=event', str(path)]
    return None


def play_shatter(volume=0.84, directory=None):
    """Play the cached stereo shatter impact asynchronously without blocking GTK."""
    if os.getenv('HOMELET_VIBE_MUTE'):
        return False
    path = shatter_path(directory)
    cmd = player_command(path, volume)
    if not cmd or not _PLAY_SLOT.acquire(blocking=False):
        return False

    def worker():
        try:
            if not path.is_file() or path.stat().st_size <= 44:
                ensure_shatter_wav(directory)
            subprocess.run(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=4,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            pass
        finally:
            _PLAY_SLOT.release()

    threading.Thread(target=worker, daemon=False).start()
    return True
