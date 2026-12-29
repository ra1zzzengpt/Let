#!/usr/bin/env python3
"""Let Settings: a standalone window for the running desktop."""
import math
import re
import shlex
import shutil
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import types
import settings_backend as backend
import settings_motion as motion
import settings_search
import dots_update
import quick_actions_store as quick_actions

HERE = Path(__file__).resolve().parent


def _find_repo_tool(env_var, rel_script, desktop_id, data_rel):
    """Locate a companion script from env, repo checkout, desktop entry, or standard paths."""
    env_script = os.getenv(env_var)
    if env_script:
        path = Path(env_script).expanduser()
        if path.is_file():
            return path

    candidates = []
    env_repo = os.getenv('HOMELET_REPO')
    if env_repo:
        candidates.append(Path(env_repo).expanduser() / rel_script)

    for ancestor in HERE.parents:
        candidates.append(ancestor / rel_script)

    data_home = Path(os.getenv('XDG_DATA_HOME', Path.home() / '.local/share'))
    desktop = data_home / 'applications' / desktop_id
    if desktop.is_file():
        try:
            for line in desktop.read_text().splitlines():
                if line.startswith('Exec='):
                    for token in shlex.split(line[5:]):
                        if token.endswith('.py'):
                            candidates.append(Path(token).expanduser())
        except (OSError, ValueError):
            pass

    candidates.append(data_home / data_rel)
    home = Path.home()
    for rel in ('Homelet', 'homelet', 'Projects/Homelet', 'projects/Homelet', 'repos/Homelet', 'src/Homelet', 'dev/Homelet'):
        candidates.append(home / rel / rel_script)

    for path in candidates:
        if path.is_file():
            return path
    return None


def find_pixel_updater():
    """Locate Let Pixel Updater from env, repo checkout, desktop entry, or standard paths."""
    return _find_repo_tool(
        'HOMELET_PIXEL_UPDATER',
        'apps/pixel-updater/pixel_updater.py',
        'local.homelet.PixelUpdater.desktop',
        'homelet/pixel-updater/pixel_updater.py',
    )


def find_pixel_watch_updater():
    """Locate Let Pixel Watch Updater from env, repo checkout, desktop entry, or standard paths."""
    return _find_repo_tool(
        'HOMELET_PIXEL_WATCH_UPDATER',
        'apps/pixel-watch-updater/pixel_watch_updater.py',
        'local.homelet.PixelWatchUpdater.desktop',
        'homelet/pixel-watch-updater/pixel_watch_updater.py',
    )


def install_launcher():
    root = Path(os.getenv('XDG_DATA_HOME', Path.home() / '.local/share')) / 'applications'
    def quoted(relative):
        return str(backend.CONFIG / relative).replace('\\', '\\\\').replace('"', '\\"').replace('`', '\\`').replace('$', '\\$')
    backend.atomic(
        root / 'homelet-settings.desktop',
        (
            '[Desktop Entry]\n'
            'Type=Application\n'
            'Name=Let Settings\n'
            'Comment=Personalize your desktop, displays and widgets\n'
            'Exec=python3 "' + quoted('hypr/material/settings.py') + '"\n'
            f'Icon={backend.CONFIG / "waybar/settings-logo.svg"}\n'
            'Terminal=false\n'
            'Categories=Settings;DesktopSettings;\n'
            'StartupWMClass=local.homelet.Settings\n'
        ).encode(),
    )
    backend.atomic(root / 'local.homelet.KeyStats.desktop', (
        '[Desktop Entry]\nType=Application\nName=Let Key Stats\n'
        'Comment=Keyboard press counts and activity charts\n'
        'Exec=python3 "' + quoted('waybar/popups.py') + '" keys\n'
        'Icon=input-keyboard\nTerminal=false\nCategories=Utility;\n').encode())


if '--install-launcher' in sys.argv:
    install_launcher()
    raise SystemExit

import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import Gtk, Gdk, Gio, GLib, GdkPixbuf, Pango
import widgets as widget
import app_activity
import palettes
import typing_sound
import keybinds
import q11
import system_settings as system
import wallpaper_library as wallpapers


def let_icon(size):
    try:
        return GdkPixbuf.Pixbuf.new_from_file_at_scale(
            str(HERE.parents[1] / 'waybar/settings-logo.svg'), size, size, True)
    except GLib.Error:  # Mixed-version or partial desktop installation.
        return Gtk.IconTheme.get_default().load_icon('preferences-desktop', size, Gtk.IconLookupFlags.FORCE_SIZE)


def let_emblem(size):
    image = Gtk.Image.new_from_pixbuf(let_icon(size))
    image.set_valign(Gtk.Align.CENTER)
    return image


def draw_vector_icon(cr, kind, size, hex_color, accent_color=None):
    """Draw crisp geometric icons in Cairo so controls never depend on external icon fonts."""
    widget.color(cr, hex_color)
    cr.set_line_width(max(1.5, size * 0.09))
    cr.set_line_cap(1)
    cr.set_line_join(1)
    c = size / 2
    r = size * 0.36
    if kind == 'appearance':
        widget.flower(cr, c, c, r * 1.15, 6)
        widget.color(cr, accent_color or '#1f1f1f')
        cr.arc(c, c, r * 0.32, 0, math.tau)
        cr.fill()
    elif kind == 'backups':
        widget.rounded(cr, c-r, c-r*.55, 2*r, 1.45*r, r*.18)
        cr.stroke()
        cr.move_to(c-r, c-r); cr.line_to(c+r, c-r)
        cr.move_to(c-r*.25, c); cr.line_to(c+r*.25, c)
        cr.stroke()
    elif kind == 'update':
        cr.arc(c, c, r, -1.1, 3.8)
        cr.stroke()
        cr.move_to(c, c-r*.55); cr.line_to(c, c+r*.48)
        cr.move_to(c-r*.4, c+r*.08); cr.line_to(c, c+r*.48); cr.line_to(c+r*.4, c+r*.08)
        cr.stroke()
    elif kind == 'activity':
        for i, height in enumerate((.34, .64, .48)):
            x = size * (.24 + .26*i)
            cr.move_to(x, size*.82)
            cr.line_to(x, size*(.82-height))
        cr.set_line_width(size*.16)
        cr.stroke()
    elif kind == 'displays':
        w, h = size * 0.68, size * 0.46
        x, y = (size - w) / 2, size * 0.19
        widget.rounded(cr, x, y, w, h, size * 0.09)
        cr.stroke()
        cr.move_to(c, y + h)
        cr.line_to(c, size * 0.80)
        cr.move_to(c - size * 0.18, size * 0.80)
        cr.line_to(c + size * 0.18, size * 0.80)
        cr.stroke()
    elif kind == 'widgets':
        gap = size * 0.10
        cell = size * 0.28
        start = c - cell - gap / 2
        for ix, iy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            widget.rounded(cr, start + ix * (cell + gap), start + iy * (cell + gap), cell, cell, size * 0.08)
            cr.fill() if (ix + iy) % 2 == 0 else cr.stroke()
    elif kind == 'lockscreen':
        bw, bh = size * 0.56, size * 0.40
        bx, by = (size - bw) / 2, size * 0.44
        widget.rounded(cr, bx, by, bw, bh, size * 0.10)
        cr.stroke()
        cr.arc(c, by, size * 0.17, math.pi, math.tau)
        cr.stroke()
        cr.arc(c, by + bh * 0.50, size * 0.06, 0, math.tau)
        cr.fill()
    elif kind == 'waybar':
        w, h = size * 0.72, size * 0.52
        x, y = (size - w) / 2, (size - h) / 2
        widget.rounded(cr, x, y, w, h, size * 0.10)
        cr.stroke()
        widget.rounded(cr, x + size * 0.07, y + size * 0.08, w - size * 0.14, size * 0.10, size * 0.05)
        cr.fill()
    elif kind == 'mouse':
        widget.rounded(cr, size*.18, size*.07, size*.64, size*.86, size*.31)
        cr.stroke()
        cr.move_to(c, size*.25)
        cr.line_to(c, size*.41)
        cr.stroke()
    elif kind == 'input':
        w, h = size * 0.78, size * 0.50
        x, y = (size - w) / 2, (size - h) / 2
        widget.rounded(cr, x, y, w, h, size * 0.10)
        cr.stroke()
        for ix in range(3):
            widget.rounded(cr, x + w * (0.13 + ix * 0.20), y + h * 0.24, w * 0.11, h * 0.18, size * 0.02)
            cr.fill()
        widget.rounded(cr, x + w * 0.13, y + h * 0.60, w * 0.44, h * 0.16, size * 0.02)
        cr.fill()
        widget.rounded(cr, x + w * 0.63, y + h * 0.60, w * 0.24, h * 0.16, size * 0.02)
        cr.fill()
    elif kind == 'system':
        for i, h in enumerate((.14, .29, .41, .23, .12)):
            x = size * (.14 + i * .18)
            cr.move_to(x, c - h * size)
            cr.line_to(x, c + h * size)
        cr.stroke()
    elif kind == 'weather':
        cr.arc(c, c, size * .19, 0, math.tau)
        cr.stroke()
        for i in range(8):
            angle = i * math.pi / 4
            dx, dy = math.cos(angle) * size, math.sin(angle) * size
            cr.move_to(c + dx * .32, c + dy * .32)
            cr.line_to(c + dx * .40, c + dy * .40)
        cr.stroke()
    elif kind == 'github':
        for x, y in ((.28, .2), (.28, .8), (.74, .2)):
            cr.arc(size*x, size*y, size*.105, 0, math.tau)
            cr.stroke()
        cr.move_to(size*.28, size*.305)
        cr.line_to(size*.28, size*.695)
        cr.curve_to(size*.28, size*.45, size*.74, size*.57, size*.74, size*.305)
        cr.stroke()
    elif kind == 'server':
        for y in (.16, .56):
            widget.rounded(cr, size*.13, y*size, size*.74, size*.28, size*.07)
            cr.stroke()
            cr.arc(size*.28, size*(y+.14), size*.05, 0, math.tau)
            cr.fill()
    elif kind == 'dev':
        cr.move_to(size*.16, size*.22)
        cr.line_to(size*.44, c)
        cr.line_to(size*.16, size*.78)
        cr.move_to(c, size*.78)
        cr.line_to(size*.86, size*.78)
        cr.stroke()
    elif kind == 'keybinds':
        for x in (.29, .71):
            for y in (.29, .71):
                cr.arc(size*x, size*y, size*.125, 0, math.tau)
                cr.stroke()
        widget.rounded(cr, size*.29, size*.29, size*.42, size*.42, size*.03)
        cr.stroke()
    elif kind == 'about_system':
        s = size * 0.48
        x, y = c - s / 2, c - s / 2
        widget.rounded(cr, x, y, s, s, size * 0.08)
        cr.stroke()
        inner = s * 0.46
        widget.rounded(cr, c - inner / 2, c - inner / 2, inner, inner, size * 0.04)
        cr.fill()
        for off in (-s * 0.24, s * 0.24):
            cr.move_to(c + off, y - size * 0.13); cr.line_to(c + off, y)
            cr.move_to(c + off, y + s); cr.line_to(c + off, y + s + size * 0.13)
            cr.move_to(x - size * 0.13, c + off); cr.line_to(x, c + off)
            cr.move_to(x + s, c + off); cr.line_to(x + s + size * 0.13, c + off)
        cr.stroke()
    elif kind == 'about':
        cr.arc(c, c, r * 1.02, 0, math.tau)
        cr.stroke()
        cr.arc(c, c - size * 0.15, size * 0.055, 0, math.tau)
        cr.fill()
        cr.move_to(c, c - size * 0.02)
        cr.line_to(c, c + size * 0.20)
        cr.stroke()
    elif kind == 'wallpaper':
        w, h = size * 0.70, size * 0.52
        x, y = (size - w) / 2, (size - h) / 2
        widget.rounded(cr, x, y, w, h, size * 0.10)
        cr.stroke()
        cr.move_to(x + w * 0.15, y + h * 0.75)
        cr.line_to(x + w * 0.42, y + h * 0.42)
        cr.line_to(x + w * 0.62, y + h * 0.64)
        cr.line_to(x + w * 0.75, y + h * 0.50)
        cr.line_to(x + w * 0.86, y + h * 0.75)
        cr.stroke()
    elif kind == 'scale':
        s = size * 0.28
        cr.move_to(c - s, c + s)
        cr.line_to(c + s, c - s)
        cr.move_to(c + s * 0.2, c - s)
        cr.line_to(c + s, c - s)
        cr.line_to(c + s, c - s * 0.2)
        cr.move_to(c - s * 0.2, c + s)
        cr.line_to(c - s, c + s)
        cr.line_to(c - s, c + s * 0.2)
        cr.stroke()
    elif kind == 'dock':
        w, h = size * 0.78, size * 0.54
        x, y = (size - w) / 2, (size - h) / 2
        widget.rounded(cr, x, y, w, h, size * 0.12)
        cr.stroke()
        pill_w, pill_h = w * 0.72, size * 0.14
        px, py = c - pill_w / 2, y + h - pill_h - size * 0.08
        widget.rounded(cr, px, py, pill_w, pill_h, pill_h / 2)
        cr.fill()
    elif kind == 'quick_actions':
        w, h = size * 0.72, size * 0.62
        x, y = (size - w) / 2, (size - h) / 2
        widget.rounded(cr, x, y, w, h, size * 0.10)
        cr.stroke()
        pane_w = w * 0.36
        widget.rounded(cr, x + w - pane_w - w * 0.06, y + h * 0.12, pane_w, h * 0.76, size * 0.06)
        cr.fill()
        cr.move_to(x + w * 0.16, y + h * 0.36)
        cr.line_to(x + w * 0.44, y + h * 0.36)
        cr.move_to(x + w * 0.16, y + h * 0.60)
        cr.line_to(x + w * 0.38, y + h * 0.60)
        cr.stroke()
    elif kind == 'pixel':
        w, h = size * 0.50, size * 0.80
        x, y = (size - w) / 2, (size - h) / 2
        widget.rounded(cr, x, y, w, h, size * 0.11)
        cr.stroke()
        bar_w, bar_h = w * 0.78, size * 0.14
        widget.rounded(cr, c - bar_w / 2, y + h * 0.16, bar_w, bar_h, bar_h / 2)
        cr.fill()
    elif kind == 'watch':
        wr = size * 0.28
        cr.arc(c, c, wr, 0, math.tau)
        cr.stroke()
        cr.move_to(c + wr + size * 0.08, c - wr * 0.34)
        cr.line_to(c + wr + size * 0.08, c + wr * 0.34)
        cr.move_to(c - wr * 0.45, c - wr - size * 0.11)
        cr.line_to(c + wr * 0.45, c - wr - size * 0.11)
        cr.move_to(c - wr * 0.45, c + wr + size * 0.11)
        cr.line_to(c + wr * 0.45, c + wr + size * 0.11)
        cr.move_to(c, c)
        cr.line_to(c, c - wr * 0.48)
        cr.move_to(c, c)
        cr.line_to(c + wr * 0.38, c + wr * 0.20)
        cr.stroke()
    elif kind == 'ai':
        widget.rounded(cr, size * .10, size * .14, size * .80, size * .58, size * .16)
        cr.stroke()
        cr.move_to(size * .38, size * .72)
        cr.line_to(size * .24, size * .88)
        cr.stroke()
        for x in (.32, .5, .68):
            cr.arc(size * x, size * .43, size * .045, 0, math.tau)
            cr.fill()
    elif kind == 'translator':
        widget.rounded(cr, size * 0.10, size * 0.12, size * 0.64, size * 0.44, size * 0.13)
        cr.stroke()
        cr.move_to(size * 0.30, size * 0.56)
        cr.line_to(size * 0.20, size * 0.72)
        cr.move_to(size * 0.20, size * 0.72)
        cr.line_to(size * 0.42, size * 0.56)
        cr.move_to(size * 0.22, size * 0.28)
        cr.line_to(size * 0.62, size * 0.28)
        cr.move_to(size * 0.22, size * 0.40)
        cr.line_to(size * 0.48, size * 0.40)
        cr.stroke()
        cr.move_to(size * 0.58, size * 0.78)
        cr.line_to(size * 0.88, size * 0.78)
        cr.move_to(size * 0.81, size * 0.70)
        cr.line_to(size * 0.89, size * 0.78)
        cr.line_to(size * 0.81, size * 0.86)
        cr.move_to(size * 0.88, size * 0.92)
        cr.line_to(size * 0.58, size * 0.92)
        cr.move_to(size * 0.65, size * 0.84)
        cr.line_to(size * 0.57, size * 0.92)
        cr.line_to(size * 0.65, size * 1.0)
        cr.stroke()



def widget_category(kind):
    if kind in widget.layouts.LOCK_SPECS:
        return 'lock'
    if kind in widget.LIVE_KINDS:
        return 'shape'
    if kind in widget.STATIC_KINDS:
        return 'shape'
    return 'info'


