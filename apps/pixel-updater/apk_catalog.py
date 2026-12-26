"""Android APK discovery, pure-Python AXML manifest reader, and version comparison."""
from dataclasses import dataclass, field
from pathlib import Path
import re
import struct
import sys
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

ANDROID_NS = '{http://schemas.android.com/apk/res/android}'
PKG_RE = re.compile(r'^[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+$')


@dataclass
class ApkInfo:
    path: Path
    package: str
    version_name: str
    version_code: int | None
    label: str = ''
    size_bytes: int = 0
    mtime: float = 0.0


@dataclass
class ManagedApp:
    key: str
    title: str
    subtitle: str
    package: str
    icon_kind: str
    project_dir: Path
    apk: ApkInfo | None
    source_version_name: str | None
    source_version_code: int | None
    build_cmd: list[str]
    build_note: str = ''
    permissions: tuple[str, ...] = ()
    is_custom: bool = False
    extra_apks: list[ApkInfo] = field(default_factory=list)


def _decode_utf8_len(data, pos):
    first = data[pos]
    pos += 1
    if first & 0x80:
        first = ((first & 0x7F) << 8) | data[pos]
        pos += 1
    return first, pos


def _decode_utf16_len(data, pos):
    first = struct.unpack_from('<H', data, pos)[0]
    pos += 2
    if first & 0x8000:
        second = struct.unpack_from('<H', data, pos)[0]
        pos += 2
        first = ((first & 0x7FFF) << 16) | second
    return first, pos


def _parse_string_pool(data, offset, size):
    if offset + 28 > len(data):
        return []
    string_count, _style_count, flags, strings_start, _styles_start = struct.unpack_from('<IIIII', data, offset + 8)
    utf8 = bool(flags & (1 << 8))
    offsets_base = offset + 28
    strings_base = offset + strings_start
    result = []
    for idx in range(string_count):
        if offsets_base + (idx + 1) * 4 > offset + size:
            break
        rel = struct.unpack_from('<I', data, offsets_base + idx * 4)[0]
        pos = strings_base + rel
        if pos >= offset + size:
            result.append('')
            continue
        try:
            if utf8:
                _char_len, pos = _decode_utf8_len(data, pos)
                byte_len, pos = _decode_utf8_len(data, pos)
                raw = data[pos:pos + byte_len]
                result.append(raw.decode('utf-8', errors='replace'))
            else:
                char_len, pos = _decode_utf16_len(data, pos)
                raw = data[pos:pos + char_len * 2]
                result.append(raw.decode('utf-16le', errors='replace'))
        except (IndexError, struct.error):
            result.append('')
    return result


def parse_axml_manifest(data):
    """Extract package, versionName, versionCode, and literal label from binary AndroidManifest.xml."""
    if len(data) < 8:
        return {}
    chunk_type, header_size, total_size = struct.unpack_from('<HHI', data, 0)
    if chunk_type != 0x0003:  # RES_XML_TYPE
        return {}
    pos = header_size
    limit = min(len(data), total_size)
    strings = []
    info = {}
    while pos + 8 <= limit:
        ctype, chdr, csize = struct.unpack_from('<HHI', data, pos)
        if csize < 8 or pos + csize > limit:
            break
        if ctype == 0x0001:  # RES_STRING_POOL_TYPE
            strings = _parse_string_pool(data, pos, csize)
        elif ctype == 0x0102 and strings and pos + 36 <= limit:  # RES_XML_START_ELEMENT_TYPE
            _ns_idx, name_idx = struct.unpack_from('<ii', data, pos + 16)
            attr_start, attr_size, attr_count = struct.unpack_from('<HHH', data, pos + 24)
            tag = strings[name_idx] if 0 <= name_idx < len(strings) else ''
            if tag in ('manifest', 'application') and attr_size >= 20:
                attr_pos = pos + 16 + attr_start
                for i in range(attr_count):
                    entry = attr_pos + i * attr_size
                    if entry + 20 > pos + csize:
                        break
                    _a_ns, a_name, a_raw, _v_size, _zero, v_type, v_data = struct.unpack_from('<iiiHBBi', data, entry)
                    attr_name = strings[a_name] if 0 <= a_name < len(strings) else ''
                    if tag == 'manifest':
                        if attr_name == 'package' and 0 <= a_raw < len(strings):
                            info['package'] = strings[a_raw]
                        elif attr_name == 'versionName':
                            if 0 <= a_raw < len(strings):
                                info['version_name'] = strings[a_raw]
                            elif v_type == 0x03 and 0 <= v_data < len(strings):
                                info['version_name'] = strings[v_data]
                        elif attr_name == 'versionCode':
                            if v_type in (0x10, 0x11):  # INT_DEC / INT_HEX
                                info['version_code'] = int(v_data)
                            elif 0 <= a_raw < len(strings) and strings[a_raw].isdigit():
                                info['version_code'] = int(strings[a_raw])
                    elif tag == 'application' and attr_name == 'label':
                        if 0 <= a_raw < len(strings):
                            info['label'] = strings[a_raw]
                        elif v_type == 0x03 and 0 <= v_data < len(strings):
                            info['label'] = strings[v_data]
            if tag == 'application' and 'package' in info:
                break
        pos += csize
    return info


