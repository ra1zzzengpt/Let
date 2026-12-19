#!/usr/bin/env python3
"""Let Screenshot Studio: capture once, edit locally, publish only on request."""
import datetime as dt
import io
import os
from pathlib import Path
import subprocess
import sys

import cairo
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_foreign('cairo')
from gi.repository import Gdk, GLib, Gtk, Pango

from shot_canvas import Canvas, Gesture
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'waybar'))
import palettes
from dashboard_ui import pack, button, styled, label

TOOLS = {
    'Pen': 'Draw a freehand stroke', 'Marker': 'Highlight with translucent ink',
    'Arrow': 'Point to something', 'Box': 'Outline a rectangle', 'Oval': 'Outline an ellipse',
    'Text': 'Click to place a label', 'Blur': 'Soften an area · use Cover for secrets',
    'Pixel': 'Pixelate an area', 'Cover': 'Hide sensitive content with solid ink',
    'Crop': 'Drag to keep a region',
}
CSS = '''
window, headerbar { background: @surface; color: @text; border: 0; box-shadow: none; }
headerbar { padding: 8px; }
button { background: @raised; color: @text; border-radius: 18px; border: 0;
         box-shadow: none; text-shadow: none; padding: 6px 11px; min-height: 22px; min-width: 16px; }
button:hover { background: alpha(@primary, .25); }
button.primary { background: @primary; color: @on_primary; font-weight: bold; }
button:disabled { opacity: .4; }
button.swatch { padding: 0; min-height: 24px; min-width: 24px; border-radius: 50%; }
.muted { color: @muted; }
.tools { background: @raised; padding: 4px; border-radius: 22px; }
scale highlight, scale slider { background: @primary; }
'''


def capture():
    selection = subprocess.run(['slurp'], stdout=subprocess.PIPE, text=True)
    area = selection.stdout.strip()
    if selection.returncode or not area:
        return None
    png = subprocess.check_output(['grim', '-g', area, '-'], timeout=15)
    return cairo.ImageSurface.create_from_png(io.BytesIO(png))


def save_png(image):
    pictures = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
    directory = (Path(pictures) if pictures else Path.home() / 'Pictures') / 'Screenshots'
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / dt.datetime.now().strftime('Screenshot-%Y%m%d-%H%M%S-%f.png')
    with path.open('xb') as output:
        image.write_to_png(output)
    return path


def copy_png(image):
    png = io.BytesIO()
    image.write_to_png(png)
    subprocess.run(['wl-copy', '--type', 'image/png'], input=png.getvalue(), check=True, timeout=10)


def install_style():
    css = Gtk.CssProvider()
    css.load_from_data((palettes.css(palettes.selected()) + CSS).encode())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


