"""BlueZ state and PulseAudio-compatible Bluetooth audio profiles."""
import json
import os
import subprocess
from gi.repository import Gio, GLib

ADAPTER = 'org.bluez.Adapter1'
DEVICE = 'org.bluez.Device1'


def bus():
    return Gio.bus_get_sync(Gio.BusType.SYSTEM, None)


def call(path, interface, method, parameters=None, timeout=8000):
    return bus().call_sync('org.bluez', path, interface, method, parameters, None,
                           Gio.DBusCallFlags.NONE, timeout, None)


def unpack_devices(objects):
    adapters = []
    devices = []
    for path, interfaces in objects.items():
        if ADAPTER in interfaces:
            p = interfaces[ADAPTER]
            adapters.append(dict(path=path, name=p.get('Alias', 'Bluetooth'), powered=p.get('Powered', False), address=p.get('Address', '')))
        if DEVICE in interfaces:
            p = interfaces[DEVICE]
            battery = interfaces.get('org.bluez.Battery1', {}).get('Percentage')
            devices.append(dict(path=path, adapter=p.get('Adapter'), name=p.get('Alias') or p.get('Name') or p.get('Address', 'Device'),
                                address=p.get('Address', ''), icon=p.get('Icon') or 'bluetooth', connected=p.get('Connected', False),
                                paired=p.get('Paired', False), trusted=p.get('Trusted', False), blocked=p.get('Blocked', False),
                                battery=battery if isinstance(battery, int) and 0 <= battery <= 100 else None, rssi=p.get('RSSI')))
    devices.sort(key=lambda d: (not d['connected'], not d['paired'], d['name'].casefold()))
    return dict(adapters=adapters, devices=devices)


def audio_cards(cards):
    result = {}
    for card in cards:
        props = card.get('properties') or {}
        address = props.get('api.bluez5.address') or props.get('device.string')
        if not address and str(card.get('name', '')).startswith('bluez_card.'):
            address = card['name'].removeprefix('bluez_card.').replace('_', ':')
        if not address:
            continue
        profiles = card.get('profiles') or {}
        if isinstance(profiles, list):
            profiles = {p['name']: p for p in profiles if 'name' in p}
        options = [(name, value.get('description', name)) for name, value in profiles.items()
                   if name != 'off' and value.get('available') not in ('no', False)]
        active = card.get('active_profile')
        if isinstance(active, dict):
            active = active.get('name')
        result[str(address).upper()] = dict(name=card['name'], active=active, options=options)
    return result


def snapshot():
    objects = call('/', 'org.freedesktop.DBus.ObjectManager', 'GetManagedObjects').unpack()[0]
    result = unpack_devices(objects)
    result['audio'] = {}
    try:
        response = subprocess.run(['pactl', '--format=json', 'list', 'cards'], capture_output=True, text=True, timeout=4,
                                  env=dict(os.environ, LC_ALL='C.UTF-8'))
        if response.returncode == 0:
            result['audio'] = audio_cards(json.loads(response.stdout))
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return result


def power(adapter, enabled):
    call(adapter, 'org.freedesktop.DBus.Properties', 'Set', GLib.Variant('(ssv)', (ADAPTER, 'Powered', GLib.Variant('b', enabled))))


def connect(path):
    call(path, DEVICE, 'Connect', timeout=25000)


def disconnect(path):
    call(path, DEVICE, 'Disconnect', timeout=12000)


def forget(row):
    call(row['adapter'], ADAPTER, 'RemoveDevice', GLib.Variant('(o)', (row['path'],)))


def set_profile(card, profile):
    # Revalidate against live audio state; do not apply a stale menu to another card.
    data = snapshot()
    entry = next((entry for entry in data['audio'].values() if entry['name'] == card), None)
    if entry is None or profile not in dict(entry['options']):
        raise ValueError('This audio profile is no longer available. Refresh and try again.')
    try:
        result = subprocess.run(['pactl', 'set-card-profile', card, profile], capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        raise RuntimeError('Audio service unavailable or profile change timed out.') from None
    if result.returncode:
        raise RuntimeError('Could not switch the audio profile.')
