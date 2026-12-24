#!/usr/bin/env python3
"""Serpantinum-inspired edge-hover Quick Actions panel: Notes, Sketchpad, Tasks & Calc."""
import datetime as dt
import io
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time

import cairo
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('Pango', '1.0')
gi.require_foreign('cairo')
gi.require_version('GtkLayerShell', '0.1')
from gi.repository import Gdk, Gio, GLib, Gtk, GtkLayerShell as Layer, Pango

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / 'waybar'))

import palettes
import popup_position
import quick_actions_store as store
import typing_sound
from dashboard_ui import label, pack, styled
from material_surface import draw_surface

APP_ID = 'local.homelet.QuickActions'
PANEL_MARGIN = 12
SLIDE_IN_MS = 190
SLIDE_OUT_MS = 150

SWATCHES = (
    None,       # Active Let palette accent (resolved dynamically)
    '#f2f2f2',
    '#1b1b1b',
    '#7aa2f7',
    '#80cba1',
    '#e5c07b',
    '#f7768e',
    '#c6a0f6',
)
BRUSH_SIZES = (2, 4, 8, 14)

TOOL_META = (
    ('pen', 'Pen', 'Freehand smooth pen'),
    ('marker', 'Hi', 'Translucent highlighter'),
    ('line', '╱', 'Straight line'),
    ('arrow', '↗', 'Arrow'),
    ('rect', '▢', 'Rectangle'),
    ('oval', '○', 'Ellipse'),
    ('eraser', '⌫', 'Eraser (or right-click drag)'),
)

TAB_META = (
    ('notes', 'Notes'),
    ('draw', 'Draw'),
    ('tasks', 'Tasks'),
    ('calc', 'Calc'),
)

CSS = '''
window.qa-panel {
  background: @surface;
  border: 1px solid alpha(@primary, 0.24);
  border-radius: 26px;
}
window.qa-edge {
  background: transparent;
  border: none;
}
.qa-root {
  background: transparent;
}
.qa-tabs {
  background: @raised;
  border-radius: 18px;
  padding: 3px;
}
.qa-tabs button {
  background: transparent;
  border: none;
  border-radius: 14px;
  padding: 6px 11px;
  min-height: 22px;
  min-width: 0;
  color: @muted;
  font-weight: 500;
  transition: background-color 150ms ease, color 150ms ease;
}
.qa-tabs button:hover {
  background: alpha(@primary, 0.14);
  color: @text;
}
.qa-tabs button.active {
  background: @primary;
  color: @on_primary;
}
.qa-tabs button.active label {
  color: @on_primary;
  font-weight: bold;
}
.qa-icon-btn {
  background: @raised;
  border: 1px solid transparent;
  border-radius: 14px;
  min-width: 30px;
  min-height: 30px;
  padding: 0 8px;
  color: @text;
  transition: background-color 150ms ease, border-color 150ms ease;
}
.qa-icon-btn:hover {
  background: alpha(@primary, 0.20);
}
.qa-icon-btn.active {
  background: @primary;
  color: @on_primary;
}
.qa-icon-btn.active label {
  color: @on_primary;
}
.qa-pill {
  background: @raised;
  border: 1px solid transparent;
  border-radius: 14px;
  padding: 5px 10px;
  min-height: 24px;
  min-width: 0;
  color: @text;
  font-size: 12px;
}
.qa-pill:hover {
  background: alpha(@primary, 0.18);
}
.qa-pill.active {
  background: alpha(@primary, 0.22);
  border-color: alpha(@primary, 0.60);
  color: @primary;
}
.qa-pill.active label {
  color: @primary;
  font-weight: bold;
}
.qa-pill.primary {
  background: @primary;
  color: @on_primary;
}
.qa-pill.primary label {
  color: @on_primary;
  font-weight: bold;
}
.qa-pill:disabled, .qa-icon-btn:disabled {
  opacity: 0.38;
}
.qa-card {
  background: @raised;
  border-radius: 18px;
  padding: 10px;
}
.qa-note-scroll {
  background: @raised;
  border: 1px solid alpha(@text, 0.08);
  border-radius: 18px;
}
.qa-note-view, .qa-note-view text {
  background: transparent;
  color: @text;
  font-family: "Google Sans", "Noto Sans", sans-serif;
  font-size: 13.5px;
  caret-color: @primary;
}
.qa-note-view selection {
  background: alpha(@primary, 0.35);
  color: @text;
}
.qa-muted {
  color: @muted;
  font-size: 11px;
}
.qa-status {
  color: @primary;
  font-size: 11px;
  font-weight: 600;
}
.qa-canvas-frame {
  background: @raised;
  border: 1px solid alpha(@text, 0.10);
  border-radius: 18px;
}
.qa-tool-rail {
  background: @raised;
  border-radius: 16px;
  padding: 3px;
}
.qa-tool-btn {
  background: transparent;
  border: none;
  border-radius: 12px;
  padding: 4px 8px;
  min-width: 28px;
  min-height: 26px;
  color: @text;
  font-size: 12px;
}
.qa-tool-btn:hover {
  background: alpha(@primary, 0.16);
}
.qa-tool-btn.active {
  background: @primary;
  color: @on_primary;
}
.qa-tool-btn.active label {
  color: @on_primary;
  font-weight: bold;
}
.qa-swatch {
  border-radius: 999px;
  min-width: 20px;
  min-height: 20px;
  padding: 0;
  border: 2px solid transparent;
}
.qa-swatch.active {
  border-color: @text;
}
.qa-entry {
  background: @raised;
  color: @text;
  border: 1px solid alpha(@text, 0.14);
  border-radius: 14px;
  padding: 8px 12px;
}
.qa-entry:focus {
  border-color: @primary;
}
.qa-task-row {
  background: @raised;
  border-radius: 14px;
  padding: 7px 10px;
}
.qa-task-done {
  color: @muted;
}
.qa-calc-result {
  font-size: 28px;
  font-weight: bold;
  color: @primary;
  font-feature-settings: "tnum";
}
.qa-calc-key {
  background: @raised;
  border: none;
  border-radius: 14px;
  min-height: 36px;
  font-size: 14px;
  font-weight: 600;
  color: @text;
}
.qa-calc-key:hover {
  background: alpha(@primary, 0.18);
}
.qa-calc-key.op {
  background: alpha(@primary, 0.14);
  color: @primary;
}
.qa-calc-key.op label {
  color: @primary;
}
.qa-calc-key.eq {
  background: @primary;
  color: @on_primary;
}
.qa-calc-key.eq label {
  color: @on_primary;
}
.qa-calc-row {
  background: alpha(@raised, 0.72);
  border-radius: 12px;
  padding: 6px 10px;
}
.qa-calc-row:hover {
  background: alpha(@primary, 0.15);
}
scrolledwindow, viewport {
  background: transparent;
}
scrollbar trough {
  background: transparent;
}
scrollbar slider {
  background: alpha(@muted, 0.45);
  border-radius: 6px;
  min-width: 5px;
  min-height: 5px;
}
'''


