"""Read-only Ethernet flow estimates. No DNS, packet capture or remote lookups."""
from collections import Counter
from ipaddress import ip_address, ip_interface
import json
import lzma
from pathlib import Path
import random
import re
import subprocess
import time

import wifi_status as wifi

ROOT = Path(__file__).parent


class Countries:
    def __init__(self):
        data = lzma.decompress((ROOT/'network-countries.xz').read_bytes())
        split = 4 + int.from_bytes(data[:4], 'big')
        if split <= 4 or split >= len(data) or (split-4) % 6 or (len(data)-split) % 18:
            raise ValueError('Invalid IP table')
        self.data = data
        self.split = split

    def lookup(self, address):
        key = address.packed
        size = len(key)+2
        start, end = (4, self.split) if address.version == 4 else (self.split, len(self.data))
        lo, hi = 0, (end-start)//size
        while lo+1 < hi:
            mid = (lo+hi)//2
            pos = start+mid*size
            if self.data[pos:pos+len(key)] <= key:
                lo = mid
            else:
                hi = mid
        offset = start+lo*size+len(key)
        return self.data[offset:offset+2].decode('ascii')


def origin():
    """Use the user's existing weather pin or the representative point of the time zone."""
    try:
        location = json.loads((ROOT/'weather.json').read_text())
        lon, lat = float(location['longitude']), float(location['latitude'])
        if -180 <= lon <= 180 and -90 <= lat <= 90:
            return lon, lat, 'Weather location'
    except (OSError, KeyError, ValueError, TypeError):
        pass
    try:
        zone = Path('/etc/localtime').resolve().relative_to('/usr/share/zoneinfo').as_posix()
        for line in Path('/usr/share/zoneinfo/zone.tab').read_text().splitlines():
            fields = line.split('\t')
            if len(fields) >= 3 and fields[2] == zone:
                lat, lon = re.findall(r'[+-]\d+', fields[1])
                def degrees(value, digits):
                    return int(value[:digits+1]) + (-1 if value[0] == '-' else 1)*int(value[digits+1:digits+3])/60
                return degrees(lon, 3), degrees(lat, 2), 'Time zone estimate'
    except (OSError, ValueError):
        pass
    return 0, 0, 'Illustrative origin · set Weather location'


def addresses(info):
    result = set()
    for key, value in info.items():
        if key.startswith(('IP4.ADDRESS', 'IP6.ADDRESS')):
            try:
                result.add(ip_interface(value).ip)
            except ValueError:
                pass
    return result


def tunnel_addresses(device):
    """Include inner TCP endpoints only when Ethernet is the default uplink."""
    if wifi.default_device() != device:
        return set()
    try:
        result = subprocess.run(['ip', '-j', '-d', 'addr', 'show', 'up'], env=wifi.ENV,
                                capture_output=True, text=True, timeout=1.5, check=True)
        return {ip_address(addr['local']) for link in json.loads(result.stdout)
                if link.get('linkinfo', {}).get('info_kind') in ('wireguard', 'tun')
                for addr in link.get('addr_info', []) if addr.get('scope') == 'global' and 'local' in addr}
    except (OSError, ValueError, subprocess.SubprocessError):
        return set()


def endpoint(value):
    host = value.rsplit(':', 1)[0].strip('[]').split('%')[0]
    address = ip_address(host)
    return getattr(address, 'ipv4_mapped', None) or address


def sockets(text, local):
    """ss -HtnOi state established: queues, endpoints, then TCP_INFO on one line."""
    for line in text.splitlines():
        parts = line.split(None, 4)
        if len(parts) < 5:
            continue
        try:
            if endpoint(parts[2]) not in local:
                continue
            peer = endpoint(parts[3])
            if not peer.is_global or peer.is_multicast:
                continue
        except ValueError:
            continue
        stats = dict(re.findall(r'\bbytes_(received|sent):(\d+)', parts[4]))
        yield (parts[2], parts[3]), peer, int(stats.get('received', 0)), int(stats.get('sent', 0))


class Traffic:
    """Single worker at a time; keep one socket sample in memory for byte deltas."""
    def __init__(self):
        self.atlas = json.loads((ROOT/'network-atlas.json').read_text())
        self.home = origin()
        try:
            self.index = Countries()
        except (OSError, ValueError, lzma.LZMAError):
            self.index = None
        self.previous = {}
        self.sampled = False
        self.last = None
        self.interface = None
        self.recent = {}
        self.demo = random.sample(['US', 'GB', 'DE', 'BR', 'JP', 'AU', 'ZA', 'SG', 'CA'], 5)

    def sample(self, device, local, tunnels=frozenset()):
        if self.interface != (device, local, tunnels):
            self.previous.clear()
            self.sampled = False
            self.recent.clear()
            self.last = None
            self.interface = device, local, tunnels
        current = wifi.counters(device)
        rates = wifi.rates(self.last, current)
        self.last = current
        if not self.index or not (local or tunnels):
            return self.aggregate((), rates, time.monotonic())
        try:
            result = subprocess.run(['ss', '-HtnOi', 'state', 'established'], env=wifi.ENV,
                                    capture_output=True, text=True, timeout=1.5, check=True)
            rows = sockets(result.stdout, local | tunnels)
        except (OSError, ValueError, subprocess.SubprocessError):
            self.sampled = False
            return self.aggregate((), rates, time.monotonic())
        result = self.aggregate(rows, rates, time.monotonic(), tunnels)
        self.sampled = True
        return result

    def aggregate(self, rows, rates, now, tunnels=frozenset()):
        vpn = False
        counts, updated = Counter(), {}
        for key, peer, down, up in rows:
            country = self.index.lookup(peer)
            if country not in self.atlas['countries']:
                continue
            counts[country] += 1
            if tunnels and endpoint(key[0]) in tunnels:
                vpn = True
            before = self.previous.get(key)
            updated[key] = down, up
            if before is None and self.sampled:
                before = (0, 0)  # A new socket since the last successful sample.
            if before is not None:
                for direction, value in enumerate((down, up)):
                    if value > before[direction]:
                        self.recent[country, direction] = now
        self.previous = updated
        # Keep a burst visible long enough for the dot to reach its destination.
        self.recent = {key: when for key, when in self.recent.items() if now-when < 3}
        active = {code for code, _ in self.recent}
        codes = sorted(active | counts.keys(), key=lambda c: (c not in active, -counts[c], c))[:20]
        routes = [(c, counts[c], (c, 0) in self.recent, (c, 1) in self.recent) for c in codes]
        # Never pass off inferred destinations as observed ones. With only tunnel,
        # UDP or short-lived traffic, animate a labelled illustration instead.
        illustrative = not routes and bool(rates and any(rates))
        if illustrative:
            routes = [(c, 0, bool(rates[0]), bool(rates[1])) for c in self.demo]
        return dict(routes=routes, demo=illustrative, rates=rates, connections=sum(counts.values()),
                    countries=len(counts), vpn=vpn)
