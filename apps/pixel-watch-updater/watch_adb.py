"""Safe, non-blocking ADB wrapper for Google Pixel Watch 4 (Wireless Debugging & USB)."""
from dataclasses import dataclass
from pathlib import Path
import re
import shutil
import subprocess

PKG_RE = re.compile(r'^[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+$')
ENDPOINT_RE = re.compile(r'^(?:\[[0-9A-Fa-f:]+\]|[A-Za-z0-9.-]+):(\d{1,5})$')
PAIR_CODE_RE = re.compile(r'^\d{6}$')

WATCH_TOKENS = (
    'watch', 'pixel_watch', 'pixelwatch', 'meridian', 'kenai',
    'eos', 'aurora', 'selene', 'sol', 'r11', 'r12', 'wear', 'gwatch',
)
PHONE_TOKENS = (
    'pixel_10', 'pixel_9', 'pixel_8', 'pixel_7', 'pixel_6',
    'blazer', 'mustang', 'frankel', 'caiman', 'komodo', 'tokay', 'shiba', 'husky',
)


@dataclass
class AdbDevice:
    serial: str
    state: str  # device, unauthorized, offline, recovery, ...
    product: str = ''
    model: str = ''
    device: str = ''
    transport_id: str = ''

    @property
    def display_model(self):
        return (self.model or self.device or self.product or self.serial).replace('_', ' ')

    @property
    def is_wireless(self):
        return ':' in self.serial or '_adb-tls-' in self.serial


@dataclass
class MdnsService:
    instance: str
    service_type: str  # _adb-tls-connect._tcp or _adb-tls-pairing._tcp
    endpoint: str
    host: str
    port: int


@dataclass
class DeviceDetails:
    serial: str
    model: str = 'Google Pixel Watch 4'
    android_version: str = ''
    sdk_int: str = ''
    security_patch: str = ''
    battery_level: int | None = None
    charging: bool = False
    device_codename: str = ''
    is_watch: bool = True


@dataclass
class InstalledState:
    package: str
    installed: bool = False
    version_name: str = ''
    version_code: int | None = None
    last_update: str = ''


@dataclass
class ActionResult:
    ok: bool
    message: str
    raw: str = ''
    needs_reinstall: bool = False
    needs_downgrade: bool = False
    needs_watch_confirm: bool = False


def adb_binary():
    return shutil.which('adb')


def _validate_package(package):
    if not package or not PKG_RE.match(package):
        raise ValueError(f'Invalid Android package name: {package!r}')


def validate_endpoint(endpoint):
    text = (endpoint or '').strip()
    match = ENDPOINT_RE.match(text)
    if not match:
        raise ValueError('Enter address as IP:PORT (for example 192.168.1.42:37891).')
    port = int(match.group(1))
    if not (1 <= port <= 65535):
        raise ValueError('Port must be between 1 and 65535.')
    return text


def validate_pairing_code(code):
    digits = re.sub(r'[\s-]+', '', code or '')
    if not PAIR_CODE_RE.match(digits):
        raise ValueError('Pairing code must be a 6-digit number from your Pixel Watch.')
    return digits


def _run(args, timeout=8, stdin_text=None):
    return subprocess.run(args, input=stdin_text, capture_output=True, text=True, timeout=timeout)


def parse_devices_output(output):
    devices = []
    for raw_line in (output or '').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('List of devices') or line.startswith('*'):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial, state = parts[0], parts[1]
        meta = {}
        for token in parts[2:]:
            if ':' in token:
                key, value = token.split(':', 1)
                meta[key] = value
        devices.append(AdbDevice(
            serial=serial,
            state=state,
            product=meta.get('product', ''),
            model=meta.get('model', ''),
            device=meta.get('device', ''),
            transport_id=meta.get('transport_id', ''),
        ))
    return devices


