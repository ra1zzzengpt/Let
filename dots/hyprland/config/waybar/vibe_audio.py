"""Low-latency stereo loudness and bass envelopes from the output monitor, never an input."""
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


class Channel:
    """Remove DC/rumble, then apply a two-pole Butterworth low-pass at 130 Hz."""
    high = 1 - math.exp(-math.tau * 22 / RATE)
    k = math.tan(math.pi * 130 / RATE)
    norm = 1 / (1 + math.sqrt(2) * k + k*k)
    b = k*k * norm
    a1 = 2 * (k*k - 1) * norm
    a2 = (1 - math.sqrt(2) * k + k*k) * norm

    def __init__(self):
        self.dc = self.z1 = self.z2 = 0.

    def rms(self, samples):
        dc, z1, z2 = self.dc, self.z1, self.z2
        total = low = 0.
        for sample in samples:
            dc += self.high * (sample - dc)
            sample -= dc
            total += sample * sample
            x = self.b * sample
            y = x + z1
            z1, z2 = 2*x - self.a1*y + z2, x - self.a2*y
            low += y*y
        self.dc, self.z1, self.z2 = dc, z1, z2
        scale = 32768 * math.sqrt(len(samples))
        return math.sqrt(total) / scale, math.sqrt(low) / scale


class StereoMeter:
    def __init__(self):
        self.channels = Channel(), Channel()
        self.peak = .12
        self.levels = SILENCE

    def update(self, block):
        pcm = memoryview(block).cast('h')
        channels = [f.rms(pcm[i::2]) for i, f in enumerate(self.channels)]
        # A shared, slowly decaying reference preserves stereo balance. The
        # noise floor keeps quiet passages quiet instead of amplifying them.
        self.peak = max(.08, self.peak * .998, *(wide for wide, bass in channels))
        levels = []
        for previous, (wide, bass) in zip(self.levels, channels):
            # Vocals and cymbals move the cabinet too; leave headroom for kicks.
            drive = .72 * wide + .42 * bass
            target = min(1., (max(0., drive - .001) / self.peak) ** .82)
            value = previous + (target - previous) * (.96 if target > previous else .29)
            levels.append(value if value > .003 else 0.)
        self.levels = tuple(levels)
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

    def levels(self, now):
        stamp, levels = self.latest
        return levels if now - stamp < .15 else SILENCE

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
                        self.latest = (time.monotonic(), bass.update(block))
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=.5)
                except subprocess.TimeoutExpired:
                    proc.kill()
