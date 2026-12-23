"""Output and playback-stream controls through PipeWire's PulseAudio API."""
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


def normalize(info, sinks, streams):
    outputs = [dict(index=int(s['index']), name=s['name'], title=s.get('description') or s['name'],
                    usb_id=usb_id(s.get('properties') or {}), sample_spec=s.get('sample_specification'),
                    volume=volume(s.get('volume')), mute=bool(s.get('mute')), state=s.get('state', 'UNKNOWN')) for s in sinks]
    apps = []
    for stream in streams:
        props = stream.get('properties') or {}
        apps.append(dict(index=int(stream['index']), sink=int(stream['sink']),
                         name=props.get('application.name') or props.get('application.process.binary') or stream.get('name') or 'Application',
                         title=props.get('media.name') or stream.get('name') or 'Playback',
                         icon=props.get('application.icon_name') or 'audio-x-generic',
                         volume=volume(stream.get('volume')), mute=bool(stream.get('mute')),
                         writable=bool(stream.get('has_volume', True) and stream.get('volume_writable', True))))
    apps.sort(key=lambda row: (row['name'].casefold(), row['index']))
    default = next((row for row in outputs if row['name'] == info.get('default_sink_name')), None)
    return dict(outputs=outputs, apps=apps, default=default)


def snapshot():
    return normalize(json.loads(run('--format=json', 'info')), json.loads(run('--format=json', 'list', 'sinks')),
                     json.loads(run('--format=json', 'list', 'sink-inputs')))


def target(kind, ident):
    if kind not in ('sink', 'sink-input'):
        raise ValueError('Unknown audio target')
    if kind == 'sink-input':
        if isinstance(ident, bool) or not str(ident).isdigit():
            raise ValueError('Invalid playback stream')
    elif not ident or str(ident).startswith('-'):
        raise ValueError('Invalid audio output')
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
