#!/usr/bin/env python3
"""Apply the Material visual layer without replacing personal settings or bindings."""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parent
# Exact shipped revisions accepted without overwriting personal edits.
LEGACY = {
    'waybar/server_status.py': {'1acb1ff1653e189e70abb9649b81817a2cbd6fe9765c9a86b1da294001b1ffba'},
    'waybar/popups.py': {
        'b33692f8f03a59f285b56365f3ba27fa34c7289177f155447c32a75fc796f7ee',
        '4e5e92654e535d5e1b95d9077f65d5a680897503246c5a82bbe4741ee7353169',
    },
    'waybar/popup_position.py': {'f81edd5cdacdf53b2a708c97516ccc348e9db64e4bebb18ba521db7a7f82fcc7'},
    'hypr/material/launcher.py': {
        '07e06e4fe6ddf51a9126a5b1e7691a5405f527f80e31ef3352aa99f02ba96dc8',
        '708c03330f9b98cbc2a4ac2622cd16b5db8b038e6e2631c4a4cb1a96e831e00b',
    },
    'hypr/material/wallpaper_picker.py': {
        'b22a47279d19eb016b41b220fbba7dcc65f7e458ccebb051322a10a55a4f8f7e',
        '35282cc8820f86a37862892c2b09bb516b33c5a7bb631399de0d15f5704710bc',
    },
    'hypr/material/widgets.py': {'4cd41be97ffe44b0ff8db304868d3a394d5dc43ea53581980988a3818cfeb1e3'},
    'hypr/material/settings.py': {'4b46c21972949be0e7165853e0521d8ed3de9c78de2cf6c44fdbd960feb4df65'},
    'hypr/material/system_settings.py': {'ae9f6f20cce8b165ec2d272304a9264f434dd75641886c5f4dbb70049cb595c6'},
    'hypr/material/settings_search.py': {'952416df7cbb467ab770bd0899abb013237f399d4ee00fd58e84757f577d812d'},
}

def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
    fd, temporary = tempfile.mkstemp(prefix='.material-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def reload_session(config):
    # Load updated renderer code as well as updated artwork. Wait for the old
    # singleton to release its lock before Hyprland's reload starts a new one.
    material = re.escape(str(config / 'hypr/material'))
    waybar = re.escape(str(config / 'waybar'))
    pattern = r'^(/usr/bin/)?python3 (' + material + r'/(wallpaper|widgets)\.py|' + waybar + r'/workspaces\.py)$'
    found = subprocess.run(['pgrep', '-u', str(os.getuid()), '-f', pattern],
                           text=True, capture_output=True)
    for value in found.stdout.split():
        pid = int(value)
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            continue
        for _ in range(20):
            if not Path(f'/proc/{pid}').exists():
                break
            time.sleep(.05)
    for command in (["hyprctl", "reload"], ["python3", str(config / "hypr/material/settings.py"), "--install-launcher"], ["makoctl", "reload"],
                    ["pkill", "-USR2", "-u", str(os.getuid()), "-x", "waybar"],
                    ["pkill", "-USR1", "-u", str(os.getuid()), "-x", "kitty"]):
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=10)
            if result.returncode:
                print('Reload manually if running:', ' '.join(command))
        except (OSError, subprocess.SubprocessError):
            print('Reload manually if running:', ' '.join(command))


