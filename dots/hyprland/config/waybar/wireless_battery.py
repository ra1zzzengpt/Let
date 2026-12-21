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


def sample(card, cache, executable, now):
    # Multiple Waybar outputs share the same lock and last attempt, even on failure.
    with cache.open('a+') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        stream.seek(0)
        try:
            saved = json.load(stream)
            level, stamp = saved['level'], int(saved['stamp'])
            if (level is not None and (type(level) is not int or not 0 <= level <= 100)) or not 0 <= now-stamp < 900:
                raise ValueError
            if level is not None or now-stamp < 120:
                return level, str(saved['note'])
        except (ValueError, TypeError, KeyError):
            pass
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


def g435(sound=Path('/proc/asound')):
    for usb in sound.glob('card*/usbid'):
        if read(usb).lower() not in ('046d:0acb', '046d:0adf'):
            continue
        tool = shutil.which('g435-tray')
        if not tool:
            return None, 'Install logitech-g435-battery-bin (AUR) and reconnect receiver'
        try:
            cache = Path(os.environ['XDG_RUNTIME_DIR']) / 'let-g435.json'
            return sample(usb.parent, cache, tool, int(time.time()))
        except (OSError, KeyError):
            return None, 'Runtime cache unavailable'
    return None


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
