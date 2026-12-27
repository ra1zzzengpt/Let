"""Wear OS watchface & APK discovery, pure-Python AXML manifest reader, and version comparison."""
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
    is_watchface: bool = False
    is_watch_app: bool = False


@dataclass
class ManagedWatchApp:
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
    is_watchface: bool = True
    can_build: bool = True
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
    """Extract package, versionName, versionCode, label, and Wear OS watchface flags from binary AXML."""
    if len(data) < 8:
        return {}
    chunk_type, header_size, total_size = struct.unpack_from('<HHI', data, 0)
    if chunk_type != 0x0003:  # RES_XML_TYPE
        return {}
    pos = header_size
    limit = min(len(data), total_size)
    strings = []
    info = {'is_watchface': False, 'is_watch_app': False}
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
            if tag in ('manifest', 'application', 'uses-feature', 'property') and attr_size >= 20:
                attr_pos = pos + 16 + attr_start
                for i in range(attr_count):
                    entry = attr_pos + i * attr_size
                    if entry + 20 > pos + csize:
                        break
                    _a_ns, a_name, a_raw, _v_size, _zero, v_type, v_data = struct.unpack_from('<iiiHBBi', data, entry)
                    attr_name = strings[a_name] if 0 <= a_name < len(strings) else ''
                    str_val = (
                        strings[a_raw] if 0 <= a_raw < len(strings)
                        else (strings[v_data] if v_type == 0x03 and 0 <= v_data < len(strings) else '')
                    )
                    if tag == 'manifest':
                        if attr_name == 'package' and str_val:
                            info['package'] = str_val
                        elif attr_name == 'versionName' and str_val:
                            info['version_name'] = str_val
                        elif attr_name == 'versionCode':
                            if v_type in (0x10, 0x11):
                                info['version_code'] = int(v_data)
                            elif str_val.isdigit():
                                info['version_code'] = int(str_val)
                    elif tag == 'application':
                        if attr_name == 'label' and str_val:
                            info['label'] = str_val
                        elif attr_name == 'hasCode' and v_type == 0x12 and v_data == 0:
                            info['has_code_false'] = True
                    elif tag == 'uses-feature' and attr_name == 'name' and str_val == 'android.hardware.type.watch':
                        info['is_watch_app'] = True
                    elif tag == 'property' and attr_name == 'name' and str_val == 'com.google.wear.watchface.format.version':
                        info['is_watchface'] = True
                        info['is_watch_app'] = True
        pos += csize
    if info.get('is_watch_app') and info.get('has_code_false'):
        info['is_watchface'] = True
    return info


def inspect_apk(path):
    """Read metadata from a Wear OS .apk file without external SDK tools."""
    apk_path = Path(path)
    if not apk_path.is_file():
        return None
    stat = apk_path.stat()
    parsed = {}
    has_watchface_xml = False
    try:
        with ZipFile(apk_path) as archive:
            names = archive.namelist()
            if 'AndroidManifest.xml' in names:
                parsed = parse_axml_manifest(archive.read('AndroidManifest.xml'))
            has_watchface_xml = any(n.endswith('watchface.xml') for n in names)
    except (OSError, BadZipFile, KeyError, struct.error):
        return None
    package = parsed.get('package', '').strip()
    if not package or not PKG_RE.match(package):
        return None
    version_name = parsed.get('version_name') or _version_from_filename(apk_path.name)
    version_code = parsed.get('version_code')
    label = parsed.get('label') or apk_path.stem
    is_wf = bool(parsed.get('is_watchface') or has_watchface_xml)
    is_watch = bool(parsed.get('is_watch_app') or is_wf)
    return ApkInfo(
        path=apk_path,
        package=package,
        version_name=version_name,
        version_code=version_code,
        label=label,
        size_bytes=stat.st_size,
        mtime=stat.st_mtime,
        is_watchface=is_wf,
        is_watch_app=is_watch,
    )


def _version_from_filename(name):
    match = re.search(r'(\d+(?:\.\d+)+(?:-[A-Za-z0-9._]+)?)', name)
    return match.group(1) if match else '—'


def read_source_manifest(manifest_path):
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