def hex_rgb(value):
    clean = str(value or '#c5c5c5').lstrip('#')
    if len(clean) != 6:
        clean = 'c5c5c5'
    return tuple(int(clean[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def rounded_rect(cr, x, y, w, h, r):
    r = max(0.0, min(r, w / 2.0, h / 2.0))
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, math.pi * 1.5)
    cr.close_path()


def draw_stroke(cr, stroke):
    """Paint a single normalized stroke onto an ink Cairo context."""
    points = stroke.get('points') or []
    if not points:
        return
    tool = stroke.get('tool', 'pen')
    width = float(stroke.get('width', 3))
    r, g, b = hex_rgb(stroke.get('color', '#e3e3e3'))

    cr.save()
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    if tool == 'eraser':
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.set_source_rgba(0, 0, 0, 1)
        cr.set_line_width(max(8.0, width * 3.0))
    elif tool == 'marker':
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.set_source_rgba(r, g, b, 0.36)
        cr.set_line_width(max(6.0, width * 3.2))
    else:
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.set_source_rgba(r, g, b, 1.0)
        cr.set_line_width(width)

    if tool in ('pen', 'marker', 'eraser'):
        if len(points) == 1:
            x, y = points[0]
            cr.move_to(x, y)
            cr.line_to(x + 0.01, y + 0.01)
            cr.stroke()
        elif len(points) == 2:
            cr.move_to(*points[0])
            cr.line_to(*points[1])
            cr.stroke()
        else:
            cr.move_to(*points[0])
            for idx in range(1, len(points) - 1):
                x1, y1 = points[idx]
                x2, y2 = points[idx + 1]
                mx, my = (x1 + x2) * 0.5, (y1 + y2) * 0.5
                cr.curve_to(x1, y1, x1, y1, mx, my)
            cr.line_to(*points[-1])
            cr.stroke()
    elif tool == 'line':
        cr.move_to(*points[0])
        cr.line_to(*points[-1])
        cr.stroke()
    elif tool == 'arrow':
        x0, y0 = points[0]
        x1, y1 = points[-1]
        cr.move_to(x0, y0)
        cr.line_to(x1, y1)
        angle = math.atan2(y1 - y0, x1 - x0)
        head = min(math.hypot(x1 - x0, y1 - y0) * 0.45, width * 3.2 + 11.0)
        for offset in (-0.52, 0.52):
            cr.move_to(x1, y1)
            cr.line_to(x1 - head * math.cos(angle + offset), y1 - head * math.sin(angle + offset))
        cr.stroke()
    elif tool == 'rect':
        x0, y0 = points[0]
        x1, y1 = points[-1]
        left, top = min(x0, x1), min(y0, y1)
        w, h = abs(x1 - x0), abs(y1 - y0)
        if w > 0.5 or h > 0.5:
            rounded_rect(cr, left, top, w, h, min(8.0, w / 4.0, h / 4.0))
            cr.stroke()
    elif tool == 'oval':
        x0, y0 = points[0]
        x1, y1 = points[-1]
        left, top = min(x0, x1), min(y0, y1)
        w, h = abs(x1 - x0), abs(y1 - y0)
        if w > 0.5 and h > 0.5:
            cr.save()
            cr.translate(left + w / 2.0, top + h / 2.0)
            cr.scale(w / 2.0, h / 2.0)
            cr.arc(0, 0, 1.0, 0, math.tau)
            cr.restore()
            cr.stroke()
    cr.restore()


def paint_canvas_background(cr, width, height, colors, grid_mode='dots'):
    """Fill the sketchpad surface with the Let palette card tint and subtle guide grid."""
    bg = colors[2]
    muted = colors[5]
    cr.set_source_rgb(*hex_rgb(bg))
    cr.rectangle(0, 0, width, height)
    cr.fill()
    if grid_mode == 'plain':
        return
    r, g, b = hex_rgb(muted)
    step = 20
    if grid_mode == 'dots':
        cr.set_source_rgba(r, g, b, 0.22)
        for y in range(step, int(height), step):
            for x in range(step, int(width), step):
                cr.arc(x, y, 1.15, 0, math.tau)
                cr.fill()
    elif grid_mode == 'grid':
        cr.set_source_rgba(r, g, b, 0.11)
        cr.set_line_width(1.0)
        for x in range(step, int(width), step):
            cr.move_to(x + 0.5, 0)
            cr.line_to(x + 0.5, height)
        for y in range(step, int(height), step):
            cr.move_to(0, y + 0.5)
            cr.line_to(width, y + 0.5)
        cr.stroke()


def render_sketch_surface(strokes, width, height, colors, grid_mode='dots', live_stroke=None, scale=1):
    """Render background + transparent ink layer to a Cairo ImageSurface (for export or tests)."""
    width = max(1, int(width))
    height = max(1, int(height))
    scale = max(1, int(scale))
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, width * scale, height * scale)
    out.set_device_scale(scale, scale)
    cr = cairo.Context(out)
    paint_canvas_background(cr, width, height, colors, grid_mode)

    ink = cairo.ImageSurface(cairo.FORMAT_ARGB32, width * scale, height * scale)
    ink.set_device_scale(scale, scale)
    icr = cairo.Context(ink)
    for stroke in strokes:
        draw_stroke(icr, stroke)
    if live_stroke:
        draw_stroke(icr, live_stroke)

    cr.set_source_surface(ink, 0, 0)
    cr.paint()
    return out


def save_sketch_png(surface):
    pictures = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
    directory = (Path(pictures) if pictures else Path.home() / 'Pictures') / 'Sketches'
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / dt.datetime.now().strftime('Sketch-%Y%m%d-%H%M%S-%f.png')
    with path.open('xb') as stream:
        surface.write_to_png(stream)
    return path


def copy_png_bytes(surface):
    buf = io.BytesIO()
    surface.write_to_png(buf)
    subprocess.run(['wl-copy', '--type', 'image/png'], input=buf.getvalue(), check=True, timeout=6)


def copy_text(value):
    subprocess.run(['wl-copy'], input=str(value).encode('utf-8'), check=True, timeout=4)


def is_fullscreen_on(monitor_name=None):
    """Check Hyprland state off-thread so games/fullscreen apps aren't interrupted."""
    try:
        monitors = json.loads(subprocess.check_output(['hyprctl', '-j', 'monitors'], text=True, timeout=1))
        workspaces = json.loads(subprocess.check_output(['hyprctl', '-j', 'workspaces'], text=True, timeout=1))
    except (OSError, ValueError, subprocess.SubprocessError):
        return False
    ws_by_id = {ws.get('id'): ws for ws in workspaces if isinstance(ws, dict)}
    target = None
    if monitor_name:
        target = next((m for m in monitors if m.get('name') == monitor_name), None)
    if target is None:
        target = next((m for m in monitors if m.get('focused')), None)
    if not target:
        return False
    ws_id = (target.get('activeWorkspace') or {}).get('id')
    ws = ws_by_id.get(ws_id) or {}
    return bool(ws.get('hasfullscreen'))


def animations_enabled():
    return bool(typing_sound._settings().get('animations', True))


class EdgeTrigger:
    """Thin Serpantinum-style screen-edge hover sensor; zero heavy widgets at rest."""

    def __init__(self, app, name, monitor):
        self.app = app
        self.name = name
        self.monitor = monitor
        self.hovered = False
        self.dwell_timer = None
        self.checking = False

        self.window = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        self.window.set_title('Let Quick Actions Edge')
        self.window.set_decorated(False)
        self.window.set_accept_focus(False)
        self.window.set_app_paintable(True)
        self.window.get_style_context().add_class('qa-edge')
        visual = self.window.get_screen().get_rgba_visual()
        if visual:
            self.window.set_visual(visual)

        Layer.init_for_window(self.window)
        Layer.set_namespace(self.window, 'homelet-quick-actions-edge')
        Layer.set_monitor(self.window, monitor)
        Layer.set_layer(self.window, Layer.Layer.OVERLAY)
        Layer.set_keyboard_mode(self.window, Layer.KeyboardMode.NONE)
        Layer.set_exclusive_zone(self.window, 0)

        self.window.add_events(
            Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.BUTTON_PRESS_MASK
        )
        self.window.connect('draw', self.draw)
        self.window.connect('enter-notify-event', self.on_enter)
        self.window.connect('leave-notify-event', self.on_leave)
        self.window.connect('button-press-event', self.on_press)
        self.apply_settings()
        self.window.show_all()

    def apply_settings(self):
        cfg = self.app.settings
        edge = Layer.Edge.LEFT if cfg['edge'] == 'left' else Layer.Edge.RIGHT
        other = Layer.Edge.RIGHT if edge == Layer.Edge.LEFT else Layer.Edge.LEFT
        Layer.set_anchor(self.window, other, False)
        Layer.set_anchor(self.window, edge, True)
        Layer.set_margin(self.window, edge, 0)
        width = max(3, int(cfg['trigger_width']))
        height = int(cfg['trigger_height'])
        self.window.set_size_request(width, height)
        self.window.resize(width, height)
        self.window.queue_draw()

    def draw(self, widget, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)

        cfg = self.app.settings
        if not cfg['show_edge_indicator'] and not self.hovered:
            return True

        w = widget.get_allocated_width()
        h = widget.get_allocated_height()
        pill_w = min(w, 4.0 if self.hovered else 2.5)
        pill_h = max(24.0, h * (0.72 if self.hovered else 0.50))
        x = 0.0 if cfg['edge'] == 'left' else max(0.0, w - pill_w)
        y = (h - pill_h) / 2.0
        r, g, b = hex_rgb(self.app.colors[3])
        alpha = 0.88 if self.hovered else 0.34
        rounded_rect(cr, x, y, pill_w, pill_h, pill_w / 2.0)
        cr.set_source_rgba(r, g, b, alpha)
        cr.fill()
        return True

    def cancel_dwell(self):
        if self.dwell_timer is not None:
            GLib.source_remove(self.dwell_timer)
            self.dwell_timer = None

    def on_enter(self, *_):
        self.hovered = True
        self.window.queue_draw()
        if self.app.panel and self.app.panel.monitor == self.monitor:
            self.app.panel.cancel_hide()
            return False
        self.cancel_dwell()
        delay = int(self.app.settings['hover_delay_ms'])
        if delay <= 0:
            self.trigger_open()
        else:
            self.dwell_timer = GLib.timeout_add(delay, self.trigger_open)
        return False

    def on_leave(self, *_):
        self.hovered = False
        self.cancel_dwell()
        self.window.queue_draw()
        return False

    def on_press(self, *_):
        self.cancel_dwell()
        self.app.open_panel(self.monitor, self.name, from_hover=False)
        return True

    def trigger_open(self):
        self.dwell_timer = None
        if not self.hovered or not self.app.settings['enabled']:
            return False
        if not self.app.settings['disable_fullscreen']:
            self.app.open_panel(self.monitor, self.name, from_hover=True)
            return False
        if self.checking:
            return False
        self.checking = True

        def check():
            blocked = is_fullscreen_on(self.name)
            GLib.idle_add(self.finish_check, blocked)

        threading.Thread(target=check, daemon=True).start()
        return False

    def finish_check(self, blocked):
        self.checking = False
        if self.hovered and not blocked and self.app.settings['enabled']:
            self.app.open_panel(self.monitor, self.name, from_hover=True)
        return False

    def destroy(self):
        self.cancel_dwell()
        self.window.destroy()


class NotesView(Gtk.Box):
    """Multi-note scratchpad with instant switching and debounced atomic persistence."""

    def __init__(self, panel):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.panel = panel
        self.data = store.load_notes()
        self.save_timer = None
        self.loading = False

        strip_scroll = Gtk.ScrolledWindow()
        strip_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        strip_scroll.set_min_content_height(34)
        self.strip = Gtk.Box(spacing=6)
        strip_scroll.add(self.strip)
        pack(self, strip_scroll, False)

        scroll = styled(Gtk.ScrolledWindow(), 'qa-note-scroll')
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.view = styled(Gtk.TextView(), 'qa-note-view')
        self.view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.view.set_left_margin(12)
        self.view.set_right_margin(12)
        self.view.set_top_margin(10)
        self.view.set_bottom_margin(10)
        self.buffer = self.view.get_buffer()
        self.buffer.connect('changed', self.on_changed)
        scroll.add(self.view)
        pack(self, scroll, True)

        footer = pack(self, Gtk.Box(spacing=6), False)
        self.stats = label(footer, '', 'qa-muted', expand=True)
        self.copy_btn = styled(Gtk.Button(label='Copy'), 'qa-pill')
        self.copy_btn.set_tooltip_text('Copy note to clipboard')
        self.copy_btn.connect('clicked', self.copy_active)
        footer.pack_end(self.copy_btn, False, False, 0)
        self.del_btn = styled(Gtk.Button(label='Delete'), 'qa-pill')
        self.del_btn.set_tooltip_text('Delete current note')
        self.del_btn.connect('clicked', self.delete_active)
        footer.pack_end(self.del_btn, False, False, 0)

        self.rebuild_strip()
        self.load_active()

    def rebuild_strip(self):
        for child in self.strip.get_children():
            child.destroy()
        active_id = self.data['active']
        for idx, note in enumerate(self.data['items'], start=1):
            btn = styled(Gtk.Button(label=store.note_title(note, f'Note {idx}')), 'qa-pill')
            if note['id'] == active_id:
                btn.get_style_context().add_class('active')
            btn.connect('clicked', lambda _, nid=note['id']: self.select_note(nid))
            self.strip.pack_start(btn, False, False, 0)
        add_btn = styled(Gtk.Button(label='+'), 'qa-pill')
        add_btn.set_tooltip_text('New note')
        add_btn.connect('clicked', self.new_note)
        self.strip.pack_start(add_btn, False, False, 0)
        self.strip.show_all()

    def load_active(self):
        note = store.active_note(self.data)
        self.loading = True
        self.buffer.set_text(note['body'])
        self.loading = False
        self.update_stats(note['body'], saved=True)

    def select_note(self, note_id):
        self.flush()
        self.data['active'] = note_id
        self.data = store.save_notes(self.data)
        self.rebuild_strip()
        self.load_active()
        self.view.grab_focus()

    def new_note(self, *_):
        self.flush()
        store.create_note(self.data)
        self.data = store.save_notes(self.data)
        self.rebuild_strip()
        self.load_active()
        self.view.grab_focus()

    def delete_active(self, *_):
        self.flush()
        store.delete_note(self.data, self.data['active'])
        self.data = store.save_notes(self.data)
        self.rebuild_strip()
        self.load_active()

    def copy_active(self, *_):
        text = self.current_text()
        if not text:
            return
        try:
            copy_text(text)
            self.panel.flash('Copied note')
        except (OSError, subprocess.SubprocessError):
            self.panel.flash('Clipboard unavailable')

    def current_text(self):
        start, end = self.buffer.get_bounds()
        return self.buffer.get_text(start, end, True)

    def update_stats(self, text, saved=True):
        lines, words, chars = store.note_stats(text)
        state = 'Saved' if saved else 'Saving…'
        self.stats.set_text(f'{words} words · {chars} chars · {state}')

    def on_changed(self, *_):
        if self.loading:
            return
        text = self.current_text()
        note = store.active_note(self.data)
        note['body'] = text[:store.MAX_NOTE_CHARS]
        note['updated'] = time.time()
        self.update_stats(text, saved=False)
        if self.save_timer is not None:
            GLib.source_remove(self.save_timer)
        self.save_timer = GLib.timeout_add(300, self._commit)

    def _commit(self):
        self.save_timer = None
        self.data = store.save_notes(self.data)
        self.rebuild_strip()
        self.update_stats(self.current_text(), saved=True)
        return False

    def flush(self):
        if self.save_timer is not None:
            GLib.source_remove(self.save_timer)
            self.save_timer = None
            self.data = store.save_notes(self.data)


class SketchView(Gtk.Box):
    """Smooth Cairo vector sketchpad with multi-page persistence, eraser layer & PNG export."""

    def __init__(self, panel):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.panel = panel
        self.data = store.load_sketches()
        self.undone = {}
        self.tool = 'pen'
        self.brush = 4
        self.color = panel.app.colors[3]
        self.custom_color = None
        self.grid_mode = panel.app.settings['draw_grid']
        self.live_stroke = None
        self.dragging = False
        self.ink_surface = None
        self.ink_size = (0, 0, 1)

        # Tool rail
        tools_row = pack(self, styled(Gtk.Box(spacing=2), 'qa-tool-rail'), False)
        self.tool_buttons = {}
        for key, caption, tip in TOOL_META:
            btn = styled(Gtk.Button(label=caption), 'qa-tool-btn')
            btn.set_tooltip_text(tip)
            btn.connect('clicked', lambda _, t=key: self.select_tool(t))
            tools_row.pack_start(btn, True, True, 0)
            self.tool_buttons[key] = btn

        # Palette + brush + grid row
        style_row = pack(self, Gtk.Box(spacing=6), False)
        self.swatch_box = pack(style_row, Gtk.Box(spacing=4), False)
        self.swatch_buttons = []
        self.build_swatches()

        custom_btn = styled(Gtk.Button(label='●'), 'qa-tool-btn')
        custom_btn.set_tooltip_text('Custom ink color')
        custom_btn.connect('clicked', self.pick_color)
        style_row.pack_start(custom_btn, False, False, 0)

        size_box = styled(Gtk.Box(spacing=2), 'qa-tool-rail')
        self.size_buttons = {}
        for px, lbl in zip(BRUSH_SIZES, ('S', 'M', 'L', 'XL')):
            btn = styled(Gtk.Button(label=lbl), 'qa-tool-btn')
            btn.set_tooltip_text(f'{px} px stroke')
            btn.connect('clicked', lambda _, v=px: self.select_size(v))
            size_box.pack_start(btn, False, False, 0)
            self.size_buttons[px] = btn
        style_row.pack_end(size_box, False, False, 0)

        # Drawing surface
        frame = pack(self, styled(Gtk.EventBox(), 'qa-canvas-frame'), True)
        self.area = Gtk.DrawingArea()
        self.area.set_size_request(260, 220)
        self.area.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
        )
        self.area.connect('draw', self.on_draw)
        self.area.connect('button-press-event', self.on_press)
        self.area.connect('motion-notify-event', self.on_motion)
        self.area.connect('button-release-event', self.on_release)
        self.area.connect('realize', lambda a: a.get_window().set_cursor(
            Gdk.Cursor.new_from_name(a.get_display(), 'crosshair')))
        frame.add(self.area)

        # Bottom controls: pages, undo/redo, clear, grid, copy/save PNG
        bottom = pack(self, Gtk.Box(spacing=4), False)
        self.prev_btn = styled(Gtk.Button(label='‹'), 'qa-pill')
        self.prev_btn.set_tooltip_text('Previous sketch page')
        self.prev_btn.connect('clicked', lambda *_: self.step_page(-1))
        bottom.pack_start(self.prev_btn, False, False, 0)

        self.page_lbl = label(bottom, '1/1', 'qa-muted')
        self.page_lbl.set_margin_start(2)
        self.page_lbl.set_margin_end(2)

        self.next_btn = styled(Gtk.Button(label='›'), 'qa-pill')
        self.next_btn.set_tooltip_text('Next sketch page')
        self.next_btn.connect('clicked', lambda *_: self.step_page(1))
        bottom.pack_start(self.next_btn, False, False, 0)

        add_page = styled(Gtk.Button(label='+'), 'qa-pill')
        add_page.set_tooltip_text('New sketch page')
        add_page.connect('clicked', self.new_page)
        bottom.pack_start(add_page, False, False, 0)

        self.del_page_btn = styled(Gtk.Button(label='−'), 'qa-pill')
        self.del_page_btn.set_tooltip_text('Delete current sketch page')
        self.del_page_btn.connect('clicked', self.remove_page)
        bottom.pack_start(self.del_page_btn, False, False, 0)

        self.grid_btn = styled(Gtk.Button(label='Dots'), 'qa-pill')
        self.grid_btn.set_tooltip_text('Cycle canvas background (Dots / Grid / Plain)')
        self.grid_btn.connect('clicked', self.cycle_grid)
        bottom.pack_start(self.grid_btn, False, False, 0)

        self.save_btn = styled(Gtk.Button(label='Save'), 'qa-pill')
        self.save_btn.set_tooltip_text('Save PNG to ~/Pictures/Sketches')
        self.save_btn.connect('clicked', lambda *_: self.export(False))
        bottom.pack_end(self.save_btn, False, False, 0)

        self.copy_btn = styled(Gtk.Button(label='Copy'), 'qa-pill')
        self.copy_btn.get_style_context().add_class('primary')
        self.copy_btn.set_tooltip_text('Copy sketch PNG to clipboard')
        self.copy_btn.connect('clicked', lambda *_: self.export(True))
        bottom.pack_end(self.copy_btn, False, False, 0)

        self.clear_btn = styled(Gtk.Button(label='Clear'), 'qa-pill')
        self.clear_btn.set_tooltip_text('Clear current sketch')
        self.clear_btn.connect('clicked', self.clear_page)
        bottom.pack_end(self.clear_btn, False, False, 0)

        self.redo_btn = styled(Gtk.Button(label='↷'), 'qa-pill')
        self.redo_btn.set_tooltip_text('Redo (Ctrl+Y)')
        self.redo_btn.connect('clicked', lambda *_: self.redo())
        bottom.pack_end(self.redo_btn, False, False, 0)

        self.undo_btn = styled(Gtk.Button(label='↶'), 'qa-pill')
        self.undo_btn.set_tooltip_text('Undo (Ctrl+Z)')
        self.undo_btn.connect('clicked', lambda *_: self.undo())
        bottom.pack_end(self.undo_btn, False, False, 0)

        self.select_tool('pen')
        self.select_size(4)
        self.sync_controls()

    def build_swatches(self):
        for child in self.swatch_box.get_children():
            child.destroy()
        self.swatch_buttons = []
        accent = self.panel.app.colors[3]
        for raw in SWATCHES:
            hex_val = accent if raw is None else raw
            btn = styled(Gtk.Button(), 'qa-swatch')
            btn.set_tooltip_text(hex_val)
            css = Gtk.CssProvider()
            css.load_from_data(f'button.qa-swatch {{ background: {hex_val}; }}'.encode())
            btn.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
            btn.connect('clicked', lambda _, c=hex_val: self.select_color(c))
            self.swatch_box.pack_start(btn, False, False, 0)
            self.swatch_buttons.append((hex_val, btn))
        self.swatch_box.show_all()
        self.refresh_swatch_selection()

    def refresh_swatch_selection(self):
        for hex_val, btn in self.swatch_buttons:
            ctx = btn.get_style_context()
            (ctx.add_class if hex_val.lower() == self.color.lower() else ctx.remove_class)('active')

    def select_color(self, hex_val):
        self.color = hex_val
        if self.tool == 'eraser':
            self.select_tool('pen')
        self.refresh_swatch_selection()

    def pick_color(self, *_):
        self.panel.modal_open = True
        dialog = Gtk.ColorChooserDialog(title='Ink color', transient_for=self.panel.window, modal=True)
        rgba = Gdk.RGBA()
        rgba.parse(self.color)
        dialog.set_rgba(rgba)
        if dialog.run() == Gtk.ResponseType.OK:
            chosen = dialog.get_rgba()
            self.select_color('#%02x%02x%02x' % (
                int(round(chosen.red * 255)),
                int(round(chosen.green * 255)),
                int(round(chosen.blue * 255)),
            ))
        dialog.destroy()
        self.panel.modal_open = False

    def select_tool(self, tool):
        self.tool = tool
        for key, btn in self.tool_buttons.items():
            ctx = btn.get_style_context()
            (ctx.add_class if key == tool else ctx.remove_class)('active')

    def select_size(self, px):
        self.brush = px
        for key, btn in self.size_buttons.items():
            ctx = btn.get_style_context()
            (ctx.add_class if key == px else ctx.remove_class)('active')

    def cycle_grid(self, *_):
        idx = (store.GRID_MODES.index(self.grid_mode) + 1) % len(store.GRID_MODES)
        self.grid_mode = store.GRID_MODES[idx]
        self.panel.app.settings = store.update_settings(draw_grid=self.grid_mode)
        self.sync_controls()
        self.area.queue_draw()

    def active_page(self):
        return store.active_page(self.data)

    def invalidate_ink(self):
        self.ink_surface = None
        self.area.queue_draw()

    def ensure_ink_surface(self, width, height, scale):
        key = (width, height, scale)
        if self.ink_surface is not None and self.ink_size == key:
            return self.ink_surface
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, max(1, width * scale), max(1, height * scale))
        surface.set_device_scale(scale, scale)
        cr = cairo.Context(surface)
        for stroke in self.active_page()['strokes']:
            draw_stroke(cr, stroke)
        self.ink_surface = surface
        self.ink_size = key
        return surface

    def on_draw(self, area, cr):
        w = max(1, area.get_allocated_width())
        h = max(1, area.get_allocated_height())
        scale = max(1, area.get_scale_factor())
        rounded_rect(cr, 0, 0, w, h, 16)
        cr.clip()
        paint_canvas_background(cr, w, h, self.panel.app.colors, self.grid_mode)
        ink = self.ensure_ink_surface(w, h, scale)
        cr.set_source_surface(ink, 0, 0)
        cr.paint()
        if self.live_stroke:
            if self.live_stroke['tool'] == 'eraser':
                temp = cairo.ImageSurface(cairo.FORMAT_ARGB32, max(1, w * scale), max(1, h * scale))
                temp.set_device_scale(scale, scale)
                tcr = cairo.Context(temp)
                tcr.set_source_surface(ink, 0, 0)
                tcr.paint()
                draw_stroke(tcr, self.live_stroke)
                paint_canvas_background(cr, w, h, self.panel.app.colors, self.grid_mode)
                cr.set_source_surface(temp, 0, 0)
                cr.paint()
            else:
                draw_stroke(cr, self.live_stroke)
        return False

    def on_press(self, area, event):
        if event.type != Gdk.EventType.BUTTON_PRESS or event.button not in (1, 3):
            return False
        tool = 'eraser' if event.button == 3 else self.tool
        self.dragging = True
        self.live_stroke = {
            'tool': tool,
            'color': self.color,
            'width': self.brush,
            'points': [[round(event.x, 1), round(event.y, 1)]],
        }
        self.area.queue_draw()
        return True

    def on_motion(self, area, event):
        if not self.dragging or not self.live_stroke:
            return False
        w, h = area.get_allocated_width(), area.get_allocated_height()
        x = round(max(0.0, min(float(w), event.x)), 1)
        y = round(max(0.0, min(float(h), event.y)), 1)
        tool = self.live_stroke['tool']
        pts = self.live_stroke['points']
        if tool in ('pen', 'marker', 'eraser'):
            lx, ly = pts[-1]
            if math.hypot(x - lx, y - ly) >= 1.6 and len(pts) < store.MAX_POINTS:
                pts.append([x, y])
        else:
            pts[1:] = [[x, y]]
        self.area.queue_draw()
        return True

    def on_release(self, area, event):
        if not self.dragging or not self.live_stroke:
            return False
        self.on_motion(area, event)
        stroke = store.normalize_stroke(self.live_stroke)
        self.live_stroke = None
        self.dragging = False
        if stroke is not None:
            page = self.active_page()
            if len(page['strokes']) < store.MAX_STROKES:
                page['strokes'].append(stroke)
                self.undone.pop(page['id'], None)
                if self.ink_surface is not None:
                    draw_stroke(cairo.Context(self.ink_surface), stroke)
                self.data = store.save_sketches(self.data)
        self.sync_controls()
        self.area.queue_draw()
        return True

    def cancel_drag(self):
        if self.dragging:
            self.dragging = False
            self.live_stroke = None
            self.area.queue_draw()
            return True
        return False

    def undo(self):
        page = self.active_page()
        if not page['strokes']:
            return
        stack = self.undone.setdefault(page['id'], [])
        stack.append(page['strokes'].pop())
        self.data = store.save_sketches(self.data)
        self.invalidate_ink()
        self.sync_controls()

    def redo(self):
        page = self.active_page()
        stack = self.undone.get(page['id'])
        if not stack:
            return
        page['strokes'].append(stack.pop())
        self.data = store.save_sketches(self.data)
        self.invalidate_ink()
        self.sync_controls()

    def clear_page(self, *_):
        page = self.active_page()
        if not page['strokes']:
            return
        page['strokes'].clear()
        self.undone.pop(page['id'], None)
        self.data = store.save_sketches(self.data)
        self.invalidate_ink()
        self.sync_controls()
        self.panel.flash('Canvas cleared')

    def step_page(self, delta):
        pages = self.data['pages']
        if len(pages) <= 1:
            return
        idx = next((i for i, p in enumerate(pages) if p['id'] == self.data['active']), 0)
        self.data['active'] = pages[(idx + delta) % len(pages)]['id']
        self.data = store.save_sketches(self.data)
        self.invalidate_ink()
        self.sync_controls()

    def new_page(self, *_):
        store.create_page(self.data)
        self.data = store.save_sketches(self.data)
        self.invalidate_ink()
        self.sync_controls()

    def remove_page(self, *_):
        if len(self.data['pages']) <= 1:
            return
        store.delete_page(self.data, self.data['active'])
        self.data = store.save_sketches(self.data)
        self.invalidate_ink()
        self.sync_controls()

    def export(self, to_clipboard):
        w = max(360, self.area.get_allocated_width())
        h = max(280, self.area.get_allocated_height())
        scale = max(2, self.area.get_scale_factor())
        surface = render_sketch_surface(
            self.active_page()['strokes'], w, h, self.panel.app.colors, self.grid_mode, scale=scale
        )
        try:
            if to_clipboard:
                copy_png_bytes(surface)
                self.panel.flash('Copied sketch PNG')
            else:
                path = save_sketch_png(surface)
                self.panel.flash(f'Saved {path.name}')
        except (OSError, cairo.Error, subprocess.SubprocessError):
            self.panel.flash('Export failed')

    def sync_controls(self):
        pages = self.data['pages']
        page = self.active_page()
        idx = next((i for i, p in enumerate(pages) if p['id'] == page['id']), 0)
        self.page_lbl.set_text(f'{idx + 1}/{len(pages)}')
        self.prev_btn.set_sensitive(len(pages) > 1)
        self.next_btn.set_sensitive(len(pages) > 1)
        self.del_page_btn.set_sensitive(len(pages) > 1)
        self.undo_btn.set_sensitive(bool(page['strokes']))
        self.redo_btn.set_sensitive(bool(self.undone.get(page['id'])))
        self.clear_btn.set_sensitive(bool(page['strokes']))
        self.grid_btn.set_label(self.grid_mode.capitalize())

    def refresh_palette(self):
        self.build_swatches()
        self.area.queue_draw()


