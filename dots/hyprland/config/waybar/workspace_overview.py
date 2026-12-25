"""Two-level overview of spaces and their Hyprland workspaces. No screen captures."""
import re
import subprocess
import threading

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo

from popup_position import logical_size
from workspace_session import hypr
import workspaces as ws


def layout(window, monitor):
    """Clip global logical window coordinates to a scaled, transformed output."""
    width, height = logical_size(monitor)
    x, y = window['at']
    w, h = window['size']
    x -= monitor['x']
    y -= monitor['y']
    left, top = max(x, 0), max(y, 0)
    right, bottom = min(x + w, width), min(y + h, height)
    if right <= left or bottom <= top:
        return None
    return left / width, top / height, (right-left) / width, (bottom-top) / height


def snapshot():
    current = ws.query('activeworkspace')
    active = current['id']
    outputs = {m['id']: m for m in ws.query('monitors')}
    screens = {m['activeWorkspace']['id']: m['name'] for m in outputs.values()}
    clients = {}
    focused = None
    for window in ws.query('clients'):
        number = window.get('workspace', {}).get('id', -1)
        if not 1 <= number <= 100 or not window.get('mapped', True) or window.get('hidden'):
            continue
        app = str(window.get('class') or window.get('initialClass') or 'Application')
        monitor = outputs.get(window.get('monitor'))
        rect = layout(window, monitor) if monitor else None
        address = window.get('address', '')
        selected = number == active and address == current.get('lastwindow')
        if selected and not window.get('pinned') and re.fullmatch('0x[0-9a-fA-F]+', address):
            focused = (address, app)
        clients.setdefault(number, []).append((app, rect, selected))
    return active, screens, clients, focused, ws.workspace_names()


def dispatch(number, address=None):
    if type(number) is not int or not 1 <= number <= 100:
        raise ValueError('Invalid workspace number')
    if address is None:
        return hypr('dispatch', f'hl.dsp.focus({{ workspace = {number} }})')
    if not re.fullmatch('0x[0-9a-fA-F]+', address):
        raise ValueError('Invalid window address')
    # Target the original window even if focus changed while the overview was open.
    return hypr('dispatch', f'hl.dsp.window.move({{ window = "address:{address}", workspace = {number}, follow = false }})')


def space_preview(area, cr, slots, current):
    """Show a 5 × 2 map with one app glyph per occupied desktop."""
    style = area.get_style_context()
    fg = style.get_color(style.get_state())
    width, height = area.get_allocated_width() / 5, area.get_allocated_height() / 2
    for index, apps in enumerate(slots):
        x, y = index % 5 * width, index // 5 * height
        cr.rectangle(x + 2, y + 3, width - 4, height - 6)
        cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.19 if apps else 0.06)
        cr.fill_preserve()
        cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.95)
        if index + 1 == current:
            cr.set_line_width(1.5)
            cr.stroke()
        else:
            cr.new_path()
        if apps:
            app = next((name for name, _, selected in apps if selected), apps[0][0])
            icon = area.create_pango_layout(ws.app_icon(app))
            icon.set_font_description(Pango.FontDescription('Symbols Nerd Font Mono 10'))
            iw, ih = icon.get_pixel_size()
            cr.move_to(x + (width - iw) / 2, y + (height - ih) / 2)
            PangoCairo.show_layout(cr, icon)


def preview(area, cr, apps):
    width, height = area.get_allocated_width(), area.get_allocated_height()
    style = area.get_style_context()
    fg = style.get_color(style.get_state())
    def ink(alpha):
        cr.set_source_rgba(fg.red, fg.green, fg.blue, alpha)
    ink(0.06)
    cr.paint()
    for app, rect, selected in sorted(apps, key=lambda row: row[2]):
        if rect is None:
            continue
        x, y, w, h = rect
        x, y, w, h = x*width, y*height, w*width, h*height
        if min(w, h) < 4:
            continue
        cr.rectangle(x+1.5, y+1.5, w-3, h-3)
        ink(0.30 if selected else 0.13)
        cr.fill_preserve()
        ink(0.85 if selected else 0.35)
        cr.set_line_width(1)
        cr.stroke()
        if min(w, h) >= 24:
            icon = area.create_pango_layout(ws.app_icon(app))
            icon.set_font_description(Pango.FontDescription('Symbols Nerd Font Mono 11'))
            iw, ih = icon.get_pixel_size()
            cr.move_to(x+(w-iw)/2, y+(h-ih)/2)
            ink(0.95)
            PangoCairo.show_layout(cr, icon)