def _has_local_sdk(repo_root, platform='android-35', tools='35.0.0'):
    roots = [
        Path.home() / 'Android/Sdk',
        repo_root / 'apps/android/letwidgets/.toolchain/android-sdk',
        repo_root / 'apps/wear-os/watchfaces/.toolchain/android-sdk',
    ]
    for root in roots:
        if (root / 'platforms' / platform / 'android.jar').is_file() and (
            root / 'build-tools' / tools / 'aapt2'
        ).is_file():
            return True
    return False


def version_key(text):
    if not text:
        return ()
    parts = re.findall(r'\d+|[A-Za-z]+', str(text))
    return tuple((0, int(p)) if p.isdigit() else (1, p.lower()) for p in parts)


def _pick_best_apk(candidates):
    infos = [info for path in candidates if (info := inspect_apk(path)) is not None]
    if not infos:
        return None, []
    infos.sort(key=lambda item: (item.version_code or -1, version_key(item.version_name), item.mtime), reverse=True)
    return infos[0], infos


def discover_watchfaces(repo_root=None):
    """Discover Homelet's Wear OS watchfaces (Let Bubble Arcs)."""
    root = Path(repo_root) if repo_root else Path(__file__).resolve().parents[2]
    wf_dir = root / 'apps/wear-os/watchfaces'
    apps = []

    if wf_dir.is_dir():
        pkg, src_vname, src_vcode = read_source_manifest(wf_dir / 'bubble/src/main/AndroidManifest.xml')
        candidates = sorted((wf_dir / 'dist').glob('Let-Bubble-Arcs-*.apk'))
        best, all_apks = _pick_best_apk(candidates)
        signing = wf_dir / 'signing/arcs'
        has_key = (signing / 'release.p12').is_file() and (signing / 'password.txt').is_file()
        offline = ['--offline'] if _has_local_sdk(root, 'android-35', '35.0.0') else []
        build_cmd = [sys.executable, str(wf_dir / 'build.py'), *offline]
        note = '' if has_key else 'Restore signing/arcs/ (release.p12 & password.txt) to build signed updates'
        apps.append(ManagedWatchApp(
            key='bubble_arcs',
            title='Let Bubble Arcs',
            subtitle='Pixel Inflate bubble digits, 6 Material 3 complications & 6 palettes',
            package=best.package if best else (pkg or 'dev.homelet.watchface.arcs'),
            icon_kind='watchface',
            project_dir=wf_dir,
            apk=best,
            source_version_name=src_vname,
            source_version_code=src_vcode,
            build_cmd=build_cmd,
            build_note=note,
            is_watchface=True,
            can_build=has_key,
            extra_apks=all_apks,
        ))

    return apps


def app_status(app, installed):
    """Compare watch installation against local APK and source tree.

    Returns (state_code, human_label, action_label).
    """
    if app.apk is None:
        return 'no_apk', 'APK not built', 'Build'
    if installed is None:
        return 'disconnected', f'APK {app.apk.version_name}', 'Install'
    if not installed.installed:
        return 'not_installed', 'Not installed', 'Install'

    local_code = app.apk.version_code
    watch_code = installed.version_code
    source_ahead = (
        app.source_version_code is not None
        and local_code is not None
        and app.source_version_code > local_code
    )

    if local_code is not None and watch_code is not None:
        if local_code > watch_code:
            return 'update_ready', f'{app.apk.version_name} available', 'Update'
        if local_code < watch_code:
            return 'watch_newer', f'Newer on Watch ({installed.version_name})', 'Reinstall'
        if source_ahead:
            return 'source_newer', f'Source {app.source_version_name} newer than APK', 'Build & update' if app.can_build else 'Reinstall'
        return 'up_to_date', 'Up to date', 'Reinstall'

    if version_key(app.apk.version_name) > version_key(installed.version_name):
        return 'update_ready', f'{app.apk.version_name} available', 'Update'
    if app.apk.version_name != installed.version_name:
        return 'update_ready', f'APK {app.apk.version_name}', 'Update'
    if source_ahead:
        return 'source_newer', f'Source {app.source_version_name} newer than APK', 'Build & update' if app.can_build else 'Reinstall'
    return 'up_to_date', 'Up to date', 'Reinstall'


def format_size(size_bytes):
    if size_bytes <= 0:
        return '—'
    if size_bytes < 1024 * 1024:
        return f'{size_bytes / 1024:.0f} KB'
    return f'{size_bytes / (1024 * 1024):.1f} MB'