class TasksView(Gtk.Box):
    """Fast quick-add checklist persisted atomically."""

    def __init__(self, panel):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.panel = panel
        self.data = store.load_tasks()

        add_row = pack(self, Gtk.Box(spacing=6), False)
        self.entry = styled(Gtk.Entry(placeholder_text='Add a quick task…'), 'qa-entry')
        self.entry.connect('activate', self.on_add)
        pack(add_row, self.entry, True)
        add_btn = styled(Gtk.Button(label='+'), 'qa-pill')
        add_btn.get_style_context().add_class('primary')
        add_btn.connect('clicked', self.on_add)
        add_row.pack_end(add_btn, False, False, 0)

        scroll = pack(self, Gtk.ScrolledWindow(), True)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        scroll.add(self.list_box)

        footer = pack(self, Gtk.Box(spacing=6), False)
        self.counter = label(footer, '', 'qa-muted', expand=True)
        self.clear_btn = styled(Gtk.Button(label='Clear done'), 'qa-pill')
        self.clear_btn.connect('clicked', self.on_clear_done)
        footer.pack_end(self.clear_btn, False, False, 0)
        self.render()

    def on_add(self, *_):
        text = self.entry.get_text().strip()
        if not text:
            return
        if store.add_task(self.data, text) is not None:
            self.data = store.save_tasks(self.data)
            self.entry.set_text('')
            self.render()

    def on_toggle(self, task_id):
        store.toggle_task(self.data, task_id)
        self.data = store.save_tasks(self.data)
        self.render()

    def on_delete(self, task_id):
        store.delete_task(self.data, task_id)
        self.data = store.save_tasks(self.data)
        self.render()

    def on_clear_done(self, *_):
        store.clear_done_tasks(self.data)
        self.data = store.save_tasks(self.data)
        self.render()

    def render(self):
        for child in self.list_box.get_children():
            child.destroy()
        items = self.data['items']
        if not items:
            empty = label(self.list_box, 'No tasks yet — type above to add one.', 'qa-muted', align=0.5)
            empty.set_margin_top(28)
        for item in items:
            row = styled(Gtk.Box(spacing=8), 'qa-task-row')
            check = Gtk.CheckButton()
            check.set_active(bool(item['done']))
            check.connect('toggled', lambda _, tid=item['id']: self.on_toggle(tid))
            row.pack_start(check, False, False, 0)
            text_lbl = Gtk.Label(xalign=0)
            text_lbl.set_line_wrap(True)
            text_lbl.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
            if item['done']:
                text_lbl.set_markup(f'<s>{GLib.markup_escape_text(item["text"])}</s>')
                text_lbl.get_style_context().add_class('qa-task-done')
            else:
                text_lbl.set_text(item['text'])
            row.pack_start(text_lbl, True, True, 0)
            rem = styled(Gtk.Button(label='×'), 'qa-tool-btn')
            rem.set_tooltip_text('Delete task')
            rem.connect('clicked', lambda _, tid=item['id']: self.on_delete(tid))
            row.pack_end(rem, False, False, 0)
            self.list_box.pack_start(row, False, False, 0)
        remaining = sum(1 for i in items if not i['done'])
        done_count = len(items) - remaining
        self.counter.set_text(f'{remaining} remaining · {done_count} done')
        self.clear_btn.set_sensitive(done_count > 0)
        self.list_box.show_all()


