"""Basic session options edited from Let Settings.

Idle locking lives in ``hypridle.conf`` because apply-material deliberately keeps
personal timers. Touchpad and motion options are rendered to a small Lua file in
the state directory, which ``hypr/config/settings.lua`` loads at the end of every
parse. Nothing outside the managed files and Let's state directory is written.
"""
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading

CONFIG = Path(os.getenv('XDG_CONFIG_HOME', Path.home() / '.config'))
STATE = Path(os.getenv('XDG_STATE_HOME', Path.home() / '.local/state')) / 'homelet'
STORE = STATE / 'system.json'
LUA = STATE / 'system.lua'
IDLE = CONFIG / 'hypr/hypridle.conf'

LOCK_ACTION = 'loginctl lock-session'
LOCK_CHOICES = (0, 1, 2, 5, 10, 15, 30, 60)
DEFAULTS = {
    'kb_layout': 'us,ru',
    'kb_options': 'grp:win_space_toggle',
    'lock_minutes': 5,
    'tap_to_click': True,
    'natural_scroll': True,
    'disable_while_typing': False,
    'animations': True,
    'typing_sound': True,
    'typing_volume': 55,
    'button_sound': True,
    'button_volume': 55,
    'button_sample': 'let',
}
SOUND_KEYS = {'typing_sound', 'typing_volume', 'button_sound', 'button_volume', 'button_sample'}
_UPDATE_LOCK = threading.Lock()
LISTENER_RE = re.compile(r'(?ms)^[ \t]*listener[ \t]*\{.*?^[ \t]*\}[ \t]*\n?')
TIMEOUT_RE = re.compile(r'(?m)^([ \t]*timeout[ \t]*=[ \t]*)(\d+)')
ACTION_RE = re.compile(r'(?m)^[ \t]*on-timeout[ \t]*=[ \t]*(.*)$')


def _atomic(path, data, mode=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = mode or ((path.stat().st_mode & 0o777) if path.exists() else 0o600)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix='.system-')
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def _number(value, low, high, default):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(number):
        return default
    return max(low, min(high, int(round(number))))


MOUSE_NAME = re.compile(r'[a-z0-9][a-z0-9._:-]{0,159}')


def mouse_profile(raw):
    return {
        'speed': _number(raw.get('speed'), -100, 100, 0),
        'scroll': _number(raw.get('scroll'), 10, 300, 100),
        'acceleration': raw.get('acceleration') is True,
        'natural': raw.get('natural') is True,
        'left': raw.get('left') is True,
    }


def normalize(values):
    source = values if isinstance(values, dict) else {}
    result = dict(DEFAULTS)
    profiles = source.get('mice')
    if isinstance(profiles, dict):
        result['mice'] = {name: mouse_profile(profile) for name, profile in profiles.items()
                          if isinstance(name, str) and MOUSE_NAME.fullmatch(name) and isinstance(profile, dict)}
    result['lock_minutes'] = _number(source.get('lock_minutes'), 0, 24 * 60, DEFAULTS['lock_minutes'])
    for key in ('typing_volume', 'button_volume'):
        result[key] = _number(source.get(key), 0, 100, DEFAULTS[key])
    for key in ('tap_to_click', 'natural_scroll', 'disable_while_typing', 'animations', 'typing_sound', 'button_sound'):
        result[key] = bool(source.get(key, DEFAULTS[key]))
    for key, choices in (
        ('button_sample', ('let', 'serpantinum', 'serpantinum-quick', 'custom')),
        ('kb_layout', ('us,ru', 'us', 'ru', 'us,ua', 'us,de', 'us,fr')),
        ('kb_options', ('grp:win_space_toggle', 'grp:alt_shift_toggle', 'grp:ctrl_shift_toggle', 'grp:caps_toggle')),
    ):
        value = source.get(key, DEFAULTS[key])
        result[key] = value if value in choices else DEFAULTS[key]
    return result


def _idle_text():
    try:
        return IDLE.read_text()
    except OSError:
        return (
            'general {\n'
            f'    lock_cmd = pidof hyprlock || bash "{CONFIG}/hypr/material/lock.sh"\n'
            '    before_sleep_cmd = loginctl lock-session\n'
            '    inhibit_sleep = 3\n'
            '}\n'
        )


def _listener_blocks(text):
    for match in LISTENER_RE.finditer(text):
        action = ACTION_RE.search(match.group(0))
        if action and LOCK_ACTION in action.group(1):
            yield match


