"""About System hardware overview with interactive 3D component models."""
import json
import os
from pathlib import Path
import platform
import re
import shutil
import socket
import subprocess
import threading

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GLib, Gtk
from headset_view import DeviceStage, DeviceView
import laptop_models
import settings_backend as backend
import system_stats


CHASSIS_TYPES = {
    '1': 'Other', '2': 'Unknown', '3': 'Desktop', '4': 'Low Profile Desktop',
    '5': 'Pizza Box', '6': 'Mini Tower', '7': 'Tower', '8': 'Portable',
    '9': 'Laptop', '10': 'Notebook', '11': 'Hand Held', '12': 'Docking Station',
    '13': 'All in One', '14': 'Sub Notebook', '15': 'Space-Saving', '17': 'Main Server Chassis',
    '23': 'Rack Mount', '30': 'Tablet', '31': 'Convertible', '32': 'Detachable', '35': 'Mini PC',
}

# (model_key, tab_label, icon_kind, (yaw, pitch, zoom), fallback_icon, ((part_label, feature_id), ...))
MODELS = (
    ('gpu', 'GPU', 'displays', (-0.42, 0.32, 1.04), 'video-display-symbolic',
     (('Fans', 1), ('Heatsink & pipes', 2), ('PCIe x16', 3), ('8-pin power', 4), ('DP / HDMI', 5))),
    ('cpu', 'CPU', 'about_system', (0.38, 1.06, 1.12), 'computer-symbolic',
     (('Heat spreader', 1), ('PCB & SMD', 2), ('LGA pads', 3))),
    ('mobo', 'Board', 'widgets', (-0.34, 0.42, 0.96), 'drive-harddisk-symbolic',
     (('CPU socket', 1), ('DDR4 DIMM', 2), ('PCIe & M.2', 3), ('VRM & chipset', 4), ('I/O & SATA', 5))),
    ('ram', 'RAM', 'system', (0.34, 0.38, 1.08), 'media-flash-symbolic',
     (('Heatspreader', 1), ('Cooling fins', 2), ('DDR4 pins', 3))),
    ('storage', 'Storage', 'backups', (0.50, 0.87, 1.06), 'drive-harddisk-solidstate-symbolic',
     (('Heatsink', 1), ('M-key gold', 2), ('PCB & notch', 3))),
)


# View presets by shader feature ID. The undersides and I/O bracket are hidden
# from the initial three-quarter view; leave rotation/zoom free after a click.
INSPECT_VIEWS = {
    'gpu': {1: (0., .06, 1.10), 2: (.58, .92, 1.07), 3: (.06, -.46, 1.06),
            4: (.32, 1.15, 1.14), 5: (-1.35, .18, 1.38)},
    'cpu': {1: (0., 1.40, 1.16), 2: (.32, .62, 1.16), 3: (.06, -1.40, 1.16)},
    'mobo': {1: (0., .12, 1.22), 2: (.55, .28, 1.08), 3: (-.15, -.4, 1.07),
             4: (-.38, .68, 1.06), 5: (-1.02, .10, 1.1)},
    'ram': {1: (.04, .08, 1.12), 2: (.38, .98, 1.10), 3: (.10, -.36, 1.10)},
    'storage': {1: (.14, 1.22, 1.10), 2: (-.56, .72, 1.05), 3: (.14, -1.19, 1.09)},
}


def laptop_components(info):
    """Choose each illustration independently, including mixed or upgraded systems."""
    board = info['board']
    gpu = info['gpu']
    flmh = board['name'].upper().startswith('FLMH-XX')
    ultra = 'Core Ultra 7 155H' in info['cpu']['short_model']
    notebook = flmh or board['chassis'] in ('Laptop', 'Notebook', 'Portable', 'Convertible', 'Sub Notebook')
    parts = set()
    if ultra or flmh:
        parts.update(('cpu', 'mobo', 'ram'))
    # Arc alone is not sufficient: Intel also sells discrete Arc cards.
    name = gpu['name'].casefold()
    if (ultra or flmh) and ('meteor lake' in name or 'intel arc graphics' in name
                           or name in ('integrated / unknown gpu', 'device 7d55')):
        parts.add('gpu')
    if info['disks']:
        disk = info['disks'][0]
        model = disk['model'].upper()
        if 'PCIE-411' in model or (notebook and disk['kind'] == 'NVMe SSD' and 'GAMMIX S11' not in model):
            parts.add('storage')
    return parts


def read_text(path):
    try:
        return Path(path).read_text(errors='replace').strip()
    except OSError:
        return ''


def run_cmd(args, timeout=2.5):
    try:
        res = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        if res.returncode == 0:
            return res.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return ''


def format_bytes(size):
    try:
        value = float(size)
    except (TypeError, ValueError):
        return '—'
    if value < 0:
        return '—'
    for unit in ('B', 'KiB', 'MiB', 'GiB', 'TiB', 'PiB'):
        if value < 1024 or unit == 'PiB':
            return f'{value:.0f} {unit}' if unit == 'B' else f'{value:.1f} {unit}'
        value /= 1024
    return '—'


def format_uptime(seconds):
    try:
        total = max(0, int(float(seconds)))
    except (TypeError, ValueError):
        return '—'
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    parts = []
    if days:
        parts.append(f'{days}d')
    if hours or days:
        parts.append(f'{hours}h')
    parts.append(f'{minutes}m')
    return ' '.join(parts)


def parse_os_release(text):
    data = {}
    for line in text.splitlines():
        if '=' not in line or line.lstrip().startswith('#'):
            continue
        key, value = line.split('=', 1)
        data[key.strip()] = value.strip().strip('"')
    return {
        'name': data.get('PRETTY_NAME') or data.get('NAME') or 'Linux',
        'id': data.get('ID', 'linux'),
        'build_id': data.get('BUILD_ID', ''),
    }


