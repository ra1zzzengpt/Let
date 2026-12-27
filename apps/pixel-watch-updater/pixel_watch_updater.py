#!/usr/bin/env python3
"""Let Pixel Watch Updater — Wear OS watchface & APK updater for Google Pixel Watch 4 with 3D studio view."""
import datetime as dt
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import threading

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import watch_adb as adb
import watch_catalog as catalog

# Shell palettes matching dots/hyprland/config/waybar/palettes.py
PALETTES = {
    'mono': ('Monochrome', '#1f1f1f', '#2d2d2d', '#c5c5c5', '#e3e3e3', '#c6c6c6'),
    'sage': ('Sage', '#1b231d', '#2a382d', '#b5d4ad', '#e1e8dc', '#bfcbb9'),
    'forest': ('Forest', '#14221d', '#20382c', '#80cba1', '#d7eadd', '#a9c9b4'),
    'ocean': ('Ocean', '#17212b', '#283745', '#a2c9eb', '#dee7f0', '#b9c9d9'),
    'lavender': ('Lavender', '#241f2b', '#373040', '#d0bcff', '#e9e0ef', '#cac4d0'),
    'sand': ('Sand', '#272219', '#3b3326', '#dfc48d', '#eee3cf', '#d0c4ac'),
    'burgundy': ('Burgundy', '#2c101a', '#521c30', '#ff9eb6', '#ffe1e7', '#ddb5c1'),
    'copper': ('Copper', '#2a1c17', '#452c23', '#ffb28c', '#ffe4d5', '#d9bfb1'),
    'lagoon': ('Lagoon', '#102425', '#193c3e', '#79dfd4', '#d6f4f0', '#accdca'),
    'indigo': ('Indigo', '#191b31', '#2c3052', '#adbaff', '#e3e5ff', '#bdc1df'),
    'plum': ('Plum', '#29192a', '#432744', '#f4a8e7', '#ffe0f8', '#d9b8d3'),
    'lime': ('Lime', '#202512', '#343e20', '#c4e675', '#eaf2d5', '#c4cda9'),
}

FINISH_SWATCHES = {
    'Obsidian': '#26282c',
    'Porcelain': '#dcd8ce',
    'Moonstone': '#7a8797',
    'Iris': '#b9a38c',
    'Theme': None,
}


def state_file():
    return Path(os.getenv('XDG_STATE_HOME', Path.home() / '.local/state')) / 'homelet/pixel-watch-updater.json'


def load_ui_state():
    try:
        data = json.loads(state_file().read_text())
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {}


def save_ui_state(patch):
    path = state_file()
    data = load_ui_state()
    data.update(patch)
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.watch-state-')
        try:
            with os.fdopen(fd, 'w') as handle:
                json.dump(data, handle, indent=2)
                handle.write('\n')
            os.replace(tmp, path)
        finally:
            Path(tmp).unlink(missing_ok=True)
    except OSError:
        pass


def selected_palette():
    state = Path(os.getenv('XDG_STATE_HOME', Path.home() / '.local/state')) / 'homelet/palette.json'
    try:
        name = json.loads(state.read_text()).get('palette')
        if name in PALETTES:
            return name
    except (OSError, ValueError, AttributeError):
        pass
    return 'sage'


def palette_css(name):
    _, surface, raised, accent, text, muted = PALETTES.get(name, PALETTES['sage'])
    colors = {
        'surface': surface,
        'raised': raised,
        'primary': accent,
        'text': text,
        'muted': muted,
        'on_primary': surface,
    }
    return '\n'.join(f'@define-color {k} {v};' for k, v in colors.items()) + '\n'


def install_launcher():
    root = Path(os.getenv('XDG_DATA_HOME', Path.home() / '.local/share')) / 'applications'
    root.mkdir(parents=True, exist_ok=True)
    script = str(HERE / 'pixel_watch_updater.py').replace('\\', '\\\\').replace('"', '\\"')
    icon = REPO_ROOT / 'dots/hyprland/config/waybar/settings-logo.svg'
    entry = (
        '[Desktop Entry]\n'
        'Type=Application\n'
        'Name=Let Pixel Watch Updater\n'
        'Comment=Fast Wear OS watchface and APK updater for Google Pixel Watch 4\n'
        f'Exec=python3 "{script}"\n'
        f'Icon={icon if icon.is_file() else "watch"}\n'
        'Terminal=false\n'
        'Categories=Utility;Development;\n'
        'StartupWMClass=local.homelet.PixelWatchUpdater\n'
    )
    target = root / 'local.homelet.PixelWatchUpdater.desktop'
    target.write_text(entry)
    print(f'Installed desktop launcher: {target}')


if '--install-launcher' in sys.argv:
    install_launcher()
    raise SystemExit(0)

import cairo
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, Gio, GLib, Gtk, Pango
from watch_view import FINISHES, WatchStage


