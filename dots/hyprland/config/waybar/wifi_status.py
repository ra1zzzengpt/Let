"""Bounded NetworkManager queries and Wi-Fi actions, without exposing secrets."""
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import time
from connections import fields

ENV = dict(os.environ, LC_ALL='C.UTF-8', LANGUAGE='en')


def run(args, password=None):
    try:
        result = subprocess.run(['nmcli', *args], input=password, text=True, capture_output=True,
                                env=ENV, timeout=32 if '--wait' in args else 8)
    except (OSError, subprocess.SubprocessError):
        raise RuntimeError('NetworkManager is unavailable or the request timed out.') from None
    if result.returncode:
        raise RuntimeError('Could not complete the request. Check the password, adapter or saved network profile.')
    return result.stdout.strip()


def networks(output):
    strongest = {}
    for line in output.splitlines():
        row = fields(line)
        if len(row) != 9 or not row[1]:
            continue
        active, ssid, signal, security, bssid, device, frequency, channel, rate = row
        try:
            signal = max(0, min(100, int(signal)))
        except ValueError:
            continue
        entry = dict(active=active == '*', ssid=ssid, signal=signal, security=security or 'Open',
                     bssid=bssid, device=device, frequency=frequency, channel=channel, rate=rate)
        key = (device, ssid, security)
        previous = strongest.get(key)
        if previous is None or (entry['active'], signal) > (previous['active'], previous['signal']):
            strongest[key] = entry
    return sorted(strongest.values(), key=lambda row: (not row['active'], -row['signal'], row['ssid'].casefold()))


def details(output):
    result = {}
    for line in output.splitlines():
        row = fields(line)
        if len(row) >= 2:
            result[row[0]] = ':'.join(row[1:])
    return result


def counters(device):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+', device):
        return None
    try:
        root = Path('/sys/class/net') / device / 'statistics'
        return (time.monotonic(), int((root / 'rx_bytes').read_text()), int((root / 'tx_bytes').read_text()))
    except (OSError, ValueError):
        return None


def rates(previous, current):
    if previous is None or current is None or current[0] <= previous[0]:
        return None
    delta = current[0] - previous[0]
    if current[1] < previous[1] or current[2] < previous[2]:
        return None
    return ((current[1] - previous[1]) / delta, (current[2] - previous[2]) / delta)


def speed(value):
    if value is None:
        return '—'
    for unit in ('B/s', 'KiB/s', 'MiB/s', 'GiB/s'):
        if value < 1024 or unit == 'GiB/s':
            return f'{value:.0f} {unit}' if unit == 'B/s' else f'{value:.1f} {unit}'
        value /= 1024


def wired_connected(state):
    return state in ('connected', 'connected (externally)')


def neighbors(entries, gateways):
    """Group the kernel's existing ARP/NDP records by link-layer address."""
    devices = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        mac = str(entry.get('lladdr', '')).lower()
        states = entry.get('state', [])
        if not isinstance(states, list) or not any(state in states for state in
                ('REACHABLE', 'STALE', 'PROBE', 'DELAY', 'PERMANENT')):
            continue
        if not re.fullmatch(r'(?:[0-9a-f]{2}:){5}[0-9a-f]{2}', mac):
            continue
        if mac == '00:00:00:00:00:00' or int(mac[:2], 16) & 1:
            continue
        try:
            addr = ipaddress.ip_address(str(entry.get('dst', '')))
        except ValueError:
            continue
        if addr.is_multicast or addr.is_unspecified or addr.is_loopback:
            continue
        row = devices.setdefault(mac, dict(mac=mac, addresses=set(), gateway=False, reachable=False))
        row['gateway'] |= str(addr) in gateways
        row['reachable'] |= 'REACHABLE' in states
        row['addresses'].add(addr)
    for row in devices.values():
        row['addresses'] = [str(ip) for ip in sorted(row['addresses'], key=lambda ip: (ip.version, int(ip)))]
    return sorted(devices.values(), key=lambda row: (not row['gateway'], not row['reachable'], row['addresses']))


def local_devices(device, info):
    # Read only this link's neighbor cache. No probes or reverse DNS lookups.
    try:
        result = subprocess.run(['ip', '-j', 'neigh', 'show', 'dev', device], capture_output=True,
                                text=True, timeout=3, check=True, env=ENV)
        entries = json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if not isinstance(entries, list):
        return None
    return neighbors(entries, {info.get('IP4.GATEWAY'), info.get('IP6.GATEWAY')})


def link_speed(device):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+', device):
        return None
    try:
        value = int((Path('/sys/class/net') / device / 'speed').read_text())
    except (OSError, ValueError):
        return None
    if value <= 0:
        return None
    return f'{value / 1000:g} Gb/s' if value >= 1000 else f'{value} Mb/s'


def snapshot(prefer_wifi=False):
    devices = [fields(line) for line in run(['-t', '-f', 'DEVICE,TYPE,STATE', 'device', 'status']).splitlines()]
    adapters = [row for row in devices if len(row) == 3 and row[1] == 'wifi']
    ethernet = next((row[0] for row in devices if len(row) == 3 and row[1] == 'ethernet'
                     and wired_connected(row[2])), '')
    wired = bool(ethernet and not (prefer_wifi and adapters))
    enabled = bool(adapters and not wired and run(['radio', 'wifi']) == 'enabled')
    rows = networks(run(['-t', '-f', 'IN-USE,SSID,SIGNAL,SECURITY,BSSID,DEVICE,FREQ,CHAN,RATE', 'device', 'wifi', 'list', '--rescan', 'no'])) if enabled and adapters else []
    active = next((row for row in rows if row['active']), None)
    device = ethernet if wired else (adapters[0][0] if adapters else '')
    if active:
        device = active['device']
    info = details(run(['-t', '-f', 'GENERAL.STATE,GENERAL.CONNECTION,IP4.ADDRESS,IP4.GATEWAY,IP4.DNS,IP6.ADDRESS,IP6.GATEWAY', 'device', 'show', device])) if device else {}
    connectivity = run(['-t', '-f', 'STATE,CONNECTIVITY', 'general', 'status'])
    return dict(wired=wired, ethernet=ethernet, devices=local_devices(device, info) if wired else None,
                link_speed=link_speed(device) if wired else None,
                enabled=enabled, adapters=adapters, rows=rows, active=active, device=device,
                info=info, connectivity=fields(connectivity), counters=counters(device) if device else None)


def connect(row, password=''):
    if not re.fullmatch(r'(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}', row['bssid']):
        raise ValueError('This access point is no longer available. Scan again.')
    args = ['--wait', '25', 'device', 'wifi', 'connect', row['bssid'], 'ifname', row['device']]
    if password:
        if '\n' in password or '\r' in password:
            raise ValueError('The Wi-Fi password must be a single line.')
        args.insert(0, '--ask')
    # Never place a password in argv, a file or an error message.
    run(args, password + '\n' if password else None)


def disconnect(device):
    run(['--wait', '10', 'device', 'disconnect', device])


def radio(enabled):
    run(['radio', 'wifi', 'on' if enabled else 'off'])


def scan():
    run(['--wait', '10', 'device', 'wifi', 'rescan'])