class OpeningOverlay(Gtk.Overlay):
    """Leave window motion to the compositor; repaint only a small cached emblem."""
    def __init__(self, enabled=True):
        super().__init__()
        self.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(self.content)
        self.progress = 0. if enabled else 1.
        self.started = None
        self.tick_id = None
        self.art = None
        self.area = Gtk.DrawingArea()
        self.area.set_size_request(144,144)
        self.area.set_halign(Gtk.Align.CENTER)
        self.area.set_valign(Gtk.Align.CENTER)
        self.area.set_no_show_all(True)
        self.add_overlay(self.area)
        self.set_overlay_pass_through(self.area,True)
        self.area.connect('draw',self.draw_emblem)
        self.connect('map',self.begin)
        self.connect('destroy',self.cleanup)
        if enabled:self.area.show()

    def begin(self, *_):
        if self.progress >= 1 or self.tick_id is not None:return
        scale = max(1,self.get_scale_factor())
        self.art = widget.cairo.ImageSurface(widget.cairo.FORMAT_ARGB32,144*scale,144*scale)
        self.art.set_device_scale(scale,scale)
        cr = widget.cairo.Context(self.art)
        cr.scale(1 / scale, 1 / scale)
        Gdk.cairo_set_source_pixbuf(cr, let_icon(96 * scale), 24 * scale, 24 * scale)
        cr.paint()
        self.tick_id = self.area.add_tick_callback(self.advance)

    def advance(self, _, clock):
        now = clock.get_frame_time()
        if self.started is None:self.started = now
        self.progress = min(1.,(now-self.started)/(motion.DURATION*1_000_000))
        if self.progress >= 1:
            self.tick_id = None
            self.area.hide()
            self.art = None
            return False
        self.area.queue_draw()
        return True

    def cleanup(self, *_):
        if self.tick_id is not None:
            self.area.remove_tick_callback(self.tick_id)
            self.tick_id = None
        self.art = None

    def draw_emblem(self, _, cr):
        if self.art is None:return False
        values = motion.frame(self.progress)
        cr.save();cr.translate(72,72)
        cr.rotate(values['angle']);cr.scale(values['emblem_scale'],values['emblem_scale'])
        cr.set_source_surface(self.art,-72,-72)
        cr.paint_with_alpha(values['emblem_alpha']);cr.restore()
        return False


