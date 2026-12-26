"""Safe, non-blocking ADB wrapper for wired Google Pixel updates and permission prompts."""
from dataclasses import dataclass, field
from pathlib import Path
import re
import shutil
import subprocess

PKG_RE = re.compile(r'^[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+$')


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


@dataclass
class DeviceDetails:
    serial: str
    model: str = 'Google Pixel'
    android_version: str = ''
    sdk_int: str = ''
    security_patch: str = ''
    battery_level: int | None = None
    charging: bool = False
    device_codename: str = ''


@dataclass
class InstalledState:
    package: str
    installed: bool = False
    version_name: str = ''
    version_code: int | None = None
    last_update: str = ''
    permissions: dict[str, bool | None] = field(default_factory=dict)


@dataclass
class ActionResult:
    ok: bool
    message: str
    raw: str = ''
    needs_reinstall: bool = False
    needs_downgrade: bool = False
    needs_phone_confirm: bool = False


def adb_binary():
    return shutil.which('adb')


def _validate_package(package):
    if not package or not PKG_RE.match(package):
        raise ValueError(f'Invalid Android package name: {package!r}')


def _run(args, timeout=8):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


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


def list_devices():
    adb = adb_binary()
    if not adb:
        return None, 'Утилита adb не найдена. Установите пакет android-tools.'
    try:
        res = _run([adb, 'devices', '-l'], timeout=5)
    except (OSError, subprocess.TimeoutExpired) as error:
        return [], f'ADB не отвечает: {error}'
    if res.returncode != 0:
        return [], (res.stderr or res.stdout).strip() or 'Ошибка запуска adb'
    return parse_devices_output(res.stdout), ''


def choose_preferred_device(devices):
    if not devices:
        return None

    def score(dev):
        is_ready = 1 if dev.state == 'device' else 0
        is_unauth = 1 if dev.state == 'unauthorized' else 0
        text = f'{dev.model} {dev.product} {dev.device}'.lower()
        is_pixel = 1 if any(tok in text for tok in ('pixel', 'blazer', 'mustang', 'frankel', 'caiman', 'komodo')) else 0
        is_usb = 0 if ':' in dev.serial else 1
        return (is_ready, is_pixel, is_usb, is_unauth)

    return max(devices, key=score)


def parse_battery_dumpsys(text):
    level = None
    charging = False
    for line in (text or '').splitlines():
        stripped = line.strip()
        if stripped.startswith('level:'):
            val = stripped.split(':', 1)[1].strip()
            if val.isdigit():
                level = max(0, min(100, int(val)))
        elif stripped.startswith(('AC powered:', 'USB powered:', 'Wireless powered:')):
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
    details.model = market or model or 'Google Pixel'
    details.android_version = prop('ro.build.version.release')
    details.sdk_int = prop('ro.build.version.sdk')
    details.security_patch = prop('ro.build.version.security_patch')
    details.device_codename = prop('ro.product.device')

    try:
        batt = _run([adb, '-s', serial, 'shell', 'dumpsys', 'battery'], timeout=4)
        if batt.returncode == 0:
            details.battery_level, details.charging = parse_battery_dumpsys(batt.stdout)
    except (OSError, subprocess.TimeoutExpired):
        pass
    return details


def parse_package_dumpsys(package, text):
    state = InstalledState(package=package, installed=False)
    if not text or f'Unable to find package: {package}' in text or 'Packages:' not in text and 'versionName=' not in text:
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
    post_notif = re.search(r'android\.permission\.POST_NOTIFICATIONS:\s*granted=(true|false)', text)
    if post_notif:
        state.permissions['post_notifications'] = post_notif.group(1) == 'true'
    return state