def parse_meminfo(text):
    try:
        total, used, swap_total, swap_used = system_stats.memory_info(text)
    except (ValueError, KeyError, ZeroDivisionError):
        return {'total': 0, 'used': 0, 'available': 0, 'percent': 0.0,
                'swap_total': 0, 'swap_used': 0, 'swap_percent': 0.0}
    return {
        'total': total,
        'used': used,
        'available': max(0, total - used),
        'percent': (used / total * 100.0) if total else 0.0,
        'swap_total': swap_total,
        'swap_used': swap_used,
        'swap_percent': (swap_used / swap_total * 100.0) if swap_total else 0.0,
    }


def shorten_cpu(name):
    cleaned = re.sub(r'\b\d+(?:st|nd|rd|th)\s+Gen\s+', '', name, flags=re.I)
    cleaned = re.sub(r'\(R\)|\(TM\)|\bCPU\b|\bProcessor\b', '', cleaned, flags=re.I)
    cleaned = re.sub(r'@\s*[\d.]+\s*GHz', '', cleaned, flags=re.I)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    return cleaned or name


def shorten_gpu(name):
    cleaned = re.sub(r'\bNVIDIA\b|\bCorporation\b', '', name, flags=re.I)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    return cleaned or name


def shorten_vendor(name):
    if not name:
        return ''
    for token, short in (('Micro-Star', 'MSI'), ('Gigabyte', 'Gigabyte'), ('ASUSTeK', 'ASUS'),
                         ('ASRock', 'ASRock'), ('Intel', 'Intel'), ('NVIDIA', 'NVIDIA'),
                         ('Advanced Micro Devices', 'AMD'), ('Realtek', 'Realtek'),
                         ('Palit', 'Palit'), ('Zotac', 'Zotac'), ('Gainward', 'Gainward'),
                         ('Colorful', 'Colorful'), ('Micro-Star International', 'MSI')):
        if token.lower() in name.lower():
            return short
    return re.sub(r'\b(Technology|Co\.,?\s*Ltd\.?|Inc\.?|Corp\.?|Corporation)\b', '', name, flags=re.I).strip(' ,.')


def _format_cache(raw):
    m = re.fullmatch(r'(\d+)\s*([KMG])i?B?', raw.strip(), flags=re.I)
    if not m:
        return raw
    value = float(m.group(1))
    unit = m.group(2).upper()
    if unit == 'K' and value >= 1024 and value % 1024 == 0:
        return f'{value / 1024:.0f} MiB'
    if unit == 'K' and value >= 1024:
        return f'{value / 1024:.1f} MiB'
    return f'{int(value)} {unit}iB'


def parse_cpuinfo(text, max_mhz=None, l3_cache='', arch=None):
    model = ''
    vendor = ''
    logical = 0
    phys_pairs = set()
    phys_id = ''
    core_id = ''
    for line in text.splitlines():
        if not line.strip():
            if phys_id or core_id:
                phys_pairs.add((phys_id, core_id))
            phys_id = ''
            core_id = ''
            continue
        if ':' not in line:
            continue
        key, val = (part.strip() for part in line.split(':', 1))
        if key == 'processor':
            logical += 1
        elif key == 'model name' and not model:
            model = val
        elif key == 'vendor_id' and not vendor:
            vendor = val
        elif key == 'physical id':
            phys_id = val
        elif key == 'core id':
            core_id = val
    if phys_id or core_id:
        phys_pairs.add((phys_id, core_id))
    cores = len(phys_pairs) if phys_pairs else logical
    max_ghz = None
    if max_mhz is not None:
        try:
            max_ghz = float(max_mhz) / 1000.0
        except (TypeError, ValueError):
            max_ghz = None
    return {
        'model': model or 'Unknown CPU',
        'short_model': shorten_cpu(model or 'Unknown CPU'),
        'vendor': 'Intel' if 'Intel' in vendor else 'AMD' if 'AMD' in vendor else vendor or 'Unknown',
        'cores': cores or 0,
        'threads': logical or cores or 0,
        'max_ghz': max_ghz,
        'l3_cache': _format_cache(l3_cache) if l3_cache else '',
        'arch': arch or platform.machine(),
    }


def parse_nvidia_csv(text):
    line = next((row.strip() for row in text.splitlines() if row.strip()), '')
    if not line:
        return None
    parts = [part.strip() for part in line.split(',')]
    if len(parts) < 10:
        return None

    def num(value):
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    return {
        'name': parts[0],
        'short_name': shorten_gpu(parts[0]),
        'vram_total_mib': num(parts[1]),
        'vram_used_mib': num(parts[2]),
        'driver': parts[3] if parts[3] not in ('', '[N/A]', 'N/A') else '',
        'temp': num(parts[4]),
        'power_draw': num(parts[5]),
        'power_limit': num(parts[6]),
        'clock_gr': num(parts[7]),
        'clock_mem': num(parts[8]),
        'util': num(parts[9]),
    }


def parse_lspci_vmm(text):
    devices = []
    current = {}
    for line in text.splitlines():
        if not line.strip():
            if current:
                devices.append(current)
                current = {}
            continue
        if ':' in line:
            key, val = line.split(':', 1)
            current[key.strip().lower()] = val.strip()
    if current:
        devices.append(current)
    return devices