class Studio(Gtk.Window):
    def __init__(self, source):
        super().__init__(title='Screenshot Studio')
        self.canvas = Canvas(source)
        self.drag = None
        self.set_default_size(1024, 688)
        self.connect('key-press-event', self.key)
        self.header = Gtk.HeaderBar(title='Screenshot Studio', show_close_button=True)
        self.set_titlebar(self.header)
        history = Gtk.Box(spacing=4)
        self.header.pack_start(history)
        self.undo = button(history, 'Undo', lambda: self.history(False))
        self.redo = button(history, 'Redo', lambda: self.history(True))
        for name, copy in [('Copy', True), ('Save', False)]:
            action = Gtk.Button(label=name)
            if copy:
                styled(action, 'primary')
            self.header.pack_end(action)
            action.connect('clicked', lambda _, clipboard=copy: self.export(clipboard))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, border_width=12)
        self.add(box)
        tools = pack(box, styled(Gtk.Box(spacing=1, halign=Gtk.Align.CENTER), 'tools'))
        self.tools = {}
        for name, tip in TOOLS.items():
            item = button(tools, name, lambda tool=name: self.select(tool))
            item.set_tooltip_text(tip)
            self.tools[name] = item

        self.frame_button = button(tools, '✦ Frame', self.frame)
        self.frame_button.set_tooltip_text('Add rounded corners and a gradient in the Let palette')
        self.area = pack(box, Gtk.DrawingArea(), True)
        self.area.set_size_request(320, 160)
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                             Gdk.EventMask.BUTTON1_MOTION_MASK)
        self.area.connect('draw', self.draw)
        self.area.connect('button-press-event', self.press)
        self.area.connect('motion-notify-event', self.motion)
        self.area.connect('button-release-event', self.release)
        self.area.connect('realize', lambda a: a.get_window().set_cursor(
            Gdk.Cursor.new_from_name(a.get_display(), 'crosshair')))
        controls = pack(box, Gtk.Box(spacing=8))
        self.ink = pack(controls, Gtk.ColorButton(title='Ink'))
        for value in ('#ffffff', '#111111', '#69baff', '#7fe5a9', '#ffcf52', '#ff535f'):
            shade = Gdk.RGBA(); shade.parse(value)
            css = Gtk.CssProvider()
            css.load_from_data(f'button {{ background: {value}; }}'.encode())
            swatch = styled(button(controls, '', lambda c=shade: self.ink.set_rgba(c)), 'swatch')
            swatch.set_tooltip_text(value)
            swatch.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION+1)
        self.ink.set_rgba(shade)
        self.setting = label(controls, 'Size')
        self.slider = pack(controls, Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1, 24, 1))
        self.slider.set_value(4)
        self.slider.set_value_pos(Gtk.PositionType.RIGHT)
        self.slider.set_size_request(156, -1)
        self.hint = label(controls, '', expand=True, align=1)
        self.hint.set_ellipsize(Pango.EllipsizeMode.END)
        self.select('Arrow')
        self.changed()

    def select(self, tool):
        self.drag = None
        self.tool = tool
        for name, item in self.tools.items():
            style = item.get_style_context()
            (style.add_class if name == tool else style.remove_class)('primary')
        self.hint.set_text(TOOLS[tool])
        self.setting.set_text('Strength' if tool in ('Blur', 'Pixel') else 'Size')
        self.slider.set_sensitive(tool not in ('Crop', 'Cover'))
        self.area.queue_draw()

    def frame(self):
        self.drag = None
        accent = Gdk.RGBA()
        accent.parse(palettes.PALETTES[palettes.selected()][3])
        self.canvas.commit(Gesture('Frame', [], (accent.red, accent.green, accent.blue), 0))
        self.changed()

    def changed(self):
        self.frame_button.set_sensitive(not any(g.tool == 'Frame' for g in self.canvas.done))
        self.undo.set_sensitive(bool(self.canvas.done))
        self.redo.set_sensitive(bool(self.canvas.undone))
        self.header.set_subtitle('%d × %d px' % self.canvas.size)
        self.area.queue_draw()

    def history(self, redo):
        self.drag = None
        (self.canvas.redo if redo else self.canvas.undo)()
        self.changed()

    def transform(self):
        w, h = self.canvas.size
        aw, ah = self.area.get_allocated_width(), self.area.get_allocated_height()
        scale = min(aw/w, ah/h, 3)
        return (aw-w*scale)/2, (ah-h*scale)/2, scale

    def draw(self, _, cr):
        x, y, scale = self.transform()
        cr.set_source_rgba(0, 0, 0, .24); cr.paint()
        cr.translate(x, y); cr.scale(scale, scale)
        cr.rectangle(0, 0, *self.canvas.size); cr.clip()
        cr.set_source_surface(self.canvas.image)
        cr.get_source().set_extend(cairo.EXTEND_PAD)
        cr.paint()
        if self.drag:
            self.drag.paint(cr)
        return False

    def point(self, event, clamp=False):
        left, top, scale = self.transform()
        x, y = (event.x-left)/scale, (event.y-top)/scale
        w, h = self.canvas.size
        if clamp or (0 <= x < w and 0 <= y < h):
            return max(0, min(w, x)), max(0, min(h, y))

    def press(self, _, event):
        start = self.point(event)
        if event.button != 1 or start is None or event.type != Gdk.EventType.BUTTON_PRESS:
            return False
        ink = self.ink.get_rgba()
        edit = Gesture(self.tool, [start], (ink.red, ink.green, ink.blue), int(self.slider.get_value()))
        if self.tool == 'Text':
            dialog = Gtk.Dialog(title='Insert text', transient_for=self, modal=True)
            dialog.add_buttons('Cancel', Gtk.ResponseType.CANCEL, 'Insert', Gtk.ResponseType.OK)
            entry = Gtk.Entry(activates_default=True, width_chars=32, max_length=512, margin=16)
            dialog.get_content_area().add(entry)
            dialog.set_default_response(Gtk.ResponseType.OK)
            dialog.show_all()
            if dialog.run() == Gtk.ResponseType.OK and entry.get_text():
                edit.text = entry.get_text()
                self.canvas.commit(edit)
                self.changed()
            dialog.destroy()
        else:
            self.drag = edit
        return True

    def motion(self, _, event):
        if self.drag:
            point = self.point(event, clamp=True)
            if self.tool in ('Pen', 'Marker'):
                self.drag.points.append(point)
            else:
                self.drag.points[1:] = [point]
            self.area.queue_draw()

    def release(self, area, event):
        if self.drag and event.button == 1:
            self.motion(area, event)
            if self.tool in ('Pen', 'Marker') or self.drag.points[0] != self.drag.points[-1]:
                self.canvas.commit(self.drag)
            self.drag = None
            self.changed()

    def export(self, clipboard):
        if self.drag:
            return
        try:
            if clipboard:
                copy_png(self.canvas.image)
                self.destroy()
            else:
                path = save_png(self.canvas.image)
                self.hint.set_text(f'Saved · {path.name}')
                self.hint.set_tooltip_text(str(path))
        except (OSError, cairo.Error, subprocess.SubprocessError) as error:
            self.hint.set_text(f'Export failed: {error}')
            self.hint.set_tooltip_text(str(error))

    def key(self, _, event):
        if event.keyval == Gdk.KEY_Escape:
            if self.drag:
                self.select(self.tool)
            else:
                self.destroy()
        elif event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.export(True)
        elif event.state & Gdk.ModifierType.CONTROL_MASK:
            # Keep edit shortcuts usable with the Russian keyboard layout too.
            key = Gdk.keyval_to_lower(event.keyval)
            if event.group:
                valid, latin, *_ = Gdk.Keymap.get_for_display(self.get_display()).translate_keyboard_state(
                    event.hardware_keycode, event.state, 0)
                if valid:
                    key = Gdk.keyval_to_lower(latin)
            if key in (Gdk.KEY_z, Gdk.KEY_y):
                self.history(key == Gdk.KEY_y or bool(event.state & Gdk.ModifierType.SHIFT_MASK))
            elif key in (Gdk.KEY_s, Gdk.KEY_c):
                self.export(key == Gdk.KEY_c)
            else:
                return False
        else:
            return False
        return True


def main():
    os.umask(0o077)
    try:
        image = capture()
    except (OSError, cairo.Error, subprocess.SubprocessError) as error:
        subprocess.run(['notify-send', 'Screenshot Studio', f'Capture failed: {error}'])
        return
    if image is None:
        return
    install_style()
    window = Studio(image)
    window.connect('destroy', Gtk.main_quit)
    window.show_all()
    Gtk.main()


if __name__ == '__main__':
    main()