def query_package(serial, package, wanted_permissions=()):
    _validate_package(package)
    adb = adb_binary()
    if not adb:
        return InstalledState(package=package, installed=False)
    try:
        res = _run([adb, '-s', serial, 'shell', 'dumpsys', 'package', package], timeout=6)
    except (OSError, subprocess.TimeoutExpired):
        return InstalledState(package=package, installed=False)
    state = parse_package_dumpsys(package, res.stdout)
    if not state.installed:
        return state

    if 'overlay' in wanted_permissions:
        try:
            op = _run([adb, '-s', serial, 'shell', 'appops', 'get', package, 'SYSTEM_ALERT_WINDOW'], timeout=4)
            out = (op.stdout or '').lower()
            if 'allow' in out:
                state.permissions['overlay'] = True
            elif any(tok in out for tok in ('deny', 'ignore', 'default', 'errored', 'no operations')):
                state.permissions['overlay'] = False
        except (OSError, subprocess.TimeoutExpired):
            state.permissions['overlay'] = None

    if 'notifications' in wanted_permissions:
        try:
            nl = _run([adb, '-s', serial, 'shell', 'settings', 'get', 'secure', 'enabled_notification_listeners'], timeout=4)
            out = nl.stdout.strip()
            if nl.returncode == 0 and out != 'null':
                state.permissions['notifications'] = (package + '/') in out
            else:
                state.permissions['notifications'] = False
        except (OSError, subprocess.TimeoutExpired):
            state.permissions['notifications'] = None

    if 'dnd_access' in wanted_permissions:
        try:
            pol = _run([adb, '-s', serial, 'shell', 'dumpsys', 'notification', '--noredact'], timeout=5)
            if pol.returncode == 0:
                if 'NotificationPolicy' in pol.stdout or 'PolicyAccess' in pol.stdout:
                    state.permissions['dnd_access'] = package in pol.stdout
                else:
                    state.permissions['dnd_access'] = None
        except (OSError, subprocess.TimeoutExpired):
            state.permissions['dnd_access'] = None

    return state


def classify_install_error(raw_output):
    text = raw_output or ''
    if 'INSTALL_FAILED_UPDATE_INCOMPATIBLE' in text or 'INSTALL_PARSE_FAILED_INCONSISTENT_CERTIFICATES' in text:
        return ActionResult(
            ok=False,
            message='Подпись APK отличается от установленной версии. Можно переустановить с заменой подписи (данные приложения сбросятся).',
            raw=text,
            needs_reinstall=True,
        )
    if 'INSTALL_FAILED_VERSION_DOWNGRADE' in text:
        return ActionResult(
            ok=False,
            message='На Pixel уже установлена более новая версия. Включите «Разрешить даунгрейд (-d)» или соберите свежий APK.',
            raw=text,
            needs_downgrade=True,
        )
    if 'INSTALL_FAILED_USER_RESTRICTED' in text or 'INSTALL_FAILED_ABORTED' in text:
        return ActionResult(
            ok=False,
            message='Установка отклонена на телефоне. Разблокируйте Pixel 10 Pro и подтвердите установку по USB на экране.',
            raw=text,
            needs_phone_confirm=True,
        )
    if 'device unauthorized' in text.lower():
        return ActionResult(
            ok=False,
            message='Подтвердите запрос «Разрешить отладку по USB» на экране Google Pixel 10 Pro.',
            raw=text,
            needs_phone_confirm=True,
        )
    if 'device offline' in text.lower() or 'not found' in text.lower():
        return ActionResult(
            ok=False,
            message='Pixel 10 Pro отключился во время установки. Проверьте кабель USB-C и повторите.',
            raw=text,
        )
    first_err = next((ln.strip() for ln in text.splitlines() if 'Failure' in ln or 'adb:' in ln or 'error' in ln.lower()), '')
    return ActionResult(ok=False, message=first_err or 'Не удалось установить APK через ADB.', raw=text)


def install_apk(serial, apk_path, allow_downgrade=False, on_line=None):
    adb = adb_binary()
    if not adb:
        return ActionResult(ok=False, message='ADB не установлен.')
    path = Path(apk_path)
    if not path.is_file():
        return ActionResult(ok=False, message=f'Файл APK не найден: {path.name}')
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
        code = proc.wait(timeout=90)
    except subprocess.TimeoutExpired:
        proc.kill()
        return ActionResult(
            ok=False,
            message='Истекло время ожидания (90 с). Возможно, Pixel ждёт подтверждения установки на экране.',
            raw='\n'.join(lines),
            needs_phone_confirm=True,
        )
    except OSError as error:
        return ActionResult(ok=False, message=str(error))

    raw = '\n'.join(lines)
    if code == 0 and 'Success' in raw:
        return ActionResult(ok=True, message=f'Успешно установлено: {path.name}', raw=raw)
    return classify_install_error(raw)


