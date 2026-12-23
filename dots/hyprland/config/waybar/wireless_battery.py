"""One Waybar sample: BlueZ, kernel peripheral batteries and optional G435 LIGHTSPEED."""
import fcntl
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time

from gi.repository import GLib
import bluetooth_status as bluez


def read(path):
    try:
        return path.read_text().strip()
    except (OSError, UnicodeError):
        return ''


def peripherals(power=Path('/sys/class/power_supply')):
    result = {}
    headphones = False
    try:
        objects = bluez.call('/', 'org.freedesktop.DBus.ObjectManager', 'GetManagedObjects', timeout=2000).unpack()[0]
        for dev in bluez.unpack_devices(objects)['devices']:
            if not dev['connected']:
                continue
            if dev['icon'] in ('audio-headphones', 'audio-headset'):
                headphones = True
            if dev['battery'] is not None:
                result[dev['address'].lower()] = (dev['name'], dev['battery'])
    except GLib.Error:
        pass  # no BlueZ service
    for dev in power.glob('*'):
        if read(dev/'scope') != 'Device' or read(dev/'present') == '0':
            continue
        level = read(dev/'capacity')
        if re.fullmatch(r'\d{1,3}', level) and int(level) <= 100:
            serial = read(dev/'serial_number') or dev.name
            result.setdefault(serial.lower(), (read(dev/'model_name') or dev.name, int(level)))
    return list(result.values()), headphones


def query(executable):
    try:
        proc = subprocess.run([executable, '--once'], capture_output=True, text=True, timeout=12)
        match = re.search(r'\b(\d{1,3})%', proc.stdout)
        if proc.returncode == 0 and match and int(match[1]) <= 100:
            return int(match[1]), ''
        if 'permission' in proc.stderr.lower():
            return None, 'Check G435 udev rule; reconnect receiver'
    except (OSError, UnicodeError, subprocess.SubprocessError):
        pass
    return None, 'No reading · check power and receiver permissions'


def cached_sample(stream, now):
    try:
        saved = json.load(stream)
        level, age = saved['level'], now - int(saved['stamp'])
        if level is not None and (type(level) is not int or not 0 <= level <= 100):
            return None
        if 0 <= age < (900 if level is not None else 120):
            return level, str(saved['note'])
    except (ValueError, TypeError, KeyError, OverflowError):
        pass
    return None


def sample(card, cache, executable, now):
    # Multiple Waybar outputs share the same lock and last attempt, even on failure.
    with cache.open('a+') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        stream.seek(0)
        saved = cached_sample(stream, now)
        if saved is not None:
            return saved
        # The Realtek bridge briefly interrupts both audio directions on query.
        status = list(card.glob('pcm*/sub*/status'))
        if not status or any(read(s) != 'closed' for s in status):
            return None, 'Waiting for playback and microphone to close'
        level, note = query(executable)
        if level is not None:
            note = time.strftime('estimated at %H:%M', time.localtime(now))
        stream.seek(0)
        stream.truncate()
        json.dump(dict(stamp=now, level=level, note=note), stream)
        return level, note


G435_IDS = ('046d:0acb', '046d:0adf')


def g435_output(data):
    """Only offer the shortcut for a known USB receiver, not a Bluetooth namesake."""
    outputs = [row for row in data['outputs'] if row.get('usb_id') in G435_IDS]
    if data['default'] in outputs:
        return data['default']
    return outputs[0] if len(outputs) == 1 else None


def g435_card(sound=Path('/proc/asound')):
    for usb in sound.glob('card*/usbid'):
        if read(usb).lower() in G435_IDS:
            return usb.parent
    return None


def g435(sound=Path('/proc/asound'), *, cache_only=False):
    card = g435_card(sound)
    if card is None:
        return None
    tool = shutil.which('g435-tray')
    if not tool:
        return None, 'Install logitech-g435-battery-bin (AUR) and reconnect receiver'
    try:
        cache = Path(os.environ['XDG_RUNTIME_DIR']) / 'let-g435.json'
        if cache_only:
            # Opening the card must never initiate an audio-interrupting USB query.
            with cache.open() as stream:
                fcntl.flock(stream, fcntl.LOCK_SH)
                return cached_sample(stream, int(time.time())) or (None, 'No recent reading')
        return sample(card, cache, tool, int(time.time()))
    except (OSError, KeyError):
        return None, 'Runtime cache unavailable'


def render(devices, headset, headphones=False):
    lines, labels, values = [], [], []
    if headset is not None:
        level, note = headset
        text = '—' if level is None else f'{level}%'
        labels.append(' ' + text)
        lines.append(f'G435 · {text} · {note}')
        if level is not None:
            # Only a successful sample confirms the radio link, not the USB receiver.
            headphones = True
            values.append(level)
    elif headphones:
        labels.append('')
        lines.append('Bluetooth headphones connected')
    if devices:
        lowest = min(level for _, level in devices)
        labels.append(f' {lowest}%')
        values.append(lowest)
        lines.extend(f'{html.escape(name)} · {level}%' for name, level in devices)
    style = 'unknown' if not values else 'critical' if min(values) <= 15 else 'normal'
    return {'text': '  '.join(labels), 'tooltip': '\n'.join(lines),
            'class': [style, 'connected'] if headphones else style}


if __name__ == '__main__':
    devices, headphones = peripherals()
    print(json.dumps(render(devices, g435(), headphones), ensure_ascii=False))