def lock_minutes():
    """Read the real lock timeout, so the page follows a hand-edited hypridle."""
    try:
        text = IDLE.read_text()
    except OSError:
        return DEFAULTS['lock_minutes']
    for match in _listener_blocks(text):
        timeout = TIMEOUT_RE.search(match.group(0))
        if timeout:
            return max(0, int(timeout.group(2)) // 60)
        return DEFAULTS['lock_minutes']
    return 0


def _set_lock(text, minutes):
    updated = False
    for match in reversed(list(_listener_blocks(text))):
        block = match.group(0)
        updated = True
        if minutes <= 0:
            text = text[:match.start()] + text[match.end():]
        else:
            seconds = int(minutes) * 60
            if TIMEOUT_RE.search(block):
                block = TIMEOUT_RE.sub(lambda m: f'{m.group(1)}{seconds}', block, count=1)
            else:
                block = block.replace('{', f'{{\n    timeout = {seconds}', 1)
            text = text[:match.start()] + block + text[match.end():]
        break
    if not updated and minutes > 0:
        if text and not text.endswith('\n'):
            text += '\n'
        if text.strip():
            text += '\n'
        text += f'listener {{\n    timeout = {int(minutes) * 60}\n    on-timeout = {LOCK_ACTION}\n}}\n'
    return text


def read():
    try:
        raw = json.loads(STORE.read_text())
    except (OSError, ValueError):
        raw = {}
    values = normalize(raw)
    values['lock_minutes'] = lock_minutes()
    return values


def render(values):
    values = normalize(values)
    enabled = lambda value: 'true' if value else 'false'
    text = (
        '-- Generated by Let Settings (System). Manual edits are overwritten.\n'
        'hl.config({\n'
        '  input = {\n'
        f'    kb_layout = {json.dumps(values["kb_layout"])},\n'
        f'    kb_options = {json.dumps(values["kb_options"])},\n'
        '    touchpad = {\n'
        f'      tap_to_click = {enabled(values["tap_to_click"])},\n'
        f'      natural_scroll = {enabled(values["natural_scroll"])},\n'
        f'      disable_while_typing = {enabled(values["disable_while_typing"])},\n'
        '    },\n'
        '  },\n'
        f'  animations = {{ enabled = {enabled(values["animations"])} }},\n'
        '})\n'
    )
    for name, profile in values.get('mice', {}).items():
        accel = 'adaptive' if profile['acceleration'] else 'flat'
        text += (
            f'hl.device({{ name = "{name}", sensitivity = {profile["speed"] / 100:g}, '
            f'scroll_factor = {profile["scroll"] / 100:g}, accel_profile = "{accel}", '
            f'natural_scroll = {enabled(profile["natural"])}, left_handed = {enabled(profile["left"])} }})\n'
        )
    return text


def update_mouse(name, profile):
    if not MOUSE_NAME.fullmatch(name):
        raise ValueError('Invalid mouse name')
    with _UPDATE_LOCK:
        values = read()
        mice = values.setdefault('mice', {})
        if profile is None:
            mice.pop(name, None)
        else:
            mice[name] = mouse_profile(profile)
        return apply(values, update_idle=False)


def _reload():
    result = subprocess.run(['hyprctl', 'reload'], capture_output=True, text=True, timeout=8)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or 'Hyprland did not reload the configuration')
    errors = subprocess.run(['hyprctl', 'configerrors'], capture_output=True, text=True, timeout=8)
    if errors.stdout.strip():
        raise ValueError(errors.stdout.strip())


def _restart_idle():
    if not shutil.which('hypridle'):
        return
    subprocess.run(['pkill', '-x', 'hypridle'], capture_output=True, timeout=5)
    subprocess.run(['hyprctl', 'dispatch', 'exec', 'hypridle'], capture_output=True, text=True, timeout=5)


def _snapshot(path):
    try:
        return path.read_bytes()
    except OSError:
        return None


def _restore(path, data):
    if data is None:
        path.unlink(missing_ok=True)
    else:
        _atomic(path, data, 0o600 if path in (STORE, LUA) else None)


def update(patch):
    """Merge edits without reloading the session for local sound changes."""
    with _UPDATE_LOCK:
        values = read()
        values.update(patch)
        if patch.keys() <= SOUND_KEYS:
            values = normalize(values)
            _atomic(STORE, (json.dumps(values, indent=2) + '\n').encode())
            return values
        return apply(values)


def apply(values, *, update_idle=True):
    values = normalize(values)
    paths = (STORE, LUA, IDLE) if update_idle else (STORE, LUA)
    before = {path: _snapshot(path) for path in paths}
    try:
        _atomic(STORE, (json.dumps(values, indent=2) + '\n').encode())
        _atomic(LUA, render(values).encode())
        if update_idle:
            _atomic(IDLE, _set_lock(_idle_text(), values['lock_minutes']).encode())
        _reload()
        if update_idle:
            _restart_idle()
    except Exception:
        for path, data in before.items():
            _restore(path, data)
        try:
            _reload()
        except Exception:
            pass
        raise
    return values