def uninstall_package(serial, package, on_line=None):
    _validate_package(package)
    adb = adb_binary()
    if not adb:
        return ActionResult(ok=False, message='ADB не установлен.')
    cmd = [adb, '-s', serial, 'uninstall', package]
    if on_line:
        on_line('$ ' + ' '.join(cmd))
    try:
        res = _run(cmd, timeout=20)
    except (OSError, subprocess.TimeoutExpired) as error:
        return ActionResult(ok=False, message=str(error))
    raw = (res.stdout + '\n' + res.stderr).strip()
    if on_line and raw:
        on_line(raw)
    if res.returncode == 0 and 'Success' in raw:
        return ActionResult(ok=True, message=f'Удалено: {package}', raw=raw)
    return ActionResult(ok=False, message=raw or 'Не удалось удалить приложение', raw=raw)


def launch_package(serial, package, on_line=None):
    _validate_package(package)
    adb = adb_binary()
    if not adb:
        return ActionResult(ok=False, message='ADB не установлен.')
    cmd = [adb, '-s', serial, 'shell', 'monkey', '-p', package, '-c', 'android.intent.category.LAUNCHER', '1']
    if on_line:
        on_line('$ ' + ' '.join(cmd))
    try:
        res = _run(cmd, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as error:
        return ActionResult(ok=False, message=str(error))
    raw = (res.stdout + '\n' + res.stderr).strip()
    if res.returncode == 0 and 'Events injected: 1' in raw:
        return ActionResult(ok=True, message=f'Запущено на Pixel: {package}', raw=raw)
    return ActionResult(ok=False, message='Не удалось открыть приложение (возможно, экран заблокирован).', raw=raw)


def open_phone_settings(serial, target, package=None, on_line=None):
    """Open the exact Android Settings screen on Pixel so the user can confirm permissions."""
    adb = adb_binary()
    if not adb:
        return ActionResult(ok=False, message='ADB не установлен.')
    if package is not None:
        _validate_package(package)

    if target == 'app_info' and package:
        intent = ['am', 'start', '-a', 'android.settings.APPLICATION_DETAILS_SETTINGS', '-d', f'package:{package}']
        label = 'О приложении'
    elif target == 'overlay' and package:
        intent = ['am', 'start', '-a', 'android.settings.action.MANAGE_OVERLAY_PERMISSION', '-d', f'package:{package}']
        label = 'Поверх других приложений'
    elif target == 'notifications':
        intent = ['am', 'start', '-a', 'android.settings.ACTION_NOTIFICATION_LISTENER_SETTINGS']
        label = 'Доступ к уведомлениям'
    elif target == 'post_notifications' and package:
        intent = ['am', 'start', '-a', 'android.settings.APP_NOTIFICATION_SETTINGS', '--es', 'android.provider.extra.APP_PACKAGE', package]
        label = 'Уведомления приложения'
    elif target == 'dnd_access':
        intent = ['am', 'start', '-a', 'android.settings.NOTIFICATION_POLICY_ACCESS_SETTINGS']
        label = 'Доступ к «Не беспокоить»'
    elif target == 'unknown_sources' and package:
        intent = ['am', 'start', '-a', 'android.settings.MANAGE_UNKNOWN_APP_SOURCES', '-d', f'package:{package}']
        label = 'Установка неизвестных приложений'
    elif target == 'dev_options':
        intent = ['am', 'start', '-a', 'android.settings.APPLICATION_DEVELOPMENT_SETTINGS']
        label = 'Для разработчиков'
    else:
        return ActionResult(ok=False, message=f'Неизвестный экран настроек: {target}')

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
        return ActionResult(ok=True, message=f'Открыт экран «{label}» на Pixel — подтвердите действие на телефоне.', raw=raw)
    return ActionResult(ok=False, message=f'Не удалось открыть «{label}»: {raw}', raw=raw)


def reconnect_offline(on_line=None):
    adb = adb_binary()
    if not adb:
        return ActionResult(ok=False, message='ADB не установлен.')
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
    return ActionResult(ok=res.returncode == 0, message='Повторное подключение ADB выполнено.', raw=raw)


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
        return ActionResult(ok=False, message='Сборка превысила лимит 3 минуты.', raw='\n'.join(lines))
    except OSError as error:
        return ActionResult(ok=False, message=str(error))
    raw = '\n'.join(lines)
    if code == 0:
        return ActionResult(ok=True, message='Сборка APK завершена успешно.', raw=raw)
    last_err = lines[-1] if lines else 'Ошибка сборки APK'
    return ActionResult(ok=False, message=last_err, raw=raw)