class CalcView(Gtk.Box):
    """Instant safe calculator with live preview, tape history & compact keypad."""

    def __init__(self, panel):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.panel = panel
        self.history = store.load_calc_history()

        hero = pack(self, styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4), 'qa-card'), False)
        self.entry = styled(Gtk.Entry(placeholder_text='2 * (14 + 3) or sqrt(81)'), 'qa-entry')
        self.entry.connect('changed', self.on_change)
        self.entry.connect('activate', self.commit)
        pack(hero, self.entry, False)

        result_row = pack(hero, Gtk.Box(spacing=6), False)
        self.result_lbl = label(result_row, '0', 'qa-calc-result', expand=True, align=1)
        copy_btn = styled(Gtk.Button(label='Copy'), 'qa-pill')
        copy_btn.connect('clicked', self.copy_current)
        result_row.pack_end(copy_btn, False, False, 0)

        # Compact keypad
        grid = pack(self, Gtk.Grid(row_spacing=5, column_spacing=5, column_homogeneous=True), False)
        keys = (
            (('C', 'op'), ('(', 'op'), (')', 'op'), ('÷', 'op')),
            (('7', ''), ('8', ''), ('9', ''), ('×', 'op')),
            (('4', ''), ('5', ''), ('6', ''), ('−', 'op')),
            (('1', ''), ('2', ''), ('3', ''), ('+', 'op')),
            (('⌫', 'op'), ('0', ''), ('.', ''), ('=', 'eq')),
        )
        for r, row in enumerate(keys):
            for c, (token, style) in enumerate(row):
                btn = styled(Gtk.Button(label=token), 'qa-calc-key')
                if style:
                    btn.get_style_context().add_class(style)
                btn.connect('clicked', lambda _, t=token: self.press_key(t))
                grid.attach(btn, c, r, 1, 1)

        tape_head = pack(self, Gtk.Box(spacing=6), False)
        label(tape_head, 'History (click to copy)', 'qa-muted', expand=True)
        self.clear_btn = styled(Gtk.Button(label='Clear'), 'qa-pill')
        self.clear_btn.connect('clicked', self.clear_history)
        tape_head.pack_end(self.clear_btn, False, False, 0)

        scroll = pack(self, Gtk.ScrolledWindow(), True)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.tape = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        scroll.add(self.tape)
        self.render_tape()

    def current_result(self):
        text = self.entry.get_text().strip()
        if not text:
            return '0', True
        try:
            return store.eval_expression(text), True
        except ValueError:
            return '…', False

    def on_change(self, *_):
        value, _ = self.current_result()
        self.result_lbl.set_text(value)

    def press_key(self, token):
        if token == 'C':
            self.entry.set_text('')
        elif token == '⌫':
            text = self.entry.get_text()
            self.entry.set_text(text[:-1])
        elif token == '=':
            self.commit()
        else:
            pos = self.entry.get_position()
            text = self.entry.get_text()
            self.entry.set_text(text[:pos] + token + text[pos:])
            self.entry.set_position(pos + len(token))
        self.entry.grab_focus_without_selecting()

    def commit(self, *_):
        expr = self.entry.get_text().strip()
        if not expr:
            return
        value, ok = self.current_result()
        if not ok:
            self.panel.flash('Invalid expression')
            return
        self.history.insert(0, {'expr': expr, 'result': value})
        self.history = store.save_calc_history(self.history)
        self.entry.set_text(value)
        self.entry.set_position(-1)
        self.render_tape()

    def copy_current(self, *_):
        value, ok = self.current_result()
        if not ok:
            return
        try:
            copy_text(value)
            self.panel.flash(f'Copied {value}')
        except (OSError, subprocess.SubprocessError):
            self.panel.flash('Clipboard unavailable')

    def clear_history(self, *_):
        self.history = store.save_calc_history([])
        self.render_tape()

    def render_tape(self):
        for child in self.tape.get_children():
            child.destroy()
        self.clear_btn.set_sensitive(bool(self.history))
        for row in self.history:
            btn = styled(Gtk.Button(), 'qa-calc-row')
            inner = Gtk.Box(spacing=8)
            expr_lbl = Gtk.Label(label=row['expr'], xalign=0)
            expr_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            expr_lbl.get_style_context().add_class('qa-muted')
            res_lbl = Gtk.Label(label=f'= {row["result"]}', xalign=1)
            res_lbl.get_style_context().add_class('qa-status')
            inner.pack_start(expr_lbl, True, True, 0)
            inner.pack_end(res_lbl, False, False, 0)
            btn.add(inner)
            btn.connect('clicked', lambda _, val=row['result']: self._copy_row(val))
            self.tape.pack_start(btn, False, False, 0)
        self.tape.show_all()

    def _copy_row(self, value):
        try:
            copy_text(value)
            self.panel.flash(f'Copied {value}')
        except (OSError, subprocess.SubprocessError):
            self.panel.flash('Clipboard unavailable')


