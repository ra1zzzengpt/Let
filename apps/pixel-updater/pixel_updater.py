#!/usr/bin/env python3
"""Let Pixel Updater — wired APK updater for Google Pixel 10 Pro with interactive 3D studio view."""
import datetime as dt
import json
import math
import os
from pathlib import Path
import sys
import threading

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import adb_backend as adb
import apk_catalog as catalog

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
    'Jade': '#a3b49f',
    'Obsidian': '#26282c',
    'Porcelain': '#dcd8ce',
    'Moonstone': '#7a8797',
    'Theme': None,
}

PERM_LABELS = {
    'overlay': 'Поверх окон',
    'notifications': 'Медиа-доступ',
    'post_notifications': 'Уведомления',
    'dnd_access': 'Не беспокоить',
}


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
    script = str(HERE / 'pixel_updater.py').replace('\\', '\\\\').replace('"', '\\"')
    icon = REPO_ROOT / 'dots/hyprland/config/waybar/settings-logo.svg'
    entry = (
        '[Desktop Entry]\n'
        'Type=Application\n'
        'Name=Let Pixel Updater\n'
        'Comment=Fast wired APK updater for Google Pixel 10 Pro\n'
        f'Exec=python3 "{script}"\n'
        f'Icon={icon if icon.is_file() else "phone"}\n'
        'Terminal=false\n'
        'Categories=Utility;Development;\n'
        'StartupWMClass=local.homelet.PixelUpdater\n'
    )
    target = root / 'local.homelet.PixelUpdater.desktop'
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
from pixel_view import FINISHES, PixelStage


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


def draw_app_badge(widget, cr, kind, colors):
    """Draw crisp vector icons matching Let / App Activity design language."""
    w, h = widget.get_allocated_width(), widget.get_allocated_height()
    size = min(w, h)
    cx, cy = w / 2.0, h / 2.0
    _, surface, raised, accent, text, _muted = colors
    ar, ag, ab = hex_rgb(accent)
    sr, sg, sb = hex_rgb(surface)

    rounded_path(cr, (w - size) / 2, (h - size) / 2, size, size, size * 0.32)
    if kind == 'header':
        cr.set_source_rgba(ar, ag, ab, 0.16)
    else:
        cr.set_source_rgba(ar, ag, ab, 0.14)
    cr.fill()

    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_source_rgb(ar, ag, ab)

    if kind == 'header':
        # 4-point star sparkle matching App Activity's header emblem
        r_out = size * 0.28
        r_in = size * 0.09
        for i in range(8):
            ang = i * math.pi / 4.0 - math.pi / 2.0
            rad = r_out if i % 2 == 0 else r_in
            px, py = cx + rad * math.cos(ang), cy + rad * math.sin(ang)
            if i == 0:
                cr.move_to(px, py)
            else:
                cr.line_to(px, py)
        cr.close_path()
        cr.fill()
    elif kind == 'widgets':
        # 8-lobe flower clock emblem
        flower(cr, cx, cy, size * 0.30, 8, 0.0)
        cr.set_source_rgb(sr, sg, sb)
        cr.set_line_width(2.2)
        cr.move_to(cx, cy)
        cr.line_to(cx - size * 0.10, cy - size * 0.08)
        cr.move_to(cx, cy)
        cr.line_to(cx + size * 0.13, cy - size * 0.10)
        cr.stroke()
    elif kind == 'island':
        # Floating capsule pill with active camera dot + eq bars
        pw, ph = size * 0.64, size * 0.28
        rounded_path(cr, cx - pw / 2, cy - ph / 2, pw, ph, ph / 2)
        cr.fill()
        cr.set_source_rgb(sr, sg, sb)
        cr.arc(cx - pw * 0.24, cy, ph * 0.24, 0, math.tau)
        cr.fill()
        cr.set_line_width(1.8)
        for dx, lh in ((pw * 0.10, 0.22), (pw * 0.20, 0.34), (pw * 0.30, 0.18)):
            cr.move_to(cx + dx, cy - ph * lh)
            cr.line_to(cx + dx, cy + ph * lh)
        cr.stroke()
    else:
        # Generic APK cube/package icon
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