def parse_mdns_services(output):
    services = []
    seen = set()
    for raw_line in (output or '').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('List of') or line.startswith('*'):
            continue
        parts = line.split()
        if len(parts) < 3:
            continue
        instance, stype, endpoint = parts[0], parts[1], parts[2]
        if stype not in ('_adb-tls-connect._tcp', '_adb-tls-pairing._tcp'):
            continue
        if not ENDPOINT_RE.match(endpoint):
            continue
        host, port_str = endpoint.rsplit(':', 1)
        port = int(port_str)
        if not (1 <= port <= 65535):
            continue
        key = (stype, endpoint)
        if key in seen:
            continue
        seen.add(key)
        services.append(MdnsService(
            instance=instance,
            service_type=stype,
            endpoint=endpoint,
            host=host,
            port=port,
        ))
    return services


def list_devices():
    adb = adb_binary()
    if not adb:
        return None, 'adb not found. Install the android-tools package.'
    try:
        res = _run([adb, 'devices', '-l'], timeout=5)
    except (OSError, subprocess.TimeoutExpired) as error:
        return [], f'ADB is not responding: {error}'
    if res.returncode != 0:
        return [], (res.stderr or res.stdout).strip() or 'Failed to run adb'
    return parse_devices_output(res.stdout), ''


def discover_mdns_services():
    adb = adb_binary()
    if not adb:
        return []
    try:
        res = _run([adb, 'mdns', 'services'], timeout=4)
    except (OSError, subprocess.TimeoutExpired):
        return []
    if res.returncode != 0:
        return []
    return parse_mdns_services(res.stdout)


def is_likely_watch(dev):
    text = f'{dev.model} {dev.product} {dev.device} {dev.serial}'.lower()
    if any(tok in text for tok in WATCH_TOKENS):
        return True
    if any(tok in text for tok in PHONE_TOKENS):
        return False
    # Wear OS watches typically connect via Wireless Debugging (IP:port or mDNS TLS)
    return dev.is_wireless


def choose_preferred_watch(devices):
    """Select the best connected Wear OS watch, ignoring USB-attached Pixel phones."""
    if not devices:
        return None
    candidates = [d for d in devices if is_likely_watch(d)]
    if not candidates:
        return None

    def score(dev):
        is_ready = 1 if dev.state == 'device' else 0
        is_unauth = 1 if dev.state == 'unauthorized' else 0
        text = f'{dev.model} {dev.product} {dev.device}'.lower()
        explicit_watch = 1 if any(tok in text for tok in WATCH_TOKENS) else 0
        is_wifi = 1 if dev.is_wireless else 0
        return (is_ready, explicit_watch, is_wifi, is_unauth)

    return max(candidates, key=score)


def parse_battery_dumpsys(text):
    level = None
    charging = False
    for line in (text or '').splitlines():
        stripped = line.strip()
        if stripped.startswith('level:'):
            val = stripped.split(':', 1)[1].strip()
            if val.isdigit():
                level = max(0, min(100, int(val)))
        elif stripped.startswith(('AC powered:', 'USB powered:', 'Wireless powered:', 'Dock powered:')):
            if stripped.split(':', 1)[1].strip().lower() == 'true':
                charging = True
        elif stripped.startswith('status:'):
            val = stripped.split(':', 1)[1].strip()
            if val in ('2', '5'):  # CHARGING or FULL
                charging = True
    return level, charging


def query_device_info(serial):
    adb = adb_binary()
    details = DeviceDetails(serial=serial)
    if not adb:
        return details

    def prop(name):
        try:
            res = _run([adb, '-s', serial, 'shell', 'getprop', name], timeout=4)
            return res.stdout.strip() if res.returncode == 0 else ''
        except (OSError, subprocess.TimeoutExpired):
            return ''

    market = prop('ro.product.marketname') or prop('ro.product.vendor.marketname')
    model = prop('ro.product.model')
    details.model = market or model or 'Google Pixel Watch 4'
    details.android_version = prop('ro.build.version.release')
    details.sdk_int = prop('ro.build.version.sdk')
    details.security_patch = prop('ro.build.version.security_patch')
    details.device_codename = prop('ro.product.device')
    chars = prop('ro.build.characteristics').lower()
    if chars:
        details.is_watch = 'watch' in chars

    try:
        batt = _run([adb, '-s', serial, 'shell', 'dumpsys', 'battery'], timeout=4)
        if batt.returncode == 0:
            details.battery_level, details.charging = parse_battery_dumpsys(batt.stdout)
    except (OSError, subprocess.TimeoutExpired):
        pass
    return details


