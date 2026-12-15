#!/usr/bin/env python3
"""Application search joined to the bottom screen edge with concave shoulders."""
import configparser
import math
import os
from pathlib import Path
import sys
import cairo
import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GtkLayerShell', '0.1')
gi.require_foreign('cairo')
from gi.repository import Gtk, Gdk, Gio, GLib, Pango, GtkLayerShell as Layer


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'waybar'))
import popup_position
import typing_sound

def palette():
    config = configparser.ConfigParser()
    config.read(Path(os.getenv('XDG_CONFIG_HOME', Path.home() / '.config')) / 'fuzzel/fuzzel.ini')
    def color(key, default):
        value = config.get('colors', key, fallback=default)[:6]
        return '#' + value if len(value) == 6 and all(c in '0123456789abcdefABCDEF' for c in value) else '#' + default
    return color('background', '1f1f1f'), color('text', 'e3e3e3'), color('selection', '414141')


def outline(cr, width, height, body_width):
    """Rounded crown; inverse quarter circles merge the sides into a bottom rail."""
    left = (width - body_width) / 2
    right = width - left
    radius, shoulder, rail = 28, 28, 6
    base = height - rail
    cr.move_to(0, height)
    cr.line_to(0, base)
    cr.line_to(left - shoulder, base)
    cr.arc_negative(left - shoulder, base - shoulder, shoulder, math.pi / 2, 0)
    cr.line_to(left, radius)
    cr.arc(left + radius, radius, radius, math.pi, math.pi * 1.5)
    cr.line_to(right - radius, 0)
    cr.arc(right - radius, radius, radius, -math.pi / 2, 0)
    cr.line_to(right, base - shoulder)
    cr.arc_negative(right + shoulder, base - shoulder, shoulder, math.pi, math.pi / 2)
    cr.line_to(width, base)
    cr.line_to(width, height)
    cr.close_path()