class QuickActionsPanel:
    """Floating edge-anchored Material panel, mapped only while active."""

    def __init__(self, app, monitor, monitor_name, from_hover=False, initial_tab=None):
        self.app = app
        self.monitor = monitor
        self.monitor_name = monitor_name
        self.from_hover = from_hover
        self.pinned = not from_hover
        self.modal_open = False
        self.closing = False
        self.hide_timer = None
        self.flash_timer = None
        self.anim_tick = None

        cfg = app.settings
        self.edge_name = cfg['edge']
        self.edge = Layer.Edge.LEFT if self.edge_name == 'left' else Layer.Edge.RIGHT

        geom = monitor.get_geometry() if monitor else None
        mon_w = geom.width if geom else 1920
        mon_h = geom.height if geom else 1080
        self.panel_w = min(int(cfg['width']), max(300, mon_w - 24))
        self.panel_h = max(420, min(mon_h - 96, int(round(mon_h * int(cfg['height_percent']) / 100.0))))

        self.window = Gtk.ApplicationWindow(application=app, title='Let Quick Actions')
        self.window.set_decorated(False)
        self.window.set_app_paintable(True)
        self.window.set_size_request(self.panel_w, self.panel_h)
        self.window.set_resizable(False)
        self.window.get_style_context().add_class('qa-panel')
        visual = self.window.get_screen().get_rgba_visual()
        if visual:
            self.window.set_visual(visual)
        self.window.connect('draw', draw_surface)

        Layer.init_for_window(self.window)
        Layer.set_namespace(self.window, 'homelet-quick-actions')
        if monitor:
            Layer.set_monitor(self.window, monitor)
        Layer.set_layer(self.window, Layer.Layer.OVERLAY)
        Layer.set_keyboard_mode(self.window, Layer.KeyboardMode.ON_DEMAND)
        Layer.set_exclusive_zone(self.window, 0)
        Layer.set_anchor(self.window, self.edge, True)
        Layer.set_margin(self.window, self.edge, PANEL_MARGIN)

        self.window.add_events(
            Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.KEY_PRESS_MASK
        )
        self.window.connect('enter-notify-event', self.on_enter)
        self.window.connect('leave-notify-event', self.on_leave)
        self.window.connect('key-press-event', self.on_key)
        self.window.connect('destroy', self.on_destroy)

        root = styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10), 'qa-root')
        root.set_border_width(14)
        self.window.add(root)

        # Top bar: segmented tabs + pin / flip / close
        header = pack(root, Gtk.Box(spacing=6), False)
        tabs_box = pack(header, styled(Gtk.Box(spacing=2), 'qa-tabs'), True)
        self.tab_buttons = {}
        for key, title in TAB_META:
            btn = Gtk.Button(label=title)
            btn.connect('clicked', lambda _, k=key: self.select_tab(k))
            tabs_box.pack_start(btn, True, True, 0)
            self.tab_buttons[key] = btn

        self.pin_btn = styled(Gtk.Button(label='📌'), 'qa-icon-btn')
        self.pin_btn.set_tooltip_text('Keep panel open when pointer leaves')
        self.pin_btn.connect('clicked', self.toggle_pin)
        header.pack_end(self.pin_btn, False, False, 0)

        flip_btn = styled(Gtk.Button(label='⇄'), 'qa-icon-btn')
        flip_btn.set_tooltip_text('Move Quick Actions to opposite screen edge')
        flip_btn.connect('clicked', self.flip_edge)
        header.pack_end(flip_btn, False, False, 0)

        close_btn = styled(Gtk.Button(label='×'), 'qa-icon-btn')
        close_btn.set_tooltip_text('Close (Esc)')
        close_btn.connect('clicked', lambda *_: self.close())
        header.pack_end(close_btn, False, False, 0)

        # Stack of views
        self.stack = pack(root, Gtk.Stack(), True)
        self.stack.set_transition_type(
            Gtk.StackTransitionType.CROSSFADE if animations_enabled() else Gtk.StackTransitionType.NONE
        )
        self.stack.set_transition_duration(130)

        self.notes = NotesView(self)
        self.sketch = SketchView(self)
        self.tasks = TasksView(self)
        self.calc = CalcView(self)

        self.stack.add_named(self.notes, 'notes')
        self.stack.add_named(self.sketch, 'draw')
        self.stack.add_named(self.tasks, 'tasks')
        self.stack.add_named(self.calc, 'calc')

        # Subtle status toast strip
        self.status_lbl = label(root, '', 'qa-status', align=0.5)
        self.status_lbl.set_no_show_all(True)

        typing_sound.attach_window(self.window)
        self.sync_pin_ui()
        tab = initial_tab if initial_tab in store.TABS else cfg['active_tab']
        self.select_tab(tab, persist=False)

        self.opened_once = False
        self.window.connect('map', self.on_map)
        self.window.show_all()

    def on_map(self, *_):
        if not self.opened_once:
            self.opened_once = True
            self.animate_slide(opening=True)

    def sync_pin_ui(self):
        ctx = self.pin_btn.get_style_context()
        (ctx.add_class if self.pinned else ctx.remove_class)('active')

    def toggle_pin(self, *_):
        self.pinned = not self.pinned
        if self.pinned:
            self.cancel_hide()
        self.sync_pin_ui()
        self.flash('Pinned' if self.pinned else 'Auto-hide on leave')

    def flip_edge(self, *_):
        new_edge = 'left' if self.edge_name == 'right' else 'right'
        self.notes.flush()
        self.app.settings = store.update_settings(edge=new_edge)
        self.app.apply_edge_settings()
        self.app.open_panel(self.monitor, self.monitor_name, from_hover=False, tab=self.current_tab())

    def current_tab(self):
        return self.stack.get_visible_child_name() or 'notes'

    def select_tab(self, tab, persist=True):
        if tab not in store.TABS:
            return
        self.stack.set_visible_child_name(tab)
        for key, btn in self.tab_buttons.items():
            ctx = btn.get_style_context()
            (ctx.add_class if key == tab else ctx.remove_class)('active')
        if persist and self.app.settings.get('active_tab') != tab:
            self.app.settings = store.update_settings(active_tab=tab)

    def flash(self, message):
        self.status_lbl.set_text(message)
        self.status_lbl.show()
        if self.flash_timer is not None:
            GLib.source_remove(self.flash_timer)

        def clear():
            self.flash_timer = None
            self.status_lbl.hide()
            return False

        self.flash_timer = GLib.timeout_add(1800, clear)

    def cancel_hide(self):
        if self.hide_timer is not None:
            GLib.source_remove(self.hide_timer)
            self.hide_timer = None

    def schedule_hide(self):
        if self.pinned or self.closing or self.modal_open or self.sketch.dragging:
            return
        self.cancel_hide()
        delay = int(self.app.settings['hide_delay_ms'])
        self.hide_timer = GLib.timeout_add(delay, self._hide_timeout)

    def _hide_timeout(self):
        self.hide_timer = None
        if not self.pinned and not self.modal_open and not self.sketch.dragging:
            self.close()
        return False

    def on_enter(self, _, event):
        self.cancel_hide()
        return False

    def on_leave(self, _, event):
        if event.detail == Gdk.NotifyType.INFERIOR:
            return False
        self.schedule_hide()
        return False

    def on_key(self, _, event):
        ctrl = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        shift = bool(event.state & Gdk.ModifierType.SHIFT_MASK)
        if event.keyval == Gdk.KEY_Escape:
            if not self.sketch.cancel_drag():
                self.close()
            return True
        if ctrl and self.current_tab() == 'draw':
            if event.keyval in (Gdk.KEY_z, Gdk.KEY_Z):
                (self.sketch.redo if shift else self.sketch.undo)()
                return True
            if event.keyval in (Gdk.KEY_y, Gdk.KEY_Y):
                self.sketch.redo()
                return True
        if ctrl and event.keyval in (Gdk.KEY_1, Gdk.KEY_2, Gdk.KEY_3, Gdk.KEY_4):
            self.select_tab(store.TABS[event.keyval - Gdk.KEY_1])
            return True
        return False

    def stop_animation(self):
        if self.anim_tick is not None:
            self.window.remove_tick_callback(self.anim_tick)
            self.anim_tick = None

    def animate_slide(self, opening):
        self.stop_animation()
        if not animations_enabled() or not self.window.get_mapped():
            if opening:
                Layer.set_margin(self.window, self.edge, PANEL_MARGIN)
                self.window.set_opacity(1.0)
            else:
                self.window.destroy()
            return

        duration = (SLIDE_IN_MS if opening else SLIDE_OUT_MS) * 1000.0
        hidden_margin = -max(160, int(self.panel_w * 0.45))
        start_m = hidden_margin if opening else PANEL_MARGIN
        end_m = PANEL_MARGIN if opening else hidden_margin
        start_a = 0.0 if opening else 1.0
        end_a = 1.0 if opening else 0.0
        began = GLib.get_monotonic_time()
        Layer.set_margin(self.window, self.edge, start_m)
        self.window.set_opacity(start_a)

        def step(widget, clock):
            t = min(1.0, max(0.0, (clock.get_frame_time() - began) / duration))
            eased = (1.0 - (1.0 - t) ** 3) if opening else (t ** 2)
            Layer.set_margin(self.window, self.edge, int(round(start_m + (end_m - start_m) * eased)))
            self.window.set_opacity(start_a + (end_a - start_a) * eased)
            if t >= 1.0:
                self.anim_tick = None
                if not opening:
                    self.window.destroy()
                return False
            return True

        self.anim_tick = self.window.add_tick_callback(step)

    def refresh_palette(self):
        self.sketch.refresh_palette()
        self.window.queue_draw()

    def close(self, immediate=False):
        if self.closing:
            return
        self.closing = True
        self.cancel_hide()
        self.notes.flush()
        if immediate:
            self.stop_animation()
            self.window.destroy()
        else:
            self.animate_slide(opening=False)

    def on_destroy(self, *_):
        self.cancel_hide()
        if self.flash_timer is not None:
            GLib.source_remove(self.flash_timer)
            self.flash_timer = None
        self.stop_animation()
        self.notes.flush()
        if self.app.panel is self:
            self.app.panel = None