def parse_lsblk(text):
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return []
    disks = []
    for entry in data.get('blockdevices', []):
        name = entry.get('name', '')
        if entry.get('type') != 'disk' or name.startswith(('zram', 'loop', 'ram')):
            continue
        tran = (entry.get('tran') or '').lower()
        rota = bool(entry.get('rota'))
        if tran == 'nvme' or name.startswith('nvme'):
            kind = 'NVMe SSD'
        elif tran == 'usb':
            kind = 'USB Drive'
        elif rota:
            kind = 'SATA HDD' if tran == 'sata' else 'HDD'
        else:
            kind = 'SATA SSD' if tran == 'sata' else 'SSD'
        model = (entry.get('model') or entry.get('vendor') or name).strip()
        try:
            size = int(entry.get('size') or 0)
        except (TypeError, ValueError):
            size = 0
        disks.append({
            'name': name,
            'model': model,
            'size': size,
            'tran': tran.upper() or '—',
            'kind': kind,
            'rotational': rota,
        })
    order = {'NVMe SSD': 0, 'SATA SSD': 1, 'SSD': 2, 'SATA HDD': 3, 'HDD': 4, 'USB Drive': 5}
    disks.sort(key=lambda d: (order.get(d['kind'], 9), d['name']))
    return disks


def read_hwmon_temps():
    temps = {}
    root = Path('/sys/class/hwmon')
    if not root.is_dir():
        return temps
    for node in sorted(root.iterdir()):
        name = read_text(node / 'name').lower()
        if not name:
            continue
        for sensor in sorted(node.glob('temp*_input')):
            raw = read_text(sensor)
            try:
                celsius = int(raw) / 1000.0
            except ValueError:
                continue
            label = read_text(sensor.with_name(sensor.name.replace('_input', '_label'))).lower()
            if name in ('coretemp', 'k10temp', 'zenpower'):
                if 'package' in label or 'tctl' in label or 'tdie' in label or 'cpu' not in temps:
                    temps['cpu'] = celsius
            elif name == 'nvme' and 'nvme' not in temps:
                temps['nvme'] = celsius
    return temps


def read_network():
    items = []
    root = Path('/sys/class/net')
    if not root.is_dir():
        return items
    for iface in sorted(root.iterdir()):
        name = iface.name
        if name == 'lo' or name.startswith(('docker', 'br-', 'veth', 'virbr', 'wg')):
            continue
        state = read_text(iface / 'operstate') or 'unknown'
        speed_raw = read_text(iface / 'speed')
        try:
            speed_num = int(speed_raw)
            speed = f'{speed_num // 1000} Gb/s' if speed_num >= 1000 and speed_num % 1000 == 0 else f'{speed_num} Mb/s' if speed_num > 0 else ''
        except ValueError:
            speed = ''
        items.append({'name': name, 'state': state, 'speed': speed})
    return items


def read_peripherals():
    found = []
    try:
        import q11
        if q11.connected():
            found.append(('Keychron Q11', 'Split mechanical keyboard', 'keybinds'))
    except Exception:
        pass
    raw = run_cmd(['hyprctl', '-j', 'devices'], timeout=1.5)
    if raw:
        try:
            devices = json.loads(raw)
            names = [m.get('name', '') for m in devices.get('mice', [])]
            if any('attack-shark-r5-ultra' in n for n in names):
                found.append(('Attack Shark R5 Ultra', 'Ultra-light wireless mouse', 'mouse'))
        except (ValueError, TypeError):
            pass
    return found


def package_count():
    pacman = Path('/var/lib/pacman/local')
    if pacman.is_dir():
        try:
            return sum(1 for entry in pacman.iterdir() if entry.is_dir())
        except OSError:
            pass
    return None


def nvidia_stats():
    return parse_nvidia_csv(run_cmd([
        'nvidia-smi',
        '--query-gpu=name,memory.total,memory.used,driver_version,temperature.gpu,'
        'power.draw,power.limit,clocks.gr,clocks.mem,utilization.gpu',
        '--format=csv,noheader,nounits',
    ], timeout=1.8))


def live_vitals(nvidia):
    temps = read_hwmon_temps()
    mem = parse_meminfo(read_text('/proc/meminfo'))
    gpu = nvidia_stats() if nvidia else None
    load = 0.0
    try:
        load = os.getloadavg()[0]
    except OSError:
        pass
    return {
        'cpu_temp': temps.get('cpu'),
        'nvme_temp': temps.get('nvme'),
        'load': load,
        'mem': mem,
        'gpu': gpu,
    }


