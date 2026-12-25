"""Configuration, app matching, layout building and daemon sync for Let Dock."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile

CONFIG = Path(os.getenv('XDG_CONFIG_HOME', Path.home() / '.config'))
STATE_DIR = Path(os.getenv('XDG_STATE_HOME', Path.home() / '.local/state')) / 'homelet'
STATE = STATE_DIR / 'dock.json'

POSITIONS = ('bottom', 'top', 'left', 'right')
AUTOHIDE_MODES = ('never', 'smart', 'always')
CLICK_ACTIONS = ('cycle', 'picker', 'focus')
MONITOR_RE = re.compile(r'^[A-Za-z0-9_.:-]+$')
DESKTOP_ID_RE = re.compile(r'^[A-Za-z0-9_.+@-]+$')

GENERIC_EXES = frozenset({
    'env', 'flatpak', 'java', 'python', 'python3', 'sh', 'bash', 'zsh', 'fish',
    'electron', 'node', 'wine', 'steam-runtime', 'xdg-open',
})

PREFERRED_DEFAULTS = (
    ('kitty', 'alacritty', 'wezterm', 'foot', 'com.mitchellh.ghostty'),
    ('zen', 'zen-browser', 'app.zen_browser.zen', 'firefox', 'chromium', 'google-chrome'),
    ('org.gnome.nautilus', 'thunar', 'org.kde.dolphin', 'pcmanfm'),
    ('code', 'clion', 'jetbrains-clion', 'rustrover', 'jetbrains-rustrover', 'neovide'),
    ('org.telegram.desktop', 'telegramdesktop', 'discord', 'vesktop'),
    ('spotify', 'com.spotify.client'),
    ('homelet-settings',),
)

DEFAULTS = {
    'enabled': True,
    'position': 'bottom',
    'floating': True,
    'on_top': True,
    'exclusive': False,
    'autohide': 'smart',
    'autohide_delay': 800,
    'monitor': 'all',
    'icon_size': 44,
    'spacing': 8,
    'radius': 22,
    'edge_margin': 10,
    'icon_tiles': True,
    'hover_zoom': True,
    'show_launcher': True,
    'show_running': True,
    'isolate_workspaces': False,
    'click_action': 'cycle',
    'pinned': None,
}

BOUNDS = {
    'autohide_delay': (150, 3000),
    'icon_size': (28, 64),
    'spacing': (2, 20),
    'radius': (8, 32),
    'edge_margin': (0, 28),
}


@dataclass(frozen=True)
class AppEntry:
    desktop_id: str
    name: str
    comment: str = ''
    icon: object = None
    wm_class: str = ''
    executable: str = ''
    should_show: bool = True


def strip_desktop_extension(raw):
    """Strip one trailing '.desktop' from a Gio.AppInfo desktop filename."""
    if not isinstance(raw, str):
        return ''
    value = raw.strip()
    if value.casefold().endswith('.desktop'):
        value = value[:-8]
    if not value or '/' in value or '\\' in value or not DESKTOP_ID_RE.fullmatch(value):
        return ''
    return value


def normalize_desktop_id(raw, catalog=None):
    """Normalize a desktop ID idempotently (preserving IDs like org.telegram.desktop)."""
    if not isinstance(raw, str):
        return ''
    value = raw.strip()
    if not value or '/' in value or '\\' in value or not DESKTOP_ID_RE.fullmatch(value):
        return ''
    low = value.casefold()
    if low.endswith('.desktop'):
        stripped = value[:-8]
        if catalog:
            cat_keys = {k.casefold() for k in catalog}
            if low in cat_keys:
                return value
            if stripped.casefold() in cat_keys:
                return stripped
        if low.endswith('.desktop.desktop') or value.count('.') == 1:
            return stripped if stripped and DESKTOP_ID_RE.fullmatch(stripped) else ''
    return value


def _clamp_int(value, default, low, high):
    try:
        if isinstance(value, bool):
            raise TypeError
        parsed = int(round(float(value)))
    except (TypeError, ValueError):
        return default
    return max(low, min(high, parsed))


def _bool(value, default):
    if isinstance(value, bool):
        return value
    return default


def default_pinned(catalog=None):
    """Choose sensible initial pinned apps from installed entries."""
    if catalog is None:
        catalog = installed_catalog()
    by_lower = {entry.desktop_id.casefold(): entry.desktop_id for entry in catalog.values()}
    chosen = []
    for group in PREFERRED_DEFAULTS:
        for candidate in group:
            match = by_lower.get(candidate.casefold())
            if match and match not in chosen:
                chosen.append(match)
                break
    if not chosen and catalog:
        shown = sorted(
            (e for e in catalog.values() if e.should_show),
            key=lambda e: e.name.casefold(),
        )
        chosen = [e.desktop_id for e in shown[:6]]
    return chosen


def normalize(raw, catalog=None):
    """Return a clean, validated dock configuration dictionary."""
    data = raw if isinstance(raw, dict) else {}
    position = data.get('position')
    if position not in POSITIONS:
        position = DEFAULTS['position']
    autohide = data.get('autohide')
    if autohide not in AUTOHIDE_MODES:
        autohide = DEFAULTS['autohide']
    click_action = data.get('click_action')
    if click_action not in CLICK_ACTIONS:
        click_action = DEFAULTS['click_action']
    monitor = data.get('monitor')
    if not isinstance(monitor, str) or (monitor not in ('all', 'primary') and not MONITOR_RE.fullmatch(monitor)):
        monitor = DEFAULTS['monitor']

    raw_pinned = data.get('pinned')
    if isinstance(raw_pinned, list):
        pinned = []
        seen = set()
        for item in raw_pinned:
            ident = normalize_desktop_id(item, catalog=catalog)
            key = ident.casefold()
            if ident and key not in seen:
                seen.add(key)
                pinned.append(ident)
    else:
        pinned = default_pinned(catalog)

    result = {
        'enabled': _bool(data.get('enabled'), DEFAULTS['enabled']),
        'position': position,
        'floating': _bool(data.get('floating'), DEFAULTS['floating']),
        'on_top': _bool(data.get('on_top'), DEFAULTS['on_top']),
        'exclusive': _bool(data.get('exclusive'), DEFAULTS['exclusive']),
        'autohide': autohide,
        'autohide_delay': _clamp_int(data.get('autohide_delay'), DEFAULTS['autohide_delay'], *BOUNDS['autohide_delay']),
        'monitor': monitor,
        'icon_size': _clamp_int(data.get('icon_size'), DEFAULTS['icon_size'], *BOUNDS['icon_size']),
        'spacing': _clamp_int(data.get('spacing'), DEFAULTS['spacing'], *BOUNDS['spacing']),
        'radius': _clamp_int(data.get('radius'), DEFAULTS['radius'], *BOUNDS['radius']),
        'edge_margin': _clamp_int(data.get('edge_margin'), DEFAULTS['edge_margin'], *BOUNDS['edge_margin']),
        'icon_tiles': _bool(data.get('icon_tiles'), DEFAULTS['icon_tiles']),
        'hover_zoom': _bool(data.get('hover_zoom'), DEFAULTS['hover_zoom']),
        'show_launcher': _bool(data.get('show_launcher'), DEFAULTS['show_launcher']),
        'show_running': _bool(data.get('show_running'), DEFAULTS['show_running']),
        'isolate_workspaces': _bool(data.get('isolate_workspaces'), DEFAULTS['isolate_workspaces']),
        'click_action': click_action,
        'pinned': pinned,
    }
    return result


def atomic_write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix='.dock-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(text)
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def load(path=None, catalog=None):
    target = Path(path) if path is not None else STATE
    try:
        raw = json.loads(target.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raw = {}
    return normalize(raw, catalog=catalog)


def save(config, path=None, catalog=None):
    target = Path(path) if path is not None else STATE
    clean = normalize(config, catalog=catalog)
    atomic_write(target, json.dumps(clean, ensure_ascii=False, indent=2) + '\n')
    return clean


def update(changes, path=None, catalog=None):
    current = load(path=path, catalog=catalog)
    current.update(changes)
    return save(current, path=path, catalog=catalog)


def reset(path=None, catalog=None):
    fresh = dict(DEFAULTS)
    fresh['pinned'] = default_pinned(catalog)
    return save(fresh, path=path, catalog=catalog)


def pin_app(desktop_id, path=None, catalog=None):
    ident = normalize_desktop_id(desktop_id, catalog=catalog)
    if not ident:
        raise ValueError('Invalid application identifier')
    current = load(path=path, catalog=catalog)
    if not any(item.casefold() == ident.casefold() for item in current['pinned']):
        current['pinned'].append(ident)
    return save(current, path=path, catalog=catalog)


def unpin_app(desktop_id, path=None, catalog=None):
    ident = normalize_desktop_id(desktop_id, catalog=catalog)
    current = load(path=path, catalog=catalog)
    current['pinned'] = [item for item in current['pinned'] if item.casefold() != ident.casefold()]
    return save(current, path=path, catalog=catalog)


def move_pinned(desktop_id, delta, path=None, catalog=None):
    ident = normalize_desktop_id(desktop_id, catalog=catalog)
    current = load(path=path, catalog=catalog)
    items = list(current['pinned'])
    idx = next((i for i, item in enumerate(items) if item.casefold() == ident.casefold()), None)
    if idx is None:
        return current
    target = max(0, min(len(items) - 1, idx + (-1 if delta < 0 else 1)))
    if target != idx:
        items[idx], items[target] = items[target], items[idx]
        current['pinned'] = items
        return save(current, path=path, catalog=catalog)
    return current


def catalog_from_appinfos(app_infos):
    """Build {desktop_id: AppEntry} from Gio.AppInfo-like objects."""
    result = {}
    for app in app_infos:
        ident = strip_desktop_extension(app.get_id() or '')
        name = (app.get_display_name() if hasattr(app, 'get_display_name') else None) or app.get_name() or ''
        if not ident or not name:
            continue
        comment = (app.get_description() if hasattr(app, 'get_description') else '') or ''
        icon = app.get_icon() if hasattr(app, 'get_icon') else None
        wm_class = (app.get_startup_wm_class() if hasattr(app, 'get_startup_wm_class') else '') or ''
        executable = Path(app.get_executable() or '').name if hasattr(app, 'get_executable') else ''
        should_show = bool(app.should_show()) if hasattr(app, 'should_show') else True
        result[ident] = AppEntry(
            desktop_id=ident,
            name=name,
            comment=comment,
            icon=icon,
            wm_class=wm_class,
            executable=executable,
            should_show=should_show,
        )
    return result


def installed_catalog():
    """Read local installed desktop entries without launching anything."""
    try:
        from gi.repository import Gio
        return catalog_from_appinfos(Gio.AppInfo.get_all())
    except Exception:
        return {}


def build_lookup_index(catalog):
    """Build exact and alias lookup maps from WM class / short name -> AppEntry."""
    exact = {}
    aliases = {}
    for entry in catalog.values():
        low_id = entry.desktop_id.casefold()
        exact[low_id] = entry
        if entry.wm_class:
            exact.setdefault(entry.wm_class.casefold(), entry)
        exe = entry.executable.casefold()
        short = low_id.split('.')[-1]
        for alias in (short, exe, entry.name.casefold()):
            if alias and alias not in GENERIC_EXES:
                aliases.setdefault(alias, entry)
    return exact, aliases


def resolve_app(identifier, catalog, index=None):
    """Resolve a desktop_id or Hyprland window class to an AppEntry (or None)."""
    if not identifier:
        return None
    if index is None:
        index = build_lookup_index(catalog)
    exact, aliases = index
    raw_key = str(identifier).strip().casefold()
    if not raw_key:
        return None
    if raw_key in exact:
        return exact[raw_key]
    key = raw_key[:-8] if raw_key.endswith('.desktop') else raw_key
    if not key:
        return None
    if key in exact:
        return exact[key]
    short = key.split('.')[-1]
    if raw_key in aliases:
        return aliases[raw_key]
    if key in aliases:
        return aliases[key]
    if short in exact:
        return exact[short]
    if short in aliases:
        return aliases[short]
    if key in ('com.mojang.minecraft', 'minecraft', 'net.minecraft.client.main.main'):
        return exact.get('minecraft-launcher') or aliases.get('minecraft-launcher')
    return None


def pretty_name(raw):
    base = str(raw or '').strip().removesuffix('.desktop')
    if base.count('.') >= 2 and not base.endswith('.exe'):
        base = base.split('.')[-1]
    cleaned = re.sub(r'[-_]+', ' ', base).strip() or str(raw or 'Application')
    return cleaned[:1].upper() + cleaned[1:]


def client_class(client):
    return str(client.get('class') or client.get('initialClass') or '').strip()


def build_items(config, clients, active_address=None, active_workspaces=None,
                monitor_name=None, catalog=None):
    """Merge pinned apps and running Hyprland clients into ordered dock items.

    Window titles are intentionally excluded so personal window titles are never
    stored, logged or persisted by the dock state layer.
    """
    catalog = catalog if catalog is not None else {}
    index = build_lookup_index(catalog)
    active_workspaces = active_workspaces or {}
    active_ws = active_workspaces.get(monitor_name)

    items = []
    by_key = {}

    for desktop_id in config.get('pinned') or ():
        entry = resolve_app(desktop_id, catalog, index)
        canonical = entry.desktop_id if entry else desktop_id
        key = canonical.casefold()
        if key in by_key:
            continue
        item = {
            'id': canonical,
            'desktop_id': canonical,
            'name': entry.name if entry else pretty_name(canonical),
            'wm_class': (entry.wm_class or canonical) if entry else canonical,
            'icon': entry.icon if entry else None,
            'pinned': True,
            'section': 'pinned',
            'windows': [],
            'active': False,
        }
        by_key[key] = item
        items.append(item)

    show_running = bool(config.get('show_running', True))
    for client in clients or ():
        if not client.get('mapped', True):
            continue
        ws_obj = client.get('workspace') or {}
        ws_id = ws_obj.get('id')
        if isinstance(ws_id, int) and ws_id <= 0:
            continue
        if isinstance(active_ws, int) and active_ws > 0:
            if not isinstance(ws_id, int) or (ws_id - 1) // 10 != (active_ws - 1) // 10:
                continue
            if config.get('isolate_workspaces') and ws_id != active_ws:
                continue
        raw_class = client_class(client)
        if not raw_class:
            continue
        entry = resolve_app(raw_class, catalog, index)
        canonical = entry.desktop_id if entry else raw_class
        key = canonical.casefold()

        # Also check if any pinned item matches raw_class via wm_class or short name
        item = by_key.get(key)
        if item is None:
            raw_low = raw_class.casefold()
            raw_short = raw_low.split('.')[-1]
            for existing in items:
                if existing['wm_class'].casefold() == raw_low or existing['id'].casefold().split('.')[-1] == raw_short:
                    item = existing
                    break

        if item is None:
            if not show_running:
                continue
            item = {
                'id': canonical,
                'desktop_id': entry.desktop_id if entry else None,
                'name': entry.name if entry else pretty_name(raw_class),
                'wm_class': raw_class,
                'icon': entry.icon if entry else None,
                'pinned': False,
                'section': 'running',
                'windows': [],
                'active': False,
            }
            by_key[key] = item
            items.append(item)

        address = str(client.get('address') or '')
        focused = bool(address and active_address and address == active_address)
        item['windows'].append({
            'address': address,
            'workspace': ws_id,
            'monitor': client.get('monitor'),
            'focused': focused,
            'floating': bool(client.get('floating', False)),
            'fullscreen': int(client.get('fullscreen', 0) or 0),
        })
        if focused:
            item['active'] = True

    return items


def dock_rect(monitor_rect, dock_size, position, floating=True, edge_margin=10):
    """Compute dock logical bounding rectangle (x, y, w, h) in global compositor space."""
    mx, my, mw, mh = monitor_rect
    dw, dh = dock_size
    margin = edge_margin if floating else 0
    if position == 'bottom':
        return (mx + (mw - dw) / 2, my + mh - dh - margin, dw, dh)
    if position == 'top':
        return (mx + (mw - dw) / 2, my + margin, dw, dh)
    if position == 'left':
        return (mx + margin, my + (mh - dh) / 2, dw, dh)
    return (mx + mw - dw - margin, my + (mh - dh) / 2, dw, dh)


def rects_overlap(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and ax + aw > bx and ay < by + bh and ay + ah > by


def should_hide(config, monitor_info, dock_size, clients):
    """Determine whether the dock should hide on a given monitor."""
    mode = config.get('autohide', 'never')
    if mode == 'never':
        return False
    if mode == 'always':
        return True
    # Smart autohide (intellihide): hide when a fullscreen window is active on
    # this monitor or any mapped window on its active workspace overlaps the dock.
    if not monitor_info:
        return False
    mon_id = monitor_info.get('id')
    active_ws = (monitor_info.get('activeWorkspace') or {}).get('id')
    scale = monitor_info.get('scale', 1) or 1
    w, h = monitor_info.get('width', 1920), monitor_info.get('height', 1080)
    if int(monitor_info.get('transform', 0) or 0) % 2:
        w, h = h, w
    mon_rect = (
        float(monitor_info.get('x', 0)),
        float(monitor_info.get('y', 0)),
        w / scale,
        h / scale,
    )
    region = dock_rect(
        mon_rect,
        dock_size,
        config.get('position', 'bottom'),
        floating=bool(config.get('floating', True)),
        edge_margin=int(config.get('edge_margin', 10)),
    )
    for client in clients or ():
        if not client.get('mapped', True) or client.get('hidden', False):
            continue
        ws_id = (client.get('workspace') or {}).get('id')
        if active_ws is not None and ws_id != active_ws:
            continue
        if mon_id is not None and client.get('monitor') is not None and client.get('monitor') != mon_id:
            continue
        if int(client.get('fullscreen', 0) or 0) > 0:
            return True
        at = client.get('at') or (0, 0)
        size = client.get('size') or (0, 0)
        if len(at) == 2 and len(size) == 2 and size[0] > 0 and size[1] > 0:
            if rects_overlap(region, (float(at[0]), float(at[1]), float(size[0]), float(size[1]))):
                return True
    return False


def dock_script_path():
    candidate = CONFIG / 'hypr/material/dock.py'
    if candidate.is_file():
        return candidate
    return Path(__file__).with_name('dock.py')


def running_pids(script_path=None):
    script = Path(script_path) if script_path is not None else dock_script_path()
    pattern = r'(/usr/bin/)?python3 ' + re.escape(str(script))
    try:
        result = subprocess.run(
            ['pgrep', '-u', str(os.getuid()), '-fx', pattern],
            capture_output=True, text=True, timeout=3,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if result.returncode not in (0, 1):
        return []
    return [int(pid) for pid in result.stdout.split() if pid.isdigit()]


def is_running(script_path=None):
    return bool(running_pids(script_path))


def sync_service(config=None, script_path=None):
    """Start, reload, or stop the dock daemon to match the saved configuration."""
    cfg = config if config is not None else load()
    script = Path(script_path) if script_path is not None else dock_script_path()
    pids = running_pids(script)
    if cfg.get('enabled', True):
        if pids:
            for pid in pids:
                try:
                    os.kill(pid, signal.SIGHUP)
                except ProcessLookupError:
                    pass
            return 'reloaded'
        if os.getenv('HYPRLAND_INSTANCE_SIGNATURE') and script.is_file():
            subprocess.Popen(
                [sys.executable, str(script)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return 'started'
        return 'saved'
    for pid in pids:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    return 'stopped' if pids else 'disabled'