class Settings(Gtk.Application):
    def __init__(self):
        super().__init__(application_id='local.homelet.Settings', flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.window = None
        self.busy = False
        self.sound_changes = {}
        self.sound_timer = None
        self.saving_sound = False
        self.page = 'appearance'
        self.expanded_groups = set()
        self.group_widgets = {}
        self.restart_about = False
        self.search_active = False
        self.panel_section = 'panel'
        self.gallery_filter = {'widgets': 'all', 'lockscreen': 'all'}
        self.selected_monitor = {'widgets': None, 'lockscreen': None}
        self.state_stamp = None
        self.keybind_query = ''
        self.css = Gtk.CssProvider()
        self.connect('activate', self.activate_window)

    def style(self):
        colors = palettes.PALETTES[palettes.selected()]
        self.css.load_from_data((palettes.css(palettes.selected()) + (HERE / 'settings.css').read_text()).encode())
        self.colors = colors

    def activate_window(self, *_):
        if self.window:
            self.window.present()
            return
        install_launcher()
        widget.font_setup()
        self.style()
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), self.css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        win = Gtk.ApplicationWindow(application=self, title='Let Settings')
        self.window = win
        win.set_icon(let_icon(128))
        win.set_default_size(1020, 760)
        win.set_size_request(680, 480)
        header = Gtk.HeaderBar(title='Let', subtitle='Settings')
        header.set_show_close_button(True)
        search_entry = Gtk.SearchEntry(placeholder_text='Search settings…')
        search_entry.set_tooltip_text('Search settings · Ctrl+F · Поиск настроек')
        search_entry.connect('activate', self.open_first_result)
        self.search_entry = search_entry
        self.search_return_page = 'appearance'
        search_entry.connect('search-changed', self.search_settings)

        def search_shortcut(_, event):
            if event.state & Gdk.ModifierType.CONTROL_MASK and event.keyval in (Gdk.KEY_f, Gdk.KEY_F):
                search_entry.grab_focus()
                return True
            if event.keyval == Gdk.KEY_Escape and search_entry.get_text():
                search_entry.set_text('')
                return True
            return False
        win.connect('key-press-event', search_shortcut)
        win.set_titlebar(header)
        win.connect('destroy', lambda *_: setattr(self, 'window', None))
        win.connect('focus-in-event', self.on_window_focus)
        typing_sound.attach_window(win)

        gtk_settings = Gtk.Settings.get_default()
        motion_enabled = system.read()['animations'] and gtk_settings.get_property('gtk-enable-animations')
        opening = OpeningOverlay(enabled=motion_enabled)
        outer = opening.content
        win.add(opening)
        body = Gtk.Box(spacing=0)
        outer.pack_start(body, True, True, 0)
        self.body = body

        self.build_sidebar(body)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        body.pack_start(scroller, True, True, 0)
        self.page_scroll = scroller.get_vadjustment()

        self.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        # Keep controls near their labels on wide and ultrawide monitors.
        def fit_content(_, allocation):
            margin = max(20, (allocation.width - 960) // 2)
            if self.content.get_margin_start() != margin:
                self.content.set_margin_start(margin)
                self.content.set_margin_end(margin)

        scroller.connect('size-allocate', fit_content)
        self.content.set_margin_top(22)
        self.content.set_margin_bottom(28)
        scroller.add(self.content)

        status_bar = Gtk.Box()
        status_bar.get_style_context().add_class('status-bar')
        self.status = Gtk.Label(label='Changes apply to your current session.', xalign=0)
        self.status.set_line_wrap(True)
        self.status.get_style_context().add_class('row-desc')
        self.status.set_margin_start(24)
        self.status.set_margin_end(24)
        self.status.set_margin_top(10)
        self.status.set_margin_bottom(10)
        status_bar.pack_start(self.status, True, True, 0)
        outer.pack_start(status_bar, False, False, 0)

        self.show_page(self.page)
        win.fullscreen()
        win.show_all()
        win.present()

    def layout_stamp(self):
        import dock_config
        stamps = []
        for path in (widget.layouts.STATE, widget.lock_layout.STATE, dock_config.STATE):
            try:
                stamps.append(path.stat().st_mtime_ns)
            except OSError:
                stamps.append(0)
        return tuple(stamps)

    def on_window_focus(self, *_):
        if self.busy or self.search_active:
            return False
        if self.page == 'activity':
            # Waybar can change the same switch while Settings is in the background.
            self.show_page(self.page)
            return False
        if self.page not in ('widgets', 'lockscreen', 'dock'):
            return False
        stamp = self.layout_stamp()
        if stamp != self.state_stamp:
            self.show_page(self.page)
        return False

    def animations_enabled(self):
        gtk_settings = Gtk.Settings.get_default()
        gtk_ok = bool(gtk_settings.get_property('gtk-enable-animations')) if gtk_settings else True
        try:
            return bool(system.read().get('animations', True)) and gtk_ok
        except Exception:
            return gtk_ok

    def build_sidebar(self, parent):
        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        sidebar.set_size_request(268, -1)
        sidebar.get_style_context().add_class('nav-sidebar')
        parent.pack_start(sidebar, False, False, 0)
        top = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        top.set_border_width(14)
        sidebar.pack_start(top, False, False, 0)

        header = Gtk.Box(spacing=10)
        header.set_margin_start(6)
        header.set_margin_end(6)
        header.set_margin_bottom(12)
        header.pack_start(let_emblem(32), False, False, 0)
        title_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        eyebrow = Gtk.Label(label='LET', xalign=0)
        eyebrow.get_style_context().add_class('eyebrow')
        title = Gtk.Label(label='Settings', xalign=0)
        title.get_style_context().add_class('sidebar-title')
        title_box.pack_start(eyebrow, False, False, 0)
        title_box.pack_start(title, False, False, 0)
        header.pack_start(title_box, True, True, 0)
        top.pack_start(header, False, False, 0)
        top.pack_start(self.search_entry, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sidebar.pack_start(scroll, True, True, 0)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        inner.set_margin_start(10)
        inner.set_margin_end(10)
        inner.set_margin_top(2)
        inner.set_margin_bottom(14)
        scroll.add(inner)

        self.navigation = {}
        self.group_widgets = {}
        initial_group = settings_search.group_of(self.page)
        self.expanded_groups = {initial_group} if initial_group else set()

        for group, pages in settings_search.GROUPS.items():
            meta_icon, meta_desc = settings_search.GROUP_META.get(group, (pages[0][0], ''))
            group_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            group_box.get_style_context().add_class('nav-group')

            expanded = group in self.expanded_groups
            state = {
                'box': group_box,
                'pages': [p[0] for p in pages],
                'desc': meta_desc,
                'angle': 1.0 if expanded else 0.0,
                'target': 1.0 if expanded else 0.0,
                'start_angle': 1.0 if expanded else 0.0,
                'start_time': None,
                'tick_id': None,
            }

            group_btn = Gtk.Button()
            group_btn.get_style_context().add_class('nav-group-btn')
            group_btn.get_accessible().set_name(group)
            group_btn.set_tooltip_text(meta_desc)

            head = Gtk.Box(spacing=11)
            badge = Gtk.DrawingArea()
            badge.set_size_request(34, 34)
            badge.set_valign(Gtk.Align.CENTER)

            def paint_badge(_, cr, g=group, icon_kind=meta_icon):
                is_expanded = g in self.expanded_groups
                has_active = (not self.search_active) and (self.page in self.group_widgets[g]['pages'])
                if has_active and not is_expanded:
                    widget.color(cr, self.colors[3])
                    widget.rounded(cr, 0, 0, 34, 34, 11)
                    cr.fill()
                    fg, bg = self.colors[1], self.colors[3]
                elif has_active:
                    widget.color(cr, self.colors[3], 0.18)
                    widget.rounded(cr, 0, 0, 34, 34, 11)
                    cr.fill()
                    fg, bg = self.colors[3], self.colors[2]
                elif is_expanded:
                    widget.color(cr, self.colors[1])
                    widget.rounded(cr, 0, 0, 34, 34, 11)
                    cr.fill()
                    fg, bg = self.colors[4], self.colors[1]
                else:
                    widget.color(cr, self.colors[1], 0.65)
                    widget.rounded(cr, 0, 0, 34, 34, 11)
                    cr.fill()
                    fg, bg = self.colors[5], self.colors[1]
                cr.save()
                cr.translate(7, 7)
                draw_vector_icon(cr, icon_kind, 20, fg, bg)
                cr.restore()
                return False

            badge.connect('draw', paint_badge)
            head.pack_start(badge, False, False, 0)

            labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            labels.set_valign(Gtk.Align.CENTER)
            g_title = Gtk.Label(label=group, xalign=0)
            g_title.get_style_context().add_class('nav-group-title')
            g_sub = Gtk.Label(label=meta_desc, xalign=0)
            g_sub.set_ellipsize(Pango.EllipsizeMode.END)
            g_sub.get_style_context().add_class('nav-group-sub')
            labels.pack_start(g_title, False, False, 0)
            labels.pack_start(g_sub, False, False, 0)
            head.pack_start(labels, True, True, 0)

            chevron = Gtk.DrawingArea()
            chevron.set_size_request(20, 20)
            chevron.set_valign(Gtk.Align.CENTER)

            def paint_chevron(_, cr, g=group):
                st = self.group_widgets[g]
                has_active = (not self.search_active) and (self.page in st['pages'])
                is_expanded = g in self.expanded_groups
                widget.color(cr, self.colors[3] if has_active else (self.colors[4] if is_expanded else self.colors[5]))
                cr.save()
                cr.translate(10, 10)
                cr.rotate(st['angle'] * (math.pi / 2))
                cr.set_line_width(1.8)
                cr.set_line_cap(1)
                cr.set_line_join(1)
                cr.move_to(-2.2, -4.4)
                cr.line_to(2.6, 0.0)
                cr.line_to(-2.2, 4.4)
                cr.stroke()
                cr.restore()
                return False

            chevron.connect('draw', paint_chevron)

            def cleanup_chevron(_, g=group):
                st = self.group_widgets.get(g)
                if st and st['tick_id'] is not None:
                    st['chevron'].remove_tick_callback(st['tick_id'])
                    st['tick_id'] = None

            chevron.connect('destroy', cleanup_chevron)
            head.pack_end(chevron, False, False, 0)

            group_btn.add(head)
            group_btn.connect('clicked', lambda _, g=group: self.toggle_group(g))
            group_box.pack_start(group_btn, False, False, 0)

            revealer = Gtk.Revealer()
            revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
            revealer.set_transition_duration(240 if self.animations_enabled() else 0)
            revealer.set_reveal_child(expanded)

            children_wrap = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
            children_wrap.get_style_context().add_class('nav-children')
            children_wrap.set_margin_start(14)
            children_wrap.set_margin_end(6)
            children_wrap.set_margin_top(2)
            children_wrap.set_margin_bottom(8)

            rail = Gtk.DrawingArea()
            rail.set_size_request(14, -1)
            children_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)

            def paint_rail(area, cr, g=group):
                h = area.get_allocated_height()
                if h < 12:
                    return False
                top_y, bot_y = 10.0, max(10.0, h - 10.0)
                widget.color(cr, self.colors[4], 0.14)
                cr.set_line_width(2.0)
                cr.set_line_cap(1)
                cr.move_to(5.0, top_y)
                cr.line_to(5.0, bot_y)
                cr.stroke()
                if not self.search_active and self.page in self.group_widgets[g]['pages']:
                    active_btn = self.navigation.get(self.page)
                    if active_btn and active_btn.get_mapped():
                        coords = active_btn.translate_coordinates(area, 0, 0)
                        if coords is not None:
                            bh = active_btn.get_allocated_height()
                            y0 = max(4.0, coords[1] + 6.0)
                            y1 = min(h - 4.0, coords[1] + bh - 6.0)
                            if y1 > y0:
                                widget.color(cr, self.colors[3])
                                cr.set_line_width(3.0)
                                cr.set_line_cap(1)
                                cr.move_to(5.0, y0)
                                cr.line_to(5.0, y1)
                                cr.stroke()
                return False

            rail.connect('draw', paint_rail)
            children_wrap.pack_start(rail, False, False, 0)
            children_wrap.pack_start(children_box, True, True, 0)

            for key, item_title, description, _ in pages:
                button = Gtk.Button()
                button.get_style_context().add_class('nav-item')
                button.get_style_context().add_class('nav-subitem')
                button.get_accessible().set_name(item_title)
                button.set_tooltip_text(description)
                row = Gtk.Box(spacing=9)
                icon = Gtk.DrawingArea()
                icon.set_size_request(18, 18)
                icon.set_valign(Gtk.Align.CENTER)

                def paint(_, cr, k=key):
                    selected = self.page == k and not self.search_active
                    fg = self.colors[1] if selected else self.colors[5]
                    bg = self.colors[3] if selected else self.colors[2]
                    draw_vector_icon(cr, k, 18, fg, bg)
                    return False

                icon.connect('draw', paint)
                row.pack_start(icon, False, False, 0)
                lbl = Gtk.Label(label=item_title, xalign=0)
                lbl.set_ellipsize(Pango.EllipsizeMode.END)
                row.pack_start(lbl, True, True, 0)
                button.add(row)
                button.connect('clicked', lambda _, page=key: self.show_page(page))
                children_box.pack_start(button, False, False, 0)
                self.navigation[key] = button

            revealer.add(children_wrap)
            group_box.pack_start(revealer, False, False, 0)
            inner.pack_start(group_box, False, False, 0)

            state.update({
                'button': group_btn,
                'badge': badge,
                'subtitle': g_sub,
                'chevron': chevron,
                'revealer': revealer,
                'rail': rail,
            })
            self.group_widgets[group] = state

        self.sync_sidebar()

    def _animate_chevron(self, group, target):
        state = self.group_widgets.get(group)
        if not state:
            return
        state['target'] = target
        chevron = state['chevron']
        if state['tick_id'] is not None:
            chevron.remove_tick_callback(state['tick_id'])
            state['tick_id'] = None
        if not self.animations_enabled() or not chevron.get_mapped():
            state['angle'] = target
            chevron.queue_draw()
            return
        state['start_angle'] = state['angle']
        state['start_time'] = None

        def step(area, clock):
            now = clock.get_frame_time()
            if state['start_time'] is None:
                state['start_time'] = now
            t = min(1.0, (now - state['start_time']) / 220_000.0)
            ease = 1.0 - (1.0 - t) ** 3
            state['angle'] = state['start_angle'] + (state['target'] - state['start_angle']) * ease
            area.queue_draw()
            if t >= 1.0:
                state['angle'] = state['target']
                state['tick_id'] = None
                return False
            return True

        state['tick_id'] = chevron.add_tick_callback(step)

    def set_group_expanded(self, group, expanded, exclusive=False):
        if group not in self.group_widgets:
            return
        changed = set()
        if expanded:
            if exclusive:
                for other in list(self.expanded_groups):
                    if other != group:
                        self.expanded_groups.discard(other)
                        changed.add(other)
            if group not in self.expanded_groups:
                self.expanded_groups.add(group)
                changed.add(group)
        else:
            if group in self.expanded_groups:
                self.expanded_groups.discard(group)
                changed.add(group)
        duration = 240 if self.animations_enabled() else 0
        for name in changed:
            state = self.group_widgets[name]
            is_open = name in self.expanded_groups
            state['revealer'].set_transition_duration(duration)
            state['revealer'].set_reveal_child(is_open)
            self._animate_chevron(name, 1.0 if is_open else 0.0)
        self.sync_sidebar()

    def toggle_group(self, group):
        if group in self.expanded_groups:
            self.set_group_expanded(group, False, exclusive=False)
        else:
            self.set_group_expanded(group, True, exclusive=True)

    def sync_sidebar(self):
        for name, button in self.navigation.items():
            ctx = button.get_style_context()
            if name == self.page and not self.search_active:
                ctx.add_class('selected')
            else:
                ctx.remove_class('selected')
            button.queue_draw()
        for group, state in self.group_widgets.items():
            is_expanded = group in self.expanded_groups
            has_active = (not self.search_active) and (self.page in state['pages'])
            ctx = state['box'].get_style_context()
            if is_expanded:
                ctx.add_class('expanded')
            else:
                ctx.remove_class('expanded')
            if has_active:
                ctx.add_class('has-active')
            else:
                ctx.remove_class('has-active')
            if has_active and not is_expanded:
                state['subtitle'].set_text(f'● {settings_search.page_title(self.page)}')
            else:
                state['subtitle'].set_text(state['desc'])
            state['badge'].queue_draw()
            state['chevron'].queue_draw()
            state['rail'].queue_draw()

    def label(self, text, style=None):
        lbl = Gtk.Label(label=text, xalign=0)
        lbl.set_line_wrap(True)
        lbl.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        if style:
            lbl.get_style_context().add_class(style)
        return lbl

    def divider(self, margin=0):
        line = Gtk.Box()
        line.set_size_request(-1, 1)
        line.get_style_context().add_class('nav-divider' if margin else 'row-divider')
        if margin:
            line.set_margin_top(margin)
            line.set_margin_bottom(margin)
            line.set_margin_start(6)
            line.set_margin_end(6)
        return line

    def card(self, pad=16, spacing=12, style='settings-card'):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.get_style_context().add_class(style)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing)
        inner.set_margin_start(pad)
        inner.set_margin_end(pad)
        inner.set_margin_top(pad)
        inner.set_margin_bottom(pad)
        outer.pack_start(inner, True, True, 0)
        return outer, inner

    def blob(self):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.get_style_context().add_class('settings-card')
        return outer

    def setting_row(self, title, description=None, icon_kind=None, controls=()):
        row = Gtk.Box(spacing=14)
        row.set_margin_start(16)
        row.set_margin_end(16)
        row.set_margin_top(12)
        row.set_margin_bottom(12)
        if icon_kind:
            badge = Gtk.DrawingArea()
            badge.set_size_request(34, 34)
            badge.set_valign(Gtk.Align.CENTER)

            def paint(_, cr, k=icon_kind):
                widget.color(cr, self.colors[1])
                widget.rounded(cr, 0, 0, 34, 34, 11)
                cr.fill()
                cr.save()
                cr.translate(6, 6)
                draw_vector_icon(cr, k, 22, self.colors[3], self.colors[1])
                cr.restore()
                return False

            badge.connect('draw', paint)
            row.pack_start(badge, False, False, 0)

        text_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        text_col.set_valign(Gtk.Align.CENTER)
        text_col.pack_start(self.label(title, 'row-title'), False, False, 0)
        if description:
            text_col.pack_start(self.label(description, 'row-desc'), False, False, 0)
        row.pack_start(text_col, True, True, 0)

        if controls:
            ctrl_box = Gtk.Box(spacing=8)
            ctrl_box.set_valign(Gtk.Align.CENTER)
            for ctrl in controls:
                ctrl.set_valign(Gtk.Align.CENTER)
                ctrl_box.pack_start(ctrl, False, False, 0)
            row.pack_end(ctrl_box, False, False, 0)
        return row

    def switch(self, active):
        # state-set can fire during construction. Bind only after initialization.
        control = Gtk.Switch()
        control.set_active(active)

        def clicked(widget, _state):
            if widget.get_mapped() and widget.is_sensitive():
                typing_sound.play('button')
            return False

        control.connect('state-set', clicked)
        return control

    def button(self, label, callback, style=None):
        btn = Gtk.Button(label=label)
        if style:
            btn.get_style_context().add_class(style)
        btn.connect('clicked', callback)
        return btn

    def open_first_result(self, entry):
        results = settings_search.search(entry.get_text())
        if results:
            self.show_page(results[0][0])

    def search_settings(self, entry):
        if self.busy or not hasattr(self, 'content'):
            return
        query = entry.get_text().strip()
        if not query:
            if self.search_active:
                self.show_page(self.search_return_page)
            return
        if not self.search_active:
            self.search_return_page = self.page
        self.search_active = True
        for child in self.content.get_children():
            child.destroy()
        self.sync_sidebar()
        self.page_scroll.set_value(0)
        results = settings_search.search(query)
        self.heading('Search settings', f'{len(results)} results · {query}', eyebrow='SEARCH')
        for key, title, description, _ in results:
            button = Gtk.Button()
            button.get_style_context().add_class('search-result-btn')
            row = Gtk.Box(spacing=12)
            row.set_border_width(8)
            badge = Gtk.DrawingArea()
            badge.set_size_request(34, 34)
            badge.set_valign(Gtk.Align.CENTER)

            def paint_result(_, cr, k=key):
                widget.color(cr, self.colors[1])
                widget.rounded(cr, 0, 0, 34, 34, 11)
                cr.fill()
                cr.save()
                cr.translate(7, 7)
                draw_vector_icon(cr, k, 20, self.colors[3], self.colors[1])
                cr.restore()
                return False

            badge.connect('draw', paint_result)
            row.pack_start(badge, False, False, 0)
            labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            labels.set_valign(Gtk.Align.CENTER)
            top_line = Gtk.Box(spacing=8)
            top_line.pack_start(self.label(title, 'row-title'), False, False, 0)
            grp = settings_search.group_of(key)
            if grp:
                pill = Gtk.Label(label=grp)
                pill.get_style_context().add_class('badge-pill')
                top_line.pack_start(pill, False, False, 0)
            labels.pack_start(top_line, False, False, 0)
            labels.pack_start(self.label(description, 'row-desc'), False, False, 0)
            row.pack_start(labels, True, True, 0)
            button.add(row)
            button.connect('clicked', lambda _, key=key: self.show_page(key))
            self.content.pack_start(button, False, False, 0)
        if not results:
            self.content.pack_start(self.label('Try “SSH”, “обои”, “анимация” or “widgets”.', 'muted'), False, False, 0)
        self.content.show_all()

    def show_page(self, key):
        if self.busy:
            return
        if self.search_active or self.page != key:
            self.page_scroll.set_value(0)
        self.search_active = False
        if hasattr(self, 'search_entry'):
            self.search_entry.set_text('')
        self.page = key
        self.state_stamp = self.layout_stamp()
        parent_group = settings_search.group_of(key)
        if parent_group and parent_group in self.group_widgets:
            self.set_group_expanded(parent_group, True, exclusive=True)
        for child in self.content.get_children():
            child.destroy()
        try:
            getattr(self, 'page_' + key)()
        except Exception as error:
            card, inner = self.card()
            inner.pack_start(self.label(str(error), 'muted'), False, False, 0)
            self.content.pack_start(card, False, False, 0)
        self.content.show_all()
        self.sync_sidebar()
        focus = self.navigation.get(key)
        if focus:
            # Defer until the window is realised so the current page keeps focus
            # instead of the first sidebar button (which otherwise shows a ring).
            GLib.idle_add(focus.grab_focus)

    def heading(self, title, description, eyebrow=None):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.set_margin_bottom(4)
        crumb = eyebrow if eyebrow is not None else settings_search.group_of(self.page)
        if crumb:
            box.pack_start(self.label(crumb.upper(), 'eyebrow'), False, False, 0)
        box.pack_start(self.label(title, 'page-title'), False, False, 0)
        box.pack_start(self.label(description, 'row-desc'), False, False, 0)
        self.content.pack_start(box, False, False, 0)

    def work(self, task, message, done=None, failed=None):
        if self.busy:
            return
        self.busy = True
        self.hold()
        self.body.set_sensitive(False)
        self.status.set_text('Applying…')

        def finish(result, error):
            self.busy = False
            if self.window:
                self.body.set_sensitive(True)
                if error:
                    self.status.set_text('Could not apply: ' + error)
                    if failed:
                        failed(error)
                    else:
                        self.show_page(self.page)
                else:
                    self.style()
                    self.status.set_text(message)
                    if done:
                        done(result)
                    else:
                        self.show_page(self.page)
            self.release()
            return False

        def run():
            try:
                result = task()
                error = None
            except Exception as exc:
                result = None
                error = str(exc)
            GLib.idle_add(finish, result, error)

        threading.Thread(target=run, daemon=True).start()

    def launch(self, script, *args):
        subprocess.Popen([sys.executable, str(script), *args], start_new_session=True)

    def read_monitors(self):
        try:
            return backend.monitors(), None
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            return [], str(error)

    def page_appearance(self):
        self.heading('Appearance', 'Choose a color palette and a wallpaper for your desktop.')
        preview_card, preview_inner = self.card(pad=12, spacing=0)
        path = wallpapers.STATE / 'current.png'
        if not path.exists():
            path = wallpapers.DEFAULT
        try:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), 1400, 900, True)
            art = Gtk.DrawingArea()
            art.set_size_request(-1, 130)

            def draw_wallpaper(area, cr):
                width, height = area.get_allocated_width(), area.get_allocated_height()
                factor = max(width / pixbuf.get_width(), height / pixbuf.get_height())
                widget.rounded(cr, 0, 0, width, height, 14)
                cr.clip()
                cr.translate((width - pixbuf.get_width() * factor) / 2, (height - pixbuf.get_height() * factor) / 2)
                cr.scale(factor, factor)
                Gdk.cairo_set_source_pixbuf(cr, pixbuf, 0, 0)
                cr.paint()
                return False

            art.connect('draw', draw_wallpaper)
            preview_inner.pack_start(art, False, False, 0)
        except GLib.Error:
            pass

        pal_card, pal_inner = self.card(pad=16, spacing=12)
        pal_inner.pack_start(self.label('Color palette', 'card-title'), False, False, 0)
        grid = Gtk.FlowBox(column_spacing=8, row_spacing=8, homogeneous=True)
        grid.set_selection_mode(Gtk.SelectionMode.NONE)
        grid.set_min_children_per_line(2)
        grid.set_max_children_per_line(4)
        pal_inner.pack_start(grid, False, False, 0)
        active_palette = palettes.selected()
        for name, colors in palettes.PALETTES.items():
            button = Gtk.Button()
            button.get_style_context().add_class('palette-tile')
            if name == active_palette:
                button.get_style_context().add_class('active-tile')
            box = Gtk.Box(spacing=10)
            button.add(box)
            swatch = Gtk.DrawingArea()
            swatch.set_size_request(36, 28)
            swatch.set_valign(Gtk.Align.CENTER)

            def draw(_, cr, scheme=colors):
                for x, color in zip((14, 22), scheme[1:3]):
                    widget.color(cr, color)
                    cr.arc(x, 14, 13, 0, math.tau)
                    cr.fill()
                widget.color(cr, scheme[3])
                widget.flower(cr, 14, 14, 11, 6)
                return False

            swatch.connect('draw', draw)
            box.pack_start(swatch, False, False, 0)
            lbl = Gtk.Label(label=colors[0], xalign=0)
            box.pack_start(lbl, True, True, 0)
            if name == active_palette:
                chk = Gtk.Label(label='✓')
                chk.get_style_context().add_class('eyebrow')
                box.pack_end(chk, False, False, 0)
            button.connect('clicked', lambda _, key=name: self.work(lambda: palettes.apply(key), 'Color scheme applied.'))
            button.set_hexpand(True)
            grid.add(button)
        self.content.pack_start(pal_card, False, False, 0)

        effect = Gtk.ComboBoxText()
        effect.set_size_request(185, -1)
        for key, label in wallpapers.EFFECTS.items():
            effect.append(key, label)
        effect.set_active_id(wallpapers.read_settings()['effect'])
        def change_effect(combo):
            value = combo.get_active_id()
            self.work(lambda: wallpapers.refresh_effect(value), 'Wallpaper colors applied.')

        effect.connect('changed', change_effect)
        browse = self.button('Browse wallpapers', lambda *_: self.launch(HERE / 'wallpaper_picker.py'), 'primary-btn')
        preview_inner.pack_start(self.setting_row('Wallpaper', 'Open the collection with Super + W.',
                                                 'wallpaper', (browse,)), False, False, 0)
        preview_inner.pack_start(self.divider(), False, False, 0)
        preview_inner.pack_start(self.setting_row('Wallpaper colors', 'Original, grayscale or palette tint.',
                                                 'appearance', (effect,)), False, False, 0)
        def choose_video(_):
            dialog = Gtk.FileChooserNative.new('Video wallpaper', self.window, Gtk.FileChooserAction.OPEN, 'Use video', 'Cancel')
            formats = Gtk.FileFilter()
            formats.set_name('Local videos')
            for ext in wallpapers.VIDEO_EXTENSIONS:
                formats.add_pattern('*' + ext)
                formats.add_pattern('*' + ext.upper())
            dialog.add_filter(formats)
            if dialog.run() == Gtk.ResponseType.ACCEPT:
                path = dialog.get_filename()
                self.work(lambda: wallpapers.set_video(path), 'Video wallpaper selected.')
            dialog.destroy()

        video = wallpapers.read_settings().get('video')
        controls = [self.button('Choose video', choose_video)]
        if video:
            controls.append(self.button('Stop', lambda _: self.work(wallpapers.set_video, 'Static wallpaper restored.')))
        preview_inner.pack_start(self.divider(), False, False, 0)
        summary = (Path(video).name + ' · ' if video else '') + 'Muted loop · requires mpvpaper and ffmpeg. Image above stays on the lock screen.'
        preview_inner.pack_start(self.setting_row('Video wallpaper', summary, 'wallpaper', controls), False, False, 0)
        self.content.pack_start(preview_card, False, False, 0)

    def page_displays(self):
        import display_manager
        display_manager.build_page(self)

    def preview_context(self):
        return types.SimpleNamespace(
            colors=self.colors,
            weather_data={},
            weather_offline=False,
            metric_data={},
            metric_fraction=lambda _: None,
            audio=types.SimpleNamespace(
                values=[18, 36, 62, 48, 78, 92, 68, 44, 58, 84, 70, 42, 30, 56, 76, 88, 64, 40, 52, 72, 46, 28, 34, 20],
                error=None,
            ),
        )

    def monitor_screens(self, extra_names=()):
        monitors, _ = self.read_monitors()
        screens = {m['name']: (max(1, int(m['width'] / m['scale'])), max(1, int(m['height'] / m['scale']))) for m in monitors}
        for name in extra_names:
            screens.setdefault(name, (1920, 1080))
        return screens

    def open_editor(self, mode, kind=None, monitor=None):
        args = [mode]
        if kind:
            args.append(kind)
        if monitor:
            args.extend(['--monitor', monitor])
        self.launch(HERE / 'widgets.py', *args)

    def placed_chip(self, item, mode, monitor, screen):
        kind = item['kind']
        spec = widget.layouts.ALL_SPECS[kind]
        label, bw, _ = spec
        chip = Gtk.Box()
        chip.get_style_context().add_class('placed-chip')
        row = Gtk.Box(spacing=10)
        row.set_margin_start(10)
        row.set_margin_end(10)
        row.set_margin_top(8)
        row.set_margin_bottom(8)
        chip.pack_start(row, True, True, 0)

        preview = self.preview_context()
        thumb = Gtk.DrawingArea()
        thumb.set_size_request(38, 38)
        thumb.set_valign(Gtk.Align.CENTER)

        def draw_thumb(_, cr, it=item):
            k = it['kind']
            if k in widget.layouts.LOCK_SPECS:
                widget.color(cr, self.colors[2])
                widget.rounded(cr, 0, 0, 38, 38, 10)
                cr.fill()
                if k == 'password':
                    widget.color(cr, self.colors[3])
                    widget.rounded(cr, 4, 13, 30, 12, 6)
                    cr.set_line_width(1.6)
                    cr.stroke()
                    for dx in (11, 19, 27):
                        cr.arc(dx, 19, 1.8, 0, math.tau)
                        cr.fill()
                else:
                    cr.save()
                    cr.translate(7, 7)
                    draw_vector_icon(cr, 'lockscreen' if k == 'hint' else 'about', 24, self.colors[3], self.colors[2])
                    cr.restore()
                return False
            _, w, h = widget.layouts.ALL_SPECS[k]
            scale = min(38 / w, 38 / h)
            cr.translate((38 - w * scale) / 2, (38 - h * scale) / 2)
            cr.scale(scale, scale)
            painter = object.__new__(widget.Surface)
            painter.app = preview
            painter.lock = (mode == 'lock-edit')
            painter.draw_item(cr, w, h, it)
            return False

        thumb.connect('draw', draw_thumb)
        row.pack_start(thumb, False, False, 0)

        pct = round(item['w'] * screen[0] / bw * 100)
        pos = f"{pct}% · {round(item['x'] * 100)}%, {round(item['y'] * 100)}%"
        subtitle = 'Required · always present' if (mode == 'lock-edit' and kind == 'password') else pos

        text_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        text_col.set_valign(Gtk.Align.CENTER)
        t_lbl = Gtk.Label(label=label, xalign=0)
        t_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        t_lbl.get_style_context().add_class('row-title')
        d_lbl = Gtk.Label(label=subtitle, xalign=0)
        d_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        d_lbl.get_style_context().add_class('row-desc')
        text_col.pack_start(t_lbl, False, False, 0)
        text_col.pack_start(d_lbl, False, False, 0)
        row.pack_start(text_col, True, True, 0)

        if not (mode == 'lock-edit' and kind == 'password'):
            def remove_item(_, m=monitor, wid=item['id'], scr=screen):
                if mode == 'lock-edit':
                    self.work(lambda: backend.remove_lock_widget(m, wid, scr), f'{label} removed from {m}.')
                else:
                    self.work(lambda: backend.remove_desktop_widget(m, wid), f'{label} removed from {m}.')

            rem = self.button('×', remove_item, 'icon-btn')
            rem.set_tooltip_text('Remove widget')
            rem.set_valign(Gtk.Align.CENTER)
            row.pack_end(rem, False, False, 0)
        return chip

    def monitor_layout_cards(self, mode, screens, layouts_by_monitor):
        if not screens:
            card, inner = self.card()
            inner.pack_start(
                self.label('No connected monitors detected. You can still open the editor below.', 'muted'),
                False,
                False,
                0,
            )
            self.content.pack_start(card, False, False, 0)
            return

        for mon_name, screen in screens.items():
            items = layouts_by_monitor[mon_name]
            card = self.blob()
            count_text = f"{len(items)} widget" if len(items) == 1 else f"{len(items)} widgets"
            badge = Gtk.Label(label=count_text)
            badge.get_style_context().add_class('badge-pill')
            controls = [badge]
            if mode == 'lock-edit':
                reset_btn = self.button(
                    'Reset',
                    lambda _, m=mon_name, scr=screen: self.work(
                        lambda: backend.reset_lock_layout(m, scr), f'{m}: lock layout reset to defaults.'
                    ),
                )
                controls.append(reset_btn)
            edit_label = 'Edit lock screen' if mode == 'lock-edit' else 'Open editor'
            controls.append(
                self.button(edit_label, lambda _, m=mon_name: self.open_editor(mode, monitor=m), 'primary-btn')
            )
            desc = f"{screen[0]} × {screen[1]} logical · " + (
                'Separate lock layout stored in lock-widgets.json'
                if mode == 'lock-edit'
                else 'Desktop layout stored in widgets.json'
            )
            card.pack_start(
                self.setting_row(mon_name, desc, 'lockscreen' if mode == 'lock-edit' else 'displays', controls),
                False,
                False,
                0,
            )
            card.pack_start(self.divider(), False, False, 0)

            body_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            body_box.set_margin_start(16)
            body_box.set_margin_end(16)
            body_box.set_margin_top(12)
            body_box.set_margin_bottom(14)
            if items:
                grid = Gtk.FlowBox()
                grid.set_selection_mode(Gtk.SelectionMode.NONE)
                grid.set_homogeneous(True)
                grid.set_min_children_per_line(2)
                grid.set_max_children_per_line(2)
                grid.set_row_spacing(8)
                grid.set_column_spacing(8)
                for item in items:
                    grid.add(self.placed_chip(item, mode, mon_name, screen))
                body_box.pack_start(grid, False, False, 0)
            else:
                body_box.pack_start(
                    self.label('No widgets placed on this display yet. Use Open editor or choose one below.', 'row-desc'),
                    False,
                    False,
                    0,
                )
            card.pack_start(body_box, False, False, 0)
            self.content.pack_start(card, False, False, 0)

    def widget_gallery_card(self, page_key, mode, specs, screens):
        card = self.blob()
        mon_names = list(screens.keys())
        controls = []
        if mon_names:
            combo = Gtk.ComboBoxText()
            combo.append('', 'Ask display')
            for m in mon_names:
                combo.append(m, m)
            saved_mon = self.selected_monitor.get(page_key)
            combo.set_active_id(saved_mon if saved_mon in mon_names else '')
            combo.connect('changed', lambda c: self.selected_monitor.__setitem__(page_key, c.get_active_id() or None))
            controls.append(combo)
        controls.append(
            self.button(
                'Open editor',
                lambda *_: self.open_editor(mode, monitor=self.selected_monitor.get(page_key)),
                'primary-btn',
            )
        )
        title = 'Add to lock screen' if mode == 'lock-edit' else 'Add to desktop'
        desc = (
            'Pick a widget or lock label to open the lock editor with it ready to place'
            if mode == 'lock-edit'
            else 'Pick a widget to open the desktop editor with it ready to position and save'
        )
        card.pack_start(self.setting_row(title, desc, 'widgets', controls), False, False, 0)
        card.pack_start(self.divider(), False, False, 0)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        body.set_margin_start(16)
        body.set_margin_end(16)
        body.set_margin_top(12)
        body.set_margin_bottom(16)
        card.pack_start(body, False, False, 0)

        categories = [('all', 'All'), ('info', 'System & Info'), ('shape', 'Shapes')]
        if mode == 'lock-edit':
            categories.insert(1, ('lock', 'Lock items'))
        active_cat = self.gallery_filter.get(page_key, 'all')
        pills = Gtk.Box(spacing=8)
        for cat_id, cat_label in categories:
            pill = self.button(
                cat_label,
                lambda _, cid=cat_id: (self.gallery_filter.__setitem__(page_key, cid), self.show_page(page_key)),
                'pill-btn',
            )
            if cat_id == active_cat:
                pill.get_style_context().add_class('active-pill')
            pills.pack_start(pill, False, False, 0)
        body.pack_start(pills, False, False, 0)

        flow = Gtk.FlowBox()
        flow.set_selection_mode(Gtk.SelectionMode.NONE)
        flow.set_homogeneous(True)
        flow.set_min_children_per_line(2)
        flow.set_max_children_per_line(3)
        flow.set_row_spacing(10)
        flow.set_column_spacing(10)
        body.pack_start(flow, False, False, 0)

        preview = self.preview_context()
        for kind, (label, bw, bh) in specs.items():
            if active_cat != 'all' and widget_category(kind) != active_cat:
                continue
            tile, tile_inner = self.card(pad=12, spacing=8, style='widget-tile')
            area = Gtk.DrawingArea()
            area.set_size_request(140, 94)

            def draw(_, cr, key=kind, w=bw, h=bh):
                aw, ah = _.get_allocated_width(), _.get_allocated_height()
                scale = min(aw / w, (ah - 4) / h)
                cr.translate((aw - w * scale) / 2, (ah - h * scale) / 2)
                cr.scale(scale, scale)
                painter = object.__new__(widget.Surface)
                painter.app = preview
                painter.lock = (mode == 'lock-edit')
                painter.draw_item(cr, w, h, {'kind': key, 'id': 'settings-preview'})
                return False

            area.connect('draw', draw)
            tile_inner.pack_start(area, False, False, 0)
            t_lbl = Gtk.Label(label=label, xalign=0)
            t_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            t_lbl.get_style_context().add_class('row-title')
            tile_inner.pack_start(t_lbl, False, False, 0)
            place_label = 'Place on lock' if mode == 'lock-edit' else 'Place widget'
            place_btn = self.button(
                place_label,
                lambda _, k=kind: self.open_editor(mode, kind=k, monitor=self.selected_monitor.get(page_key)),
            )
            tile_inner.pack_start(place_btn, False, False, 0)
            flow.add(tile)

        self.content.pack_start(card, False, False, 0)

    def page_widgets(self):
        self.heading(
            'Desktop widgets',
            'Arrange widgets per display, remove old ones, or place a new widget directly in the desktop editor.',
        )
        desktop_data = backend.desktop_widgets()
        screens = self.monitor_screens(desktop_data.keys())
        layouts_by_monitor = {name: desktop_data.get(name, []) for name in screens}
        self.monitor_layout_cards('edit', screens, layouts_by_monitor)
        self.widget_gallery_card('widgets', 'edit', widget.layouts.SPECS, screens)

    def page_dock(self):
        import dock_settings
        dock_settings.build_page(self)

    def page_quick_actions(self):
        self.heading(
            'Quick Actions',
            'Hover a screen edge or press Super + N to open notes, sketchpad, tasks and calculator.',
        )
        values = quick_actions.load_settings()

        def save_option(key, value, message='Quick Actions updated.'):
            try:
                quick_actions.update_settings(**{key: value})
                self.status.set_text(message)
            except OSError as error:
                self.status.set_text('Could not save: ' + str(error))

        card = self.titled_card('Edge trigger')
        card.pack_start(self.divider(), False, False, 0)
        enable_sw = self.switch(values['enabled'])
        enable_sw.get_accessible().set_name('Enable Quick Actions edge trigger')
        enable_sw.connect('notify::active', lambda w, _: save_option(
            'enabled', w.get_active(),
            'Quick Actions edge enabled.' if w.get_active() else 'Quick Actions edge disabled.',
        ))
        card.pack_start(self.setting_row(
            'Edge hover panel',
            'Show a thin hover trigger along the screen edge to reveal Notes, Draw, Tasks and Calc.',
            'quick_actions', (enable_sw,),
        ), False, False, 0)

        card.pack_start(self.divider(), False, False, 0)
        edge_combo = Gtk.ComboBoxText()
        edge_combo.append('right', 'Right edge')
        edge_combo.append('left', 'Left edge')
        edge_combo.set_active_id(values['edge'])
        edge_combo.connect('changed', lambda w: save_option('edge', w.get_active_id() or 'right'))
        card.pack_start(self.setting_row(
            'Screen edge',
            'Choose which side of each display holds the hover trigger and drawer.',
            None, (edge_combo,),
        ), False, False, 0)

        card.pack_start(self.divider(), False, False, 0)
        ind_sw = self.switch(values['show_edge_indicator'])
        ind_sw.connect('notify::active', lambda w, _: save_option('show_edge_indicator', w.get_active()))
        card.pack_start(self.setting_row(
            'Subtle edge pill',
            'Draw a faint accent pill on the edge at rest so the trigger stays easy to spot.',
            None, (ind_sw,),
        ), False, False, 0)

        card.pack_start(self.divider(), False, False, 0)
        fs_sw = self.switch(values['disable_fullscreen'])
        fs_sw.connect('notify::active', lambda w, _: save_option('disable_fullscreen', w.get_active()))
        card.pack_start(self.setting_row(
            'Disable in fullscreen',
            'Ignore edge hovers while a fullscreen app or game is active on that monitor.',
            None, (fs_sw,),
        ), False, False, 0)
        self.content.pack_start(card, False, False, 0)

        tuning = self.titled_card('Timing & size')
        tuning.pack_start(self.divider(), False, False, 0)
        delay_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 600, 20)
        delay_scale.set_size_request(190, -1)
        delay_scale.set_digits(0)
        delay_scale.set_value_pos(Gtk.PositionType.RIGHT)
        delay_scale.set_value(values['hover_delay_ms'])
        delay_scale.connect('format-value', lambda _, v: f'{v:.0f} ms')
        delay_scale.connect('value-changed', lambda w: save_option('hover_delay_ms', int(round(w.get_value()))))
        tuning.pack_start(self.setting_row(
            'Hover delay',
            'How long the pointer rests on the edge before opening the panel.',
            None, (delay_scale,),
        ), False, False, 0)

        tuning.pack_start(self.divider(), False, False, 0)
        width_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 320, 580, 10)
        width_scale.set_size_request(190, -1)
        width_scale.set_digits(0)
        width_scale.set_value_pos(Gtk.PositionType.RIGHT)
        width_scale.set_value(values['width'])
        width_scale.connect('format-value', lambda _, v: f'{v:.0f} px')
        width_scale.connect('value-changed', lambda w: save_option('width', int(round(w.get_value()))))
        tuning.pack_start(self.setting_row(
            'Panel width',
            'Logical width of the floating Quick Actions drawer.',
            None, (width_scale,),
        ), False, False, 0)
        self.content.pack_start(tuning, False, False, 0)

        actions_card, inner = self.card()
        inner.pack_start(self.label('Quick launch & storage', 'card-title'), False, False, 0)
        inner.pack_start(self.label(
            'Notes, sketches and tasks stay private in your local Let state directory.', 'row-desc'
        ), False, False, 0)
        row = Gtk.Box(spacing=8)
        row.pack_start(
            self.button('Open Quick Actions', lambda *_: self.launch(HERE / 'quick_actions.py', 'toggle'), 'primary-btn'),
            False, False, 0,
        )
        row.pack_start(
            self.button('Open Draw tab', lambda *_: self.launch(HERE / 'quick_actions.py', 'open', 'draw'), 'pill-btn'),
            False, False, 0,
        )
        inner.pack_start(row, False, False, 0)
        self.content.pack_start(actions_card, False, False, 0)


    def page_lockscreen(self):
        import lock_layout
        import time as _time
        self.heading(
            'Lock screen',
            'Choose lock/unlock transition animations and arrange widgets separately from the desktop.',
        )
        self.idle_lock_card()

        # Lock & unlock animation style picker
        anim_state = {
            'style': lock_layout.load_settings()['animation'],
            'playing': False,
            'start': 0.0,
            'tick_id': None,
        }
        anim_card = self.blob()
        anim_buttons = {}
        anim_desc_lbl = self.label('', 'row-desc')
        style_box = Gtk.Box(spacing=6)
        style_desc_map = {k: d for k, _, d in lock_layout.ANIMATION_STYLES}

        def _sync_anim_buttons():
            cur = anim_state['style']
            for key, btn in anim_buttons.items():
                ctx = btn.get_style_context()
                if key == cur:
                    ctx.add_class('display-chip-active')
                else:
                    ctx.remove_class('display-chip-active')
            anim_desc_lbl.set_text(style_desc_map.get(cur, ''))

        def _rebuild_lock_runtime():
            monitors, _ = self.read_monitors()
            scaled = {
                m['name']: (
                    max(1, int(m['width'] / m['scale'])),
                    max(1, int(m['height'] / m['scale'])),
                    float(m['scale']),
                )
                for m in monitors
            }
            if scaled:
                lock_layout.prepare(scaled, self.preview_context())

        preview_triggers = []

        def select_animation(_, key):
            if anim_state['style'] == key:
                if preview_triggers:
                    preview_triggers[0]()
                return
            anim_state['style'] = key
            _sync_anim_buttons()
            if preview_triggers:
                preview_triggers[0]()

            def task():
                lock_layout.save_settings({'animation': key})
                _rebuild_lock_runtime()

            label = next(title for k, title, _ in lock_layout.ANIMATION_STYLES if k == key)
            self.work(task, f'Lock animation set to {label}.')

        for key, title, _ in lock_layout.ANIMATION_STYLES:
            btn = Gtk.Button(label=title)
            btn.get_style_context().add_class('pill-btn')
            btn.connect('clicked', select_animation, key)
            style_box.pack_start(btn, False, False, 0)
            anim_buttons[key] = btn

        anim_card.pack_start(
            self.setting_row(
                'Lock & unlock animation',
                'Native Hyprlock OpenGL transition played when locking and unlocking.',
                'lockscreen',
                (style_box,),
            ),
            False,
            False,
            0,
        )
        desc_wrap = Gtk.Box()
        desc_wrap.set_margin_start(18)
        desc_wrap.set_margin_end(18)
        desc_wrap.set_margin_bottom(12)
        desc_wrap.pack_start(anim_desc_lbl, False, False, 0)
        anim_card.pack_start(desc_wrap, False, False, 0)
        _sync_anim_buttons()
        self.content.pack_start(anim_card, False, False, 0)

        screens = self.monitor_screens()
        layouts_by_monitor = {name: backend.lock_widgets(name, screen) for name, screen in screens.items()}

        preview_mon = next(iter(screens), None)
        if preview_mon:
            screen = screens[preview_mon]
            preview_items = layouts_by_monitor[preview_mon]
            preview_card, preview_inner = self.card(pad=14, spacing=12)
            preview_ctx = self.preview_context()
            path = wallpapers.STATE / 'current.png'
            if not path.exists():
                path = wallpapers.DEFAULT
            wp_pixbuf = None
            try:
                wp_pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), 1400, 900, True)
            except GLib.Error:
                pass

            stage = Gtk.DrawingArea()
            stage.set_size_request(-1, 220)

            def _stop_preview(*_):
                if anim_state['tick_id'] is not None:
                    try:
                        stage.remove_tick_callback(anim_state['tick_id'])
                    except Exception:
                        pass
                    anim_state['tick_id'] = None
                anim_state['playing'] = False

            def start_preview(*_):
                _stop_preview()
                anim_state['playing'] = True
                anim_state['start'] = _time.monotonic()

                def step(area, _clock):
                    if not area.get_mapped() or not anim_state['playing']:
                        anim_state['tick_id'] = None
                        anim_state['playing'] = False
                        return False
                    elapsed = _time.monotonic() - anim_state['start']
                    if elapsed >= 2.2:
                        anim_state['playing'] = False
                        anim_state['tick_id'] = None
                        area.queue_draw()
                        return False
                    area.queue_draw()
                    return True

                anim_state['tick_id'] = stage.add_tick_callback(step)
                stage.queue_draw()

            preview_triggers.append(start_preview)
            stage.connect('unmap', _stop_preview)
            stage.connect('destroy', _stop_preview)

            def _draw_wallpaper(cr, aw, ah, y_shift=0.0, z_scale=1.0, alpha=1.0):
                if wp_pixbuf:
                    factor = max(aw / wp_pixbuf.get_width(), ah / wp_pixbuf.get_height()) * z_scale
                    cr.save()
                    cr.translate(
                        (aw - wp_pixbuf.get_width() * factor) / 2,
                        (ah - wp_pixbuf.get_height() * factor) / 2 + y_shift,
                    )
                    cr.scale(factor, factor)
                    Gdk.cairo_set_source_pixbuf(cr, wp_pixbuf, 0, 0)
                    cr.paint_with_alpha(alpha)
                    cr.restore()
                else:
                    widget.color(cr, self.colors[1], alpha)
                    cr.paint()

            def _draw_mock_desktop(cr, aw, ah, z_scale=1.0):
                cr.save()
                cr.translate(aw * (1 - z_scale) / 2, ah * (1 - z_scale) / 2)
                cr.scale(z_scale, z_scale)
                widget.color(cr, self.colors[1])
                cr.paint()
                # Stylized Waybar + tiled windows representing the unlocked desktop
                widget.rounded(cr, 12, 8, aw - 24, 14, 7)
                widget.color(cr, self.colors[2], 0.95)
                cr.fill()
                widget.rounded(cr, 16, 30, aw * 0.56 - 20, ah - 42, 10)
                widget.color(cr, self.colors[2], 0.72)
                cr.fill_preserve()
                widget.color(cr, self.colors[3], 0.35)
                cr.set_line_width(1.2)
                cr.stroke()
                widget.rounded(cr, aw * 0.56 + 6, 30, aw * 0.44 - 22, (ah - 48) * 0.55, 10)
                widget.color(cr, self.colors[2], 0.60)
                cr.fill()
                widget.rounded(cr, aw * 0.56 + 6, 36 + (ah - 48) * 0.55, aw * 0.44 - 22, (ah - 48) * 0.45, 10)
                widget.color(cr, self.colors[2], 0.50)
                cr.fill()
                cr.restore()

            def _draw_widgets(cr, aw, ah, w_alpha=1.0, w_scale=1.0, w_dy=0.0):
                if w_alpha <= 0.01:
                    return
                sw, sh = screen
                scale = min(aw / sw, ah / sh)
                ox, oy = (aw - sw * scale) / 2, (ah - sh * scale) / 2
                painter = object.__new__(widget.Surface)
                painter.app = preview_ctx
                painter.lock = True
                cr.save()
                cr.push_group()
                cr.translate(aw * (1 - w_scale) / 2, ah * (1 - w_scale) / 2 + w_dy)
                cr.scale(w_scale, w_scale)
                for item in sorted(
                    preview_items,
                    key=lambda i: 2 if i['kind'] == 'password' else int(i['kind'] in widget.layouts.LOCK_SPECS),
                ):
                    _, bw, bh = widget.layouts.ALL_SPECS[item['kind']]
                    ix = ox + item['x'] * sw * scale
                    iy = oy + item['y'] * sh * scale
                    iw = item['w'] * sw * scale
                    ih = item['h'] * sh * scale
                    cr.save()
                    cr.translate(ix, iy)
                    cr.scale(iw / bw, ih / bh)
                    painter.draw_item(cr, bw, bh, item)
                    cr.restore()
                cr.pop_group_to_source()
                cr.paint_with_alpha(w_alpha)
                cr.restore()

            def draw_lock_preview(area, cr):
                aw, ah = area.get_allocated_width(), area.get_allocated_height()
                widget.rounded(cr, 0, 0, aw, ah, 16)
                cr.clip()

                if not anim_state['playing']:
                    _draw_wallpaper(cr, aw, ah)
                    cr.set_source_rgba(0, 0, 0, 0.25)
                    cr.paint()
                    _draw_widgets(cr, aw, ah)
                    return False

                # 0.0..0.95s Lock, 0.95..1.30s Hold locked, 1.30..2.20s Unlock
                elapsed = _time.monotonic() - anim_state['start']
                if elapsed < 0.95:
                    unlocking = False
                    p = max(0.0, min(1.0, elapsed / 0.95))
                elif elapsed < 1.30:
                    unlocking = False
                    p = 1.0
                else:
                    unlocking = True
                    p = max(0.0, min(1.0, 1.0 - (elapsed - 1.30) / 0.90))

                style = anim_state['style']
                accent = self.colors[3]

                if style == 'gates':
                    if not unlocking:
                        raw = min(1.0, p / 0.72)
                        gate = 1.0 - (1.0 - raw) ** 3
                    else:
                        raw = min(1.0, p / 0.84)
                        gate = raw * raw * (3.0 - 2.0 * raw)
                    gate_h = round(ah * 0.5 * gate)
                    if gate < 0.999:
                        _draw_mock_desktop(cr, aw, ah, 1.0 + 0.045 * gate)
                        cr.set_source_rgba(0.02, 0.02, 0.03, 0.42 * gate)
                        cr.paint()
                    if gate_h > 0:
                        shift = ah * 0.5 - gate_h
                        for clip_y, dy in ((0, -shift), (ah - gate_h, shift)):
                            cr.save()
                            cr.rectangle(0, clip_y, aw, gate_h)
                            cr.clip()
                            _draw_wallpaper(cr, aw, ah, y_shift=dy, z_scale=1.0 + 0.022 * (1.0 - gate))
                            cr.set_source_rgba(0, 0, 0, 0.25)
                            cr.paint()
                            cr.restore()
                    if 0.006 < gate < 0.996:
                        ea = 0.85 * min(1.0, gate / 0.12) * min(1.0, (1.0 - gate) / 0.07)
                        widget.color(cr, accent, ea)
                        cr.rectangle(0, max(0, gate_h - 2), aw, 2)
                        cr.rectangle(0, ah - gate_h, aw, 2)
                        cr.fill()
                    if not unlocking and 0.62 < p < 0.95:
                        t = (p - 0.62) / 0.33
                        span = aw * (1.0 - t * 0.72)
                        widget.color(cr, accent, math.sin(t * math.pi) * 0.85)
                        widget.rounded(cr, (aw - span) / 2, ah / 2 - 1.5, span, 3, 1.5)
                        cr.fill()
                    elif unlocking and 0.76 < p < 0.98:
                        t = 1.0 - (p - 0.76) / 0.22
                        eased = 1.0 - (1.0 - t) ** 3
                        span = aw * eased
                        widget.color(cr, accent, 0.35 + 0.60 * eased)
                        widget.rounded(cr, (aw - span) / 2, ah / 2 - 1.5, span, 3, 1.5)
                        cr.fill()
                    if not unlocking:
                        wp = max(0.0, min(1.0, (p - 0.48) / 0.52))
                        e = 1.0 - (1.0 - wp) ** 3
                        _draw_widgets(cr, aw, ah, e, 0.90 + 0.10 * e, 16.0 * (1.0 - e))
                    else:
                        wp = max(0.0, min(1.0, (p - 0.64) / 0.36))
                        e = wp * wp
                        _draw_widgets(cr, aw, ah, e, 1.0 + 0.055 * (1.0 - e), -10.0 * (1.0 - e))
                elif style == 'lock':
                    # True Caelestia LockSurface.qml preview: rotating squircle with padlock
                    # morphing into fullscreen (and collapsing back into the spinning squircle on unlock).
                    card_size = min(aw, ah) * 0.42
                    card_rad = card_size * 0.25
                    if not unlocking:
                        if p < 0.36:
                            t1 = max(0.0, min(1.0, p / 0.36))
                            e1 = 1.0 - (1.0 - t1) ** 3
                            cw = ch = card_size * e1
                            rad = card_rad * e1
                            rot = (1.0 - e1) * math.pi
                            wall_mix = 0.0
                            dim = 0.22 * e1
                            icon_scale = e1
                            icon_alpha = min(1.0, t1 * 2.4)
                        else:
                            t2 = max(0.0, min(1.0, (p - 0.36) / 0.56))
                            e2 = 1.0 - (1.0 - t2) ** 3
                            cw = card_size + (aw - card_size) * e2
                            ch = card_size + (ah - card_size) * e2
                            rad = card_rad * (1.0 - e2)
                            rot = 0.0
                            wall_mix = min(1.0, t2 * 1.35)
                            dim = 0.22 + 0.22 * e2
                            it = max(0.0, min(1.0, (p - 0.36) / 0.32))
                            icon_scale = 1.0 - 0.28 * (it * it)
                            icon_alpha = 1.0 - it * it
                        open_lock = False
                        wp = max(0.0, min(1.0, (p - 0.42) / 0.56))
                        we = 1.0 - (1.0 - wp) ** 3
                        w_alpha = max(0.0, min(1.0, (p - 0.46) / 0.44))
                        w_scale = 0.35 + 0.65 * we
                    else:
                        if p > 0.42:
                            t2 = max(0.0, min(1.0, (p - 0.42) / 0.58))
                            e2 = t2 * t2 * (3.0 - 2.0 * t2)
                            cw = card_size + (aw - card_size) * e2
                            ch = card_size + (ah - card_size) * e2
                            rad = card_rad * (1.0 - e2)
                            rot = 0.0
                            wall_mix = min(1.0, e2 * 1.25)
                            dim = 0.22 + 0.22 * e2
                            it = max(0.0, min(1.0, (0.88 - p) / 0.42))
                            ie = 1.0 - (1.0 - it) ** 3
                            icon_scale = 0.72 + 0.28 * ie
                            icon_alpha = ie
                        else:
                            t1 = max(0.0, min(1.0, p / 0.42))
                            e1 = t1 * t1 * (3.0 - 2.0 * t1)
                            cw = ch = card_size * e1
                            rad = card_rad * e1
                            rot = -(1.0 - e1) * math.pi
                            wall_mix = 0.0
                            dim = 0.22 * e1
                            icon_scale = e1
                            icon_alpha = min(1.0, t1 * 2.2)
                        open_lock = True
                        wp = max(0.0, min(1.0, (p - 0.56) / 0.44))
                        we = wp * wp
                        w_alpha = we
                        w_scale = 0.35 + 0.65 * we

                    _draw_mock_desktop(cr, aw, ah)
                    cr.set_source_rgba(0.02, 0.02, 0.03, dim)
                    cr.paint()

                    if cw > 1.0 and ch > 1.0:
                        cr.save()
                        cr.translate(aw / 2, ah / 2)
                        cr.rotate(rot)
                        widget.rounded(cr, -cw / 2, -ch / 2, cw, ch, rad)
                        cr.set_source_rgba(0.09, 0.09, 0.11, 0.97)
                        cr.fill_preserve()
                        if rad > 1.0:
                            widget.color(cr, accent, 0.35 * min(1.0, rad / max(1.0, card_rad)))
                            cr.set_line_width(1.6)
                            cr.stroke_preserve()
                        cr.clip()
                        if wall_mix > 0.01:
                            cr.save()
                            cr.rotate(-rot)
                            cr.translate(-aw / 2, -ah / 2)
                            _draw_wallpaper(cr, aw, ah, alpha=wall_mix)
                            cr.set_source_rgba(0, 0, 0, 0.25 * wall_mix)
                            cr.paint()
                            cr.restore()
                        cr.restore()

                    _draw_widgets(cr, aw, ah, w_alpha, w_scale)

                    if icon_alpha > 0.01 and icon_scale > 0.01:
                        base = card_size * icon_scale
                        cr.save()
                        cr.translate(aw / 2, ah / 2)
                        cr.rotate(rot)
                        sh_w, sh_h = base * 0.31, base * 0.34
                        sh_th = base * 0.062
                        lift = base * 0.075 if open_lock else 0.0
                        sh_y = -base * 0.26 - lift
                        widget.rounded(cr, -sh_w / 2, sh_y, sh_w, sh_h, sh_w / 2)
                        widget.color(cr, accent, icon_alpha)
                        cr.fill()
                        widget.rounded(cr, -sh_w / 2 + sh_th, sh_y + sh_th, sh_w - 2 * sh_th, sh_h - sh_th, (sh_w - 2 * sh_th) / 2)
                        cr.set_source_rgba(0.09, 0.09, 0.11, icon_alpha)
                        cr.fill()
                        if open_lock:
                            cr.rectangle(sh_w / 2 - sh_th - 1, -base * 0.04 - lift * 0.5, sh_th + 2, base * 0.10)
                            cr.fill()
                        bw_, bh_ = base * 0.46, base * 0.34
                        by_ = -base * 0.05
                        widget.rounded(cr, -bw_ / 2, by_, bw_, bh_, base * 0.075)
                        widget.color(cr, accent, icon_alpha)
                        cr.fill()
                        hr = base * 0.048
                        hy = by_ + bh_ * 0.44
                        cr.set_source_rgba(0.09, 0.09, 0.11, icon_alpha)
                        cr.arc(0, hy, hr, 0, math.tau)
                        cr.fill()
                        widget.rounded(cr, -hr * 0.42, hy, hr * 0.85, base * 0.095, hr * 0.4)
                        cr.fill()
                        cr.restore()
                else:
                    eased = p * p * (3.0 - 2.0 * p)
                    _draw_mock_desktop(cr, aw, ah)
                    _draw_wallpaper(cr, aw, ah, alpha=eased)
                    cr.set_source_rgba(0, 0, 0, 0.25 * eased)
                    cr.paint()
                    _draw_widgets(cr, aw, ah, eased, 0.97 + 0.03 * eased)
                return False

            stage.connect('draw', draw_lock_preview)
            preview_inner.pack_start(stage, False, False, 0)

            footer = Gtk.Box(spacing=10)
            lbl = self.label(f'Live preview · {preview_mon} ({screen[0]} × {screen[1]})', 'row-desc')
            lbl.set_valign(Gtk.Align.CENTER)
            footer.pack_start(lbl, True, True, 0)
            preview_btn = self.button('Preview animation', start_preview, 'pill-btn')
            edit_btn = self.button(
                'Edit lock screen', lambda *_: self.open_editor('lock-edit', monitor=preview_mon), 'primary-btn'
            )
            footer.pack_end(edit_btn, False, False, 0)
            footer.pack_end(preview_btn, False, False, 0)
            preview_inner.pack_start(footer, False, False, 0)
            self.content.pack_start(preview_card, False, False, 0)

        self.monitor_layout_cards('lock-edit', screens, layouts_by_monitor)
        lock_gallery_specs = {k: v for k, v in widget.layouts.ALL_SPECS.items() if k != 'password'}
        self.widget_gallery_card('lockscreen', 'lock-edit', lock_gallery_specs, screens)

    def page_github(self):
        self.heading('GitHub', 'Your contribution activity.')
        self.integration_settings('GitHub')

    def page_server(self):
        self.heading('Server', 'Connection and metrics agent.')
        self.integration_settings('Server')

    def page_weather(self):
        self.heading('Weather', 'Location shared by your weather widgets.')
        self.integration_settings('Weather')

    def page_translator(self):
        waybar = HERE.parents[1] / 'waybar'
        if str(waybar) not in sys.path:
            sys.path.insert(0, str(waybar))
        import translator
        self.heading(
            'Translator',
            'Super+X opens the translator popup. Text is sent to the selected online service.',
        )
        try:
            prefs = translator.load_preferences()
        except Exception:
            prefs = {}
        provider = prefs.get('provider') if prefs.get('provider') in ('google', 'deepseek') else 'google'
        auto_translate = bool(prefs.get('auto_translate', True))
        service_card = self.titled_card('Translation service')
        service_card.pack_start(self.divider(), False, False, 0)
        provider_combo = Gtk.ComboBoxText()
        provider_combo.append('google', 'Google Translate · free')
        provider_combo.append('deepseek', 'DeepSeek · API key')
        provider_combo.set_active_id(provider)
        provider_combo.get_accessible().set_name('Translation service')
        auto_switch = self.switch(auto_translate)
        auto_switch.get_accessible().set_name('Auto-translate')
        service_card.pack_start(
            self.setting_row(
                'Service',
                'Google Translate needs no key and uses an unofficial endpoint. '
                'DeepSeek uses your own API key.',
                'translator',
                (provider_combo,),
            ),
            False, False, 0,
        )
        service_card.pack_start(self.divider(), False, False, 0)
        service_card.pack_start(
            self.setting_row(
                'Auto-translate',
                'Translate after a short pause while typing. Ctrl + Enter always translates.',
                None,
                (auto_switch,),
            ),
            False, False, 0,
        )
        self.content.pack_start(service_card, False, False, 0)

        self.deepseek_key_card(translator, provider_combo, auto_switch)

        info_card = self.titled_card('Shortcut, privacy & billing')
        info_card.pack_start(self.divider(), False, False, 0)
        info_card.pack_start(
            self.setting_row(
                'Open translator',
                'Super+X opens the centred translator popup. Choose languages there and press '
                'Ctrl + Enter to translate.',
                'keybinds',
            ),
            False, False, 0,
        )
        info_card.pack_start(self.divider(), False, False, 0)
        info_card.pack_start(
            self.setting_row(
                'Text sent online',
                'Text you translate is sent to the selected online service: Google Translate or '
                'DeepSeek. Let keeps no translation history.',
                'server',
            ),
            False, False, 0,
        )
        info_card.pack_start(self.divider(), False, False, 0)
        info_card.pack_start(
            self.setting_row(
                'Possible charges',
                'DeepSeek requests use your own key and may be billed according to your DeepSeek '
                'account and current pricing. Free Google Translate is an unofficial endpoint and '
                'may rate-limit or stop working.',
                'about',
            ),
            False, False, 0,
        )
        self.content.pack_start(info_card, False, False, 0)

    def page_ai(self):
        waybar = HERE.parents[1] / 'waybar'
        if str(waybar) not in sys.path:
            sys.path.insert(0, str(waybar))
        import translator
        self.heading('AI Chat', 'Super+Z opens DeepSeek Flash on the left side of the screen.')
        self.deepseek_key_card(translator)
        info = self.titled_card('Using AI Chat')
        for title, detail, icon in (
            ('Messages and images', 'Paste a screenshot with Ctrl+V or attach an image file. '
             'Enter sends a message. Shift+Enter starts a new line.', 'ai'),
            ('Privacy and billing', 'Sending shares your message, images and recent conversation with '
             'DeepSeek. API usage may be billed. Messages and sent images are saved locally '
             'until you press Clear in the chat.', 'server'),
        ):
            info.pack_start(self.divider(), False, False, 0)
            info.pack_start(self.setting_row(title, detail, icon), False, False, 0)
        self.content.pack_start(info, False, False, 0)

    def deepseek_key_card(self, translator, provider_combo=None, auto_switch=None):
        has_key = translator.has_api_key()
        key_card = self.titled_card('DeepSeek API key')
        key_card.pack_start(self.divider(), False, False, 0)
        if has_key:
            status_text = ('Saved in translator.token with owner-only permissions. '
                           'The saved key is never displayed.')
        else:
            status_text = 'No API key saved. Required for AI Chat and DeepSeek translation.'
        key_card.pack_start(self.setting_row('Key status', status_text, None), False, False, 0)
        key_card.pack_start(self.divider(), False, False, 0)
        key_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        key_box.set_margin_start(16)
        key_box.set_margin_end(16)
        key_box.set_margin_top(8)
        key_box.set_margin_bottom(8)
        key_box.pack_start(self.label('New API key', 'row-title'), False, False, 0)
        key_box.pack_start(
            self.label(
                'Shared by AI Chat and Translator. Leave blank to keep the saved key. Never shown, '
                'logged or passed on the command line.',
                'row-desc',
            ),
            False, False, 0,
        )
        key_entry = Gtk.Entry()
        key_entry.set_visibility(False)
        key_entry.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        key_entry.set_placeholder_text('Paste a new DeepSeek API key')
        key_entry.get_accessible().set_name('New DeepSeek API key')
        key_entry.set_text('')
        key_box.pack_start(key_entry, False, False, 0)
        key_card.pack_start(key_box, False, False, 0)

        def save(*_):
            if self.busy:
                return
            selected = provider_combo.get_active_id() if provider_combo else 'deepseek'
            auto = bool(auto_switch.get_active()) if auto_switch else None
            new_key = key_entry.get_text().strip()
            key_entry.set_text('')

            def task():
                if selected == 'deepseek' and not new_key and not has_key:
                    raise translator.TranslationError(
                        'Add a DeepSeek API key before selecting DeepSeek.'
                    )
                if new_key:
                    translator.save_api_key(new_key)
                if auto is not None:
                    translator.save_preferences(provider=selected, auto_translate=auto)

            self.work(task, 'Translator settings saved.' if provider_combo else 'DeepSeek key saved.')

        def delete_key(*_):
            if self.busy:
                return

            def task():
                translator.delete_api_key()
                if translator.load_preferences().get('provider') == 'deepseek':
                    translator.save_preferences(provider='google')

            self.work(task, 'DeepSeek API key deleted.')

        actions = Gtk.Box(spacing=8)
        actions.set_margin_start(16)
        actions.set_margin_end(16)
        actions.set_margin_bottom(14)
        actions.set_margin_top(4)
        title = 'Save translator settings' if provider_combo else 'Save API key'
        actions.pack_start(self.button(title, save, 'primary-btn'), False, False, 0)
        delete_button = self.button('Delete saved key', delete_key, 'pill-btn')
        delete_button.set_tooltip_text('Remove the key for both AI Chat and Translator')
        delete_button.set_sensitive(has_key)
        actions.pack_start(delete_button, False, False, 0)
        key_card.pack_start(actions, False, False, 0)
        self.content.pack_start(key_card, False, False, 0)

    def integration_settings(self, section):
        import service_previews as previews
        groups = [
            ('GitHub', 'github.json', [
                ('username', 'Username', '', 'Public GitHub handle (no token required)', 'octocat'),
            ]),
            ('Server', 'ssh.json', [
                ('host', 'Host', '', 'Hostname or IP for SSH and Open SSH button', 'server.example.org'),
                ('user', 'SSH user', '', 'Optional login user for Open SSH (leave blank for local user or SSH config)', 'root'),
                ('port', 'Port', 22, 'SSH port (1–65535)', '22'),
                ('agent_url', 'Agent URL', '', 'Optional Let server agent endpoint for live metrics & Docker', 'http://192.168.1.10:8787'),
                ('token', 'Agent token', '', 'Bearer token matching AGENT_TOKEN on the server', '••••••••••••'),
            ]),
            ('Weather', 'weather.json', [
                ('city', 'City', '', 'Display name shown in Waybar and desktop widgets', 'Moscow'),
                ('latitude', 'Latitude', 0.0, 'Decimal degrees (-90 to 90)', '55.7558'),
                ('longitude', 'Longitude', 0.0, 'Decimal degrees (-180 to 180)', '37.6173'),
            ]),
        ]
        for title, filename, fields in groups:
            if title != section:
                continue
            path = backend.CONFIG / 'waybar' / filename
            try:
                data = json.loads(path.read_text())
            except FileNotFoundError:
                data = {}
            card, inner = self.card(pad=18, spacing=14)
            split = Gtk.Box(spacing=20)
            inner.pack_start(split, True, True, 0)

            form = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            split.pack_start(form, True, True, 0)

            initial_preview = {key: data.get(key, default) for key, _, default, _, _ in fields}
            if title == 'Server':
                initial_preview['has_token_file'] = bool(data.get('token_file'))
                stage = previews.ServerRackPreview(lambda: self.colors, self.animations_enabled, initial_preview)
            elif title == 'Weather':
                stage = previews.WeatherAtlasPreview(lambda: self.colors, self.animations_enabled, initial_preview)
            else:
                stage = previews.GitHubMatrixPreview(lambda: self.colors, self.animations_enabled, initial_preview)
            stage.set_valign(Gtk.Align.CENTER)
            split.pack_end(stage, False, False, 0)

            form.pack_start(self.label(title + ' configuration', 'card-title'), False, False, 0)
            entries = {}
            for key, label, default, desc, placeholder in fields:
                field_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                field_box.pack_start(self.label(label, 'row-title'), False, False, 0)
                field_box.pack_start(self.label(desc, 'row-desc'), False, False, 0)
                entry = Gtk.Entry()
                entry.set_placeholder_text(placeholder)
                raw_val = data.get(key, default)
                entry.set_text('' if (raw_val == '' or (key == 'token' and not raw_val)) else str(raw_val))
                if key == 'token':
                    entry.set_visibility(False)
                entry.connect('changed', lambda e, k=key, st=stage: st.update_state(**{k: e.get_text()}))
                field_box.pack_start(entry, False, False, 0)
                form.pack_start(field_box, False, False, 0)
                entries[key] = (entry, default)

            def save(_, p=path, original=data, controls=entries, name=title):
                values = {key: entry.get_text().strip() for key, (entry, _) in controls.items()}
                def task():
                    updated = dict(original)
                    for key, value in values.items():
                        default = controls[key][1]
                        updated[key] = type(default)(value) if isinstance(default, (int, float)) else value
                    if name == 'Weather' and not (-90 <= updated['latitude'] <= 90 and -180 <= updated['longitude'] <= 180):
                        raise ValueError('Coordinates are out of range')
                    if name == 'Server':
                        if not 1 <= updated['port'] <= 65535:
                            raise ValueError('Port must be 1–65535')
                        if updated.get('user') and not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*', updated['user']):
                            raise ValueError('SSH user may only contain letters, digits, ., _, and -')
                        if values.get('token'):
                            updated.pop('token_file', None)
                    backend.atomic(p, (json.dumps(updated, indent=2) + '\n').encode())
                self.work(task, name + ' saved. Panel visibility is configured in Waybar.')

            footer = Gtk.Box(spacing=10)
            footer.set_margin_top(6)
            footer.pack_start(self.button('Save ' + title, save, 'primary-btn'), False, False, 0)
            form.pack_start(footer, False, False, 0)
            self.content.pack_start(card, False, False, 0)

    def page_dev(self):
        import workspace_session as session
        self.heading('Dev session', '1–10 use the current space. Higher numbers target a fixed workspace in its own space.')
        path = backend.CONFIG / 'waybar/session.json'
        try:
            rows = json.loads(path.read_text())['apps']
        except FileNotFoundError:
            rows = [{'name': app.name, 'workspace': app.workspace} for app in session.APPS]
        card, inner = self.card()
        controls = []
        listing = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        inner.pack_start(listing, False, False, 0)

        def add_row(row):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            name = Gtk.Entry(text=row.get('name', ''))
            name.set_placeholder_text('Application name')
            workspace = Gtk.SpinButton.new_with_range(1, 99, 1)
            workspace.set_value(row.get('workspace', 1))
            command = Gtk.Entry(text=row.get('command', ''))
            command.set_placeholder_text('Command, e.g. code --new-window')
            classes = Gtk.Entry(text=', '.join(row.get('classes', [])))
            classes.set_placeholder_text('Window class, e.g. Code')
            custom = 'command' in row
            item = (name, workspace, command, classes, custom)
            controls.append(item)
            def remove(*_):
                controls.remove(item)
                box.destroy()
            top = Gtk.Box(spacing=10)
            top.pack_start(name, True, True, 0)
            top.pack_start(Gtk.Label(label='Workspace'), False, False, 0)
            top.pack_start(workspace, False, False, 0)
            top.pack_start(self.button('Remove', remove), False, False, 0)
            box.pack_start(top, False, False, 0)
            if custom:
                box.pack_start(command, False, False, 0)
                box.pack_start(classes, False, False, 0)
            else:
                name.set_editable(False)
            listing.pack_start(box, False, False, 0)
            box.show_all()

        for row in rows:
            add_row(row)
        actions = Gtk.Box(spacing=10)
        picker = Gtk.ComboBoxText()
        apps = sorted([app for app in Gio.AppInfo.get_all() if app.should_show()], key=lambda app: app.get_display_name().casefold())
        for i, app in enumerate(apps):
            picker.append(str(i), app.get_display_name())
        if apps:
            picker.set_active(0)
        def add_installed(*_):
            if picker.get_active_id() is None:
                return
            app = apps[int(picker.get_active_id())]
            # Expand desktop placeholders without interpreting shell syntax.
            argv = []
            for token in shlex.split(app.get_commandline() or app.get_executable() or ''):
                if token == '%c': argv.append(app.get_display_name())
                elif token == '%k' and hasattr(app, 'get_filename'): argv.append(app.get_filename())
                elif token == '%i':
                    if app.get_icon(): argv.extend(['--icon', app.get_icon().to_string()])
                elif token not in ('%f', '%F', '%u', '%U', '%d', '%D', '%n', '%N', '%v', '%m'):
                    argv.append(token.replace('%%', '%'))
            window_class = app.get_startup_wm_class() if hasattr(app, 'get_startup_wm_class') else None
            window_class = window_class or (app.get_id() or '').removesuffix('.desktop')
            add_row({'name': app.get_display_name(), 'workspace': 1,
                     'command': shlex.join(argv), 'classes': [window_class] if window_class else []})
        actions.pack_start(picker, True, True, 0)
        actions.pack_start(self.button('Add installed', add_installed), False, False, 0)
        actions.pack_start(self.button('Custom app', lambda *_: add_row({'command': ''})), False, False, 0)
        inner.pack_start(actions, False, False, 0)
        inner.pack_start(self.label('Window class identifies existing windows. Check it with hyprctl clients. Commands accept quoted arguments.', 'row-desc'), False, False, 0)
        def save_session(*_):
            data = {'apps': []}
            for name, ws, command, classes, custom in controls:
                row = {'name': name.get_text().strip(), 'workspace': ws.get_value_as_int()}
                if custom:
                    row.update(command=command.get_text().strip(), classes=[c.strip() for c in classes.get_text().split(',') if c.strip()])
                data['apps'].append(row)
            def save():
                session.parse_apps(data)
                backend.atomic(path, (json.dumps(data, indent=2) + '\n').encode())
            self.work(save, 'Dev session saved')
        inner.pack_start(self.button('Save Dev session', save_session, 'primary-btn'), False, False, 0)
        self.content.pack_start(card, False, False, 0)

    def page_waybar(self):
        import panel_editor
        self.heading('Waybar', 'Drag the bar to a screen edge. Drag modules to arrange them or move them to Hidden, then save.')
        panel_editor.build(self)
        inner = self.blob()
        overview = self.button('Open', lambda *_: self.launch(backend.CONFIG / 'waybar/popups.py', 'workspaces'), 'pill-btn')
        inner.pack_start(self.setting_row('Workspace overview', 'Super+Tab · Switch spaces with Super+Ctrl+1…0',
                                          'widgets', (overview,)), False, False, 0)
        inner.pack_start(self.divider(), False, False, 0)
        mode = Gtk.ComboBoxText()
        for key, title in [('numbers', 'Numbers'), ('icons', 'Application icons'), ('mixed', 'Number + icons')]:
            mode.append(key, title)
        mode.set_active_id(backend.workspace_mode())

        def change_mode(control):
            value = control.get_active_id()

            def revert(_):
                with control.handler_block(mode_handler):
                    control.set_active_id(backend.workspace_mode())

            # Refreshing the page for a style change would discard the layout draft.
            self.work(lambda: backend.set_workspace_mode(value), 'Workspace style saved',
                      done=lambda _: None, failed=revert)

        mode_handler = mode.connect('changed', change_mode)
        inner.pack_start(self.setting_row('Workspace style', 'Show numbers, app icons or both.', 'widgets', (mode,)), False, False, 0)
        self.content.pack_start(inner, False, False, 0)

    def finish_keybind(self):
        self.show_page('mouse' if self.page == 'mouse' else 'keybinds')

    @staticmethod
    def let_tools():
        # UI presets only. Store the same ordinary commands as hand-written binds.
        root = '${XDG_CONFIG_HOME:-$HOME/.config}'
        def launch(script, args=''):
            return f'python3 "{root}/{script}.py" {args}'.rstrip()

        tools = {
            'Let Settings': launch('hypr/material/settings'),
            'Let Application Search': launch('hypr/material/launcher'),
            'Let Clipboard': f'bash "{root}/hypr/clipboard.sh" menu',
            'Let Wallpapers': launch('hypr/material/wallpaper_picker'),
            'Let Screenshot Studio': launch('hypr/material/screenshot_studio'),
            'Let Clips': launch('hypr/clips'),
            'Let Clips · Record display': launch('hypr/record', 'full'),
            'Let Clips · Record region': launch('hypr/record', 'region'),
            'Let Development Session': launch('waybar/workspace_session'),
            'Let Key Stats': launch('waybar/key_stats'),
            'Let Wi-Fi': launch('waybar/connections', 'wifi'),
            'Let Bluetooth': launch('waybar/connections', 'bluetooth'),
            'Let Lock': f'pidof hyprlock || bash "{root}/hypr/material/lock.sh"',
        }
        for title, panel in [('Workspaces', 'workspaces'), ('Palettes', 'themes'), ('App Activity', 'activity'), ('GitHub', 'github'),
                             ('Clock & Focus', 'clock'), ('Calendar', 'calendar'), ('Weather', 'weather'),
                             ('Notifications', 'notifications'), ('Media', 'media'), ('Vibe', 'vibe'),
                             ('Volume', 'volume'), ('Microphone', 'microphone'),
                             ('Brightness', 'brightness'), ('Battery', 'battery'), ('System panel', 'power'),
                             ('CPU', 'cpu'), ('Memory', 'memory'), ('Server', 'ssh'), ('VPN', 'vpn')]:
            tools['Let ' + title] = launch('waybar/popups', panel)
        return tools

    def keybind_fields(self, draft=None, keyboard=None, buttons=None):
        draft = draft or {}
        action = draft.get('action') or ''
        fields = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)

        modifiers = Gtk.Box(spacing=8)
        modifiers.pack_start(self.label('Modifiers', 'row-title'), False, False, 0)
        toggles = {}
        active_mods = set(draft['mods']) if 'mods' in draft else {'SUPER'}
        for name in keybinds.MODS:
            toggle = Gtk.ToggleButton(label=name)
            toggle.get_style_context().add_class('pill-btn')
            toggle.set_active(name in active_mods)
            toggles[name] = toggle
            modifiers.pack_start(toggle, False, False, 0)
        modifiers.pack_start(Gtk.Box(), True, True, 0)
        modifiers.pack_start(self.label('Key', 'row-title'), False, False, 0)
        if buttons:
            key_entry = Gtk.ComboBoxText()
            for key, title in buttons.items():
                key_entry.append(key, title)
            key_entry.set_active_id(draft['key'])
        else:
            key_entry = Gtk.Entry()
            key_entry.set_width_chars(8)
            key_entry.set_max_length(24)
            key_entry.set_placeholder_text('G')
            key_entry.set_text(draft.get('key') or '')
        modifiers.pack_start(key_entry, False, False, 0)
        fields.pack_start(modifiers, False, False, 0)
        if keyboard is not None:
            keyboard.bind(toggles, key_entry)

        command_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        if action:
            command_box.pack_start(self.label('Stock action', 'row-desc'), False, False, 0)
            command_box.pack_start(
                self.label(draft.get('description') or 'Kept from the stock configuration', 'row-title'),
                False,
                False,
                0,
            )
            command_entry = None
        else:
            tools = self.let_tools()
            picker = Gtk.ComboBoxText()
            picker.append('custom', 'Custom command or application')
            selected = 'custom'
            for name, command in tools.items():
                picker.append(name, name)
                if command == draft.get('command'):
                    selected = name
            command_box.pack_start(picker, False, False, 0)
            command_entry = Gtk.Entry()
            command_entry.set_placeholder_text('kitty  ·  zen-browser  ·  wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%+')
            command_entry.set_text((draft.get('command') or '') if selected == 'custom' else '')
            command_entry.set_no_show_all(True)
            picker.connect('changed', lambda box: command_entry.set_visible(box.get_active_id() == 'custom'))
            picker.set_active_id(selected)
            command_box.pack_start(command_entry, False, False, 0)
        fields.pack_start(command_box, False, False, 0)

        options = Gtk.Box(spacing=12)
        label_entry = Gtk.Entry()
        label_entry.set_placeholder_text('Label (optional)')
        label = draft.get('description') or ''
        if not action and selected != 'custom' and label in (selected, draft.get('command')):
            label = ''
        label_entry.set_text(label)
        repeat = Gtk.CheckButton(label='Repeat while held')
        repeat.set_active(bool(draft.get('repeat')))
        options.pack_start(label_entry, True, True, 0)
        options.pack_start(repeat, False, False, 0)
        fields.pack_start(options, False, False, 0)
        fields.pack_start(
            self.label(
                'The stock action is preserved; change the key, label or repeat flag.'
                if action else
                'Mouse shortcuts apply to all mice. Only the side buttons can be used without modifiers.'
                if buttons else
                'Modifiers plus an XKB key name (G, Left, F5). Media keys such as XF86AudioMute work without a modifier.',
                'row-desc',
            ),
            False,
            False,
            0,
        )

        def read():
            preset = None if action else picker.get_active_id()
            return {
                'mods': [name for name, toggle in toggles.items() if toggle.get_active()],
                'key': key_entry.get_active_id() if buttons else key_entry.get_text().strip(),
                'command': '' if action else tools.get(preset, command_entry.get_text().strip()),
                'action': action,
                'source': draft.get('source') or '',
                'description': label_entry.get_text().strip() or (preset if preset and preset != 'custom' else ''),
                'locked': bool(draft.get('locked')),
                'repeat': repeat.get_active(),
                'mouse': bool(draft.get('mouse')),
            }

        return fields, read

    def open_keybind_dialog(self, bind=None, *, buttons=None, initial=None):
        if self.busy or not self.window:
            return
        editing = bind is not None
        dialog = Gtk.Dialog(
            title='Change keybind' if editing else 'New keybind',
            transient_for=self.window,
            modal=True,
        )
        typing_sound.attach_window(dialog)
        dialog.set_default_size(560, -1)
        dialog.add_button('Cancel', Gtk.ResponseType.CANCEL)
        save = dialog.add_button('Save changes' if editing else 'Add keybind', Gtk.ResponseType.OK)
        save.get_style_context().add_class('primary-btn')
        dialog.set_default_response(Gtk.ResponseType.OK)

        area = dialog.get_content_area()
        area.set_spacing(12)
        area.set_margin_start(18)
        area.set_margin_end(18)
        area.set_margin_top(12)
        area.set_margin_bottom(6)
        fields, read = self.keybind_fields(bind or initial, buttons=buttons)
        area.pack_start(fields, False, False, 0)
        error = self.label('', 'row-desc')
        area.pack_start(error, False, False, 0)
        dialog.show_all()
        error.hide()

        def submit(*_):
            values = read()
            if not values['key'] or (not values['command'] and not values['action']):
                error.set_text('Enter a key and a command first.')
                error.show()
                return

            def failed(message):
                error.set_text(message)
                error.show()
                save.set_sensitive(True)

            def done(*_):
                dialog.destroy()
                self.finish_keybind()

            save.set_sensitive(False)
            if editing:
                task = lambda: keybinds.update(
                    bind['id'], values['mods'], values['key'], values['command'],
                    values['description'], values['locked'], values['repeat'],
                    values['action'] or None, values['source'] or None, False, values['mouse'],
                )
                message = 'Keybind updated.'
            else:
                task = lambda: keybinds.add(
                    values['mods'], values['key'], values['command'],
                    values['description'], values['locked'], values['repeat'],
                    values['action'] or None, values['source'] or None, False, values['mouse'],
                )
                message = 'Keybind added.'
            self.work(task, message, done=done, failed=failed)

        def respond(_, response):
            if response == Gtk.ResponseType.OK:
                submit()
            elif response in (Gtk.ResponseType.CANCEL, Gtk.ResponseType.DELETE_EVENT):
                dialog.destroy()

        dialog.connect('response', respond)

    def page_keybinds(self):
        self.heading(
            'Shortcuts',
            'Choose a Let tool or enter a custom command. Changes reload Hyprland immediately.',
        )
        active = keybinds.active()
        names = {command: title for title, command in self.let_tools().items()}
        for item in active:
            item['description'] = names.get(item['description'], item['description'])
        keyboard = q11.Keyboard(self, active) if q11.connected() else None
        if keyboard is not None:
            self.content.pack_start(keyboard.card, False, False, 0)

        form, inner = self.card(pad=16, spacing=12)
        inner.pack_start(self.label('New keybind', 'card-title'), False, False, 0)
        fields, read = self.keybind_fields(keyboard=keyboard)
        inner.pack_start(fields, False, False, 0)

        def add_bind(*_):
            values = read()
            if not values['key'] or not values['command']:
                self.status.set_text('Enter a key and a command first.')
                return
            self.work(
                lambda: keybinds.add(
                    values['mods'], values['key'], values['command'],
                    values['description'], False, values['repeat'],
                ),
                'Keybind added.',
                done=lambda *_: self.finish_keybind(),
            )

        footer = Gtk.Box(spacing=12)
        footer.pack_end(self.button('Add keybind', add_bind, 'primary-btn'), False, False, 0)
        inner.pack_start(footer, False, False, 0)
        self.content.pack_start(form, False, False, 0)

        self.keybind_custom_card()
        self.keybind_active_card(active)

    def keybind_custom_card(self):
        binds = keybinds.load()
        blob = self.blob()
        badge = Gtk.Label(label=f'{len(binds)} custom' if binds else 'None yet')
        badge.get_style_context().add_class('badge-pill')
        blob.pack_start(
            self.setting_row(
                'Your keybinds',
                'Created here and stored outside the managed configuration',
                'keybinds',
                (badge,),
            ),
            False,
            False,
            0,
        )
        if not binds:
            blob.pack_start(self.divider(), False, False, 0)
            hint = self.label('No custom keybinds yet. Add one above.', 'row-desc')
            hint.set_margin_start(16)
            hint.set_margin_end(16)
            hint.set_margin_top(12)
            hint.set_margin_bottom(14)
            blob.pack_start(hint, False, False, 0)
        for bind in binds:
            blob.pack_start(self.divider(), False, False, 0)
            controls = []
            if bind.get('disabled'):
                disabled_badge = Gtk.Label(label='disabled')
                disabled_badge.get_style_context().add_class('badge-pill')
                controls.append(disabled_badge)
            elif bind.get('action'):
                action_badge = Gtk.Label(label='stock action')
                action_badge.get_style_context().add_class('badge-pill')
                controls.append(action_badge)
            if bind['repeat']:
                repeat_badge = Gtk.Label(label='repeat')
                repeat_badge.get_style_context().add_class('badge-pill')
                controls.append(repeat_badge)

            def remove_item(_, bind_id=bind['id']):
                self.work(
                    lambda: keybinds.remove(bind_id),
                    'Keybind removed.',
                    done=lambda *_: self.finish_keybind(),
                )

            change = self.button('Change', lambda _, item=dict(bind): self.open_keybind_dialog(item), 'pill-btn')
            change.set_tooltip_text('Change keybind')
            controls.append(change)
            delete = self.button('Delete', remove_item, 'pill-btn')
            delete.set_tooltip_text('Delete keybind')
            controls.append(delete)
            description = bind['description'] or bind['command'] or 'Stock shortcut'
            if bind.get('disabled'):
                description = 'Disabled stock shortcut · ' + description
            blob.pack_start(
                self.setting_row(
                    keybinds.combo(bind),
                    description,
                    None,
                    tuple(controls),
                ),
                False,
                False,
                0,
            )
        self.content.pack_start(blob, False, False, 0)

    def keybind_active_card(self, active):
        custom = {keybinds.combo(bind).casefold(): bind for bind in keybinds.load()}
        stock = keybinds.stock_binds()
        card, inner = self.card(pad=16, spacing=10)
        head = Gtk.Box(spacing=10)
        head.pack_start(self.label('Active shortcuts', 'card-title'), False, False, 0)
        head.pack_start(Gtk.Box(), True, True, 0)
        count = Gtk.Label(label=str(len(active)))
        count.get_style_context().add_class('badge-pill')
        head.pack_end(count, False, False, 0)
        inner.pack_start(head, False, False, 0)

        search = Gtk.Entry()
        search.set_placeholder_text('Filter shortcuts')
        search.set_text(self.keybind_query)
        inner.pack_start(search, False, False, 0)

        rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        inner.pack_start(rows, False, False, 0)
        entries = []
        if not active:
            rows.pack_start(self.label('No active shortcuts reported by Hyprland.', 'row-desc'), False, False, 0)
        for item in active:
            row = Gtk.Box(spacing=10)
            pill = Gtk.Label(label=item['combo'])
            pill.get_style_context().add_class('combo-pill')
            row.pack_start(pill, False, False, 0)
            text = self.label(item['description'] or '—', 'row-desc')
            text.set_ellipsize(Pango.EllipsizeMode.END)
            row.pack_start(text, True, True, 0)
            key = item['combo'].casefold()
            bind = custom.get(key)
            source = stock.get(key)
            if item['custom']:
                tag = Gtk.Label(label='custom')
                tag.get_style_context().add_class('badge-pill')
                row.pack_end(tag, False, False, 0)
            if bind:
                def delete_custom(_, bind_id=bind['id']):
                    self.work(
                        lambda: keybinds.remove(bind_id),
                        'Keybind removed.',
                        done=lambda *_: self.finish_keybind(),
                    )

                delete = self.button('Delete', delete_custom, 'pill-btn')
                row.pack_end(delete, False, False, 0)
                change = self.button(
                    'Change',
                    lambda _, item=dict(bind): self.open_keybind_dialog(item),
                    'pill-btn',
                )
                row.pack_end(change, False, False, 0)
            elif source:
                def disable_stock(_, info=source):
                    self.work(
                        lambda: keybinds.add(
                            info['mods'], info['key'], info['command'], info['description'],
                            info['locked'], info['repeat'], info['action'] or None, info['combo'], True,
                            info.get('mouse', False),
                        ),
                        'Shortcut disabled.',
                        done=lambda *_: self.finish_keybind(),
                    )

                delete = self.button('Delete', disable_stock, 'pill-btn')
                row.pack_end(delete, False, False, 0)
                draft = dict(source)
                draft['source'] = source['combo']
                draft['description'] = item['description'] or source['description']
                change = self.button(
                    'Change',
                    lambda _, item=draft: self.open_keybind_dialog(item),
                    'pill-btn',
                )
                row.pack_end(change, False, False, 0)
            if item['flags']:
                flag = Gtk.Label(label=' · '.join(item['flags']))
                flag.get_style_context().add_class('row-desc')
                row.pack_end(flag, False, False, 0)
            rows.pack_start(row, False, False, 0)
            entries.append((row, (item['combo'] + ' ' + (item['description'] or '')).casefold()))

        def filter_rows(entry):
            self.keybind_query = entry.get_text()
            query = self.keybind_query.strip().casefold()
            for widget, haystack in entries:
                widget.set_visible(not query or query in haystack)

        search.connect('changed', filter_rows)
        filter_rows(search)
        self.content.pack_start(card, False, False, 0)

    def change_sound(self, key, value):
        # Coalesce slider motion without blocking the controls or losing the last
        # change if Settings closes before the timeout fires.
        self.sound_changes[key] = value
        if self.sound_timer:
            GLib.source_remove(self.sound_timer)
        else:
            self.hold()
        self.sound_timer = GLib.timeout_add(160, self.save_sounds)

    def save_sounds(self):
        if self.saving_sound:
            return True
        self.sound_timer = None
        self.saving_sound = True
        patch, self.sound_changes = self.sound_changes, {}

        def finish(error):
            self.saving_sound = False
            if self.window:
                self.status.set_text('Could not apply: ' + error if error else 'Widget sounds updated.')
                if not error and not self.sound_changes:
                    if 'typing_volume' in patch:
                        typing_sound.play('key')
                    elif 'button_volume' in patch or 'button_sample' in patch:
                        typing_sound.play('button')
            self.release()
            return False

        def save():
            try:
                system.update(patch)
            except OSError as exc:
                GLib.idle_add(finish, str(exc))
            else:
                GLib.idle_add(finish, None)

        threading.Thread(target=save, daemon=True).start()
        return False

    def button_sound_picker(self, selected):
        combo = Gtk.ComboBoxText()
        combo.get_accessible().set_name('Button sound')
        combo.append('let', 'Let')
        combo.append('serpantinum', 'Serpantinum')
        combo.append('serpantinum-quick', 'Serpantinum · Quick')
        has_custom = typing_sound.custom_path().is_file()
        if has_custom:
            combo.append('custom', 'Custom')
        if not combo.set_active_id(selected):
            combo.set_active_id('let')
        combo.connect('changed', lambda control: self.change_sound('button_sample', control.get_active_id()))

        def imported(_):
            nonlocal has_custom
            if not has_custom:
                combo.append('custom', 'Custom')
                has_custom = True
            if combo.get_active_id() == 'custom':
                self.change_sound('button_sample', 'custom')
            else:
                combo.set_active_id('custom')

        def choose(_):
            dialog = Gtk.FileChooserNative.new('Choose a button sound', self.window,
                                               Gtk.FileChooserAction.OPEN, 'Import', 'Cancel')
            audio = Gtk.FileFilter()
            audio.set_name('Audio files')
            audio.add_mime_type('audio/*')
            dialog.add_filter(audio)
            if dialog.run() == Gtk.ResponseType.ACCEPT:
                path = dialog.get_filename()
                if path:
                    self.work(lambda: typing_sound.import_button_sound(path), 'Sound imported.', done=imported)
            dialog.destroy()

        return self.setting_row('Click sound', 'Import the first second of a local file.',
                                controls=(combo, self.button('Import…', choose, 'pill-btn')))

    def commit_system(self, patch, message):
        self.work(lambda: system.update(patch), message)

    def system_toggle(self, inner, values, title, description, key, icon_kind, message):
        switch = self.switch(bool(values[key]))
        switch.get_accessible().set_name(title)
        switch.connect('notify::active', lambda control, _:
                       self.commit_system({key: control.get_active()}, message))
        inner.pack_start(self.setting_row(title, description, icon_kind, (switch,)), False, False, 0)

    def titled_card(self, text):
        card = self.blob()
        title = self.label(text, 'card-title')
        title.set_margin_start(16)
        title.set_margin_end(16)
        title.set_margin_top(14)
        title.set_margin_bottom(2)
        card.pack_start(title, False, False, 0)
        return card

    def page_activity(self):
        self.heading('App activity', 'Review your focus time by day, week or month in Waybar.')
        card = self.titled_card('Focus time')
        card.pack_start(self.divider(), False, False, 0)
        self.content.pack_start(card, False, False, 0)

        def changed(control, _):
            active = control.get_active()
            self.work(lambda: app_activity.configure('start' if active else 'pause'),
                      'Tracking enabled.' if active else 'Tracking paused. History kept.')

        def show_switch(active):
            if card.get_parent() is None:
                return False
            if active is None:
                row = self.setting_row('Activity database unavailable', 'Check the file location and permissions.')
            else:
                toggle = self.switch(active)
                toggle.get_accessible().set_name('Track app activity')
                toggle.connect('notify::active', changed)
                row = self.setting_row('Track app activity',
                    'Start at login and keep counting when the dashboard is closed. '
                    'Switching off keeps your history.', 'activity', (toggle,))
            card.pack_start(row, False, False, 0)
            row.show_all()
            return False

        def read_switch():
            import sqlite3
            try:
                active = app_activity.enabled()
            except (OSError, sqlite3.Error):
                active = None
            GLib.idle_add(show_switch, active)

        threading.Thread(target=read_switch, daemon=True).start()
        storage, inner = self.card()
        inner.pack_start(self.label('Local history', 'card-title'), False, False, 0)
        inner.pack_start(self.label('Only app names and focus time are saved, for up to a year. '
                                    'Window titles and keystrokes are not recorded.', 'row-desc'), False, False, 0)
        inner.pack_start(self.divider(), False, False, 0)
        inner.pack_start(self.label('Database file', 'row-title'), False, False, 0)
        path = self.label(str(app_activity.DB), 'row-desc')
        path.set_selectable(True)
        inner.pack_start(path, False, False, 0)

        def copy_path(_):
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(str(app_activity.DB), -1)
            self.status.set_text('Database path copied.')

        def open_folder(_):
            try:
                subprocess.Popen(['xdg-open', str(app_activity.DB.parent)], start_new_session=True)
            except OSError as error:
                self.status.set_text(str(error))

        actions = Gtk.Box(spacing=8)
        actions.pack_start(self.button('Copy path', copy_path, 'pill-btn'), False, False, 0)
        actions.pack_start(self.button('Open folder', open_folder, 'pill-btn'), False, False, 0)
        inner.pack_start(actions, False, False, 0)
        self.content.pack_start(storage, False, False, 0)

    def page_mouse(self):
        import mouse_settings
        mouse_settings.page(self)

    def page_input(self):
        self.heading('Keyboard & touchpad', 'Choose input languages and how the touchpad responds.')
        values = system.read()
        keyboard_card = self.titled_card('Keyboard & language')
        for key, title, choices in (
            ('kb_layout', 'Input languages', (('us,ru', 'English + Русский'), ('us', 'English'), ('ru', 'Русский'), ('us,ua', 'English + Українська'), ('us,de', 'English + Deutsch'), ('us,fr', 'English + Français'))),
            ('kb_options', 'Switch language', (('grp:win_space_toggle', 'Super + Space'), ('grp:alt_shift_toggle', 'Alt + Shift'), ('grp:ctrl_shift_toggle', 'Ctrl + Shift'), ('grp:caps_toggle', 'Caps Lock'))),
        ):
            combo = Gtk.ComboBoxText()
            for value, label in choices:
                combo.append(value, label)
            combo.set_active_id(values[key])
            combo.connect('changed', lambda control, key=key: self.commit_system({key: control.get_active_id()}, 'Keyboard updated.'))
            keyboard_card.pack_start(self.divider(), False, False, 0)
            keyboard_card.pack_start(self.setting_row(title, None, 'input', (combo,)), False, False, 0)
        self.content.pack_start(keyboard_card, False, False, 0)

        touch_card = self.titled_card('Touchpad')
        touch_card.pack_start(self.divider(), False, False, 0)
        self.system_toggle(touch_card, values, 'Tap to click', 'Tap the pad instead of pressing it.', 'tap_to_click', 'input', 'Touchpad updated.')
        touch_card.pack_start(self.divider(), False, False, 0)
        self.system_toggle(touch_card, values, 'Natural scrolling', 'Move content in the direction of your fingers.', 'natural_scroll', 'scale', 'Touchpad updated.')
        touch_card.pack_start(self.divider(), False, False, 0)
        self.system_toggle(touch_card, values, 'Ignore while typing', 'Disable taps while the keyboard is in use.', 'disable_while_typing', 'input', 'Touchpad updated.')
        self.content.pack_start(touch_card, False, False, 0)

    def idle_lock_card(self):
        values = system.read()
        lock_card = self.blob()
        choices = list(system.LOCK_CHOICES)
        if values['lock_minutes'] not in choices:
            choices.append(values['lock_minutes'])
            choices.sort()
        lock_combo = Gtk.ComboBoxText()
        for minutes in choices:
            lock_combo.append(str(minutes), 'Never' if not minutes else f'{minutes} min')
        lock_combo.set_active_id(str(values['lock_minutes']))
        lock_combo.connect(
            'changed',
            lambda control: self.commit_system(
                {'lock_minutes': int(control.get_active_id() or 0)}, 'Idle lock updated.'
            ),
        )
        lock_card.pack_start(
            self.setting_row(
                'Lock screen after',
                'Time without input. Sleep locks the screen immediately.',
                'lockscreen',
                (lock_combo,),
            ),
            False,
            False,
            0,
        )
        self.content.pack_start(lock_card, False, False, 0)

    def page_system(self):
        self.heading('Sounds & motion', 'Adjust feedback in Let without changing system volume.')
        values = system.read()
        values.update(self.sound_changes)
        sounds = self.titled_card('Widget sounds')
        for group, title, description in (
            ('typing', 'Typing sounds', 'Soft keystrokes in text fields.'),
            ('button', 'Button sounds', 'Short clicks on buttons and switches.'),
        ):
            sounds.pack_start(self.divider(), False, False, 0)
            switch = self.switch(values[group + '_sound'])
            switch.get_accessible().set_name(title)
            volume = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
            volume.set_size_request(190, -1)
            volume.set_digits(0)
            volume.set_value_pos(Gtk.PositionType.RIGHT)
            volume.set_value(values[group + '_volume'])
            volume.set_sensitive(switch.get_active())
            volume.get_accessible().set_name(title + ' volume')
            volume.connect('format-value', lambda _, v: f'{v:.0f}%')
            volume.connect('value-changed', lambda scale, key=group + '_volume':
                           self.change_sound(key, round(scale.get_value())))

            def toggle_sound(control, _, key=group + '_sound', scale=volume):
                scale.set_sensitive(control.get_active())
                self.change_sound(key, control.get_active())

            switch.connect('notify::active', toggle_sound)
            sounds.pack_start(self.setting_row(title, description, None, (volume, switch)), False, False, 0)
        sounds.pack_start(self.divider(), False, False, 0)
        sounds.pack_start(self.button_sound_picker(values['button_sample']), False, False, 0)
        self.content.pack_start(sounds, False, False, 0)

        motion_card = self.titled_card('Motion')
        motion_card.pack_start(self.divider(), False, False, 0)
        self.system_toggle(
            motion_card, values,
            'Animations',
            'Animate windows, workspaces and button outlines.',
            'animations',
            'appearance',
            'Motion updated.',
        )
        self.content.pack_start(motion_card, False, False, 0)

    def page_backups(self):
        import desktop_backup as backup
        self.heading('Backups', 'Save your desktop preferences in a local ZIP archive.')
        card, inner = self.card()
        self.content.pack_start(card, False, False, 0)

        def create(_):
            self.work(lambda: backup.create(backend.CONFIG, backend.STATE), 'Backup created and verified.')

        def browse(path):
            Gio.AppInfo.launch_default_for_uri(path.as_uri(), None)

        inner.pack_start(self.setting_row('Desktop snapshot', 'Panel, widgets, keybindings, system preferences, '
                         'colors and still wallpaper.', 'backups', (self.button('Create backup', create, 'primary-btn'),)), False, False, 0)
        inner.pack_start(self.label('Private · includes your weather location, file paths and custom commands. '
                         'Excludes service credentials, activity history and video files. Do not share the archive.', 'row-desc'), False, False, 0)
        archives = backup.snapshots(backend.STATE)
        folder = backup.folder(backend.STATE)
        controls = (self.button('Open folder', lambda _: browse(folder)),) if archives else ()
        inner.pack_start(self.setting_row(f'{len(archives)} saved', str(folder), controls=controls), False, False, 0)
        if archives:
            listing = self.titled_card('Recent backups')
            self.content.pack_start(listing, False, False, 0)
            for path in archives[:10]:
                listing.pack_start(self.divider(), False, False, 0)
                listing.pack_start(self.setting_row(path.name, f'{path.stat().st_size / 1048576:.2f} MiB',
                    controls=(self.button('Open', lambda _, p=path: browse(p)),)), False, False, 0)
            inner.pack_start(self.label('To restore, unpack to a temporary folder and copy selected files to '
                'the corresponding config or state folders. Sign in again to reload.', 'row-desc'), False, False, 0)

    def page_update(self):
        import package_updates
        self.heading('Update', 'System packages and Google Pixel device companions.')

        device_card = self.blob()
        self.content.pack_start(device_card, False, False, 0)
        pixel_script = find_pixel_updater()
        watch_script = find_pixel_watch_updater()

        def open_pixel(_):
            target = find_pixel_updater()
            if not target:
                self.status.set_text('Pixel Updater not found. Clone Homelet or run pixel_updater.py --install-launcher.')
                return
            self.launch(target)
            self.status.set_text('Opened Let Pixel Updater.')

        def open_watch(_):
            target = find_pixel_watch_updater()
            if not target:
                self.status.set_text('Pixel Watch Updater not found. Clone Homelet or run pixel_watch_updater.py --install-launcher.')
                return
            self.launch(target)
            self.status.set_text('Opened Let Pixel Watch Updater.')

        pixel_btn = self.button('Open Pixel Updater', open_pixel, 'primary-btn')
        pixel_btn.set_sensitive(pixel_script is not None)
        pixel_desc = (
            'Update LetWidgets, Let Island, and custom APKs on Google Pixel 10 Pro over USB-C.'
            if pixel_script is not None
            else 'Requires a local Homelet checkout (apps/pixel-updater/pixel_updater.py).'
        )
        device_card.pack_start(
            self.setting_row('Pixel Updater', pixel_desc, 'pixel', controls=(pixel_btn,)),
            False, False, 0,
        )
        device_card.pack_start(self.divider(), False, False, 0)

        watch_btn = self.button('Open Watch Updater', open_watch, 'primary-btn')
        watch_btn.set_sensitive(watch_script is not None)
        watch_desc = (
            'Update Let Bubble Arcs watchface and custom Wear OS APKs on Google Pixel Watch 4 over Wi-Fi ADB.'
            if watch_script is not None
            else 'Requires a local Homelet checkout (apps/pixel-watch-updater/pixel_watch_updater.py).'
        )
        device_card.pack_start(
            self.setting_row('Pixel Watch Updater', watch_desc, 'watch', controls=(watch_btn,)),
            False, False, 0,
        )

        search = Gtk.SearchEntry(placeholder_text='Filter packages or versions')
        self.content.pack_start(search, False, False, 0)

        def section(source):
            card, inner = self.card()
            self.content.pack_start(card, False, False, 0)
            items = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            status = self.label('', 'row-desc')
            packages = []
            limit = 30

            def render(*_):
                for child in items.get_children():
                    child.destroy()
                query = search.get_text().strip().casefold()
                matches = [row for row in packages if query in ' '.join(row).casefold()]
                for name, old, new in matches[:limit]:
                    row = Gtk.Box(spacing=12)
                    label = self.label(name, 'row-title')
                    label.set_selectable(True)
                    row.pack_start(label, True, True, 0)
                    row.pack_end(self.label(f'{old} → {new}', 'row-desc'), False, False, 0)
                    items.pack_start(row, False, False, 0)
                if packages and not matches:
                    items.pack_start(self.label('No matches', 'muted'), False, False, 0)
                if len(matches) > limit:
                    items.pack_start(self.button(f'Show more · {len(matches)-limit} left', more), False, False, 0)
                items.show_all()

            def more(_):
                nonlocal limit
                limit += 30
                render()

            def done(rows, error):
                if card.get_parent() is None:
                    return False
                packages[:] = rows
                refresh.set_sensitive(True)
                status.set_text(error or (f'{len(rows)} available' if rows else 'Up to date'))
                render()
                return False

            def query():
                GLib.idle_add(done, *package_updates.check(source))

            def check(*_):
                nonlocal limit
                refresh.set_sensitive(False)
                status.set_text('Checking…')
                limit = 30
                packages.clear()
                render()
                threading.Thread(target=query, daemon=True).start()

            refresh = self.button('Refresh', check, 'pill-btn')
            inner.pack_start(self.setting_row(source, controls=(refresh,)), False, False, 0)
            inner.pack_start(status, False, False, 0)
            inner.pack_start(items, False, False, 0)
            search.connect('search-changed', render)
            check()

        for source in ('Pacman', 'AUR'):
            section(source)

    def page_about_system(self):
        import system_overview
        system_overview.page(self)

    def page_about(self):
        self.heading('About', 'Let desktop information and updates.')
        hero, hero_inner = self.card(pad=18, spacing=12)
        hero_row = Gtk.Box(spacing=16)
        hero_row.pack_start(let_emblem(52), False, False, 0)
        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        info.set_valign(Gtk.Align.CENTER)
        info.pack_start(self.label('Let Desktop', 'card-title'), False, False, 0)
        info.pack_start(
            self.label('Material You dotfiles for Hyprland · Waybar, desktop widgets and lock screen.', 'row-desc'), False, False, 0
        )
        hero_row.pack_start(info, True, True, 0)
        hero_inner.pack_start(hero_row, False, False, 0)
        self.content.pack_start(hero, False, False, 0)
        self.release_card()
        import changelog
        changelog.attach(self)

        rows = [
            ('Shortcuts', 'Super + I opens Settings · Super + W wallpapers · Super + Shift + W palette', 'appearance'),
            ('Desktop widgets', 'Saved per monitor in ~/.local/state/homelet/widgets.json', 'widgets'),
            ('Lock screen layout', 'Saved separately in ~/.local/state/homelet/lock-widgets.json', 'lockscreen'),
            ('Display & Waybar state', 'displays.lua, display-scales.conf and Waybar backups in ~/.local/state/homelet/', 'about'),
        ]
        blob = self.blob()
        for idx, (title, desc, icon) in enumerate(rows):
            if idx:
                blob.pack_start(self.divider(), False, False, 0)
            blob.pack_start(self.setting_row(title, desc, icon), False, False, 0)
        self.content.pack_start(blob, False, False, 0)

    def release_card(self):
        card, inner = self.card()
        self.content.pack_start(card, False, False, 0)
        inner.pack_start(self.label('Desktop updates', 'card-title'), False, False, 0)
        try:
            installed = dots_update.current(backend.CONFIG)
        except (OSError, ValueError, KeyError, TypeError):
            inner.pack_start(self.label('Version unavailable. Install the dotfiles with Let first.', 'row-desc'),
                             False, False, 0)
            return
        inner.pack_start(self.label(f'Installed version: {installed}', 'row-title'), False, False, 0)
        status = self.label('', 'row-desc')
        inner.pack_start(status, False, False, 0)
        actions = Gtk.Box(spacing=8)
        inner.pack_start(actions, False, False, 0)

        def updated(_):
            # Reopen Settings with the newly installed Python modules and CSS.
            self.restart_about = True
            self.quit()

        sddm = Gtk.CheckButton(label='Apply Let login screen (SDDM)')
        sddm.set_tooltip_text('Requires administrator approval if changed. Takes effect at the next login.')
        sddm.set_active(Path('/usr/share/sddm/themes/minimal-hyprland/.minimal-hyprland').is_file())
        sddm.set_no_show_all(True)
        inner.pack_start(sddm, False, False, 0)

        def install(tag):
            include_sddm = sddm.get_visible() and sddm.get_active()
            status.set_text(f'Installing {tag} and restarting desktop services…' +
                            (' Confirm the SDDM change when prompted. It will appear at the next login.'
                             if include_sddm else ''))
            self.work(lambda: dots_update.install(tag, backend.CONFIG, backend.STATE, sddm=include_sddm),
                      'Desktop updated.', done=updated, failed=status.set_text)

        def checked(release, error):
            if card.get_parent() is None:
                return False
            check.set_sensitive(True)
            if error:
                status.set_text('Could not check for updates: ' + error)
                return False
            if not release:
                status.set_text('No stable GitHub release published yet.')
                return False
            tag = release.tag
            if dots_update.version(tag) > dots_update.version(installed):
                status.set_text(f'Version {tag} is available. Updating backs up your files and restarts '
                                'desktop services and Settings. Save any open widget edits first.')
                if shutil.which('sddm'):
                    sddm.show()
                update = self.button(f'Update to {tag}', lambda _: install(tag), 'primary-btn')
                actions.pack_start(update, False, False, 0)
                update.show_all()
            else:
                status.set_text(f'Up to date · Latest release: {tag}')
            if release.url:
                notes = Gtk.LinkButton.new_with_label(release.url, 'Release notes')
                actions.pack_start(notes, False, False, 0)
                notes.show_all()
            return False

        def query():
            try:
                release = dots_update.latest()
            except Exception as error:
                GLib.idle_add(checked, None, str(error))
            else:
                GLib.idle_add(checked, release, None)

        def refresh(*_):
            sddm.hide()
            for child in actions.get_children():
                if child != check:
                    child.destroy()
            check.set_sensitive(False)
            status.set_text('Checking GitHub Releases…')
            threading.Thread(target=query, daemon=True).start()

        check = self.button('Check for updates', refresh)
        actions.pack_start(check, False, False, 0)
        refresh()


if __name__ == '__main__':
    app = Settings()
    if '--about' in sys.argv:
        sys.argv.remove('--about')
        app.page = 'about'
    if '--page' in sys.argv:
        idx = sys.argv.index('--page')
        if idx + 1 < len(sys.argv):
            requested = sys.argv[idx + 1]
            del sys.argv[idx:idx + 2]
            if settings_search.group_of(requested):
                app.page = requested
        else:
            del sys.argv[idx]
    result = app.run(sys.argv)
    if app.restart_about:
        os.execv(sys.executable, [sys.executable, str(backend.CONFIG / 'hypr/material/settings.py'), '--about'])
    raise SystemExit(result)
