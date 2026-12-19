#!/usr/bin/env python3
"""Apply the prepared Waybar/Mako button updates to the active dotfiles."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Check compatibility without changing anything')
    parser.add_argument('--config-dir', type=Path,
                        default=Path(os.environ.get('XDG_CONFIG_HOME', str(Path.home()/'.config'))))
    args = parser.parse_args()
    repo = Path(__file__).resolve().parent
    if not (args.config_dir/'waybar/focus.py').is_file():
        raise RuntimeError('The bell now requires the full Notification Center. Use apply-material.py instead.')
    original = json.loads((repo/'notification-update.json').read_text())
    original['waybar/notifications.py'] = None
    original['waybar/petal.svg'] = None
    changes = []
    for relative, old in original.items():
        source = repo/'config'/relative
        target = (args.config_dir/relative).resolve()
        current, new = digest(target), digest(source)
        if current == new:
            continue
        if current not in (old if isinstance(old, list) else [old]):
            raise RuntimeError(f'{target} has other changes; nothing was overwritten. Merge the panel update manually.')
        if not target.parent.is_dir():
            raise RuntimeError(f'Missing configuration folder: {target.parent}')
        changes.append((relative, source, target))
    for relative, source, target in changes:
        print(f'Update {target}')
    if args.check:
        print('Compatible; check only, no changes.' if changes else 'Already up to date.')
        return
    if changes:
        # Keep the backup in the user's active configuration folder, preserving symlink targets.
        backup = Path(tempfile.mkdtemp(prefix='panel-backup-', dir=args.config_dir))
        applied = []
        try:
            for relative, source, target in changes:
                saved = backup/relative
                existed = target.exists()
                if existed:
                    saved.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(target, saved)
                applied.append((target, saved, existed))
                shutil.copyfile(source, target)
        except Exception:
            for target, saved, existed in reversed(applied):
                if existed:
                    shutil.copy2(saved, target)
                else:
                    target.unlink(missing_ok=True)
            raise
        print(f'Original files saved in {backup}')
    # Reload existing processes, without starting a second bar or notification daemon.
    for command in (["makoctl", "reload"],
                    ["pkill", "-USR2", "-u", str(os.getuid()), "-x", "waybar"]):
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=5)
            if result.returncode:
                print(f'Configuration saved; reload manually when the session is running: {" ".join(command)}')
        except (OSError, subprocess.SubprocessError):
            print(f'Configuration saved; reload manually: {" ".join(command)}')
    print('Panel buttons installed: notification bell and workspace session launcher.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError) as exc:
        raise SystemExit(str(exc))
