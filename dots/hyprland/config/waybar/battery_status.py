"""UPower estimates and hardware-supported power profiles; no polling when closed."""
import math
from gi.repository import Gio, GLib

UP = 'org.freedesktop.UPower'
ROOT = '/org/freedesktop/UPower'
DEVICE = UP + '.Device'
PROFILES = [(UP + '.PowerProfiles', ROOT + '/PowerProfiles'), ('net.hadess.PowerProfiles', '/net/hadess/PowerProfiles')]
STATES = {0:'Unknown', 1:'Charging', 2:'Discharging', 3:'Empty', 4:'Fully charged', 5:'Charging paused', 6:'Discharging paused'}


def call(service, path, interface, method, params=None):
    return Gio.bus_get_sync(Gio.BusType.SYSTEM, None).call_sync(service, path, interface, method, params, None,
                                                              Gio.DBusCallFlags.NONE, 5000, None)


def properties(service, path, interface):
    return call(service, path, 'org.freedesktop.DBus.Properties', 'GetAll', GLib.Variant('(s)', (interface,))).unpack()[0]


def number(value, positive=False):
    if isinstance(value, bool):
        return None
    try:
        value = float(value)
    except (ValueError, TypeError):
        return None
    return value if math.isfinite(value) and (value > 0 if positive else value >= 0) else None


def duration(seconds):
    seconds = number(seconds, positive=True)
    if seconds is None:
        return None
    minutes = max(1, round(seconds / 60))
    hours, minutes = divmod(minutes, 60)
    return f'{hours} h {minutes:02} min' if hours else f'{minutes} min'


def normalize(display, batteries, on_battery):
    present = bool(display.get('IsPresent')) and display.get('Type') in (2, 3)
    percentage = number(display.get('Percentage')) if present else None
    if percentage is not None:
        percentage = min(100, percentage)
    state = int(display.get('State') or 0)
    rate = number(display.get('EnergyRate'), positive=True)
    energy = number(display.get('Energy'))
    full = number(display.get('EnergyFull'), positive=True)
    seconds = number(display.get('TimeToEmpty' if state == 2 else 'TimeToFull'), positive=True) if state in (1, 2) else None
    estimated = False
    if seconds is None and state in (1, 2) and rate and energy is not None:
        remaining = energy if state == 2 else full - energy if full is not None else None
        if remaining is not None and remaining > 0:
            seconds = remaining / rate * 3600
            estimated = True
    health_full = sum(number(p.get('EnergyFull'), positive=True) or 0 for p in batteries)
    health_design = sum(number(p.get('EnergyFullDesign'), positive=True) or 0 for p in batteries)
    # Do not combine a missing measurement with another battery's denominator.
    complete = batteries and all(number(p.get('EnergyFull'), True) and number(p.get('EnergyFullDesign'), True) for p in batteries)
    health = min(100, health_full / health_design * 100) if complete and health_design else None
    if health is None:
        health = number(display.get('Capacity'), positive=True)
        if health is not None:
            health = min(100, health)
    return dict(present=present, percentage=percentage, state=state, status=STATES.get(state, 'Unknown'), rate=rate,
                energy=energy, full=full, health=health, time=duration(seconds), estimated=estimated,
                on_battery=bool(on_battery), batteries=batteries)


def power_profiles():
    for service, path in PROFILES:
        try:
            data = properties(service, path, service)
            if 'ActiveProfile' not in data:
                continue
            return dict(service=service, path=path, active=data['ActiveProfile'],
                        available=[p['Profile'] for p in data.get('Profiles', []) if p.get('Profile')],
                        degraded=data.get('PerformanceDegraded') or '', inhibited=data.get('PerformanceInhibited') or '',
                        holds=len(data.get('ActiveProfileHolds') or []))
        except GLib.Error:
            continue
    return None


def snapshot():
    result = {'battery':None, 'profiles':power_profiles(), 'error':None}
    try:
        display_path = call(UP, ROOT, UP, 'GetDisplayDevice').unpack()[0]
        display = properties(UP, display_path, DEVICE)
        daemon = properties(UP, ROOT, UP)
        paths = call(UP, ROOT, UP, 'EnumerateDevices').unpack()[0]
        batteries = []
        for path in paths:
            data = properties(UP, path, DEVICE)
            if data.get('Type') == 2 and data.get('PowerSupply') and data.get('IsPresent'):
                # Exclude serial numbers and unrelated peripheral batteries from the panel.
                batteries.append({key:data.get(key) for key in ('Model', 'NativePath', 'Energy', 'EnergyFull', 'EnergyFullDesign',
                                    'Voltage', 'ChargeCycles', 'Temperature', 'ChargeThresholdEnabled', 'ChargeStartThreshold', 'ChargeEndThreshold')})
        result['battery'] = normalize(display, batteries, daemon.get('OnBattery'))
    except GLib.Error:
        result['error'] = 'Battery data unavailable · UPower service is not responding'
    return result


def set_profile(profile):
    data = power_profiles()
    if data is None:
        raise RuntimeError('Power profiles service is unavailable.')
    if profile not in ('power-saver', 'balanced', 'performance') or profile not in data['available']:
        raise ValueError('This power profile is not supported on this device.')
    if profile == 'performance' and data['inhibited']:
        raise ValueError('Performance mode is temporarily unavailable: ' + data['inhibited'])
    try:
        call(data['service'], data['path'], 'org.freedesktop.DBus.Properties', 'Set',
             GLib.Variant('(ssv)', (data['service'], 'ActiveProfile', GLib.Variant('s', profile))))
    except GLib.Error:
        raise RuntimeError('Could not change the power profile. Check service permissions and try again.') from None
    current = power_profiles()
    if not current or current['active'] != profile:
        raise RuntimeError('The system did not retain this profile. Another power-management policy may be active.')
