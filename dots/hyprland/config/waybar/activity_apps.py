"""Local display metadata for recorded window classes. Never launch an entry."""
from functools import lru_cache
from pathlib import Path
import re

from gi.repository import Gio, GLib


def catalog(entries):
    # Prefer desktop IDs and explicit WM classes over ambiguous short names.
    exact, aliases = {}, {}
    for app in entries:
        ident = (app.get_id() or '').removesuffix('.desktop').casefold()
        name = app.get_name()
        if not ident or not name:
            continue
        record = name, app.get_icon()
        exact[ident] = record
        wm = app.get_startup_wm_class() if hasattr(app, 'get_startup_wm_class') else None
        if wm:
            exact.setdefault(wm.casefold(), record)
        exe = Path(app.get_executable() or '').name.casefold()
        for key in (name.casefold(), ident.split('.')[-1], exe):
            if key and key not in ('env', 'flatpak', 'java', 'python', 'python3', 'sh', 'bash'):
                aliases.setdefault(key, record)
    return {**aliases, **exact}


@lru_cache(maxsize=1)
def installed():
    return catalog(Gio.AppInfo.get_all())


def resolve(raw, entries):
    key = raw.casefold().removesuffix('.desktop')
    short = key.split('.')[-1]
    name, icon = entries.get(key) or entries.get(short) or (None, None)
    if key in ('com.mojang.minecraft', 'minecraft', 'net.minecraft.client.main.main'):
        # The Java game usually has no desktop file, only its launcher does.
        name = 'Minecraft'
        icon = icon or entries.get('minecraft-launcher', (None, None))[1]
        short = 'minecraft'
    if not name:
        base = raw.removesuffix('.desktop')
        if base.count('.') >= 2 and not base.endswith('.exe'):
            base = base.split('.')[-1]
        name = re.sub('[-_]+', ' ', base).strip() or raw
        name = name[:1].upper() + name[1:]
    if not icon:
        # Window classes are not paths. Only installed desktop entries may
        # supply file icons; everything else must be an icon-theme name.
        names = [s for s in (key, short) if re.fullmatch(r'[\w.-]+', s)]
        icon = Gio.ThemedIcon.new_from_names(names + ['application-x-executable'])
    return name, icon


def describe(data):
    """Run in the existing reader worker, not in the focus publisher or draw loop."""
    if data['apps']:
        entries = installed()
        data['metadata'] = {raw: resolve(raw, entries) for raw, _ in data['apps']}
    return data


@lru_cache(maxsize=64)
def pixbuf(icon, size):
    """GTK thread only. Share theme lookups across desktop widget copies."""
    from gi.repository import Gtk
    theme = Gtk.IconTheme.get_default()
    if theme:
        info = theme.lookup_by_gicon(icon, size, Gtk.IconLookupFlags.FORCE_SIZE)
        if info:
            try:
                return info.load_icon()
            except GLib.Error:
                pass
    return None