class Launcher(Gtk.Application):
    def __init__(self):
        super().__init__(application_id='local.homelet.Launcher', flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.window = None
        self.connect('activate', self.open)

    def open(self, *_):
        monitor = popup_position.resolve_monitor(popup_position.capture())
        if popup_position.toggle_here(self.window, monitor):
            self.window.destroy()
            return
        if self.window:
            self.window.destroy()
        if monitor is None:
            return
        self.apps = sorted((app for app in Gio.AppInfo.get_all() if app.should_show()), key=lambda app: app.get_display_name().casefold())
        self.matches = []
        self.index = 0
        background, foreground, selection = palette()
        css = Gtk.CssProvider()
        css.load_from_data(f'''
            window {{ background: transparent; }}
            * {{ font-family: "Google Sans", "Noto Sans", sans-serif; color: {foreground}; }}
            list, row {{ background: transparent; border: none; }}
            row {{ border-radius: 16px; padding: 3px 12px; }}
            row:selected {{ background: {selection}; }}
            row:hover {{ background: {selection}; }}
            entry {{ background: {selection}; background-image: none; border: none;
                     border-radius: 20px; padding: 12px 16px; font-size: 15px; box-shadow: none; }}
            .hint {{ opacity: 0.6; font-size: 11px; }}
        '''.encode())
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        win = Gtk.ApplicationWindow(application=self, title='Let application search')
        self.window = win
        win.set_decorated(False)
        win.set_resizable(False)
        visual = win.get_screen().get_rgba_visual()
        if visual:
            win.set_visual(visual)
        win.set_app_paintable(True)
        Layer.init_for_window(win)
        Layer.set_namespace(win, 'homelet-launcher')
        Layer.set_layer(win, Layer.Layer.OVERLAY)
        Layer.set_keyboard_mode(win, Layer.KeyboardMode.EXCLUSIVE)
        Layer.set_exclusive_zone(win, 0)
        for edge in (Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_anchor(win, edge, True)
        popup_position.bind_monitor(win, monitor)
        self.body_width = min(620, monitor.get_geometry().width - 72)
        rgb = tuple(int(background[i:i + 2], 16) / 255 for i in (1, 3, 5))
        def draw(widget, cr):
            cr.set_operator(cairo.OPERATOR_SOURCE)
            cr.set_source_rgba(0, 0, 0, 0)
            cr.paint()
            cr.set_operator(cairo.OPERATOR_OVER)
            outline(cr, widget.get_allocated_width(), widget.get_allocated_height(), self.body_width)
            cr.set_source_rgb(*rgb)
            cr.fill()
            return False
        win.connect('draw', draw)
        win.connect('destroy', self.closed)
        win.connect('key-press-event', self.key)
        typing_sound.attach_window(win)
        win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        win.connect('button-press-event', self.outside)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        body.set_halign(Gtk.Align.CENTER)
        body.set_size_request(self.body_width, -1)
        body.set_margin_top(18)
        body.set_margin_bottom(18)
        win.add(body)
        self.results = Gtk.ListBox()
        self.results.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.results.set_activate_on_single_click(True)
        self.results.connect('row-activated', self.launch)
        self.results.set_margin_start(18)
        self.results.set_margin_end(18)
        body.pack_start(self.results, True, True, 0)
        self.search = Gtk.SearchEntry(placeholder_text='Search applications…')
        self.search.set_margin_start(18)
        self.search.set_margin_end(18)
        self.search.connect('search-changed', self.filter)
        self.search.connect('activate', lambda *_: self.launch(self.results, self.results.get_selected_row()))
        body.pack_start(self.search, False, False, 0)
        self.hint = Gtk.Label(label='↑ ↓ select   ·   Enter open   ·   Esc close')
        self.hint.get_style_context().add_class('hint')
        body.pack_start(self.hint, False, False, 0)
        self.filter()
        win.show_all()
        self.search.grab_focus()

    def closed(self, *_):
        self.window = None

    def outside(self, win, event):
        left = (win.get_allocated_width() - self.body_width) / 2
        if event.x < left or event.x > left + self.body_width:
            win.destroy()
            return True
        return False

    def filter(self, *_):
        query = self.search.get_text().casefold().strip()
        def score(app):
            name = app.get_display_name().casefold()
            fields = ' '.join((name, app.get_executable() or '', app.get_description() or '', app.get_id() or '')).casefold()
            return (0 if name.startswith(query) else 1, name) if all(word in fields for word in query.split()) else None
        ranked = [(score(app), app) for app in self.apps]
        self.matches = [app for key, app in sorted((item for item in ranked if item[0] is not None), key=lambda item: item[0])]
        self.index = 0
        self.render()

    def render(self):
        for row in self.results.get_children():
            row.destroy()
        start = max(0, self.index - 5)
        for app in self.matches[start:start + 6]:
            row = Gtk.ListBoxRow()
            row.app = app
            row.set_can_focus(False)
            box = Gtk.Box(spacing=14)
            box.set_size_request(-1, 44)
            icon = app.get_icon()
            image = Gtk.Image.new_from_gicon(icon, Gtk.IconSize.DIALOG) if icon else Gtk.Image.new_from_icon_name('application-x-executable', Gtk.IconSize.DIALOG)
            image.set_pixel_size(28)
            box.pack_start(image, False, False, 0)
            label = Gtk.Label(label=app.get_display_name(), xalign=0)
            label.set_ellipsize(Pango.EllipsizeMode.END)
            box.pack_start(label, True, True, 0)
            row.add(box)
            self.results.add(row)
        self.results.set_size_request(-1, 300)
        self.results.show_all()
        self.results.select_row(self.results.get_row_at_index(self.index - start))
        self.hint.set_text('↑ ↓ select   ·   Enter open   ·   Esc close' if self.matches else 'No matching applications')

    def key(self, win, event):
        if event.keyval == Gdk.KEY_Escape:
            win.destroy()
            return True
        if event.keyval in (Gdk.KEY_Up, Gdk.KEY_Down):
            self.index = max(0, min(len(self.matches) - 1, self.index + (1 if event.keyval == Gdk.KEY_Down else -1)))
            self.render()
            return True
        return False

    def launch(self, _, row):
        if row is None:
            return
        try:
            context = Gdk.Display.get_default().get_app_launch_context()
            context.set_timestamp(Gtk.get_current_event_time())
            row.app.launch([], context)
        except GLib.Error as error:
            self.hint.set_text(error.message)
            return
        self.window.destroy()


if __name__ == '__main__':
    Launcher().run(sys.argv)