def parse_package_dumpsys(package, text):
    state = InstalledState(package=package, installed=False)
    if not text or f'Unable to find package: {package}' in text or ('Packages:' not in text and 'versionName=' not in text):
        return state
    v_code = re.search(r'versionCode=(\d+)', text)
    v_name = re.search(r'versionName=([^\s]+)', text)
    updated = re.search(r'lastUpdateTime=([^\n\r]+)', text)
    if not v_code and not v_name:
        return state
    state.installed = True
    if v_code:
        state.version_code = int(v_code.group(1))
    if v_name:
        state.version_name = v_name.group(1).strip()
    if updated:
        state.last_update = updated.group(1).strip()
    return state


def query_package(serial, package):
    _validate_package(package)
    adb = adb_binary()
    if not adb:
        return InstalledState(package=package, installed=False)
    try:
        res = _run([adb, '-s', serial, 'shell', 'dumpsys', 'package', package], timeout=6)
    except (OSError, subprocess.TimeoutExpired):
        return InstalledState(package=package, installed=False)
    return parse_package_dumpsys(package, res.stdout)


def pair_device(endpoint, code, on_line=None):
    """Pair with Pixel Watch Wireless Debugging without exposing the pairing code in argv or logs."""
    adb = adb_binary()
    if not adb:
        return ActionResult(ok=False, message='ADB is not installed.')
    try:
        target = validate_endpoint(endpoint)
        digits = validate_pairing_code(code)
    except ValueError as error:
        return ActionResult(ok=False, message=str(error))

    cmd = [adb, 'pair', target]
    if on_line:
        on_line(f'$ adb pair {target} <pairing-code>')
    try:
        res = _run(cmd, timeout=20, stdin_text=digits + '\n')
    except subprocess.TimeoutExpired:
        return ActionResult(
            ok=False,
            message='Pairing timed out. Keep the "Pair new device" screen open on your Pixel Watch.',
            needs_watch_confirm=True,
        )
    except OSError as error:
        return ActionResult(ok=False, message=str(error))

    raw = (res.stdout + '\n' + res.stderr).strip()
    # Redact pairing code if echoed back
    safe_raw = raw.replace(digits, '******') if digits else raw
    if on_line and safe_raw:
        on_line(safe_raw)
    if res.returncode == 0 and 'successfully paired' in safe_raw.lower():
        return ActionResult(
            ok=True,
            message=f'Paired with {target}. Now connect using the Wireless debugging IP:port.',
            raw=safe_raw,
        )
    return ActionResult(
        ok=False,
        message=safe_raw or 'Pairing failed. Check the pairing port and 6-digit code on your watch.',
        raw=safe_raw,
    )


def connect_device(endpoint, on_line=None):
    adb = adb_binary()
    if not adb:
        return ActionResult(ok=False, message='ADB is not installed.')
    try:
        target = validate_endpoint(endpoint)
    except ValueError as error:
        return ActionResult(ok=False, message=str(error))

    cmd = [adb, 'connect', target]
    if on_line:
        on_line('$ ' + ' '.join(cmd))
    try:
        res = _run(cmd, timeout=12)
    except subprocess.TimeoutExpired:
        return ActionResult(
            ok=False,
            message='Connection timed out. Make sure the watch and PC are on the same Wi-Fi network.',
        )
    except OSError as error:
        return ActionResult(ok=False, message=str(error))

    raw = (res.stdout + '\n' + res.stderr).strip()
    if on_line and raw:
        on_line(raw)
    lower = raw.lower()
    if res.returncode == 0 and ('connected to' in lower or 'already connected' in lower):
        return ActionResult(ok=True, message=f'Connected to Pixel Watch ({target}).', raw=raw)
    return ActionResult(
        ok=False,
        message=raw or f'Could not connect to {target}. Verify Wireless debugging is enabled.',
        raw=raw,
    )


