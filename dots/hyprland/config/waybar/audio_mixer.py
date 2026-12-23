"""Playback and capture controls through PipeWire's PulseAudio API."""
import json
import math
import os
import subprocess


def run(*args):
    try:
        result = subprocess.run(['pactl', *args], text=True, capture_output=True, timeout=5,
                                env=dict(os.environ, LC_ALL='C.UTF-8'))
    except (OSError, subprocess.SubprocessError):
        raise RuntimeError('Audio service is unavailable or timed out.') from None
    if result.returncode:
        raise RuntimeError('Audio device or application is no longer available. Try again after refresh.')
    return result.stdout


def volume(channels):
    values = [float(value['value']) / 65536 * 100 for value in (channels or {}).values() if isinstance(value, dict) and 'value' in value]
    return round(sum(values) / len(values)) if values else None


def usb_id(properties):
    # PipeWire prefixes the two USB IDs with 0x; PulseAudio does not.
    return ':'.join(str(properties.get(key, '')).lower().removeprefix('0x')
                    for key in ('device.vendor.id', 'device.product.id'))


def normalize(info, sinks, streams, *, capture=False):
    endpoint = 'source' if capture else 'sink'
    if capture:
        sinks = [s for s in sinks if not s['name'].endswith('.monitor') and
                 (s.get('properties') or {}).get('device.class') != 'monitor']

    outputs = [dict(index=int(s['index']), name=s['name'], title=s.get('description') or s['name'],
                    usb_id=usb_id(s.get('properties') or {}), sample_spec=s.get('sample_specification'),
                    volume=volume(s.get('volume')), mute=bool(s.get('mute')), state=s.get('state', 'UNKNOWN')) for s in sinks]
    if capture:
        for row, source in zip(outputs, sinks):
            props = source.get('properties') or {}
            names = [row['name'], row['title'], props.get('device.product.name'), props.get('device.vendor.name')]
            row['fifine'] = row['usb_id'] == '3142:a010' or any('fifine' in str(n).casefold() for n in names)
    apps = []
    for stream in streams:
        props = stream.get('properties') or {}
        if capture and not any(str(row['index']) == str(stream.get('source')) for row in outputs):
            continue
        apps.append(dict(index=int(stream['index']), **{endpoint: int(stream[endpoint])},
                         name=props.get('application.name') or props.get('application.process.binary') or stream.get('name') or 'Application',
                         title=props.get('media.name') or stream.get('name') or ('Capture' if capture else 'Playback'),
                         icon=props.get('application.icon_name') or 'audio-x-generic',
                         volume=volume(stream.get('volume')), mute=bool(stream.get('mute')),
                         writable=bool(stream.get('has_volume', True) and stream.get('volume_writable', True))))
    apps.sort(key=lambda row: (row['name'].casefold(), row['index']))
    default = next((row for row in outputs if row['name'] == info.get('default_' + endpoint + '_name')), None)
    return dict(outputs=outputs, apps=apps, default=default)


def snapshot():
    return normalize(json.loads(run('--format=json', 'info')), json.loads(run('--format=json', 'list', 'sinks')),
                     json.loads(run('--format=json', 'list', 'sink-inputs')))


def input_snapshot():
    return normalize(json.loads(run('--format=json', 'info')), json.loads(run('--format=json', 'list', 'sources')),
                     json.loads(run('--format=json', 'list', 'source-outputs')), capture=True)


def set_input(name):
    if name not in {row['name'] for row in input_snapshot()['outputs']}:
        raise ValueError('Microphone disconnected. Select another input.')
    # Do not reroute existing recordings behind the user's back.
    run('set-default-source', target('source', name))


def target(kind, ident):
    if kind not in ('sink', 'sink-input', 'source', 'source-output'):
        raise ValueError('Unknown audio target')
    if kind in ('sink-input', 'source-output'):
        if isinstance(ident, bool) or not str(ident).isdigit():
            raise ValueError('Invalid audio stream')
    elif not ident or str(ident).startswith('-'):
        raise ValueError('Invalid audio device')
    return str(ident)


def set_volume(kind, ident, value):
    value = float(value)
    if not math.isfinite(value) or not 0 <= value <= 150:
        raise ValueError('Volume must be between 0 and 150%')
    run('set-' + kind + '-volume', target(kind, ident), f'{round(value)}%')


def set_mute(kind, ident, muted):
    run('set-' + kind + '-mute', target(kind, ident), '1' if muted else '0')


def set_output(name, move_apps):
    data = snapshot()
    if name not in {row['name'] for row in data['outputs']}:
        raise ValueError('Output disconnected. Select another device.')
    run('set-default-sink', target('sink', name))
    if move_apps:
        old = data['default']
        failures = 0
        for row in data['apps']:
            if old and row['sink'] == old['index']:
                try:
                    run('move-sink-input', str(row['index']), name)
                except RuntimeError:
                    failures += 1
        if failures:
            raise RuntimeError('Output changed, but some applications could not be moved. They may have stopped playing.')