def changes(config, state):
    baseline = json.loads((ROOT / 'material-update.json').read_text())
    installed = {}
    for receipt in state.glob('*/manifest.json'):
        for row in json.loads(receipt.read_text()):
            installed.setdefault(row['target'], set()).add(row['installed'])
    result = []
    for relative, original in baseline.items():
        source = ROOT / 'config' / relative
        target = (config / relative).resolve()
        old = target.read_bytes() if target.exists() else None
        new = source.read_bytes()
        if relative == 'waybar/config.jsonc':
            # Change geometry and date separators only. Keep every module,
            # handler, personalized tooltip and disabled module in place.
            if old is None:
                raise RuntimeError(f'Missing {target}; install the dots with Let first.')
            current = json.loads(old)
            theme = json.loads(new)
            for key in ('height', 'spacing', 'margin-top', 'margin-left', 'margin-right'):
                current[key] = theme[key]
            for key in ('cpu', 'memory', 'backlight', 'hyprland/language', 'custom/weather', 'custom/media-title', 'battery'):
                if key in current and 'on-click' not in current[key]:
                    current[key]['on-click'] = theme[key]['on-click']
            if 'group/media' not in current:
                for key in ('group/media','custom/media-title','custom/media-control'):
                    current.setdefault(key,theme[key])
                legacy=current.get('custom/equalizer',{})
                # Migrate only the stock sampler; retain custom scripts and hidden choices.
                if legacy.get('exec') == theme.get('custom/equalizer',{}).get('exec'):
                    for section in ('modules-left','modules-center','modules-right'):
                        if isinstance(current.get(section),list):
                            current[section]=list(dict.fromkeys('group/media' if item=='custom/equalizer' else item for item in current[section]))
            if 'custom/settings' not in current:
                current['custom/settings'] = theme['custom/settings']
                left = current.get('modules-left')
                if isinstance(left,list) and 'custom/settings' not in left:
                    left.insert(left.index('custom/power')+1 if 'custom/power' in left else 0,'custom/settings')
            if 'custom/vpn' not in current:
                current['custom/vpn'] = theme['custom/vpn']
                right = current.get('modules-right')
                if isinstance(right, list) and 'custom/vpn' not in right:
                    index = right.index('network') if 'network' in right else len(right)
                    right.insert(index, 'custom/vpn')
            for key in ('clock#date', 'clock#time'):
                if key in current:
                    current[key]['format'] = current[key].get('format', '').removesuffix(' |')
            new = (json.dumps(current, ensure_ascii=False, indent=2) + '\n').encode()
        elif relative == 'mako/config' and old is not None:
            text = old.decode()
            global_config = text.split('[',1)[0]
            new = old if re.search(r'(?m)^\s*max-history\s*=',global_config) else b'max-history=30\n'+old
        elif relative in ('waybar/colors.css', 'hypr/material/colors.lua') and old is not None:
            new = old  # User-selected palette survives visual updates.
        elif relative in ('hypr/config/keybinds.lua', 'hypr/hypridle.conf') and old is not None:
            # Update only the stock lock command; preserve personal bindings/timers.
            invocation = 'bash "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/lock.sh"'
            if relative.endswith('.lua'):
                invocation = invocation.replace('"', chr(92) + '"')
            new = old.replace(b'pidof hyprlock || hyprlock', ('pidof hyprlock || ' + invocation).encode())
        elif (old != new and (digest(old) if old is not None else None) != original
              and (digest(old) if old is not None else None) not in installed.get(str(target), set())
              and (digest(old) if old is not None else None) not in LEGACY.get(relative, set())):
            raise RuntimeError(f'Local changes in {target}; merge that file before applying. Nothing written.')
        if old != new:
            result.append((relative, target, old, new))
    return result


def restore(backup, check=False):
    manifest = json.loads((backup / 'manifest.json').read_text())
    for row in manifest:
        target = Path(row['target'])
        if not target.is_file() or digest(target.read_bytes()) != row['installed']:
            raise RuntimeError(f'Changed since apply: {target}; restore manually to preserve newer edits.')
        if row['existed'] and not (backup / row['relative']).is_file():
            raise RuntimeError('Incomplete backup; nothing restored.')
    if not check:
        for row in reversed(manifest):
            target = Path(row['target'])
            if row['existed']:
                write(target, (backup / row['relative']).read_bytes())
            else:
                target.unlink()
    print('Backup checked.' if check else f'Restored {backup}')


def guard_editor():
    if not os.getenv('HYPRLAND_INSTANCE_SIGNATURE'):return
    result = subprocess.run(['hyprctl','layers','-j'], capture_output=True, text=True, timeout=5, check=True)
    def contains_editor(value):
        if isinstance(value, dict):
            return value.get('namespace') == 'homelet-widget-editor' or any(contains_editor(v) for v in value.values())
        if isinstance(value, list):return any(contains_editor(v) for v in value)
        return False
    if contains_editor(json.loads(result.stdout)):
        raise RuntimeError('Save or cancel the open widget editor before applying; nothing written.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check', action='store_true')
    p.add_argument('--no-reload', action='store_true')
    p.add_argument('--config-dir', type=Path, default=Path(os.getenv('XDG_CONFIG_HOME', Path.home()/'.config')))
    p.add_argument('--state-dir', type=Path, default=Path(os.getenv('XDG_STATE_HOME', Path.home()/'.local/state'))/'homelet/material-backups')
    p.add_argument('--restore', type=Path)
    args = p.parse_args()
    if args.restore:
        restore(args.restore, args.check)
    else:
        updates = changes(args.config_dir, args.state_dir)
        for relative, *_ in updates:
            print('Update', relative)
        if args.check:
            print(f'{len(updates)} files ready; personal settings and monitor scale preserved.')
            return
        if not updates:
            print('Already applied.')
            return
        if not args.no_reload:guard_editor()
        args.state_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        backup = Path(tempfile.mkdtemp(prefix=datetime.now().strftime('%Y%m%d-%H%M%S-'), dir=args.state_dir))
        manifest = []
        for relative, target, old, new in updates:
            if old is not None:
                saved = backup / relative
                saved.parent.mkdir(parents=True, exist_ok=True)
                saved.write_bytes(old)
            manifest.append(dict(relative=relative, target=str(target), existed=old is not None, installed=digest(new)))
        (backup / 'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
        applied = []
        try:
            for relative, target, old, new in updates:
                write(target, new)
                applied.append((target, old))
        except Exception:
            for target, old in reversed(applied):
                if old is None:
                    target.unlink(missing_ok=True)
                else:
                    write(target, old)
            raise
        print(f'Backup: {backup}')
    if not args.check and not args.no_reload:
        reload_session(args.config_dir)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        raise SystemExit(str(error)) from None