def disconnect_device(endpoint=None, on_line=None):
    adb = adb_binary()
    if not adb:
        return ActionResult(ok=False, message='ADB is not installed.')
    cmd = [adb, 'disconnect']
    if endpoint:
        try:
            cmd.append(validate_endpoint(endpoint))
        except ValueError:
            cmd.append(endpoint)
    if on_line:
        on_line('$ ' + ' '.join(cmd))
    try:
        res = _run(cmd, timeout=8)
    except (OSError, subprocess.TimeoutExpired) as error:
        return ActionResult(ok=False, message=str(error))
    raw = (res.stdout + '\n' + res.stderr).strip()
    if on_line and raw:
        on_line(raw)
    return ActionResult(ok=res.returncode == 0, message='Disconnected wireless watch session.', raw=raw)


def classify_install_error(raw_output):
    text = raw_output or ''
    if 'INSTALL_FAILED_UPDATE_INCOMPATIBLE' in text or 'INSTALL_PARSE_FAILED_INCONSISTENT_CERTIFICATES' in text:
        return ActionResult(
            ok=False,
            message='APK signature differs from the installed version. You can reinstall to replace the signature (settings will reset).',
            raw=text,
            needs_reinstall=True,
        )
    if 'INSTALL_FAILED_VERSION_DOWNGRADE' in text:
        return ActionResult(
            ok=False,
            message='A newer version is already installed on your watch. Enable "Downgrade (-d)" or build a newer APK.',
            raw=text,
            needs_downgrade=True,
        )
    if 'INSTALL_FAILED_USER_RESTRICTED' in text or 'INSTALL_FAILED_ABORTED' in text:
        return ActionResult(
            ok=False,
            message='Installation was rejected on the watch. Wake Pixel Watch 4 and confirm on screen.',
            raw=text,
            needs_watch_confirm=True,
        )
    if 'device unauthorized' in text.lower():
        return ActionResult(
            ok=False,
            message='Confirm "Allow debugging" on your Google Pixel Watch 4 screen.',
            raw=text,
            needs_watch_confirm=True,
        )
    if 'device offline' in text.lower() or 'not found' in text.lower() or 'closed' in text.lower():
        return ActionResult(
            ok=False,
            message='Pixel Watch 4 disconnected over Wi-Fi. Keep Wireless debugging open and reconnect.',
            raw=text,
        )
    first_err = next((ln.strip() for ln in text.splitlines() if 'Failure' in ln or 'adb:' in ln or 'error' in ln.lower()), '')
    return ActionResult(ok=False, message=first_err or 'Failed to install APK via ADB.', raw=text)


def install_apk(serial, apk_path, allow_downgrade=False, on_line=None):
    adb = adb_binary()
    if not adb:
        return ActionResult(ok=False, message='ADB is not installed.')
    path = Path(apk_path)
    if not path.is_file():
        return ActionResult(ok=False, message=f'APK file not found: {path.name}')
    cmd = [adb, '-s', serial, 'install', '-r']
    if allow_downgrade:
        cmd.append('-d')
    cmd.append(str(path))
    if on_line:
        on_line('$ ' + ' '.join(cmd))
    lines = []
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        assert proc.stdout is not None
        for line in proc.stdout:
            clean = line.rstrip('\r\n')
            if clean:
                lines.append(clean)
                if on_line:
                    on_line(clean)
        code = proc.wait(timeout=120)
    except subprocess.TimeoutExpired:
        proc.kill()
        return ActionResult(
            ok=False,
            message='Timed out after 120s. Check Wi-Fi connection and wake Pixel Watch 4.',
            raw='\n'.join(lines),
            needs_watch_confirm=True,
        )
    except OSError as error:
        return ActionResult(ok=False, message=str(error))

    raw = '\n'.join(lines)
    if code == 0 and 'Success' in raw:
        return ActionResult(ok=True, message=f'Successfully installed: {path.name}', raw=raw)
    return classify_install_error(raw)


def uninstall_package(serial, package, on_line=None):
    _validate_package(package)
    adb = adb_binary()
    if not adb:
        return ActionResult(ok=False, message='ADB is not installed.')
    cmd = [adb, '-s', serial, 'uninstall', package]
    if on_line:
        on_line('$ ' + ' '.join(cmd))
    try:
        res = _run(cmd, timeout=25)
    except (OSError, subprocess.TimeoutExpired) as error:
        return ActionResult(ok=False, message=str(error))
    raw = (res.stdout + '\n' + res.stderr).strip()
    if on_line and raw:
        on_line(raw)
    if res.returncode == 0 and 'Success' in raw:
        return ActionResult(ok=True, message=f'Uninstalled: {package}', raw=raw)
    return ActionResult(ok=False, message=raw or 'Failed to uninstall package', raw=raw)


