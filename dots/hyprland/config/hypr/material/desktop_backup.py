"""Private, portable snapshots of Let preferences, not a copy of the entire home."""
from datetime import datetime
import os
from pathlib import Path
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

# Do not traverse backups, caches, credentials or application activity databases.
CONFIG_FILES = ('waybar/config.jsonc', 'waybar/style.css', 'waybar/colors.css',
                'waybar/session.json', 'waybar/weather.json', 'hypr/host.lua',
                'hypr/hyprland.lua', 'hypr/hypridle.conf', 'hypr/hyprlock.conf',
                'hypr/config/settings.lua', 'hypr/config/keybinds.lua', 'hypr/material/colors.lua',
                'kitty/kitty.conf', 'mako/config', 'fuzzel/fuzzel.ini')
STATE_FILES = ('palette.json', 'widgets.json', 'lock-widgets.json', 'dock.json', 'display-scales.conf',
               'workspaces.json', 'workspace-names.json',
               'system.json', 'system.lua', 'keybinds.json', 'keybinds.lua', 'button-custom.wav',
               'wallpaper/settings.json', 'wallpaper/source.png', 'wallpaper/current.png')


def folder(state):
    return state/'desktop-backups'


def snapshots(state):
    return sorted((p for p in folder(state).glob('Let-*.zip') if p.is_file() and not p.is_symlink()), reverse=True)


def create(config, state):
    root = folder(state)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.snapshot-', dir=root)
    temp = Path(name)
    try:
        with os.fdopen(fd, 'wb') as stream, ZipFile(stream, 'w', ZIP_DEFLATED, compresslevel=3) as archive:
            for base, prefix, files in ((config, 'config', CONFIG_FILES), (state, 'state/homelet', STATE_FILES)):
                for name in files:
                    path = base/name
                    # Top-level config directories can be links to the active Let release.
                    anchor = (base/name.split('/')[0] if base == config else base).resolve()
                    if path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(anchor):
                        archive.write(path, f'{prefix}/{name}')
            if not archive.namelist():
                raise ValueError('No Let preferences found.')
        with ZipFile(temp) as archive:
            if archive.testzip() is not None:
                raise ValueError('Backup verification failed.')
        target = root/datetime.now().strftime('Let-%Y-%m-%d_%H-%M-%S-%f.zip')
        temp.replace(target)
        return target
    finally:
        temp.unlink(missing_ok=True)