def collect():
    os_info = parse_os_release(read_text('/etc/os-release'))
    freq_khz = read_text('/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq')
    max_mhz = (float(freq_khz) / 1000.0) if freq_khz.isdigit() else None
    l3 = ''
    for idx in Path('/sys/devices/system/cpu/cpu0/cache').glob('index*'):
        if read_text(idx / 'level') == '3':
            l3 = read_text(idx / 'size')
            break
    cpu = parse_cpuinfo(read_text('/proc/cpuinfo'), max_mhz=max_mhz, l3_cache=l3)
    mem = parse_meminfo(read_text('/proc/meminfo'))
    temps = read_hwmon_temps()

    pci_devices = parse_lspci_vmm(run_cmd(['lspci', '-vmm'], timeout=2.0))
    graphics = [d for d in pci_devices if any(k in d.get('class', '').lower() for k in ('vga', '3d', 'display'))]
    eth_pci = next((d for d in pci_devices if 'ethernet' in d.get('class', '').lower()), {})
    nvidia = next((d for d in graphics if 'nvidia' in d.get('vendor', '').lower()), None)
    gpu_live = nvidia_stats() if nvidia or not graphics else None
    gpu_pci = nvidia if gpu_live and nvidia else next(iter(graphics), {})
    gpu_vendor = shorten_vendor(gpu_pci.get('svendor') or gpu_pci.get('vendor') or '')
    if gpu_live:
        gpu = {**gpu_live, 'subvendor': gpu_vendor, 'pci_vendor': shorten_vendor(gpu_pci.get('vendor', ''))}
    else:
        raw_name = gpu_pci.get('device') or 'Integrated / Unknown GPU'
        gpu = {
            'name': raw_name, 'short_name': shorten_gpu(raw_name),
            'subvendor': gpu_vendor, 'pci_vendor': shorten_vendor(gpu_pci.get('vendor', '')),
            'vram_total_mib': None, 'vram_used_mib': None, 'driver': '',
            'temp': None, 'power_draw': None, 'power_limit': None,
            'clock_gr': None, 'clock_mem': None, 'util': None,
        }

    board_vendor = read_text('/sys/class/dmi/id/board_vendor') or read_text('/sys/class/dmi/id/sys_vendor')
    board_name = read_text('/sys/class/dmi/id/board_name') or read_text('/sys/class/dmi/id/product_name')
    chassis_code = read_text('/sys/class/dmi/id/chassis_type')
    board = {
        'vendor': shorten_vendor(board_vendor) or board_vendor or 'Unknown',
        'name': board_name or 'Unknown Motherboard',
        'bios_version': read_text('/sys/class/dmi/id/bios_version'),
        'bios_date': read_text('/sys/class/dmi/id/bios_date'),
        'chassis': CHASSIS_TYPES.get(chassis_code, 'Desktop'),
    }

    disks = parse_lsblk(run_cmd(['lsblk', '-J', '-b', '-d', '-o', 'NAME,MODEL,SIZE,TYPE,TRAN,ROTA,VENDOR'], timeout=2.0))
    try:
        root_usage = shutil.disk_usage('/')
        root_disk = {'total': root_usage.total, 'used': root_usage.used,
                     'free': root_usage.free, 'percent': root_usage.used / root_usage.total * 100.0}
    except OSError:
        root_disk = None

    try:
        monitors = backend.monitors()
    except (OSError, ValueError, subprocess.SubprocessError):
        monitors = []

    uptime_raw = read_text('/proc/uptime').split()
    uptime = format_uptime(uptime_raw[0]) if uptime_raw else '—'
    desktop = os.getenv('XDG_CURRENT_DESKTOP') or os.getenv('DESKTOP_SESSION') or 'Hyprland'
    session_type = os.getenv('XDG_SESSION_TYPE') or 'wayland'
    shell = Path(os.getenv('SHELL', '/bin/sh')).name

    return {
        'os': os_info,
        'hostname': socket.gethostname(),
        'kernel': platform.release(),
        'desktop': f'{desktop} · {session_type.capitalize()}',
        'shell': shell,
        'uptime': uptime,
        'packages': package_count(),
        'cpu': cpu,
        'cpu_snapshot': system_stats.cpu_snapshot(read_text('/proc/stat')),
        'cpu_temp': temps.get('cpu'),
        'nvme_temp': temps.get('nvme'),
        'gpu': gpu,
        'mem': mem,
        'board': board,
        'disks': disks,
        'root_disk': root_disk,
        'monitors': monitors,
        'network': read_network(),
        'ethernet_controller': eth_pci.get('device', ''),
        'peripherals': read_peripherals(),
    }


def summary_text(info):
    gpu = info['gpu']
    cpu = info['cpu']
    board = info['board']
    mem = info['mem']
    lines = [
        f"{info['os']['name']} ({info['hostname']})",
        f"Kernel: {info['kernel']}",
        f"Desktop: {info['desktop']}",
        f"Uptime: {info['uptime']}",
        f"CPU: {cpu['model']} ({cpu['cores']}C/{cpu['threads']}T)",
        f"GPU: {gpu['name']}" + (f" · {gpu['vram_total_mib'] / 1024:.1f} GiB" if gpu.get('vram_total_mib') else '')
        + (f" ({gpu['subvendor']})" if gpu.get('subvendor') else ''),
        f"Memory: {format_bytes(mem['total'])} ({format_bytes(mem['used'])} used)",
        f"Motherboard: {board['vendor']} {board['name']}" + (f" (BIOS {board['bios_version']})" if board.get('bios_version') else ''),
    ]
    for disk in info['disks']:
        lines.append(f"Storage: {disk['model']} · {format_bytes(disk['size'])} ({disk['kind']})")
    return '\n'.join(lines)