def hex_rgb(value):
    value = value.lstrip('#')
    return tuple(int(value[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def rounded_path(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, math.pi * 1.5)
    cr.close_path()


def flower(cr, cx, cy, radius, lobes=6, rotation=0.0):
    for i in range(181):
        angle = i * math.tau / 180.0
        r = radius * (0.86 + 0.14 * math.cos(lobes * angle))
        px, py = cx + r * math.cos(angle + rotation), cy + r * math.sin(angle + rotation)
        if i:
            cr.line_to(px, py)
        else:
            cr.move_to(px, py)
    cr.close_path()
    cr.fill()


def draw_material_surface(win, cr):
    """Draw rounded App Activity surface with soft geometric flower watermarks."""
    cr.save()
    cr.set_operator(cairo.OPERATOR_SOURCE)
    cr.set_source_rgba(0, 0, 0, 0)
    cr.paint()
    cr.set_operator(cairo.OPERATOR_OVER)
    w, h = win.get_allocated_width(), win.get_allocated_height()
    ctx = win.get_style_context()
    Gtk.render_background(ctx, cr, 0, 0, w, h)
    rounded_path(cr, 0, 0, w, h, 28)
    cr.clip()
    cr.set_source_rgba(0.85, 0.88, 0.85, 0.042)
    flower(cr, w - 34, 86, 112, 6, 0.3)
    cr.set_source_rgba(0.85, 0.88, 0.85, 0.032)
    flower(cr, 32, h - 28, 84, 4, 0.6)
    cr.set_source_rgba(0.85, 0.88, 0.85, 0.055)
    cr.arc(w - 118, h - 36, 9, 0, math.tau)
    cr.fill()
    cr.restore()
    Gtk.render_frame(ctx, cr, 0, 0, w, h)
    return False


def draw_watch_badge(widget, cr, kind, colors):
    """Draw crisp vector icons matching Let / App Activity design language."""
    w, h = widget.get_allocated_width(), widget.get_allocated_height()
    size = min(w, h)
    cx, cy = w / 2.0, h / 2.0
    _, surface, _raised, accent, _text, _muted = colors
    ar, ag, ab = hex_rgb(accent)
    sr, sg, sb = hex_rgb(surface)

    rounded_path(cr, (w - size) / 2, (h - size) / 2, size, size, size * 0.32)
    cr.set_source_rgba(ar, ag, ab, 0.16 if kind == 'header' else 0.14)
    cr.fill()

    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_source_rgb(ar, ag, ab)

    if kind == 'header':
        # Circular Pixel Watch silhouette with side crown
        r = size * 0.25
        cr.set_line_width(2.2)
        cr.arc(cx, cy, r, 0, math.tau)
        cr.stroke()
        cr.move_to(cx + r + 2.0, cy - r * 0.32)
        cr.line_to(cx + r + 2.0, cy + r * 0.32)
        cr.stroke()
        # Top/bottom strap hints
        cr.move_to(cx - r * 0.42, cy - r - 2.6)
        cr.line_to(cx + r * 0.42, cy - r - 2.6)
        cr.move_to(cx - r * 0.42, cy + r + 2.6)
        cr.line_to(cx + r * 0.42, cy + r + 2.6)
        cr.stroke()
        # Inner clock hands
        cr.move_to(cx, cy)
        cr.line_to(cx, cy - r * 0.50)
        cr.move_to(cx, cy)
        cr.line_to(cx + r * 0.42, cy + r * 0.18)
        cr.stroke()
    elif kind == 'watchface':
        # Let Bubble Arcs emblem: round dial with top/bottom pill arcs & bubble center
        r = size * 0.31
        cr.set_line_width(2.0)
        cr.arc(cx, cy, r, 0, math.tau)
        cr.stroke()
        cr.arc(cx - r * 0.28, cy, r * 0.24, 0, math.tau)
        cr.fill()
        cr.arc(cx + r * 0.28, cy, r * 0.24, 0, math.tau)
        cr.fill()
        cr.set_source_rgb(sr, sg, sb)
        cr.arc(cx + r * 0.28, cy, r * 0.09, 0, math.tau)
        cr.fill()
    else:
        # Custom APK package icon
        bw, bh = size * 0.48, size * 0.46
        rounded_path(cr, cx - bw / 2, cy - bh / 2, bw, bh, 5)
        cr.set_line_width(2.0)
        cr.stroke()
        cr.move_to(cx, cy - bh * 0.22)
        cr.line_to(cx, cy + bh * 0.20)
        cr.move_to(cx - 5, cy + 2)
        cr.line_to(cx, cy + bh * 0.22)
        cr.line_to(cx + 5, cy + 2)
        cr.stroke()
    return False


def styled(widget, *classes):
    ctx = widget.get_style_context()
    for name in classes:
        ctx.add_class(name)
    return widget


def set_selected(buttons, active_key):
    for key, btn in buttons.items():
        ctx = btn.get_style_context()
        if key == active_key:
            ctx.add_class('selected')
        else:
            ctx.remove_class('selected')


class PixelWatchUpdaterApp(Gtk.Application):
    def __init__(self):
        super().__init__(
            application_id='local.homelet.PixelWatchUpdater',
            flags=Gio.ApplicationFlags.FLAGS_NONE,
        )
        self.window = None
        self.palette_name = selected_palette()
        self.colors = PALETTES[self.palette_name]
        self.saved = load_ui_state()
        self.apps = []
        self.custom_apks = []
        self.selected_custom = None
        self.device = None
        self.details = None
        self.mdns_services = []
        self.installed_map = {}
        self.adb_error = ''
        self.busy = False
        self.poll_timer = None
        self.closed = False
        self.pending_reinstall = None
        self.current_tab = 'apps'
        self.current_pose = 'front'
        saved_finish = self.saved.get('finish', 'Obsidian')
        self.current_finish = saved_finish if saved_finish in FINISH_SWATCHES else 'Obsidian'
        self.connect('activate', self.on_activate)

    def _load_css(self):
        css_bytes = (palette_css(self.palette_name) + (HERE / 'style.css').read_text()).encode()
        provider = Gtk.CssProvider()
        provider.load_from_data(css_bytes)
        screen = Gdk.Screen.get_default()
        if screen is not None:
            Gtk.StyleContext.add_provider_for_screen(
                screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_USER
            )

    def on_activate(self, *_):
        if self.window is not None:
            self.window.present()
            return
        self._load_css()
        self.apps = catalog.discover_watchfaces(REPO_ROOT)

        win = Gtk.ApplicationWindow(application=self, title='Pixel Watch 4 · Let Updater')
        self.window = win
        win.set_wmclass('local.homelet.PixelWatchUpdater', 'local.homelet.PixelWatchUpdater')
        win.set_decorated(False)
        win.set_default_size(1140, 700)
        win.set_size_request(960, 620)
        visual = win.get_screen().get_rgba_visual()
        if visual:
            win.set_visual(visual)
        win.set_app_paintable(True)
        styled(win, 'watch-window')
        win.connect('draw', draw_material_surface)
        win.connect('key-press-event', self._on_key)
        win.connect('destroy', self._on_destroy)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_border_width(18)
        win.add(root)

        root.pack_start(self._build_header(), False, False, 0)

        columns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        root.pack_start(columns, True, True, 0)

        columns.pack_start(self._build_left_studio(), False, False, 0)
        columns.pack_start(self._build_right_panel(), True, True, 0)

        root.pack_end(self._build_footer(), False, False, 0)

        # Apply saved finish to 3D stage
        for name, fid in FINISHES:
            if name == self.current_finish:
                self.stage.view.set_finish(fid)
                break

        win.show_all()
        self.notice_box.hide()
        self.progress_bar.hide()
        self._render_apps()
        self._render_mdns()
        self._log('Let Pixel Watch Updater ready. Connect Google Pixel Watch 4 via Wi-Fi ADB.')
        self._poll_once()

    def _on_key(self, win, event):
        if event.keyval == Gdk.KEY_Escape and not self.busy:
            win.destroy()
            return True
        if event.keyval == Gdk.KEY_F5:
            self._poll_once(force=True)
            return True
        return False

    def _on_destroy(self, *_):
        self.closed = True
        if self.poll_timer is not None:
            GLib.source_remove(self.poll_timer)
            self.poll_timer = None

    def _on_header_press(self, _widget, event):
        if event.button == 1 and self.window is not None:
            self.window.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)
            return True
        return False

    def _build_header(self):
        bar = Gtk.Box(spacing=10)
        drag_box = Gtk.EventBox()
        drag_box.set_visible_window(False)
        drag_box.connect('button-press-event', self._on_header_press)
        left = Gtk.Box(spacing=12)
        drag_box.add(left)

        emblem = Gtk.DrawingArea()
        emblem.set_size_request(38, 38)
        emblem.connect('draw', lambda w, cr: draw_watch_badge(w, cr, 'header', self.colors))
        left.pack_start(emblem, False, False, 0)

        titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        titles.set_valign(Gtk.Align.CENTER)
        title_row = Gtk.Box(spacing=10)
        title_row.pack_start(styled(Gtk.Label(label='Pixel Watch 4', xalign=0), 'app-title'), False, False, 0)
        self.header_pill = styled(Gtk.Box(), 'studio-badge')
        self.header_pill_label = Gtk.Label(label='Searching Wi-Fi…')
        self.header_pill.pack_start(self.header_pill_label, False, False, 0)
        self.header_pill.set_valign(Gtk.Align.CENTER)
        title_row.pack_start(self.header_pill, False, False, 0)
        titles.pack_start(title_row, False, False, 0)

        self.header_sub = styled(
            Gtk.Label(label='Fast Wear OS updates for Let Bubble Arcs and custom APKs', xalign=0),
            'app-subtitle',
        )
        titles.pack_start(self.header_sub, False, False, 0)
        left.pack_start(titles, True, True, 0)
        bar.pack_start(drag_box, True, True, 0)

        refresh_btn = styled(Gtk.Button(label='Refresh'), 'icon-pill')
        refresh_btn.set_tooltip_text('Scan Wi-Fi ADB and check watch versions (F5)')
        refresh_btn.connect('clicked', lambda *_: self._poll_once(force=True))
        bar.pack_start(refresh_btn, False, False, 0)

        close_btn = styled(Gtk.Button(label='×'), 'close-btn')
        close_btn.set_tooltip_text('Close (Esc)')
        close_btn.connect('clicked', lambda *_: self.window.destroy())
        bar.pack_start(close_btn, False, False, 0)
        return bar

    def _build_left_studio(self):
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        col.set_size_request(384, -1)

        card = styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10), 'studio-card')
        col.pack_start(card, True, True, 0)

        top = Gtk.Box(spacing=8)
        self.model_title = styled(Gtk.Label(label='Google Pixel Watch 4', xalign=0), 'studio-caption')
        top.pack_start(self.model_title, True, True, 0)
        self.stage_badge = styled(Gtk.Box(), 'studio-badge')
        self.stage_badge_label = Gtk.Label(label='Wi-Fi ADB')
        self.stage_badge.pack_start(self.stage_badge_label, False, False, 0)
        top.pack_start(self.stage_badge, False, False, 0)
        card.pack_start(top, False, False, 0)

        self.stage = WatchStage(width=352, height=404)
        card.pack_start(self.stage, True, True, 0)

        pose_tabs = styled(Gtk.Box(homogeneous=True, spacing=3), 'pill-tabs')
        self.pose_buttons = {}
        for key, text in (('front', 'Front'), ('crown', 'Crown'), ('back', 'Back'), ('pins', 'Pins')):
            btn = Gtk.Button(label=text)
            btn.connect('clicked', lambda _, k=key: self._select_pose(k))
            pose_tabs.pack_start(btn, True, True, 0)
            self.pose_buttons[key] = btn
        set_selected(self.pose_buttons, self.current_pose)
        card.pack_start(pose_tabs, False, False, 0)

        finish_row = Gtk.Box(spacing=5, halign=Gtk.Align.CENTER)
        self.finish_buttons = {}
        for name, fid in FINISHES:
            btn = styled(Gtk.Button(), 'finish-chip')
            inner = Gtk.Box(spacing=5)
            dot = Gtk.DrawingArea()
            dot.set_size_request(10, 10)
            swatch = FINISH_SWATCHES[name] or self.colors[3]
            dot.connect('draw', lambda w, cr, hx=swatch: self._draw_dot(w, cr, hx))
            inner.pack_start(dot, False, False, 0)
            inner.pack_start(Gtk.Label(label=name), False, False, 0)
            btn.add(inner)
            btn.connect('clicked', lambda _, n=name, f=fid: self._select_finish(n, f))
            finish_row.pack_start(btn, False, False, 0)
            self.finish_buttons[name] = btn
        set_selected(self.finish_buttons, self.current_finish)
        card.pack_start(finish_row, False, False, 0)

        hint = styled(Gtk.Label(label='Drag model to rotate · Scroll to zoom'), 'hint-text')
        card.pack_start(hint, False, False, 0)
        return col

    @staticmethod
    def _draw_dot(widget, cr, hex_color):
        w, h = widget.get_allocated_width(), widget.get_allocated_height()
        r, g, b = hex_rgb(hex_color)
        cr.arc(w / 2.0, h / 2.0, min(w, h) * 0.42, 0, math.tau)
        cr.set_source_rgb(r, g, b)
        cr.fill()
        return False

    def _select_pose(self, key):
        self.current_pose = key
        set_selected(self.pose_buttons, key)
        self.stage.view.set_pose(key, animate=True)

    def _select_finish(self, name, finish_id):
        self.current_finish = name
        set_selected(self.finish_buttons, name)
        self.stage.view.set_finish(finish_id)
        save_ui_state({'finish': name})

    def _build_right_panel(self):
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)

        stats = Gtk.Box(homogeneous=True, spacing=10)
        self.stat_status_val, self.stat_status_sub = self._make_stat(stats, 'Disconnected', 'Connect Wi-Fi', hero=True)
        self.stat_batt_val, self.stat_batt_sub = self._make_stat(stats, '—', 'Battery level')
        self.stat_updates_val, self.stat_updates_sub = self._make_stat(stats, '0', 'Updates ready')
        self.stat_installed_val, self.stat_installed_sub = self._make_stat(stats, '0 / 1', 'Installed')
        panel.pack_start(stats, False, False, 0)

        toolbar = Gtk.Box(spacing=10)
        tabs = styled(Gtk.Box(homogeneous=True, spacing=3), 'pill-tabs')
        self.tab_buttons = {}
        for key, title in (('apps', 'Watchfaces'), ('connect', 'Connect Wi-Fi'), ('custom', 'Custom APK'), ('log', 'Log')):
            btn = Gtk.Button(label=title)
            btn.connect('clicked', lambda _, k=key: self._select_tab(k))
            tabs.pack_start(btn, True, True, 0)
            self.tab_buttons[key] = btn
        set_selected(self.tab_buttons, self.current_tab)
        toolbar.pack_start(tabs, False, False, 0)

        toolbar.pack_start(Gtk.Box(), True, True, 0)

        self.primary_toolbar_btn = styled(Gtk.Button(label='Connect Wi-Fi'), 'primary-btn')
        self.primary_toolbar_btn.connect('clicked', self._on_toolbar_primary)
        toolbar.pack_start(self.primary_toolbar_btn, False, False, 0)
        panel.pack_start(toolbar, False, False, 0)

        # Contextual attention banner
        self.notice_box = styled(Gtk.Box(spacing=12), 'notice-card')
        self.notice_box.set_no_show_all(True)
        notice_texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.notice_title = styled(Gtk.Label(label='', xalign=0), 'notice-title')
        self.notice_body = styled(Gtk.Label(label='', xalign=0, wrap=True), 'notice-body')
        self.notice_body.set_max_width_chars(56)
        notice_texts.pack_start(self.notice_title, False, False, 0)
        notice_texts.pack_start(self.notice_body, False, False, 0)
        self.notice_box.pack_start(notice_texts, True, True, 0)
        self.notice_action_btn = styled(Gtk.Button(label='Action'), 'primary-btn', 'card-action')
        self.notice_action_btn.set_valign(Gtk.Align.CENTER)
        self.notice_action_btn.connect('clicked', self._on_notice_action)
        self.notice_box.pack_start(self.notice_action_btn, False, False, 0)
        self.notice_dismiss_btn = styled(Gtk.Button(label='×'), 'card-action')
        self.notice_dismiss_btn.set_valign(Gtk.Align.CENTER)
        self.notice_dismiss_btn.connect('clicked', lambda *_: self._clear_notice())
        self.notice_box.pack_start(self.notice_dismiss_btn, False, False, 0)
        self._notice_callback = None
        panel.pack_start(self.notice_box, False, False, 0)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(150)
        self.stack.add_named(self._build_apps_tab(), 'apps')
        self.stack.add_named(self._build_connect_tab(), 'connect')
        self.stack.add_named(self._build_custom_tab(), 'custom')
        self.stack.add_named(self._build_log_tab(), 'log')
        panel.pack_start(self.stack, True, True, 0)

        return panel

    @staticmethod
    def _make_stat(parent, value, caption, hero=False):
        card = styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2), 'stat-card')
        if hero:
            styled(card, 'stat-hero')
        val_lbl = styled(Gtk.Label(label=value, xalign=0.5), 'stat-value')
        val_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        sub_lbl = styled(Gtk.Label(label=caption, xalign=0.5), 'stat-label')
        sub_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        card.pack_start(val_lbl, False, False, 0)
        card.pack_start(sub_lbl, False, False, 0)
        parent.pack_start(card, True, True, 0)
        return val_lbl, sub_lbl

    def _build_apps_tab(self):
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.apps_container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        scroll.add(self.apps_container)
        return scroll

    def _build_connect_tab(self):
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

        # Card 1: Direct Wi-Fi ADB Connect
        conn_card = styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8), 'app-card')
        conn_card.pack_start(styled(Gtk.Label(label='Connect to Pixel Watch 4 over Wi-Fi', xalign=0), 'app-name'), False, False, 0)
        conn_card.pack_start(
            styled(Gtk.Label(label='Enter the IP address & port shown on your watch under Developer options → Wireless debugging.', xalign=0, wrap=True), 'app-meta'),
            False, False, 0,
        )
        conn_row = Gtk.Box(spacing=8)
        self.connect_entry = Gtk.Entry()
        self.connect_entry.set_placeholder_text('192.168.1.42:37891')
        if self.saved.get('last_endpoint'):
            self.connect_entry.set_text(str(self.saved['last_endpoint']))
        self.connect_entry.connect('activate', lambda *_: self._connect_wifi())
        conn_row.pack_start(self.connect_entry, True, True, 0)

        self.connect_btn = styled(Gtk.Button(label='Connect'), 'primary-btn', 'card-action')
        self.connect_btn.connect('clicked', lambda *_: self._connect_wifi())
        conn_row.pack_start(self.connect_btn, False, False, 0)

        self.disconnect_btn = styled(Gtk.Button(label='Disconnect'), 'card-action')
        self.disconnect_btn.connect('clicked', lambda *_: self._disconnect_wifi())
        conn_row.pack_start(self.disconnect_btn, False, False, 0)
        conn_card.pack_start(conn_row, False, False, 0)
        box.pack_start(conn_card, False, False, 0)

        # Card 2: First-time Pairing (adb pair)
        pair_card = styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8), 'app-card')
        pair_card.pack_start(styled(Gtk.Label(label='Pair new watch (first time)', xalign=0), 'app-name'), False, False, 0)
        pair_card.pack_start(
            styled(Gtk.Label(label='On your watch tap Wireless debugging → Pair new device. The pairing port is different from the connect port.', xalign=0, wrap=True), 'app-meta'),
            False, False, 0,
        )
        pair_row = Gtk.Box(spacing=8)
        self.pair_endpoint_entry = Gtk.Entry()
        self.pair_endpoint_entry.set_placeholder_text('IP:Pairing port (e.g. 192.168.1.42:41235)')
        pair_row.pack_start(self.pair_endpoint_entry, True, True, 0)

        self.pair_code_entry = Gtk.Entry()
        self.pair_code_entry.set_placeholder_text('6-digit code')
        self.pair_code_entry.set_width_chars(12)
        self.pair_code_entry.set_max_length(8)
        self.pair_code_entry.connect('activate', lambda *_: self._pair_wifi())
        pair_row.pack_start(self.pair_code_entry, False, False, 0)

        self.pair_btn = styled(Gtk.Button(label='Pair'), 'tonal-btn', 'card-action')
        self.pair_btn.connect('clicked', lambda *_: self._pair_wifi())
        pair_row.pack_start(self.pair_btn, False, False, 0)
        pair_card.pack_start(pair_row, False, False, 0)
        box.pack_start(pair_card, False, False, 0)

        # Card 3: mDNS Auto-discovered Wireless Debugging services
        mdns_card = styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8), 'app-card')
        mdns_top = Gtk.Box(spacing=8)
        mdns_top.pack_start(styled(Gtk.Label(label='Discovered on local Wi-Fi (mDNS)', xalign=0), 'app-name'), True, True, 0)
        scan_btn = styled(Gtk.Button(label='Scan Wi-Fi'), 'card-action')
        scan_btn.connect('clicked', lambda *_: self._poll_once(force=True))
        mdns_top.pack_start(scan_btn, False, False, 0)
        mdns_card.pack_start(mdns_top, False, False, 0)

        self.mdns_container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        mdns_card.pack_start(self.mdns_container, False, False, 0)
        box.pack_start(mdns_card, False, False, 0)

        scroll.add(box)
        return scroll

    def _build_custom_tab(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)

        drop = styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10), 'drop-card')
        drop.drag_dest_set(
            Gtk.DestDefaults.ALL,
            [Gtk.TargetEntry.new('text/uri-list', 0, 0)],
            Gdk.DragAction.COPY,
        )
        drop.connect('drag-data-received', self._on_apk_dropped)

        drop.pack_start(styled(Gtk.Label(label='Install any Wear OS APK on Pixel Watch 4', xalign=0.5), 'app-name'), False, False, 0)
        drop.pack_start(
            styled(Gtk.Label(label='Drop a watchface or Wear OS .apk file here or pick one manually — package and version are detected automatically', xalign=0.5, wrap=True), 'app-meta'),
            False, False, 0,
        )
        pick_btn = styled(Gtk.Button(label='Choose .apk file…'), 'primary-btn')
        pick_btn.set_halign(Gtk.Align.CENTER)
        pick_btn.connect('clicked', self._choose_custom_apk)
        drop.pack_start(pick_btn, False, False, 0)
        box.pack_start(drop, False, False, 0)

        self.custom_detail_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.pack_start(self.custom_detail_box, True, True, 0)
        return box

    def _build_log_tab(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        controls = Gtk.Box(spacing=8)
        controls.pack_start(styled(Gtk.Label(label='ADB and watchface build output', xalign=0), 'app-meta'), True, True, 0)

        dev_btn = styled(Gtk.Button(label='Developer options on Watch'), 'card-action')
        dev_btn.connect('clicked', lambda *_: self._open_settings('dev_options'))
        controls.pack_start(dev_btn, False, False, 0)

        reconn_btn = styled(Gtk.Button(label='Reconnect ADB'), 'card-action')
        reconn_btn.connect('clicked', lambda *_: self._reconnect_adb())
        controls.pack_start(reconn_btn, False, False, 0)

        clear_btn = styled(Gtk.Button(label='Clear'), 'card-action')
        clear_btn.connect('clicked', lambda *_: self.log_buffer.set_text(''))
        controls.pack_start(clear_btn, False, False, 0)
        box.pack_start(controls, False, False, 0)

        frame = styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL), 'log-box')
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.log_view = styled(Gtk.TextView(), 'log-view')
        self.log_view.set_editable(False)
        self.log_view.set_cursor_visible(False)
        self.log_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.log_buffer = self.log_view.get_buffer()
        scroll.add(self.log_view)
        frame.pack_start(scroll, True, True, 0)
        box.pack_start(frame, True, True, 0)
        return box

    def _build_footer(self):
        footer = Gtk.Box(spacing=12)

        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.status_label = styled(Gtk.Label(label='Ready to connect Google Pixel Watch 4', xalign=0), 'hint-text')
        self.status_label.set_ellipsize(Pango.EllipsizeMode.END)
        left.pack_start(self.status_label, False, False, 0)

        self.progress_bar = Gtk.ProgressBar()
        self.progress_bar.set_no_show_all(True)
        left.pack_start(self.progress_bar, False, False, 0)
        footer.pack_start(left, True, True, 0)

        self.downgrade_toggle = styled(Gtk.ToggleButton(label='Downgrade (-d)'), 'toggle-chip')
        self.downgrade_toggle.set_tooltip_text('Allow installing an older versionCode over a newer one')
        footer.pack_start(self.downgrade_toggle, False, False, 0)
        return footer

    def _select_tab(self, key):
        self.current_tab = key
        set_selected(self.tab_buttons, key)
        self.stack.set_visible_child_name(key)

    def _on_toolbar_primary(self, *_):
        connected = bool(self.device and self.device.state == 'device')
        if connected:
            self._update_all()
        else:
            self._select_tab('connect')

    def _log(self, text):
        stamp = dt.datetime.now().strftime('%H:%M:%S')
        line = f'[{stamp}] {text}\n'
        end = self.log_buffer.get_end_iter()
        self.log_buffer.insert(end, line)
        mark = self.log_buffer.create_mark(None, self.log_buffer.get_end_iter(), False)
        self.log_view.scroll_to_mark(mark, 0.0, False, 0.0, 1.0)

    def _show_notice(self, title, body, action_label=None, callback=None):
        self.notice_title.set_text(title)
        self.notice_body.set_text(body)
        self._notice_callback = callback
        if action_label and callback:
            self.notice_action_btn.set_label(action_label)
            self.notice_action_btn.show()
        else:
            self.notice_action_btn.hide()
        self.notice_box.show_all()
        if not (action_label and callback):
            self.notice_action_btn.hide()

    def _clear_notice(self):
        self._notice_callback = None
        self.notice_box.hide()

    def _on_notice_action(self, *_):
        if self._notice_callback:
            self._notice_callback()

    # ===== Background Polling =====

    def _schedule_poll(self, seconds=4):
        if self.closed:
            return
        if self.poll_timer is not None:
            GLib.source_remove(self.poll_timer)
        self.poll_timer = GLib.timeout_add_seconds(seconds, self._poll_once)

    def _poll_once(self, force=False):
        self.poll_timer = None
        if self.closed:
            return False
        if self.busy and not force:
            self._schedule_poll(4)
            return False

        tracked = [app for app in self.apps]
        custom = self.selected_custom

        def worker():
            devices, err = adb.list_devices()
            chosen = adb.choose_preferred_watch(devices or [])
            mdns = adb.discover_mdns_services() if not err else []
            details = None
            installed = {}
            if chosen and chosen.state == 'device':
                details = adb.query_device_info(chosen.serial)
                for app in tracked:
                    installed[app.package] = adb.query_package(chosen.serial, app.package)
                if custom and custom.package not in installed:
                    installed[custom.package] = adb.query_package(chosen.serial, custom.package)
            refreshed = catalog.discover_watchfaces(REPO_ROOT)
            GLib.idle_add(self._apply_poll, chosen, details, installed, mdns, err, refreshed)

        threading.Thread(target=worker, daemon=True).start()
        return False

    def _apply_poll(self, chosen, details, installed, mdns, err, refreshed):
        if self.closed:
            return False
        prev_state = self.device.state if self.device else None
        self.apps = refreshed
        self.device = chosen
        self.details = details
        self.installed_map = installed
        self.mdns_services = mdns
        self.adb_error = err or ''

        if not self.busy:
            if chosen and chosen.state == 'device':
                self.stage.view.set_device_state(1.0)
            elif chosen and chosen.state == 'unauthorized':
                self.stage.view.set_device_state(2.0)
                if prev_state != 'unauthorized':
                    self._select_pose('front')
            else:
                self.stage.view.set_device_state(0.0)

        self._update_header_and_stats()
        self._render_apps()
        self._render_mdns()
        self._render_custom_detail()
        self._schedule_poll(4)
        return False

    def _update_header_and_stats(self):
        connected = bool(self.device and self.device.state == 'device')
        unauth = bool(self.device and self.device.state == 'unauthorized')
        offline = bool(self.device and self.device.state == 'offline')

        if self.adb_error:
            self.header_pill_label.set_text('No ADB')
            self.stat_status_val.set_text('No ADB')
            self.stat_status_sub.set_text('android-tools')
            self._show_notice('ADB not found', self.adb_error)
        elif connected and self.details:
            model = self.details.model or 'Google Pixel Watch 4'
            ver = f'Wear OS · Android {self.details.android_version}' if self.details.android_version else 'Wi-Fi ADB'
            self.model_title.set_text(model)
            self.header_pill_label.set_text(ver)
            self.stage_badge_label.set_text('Connected')
            self.stat_status_val.set_text('Connected')
            self.stat_status_sub.set_text(model)
            if self.details.battery_level is not None:
                self.stat_batt_val.set_text(f'{self.details.battery_level}%')
                self.stat_batt_sub.set_text('Charging' if self.details.charging else 'Watch battery')
            else:
                self.stat_batt_val.set_text('—')
                self.stat_batt_sub.set_text('Battery')
            if not self.pending_reinstall and not self.busy:
                if self.notice_title.get_text() in (
                    'Confirm connection on Pixel Watch 4',
                    'Pixel Watch 4 is offline',
                    'ADB not found',
                ):
                    self._clear_notice()
        elif unauth:
            self.header_pill_label.set_text('Confirm on Watch')
            self.stage_badge_label.set_text('Awaiting screen')
            self.stat_status_val.set_text('Authorize')
            self.stat_status_sub.set_text('Allow debugging')
            self.stat_batt_val.set_text('—')
            self.stat_batt_sub.set_text('Awaiting access')
            self._show_notice(
                'Confirm connection on Pixel Watch 4',
                'Wake your watch and tap "Allow" on the debugging prompt (you can select "Always allow from this computer").',
                'Recheck',
                lambda: self._poll_once(force=True),
            )
        elif offline:
            self.header_pill_label.set_text('Wi-Fi offline')
            self.stage_badge_label.set_text('Offline')
            self.stat_status_val.set_text('Offline')
            self.stat_status_sub.set_text('Reconnect Wi-Fi')
            self.stat_batt_val.set_text('—')
            self._show_notice(
                'Pixel Watch 4 is offline',
                'Check Wireless debugging on your watch and reconnect ADB.',
                'Reconnect ADB',
                self._reconnect_adb,
            )
        else:
            self.model_title.set_text('Google Pixel Watch 4')
            self.header_pill_label.set_text('Waiting for Wi-Fi')
            self.stage_badge_label.set_text('Disconnected')
            self.stat_status_val.set_text('Disconnected')
            self.stat_status_sub.set_text('Connect Wi-Fi')
            self.stat_batt_val.set_text('—')
            self.stat_batt_sub.set_text('Battery level')

        installed_count = sum(
            1 for app in self.apps
            if self.installed_map.get(app.package) and self.installed_map[app.package].installed
        )
        updates_ready = 0
        for app in self.apps:
            code, _, _ = catalog.app_status(app, self.installed_map.get(app.package) if connected else None)
            if code in ('update_ready', 'not_installed', 'source_newer'):
                updates_ready += 1

        self.stat_updates_val.set_text(str(updates_ready) if connected else str(sum(a.apk is not None for a in self.apps)))
        self.stat_updates_sub.set_text('To update' if connected else 'Local APKs')
        self.stat_installed_val.set_text(f'{installed_count} / {len(self.apps)}' if connected else f'— / {len(self.apps)}')
        self.stat_installed_sub.set_text('On Pixel Watch 4')

        if connected:
            self.primary_toolbar_btn.set_label('Update watchface')
            self.primary_toolbar_btn.set_tooltip_text('Install or update Let Bubble Arcs on Pixel Watch 4')
            self.primary_toolbar_btn.set_sensitive(not self.busy and any(a.apk is not None for a in self.apps))
        else:
            self.primary_toolbar_btn.set_label('Connect Wi-Fi')
            self.primary_toolbar_btn.set_tooltip_text('Pair or connect Google Pixel Watch 4 over Wireless debugging')
            self.primary_toolbar_btn.set_sensitive(not self.busy)

        self.disconnect_btn.set_sensitive(connected and not self.busy)
        self.connect_btn.set_sensitive(not self.busy)
        self.pair_btn.set_sensitive(not self.busy)

    def _render_mdns(self):
        for child in self.mdns_container.get_children():
            child.destroy()

        if not self.mdns_services:
            self.mdns_container.pack_start(
                styled(Gtk.Label(label='No Wireless debugging endpoints advertised right now. Open Wireless debugging on your watch to advertise.', xalign=0, wrap=True), 'hint-text'),
                False, False, 0,
            )
            self.mdns_container.show_all()
            return

        for svc in self.mdns_services:
            row = styled(Gtk.Box(spacing=10), 'mdns-row')
            is_pair = svc.service_type == '_adb-tls-pairing._tcp'
            badge = styled(Gtk.Box(), 'status-pill', 'pill-accent')
            badge.set_valign(Gtk.Align.CENTER)
            badge.pack_start(Gtk.Label(label='Pairing' if is_pair else 'Connect'), False, False, 0)
            row.pack_start(badge, False, False, 0)

            info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            info.pack_start(styled(Gtk.Label(label=svc.endpoint, xalign=0), 'app-pkg'), False, False, 0)
            info.pack_start(styled(Gtk.Label(label=svc.instance, xalign=0), 'hint-text'), False, False, 0)
            row.pack_start(info, True, True, 0)

            if is_pair:
                btn = styled(Gtk.Button(label='Use for pairing'), 'card-action')
                btn.set_sensitive(not self.busy)
                btn.connect('clicked', lambda _, ep=svc.endpoint: self._fill_pairing(ep))
                row.pack_start(btn, False, False, 0)
            else:
                btn = styled(Gtk.Button(label='Connect'), 'primary-btn', 'card-action')
                btn.set_sensitive(not self.busy)
                btn.connect('clicked', lambda _, ep=svc.endpoint: self._connect_wifi(ep))
                row.pack_start(btn, False, False, 0)

            self.mdns_container.pack_start(row, False, False, 0)
        self.mdns_container.show_all()

    def _fill_pairing(self, endpoint):
        self.pair_endpoint_entry.set_text(endpoint)
        self.pair_code_entry.grab_focus()
        self.status_label.set_text(f'Pairing address filled ({endpoint}). Enter the 6-digit code from your watch.')

    def _render_apps(self):
        for child in self.apps_container.get_children():
            child.destroy()

        connected = bool(self.device and self.device.state == 'device')

        for app in self.apps:
            inst = self.installed_map.get(app.package) if connected else None
            state_code, state_label, action_label = catalog.app_status(app, inst)

            card = styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9), 'app-card')
            if state_code in ('update_ready', 'not_installed', 'source_newer'):
                styled(card, 'needs-update')

            top = Gtk.Box(spacing=12)
            badge = Gtk.DrawingArea()
            badge.set_size_request(40, 40)
            badge.connect('draw', lambda w, cr, k=app.icon_kind: draw_watch_badge(w, cr, k, self.colors))
            top.pack_start(badge, False, False, 0)

            info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            name_line = Gtk.Box(spacing=8)
            name_line.pack_start(styled(Gtk.Label(label=app.title, xalign=0), 'app-name'), False, False, 0)
            name_line.pack_start(styled(Gtk.Label(label=app.package, xalign=0), 'app-pkg'), True, True, 0)
            info.pack_start(name_line, False, False, 0)
            info.pack_start(styled(Gtk.Label(label=app.subtitle, xalign=0), 'app-meta'), False, False, 0)
            top.pack_start(info, True, True, 0)

            pill = styled(Gtk.Box(), 'status-pill')
            if state_code in ('update_ready', 'source_newer'):
                styled(pill, 'pill-solid')
            elif state_code in ('up_to_date', 'not_installed', 'disconnected'):
                styled(pill, 'pill-accent')
            pill.set_valign(Gtk.Align.START)
            pill.pack_start(Gtk.Label(label=state_label), False, False, 0)
            top.pack_start(pill, False, False, 0)
            card.pack_start(top, False, False, 0)

            parts = []
            if connected:
                if inst and inst.installed:
                    vc = f' ({inst.version_code})' if inst.version_code is not None else ''
                    parts.append(f'On Watch: v{inst.version_name}{vc}')
                else:
                    parts.append('On Watch: not installed')
            if app.apk:
                vc = f' ({app.apk.version_code})' if app.apk.version_code is not None else ''
                parts.append(f'APK: v{app.apk.version_name}{vc} · {catalog.format_size(app.apk.size_bytes)}')
            else:
                parts.append('No local APK')
            if app.source_version_name and (
                not app.apk or app.source_version_code != app.apk.version_code
            ):
                parts.append(f'Source: v{app.source_version_name} ({app.source_version_code})')
            card.pack_start(styled(Gtk.Label(label='  ·  '.join(parts), xalign=0, wrap=True), 'app-meta'), False, False, 0)

            actions = Gtk.Box(spacing=8)
            primary_btn = styled(Gtk.Button(label=action_label), 'card-action')
            if state_code in ('update_ready', 'not_installed', 'source_newer'):
                styled(primary_btn, 'primary-btn')
            else:
                styled(primary_btn, 'tonal-btn')

            if state_code in ('no_apk', 'source_newer') and app.can_build:
                primary_btn.set_sensitive(not self.busy)
                primary_btn.connect('clicked', lambda _, a=app: self._build_and_install(a, install_after=connected))
            else:
                primary_btn.set_sensitive(connected and not self.busy and app.apk is not None)
                primary_btn.connect('clicked', lambda _, a=app: self._install_managed(a))
            actions.pack_start(primary_btn, False, False, 0)

            build_btn = styled(Gtk.Button(label='Build & update' if connected else 'Build APK'), 'card-action')
            build_btn.set_sensitive(not self.busy and app.can_build)
            if app.build_note:
                build_btn.set_tooltip_text(app.build_note)
            build_btn.connect('clicked', lambda _, a=app: self._build_and_install(a, install_after=connected))
            actions.pack_start(build_btn, False, False, 0)

            if connected and inst and inst.installed:
                info_btn = styled(Gtk.Button(label='App info'), 'card-action')
                info_btn.set_tooltip_text('Open App info on Pixel Watch 4')
                info_btn.set_sensitive(not self.busy)
                info_btn.connect('clicked', lambda _, pkg=app.package: self._open_settings('app_info', pkg))
                actions.pack_start(info_btn, False, False, 0)

            card.pack_start(actions, False, False, 0)
            self.apps_container.pack_start(card, False, False, 0)

        # Quick Wi-Fi connection card / discovered devices when disconnected
        if not connected and not self.device:
            connect_svcs = [s for s in self.mdns_services if s.service_type == '_adb-tls-connect._tcp']
            if connect_svcs:
                found_card = styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6), 'guide-card')
                found_card.pack_start(styled(Gtk.Label(label='Watch discovered on Wi-Fi', xalign=0), 'app-name'), False, False, 0)
                for svc in connect_svcs[:3]:
                    row = Gtk.Box(spacing=10)
                    row.pack_start(styled(Gtk.Label(label=svc.endpoint, xalign=0), 'app-pkg'), True, True, 0)
                    cbtn = styled(Gtk.Button(label='Connect'), 'primary-btn', 'card-action')
                    cbtn.set_sensitive(not self.busy)
                    cbtn.connect('clicked', lambda _, ep=svc.endpoint: self._connect_wifi(ep))
                    row.pack_start(cbtn, False, False, 0)
                    found_card.pack_start(row, False, False, 0)
                self.apps_container.pack_start(found_card, False, False, 0)

            guide = styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5), 'guide-card')
            guide.pack_start(styled(Gtk.Label(label='How to connect Google Pixel Watch 4 over Wi-Fi', xalign=0), 'app-name'), False, False, 0)
            for step in (
                '1. Connect your PC and Pixel Watch 4 to the same Wi-Fi network.',
                '2. On your watch: Settings → System → About → Versions → tap Build number 7 times.',
                '3. Open Developer options → enable ADB debugging and Wireless debugging.',
                '4. Open the Connect Wi-Fi tab to pair once with a 6-digit code, then connect with IP:port.',
            ):
                guide.pack_start(styled(Gtk.Label(label=step, xalign=0, wrap=True), 'hint-text'), False, False, 0)
            btn_row = Gtk.Box(spacing=8)
            go_btn = styled(Gtk.Button(label='Open Connect Wi-Fi'), 'tonal-btn', 'card-action')
            go_btn.connect('clicked', lambda *_: self._select_tab('connect'))
            btn_row.pack_start(go_btn, False, False, 0)
            guide.pack_start(btn_row, False, False, 0)
            self.apps_container.pack_start(guide, False, False, 0)

        self.apps_container.show_all()

    # ===== Custom APK Tab =====

    def _choose_custom_apk(self, *_):
        dialog = Gtk.FileChooserDialog(
            title='Choose a Wear OS APK file',
            parent=self.window,
            action=Gtk.FileChooserAction.OPEN,
        )
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, 'Choose', Gtk.ResponseType.OK)
        flt = Gtk.FileFilter()
        flt.set_name('Android / Wear OS APK (*.apk)')
        flt.add_pattern('*.apk')
        dialog.add_filter(flt)
        start_dir = REPO_ROOT / 'apps/wear-os/watchfaces/dist'
        dialog.set_current_folder(str(start_dir if start_dir.is_dir() else Path.home()))
        response = dialog.run()
        chosen = dialog.get_filename()
        dialog.destroy()
        if response == Gtk.ResponseType.OK and chosen:
            self._load_custom_apk(Path(chosen))

    def _on_apk_dropped(self, _widget, _context, _x, _y, selection, _info, _time):
        uris = selection.get_uris()
        for uri in uris:
            path, _ = GLib.filename_from_uri(uri)
            if path and path.lower().endswith('.apk'):
                self._load_custom_apk(Path(path))
                break

    def _load_custom_apk(self, path):
        info = catalog.inspect_apk(path)
        if info is None:
            self._show_notice('Invalid APK', f'Could not read AndroidManifest.xml from {path.name}')
            return
        self.selected_custom = info
        if all(item.path != info.path for item in self.custom_apks):
            self.custom_apks.insert(0, info)
            del self.custom_apks[5:]
        self._log(f'Selected APK: {info.path.name} ({info.package} v{info.version_name})')
        self._poll_once(force=True)

    def _render_custom_detail(self):
        for child in self.custom_detail_box.get_children():
            child.destroy()
        connected = bool(self.device and self.device.state == 'device')
        items = [self.selected_custom] if self.selected_custom else []
        for extra in self.custom_apks:
            if extra not in items:
                items.append(extra)
        for info in items:
            inst = self.installed_map.get(info.package) if connected else None
            card = styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8), 'app-card')
            top = Gtk.Box(spacing=12)
            badge = Gtk.DrawingArea()
            badge.set_size_request(38, 38)
            kind = 'watchface' if info.is_watchface else 'custom'
            badge.connect('draw', lambda w, cr, k=kind: draw_watch_badge(w, cr, k, self.colors))
            top.pack_start(badge, False, False, 0)
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            col.pack_start(styled(Gtk.Label(label=info.label or info.path.stem, xalign=0), 'app-name'), False, False, 0)
            col.pack_start(styled(Gtk.Label(label=f'{info.package} · {info.path.name}', xalign=0), 'app-pkg'), False, False, 0)
            top.pack_start(col, True, True, 0)

            pills = Gtk.Box(spacing=6)
            pills.set_valign(Gtk.Align.START)
            kind_pill = styled(Gtk.Box(), 'status-pill')
            kind_pill.pack_start(Gtk.Label(label='Watch Face' if info.is_watchface else 'Wear App'), False, False, 0)
            pills.pack_start(kind_pill, False, False, 0)

            vc = f' ({info.version_code})' if info.version_code is not None else ''
            ver_pill = styled(Gtk.Box(), 'status-pill', 'pill-accent')
            ver_pill.pack_start(Gtk.Label(label=f'v{info.version_name}{vc}'), False, False, 0)
            pills.pack_start(ver_pill, False, False, 0)
            top.pack_start(pills, False, False, 0)
            card.pack_start(top, False, False, 0)

            meta = f'Size: {catalog.format_size(info.size_bytes)}'
            if connected:
                if inst and inst.installed:
                    meta += f'  ·  On Watch: v{inst.version_name} ({inst.version_code})'
                else:
                    meta += '  ·  Not installed on Watch'
            card.pack_start(styled(Gtk.Label(label=meta, xalign=0), 'app-meta'), False, False, 0)

            actions = Gtk.Box(spacing=8)
            inst_btn = styled(Gtk.Button(label='Install on Watch'), 'primary-btn', 'card-action')
            inst_btn.set_sensitive(connected and not self.busy)
            inst_btn.connect(
                'clicked',
                lambda _, ap=info: self._install_apk_file(ap.path, ap.package, ap.label or ap.path.stem, is_watchface=ap.is_watchface),
            )
            actions.pack_start(inst_btn, False, False, 0)

            if connected and inst and inst.installed:
                if not info.is_watchface:
                    open_btn = styled(Gtk.Button(label='Open'), 'card-action')
                    open_btn.set_sensitive(not self.busy)
                    open_btn.connect('clicked', lambda _, ap=info: self._launch_app(ap.package, ap.label))
                    actions.pack_start(open_btn, False, False, 0)

                perm_btn = styled(Gtk.Button(label='App info'), 'card-action')
                perm_btn.set_sensitive(not self.busy)
                perm_btn.connect('clicked', lambda _, pkg=info.package: self._open_settings('app_info', pkg))
                actions.pack_start(perm_btn, False, False, 0)

            card.pack_start(actions, False, False, 0)
            self.custom_detail_box.pack_start(card, False, False, 0)
        self.custom_detail_box.show_all()

    # ===== Actions (Worker Threads -> GLib.idle_add) =====

    def _begin_work(self, status_text, progress=0.18, state=3.0, show_front=False):
        self.busy = True
        self.pending_reinstall = None
        self.status_label.set_text(status_text)
        self.progress_bar.set_fraction(progress)
        self.progress_bar.show()
        self.stage.view.set_device_state(state, progress)
        if show_front:
            self._select_pose('front')
        self._render_apps()
        self._render_mdns()
        self._render_custom_detail()
        self.primary_toolbar_btn.set_sensitive(False)
        self.connect_btn.set_sensitive(False)
        self.pair_btn.set_sensitive(False)

    def _set_work_progress(self, status_text, fraction):
        if self.closed:
            return False
        self.status_label.set_text(status_text)
        self.progress_bar.set_fraction(max(0.0, min(1.0, fraction)))
        self.stage.view.set_device_state(3.0, fraction)
        return False

    def _finish_work(self, result, package=None, apk_path=None, title='', is_watchface=False):
        if self.closed:
            return False
        self.busy = False
        self.progress_bar.hide()
        self.status_label.set_text(result.message)

        if result.ok:
            self.stage.view.set_device_state(4.0, 1.0)
            if is_watchface:
                self._show_notice(
                    f'{title} installed on Pixel Watch 4',
                    'Long-press your current watch face, swipe to "Add new", and select the watch face to apply it.',
                )
            else:
                self._clear_notice()
            GLib.timeout_add_seconds(3, self._return_to_idle_screen)
        elif result.needs_reinstall and package and apk_path:
            self.stage.view.set_device_state(2.0)
            self.pending_reinstall = (package, apk_path, title, is_watchface)
            self._show_notice(
                f'Signature mismatch: {title}',
                result.message,
                'Reinstall & replace',
                self._confirm_reinstall,
            )
        elif result.needs_watch_confirm:
            self.stage.view.set_device_state(2.0)
            self._select_pose('front')
            self._show_notice('Confirmation required on Pixel Watch 4', result.message)
        elif result.needs_downgrade:
            self.stage.view.set_device_state(1.0)
            self._show_notice(
                'Newer version installed on Watch',
                result.message,
                'Enable -d & retry',
                lambda: self._enable_downgrade_and_retry(apk_path, package, title, is_watchface),
            )
        else:
            self.stage.view.set_device_state(1.0 if (self.device and self.device.state == 'device') else 0.0)
            self._show_notice('Operation failed', result.message)

        self._poll_once(force=True)
        return False

    def _return_to_idle_screen(self):
        if not self.closed and not self.busy and self.device and self.device.state == 'device':
            self.stage.view.set_device_state(1.0)
        return False

    def _pair_wifi(self):
        if self.busy:
            return
        endpoint = self.pair_endpoint_entry.get_text().strip()
        code = self.pair_code_entry.get_text().strip()
        self.pair_code_entry.set_text('')
        self._begin_work(f'Pairing with {endpoint or "Pixel Watch 4"}…', 0.35, state=2.0, show_front=True)

        def worker():
            res = adb.pair_device(endpoint, code, on_line=lambda ln: GLib.idle_add(self._log, ln))
            GLib.idle_add(self._on_pair_done, res, endpoint)

        threading.Thread(target=worker, daemon=True).start()

    def _on_pair_done(self, res, endpoint):
        if self.closed:
            return False
        self.busy = False
        self.progress_bar.hide()
        self.status_label.set_text(res.message)
        if res.ok:
            self.stage.view.set_device_state(4.0, 1.0)
            host = endpoint.rsplit(':', 1)[0] if ':' in endpoint else ''
            if host and not self.connect_entry.get_text().strip():
                self.connect_entry.set_text(host + ':')
            self._show_notice('Watch paired', res.message)
            GLib.timeout_add_seconds(3, self._return_to_idle_screen)
        else:
            self.stage.view.set_device_state(0.0)
            self._show_notice('Pairing failed', res.message)
        self._poll_once(force=True)
        return False

    def _connect_wifi(self, endpoint=None):
        if self.busy:
            return
        target = (endpoint if endpoint is not None else self.connect_entry.get_text()).strip()
        if endpoint is not None:
            self.connect_entry.set_text(target)
        self._begin_work(f'Connecting to {target or "Pixel Watch 4"}…', 0.40, state=2.0, show_front=True)

        def worker():
            res = adb.connect_device(target, on_line=lambda ln: GLib.idle_add(self._log, ln))
            GLib.idle_add(self._on_connect_done, res, target)

        threading.Thread(target=worker, daemon=True).start()

    def _on_connect_done(self, res, target):
        if self.closed:
            return False
        self.busy = False
        self.progress_bar.hide()
        self.status_label.set_text(res.message)
        if res.ok:
            save_ui_state({'last_endpoint': target})
            self.stage.view.set_device_state(1.0)
            self._clear_notice()
            self._select_tab('apps')
        else:
            self.stage.view.set_device_state(0.0)
            self._show_notice('Connection failed', res.message)
        self._poll_once(force=True)
        return False

    def _disconnect_wifi(self):
        if self.busy:
            return
        target = self.device.serial if (self.device and self.device.is_wireless) else None

        def worker():
            res = adb.disconnect_device(target, on_line=lambda ln: GLib.idle_add(self._log, ln))
            GLib.idle_add(self.status_label.set_text, res.message)
            GLib.idle_add(self._poll_once, True)

        threading.Thread(target=worker, daemon=True).start()

    def _enable_downgrade_and_retry(self, apk_path, package, title, is_watchface):
        self.downgrade_toggle.set_active(True)
        self._clear_notice()
        if apk_path and package:
            self._install_apk_file(apk_path, package, title, is_watchface=is_watchface)

    def _confirm_reinstall(self):
        if not self.pending_reinstall or not self.device or self.busy:
            return
        package, apk_path, title, is_watchface = self.pending_reinstall
        serial = self.device.serial
        self._clear_notice()
        self._begin_work(f'Reinstalling {title} with new signature…', 0.25, show_front=True)

        def worker():
            GLib.idle_add(self._log, f'Removing previous signature for {package}…')
            un = adb.uninstall_package(serial, package, on_line=lambda ln: GLib.idle_add(self._log, ln))
            if not un.ok:
                GLib.idle_add(self._finish_work, un, package, apk_path, title, is_watchface)
                return
            GLib.idle_add(self._set_work_progress, f'Installing {title} on Pixel Watch 4…', 0.65)
            res = adb.install_apk(serial, apk_path, allow_downgrade=True, on_line=lambda ln: GLib.idle_add(self._log, ln))
            GLib.idle_add(self._finish_work, res, package, apk_path, title, is_watchface)

        threading.Thread(target=worker, daemon=True).start()

    def _install_managed(self, app):
        if not app.apk:
            return
        self._install_apk_file(app.apk.path, app.package, app.title, is_watchface=app.is_watchface)

    def _install_apk_file(self, apk_path, package, title, is_watchface=False):
        if self.busy or not self.device or self.device.state != 'device':
            return
        serial = self.device.serial
        allow_downgrade = self.downgrade_toggle.get_active()
        self._begin_work(f'Installing {title} on Pixel Watch 4…', 0.35, show_front=True)

        def worker():
            GLib.idle_add(self._log, f'Installing {title} ({apk_path.name}) → {serial}')
            res = adb.install_apk(
                serial, apk_path,
                allow_downgrade=allow_downgrade,
                on_line=lambda ln: GLib.idle_add(self._log, ln),
            )
            if res.ok:
                GLib.idle_add(self._set_work_progress, f'{title} installed!', 0.94)
            GLib.idle_add(self._finish_work, res, package, apk_path, title, is_watchface)

        threading.Thread(target=worker, daemon=True).start()

    def _build_and_install(self, app, install_after=True):
        if self.busy or not app.can_build:
            return
        serial = self.device.serial if (self.device and self.device.state == 'device') else None
        allow_downgrade = self.downgrade_toggle.get_active()
        self._begin_work(f'Building {app.title}…', 0.22, show_front=install_after)

        def worker():
            GLib.idle_add(self._log, f'Starting build for {app.title}…')
            build_res = adb.run_build(app.build_cmd, app.project_dir, on_line=lambda ln: GLib.idle_add(self._log, ln))
            if not build_res.ok:
                GLib.idle_add(self._finish_work, build_res, app.package, None, app.title, app.is_watchface)
                return
            refreshed = next((a for a in catalog.discover_watchfaces(REPO_ROOT) if a.key == app.key), None)
            apk = refreshed.apk if refreshed else app.apk
            if not install_after or not serial or not apk:
                GLib.idle_add(self._finish_work, build_res, app.package, apk.path if apk else None, app.title, app.is_watchface)
                return
            GLib.idle_add(self._set_work_progress, f'Installing built {app.title} on Pixel Watch 4…', 0.68)
            inst_res = adb.install_apk(
                serial, apk.path,
                allow_downgrade=allow_downgrade,
                on_line=lambda ln: GLib.idle_add(self._log, ln),
            )
            GLib.idle_add(self._finish_work, inst_res, app.package, apk.path, app.title, app.is_watchface)

        threading.Thread(target=worker, daemon=True).start()

    def _update_all(self):
        if self.busy or not self.device or self.device.state != 'device':
            return
        queue = [app for app in self.apps if app.apk is not None]
        if not queue:
            return
        if len(queue) == 1:
            self._install_managed(queue[0])
            return
        serial = self.device.serial
        allow_downgrade = self.downgrade_toggle.get_active()
        self._begin_work(f'Updating {len(queue)} items on Pixel Watch 4…', 0.12, show_front=True)

        def worker():
            ok_count = 0
            last_fail = None
            for idx, app in enumerate(queue):
                frac = 0.15 + 0.80 * (idx / max(1, len(queue)))
                GLib.idle_add(self._set_work_progress, f'[{idx + 1}/{len(queue)}] Installing {app.title}…', frac)
                res = adb.install_apk(
                    serial, app.apk.path,
                    allow_downgrade=allow_downgrade,
                    on_line=lambda ln: GLib.idle_add(self._log, ln),
                )
                if res.ok:
                    ok_count += 1
                else:
                    last_fail = (res, app)
            if last_fail is None:
                final = adb.ActionResult(ok=True, message=f'Updated {ok_count} of {len(queue)} items.')
                GLib.idle_add(self._finish_work, final, None, None, 'Watchfaces', True)
            else:
                res, failed = last_fail
                GLib.idle_add(self._finish_work, res, failed.package, failed.apk.path, failed.title, failed.is_watchface)

        threading.Thread(target=worker, daemon=True).start()

    def _launch_app(self, package, title):
        if self.busy or not self.device or self.device.state != 'device':
            return
        serial = self.device.serial

        def worker():
            res = adb.launch_package(serial, package, on_line=lambda ln: GLib.idle_add(self._log, ln))
            GLib.idle_add(self.status_label.set_text, f'Opened on Watch: {title}' if res.ok else res.message)

        threading.Thread(target=worker, daemon=True).start()

    def _open_settings(self, target, package=None):
        if self.busy or not self.device or self.device.state != 'device':
            self.status_label.set_text('Connect Google Pixel Watch 4 over Wi-Fi ADB first.')
            return
        serial = self.device.serial

        def worker():
            res = adb.open_watch_settings(serial, target, package=package, on_line=lambda ln: GLib.idle_add(self._log, ln))
            GLib.idle_add(self.status_label.set_text, res.message)

        threading.Thread(target=worker, daemon=True).start()

    def _reconnect_adb(self):
        if self.busy:
            return

        def worker():
            res = adb.reconnect_offline(on_line=lambda ln: GLib.idle_add(self._log, ln))
            GLib.idle_add(self.status_label.set_text, res.message)
            GLib.idle_add(self._poll_once, True)

        threading.Thread(target=worker, daemon=True).start()


def main(argv=None):
    app = PixelWatchUpdaterApp()
    return app.run(argv if argv is not None else sys.argv)


if __name__ == '__main__':
    raise SystemExit(main())