def inspect_apk(path):
    """Read metadata from an .apk file without external SDK tools."""
    apk_path = Path(path)
    if not apk_path.is_file():
        return None
    stat = apk_path.stat()
    parsed = {}
    try:
        with ZipFile(apk_path) as archive:
            if 'AndroidManifest.xml' in archive.namelist():
                parsed = parse_axml_manifest(archive.read('AndroidManifest.xml'))
    except (OSError, BadZipFile, KeyError, struct.error):
        return None
    package = parsed.get('package', '').strip()
    if not package or not PKG_RE.match(package):
        return None
    version_name = parsed.get('version_name') or _version_from_filename(apk_path.name)
    version_code = parsed.get('version_code')
    label = parsed.get('label') or apk_path.stem
    return ApkInfo(
        path=apk_path,
        package=package,
        version_name=version_name,
        version_code=version_code,
        label=label,
        size_bytes=stat.st_size,
        mtime=stat.st_mtime,
    )


def _version_from_filename(name):
    match = re.search(r'(\d+(?:\.\d+)+(?:-[A-Za-z0-9._]+)?)', name)
    return match.group(1) if match else '—'


def read_source_manifest(manifest_path):
    """Read package, versionName, versionCode from an XML source AndroidManifest.xml."""
    path = Path(manifest_path)
    if not path.is_file():
        return None, None, None
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError):
        return None, None, None
    package = root.get('package')
    v_name = root.get(ANDROID_NS + 'versionName')
    raw_code = root.get(ANDROID_NS + 'versionCode')
    v_code = int(raw_code) if raw_code and raw_code.isdigit() else None
    return package, v_name, v_code


def _has_local_sdk(project_dir, platform='android-35', tools='35.0.0'):
    roots = [
        Path.home() / 'Android/Sdk',
        project_dir / '.toolchain/android-sdk',
        project_dir.parent / 'letwidgets/.toolchain/android-sdk',
    ]
    for root in roots:
        if (root / 'platforms' / platform / 'android.jar').is_file() and (
            root / 'build-tools' / tools / 'aapt2'
        ).is_file():
            return True
    return False


def _pick_best_apk(candidates):
    infos = [info for path in candidates if (info := inspect_apk(path)) is not None]
    if not infos:
        return None, []
    infos.sort(key=lambda item: (item.version_code or -1, version_key(item.version_name), item.mtime), reverse=True)
    return infos[0], infos


def version_key(text):
    if not text:
        return ()
    parts = re.findall(r'\d+|[A-Za-z]+', str(text))
    return tuple((0, int(p)) if p.isdigit() else (1, p.lower()) for p in parts)