class QuickActionsApp(Gtk.Application):
    """Single-instance Quick Actions edge-hover daemon & CLI controller."""

    def __init__(self):
        super().__init__(
            application_id=APP_ID,
            flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE,
        )
        self.settings = store.load_settings()
        self.colors = palettes.PALETTES[palettes.selected()]
        self.provider = None
        self.triggers = {}
        self.panel = None
        self.monitors = {}
        self.watchers = []
        self.reload_timer = None
        self.connect('startup', self.on_startup)
        self.connect('activate', self.on_activate)
        self.connect('command-line', self.on_command_line)
        self.connect('shutdown', self.on_shutdown)

    def refresh_style(self):
        self.colors = palettes.PALETTES[palettes.selected()]
        screen = Gdk.Screen.get_default()
        if screen is None:
            return
        if self.provider is not None:
            Gtk.StyleContext.remove_provider_for_screen(screen, self.provider)
        self.provider = Gtk.CssProvider()
        self.provider.load_from_data((palettes.css(palettes.selected()) + '\n' + CSS).encode())
        Gtk.StyleContext.add_provider_for_screen(screen, self.provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        for trigger in self.triggers.values():
            trigger.window.queue_draw()
        if self.panel:
            self.panel.refresh_palette()

    def on_startup(self, *_):
        self.hold()
        self.refresh_style()
        display = Gdk.Display.get_default()
        if display is not None:
            display.connect('monitor-added', lambda *_: self.sync_monitors())
            display.connect('monitor-removed', lambda *_: self.sync_monitors())
        self.sync_monitors()
        self.install_watchers()
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda: self.quit() or False)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGHUP, self.schedule_reload)

    def on_activate(self, *_):
        self.sync_monitors()

    def on_command_line(self, _, command_line):
        args = list(command_line.get_arguments()[1:])
        action = args[0] if args else ''
        if action == 'toggle':
            self.toggle_panel(tab=args[1] if len(args) > 1 else None)
        elif action == 'open':
            tab = args[1] if len(args) > 1 else None
            monitor, name = self.resolve_active_monitor()
            if monitor:
                self.open_panel(monitor, name, from_hover=False, tab=tab)
        elif action == 'close':
            if self.panel:
                self.panel.close()
        elif action == 'reload':
            self.reload_state()
        return 0

    def install_watchers(self):
        for directory in (store.state_root(), store.store_dir()):
            directory.mkdir(parents=True, exist_ok=True, mode=0o700)
            watcher = Gio.File.new_for_path(str(directory)).monitor_directory(Gio.FileMonitorFlags.NONE, None)
            watcher.connect('changed', self.on_file_changed)
            self.watchers.append(watcher)

    def on_file_changed(self, watcher, file, other, event):
        names = {f.get_basename() for f in (file, other) if f is not None}
        if names & {'palette.json', 'settings.json', 'system.json'}:
            self.schedule_reload()

    def schedule_reload(self):
        if self.reload_timer is not None:
            GLib.source_remove(self.reload_timer)
        self.reload_timer = GLib.timeout_add(120, self.reload_state)
        return True

    def reload_state(self):
        self.reload_timer = None
        old_edge = self.settings.get('edge')
        old_enabled = self.settings.get('enabled')
        self.settings = store.load_settings()
        self.refresh_style()
        if not self.settings['enabled']:
            if self.panel:
                self.panel.close(immediate=True)
            self.clear_triggers()
        elif not old_enabled:
            self.sync_monitors()
        else:
            self.apply_edge_settings()
            if self.panel and old_edge != self.settings['edge']:
                self.open_panel(self.panel.monitor, self.panel.monitor_name, from_hover=False,
                                tab=self.panel.current_tab())
        return False

    def clear_triggers(self):
        for trigger in self.triggers.values():
            trigger.destroy()
        self.triggers.clear()

    def apply_edge_settings(self):
        for trigger in self.triggers.values():
            trigger.apply_settings()

    def sync_monitors(self):
        display = Gdk.Display.get_default()
        screen = Gdk.Screen.get_default()
        if display is None or screen is None:
            return
        found = {}
        for i in range(display.get_n_monitors()):
            monitor = display.get_monitor(i)
            name = screen.get_monitor_plug_name(i) or f'monitor-{i}'
            found[name] = monitor
        self.monitors = found

        if not self.settings['enabled']:
            self.clear_triggers()
            return

        for name in list(self.triggers):
            if name not in found or self.triggers[name].monitor != found[name]:
                self.triggers.pop(name).destroy()
        for name, monitor in found.items():
            if name not in self.triggers:
                self.triggers[name] = EdgeTrigger(self, name, monitor)
        if self.panel and self.panel.monitor not in found.values():
            self.panel.close(immediate=True)

    def resolve_active_monitor(self):
        origin = popup_position.capture()
        monitor = popup_position.resolve_monitor(origin)
        if monitor is None and self.monitors:
            name, monitor = next(iter(self.monitors.items()))
            return monitor, name
        for name, mon in self.monitors.items():
            if mon == monitor:
                return mon, name
        return monitor, (origin['name'] if origin else 'primary')

    def open_panel(self, monitor, monitor_name, from_hover=False, tab=None):
        if self.panel is not None:
            if self.panel.monitor == monitor and not self.panel.closing and self.panel.edge_name == self.settings['edge']:
                self.panel.cancel_hide()
                if tab in store.TABS:
                    self.panel.select_tab(tab)
                return
            self.panel.close(immediate=True)
        self.panel = QuickActionsPanel(self, monitor, monitor_name, from_hover=from_hover, initial_tab=tab)

    def toggle_panel(self, tab=None):
        monitor, name = self.resolve_active_monitor()
        if self.panel is not None and not self.panel.closing and self.panel.monitor == monitor:
            if tab and self.panel.current_tab() != tab:
                self.panel.select_tab(tab)
                return
            self.panel.close()
            return
        if monitor is not None:
            self.open_panel(monitor, name, from_hover=False, tab=tab)

    def on_shutdown(self, *_):
        if self.reload_timer is not None:
            GLib.source_remove(self.reload_timer)
            self.reload_timer = None
        if self.panel is not None:
            self.panel.close(immediate=True)
        self.clear_triggers()


if __name__ == '__main__':
    raise SystemExit(QuickActionsApp().run(sys.argv))
