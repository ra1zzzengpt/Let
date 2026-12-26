"""Low-latency stereo loudness, 3-band energy, and kick transients from output monitor."""
import math
import os
import re
import select
import subprocess
import threading
import time

RATE = 48000
FRAMES = 768  # 16 ms of audio, two native-endian signed shorts per frame.
SILENCE = (0., 0.)
SILENCE_BANDS = ((0., 0., 0., 0.), (0., 0., 0., 0.))


class Channel:
    """Remove DC/rumble, split into sub-bass (<130 Hz), mid, and high (>2.2 kHz)."""
    high = 1 - math.exp(-math.tau * 22 / RATE)
    mid_alpha = 1 - math.exp(-math.tau * 2200 / RATE)
    k = math.tan(math.pi * 130 / RATE)
    norm = 1 / (1 + math.sqrt(2) * k + k * k)
    b = k * k * norm
    a1 = 2 * (k * k - 1) * norm
    a2 = (1 - math.sqrt(2) * k + k * k) * norm

    def __init__(self):
        self.dc = self.z1 = self.z2 = self.mid_lp = 0.

    def analyze(self, samples):
        dc, z1, z2, mid_lp = self.dc, self.z1, self.z2, self.mid_lp
        high_c, mid_c = self.high, self.mid_alpha
        b, a1, a2 = self.b, self.a1, self.a2
        total = low = mid = treble = 0.
        for sample in samples:
            dc += high_c * (sample - dc)
            sample -= dc
            total += sample * sample
            x = b * sample
            y = x + z1
            z1, z2 = 2 * x - a1 * y + z2, x - a2 * y
            low += y * y
            mid_lp += mid_c * (sample - mid_lp)
            m = mid_lp - y
            h = sample - mid_lp
            mid += m * m
            treble += h * h
        self.dc, self.z1, self.z2, self.mid_lp = dc, z1, z2, mid_lp
        scale = 32768 * math.sqrt(len(samples))
        return (math.sqrt(total) / scale, math.sqrt(low) / scale,
                math.sqrt(mid) / scale, math.sqrt(treble) / scale)

    def rms(self, samples):
        wide, low, _, _ = self.analyze(samples)
        return wide, low


class StereoMeter:
    def __init__(self):
        self.channels = Channel(), Channel()
        self.peak = .12
        self.high_peak = .05
        self.levels = SILENCE
        self.bands = SILENCE_BANDS
        self._bass_avg = [0., 0.]

    def update(self, block):
        pcm = memoryview(block).cast('h')
        channels = [f.analyze(pcm[i::2]) for i, f in enumerate(self.channels)]
        # A shared, slowly decaying reference preserves stereo balance. The
        # noise floor keeps quiet passages quiet instead of amplifying them.
        self.peak = max(.08, self.peak * .998, *(wide for wide, _, _, _ in channels))
        self.high_peak = max(.03, self.high_peak * .996, *(hi for _, _, _, hi in channels))
        levels = []
        bands = []
        for idx, (previous, prev_band, (wide, bass, mid, hi)) in enumerate(
                zip(self.levels, self.bands, channels)):
            # Vocals and cymbals move the cabinet too; leave headroom for kicks.
            drive = .72 * wide + .42 * bass
            target = min(1., (max(0., drive - .001) / self.peak) ** .82)
            value = previous + (target - previous) * (.96 if target > previous else .29)
            levels.append(value if value > .003 else 0.)

            bass_t = min(1., (max(0., bass - .0008) / (self.peak * .82)) ** .78)
            mid_t = min(1., (max(0., mid - .0008) / (self.peak * .78)) ** .84)
            hi_t = min(1., (max(0., hi - .0004) / self.high_peak) ** .85)

            p_bass, p_mid, p_hi, p_kick = prev_band
            b_val = p_bass + (bass_t - p_bass) * (.96 if bass_t > p_bass else .25)
            m_val = p_mid + (mid_t - p_mid) * (.92 if mid_t > p_mid else .30)
            h_val = p_hi + (hi_t - p_hi) * (.95 if hi_t > p_hi else .38)

            # Detect punchy bass transients so kicks visibly slam the cabinets.
            avg = self._bass_avg[idx]
            spike = max(0., bass_t - avg)
            self._bass_avg[idx] = avg * .86 + bass_t * .14
            kick_hit = min(1., spike * 2.5) if (bass_t > .32 and spike > .11) else 0.
            k_val = max(kick_hit, p_kick * .72)

            bands.append((
                b_val if b_val > .003 else 0.,
                m_val if m_val > .003 else 0.,
                h_val if h_val > .003 else 0.,
                k_val if k_val > .005 else 0.,
            ))
        self.levels = tuple(levels)
        self.bands = tuple(bands)
        return self.levels


def default_monitor():
    try:
        name = subprocess.check_output(['pactl', 'get-default-sink'], stderr=subprocess.DEVNULL,
                                       timeout=2, text=True).strip()
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None
    return name + '.monitor' if re.fullmatch(r'[A-Za-z0-9_.:-]+', name) else None


class OutputMonitor:
    def __init__(self):
        self.closed = threading.Event()
        self.source = None
        self.latest = (0., SILENCE)
        self.latest_bands = (0., SILENCE_BANDS)

    def levels(self, now):
        stamp, levels = self.latest
        return levels if now - stamp < .15 else SILENCE

    def bands(self, now):
        stamp, bands = self.latest_bands
        return bands if now - stamp < .15 else SILENCE_BANDS

    def run(self):
        # The metadata worker refreshes the output name. Never let a stalled
        # player or a slow pactl call block this stream or build up a frame queue.
        while not self.closed.is_set():
            source = self.source
            if not source:
                self.closed.wait(.1)
                continue
            try:
                self.capture(source)
            except OSError:
                pass
            self.latest = (0., SILENCE)
            self.latest_bands = (0., SILENCE_BANDS)
            if self.source == source:
                self.closed.wait(1)

    def capture(self, source):
        args = ['parec', '--device=' + source, '--raw', '--format=s16ne', f'--rate={RATE}',
                '--channels=2', '--channel-map=front-left,front-right', '--latency-msec=16',
                '--process-time-msec=8', '--client-name=Let Vibe']
        bass = StereoMeter()
        pending = b''
        with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
            try:
                while not self.closed.is_set() and source == self.source:
                    if not select.select([proc.stdout], [], [], .1)[0]:
                        continue
                    chunk = os.read(proc.stdout.fileno(), 8192)
                    if not chunk:
                        break
                    pending += chunk
                    while len(pending) >= FRAMES * 4:
                        block, pending = pending[:FRAMES * 4], pending[FRAMES * 4:]
                        now = time.monotonic()
                        levels = bass.update(block)
                        self.latest = (now, levels)
                        self.latest_bands = (now, bass.bands)
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=.5)
                except subprocess.TimeoutExpired:
                    proc.kill()