def discover_apps(repo_root=None):
    """Discover Homelet's Android projects (LetWidgets and Let Island)."""
    root = Path(repo_root) if repo_root else Path(__file__).resolve().parents[2]
    android_root = root / 'apps/android'
    apps = []

    # 1. LetWidgets (standalone release package: local.monochrome.devwidgets)
    lw_dir = android_root / 'letwidgets'
    if lw_dir.is_dir():
        _, src_vname, src_vcode = read_source_manifest(lw_dir / 'app/src/main/AndroidManifest.xml')
        best, all_apks = _pick_best_apk(sorted((lw_dir / 'dist').glob('LetWidgets-*-standalone.apk')))
        has_release_key = (lw_dir / 'signing/standalone/release.p12').is_file()
        offline = ['--offline'] if _has_local_sdk(lw_dir, 'android-35', '35.0.0') else []
        build_cmd = [sys.executable, str(lw_dir / 'build.py'), '--standalone', *offline]
        note = '' if has_release_key else 'Локальный ключ standalone отсутствует — сборка создаст новую подпись'
        apps.append(ManagedApp(
            key='letwidgets',
            title='LetWidgets',
            subtitle='Виджеты часов, погоды, фото и GitHub',
            package=best.package if best else 'local.monochrome.devwidgets',
            icon_kind='widgets',
            project_dir=lw_dir,
            apk=best,
            source_version_name=src_vname,
            source_version_code=src_vcode,
            build_cmd=build_cmd,
            build_note=note,
            permissions=('dnd_access',),
            extra_apks=all_apks,
        ))

    # 2. Let Island (package: local.let.island)
    li_dir = android_root / 'letisland'
    if li_dir.is_dir():
        _, src_vname, src_vcode = read_source_manifest(li_dir / 'app/src/main/AndroidManifest.xml')
        has_release = (li_dir / 'signing/release/island.p12').is_file()
        candidates = sorted((li_dir / 'dist').glob('Let-Island-*.apk'))
        if not has_release:
            candidates += sorted((li_dir / 'build').glob('Let-Island-*.apk'))
        best, all_apks = _pick_best_apk(candidates)
        offline = ['--offline'] if _has_local_sdk(li_dir, 'android-36', '36.0.0') else []
        build_cmd = [sys.executable, str(li_dir / 'build.py'), *(['--local'] if not has_release else []), *offline]
        note = '' if has_release else 'Локальная подпись (--local): перед установкой может потребоваться переустановка'
        apps.append(ManagedApp(
            key='letisland',
            title='Let Island',
            subtitle='Плавающая капсула медиа, таймера и зарядки',
            package=best.package if best else 'local.let.island',
            icon_kind='island',
            project_dir=li_dir,
            apk=best,
            source_version_name=src_vname,
            source_version_code=src_vcode,
            build_cmd=build_cmd,
            build_note=note,
            permissions=('overlay', 'notifications', 'post_notifications'),
            extra_apks=all_apks,
        ))

    return apps


def app_status(app, installed):
    """Compare phone installation against local APK and source tree.

    Returns (state_code, human_label, action_label):
      state_code in {'no_apk', 'not_installed', 'update_ready', 'source_newer', 'up_to_date', 'phone_newer', 'disconnected'}
    """
    if app.apk is None:
        return 'no_apk', 'APK не собран', 'Собрать'
    if installed is None:
        return 'disconnected', f'APK {app.apk.version_name}', 'Установить'
    if not installed.installed:
        return 'not_installed', 'Не установлено', 'Установить'

    local_code = app.apk.version_code
    phone_code = installed.version_code
    source_ahead = (
        app.source_version_code is not None
        and local_code is not None
        and app.source_version_code > local_code
    )

    if local_code is not None and phone_code is not None:
        if local_code > phone_code:
            return 'update_ready', f'Доступно {app.apk.version_name}', 'Обновить'
        if local_code < phone_code:
            return 'phone_newer', f'На Pixel новее ({installed.version_name})', 'Переустановить'
        if source_ahead:
            return 'source_newer', f'Исходник {app.source_version_name} новее APK', 'Собрать и обновить'
        return 'up_to_date', 'Актуально', 'Переустановить'

    # Fallback when versionCode is unavailable
    if version_key(app.apk.version_name) > version_key(installed.version_name):
        return 'update_ready', f'Доступно {app.apk.version_name}', 'Обновить'
    if app.apk.version_name != installed.version_name:
        return 'update_ready', f'APK {app.apk.version_name}', 'Обновить'
    if source_ahead:
        return 'source_newer', f'Исходник {app.source_version_name} новее APK', 'Собрать и обновить'
    return 'up_to_date', 'Актуально', 'Переустановить'


def format_size(size_bytes):
    if size_bytes <= 0:
        return '—'
    if size_bytes < 1024 * 1024:
        return f'{size_bytes / 1024:.0f} КБ'
    return f'{size_bytes / (1024 * 1024):.1f} МБ'
