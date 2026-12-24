#!/usr/bin/env python3
"""Live Waybar microphone activity indicator (green when in use, red when idle)."""
import argparse
import html
import json
import os
import select
import signal
import subprocess
import sys
import time

ENV = dict(os.environ, LC_ALL='C.UTF-8')


def _pactl(*args):
    result = subprocess.run(
        ['pactl', *args],
        text=True,
        capture_output=True,
        timeout=5,
        env=ENV,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or 'pactl failed')
    return result.stdout


def _is_monitor_source(source):
    name = str(source.get('name') or '')
    props = source.get('properties') or {}
    return name.endswith('.monitor') or props.get('device.class') == 'monitor'


def _is_peak_probe(stream):
    props = stream.get('properties') or {}
    media_name = str(props.get('media.name') or stream.get('name') or '').casefold()
    app_id = str(props.get('application.id') or '').casefold()
    return 'peak detect' in media_name or app_id in ('org.pulseaudio.pavucontrol', 'com.saivert.pwvucontrol') and 'peak' in media_name


def _app_name(stream):
    props = stream.get('properties') or {}
    return str(
        props.get('application.name')
        or props.get('application.process.binary')
        or stream.get('name')
        or 'Application'
    ).strip()


def evaluate(info, sources, source_outputs):
    """Build Waybar JSON payload from PipeWire/PulseAudio JSON dumps."""
    real_sources = [s for s in (sources or []) if not _is_monitor_source(s)]
    by_index = {str(s.get('index')): s for s in real_sources if s.get('index') is not None}
    default_name = (info or {}).get('default_source_name')
    default_source = next((s for s in real_sources if s.get('name') == default_name), None)
    if default_source is None and real_sources:
        default_source = real_sources[0]

    active_apps = []
    muted_apps = []
    for stream in source_outputs or []:
        src = by_index.get(str(stream.get('source')))
        if src is None:
            continue
        if bool(stream.get('corked', False)) or _is_peak_probe(stream):
            continue
        name = _app_name(stream)
        if bool(src.get('mute', False)) or bool(stream.get('mute', False)):
            if name not in muted_apps:
                muted_apps.append(name)
        else:
            if name not in active_apps:
                active_apps.append(name)

    running_unmuted = [
        s for s in real_sources
        if not bool(s.get('mute', False)) and str(s.get('state') or '').upper() == 'RUNNING'
    ]

    def _fmt_apps(names):
        if len(names) <= 3:
            return ', '.join(names)
        return ', '.join(names[:3]) + f' +{len(names) - 3}'

    if active_apps or running_unmuted:
        if active_apps:
            tip = f'Microphone active · {_fmt_apps(active_apps)}'
        else:
            src_desc = running_unmuted[0].get('description') or running_unmuted[0].get('name') or 'Microphone'
            tip = f'Microphone active · {src_desc}'
        return {
            'text': '●',
            'class': 'active',
            'tooltip': html.escape(tip),
        }

    default_muted = bool(default_source and default_source.get('mute', False))
    if default_muted:
        tip = 'Microphone muted'
        if muted_apps:
            tip += f' · {_fmt_apps(muted_apps)} listening'
    elif default_source:
        src_desc = default_source.get('description') or default_source.get('name') or 'Microphone'
        tip = f'Microphone idle · {src_desc}'
    else:
        tip = 'Microphone idle'

    return {
        'text': '●',
        'class': 'idle',
        'tooltip': html.escape(tip),
    }


def query():
    try:
        info = json.loads(_pactl('--format=json', 'info'))
        sources = json.loads(_pactl('--format=json', 'list', 'sources'))
        outputs = json.loads(_pactl('--format=json', 'list', 'source-outputs'))
        return evaluate(info, sources, outputs)
    except (OSError, ValueError, RuntimeError):
        return {
            'text': '●',
            'class': 'idle',
            'tooltip': 'Microphone status unavailable',
        }


def watch():
    stop = [False]

    def handle_signal(*_):
        stop[0] = True

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)

    last_line = None

    def emit():
        nonlocal last_line
        line = json.dumps(query(), ensure_ascii=False)
        if line != last_line:
            print(line, flush=True)
            last_line = line

    emit()
    while not stop[0]:
        try:
            proc = subprocess.Popen(
                ['pactl', 'subscribe'],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1,
                env=ENV,
            )
        except OSError:
            time.sleep(2.0)
            emit()
            continue

        try:
            pending_at = None
            fd = proc.stdout.fileno()
            while not stop[0]:
                timeout = 0.12 if pending_at is not None else 5.0
                ready, _, _ = select.select([fd], [], [], timeout)
                if ready:
                    line = proc.stdout.readline()
                    if not line:
                        break
                    lower = line.lower()
                    if 'source' in lower or 'server' in lower:
                        if pending_at is None:
                            pending_at = time.monotonic() + 0.10
                if pending_at is not None and time.monotonic() >= pending_at:
                    pending_at = None
                    emit()
                elif not ready:
                    # Periodic safety sync in case a native PipeWire state transition
                    # completed without emitting a PulseAudio source event.
                    emit()
        finally:
            try:
                proc.terminate()
                proc.wait(timeout=2)
            except (OSError, subprocess.SubprocessError):
                proc.kill()
        if not stop[0]:
            time.sleep(1.0)
            emit()


def main(argv=None):
    parser = argparse.ArgumentParser(description='Waybar microphone activity indicator')
    parser.add_argument('--once', action='store_true', help='Print a single JSON payload and exit')
    args = parser.parse_args(argv)
    if args.once:
        print(json.dumps(query(), ensure_ascii=False))
        return 0
    watch()
    return 0


if __name__ == '__main__':
    sys.exit(main())