def _model_meta(info, key, mobile=False):
    gpu = info['gpu']
    cpu = info['cpu']
    board = info['board']
    mem = info['mem']
    disks = info['disks']
    if key == 'gpu':
        if mobile:
            return 'INTEGRATED GRAPHICS · INTEL', 'Intel Arc Graphics', 'Graphics tile · Shared system memory', []
        eyebrow = 'GRAPHICS CARD' + (f" · {gpu['subvendor'].upper()}" if gpu.get('subvendor') else '')
        title = gpu['short_name']
        sub_parts = []
        if gpu.get('vram_total_mib'):
            sub_parts.append(f"{gpu['vram_total_mib'] / 1024:.1f} GiB VRAM")
        if gpu.get('driver'):
            sub_parts.append(f"Driver {gpu['driver']}")
        if gpu.get('power_limit'):
            sub_parts.append(f"{gpu['power_limit']:.0f} W TGP")
        badges = []
        if gpu.get('temp') is not None:
            badges.append(f"{gpu['temp']:.0f}°C")
        if gpu.get('clock_gr') is not None:
            badges.append(f"{gpu['clock_gr']:.0f} MHz")
        if gpu.get('util') is not None:
            badges.append(f"{gpu['util']:.0f}% load")
        return eyebrow, title, '   ·   '.join(sub_parts) or 'Graphics processor', badges
    if key == 'cpu':
        eyebrow = f"PROCESSOR · {cpu['vendor'].upper()}"
        title = cpu['short_model']
        sub_parts = [f"{cpu['cores']} cores / {cpu['threads']} threads"]
        if cpu.get('max_ghz'):
            sub_parts.append(f"Up to {cpu['max_ghz']:.1f} GHz")
        if cpu.get('l3_cache'):
            sub_parts.append(f"{cpu['l3_cache']} L3")
        badges = [cpu['arch']]
        if info.get('cpu_temp') is not None:
            badges.append(f"{info['cpu_temp']:.0f}°C")
        return eyebrow, title, '   ·   '.join(sub_parts), badges
    if key == 'mobo':
        eyebrow = f"MOTHERBOARD · {board['vendor'].upper()}"
        title = board['name']
        sub_parts = [board['chassis']]
        if board.get('bios_version'):
            sub_parts.append(f"BIOS {board['bios_version']}")
        if board.get('bios_date'):
            sub_parts.append(board['bios_date'])
        badges = ['UEFI / DMI']
        return eyebrow, title, '   ·   '.join(sub_parts), badges
    if key == 'ram':
        eyebrow = 'SYSTEM MEMORY · LPDDR' if mobile else 'SYSTEM MEMORY'
        title = f"{format_bytes(mem['total'])} RAM"
        sub_parts = [f"{format_bytes(mem['used'])} used", f"{format_bytes(mem['available'])} available"]
        badges = [f"{mem['percent']:.0f}% used"]
        if mem['swap_total']:
            badges.append(f"Swap {format_bytes(mem['swap_total'])}")
        return eyebrow, title, '   ·   '.join(sub_parts), badges
    primary = disks[0] if disks else None
    eyebrow = f"STORAGE · {primary['kind'].upper()}" if primary else 'STORAGE'
    title = primary['model'] if primary else 'No disks detected'
    sub_parts = []
    if primary:
        sub_parts.append(format_bytes(primary['size']))
        sub_parts.append(primary['tran'])
    if len(disks) > 1:
        sub_parts.append(f"+{len(disks) - 1} more drive{'s' if len(disks) > 2 else ''}")
    badges = []
    if info.get('nvme_temp') is not None:
        badges.append(f"NVMe {info['nvme_temp']:.0f}°C")
    if info.get('root_disk'):
        badges.append(f"/ {info['root_disk']['percent']:.0f}% full")
    return eyebrow, title, '   ·   '.join(sub_parts) or 'Block storage', badges


def _selectable(label):
    label.set_selectable(True)
    return label


def _kv_row(app, key, value):
    row = Gtk.Box(spacing=12)
    row.set_margin_start(16)
    row.set_margin_end(16)
    row.set_margin_top(9)
    row.set_margin_bottom(9)
    k = app.label(key, 'row-desc')
    k.set_xalign(0)
    k.set_size_request(136, -1)
    row.pack_start(k, False, False, 0)
    v = _selectable(app.label(value, 'row-title'))
    v.set_xalign(0)
    row.pack_start(v, True, True, 0)
    return row


def _section_header(app, title, icon_kind, badge_text=None):
    badge = (app.label(badge_text, 'badge-pill'),) if badge_text else ()
    return app.setting_row(title, None, icon_kind, badge)


def _metric_card(app, title, initial_value, initial_sub, initial_fraction):
    card, inner = app.card(pad=14, spacing=6)
    top = Gtk.Box(spacing=8)
    top.pack_start(app.label(title.upper(), 'eyebrow'), True, True, 0)
    val = app.label(initial_value, 'card-title')
    top.pack_end(val, False, False, 0)
    inner.pack_start(top, False, False, 0)
    bar = Gtk.ProgressBar()
    bar.get_style_context().add_class('sys-bar')
    bar.set_fraction(max(0.0, min(1.0, initial_fraction)))
    inner.pack_start(bar, False, False, 0)
    sub = app.label(initial_sub, 'row-desc')
    inner.pack_start(sub, False, False, 0)
    return card, val, bar, sub


def page(app):
    app.heading('About System', 'Complete hardware overview with interactive 3D models.')
    loading = app.label('Detecting hardware…', 'muted')
    app.content.pack_start(loading, False, False, 0)

    def ready(info):
        # Navigation or refresh destroys this page's placeholder.
        if loading.get_parent() is None:
            return False
        if info is None:
            loading.set_text('Could not read system information.')
            return False
        loading.destroy()
        populate(app, info)
        app.content.show_all()
        return False

    def load():
        try:
            info = collect()
        except (OSError, ValueError, subprocess.SubprocessError):
            info = None
        GLib.idle_add(ready, info)

    threading.Thread(target=load, daemon=True).start()