class Overview:
    def __init__(self, win, box, close, monitor):
        self.win, self.box = win, box
        self.busy = self.closed = False
        self.focused = None
        win.connect('destroy', self.destroy)
        header = Gtk.Box(spacing=10)
        self.title = Gtk.Label(label='Spaces', xalign=0)
        self.title.get_style_context().add_class('workspace-title')
        header.pack_start(self.title, True, True, 0)
        self.level = Gtk.Button(label='Workspaces', sensitive=False)
        self.level.connect('clicked', self.toggle_level)
        header.pack_start(self.level, False, False, 0)
        self.move = Gtk.ToggleButton(label='Move window', sensitive=False)
        self.move.get_style_context().add_class('workspace-move')
        header.pack_start(self.move, False, False, 0)
        header.pack_end(close, False, False, 0)
        box.pack_start(header, False, False, 0)
        bounds = monitor.get_geometry() if monitor else None
        width, height = (bounds.width, bounds.height) if bounds else (1000, 800)
        self.columns = max(2, min(5, (width - 64) // 176))
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_size_request(self.columns * 176, max(120, min(height - 230, 294)))
        self.grid = Gtk.Grid(column_spacing=8, row_spacing=8, column_homogeneous=True)
        scroll.add(self.grid)
        box.pack_start(scroll, True, True, 0)
        self.toolbar = Gtk.Box(spacing=6)
        self.number = Gtk.SpinButton.new_with_range(1, 10, 1)
        self.number.set_numeric(True)
        self.number.set_tooltip_text('Workspace within this space · 1–10')
        self.number.connect('activate', self.jump)
        self.name = Gtk.Entry(max_length=32, width_chars=10, placeholder_text='Workspace name')
        self.name.set_tooltip_text('Save a blank name to reset')
        self.name.connect('activate', self.save)
        save = Gtk.Button(label='Save name')
        save.connect('clicked', self.save)
        go = Gtk.Button(label='Go')
        go.connect('clicked', self.jump)
        for control in (self.number, self.name, save, go):
            self.toolbar.pack_start(control, control == self.name, True, 0)
        self.toolbar.show_all()
        self.toolbar.hide()
        self.toolbar.set_no_show_all(True)
        box.pack_start(self.toolbar, False, False, 0)
        self.status = Gtk.Label(label='Reading spaces…', xalign=0)
        self.status.get_style_context().add_class('muted')
        self.status.set_ellipsize(Pango.EllipsizeMode.END)
        box.pack_start(self.status, False, False, 0)
        self.run(snapshot, self.loaded, 'Cannot read Hyprland workspaces.')

    def destroy(self, *_):
        self.closed = True

    def run(self, action, done, error):
        if self.busy:
            return
        self.busy = True
        def finish(success, result):
            if not self.closed:
                self.busy = False
                if success:
                    done(result)
                else:
                    self.status.set_text(error)
        def worker():
            try:
                result = action()
            except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError):
                GLib.idle_add(finish, False, None)
            else:
                GLib.idle_add(finish, True, result)
        threading.Thread(target=worker, daemon=True).start()

    def loaded(self, data):
        self.active, self.screens, self.clients, self.focused, self.names = data
        if self.focused:
            self.move.set_sensitive(True)
            self.move.set_tooltip_text(f'Move {self.focused[1]} without following it')
        self.active_space = ws.space_offset(self.active) // 10 + 1
        self.active_slot = self.active - ws.space_offset(self.active) if 1 <= self.active <= 100 else 1
        self.level.set_sensitive(True)
        self.number.connect('value-changed', self.pick)
        self.win.connect('key-press-event', self.key)
        self.show_spaces()

    def show_spaces(self):
        self.offset = None  # The top level selects a group, not a local slot.
        self.title.set_text('Spaces')
        self.level.set_label('Workspaces')
        self.toolbar.hide()
        self.status.set_text('1–9, 0 · Switch space     Shift + number · Move     Right-click · View workspaces')
        self.render()

    def toggle_level(self, *_):
        if self.offset is None:
            self.select_space(self.active_space)
        else:
            self.show_spaces()

    def select_space(self, group):
        self.offset = (group - 1) * 10
        self.title.set_text(f'Space {group} · Workspaces')
        self.level.set_label('← All spaces')
        self.toolbar.show()
        self.number.set_value(self.active_slot)
        self.pick(self.number)
        self.status.set_text('1–9, 0 · Switch desktop     Shift + number · Move     Right-click · Name')
        self.render()

    def render(self):
        for child in self.grid.get_children():
            child.destroy()
        groups = self.offset is None
        focus = self.active_space if groups else self.number.get_value_as_int()
        for index in range(10):
            slot = index + 1
            area = Gtk.DrawingArea()
            area.set_size_request(118, 72)
            if groups:
                current = slot == self.active_space
                slots = [self.clients.get(index * 10 + i, []) for i in range(1, 11)]
                count = sum(map(len, slots))
                occupied = sum(bool(apps) for apps in slots)
                title = f'Space {slot}' + (' · Current' if current else '')
                windows = '1 window' if count == 1 else f'{count} windows'
                detail = f'{occupied}/10 · {windows}' if count else 'Empty'
                area.connect('draw', space_preview, slots, self.active_slot if current else None)
            else:
                n = self.offset + slot
                current = n == self.active
                apps = self.clients.get(n, [])
                title = f'{slot}   {self.names[n]}' if n in self.names else f'Workspace {slot}'
                detail = ', '.join(app for app, *_ in apps) or 'Empty'
                if n in self.screens:
                    detail = self.screens[n] + ' · ' + detail
                area.connect('draw', preview, apps)
            button = Gtk.Button()
            style = button.get_style_context()
            style.add_class('workspace-tile')
            if current:
                style.add_class('workspace-current')
            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            for text in (title, detail):
                label = Gtk.Label(label=text, xalign=0, max_width_chars=16, ellipsize=Pango.EllipsizeMode.END)
                content.pack_start(label, False, False, 0)
            content.pack_start(area, False, False, 0)
            content.reorder_child(area, 1)
            button.add(content)
            button.set_tooltip_text(title + '\n' + detail)
            button.connect('clicked', lambda _, target=slot: self.choose(target))
            button.connect('button-press-event', self.edit, slot)
            self.grid.attach(button, index % self.columns, index // self.columns, 1, 1)
            if slot == focus:
                selected = button
        self.grid.show_all()
        selected.grab_focus()

    def key(self, win, event):
        if isinstance(win.get_focus(), Gtk.Entry):
            return False
        key = Gdk.keyval_to_lower(event.keyval)
        if key == Gdk.KEY_BackSpace and self.offset is not None:
            self.show_spaces()
            return True
        # Shift+digit produces punctuation on many keyboard layouts.
        if event.state & Gdk.ModifierType.SHIFT_MASK:
            keymap = Gdk.Keymap.get_for_display(win.get_display())
            key = keymap.translate_keyboard_state(event.hardware_keycode, Gdk.ModifierType(0), event.group)[1]
        if Gdk.KEY_0 <= key <= Gdk.KEY_9:
            self.choose(key - Gdk.KEY_0 or 10, bool(event.state & Gdk.ModifierType.SHIFT_MASK))
            return True
        return False

    def choose(self, number, move=False):
        address = None
        if move or self.move.get_active():
            if not self.focused:
                self.status.set_text('No movable window on the current workspace.')
                return
            address = self.focused[0]
        target = (number - 1) * 10 + self.active_slot if self.offset is None else self.offset + number
        self.run(lambda: dispatch(target, address), lambda _: self.win.destroy(), 'Hyprland could not complete the action.')

    def jump(self, *_):
        self.number.update()
        self.choose(self.number.get_value_as_int())

    def pick(self, spin):
        self.name.set_text(self.names.get(self.offset + spin.get_value_as_int(), ''))

    def edit(self, _, event, number):
        if event.button != 3:
            return False
        if self.offset is None:
            self.select_space(number)
            return True
        self.number.set_value(number)
        self.name.grab_focus()
        self.name.select_region(0, -1)
        return True

    def save(self, *_):
        number, name = self.number.get_value_as_int(), self.name.get_text()
        target = self.offset + number
        def saved(names):
            self.names = names
            self.render()
            self.status.set_text(f'Workspace {number} · ' + ('Name saved' if target in names else 'Name reset'))
        self.run(lambda: ws.rename(target, name), saved, 'Cannot save workspace name.')