def launch_package(serial, package, on_line=None):
    _validate_package(package)
    adb = adb_binary()
    if not adb:
        return ActionResult(ok=False, message='ADB is not installed.')
    cmd = [adb, '-s', serial, 'shell', 'monkey', '-p', package, '-c', 'android.intent.category.LAUNCHER', '1']
    if on_line:
        on_line('$ ' + ' '.join(cmd))
    try:
        res = _run(cmd, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as error:
        return ActionResult(ok=False, message=str(error))
    raw = (res.stdout + '\n' + res.stderr).strip()
    if res.returncode == 0 and 'Events injected: 1' in raw:
        return ActionResult(ok=True, message=f'Launched on Watch: {package}', raw=raw)
    return ActionResult(ok=False, message='No launchable activity (watch faces are selected via long-press on the watch).', raw=raw)


def open_watch_settings(serial, target, package=None, on_line=None):
    adb = adb_binary()
    if not adb:
        return ActionResult(ok=False, message='ADB is not installed.')
    if package is not None:
        _validate_package(package)

    if target == 'app_info' and package:
        intent = ['am', 'start', '-a', 'android.settings.APPLICATION_DETAILS_SETTINGS', '-d', f'package:{package}']
        label = 'App info'
    elif target == 'dev_options':
        intent = ['am', 'start', '-a', 'android.settings.APPLICATION_DEVELOPMENT_SETTINGS']
        label = 'Developer options'
    else:
        return ActionResult(ok=False, message=f'Unknown settings screen: {target}')

    cmd = [adb, '-s', serial, 'shell', *intent]
    if on_line:
        on_line('$ ' + ' '.join(cmd))
    try:
        res = _run(cmd, timeout=8)
    except (OSError, subprocess.TimeoutExpired) as error:
        return ActionResult(ok=False, message=str(error))
    raw = (res.stdout + '\n' + res.stderr).strip()
    if on_line and raw:
        on_line(raw)
    if res.returncode == 0 and 'Error' not in raw:
        return ActionResult(ok=True, message=f'Opened "{label}" on Pixel Watch 4.', raw=raw)
    return ActionResult(ok=False, message=f'Failed to open "{label}": {raw}', raw=raw)


def reconnect_offline(on_line=None):
    adb = adb_binary()
    if not adb:
        return ActionResult(ok=False, message='ADB is not installed.')
    cmd = [adb, 'reconnect', 'offline']
    if on_line:
        on_line('$ ' + ' '.join(cmd))
    try:
        res = _run(cmd, timeout=8)
    except (OSError, subprocess.TimeoutExpired) as error:
        return ActionResult(ok=False, message=str(error))
    raw = (res.stdout + '\n' + res.stderr).strip()
    if on_line and raw:
        on_line(raw)
    return ActionResult(ok=res.returncode == 0, message='ADB reconnect completed.', raw=raw)


def run_build(cmd, cwd, on_line=None):
    if on_line:
        on_line('$ ' + ' '.join(str(x) for x in cmd))
    lines = []
    try:
        proc = subprocess.Popen(
            [str(x) for x in cmd],
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        assert proc.stdout is not None
        for line in proc.stdout:
            clean = line.rstrip('\r\n')
            if clean:
                lines.append(clean)
                if on_line:
                    on_line(clean)
        code = proc.wait(timeout=180)
    except subprocess.TimeoutExpired:
        proc.kill()
        return ActionResult(ok=False, message='Build timed out after 3 minutes.', raw='\n'.join(lines))
    except OSError as error:
        return ActionResult(ok=False, message=str(error))
    raw = '\n'.join(lines)
    if code == 0:
        return ActionResult(ok=True, message='Watch APK build completed successfully.', raw=raw)
    last_err = lines[-1] if lines else 'Watch APK build failed'
    return ActionResult(ok=False, message=last_err, raw=raw)