class PixelUpdaterApp(Gtk.Application):
    def __init__(self):
        super().__init__(
            application_id='local.homelet.PixelUpdater',
            flags=Gio.ApplicationFlags.FLAGS_NONE,
        )
        self.window = None
        self.palette_name = selected_palette()
        self.colors = PALETTES[self.palette_name]
        self.apps = []
        self.custom_apks = []
        self.selected_custom = None
        self.device = None
        self.details = None
        self.installed_map = {}  # package -> InstalledState
        self.adb_error = ''
        self.busy = False
        self.poll_timer = None
        self.closed = False
        self.pending_reinstall = None  # (app_or_apk_info, package, apk_path)
        self.current_tab = 'apps'
        self.current_pose = 'hero'
        self.current_finish = 'Obsidian'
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
        self.apps = catalog.discover_apps(REPO_ROOT)

        win = Gtk.ApplicationWindow(application=self, title='Pixel 10 Pro · Let Updater')
        self.window = win
        win.set_wmclass('local.homelet.PixelUpdater', 'local.homelet.PixelUpdater')
        win.set_decorated(False)
        win.set_default_size(1120, 690)
        win.set_size_request(960, 620)
        visual = win.get_screen().get_rgba_visual()
        if visual:
            win.set_visual(visual)
        win.set_app_paintable(True)
        styled(win, 'pixel-window')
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

        win.show_all()
        self.notice_box.hide()
        self.progress_bar.hide()
        self._render_apps()
        self._log('Let Pixel Updater готов. Подключите Google Pixel 10 Pro по USB-C.')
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
        emblem.connect('draw', lambda w, cr: draw_app_badge(w, cr, 'header', self.colors))
        left.pack_start(emblem, False, False, 0)

        titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        titles.set_valign(Gtk.Align.CENTER)
        title_row = Gtk.Box(spacing=10)
        title_row.pack_start(styled(Gtk.Label(label='Pixel 10 Pro', xalign=0), 'app-title'), False, False, 0)
        self.header_pill = styled(Gtk.Box(), 'studio-badge')
        self.header_pill_label = Gtk.Label(label='Поиск USB…')
        self.header_pill.pack_start(self.header_pill_label, False, False, 0)
        self.header_pill.set_valign(Gtk.Align.CENTER)
        title_row.pack_start(self.header_pill, False, False, 0)
        titles.pack_start(title_row, False, False, 0)

        self.header_sub = styled(Gtk.Label(label='Быстрое обновление LetWidgets, Let Island и APK по кабелю', xalign=0), 'app-subtitle')
        titles.pack_start(self.header_sub, False, False, 0)
        left.pack_start(titles, True, True, 0)
        bar.pack_start(drag_box, True, True, 0)

        refresh_btn = styled(Gtk.Button(label='Обновить'), 'icon-pill')
        refresh_btn.set_tooltip_text('Проверить подключение USB и версии на Pixel (F5)')
        refresh_btn.connect('clicked', lambda *_: self._poll_once(force=True))
        bar.pack_start(refresh_btn, False, False, 0)

        close_btn = styled(Gtk.Button(label='×'), 'close-btn')
        close_btn.set_tooltip_text('Закрыть (Esc)')
        close_btn.connect('clicked', lambda *_: self.window.destroy())
        bar.pack_start(close_btn, False, False, 0)
        return bar

    def _build_left_studio(self):
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        col.set_size_request(384, -1)

        card = styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10), 'studio-card')
        col.pack_start(card, True, True, 0)

        top = Gtk.Box(spacing=8)
        self.model_title = styled(Gtk.Label(label='Google Pixel 10 Pro', xalign=0), 'studio-caption')
        top.pack_start(self.model_title, True, True, 0)
        self.stage_badge = styled(Gtk.Box(), 'studio-badge')
        self.stage_badge_label = Gtk.Label(label='USB-C')
        self.stage_badge.pack_start(self.stage_badge_label, False, False, 0)
        top.pack_start(self.stage_badge, False, False, 0)
        card.pack_start(top, False, False, 0)

        self.stage = PixelStage(width=352, height=404)
        card.pack_start(self.stage, True, True, 0)

        # Camera pose preset pills (matching App Activity's Grid/Bars/Line switcher)
        pose_tabs = styled(Gtk.Box(homogeneous=True, spacing=3), 'pill-tabs')
        self.pose_buttons = {}
        for key, text in (('hero', 'Сзади'), ('front', 'Экран'), ('camera', 'Камеры'), ('usbc', 'USB-C')):
            btn = Gtk.Button(label=text)
            btn.connect('clicked', lambda _, k=key: self._select_pose(k))
            pose_tabs.pack_start(btn, True, True, 0)
            self.pose_buttons[key] = btn
        set_selected(self.pose_buttons, self.current_pose)
        card.pack_start(pose_tabs, False, False, 0)

        # Authentic Pixel 10 Pro finish chips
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

        hint = styled(Gtk.Label(label='Потяните модель для вращения · Колёсико — масштаб'), 'hint-text')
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

    def _build_right_panel(self):
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)

        # 4 Hero Stat Cards (first card accented just like App Activity!)
        stats = Gtk.Box(homogeneous=True, spacing=10)
        self.stat_status_val, self.stat_status_sub = self._make_stat(stats, 'Не подключён', 'Подключите USB', hero=True)
        self.stat_batt_val, self.stat_batt_sub = self._make_stat(stats, '—', 'Заряд батареи')
        self.stat_updates_val, self.stat_updates_sub = self._make_stat(stats, '0', 'Обновлений готово')
        self.stat_installed_val, self.stat_installed_sub = self._make_stat(stats, '0 / 2', 'Установлено')
        panel.pack_start(stats, False, False, 0)

        # Toolbar: Mode switcher + Update All primary button
        toolbar = Gtk.Box(spacing=10)
        tabs = styled(Gtk.Box(homogeneous=True, spacing=3), 'pill-tabs')
        self.tab_buttons = {}
        for key, title in (('apps', 'Приложения'), ('custom', 'Свой APK'), ('log', 'Журнал')):
            btn = Gtk.Button(label=title)
            btn.connect('clicked', lambda _, k=key: self._select_tab(k))
            tabs.pack_start(btn, True, True, 0)
            self.tab_buttons[key] = btn
        set_selected(self.tab_buttons, self.current_tab)
        toolbar.pack_start(tabs, False, False, 0)

        toolbar.pack_start(Gtk.Box(), True, True, 0)

        self.update_all_btn = styled(Gtk.Button(label='Обновить всё'), 'primary-btn')
        self.update_all_btn.set_tooltip_text('Установить или обновить все готовые Let-приложения на Pixel 10 Pro')
        self.update_all_btn.connect('clicked', lambda *_: self._update_all())
        toolbar.pack_start(self.update_all_btn, False, False, 0)
        panel.pack_start(toolbar, False, False, 0)

        # Contextual attention banner (hidden when not needed)
        self.notice_box = styled(Gtk.Box(spacing=12), 'notice-card')
        self.notice_box.set_no_show_all(True)
        notice_texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.notice_title = styled(Gtk.Label(label='', xalign=0), 'notice-title')
        self.notice_body = styled(Gtk.Label(label='', xalign=0, wrap=True), 'notice-body')
        self.notice_body.set_max_width_chars(56)
        notice_texts.pack_start(self.notice_title, False, False, 0)
        notice_texts.pack_start(self.notice_body, False, False, 0)
        self.notice_box.pack_start(notice_texts, True, True, 0)
        self.notice_action_btn = styled(Gtk.Button(label='Действие'), 'primary-btn', 'card-action')
        self.notice_action_btn.set_valign(Gtk.Align.CENTER)
        self.notice_action_btn.connect('clicked', self._on_notice_action)
        self.notice_box.pack_start(self.notice_action_btn, False, False, 0)
        self.notice_dismiss_btn = styled(Gtk.Button(label='×'), 'card-action')
        self.notice_dismiss_btn.set_valign(Gtk.Align.CENTER)
        self.notice_dismiss_btn.connect('clicked', lambda *_: self._clear_notice())
        self.notice_box.pack_start(self.notice_dismiss_btn, False, False, 0)
        self._notice_callback = None
        panel.pack_start(self.notice_box, False, False, 0)

        # Content stack for the 3 tabs
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(150)
        self.stack.add_named(self._build_apps_tab(), 'apps')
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

    def _build_custom_tab(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)

        drop = styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10), 'drop-card')
        drop.drag_dest_set(
            Gtk.DestDefaults.ALL,
            [Gtk.TargetEntry.new('text/uri-list', 0, 0)],
            Gdk.DragAction.COPY,
        )
        drop.connect('drag-data-received', self._on_apk_dropped)

        drop.pack_start(styled(Gtk.Label(label='Установка любого APK на Pixel 10 Pro', xalign=0.5), 'app-name'), False, False, 0)
        drop.pack_start(
            styled(Gtk.Label(label='Перетащите файл .apk сюда или выберите вручную — пакет и версия определятся автоматически', xalign=0.5, wrap=True), 'app-meta'),
            False, False, 0,
        )
        pick_btn = styled(Gtk.Button(label='Выбрать .apk файл…'), 'primary-btn')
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
        controls.pack_start(styled(Gtk.Label(label='Вывод ADB и сборки APK', xalign=0), 'app-meta'), True, True, 0)

        dev_btn = styled(Gtk.Button(label='Для разработчиков на Pixel'), 'card-action')
        dev_btn.connect('clicked', lambda *_: self._open_settings('dev_options'))
        controls.pack_start(dev_btn, False, False, 0)

        reconn_btn = styled(Gtk.Button(label='Переподключить ADB'), 'card-action')
        reconn_btn.connect('clicked', lambda *_: self._reconnect_adb())
        controls.pack_start(reconn_btn, False, False, 0)

        clear_btn = styled(Gtk.Button(label='Очистить'), 'card-action')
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
        self.status_label = styled(Gtk.Label(label='Готово к подключению Google Pixel 10 Pro', xalign=0), 'hint-text')
        self.status_label.set_ellipsize(Pango.EllipsizeMode.END)
        left.pack_start(self.status_label, False, False, 0)

        self.progress_bar = Gtk.ProgressBar()
        self.progress_bar.set_no_show_all(True)
        left.pack_start(self.progress_bar, False, False, 0)
        footer.pack_start(left, True, True, 0)

        self.auto_launch_toggle = styled(Gtk.ToggleButton(label='Открывать после установки'), 'toggle-chip')
        self.auto_launch_toggle.set_active(True)
        footer.pack_start(self.auto_launch_toggle, False, False, 0)

        self.downgrade_toggle = styled(Gtk.ToggleButton(label='Даунгрейд (-d)'), 'toggle-chip')
        self.downgrade_toggle.set_tooltip_text('Разрешить установку более старого versionCode поверх нового')
        footer.pack_start(self.downgrade_toggle, False, False, 0)

        return footer

    def _select_tab(self, key):
        self.current_tab = key
        set_selected(self.tab_buttons, key)
        self.stack.set_visible_child_name(key)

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
            cb = self._notice_callback
            cb()

    # ===== Background USB & Package Polling =====

    def _schedule_poll(self, seconds=3):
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
            self._schedule_poll(3)
            return False

        tracked = [app for app in self.apps]
        custom = self.selected_custom

        def worker():
            devices, err = adb.list_devices()
            chosen = adb.choose_preferred_device(devices or [])
            details = None
            installed = {}
            if chosen and chosen.state == 'device':
                details = adb.query_device_info(chosen.serial)
                for app in tracked:
                    installed[app.package] = adb.query_package(chosen.serial, app.package, app.permissions)
                if custom and custom.package not in installed:
                    installed[custom.package] = adb.query_package(chosen.serial, custom.package, ())
            refreshed_apps = catalog.discover_apps(REPO_ROOT)
            GLib.idle_add(self._apply_poll, chosen, details, installed, err, refreshed_apps)

        threading.Thread(target=worker, daemon=True).start()
        return False

    def _apply_poll(self, chosen, details, installed, err, refreshed_apps):
        if self.closed:
            return False
        prev_state = self.device.state if self.device else None
        self.apps = refreshed_apps
        self.device = chosen
        self.details = details
        self.installed_map = installed
        self.adb_error = err or ''

        # Update 3D phone live OLED state (only when not mid-install/build)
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
        self._render_custom_detail()
        self._schedule_poll(3)
        return False

    def _update_header_and_stats(self):
        connected = bool(self.device and self.device.state == 'device')
        unauth = bool(self.device and self.device.state == 'unauthorized')
        offline = bool(self.device and self.device.state == 'offline')

        if self.adb_error:
            self.header_pill_label.set_text('Нет ADB')
            self.stat_status_val.set_text('Нет ADB')
            self.stat_status_sub.set_text('android-tools')
            self._show_notice('ADB не найден', self.adb_error)
        elif connected and self.details:
            model = self.details.model or 'Google Pixel 10 Pro'
            and_ver = f'Android {self.details.android_version}' if self.details.android_version else 'USB-отладка'
            self.model_title.set_text(model)
            self.header_pill_label.set_text(f'USB · {and_ver}')
            self.stage_badge_label.set_text('Подключён')
            self.stat_status_val.set_text('Подключён')
            self.stat_status_sub.set_text(model)
            if self.details.battery_level is not None:
                self.stat_batt_val.set_text(f'{self.details.battery_level}%')
                self.stat_batt_sub.set_text('Заряжается по USB' if self.details.charging else 'Батарея Pixel')
            else:
                self.stat_batt_val.set_text('—')
                self.stat_batt_sub.set_text('Батарея')
            if not self.pending_reinstall and not self.busy:
                self._clear_notice()
        elif unauth:
            self.header_pill_label.set_text('Подтвердите на Pixel')
            self.stage_badge_label.set_text('Ждёт экран')
            self.stat_status_val.set_text('Подтвердите')
            self.stat_status_sub.set_text('Разрешите USB-отладку')
            self.stat_batt_val.set_text('—')
            self.stat_batt_sub.set_text('Ожидание доступа')
            self._show_notice(
                'Подтвердите подключение на Google Pixel 10 Pro',
                'Разблокируйте телефон и нажмите «Разрешить» в окне отладки по USB (можно отметить «Всегда разрешать с этого компьютера»).',
                'Проверить',
                lambda: self._poll_once(force=True),
            )
        elif offline:
            self.header_pill_label.set_text('USB offline')
            self.stage_badge_label.set_text('Offline')
            self.stat_status_val.set_text('Offline')
            self.stat_status_sub.set_text('Переподключите кабель')
            self.stat_batt_val.set_text('—')
            self._show_notice(
                'Pixel 10 Pro в состоянии offline',
                'Переподключите USB-C кабель или сбросьте соединение ADB.',
                'Переподключить ADB',
                self._reconnect_adb,
            )
        else:
            self.model_title.set_text('Google Pixel 10 Pro')
            self.header_pill_label.set_text('Ожидание USB')
            self.stage_badge_label.set_text('Не подключён')
            self.stat_status_val.set_text('Не подключён')
            self.stat_status_sub.set_text('Подключите USB-C')
            self.stat_batt_val.set_text('—')
            self.stat_batt_sub.set_text('Заряд батареи')
            if not self.pending_reinstall:
                self._clear_notice()

        # App stats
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
        self.stat_updates_sub.set_text('К обновлению' if connected else 'Локальных APK')
        self.stat_installed_val.set_text(f'{installed_count} / {len(self.apps)}' if connected else f'— / {len(self.apps)}')
        self.stat_installed_sub.set_text('На Pixel 10 Pro')
        self.update_all_btn.set_sensitive(connected and not self.busy and any(app.apk is not None for app in self.apps))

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

            # Row 1: Icon + Title/Package + Status Pill
            top = Gtk.Box(spacing=12)
            badge = Gtk.DrawingArea()
            badge.set_size_request(40, 40)
            badge.connect('draw', lambda w, cr, k=app.icon_kind: draw_app_badge(w, cr, k, self.colors))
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

            # Row 2: Version details (Phone vs Local APK vs Repo Source)
            parts = []
            if connected:
                if inst and inst.installed:
                    vc = f' ({inst.version_code})' if inst.version_code is not None else ''
                    parts.append(f'На Pixel: v{inst.version_name}{vc}')
                else:
                    parts.append('На Pixel: не установлено')
            if app.apk:
                vc = f' ({app.apk.version_code})' if app.apk.version_code is not None else ''
                parts.append(f'APK: v{app.apk.version_name}{vc} · {catalog.format_size(app.apk.size_bytes)}')
            else:
                parts.append('Локальный APK отсутствует')
            if app.source_version_name and (
                not app.apk or app.source_version_code != app.apk.version_code
            ):
                parts.append(f'Исходник: v{app.source_version_name} ({app.source_version_code})')
            card.pack_start(styled(Gtk.Label(label='  ·  '.join(parts), xalign=0, wrap=True), 'app-meta'), False, False, 0)

            # Row 3: Interactive permission chips when app is installed on Pixel
            if connected and inst and inst.installed and app.permissions:
                perm_row = Gtk.Box(spacing=6)
                perm_row.pack_start(styled(Gtk.Label(label='Права на Pixel:', xalign=0), 'hint-text'), False, False, 0)
                for perm_key in app.permissions:
                    granted = inst.permissions.get(perm_key)
                    mark = ' ✓' if granted is True else ' !' if granted is False else ''
                    btn = styled(Gtk.Button(label=PERM_LABELS.get(perm_key, perm_key) + mark), 'perm-chip')
                    if granted is True:
                        styled(btn, 'perm-ok')
                    elif granted is False:
                        styled(btn, 'perm-missing')
                    btn.set_tooltip_text('Открыть это разрешение прямо на экране Pixel 10 Pro')
                    btn.set_sensitive(not self.busy)
                    btn.connect('clicked', lambda _, pk=perm_key, pkg=app.package: self._open_settings(pk, pkg))
                    perm_row.pack_start(btn, False, False, 0)
                card.pack_start(perm_row, False, False, 0)

            # Row 4: Action buttons
            actions = Gtk.Box(spacing=8)
            primary_btn = styled(Gtk.Button(label=action_label), 'card-action')
            if state_code in ('update_ready', 'not_installed', 'source_newer'):
                styled(primary_btn, 'primary-btn')
            else:
                styled(primary_btn, 'tonal-btn')
            if state_code in ('no_apk', 'source_newer'):
                primary_btn.set_sensitive(not self.busy)
                primary_btn.connect('clicked', lambda _, a=app: self._build_and_install(a, install_after=connected))
            else:
                primary_btn.set_sensitive(connected and not self.busy and app.apk is not None)
                primary_btn.connect('clicked', lambda _, a=app: self._install_managed(a))
            actions.pack_start(primary_btn, False, False, 0)

            build_btn = styled(Gtk.Button(label='Собрать и обновить' if connected else 'Собрать APK'), 'card-action')
            build_btn.set_sensitive(not self.busy)
            if app.build_note:
                build_btn.set_tooltip_text(app.build_note)
            build_btn.connect('clicked', lambda _, a=app: self._build_and_install(a, install_after=connected))
            actions.pack_start(build_btn, False, False, 0)

            if connected and inst and inst.installed:
                open_btn = styled(Gtk.Button(label='Открыть'), 'card-action')
                open_btn.set_sensitive(not self.busy)
                open_btn.connect('clicked', lambda _, a=app: self._launch_app(a.package, a.title))
                actions.pack_start(open_btn, False, False, 0)

                info_btn = styled(Gtk.Button(label='Настройки'), 'card-action')
                info_btn.set_tooltip_text('Открыть «О приложении» на Pixel 10 Pro')
                info_btn.set_sensitive(not self.busy)
                info_btn.connect('clicked', lambda _, pkg=app.package: self._open_settings('app_info', pkg))
                actions.pack_start(info_btn, False, False, 0)

            card.pack_start(actions, False, False, 0)
            self.apps_container.pack_start(card, False, False, 0)

        # Compact wired connection helper when Pixel is not plugged in yet
        if not connected and not self.device:
            guide = styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4), 'guide-card')
            guide.pack_start(styled(Gtk.Label(label='Как быстро подключить Google Pixel 10 Pro по кабелю', xalign=0), 'app-name'), False, False, 0)
            for step in (
                '1. На телефоне: Настройки → Система → Для разработчиков → включите «Отладка по USB».',
                '2. Подключите Pixel 10 Pro по USB-C кабелю к ПК.',
                '3. Подтвердите запрос «Разрешить отладку по USB» на экране телефона — список обновится сам.',
            ):
                guide.pack_start(styled(Gtk.Label(label=step, xalign=0, wrap=True), 'hint-text'), False, False, 0)
            self.apps_container.pack_start(guide, False, False, 0)

        self.apps_container.show_all()

    # ===== Custom APK Tab =====

    def _choose_custom_apk(self, *_):
        dialog = Gtk.FileChooserDialog(
            title='Выберите APK файл',
            parent=self.window,
            action=Gtk.FileChooserAction.OPEN,
        )
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, 'Выбрать', Gtk.ResponseType.OK)
        flt = Gtk.FileFilter()
        flt.set_name('Android APK (*.apk)')
        flt.add_pattern('*.apk')
        dialog.add_filter(flt)
        dialog.set_current_folder(str(REPO_ROOT / 'apps/android'))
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
            self._show_notice('Некорректный APK', f'Не удалось прочитать AndroidManifest.xml из {path.name}')
            return
        self.selected_custom = info
        if all(item.path != info.path for item in self.custom_apks):
            self.custom_apks.insert(0, info)
            del self.custom_apks[5:]
        self._log(f'Выбран APK: {info.path.name} ({info.package} v{info.version_name})')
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
            badge.connect('draw', lambda w, cr: draw_app_badge(w, cr, 'custom', self.colors))
            top.pack_start(badge, False, False, 0)
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            col.pack_start(styled(Gtk.Label(label=info.label or info.path.stem, xalign=0), 'app-name'), False, False, 0)
            col.pack_start(styled(Gtk.Label(label=f'{info.package} · {info.path.name}', xalign=0), 'app-pkg'), False, False, 0)
            top.pack_start(col, True, True, 0)
            vc = f' ({info.version_code})' if info.version_code is not None else ''
            pill = styled(Gtk.Box(), 'status-pill', 'pill-accent')
            pill.set_valign(Gtk.Align.START)
            pill.pack_start(Gtk.Label(label=f'v{info.version_name}{vc}'), False, False, 0)
            top.pack_start(pill, False, False, 0)
            card.pack_start(top, False, False, 0)

            meta = f'Размер: {catalog.format_size(info.size_bytes)}'
            if connected:
                if inst and inst.installed:
                    meta += f'  ·  На Pixel: v{inst.version_name} ({inst.version_code})'
                else:
                    meta += '  ·  На Pixel не установлено'
            card.pack_start(styled(Gtk.Label(label=meta, xalign=0), 'app-meta'), False, False, 0)

            actions = Gtk.Box(spacing=8)
            inst_btn = styled(Gtk.Button(label='Установить на Pixel'), 'primary-btn', 'card-action')
            inst_btn.set_sensitive(connected and not self.busy)
            inst_btn.connect('clicked', lambda _, ap=info: self._install_apk_file(ap.path, ap.package, ap.label or ap.path.stem))
            actions.pack_start(inst_btn, False, False, 0)

            if connected and inst and inst.installed:
                open_btn = styled(Gtk.Button(label='Открыть'), 'card-action')
                open_btn.set_sensitive(not self.busy)
                open_btn.connect('clicked', lambda _, ap=info: self._launch_app(ap.package, ap.label))
                actions.pack_start(open_btn, False, False, 0)

                perm_btn = styled(Gtk.Button(label='О приложении'), 'card-action')
                perm_btn.set_sensitive(not self.busy)
                perm_btn.connect('clicked', lambda _, pkg=info.package: self._open_settings('app_info', pkg))
                actions.pack_start(perm_btn, False, False, 0)

            card.pack_start(actions, False, False, 0)
            self.custom_detail_box.pack_start(card, False, False, 0)
        self.custom_detail_box.show_all()

    # ===== Actions (Worker Threads -> GLib.idle_add) =====

    def _begin_work(self, status_text, progress=0.18, show_front=False):
        self.busy = True
        self.pending_reinstall = None
        self.status_label.set_text(status_text)
        self.progress_bar.set_fraction(progress)
        self.progress_bar.show()
        self.stage.view.set_device_state(3.0, progress)
        if show_front:
            self._select_pose('front')
        self._render_apps()
        self._render_custom_detail()
        self.update_all_btn.set_sensitive(False)

    def _set_work_progress(self, status_text, fraction):
        if self.closed:
            return False
        self.status_label.set_text(status_text)
        self.progress_bar.set_fraction(max(0.0, min(1.0, fraction)))
        self.stage.view.set_device_state(3.0, fraction)
        return False

    def _finish_work(self, result, package=None, apk_path=None, title=''):
        if self.closed:
            return False
        self.busy = False
        self.progress_bar.hide()
        self.status_label.set_text(result.message)

        if result.ok:
            self.stage.view.set_device_state(4.0, 1.0)
            self._clear_notice()
            GLib.timeout_add_seconds(3, self._return_to_idle_screen)
        elif result.needs_reinstall and package and apk_path:
            self.stage.view.set_device_state(2.0)
            self.pending_reinstall = (package, apk_path, title)
            self._show_notice(
                f'Конфликт подписи: {title}',
                result.message,
                'Переустановить с заменой',
                self._confirm_reinstall,
            )
        elif result.needs_phone_confirm:
            self.stage.view.set_device_state(2.0)
            self._select_pose('front')
            self._show_notice('Требуется подтверждение на Pixel 10 Pro', result.message)
        elif result.needs_downgrade:
            self.stage.view.set_device_state(1.0)
            self._show_notice(
                'На Pixel установлена более новая версия',
                result.message,
                'Включить -d и повторить',
                lambda: self._enable_downgrade_and_retry(apk_path, package, title),
            )
        else:
            self.stage.view.set_device_state(1.0 if (self.device and self.device.state == 'device') else 0.0)
            self._show_notice('Ошибка операции', result.message)

        self._poll_once(force=True)
        return False

    def _return_to_idle_screen(self):
        if not self.closed and not self.busy and self.device and self.device.state == 'device':
            self.stage.view.set_device_state(1.0)
        return False

    def _enable_downgrade_and_retry(self, apk_path, package, title):
        self.downgrade_toggle.set_active(True)
        self._clear_notice()
        if apk_path and package:
            self._install_apk_file(apk_path, package, title)

    def _confirm_reinstall(self):
        if not self.pending_reinstall or not self.device or self.busy:
            return
        package, apk_path, title = self.pending_reinstall
        serial = self.device.serial
        auto_launch = self.auto_launch_toggle.get_active()
        self._clear_notice()
        self._begin_work(f'Переустановка {title} с новой подписью…', 0.25, show_front=True)

        def worker():
            GLib.idle_add(self._log, f'Удаление старой подписи {package}…')
            un = adb.uninstall_package(serial, package, on_line=lambda ln: GLib.idle_add(self._log, ln))
            if not un.ok:
                GLib.idle_add(self._finish_work, un, package, apk_path, title)
                return
            GLib.idle_add(self._set_work_progress, f'Установка {title} на Pixel…', 0.65)
            res = adb.install_apk(serial, apk_path, allow_downgrade=True, on_line=lambda ln: GLib.idle_add(self._log, ln))
            if res.ok and auto_launch:
                adb.launch_package(serial, package, on_line=lambda ln: GLib.idle_add(self._log, ln))
            GLib.idle_add(self._finish_work, res, package, apk_path, title)

        threading.Thread(target=worker, daemon=True).start()

    def _install_managed(self, app):
        if not app.apk:
            return
        self._install_apk_file(app.apk.path, app.package, app.title)

    def _install_apk_file(self, apk_path, package, title):
        if self.busy or not self.device or self.device.state != 'device':
            return
        serial = self.device.serial
        allow_downgrade = self.downgrade_toggle.get_active()
        auto_launch = self.auto_launch_toggle.get_active()
        self._begin_work(f'Установка {title} на Pixel 10 Pro… (подтвердите на экране, если появится запрос)', 0.35, show_front=True)

        def worker():
            GLib.idle_add(self._log, f'Установка {title} ({apk_path.name}) → {serial}')
            res = adb.install_apk(
                serial, apk_path,
                allow_downgrade=allow_downgrade,
                on_line=lambda ln: GLib.idle_add(self._log, ln),
            )
            if res.ok:
                GLib.idle_add(self._set_work_progress, f'{title} установлен!', 0.92)
                if auto_launch:
                    adb.launch_package(serial, package, on_line=lambda ln: GLib.idle_add(self._log, ln))
            GLib.idle_add(self._finish_work, res, package, apk_path, title)

        threading.Thread(target=worker, daemon=True).start()

    def _build_and_install(self, app, install_after=True):
        if self.busy:
            return
        serial = self.device.serial if (self.device and self.device.state == 'device') else None
        allow_downgrade = self.downgrade_toggle.get_active()
        auto_launch = self.auto_launch_toggle.get_active()
        self._begin_work(f'Сборка {app.title}…', 0.22, show_front=install_after)

        def worker():
            GLib.idle_add(self._log, f'Запуск сборки {app.title}…')
            build_res = adb.run_build(app.build_cmd, app.project_dir, on_line=lambda ln: GLib.idle_add(self._log, ln))
            if not build_res.ok:
                GLib.idle_add(self._finish_work, build_res, app.package, None, app.title)
                return
            refreshed = next((a for a in catalog.discover_apps(REPO_ROOT) if a.key == app.key), None)
            apk = refreshed.apk if refreshed else app.apk
            if not install_after or not serial or not apk:
                GLib.idle_add(self._finish_work, build_res, app.package, apk.path if apk else None, app.title)
                return
            GLib.idle_add(self._set_work_progress, f'Установка собранного {app.title} на Pixel…', 0.68)
            inst_res = adb.install_apk(
                serial, apk.path,
                allow_downgrade=allow_downgrade,
                on_line=lambda ln: GLib.idle_add(self._log, ln),
            )
            if inst_res.ok and auto_launch:
                adb.launch_package(serial, app.package, on_line=lambda ln: GLib.idle_add(self._log, ln))
            GLib.idle_add(self._finish_work, inst_res, app.package, apk.path, app.title)

        threading.Thread(target=worker, daemon=True).start()

    def _update_all(self):
        if self.busy or not self.device or self.device.state != 'device':
            return
        queue = [app for app in self.apps if app.apk is not None]
        if not queue:
            return
        serial = self.device.serial
        allow_downgrade = self.downgrade_toggle.get_active()
        self._begin_work(f'Обновление {len(queue)} приложений на Pixel 10 Pro…', 0.12, show_front=True)

        def worker():
            ok_count = 0
            last_fail = None
            for idx, app in enumerate(queue):
                frac = 0.15 + 0.80 * (idx / max(1, len(queue)))
                GLib.idle_add(self._set_work_progress, f'[{idx + 1}/{len(queue)}] Установка {app.title}…', frac)
                GLib.idle_add(self._log, f'Пакетное обновление: {app.title} ({app.apk.path.name})')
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
                final = adb.ActionResult(ok=True, message=f'Обновлено приложений: {ok_count} из {len(queue)}.')
                GLib.idle_add(self._finish_work, final)
            else:
                res, failed_app = last_fail
                GLib.idle_add(self._finish_work, res, failed_app.package, failed_app.apk.path, failed_app.title)

        threading.Thread(target=worker, daemon=True).start()

    def _launch_app(self, package, title):
        if self.busy or not self.device or self.device.state != 'device':
            return
        serial = self.device.serial

        def worker():
            res = adb.launch_package(serial, package, on_line=lambda ln: GLib.idle_add(self._log, ln))
            GLib.idle_add(self.status_label.set_text, f'Открыто на Pixel: {title}' if res.ok else res.message)

        threading.Thread(target=worker, daemon=True).start()

    def _open_settings(self, target, package=None):
        if self.busy or not self.device or self.device.state != 'device':
            self.status_label.set_text('Сначала подключите Google Pixel 10 Pro по USB.')
            return
        serial = self.device.serial

        def worker():
            res = adb.open_phone_settings(serial, target, package=package, on_line=lambda ln: GLib.idle_add(self._log, ln))
            GLib.idle_add(self._on_settings_opened, res)

        threading.Thread(target=worker, daemon=True).start()

    def _on_settings_opened(self, res):
        if self.closed:
            return False
        self.status_label.set_text(res.message)
        if res.ok:
            self.stage.view.set_device_state(2.0)
            GLib.timeout_add_seconds(4, self._return_to_idle_screen)
        return False

    def _reconnect_adb(self):
        if self.busy:
            return

        def worker():
            res = adb.reconnect_offline(on_line=lambda ln: GLib.idle_add(self._log, ln))
            GLib.idle_add(self.status_label.set_text, res.message)
            GLib.idle_add(self._poll_once, True)

        threading.Thread(target=worker, daemon=True).start()


def main(argv=None):
    app = PixelUpdaterApp()
    return app.run(argv if argv is not None else sys.argv)


if __name__ == '__main__':
    raise SystemExit(main())