def populate(app, info):
    mobile = laptop_components(info)
    selected_key = getattr(app, 'about_system_model', 'gpu')
    if selected_key not in {m[0] for m in MODELS}:
        selected_key = 'gpu'

    toolbar = Gtk.Box(spacing=10)
    tabs = Gtk.Box(spacing=4)
    tabs.get_style_context().add_class('section-tabs')
    toolbar.pack_start(tabs, False, False, 0)
    toolbar.pack_start(Gtk.Box(), True, True, 0)

    def copy_specs(_):
        clip = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        clip.set_text(summary_text(info), -1)
        clip.store()
        if hasattr(app, 'status'):
            app.status.set_text('System specifications copied to clipboard.')

    copy_btn = app.button('Copy specs', copy_specs, 'pill-btn')
    refresh_btn = app.button('Refresh', lambda _: app.show_page('about_system'), 'pill-btn')
    toolbar.pack_start(copy_btn, False, False, 0)
    toolbar.pack_start(refresh_btn, False, False, 0)
    app.content.pack_start(toolbar, False, False, 0)

    # Hero 3D showcase card (single GLArea mounted at a time for snappy switching).
    hero_card, hero_inner = app.card(pad=20, spacing=14)
    app.content.pack_start(hero_card, False, False, 0)
    hero_body = Gtk.Box(spacing=24)
    hero_inner.pack_start(hero_body, False, False, 0)

    stage_slot = Gtk.Box()
    stage_slot.set_valign(Gtk.Align.CENTER)
    hero_body.pack_start(stage_slot, False, False, 0)

    panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9, valign=Gtk.Align.CENTER)
    hero_body.pack_start(panel, True, True, 0)
    eyebrow = app.label('', 'eyebrow')
    title_lbl = _selectable(app.label('', 'page-title'))
    subtitle_lbl = app.label('', 'row-desc')
    badges_box = Gtk.Box(spacing=6)
    parts_label = app.label('INSPECT PARTS', 'eyebrow')
    parts_label.set_margin_top(4)
    parts_box = Gtk.FlowBox(column_spacing=6, row_spacing=6)
    parts_box.set_selection_mode(Gtk.SelectionMode.NONE)
    parts_box.set_min_children_per_line(2)
    parts_box.set_max_children_per_line(5)
    hint_row = Gtk.Box(spacing=8)
    hint_row.pack_start(app.label('Click a part to inspect · Drag to rotate · Scroll to zoom', 'row-desc'), True, True, 0)
    reset_btn = app.button('Reset view', lambda *_: None, 'pill-btn')
    hint_row.pack_end(reset_btn, False, False, 0)

    for w in (eyebrow, title_lbl, subtitle_lbl, badges_box, app.divider(), parts_label, parts_box, hint_row):
        panel.pack_start(w, False, False, 0)

    tab_buttons = {}
    current_stage = [None]
    reset_handler = [None]

    def select_model(key):
        app.about_system_model = key
        for bkey, btn in tab_buttons.items():
            ctx = btn.get_style_context()
            ctx.add_class('active-pill') if bkey == key else ctx.remove_class('active-pill')
        entry = next(m for m in MODELS if m[0] == key)
        _, _, _, pose, fallback_icon, parts = entry

        stage = current_stage[0]
        if stage and stage.view.model == key:
            stage.view.reset()
            return
        if key in mobile:
            pose, inspections = laptop_models.VIEWS[key]
            parts = [(label, i) for i, (label, _) in enumerate(inspections, 1)]
            views = {i: view for i, (_, view) in enumerate(inspections, 1)}
        else:
            views = INSPECT_VIEWS[key]

        if key in mobile and stage and isinstance(stage.view, laptop_models.LaptopView):
            # Keep the GL context and linked program across all laptop tabs.
            stage.view.select(key, pose)
            stage.view.set_view_name(key.upper())
            stage.stack.get_child_by_name('icon').set_from_icon_name(fallback_icon, Gtk.IconSize.DIALOG)
        else:
            if stage:
                stage.destroy()
            view_class = laptop_models.LaptopView if key in mobile else DeviceView
            stage = DeviceStage(key, key.upper(), pose, fallback_icon, 286, view_class)
            stage_slot.pack_start(stage, False, False, 0)
            stage_slot.show_all()
            current_stage[0] = stage

        if reset_handler[0] is not None:
            reset_btn.disconnect(reset_handler[0])
        reset_handler[0] = reset_btn.connect('clicked', lambda *_: stage.view.reset())

        eye, title, sub, badges = _model_meta(info, key, key in mobile)
        eyebrow.set_text(eye)
        title_lbl.set_text(title)
        subtitle_lbl.set_text(sub)

        for child in badges_box.get_children():
            child.destroy()
        for text in badges:
            badges_box.pack_start(app.label(text, 'badge-pill'), False, False, 0)
        badges_box.show_all()

        for child in parts_box.get_children():
            child.destroy()
        for label_text, fid in parts:
            btn = Gtk.Button(label=label_text)
            btn.get_style_context().add_class('pill-btn')
            btn.connect('clicked', lambda _, f=fid: stage.view.set_view(*views[f]))
            btn.connect('enter-notify-event', lambda *_, f=fid, s=stage: s.view.highlight(f))
            btn.connect('leave-notify-event', lambda *_, s=stage: s.view.highlight(0))
            btn.connect('focus-in-event', lambda *_, f=fid, s=stage: s.view.highlight(f))
            btn.connect('focus-out-event', lambda *_, s=stage: s.view.highlight(0))
            parts_box.add(btn)
        parts_box.show_all()

    for mkey, mlabel, *_ in MODELS:
        btn = app.button(mlabel, lambda _, k=mkey: select_model(k), 'pill-btn')
        tabs.pack_start(btn, False, False, 0)
        tab_buttons[mkey] = btn

    select_model(selected_key)

    # Live vitals row (CPU / Memory / GPU).
    vitals = Gtk.Box(spacing=12, homogeneous=True)
    app.content.pack_start(vitals, False, False, 0)

    cpu_sub = (f"{info['cpu_temp']:.0f}°C · " if info.get('cpu_temp') is not None else '') + f"{info['cpu']['cores']}C/{info['cpu']['threads']}T"
    cpu_card, cpu_val, cpu_bar, cpu_sub_lbl = _metric_card(app, 'CPU', '…', cpu_sub, 0.0)
    vitals.pack_start(cpu_card, True, True, 0)

    mem = info['mem']
    mem_sub = f"{format_bytes(mem['used'])} / {format_bytes(mem['total'])}"
    mem_card, mem_val, mem_bar, mem_sub_lbl = _metric_card(app, 'Memory', f"{mem['percent']:.0f}%", mem_sub, mem['percent'] / 100.0)
    vitals.pack_start(mem_card, True, True, 0)

    gpu = info['gpu']
    if gpu.get('util') is not None:
        gpu_sub_parts = []
        if gpu.get('temp') is not None:
            gpu_sub_parts.append(f"{gpu['temp']:.0f}°C")
        if gpu.get('vram_used_mib') is not None and gpu.get('vram_total_mib'):
            gpu_sub_parts.append(f"{gpu['vram_used_mib'] / 1024:.1f}/{gpu['vram_total_mib'] / 1024:.1f} GiB")
        if gpu.get('power_draw') is not None:
            gpu_sub_parts.append(f"{gpu['power_draw']:.0f} W")
        gpu_card, gpu_val, gpu_bar, gpu_sub_lbl = _metric_card(
            app, 'GPU', f"{gpu['util']:.0f}%", ' · '.join(gpu_sub_parts) or gpu['short_name'], gpu['util'] / 100.0)
    else:
        gpu_card, gpu_val, gpu_bar, gpu_sub_lbl = _metric_card(app, 'GPU', '—', gpu['short_name'], 0.0)
    vitals.pack_start(gpu_card, True, True, 0)

    # Lightweight non-blocking live refresh while this page stays mounted.
    alive = [True]
    polling = [False]
    prev_cpu = [info['cpu_snapshot']]

    def apply_vitals(pct, data):
        if not alive[0] or vitals.get_parent() is None:
            return False
        if pct is not None:
            cpu_val.set_text(f'{pct:.0f}%')
            cpu_bar.set_fraction(pct / 100.0)
        c_parts = []
        if data['cpu_temp'] is not None:
            c_parts.append(f"{data['cpu_temp']:.0f}°C")
        c_parts.append(f"load {data['load']:.2f}")
        cpu_sub_lbl.set_text(' · '.join(c_parts))
        m = data['mem']
        if m['total']:
            mem_val.set_text(f"{m['percent']:.0f}%")
            mem_bar.set_fraction(m['percent'] / 100.0)
            mem_sub_lbl.set_text(f"{format_bytes(m['used'])} / {format_bytes(m['total'])}")
        g = data['gpu']
        if g and g.get('util') is not None:
            gpu_val.set_text(f"{g['util']:.0f}%")
            gpu_bar.set_fraction(g['util'] / 100.0)
            gp = []
            if g.get('temp') is not None:
                gp.append(f"{g['temp']:.0f}°C")
            if g.get('vram_used_mib') is not None and g.get('vram_total_mib'):
                gp.append(f"{g['vram_used_mib'] / 1024:.1f}/{g['vram_total_mib'] / 1024:.1f} GiB")
            if g.get('power_draw') is not None:
                gp.append(f"{g['power_draw']:.0f} W")
            if gp:
                gpu_sub_lbl.set_text(' · '.join(gp))
        return False

    def worker():
        try:
            pct = None
            if prev_cpu[0] is not None:
                try:
                    now = system_stats.cpu_snapshot(Path('/proc/stat').read_text())
                    pct = system_stats.cpu_usage(prev_cpu[0], now).get('cpu', 0.0)
                    prev_cpu[0] = now
                except OSError:
                    pass
            data = live_vitals(gpu['pci_vendor'] == 'NVIDIA' or 'nvidia' in gpu['name'].lower())
            if alive[0]:
                GLib.idle_add(apply_vitals, pct, data)
        finally:
            polling[0] = False

    def tick():
        if not alive[0] or vitals.get_parent() is None:
            return False
        if not polling[0]:
            polling[0] = True
            threading.Thread(target=worker, daemon=True).start()
        return True

    timer_id = GLib.timeout_add_seconds(2, tick)

    def cleanup(*_):
        alive[0] = False
        if GLib.MainContext.default().find_source_by_id(timer_id):
            GLib.source_remove(timer_id)

    vitals.connect('destroy', cleanup)

    # Operating system summary card.
    os_card = app.blob()
    os_badge = info['os']['build_id'].upper() if info['os']['build_id'] else info['cpu']['arch']
    os_card.pack_start(_section_header(app, info['os']['name'], 'about_system', os_badge), False, False, 0)
    os_rows = [
        ('Host', info['hostname']),
        ('Kernel', info['kernel']),
        ('Desktop', info['desktop']),
        ('Uptime', info['uptime']),
        ('Shell', info['shell']),
    ]
    if info['packages'] is not None:
        os_rows.append(('Packages', f"{info['packages']} (pacman)"))
    for k, v in os_rows:
        os_card.pack_start(app.divider(), False, False, 0)
        os_card.pack_start(_kv_row(app, k, v), False, False, 0)
    app.content.pack_start(os_card, False, False, 0)

    # Hardware detail cards.
    gpu_card_detail = app.blob()
    gpu_badge = f"{gpu['vram_total_mib'] / 1024:.1f} GiB" if gpu.get('vram_total_mib') else None
    gpu_card_detail.pack_start(_section_header(app, 'Graphics', 'displays', gpu_badge), False, False, 0)
    g_rows = [('Model', gpu['name'])]
    if gpu.get('subvendor'):
        g_rows.append(('Board partner', gpu['subvendor']))
    if gpu.get('driver'):
        g_rows.append(('Driver', gpu['driver']))
    if gpu.get('vram_total_mib'):
        g_rows.append(('Video memory', f"{gpu['vram_total_mib'] / 1024:.2f} GiB ({gpu['vram_total_mib']:.0f} MiB)"))
    if gpu.get('power_limit'):
        g_rows.append(('Power limit', f"{gpu['power_limit']:.0f} W"))
    if gpu.get('clock_gr') is not None and gpu.get('clock_mem') is not None:
        g_rows.append(('Current clocks', f"{gpu['clock_gr']:.0f} MHz core · {gpu['clock_mem']:.0f} MHz mem"))
    for k, v in g_rows:
        gpu_card_detail.pack_start(app.divider(), False, False, 0)
        gpu_card_detail.pack_start(_kv_row(app, k, v), False, False, 0)
    app.content.pack_start(gpu_card_detail, False, False, 0)

    cpu_detail = app.blob()
    cpu_detail.pack_start(_section_header(app, 'Processor', 'about_system', f"{info['cpu']['cores']}C / {info['cpu']['threads']}T"), False, False, 0)
    c_rows = [('Model', info['cpu']['model']), ('Architecture', info['cpu']['arch'])]
    if info['cpu'].get('max_ghz'):
        c_rows.append(('Max clock', f"{info['cpu']['max_ghz']:.2f} GHz"))
    if info['cpu'].get('l3_cache'):
        c_rows.append(('L3 cache', info['cpu']['l3_cache']))
    if info.get('cpu_temp') is not None:
        c_rows.append(('Package temp', f"{info['cpu_temp']:.0f} °C"))
    for k, v in c_rows:
        cpu_detail.pack_start(app.divider(), False, False, 0)
        cpu_detail.pack_start(_kv_row(app, k, v), False, False, 0)
    app.content.pack_start(cpu_detail, False, False, 0)

    board_detail = app.blob()
    board_detail.pack_start(_section_header(app, 'Motherboard & Memory', 'widgets', info['board']['chassis']), False, False, 0)
    b_rows = [
        ('Motherboard', f"{info['board']['vendor']} {info['board']['name']}".strip()),
        ('BIOS', ' · '.join(p for p in (info['board']['bios_version'], info['board']['bios_date']) if p) or '—'),
        ('Memory', f"{format_bytes(mem['total'])} total · {format_bytes(mem['available'])} available"),
    ]
    if mem['swap_total']:
        b_rows.append(('Swap', f"{format_bytes(mem['swap_used'])} / {format_bytes(mem['swap_total'])}"))
    for k, v in b_rows:
        board_detail.pack_start(app.divider(), False, False, 0)
        board_detail.pack_start(_kv_row(app, k, v), False, False, 0)
    app.content.pack_start(board_detail, False, False, 0)

    # Storage card.
    storage_card = app.blob()
    total_storage = sum(d['size'] for d in info['disks'])
    storage_card.pack_start(_section_header(app, 'Storage', 'backups', format_bytes(total_storage) if total_storage else None), False, False, 0)
    if not info['disks']:
        storage_card.pack_start(app.divider(), False, False, 0)
        storage_card.pack_start(_kv_row(app, 'Disks', 'No physical drives detected'), False, False, 0)
    for disk in info['disks']:
        storage_card.pack_start(app.divider(), False, False, 0)
        desc = f"/dev/{disk['name']} · {disk['kind']} · {disk['tran']}"
        if disk['kind'] == 'NVMe SSD' and info.get('nvme_temp') is not None:
            desc += f" · {info['nvme_temp']:.0f}°C"
        storage_card.pack_start(app.setting_row(disk['model'], desc, None, (app.label(format_bytes(disk['size']), 'badge-pill'),)), False, False, 0)
    if info['root_disk']:
        storage_card.pack_start(app.divider(), False, False, 0)
        rd = info['root_disk']
        root_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        root_box.set_margin_start(16)
        root_box.set_margin_end(16)
        root_box.set_margin_top(10)
        root_box.set_margin_bottom(12)
        rline = Gtk.Box(spacing=8)
        rline.pack_start(app.label('Root filesystem (/)', 'row-desc'), True, True, 0)
        rline.pack_end(app.label(f"{format_bytes(rd['used'])} / {format_bytes(rd['total'])} ({rd['percent']:.0f}%)", 'row-title'), False, False, 0)
        root_box.pack_start(rline, False, False, 0)
        rbar = Gtk.ProgressBar()
        rbar.get_style_context().add_class('sys-bar')
        rbar.set_fraction(rd['percent'] / 100.0)
        root_box.pack_start(rbar, False, False, 0)
        storage_card.pack_start(root_box, False, False, 0)
    app.content.pack_start(storage_card, False, False, 0)

    # Displays & Network card.
    if info['monitors'] or info['network'] or info.get('ethernet_controller'):
        dn_card = app.blob()
        dn_card.pack_start(_section_header(app, 'Displays & Network', 'server'), False, False, 0)
        for mon in info['monitors']:
            dn_card.pack_start(app.divider(), False, False, 0)
            spec = f"{mon.get('width', '?')} × {mon.get('height', '?')} @ {mon.get('refreshRate', 0):.0f} Hz · scale {mon.get('scale', 1):g}"
            dn_card.pack_start(_kv_row(app, mon.get('name', 'Display'), spec), False, False, 0)
        for net in info['network']:
            dn_card.pack_start(app.divider(), False, False, 0)
            detail = net['state'] + (f" · {net['speed']}" if net['speed'] else '')
            dn_card.pack_start(_kv_row(app, net['name'], detail), False, False, 0)
        if info.get('ethernet_controller'):
            dn_card.pack_start(app.divider(), False, False, 0)
            dn_card.pack_start(_kv_row(app, 'Ethernet', info['ethernet_controller']), False, False, 0)
        app.content.pack_start(dn_card, False, False, 0)

    # Recognized peripherals with quick navigation to their Settings pages.
    if info['peripherals']:
        p_card = app.blob()
        p_card.pack_start(_section_header(app, 'Peripherals', 'mouse'), False, False, 0)
        for name, desc, target in info['peripherals']:
            p_card.pack_start(app.divider(), False, False, 0)
            p_card.pack_start(app.setting_row(name, desc, target, (app.button('Configure', lambda _, t=target: app.show_page(t), 'pill-btn'),)), False, False, 0)
        app.content.pack_start(p_card, False, False, 0)
