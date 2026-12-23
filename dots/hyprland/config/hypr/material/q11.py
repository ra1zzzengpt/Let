"""Keychron Q11 ANSI shortcut picker. Dimensions are in key pitches (1u)."""
import math
from pathlib import Path

import cairo
from gi.repository import Gdk, Gtk, Pango

from widgets import rounded


def connected():
    # The ISO model has a different product ID and physical key positions.
    return any(Path('/sys/bus/hid/devices').glob('0003:3434:01E0.*'))


# Q11 ANSI encoder, QMK Windows base layer. Each half is measured from the
# F6/F7 seam. Both spaces and both encoder presses share their XKB names.
ROWS = (
    ((-8.25, 'Dial'), (-7, 'Escape F1 F2 F3 F4 F5 F6'),
     (0, 'F7 F8 F9 F10 F11 F12 Insert Delete'), (8.25, 'Dial')),
    ((-8.25, 'M1'), (-7, 'grave 1 2 3 4 5 6'),
     (0, '7 8 9 0 minus equal BackSpace:2'), (8.25, 'Page_Up')),
    ((-8.25, 'M2'), (-7, 'Tab:1.5 Q W E R T'),
     (-.5, 'Y U I O P bracketleft bracketright backslash:1.5'), (8.25, 'Page_Down')),
    ((-8.25, 'M3'), (-7, 'Caps_Lock:1.75 A S D F G'),
     (-.25, 'H J K L semicolon apostrophe Return:2.25'), (8.25, 'Home')),
    ((-8.25, 'M4'), (-7, 'SHIFT:2.25 Z X C V B'),
     (.25, 'N M comma period slash SHIFT:1.75'), (7.25, 'Up')),
    ((-8.25, 'M5'), (-7, 'CTRL:1.25 SUPER:1.25 ALT:1.25 Fn:1.25 space:2.25'),
     (.25, 'space:2.75 ALT Fn CTRL'), (6.25, 'Left Down Right')),
)
LEGENDS = {
    'Escape': 'esc', 'Tab': 'tab', 'Home': 'home', 'Insert': 'ins', 'Delete': 'del', 'BackSpace': 'backspace',
    'Page_Up': 'pgup', 'Page_Down': 'pgdn', 'Caps_Lock': 'caps lock',
    'grave': '`', 'minus': '−', 'equal': '=', 'bracketleft': '[', 'bracketright': ']',
    'backslash': '\\', 'semicolon': ';', 'apostrophe': "'", 'comma': ',', 'period': '.',
    'slash': '/', 'Return': 'enter', 'space': '', 'Up': '↑', 'Left': '←',
    'Right': '→', 'Down': '↓', 'SHIFT': 'shift', 'SUPER': 'super', 'CTRL': 'ctrl', 'ALT': 'alt',
}
SHIFTED = dict(zip('1234567890', '!@#$%^&*()'))
SHIFTED.update(grave='~', minus='_', equal='+', bracketleft='{', bracketright='}', backslash='|',
               semicolon=':', apostrophe='"', comma='<', period='>', slash='?')
FIRMWARE = {'Fn', 'M1', 'M2', 'M3', 'M4', 'M5'}
DIAL = 'XF86AudioMute'
ARROWS = {'Up', 'Down', 'Left', 'Right'}


def layout(side):
    for row, groups in enumerate(ROWS):
        y = .37 + row + (.25 if row else 0)
        for x, group in groups[:2] if side < 0 else groups[2:]:
            for token in group.split():
                name, _, size = token.partition(':')
                width = float(size or 1)
                yield DIAL if name == 'Dial' else name, x, y, width
                x += width


KEYS = {side: tuple(layout(side)) for side in (-1, 1)}
PITCH_WIDTH, PITCH_HEIGHT = 21.3, 9
ANGLE, GAP = .068, .72


def transform(side, width, height, split):
    unit = min(width / PITCH_WIDTH, height / PITCH_HEIGHT)
    matrix = cairo.Matrix()
    matrix.translate(width / 2, height / 2)
    matrix.scale(unit, unit)
    matrix.translate(-.5 + side * GAP * split, -2.91)
    matrix.rotate(-side * ANGLE * split)
    return matrix


def key_at(px, py, width, height, split):
    for side in (-1, 1):
        inverse = transform(side, width, height, split)
        inverse.invert()
        x, y = inverse.transform_point(px, py)
        for name, left, top, size in KEYS[side]:
            if left <= x < left + size and top <= y < top + 1:
                return name
    return None


def mix(a, b, weight):
    return tuple(x + (y - x) * weight for x, y in zip(a, b))


BLACK = (0, 0, 0)
WHITE = (1, 1, 1)


def shade(cr, y, height, *colors):
    gradient = cairo.LinearGradient(0, y, 0, y + height)
    for i, rgb in enumerate(colors):
        gradient.add_color_stop_rgb(i / (len(colors) - 1), *rgb)
    cr.set_source(gradient)
    cr.fill()


def cable(cr, split, accent):
    # Right-angle USB-C plugs are attached to the top of each half.
    angle = ANGLE * split
    half = GAP * split
    x = half + .95 * math.cos(angle) - .5 * math.sin(angle)
    y = -.5 * math.cos(angle) - .95 * math.sin(angle)
    cr.move_to(-x, y)
    cr.curve_to(-.38, y, -.68, -1.42, 0, -1.42)
    cr.curve_to(.68, -1.42, .38, y, x, y)
    for size, rgb in ((.17, mix(BLACK, accent, .38)), (.132, (.09, .09, .09)), (.045, (.21, .21, .21))):
        cr.set_line_width(size)
        cr.set_source_rgb(*rgb)
        cr.stroke_preserve()
    cr.new_path()
    for side in (-1, 1):
        cr.save()
        cr.translate(side * half, 0)
        cr.rotate(-side * angle)
        cr.translate(side * .95, 0)
        rounded(cr, -.20, -.48, .4, .58, .03)
        cr.set_source_rgb(*mix(BLACK, accent, .45))
        cr.fill()
        rounded(cr, -.28, -.77, .56, .54, .055)
        shade(cr, -.77, .54, mix(BLACK, accent, .45), (.09, .09, .09))
        rounded(cr, -.13, -.58, .26, .055, .025)
        cr.set_source_rgb(*accent)
        cr.fill()
        cr.restore()


def chassis(cr, side, surface, accent):
    outer = -8.55 if side < 0 else 9.55
    # The staircase follows T/Y, G/H and B/N; in joined mode the edges mate.
    seam = [(0, 0), (0, 2.62), (-.5, 2.62), (-.5, 3.62), (-.25, 3.62),
            (-.25, 4.62), (.25, 4.62), (.25, 7)]
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    for dy, stroke, alpha in ((.22, .28, .10), (.18, .16, .22), (.11, .06, .65), (0, .05, 1)):
        cr.move_to(outer, dy)
        for x, y in seam:
            cr.line_to(x, y + dy)
        cr.line_to(outer, 7 + dy)
        cr.close_path()
        cr.set_line_width(stroke)
        cr.set_source_rgba(0, 0, 0, alpha)
        if not dy:
            cr.set_source_rgb(*mix(surface, accent, .27))
        cr.stroke_preserve()
        if dy:
            cr.fill()
        else:
            shade(cr, 0, 7, mix(surface, accent, .08), mix(surface, BLACK, .52), surface)


def dial(cr, x, y, base, accent, lit):
    cr.arc(x, y + .08, .47, 0, math.tau)
    cr.set_source_rgba(0, 0, 0, .8)
    cr.fill()
    cr.arc(x, y, .442, 0, math.tau)
    shade(cr, y - .45, .9, accent, base, accent if lit else BLACK)
    cr.arc(x, y, .40, 0, math.tau)
    g = cairo.RadialGradient(x - .13, y - .15, .02, x, y, .41)
    g.add_color_stop_rgb(0, *mix(base, WHITE, .19))
    g.add_color_stop_rgb(1, *base)
    cr.set_source(g)
    cr.fill()
    cr.set_line_width(.018)
    for i in range(40):
        a = i * math.tau / 40
        dx, dy = math.cos(a), math.sin(a)
        cr.move_to(x + .37 * dx, y + .37 * dy)
        cr.line_to(x + .43 * dx, y + .43 * dy)
    cr.set_source_rgba(0, 0, 0, .42)
    cr.stroke()
    cr.arc(x, y - .275, .036, 0, math.tau)
    cr.set_source_rgb(*accent)
    cr.fill()


def legend(cr, label, cx, cy, size, width, arrow=False):
    cr.select_font_face('DejaVu Sans' if arrow else 'Google Sans', 0, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(size)
    ext = cr.text_extents(label)
    if ext.width > width - .31:
        cr.set_font_size(size * (width - .31) / ext.width)
        ext = cr.text_extents(label)
    cr.move_to(cx - ext.width / 2 - ext.x_bearing, cy - ext.height / 2 - ext.y_bearing)
    cr.show_text(label)


def keycap(cr, name, x, y, w, colors, selected, hover, bound):
    surface, raised, accent, text, muted = colors
    base = mix(surface, muted, .07)
    if name == DIAL:
        dial(cr, x + .5, y + .47, base, accent, hover or selected or bound)
        return
    if name in ('Escape', 'Return'):
        base = mix(raised, accent, .68)
    elif name in ARROWS or name in ('F1', 'F2', 'F3', 'F4', 'F9', 'F10', 'F11', 'F12') or (
            w == 1 and -7 < x < 6 and 1 < y < 5):
        base = mix(raised, accent, .24)
    if selected:
        base = accent
    elif hover:
        base = mix(base, accent, .67)
    rounded(cr, x + .015, y + .05, w - .03, .965, .115)
    cr.set_source_rgba(*(accent if selected or hover else BLACK), .8)
    cr.fill()
    if hover:
        y -= .045
    # Sloped skirt and a shallow concave OSA face, with a bright upper lip.
    rounded(cr, x + .035, y + .025, w - .07, .94, .105)
    shade(cr, y, 1, mix(base, WHITE, .25), mix(base, BLACK, .15), mix(base, BLACK, .59))
    rounded(cr, x + .108, y + .075, w - .216, .758, .195)
    shade(cr, y, .87, mix(base, WHITE, .18), base, mix(base, WHITE, .095))
    ink = surface if selected or name in ('Escape', 'Return') or hover else text
    label = LEGENDS.get(name, name)
    cr.set_source_rgb(*ink)
    cx = x + w / 2
    if name in SHIFTED and cr.user_to_device_distance(1, 0)[0] >= 31:
        legend(cr, SHIFTED[name], cx, y + .295, .235, w)
        legend(cr, label, cx, y + .615, .26, w)
    elif label:
        size = .43 if name in ARROWS else .335 if len(label) == 1 else .27
        legend(cr, label, cx, y + .45, size, w, name in ARROWS)
    if name in ('F', 'J'):
        rounded(cr, cx - .095, y + .71, .19, .035, .015)
        cr.set_source_rgba(0, 0, 0, .35)
        cr.fill()
    if bound:
        rounded(cr, x + w / 2 - .16, y + .847, .32, .073, .036)
        cr.set_source_rgb(*accent)
        cr.fill()


class Keyboard(Gtk.DrawingArea):
    def __init__(self, app, shortcuts):
        super().__init__()
        self.split = True
        self.hover = None
        self.colors = [tuple(v / 255 for v in bytes.fromhex(c[1:])) for c in app.colors[1:]]
        self.actions = {}
        for item in shortcuts:
            mods, _, key = item['combo'].casefold().rpartition(' + ')
            self.actions[mods, key] = item['description'] or 'Assigned'
        self.set_size_request(-1, 200)
        self.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK |
                        Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect('motion-notify-event', self.motion)
        self.connect('leave-notify-event', lambda *_: self.highlight(None))
        self.connect('button-press-event', self.press)
        self.connect('draw', self.draw_board)

        self.card, inner = app.card(spacing=6)
        header = Gtk.Box(spacing=10)
        header.pack_start(app.label('Keychron Q11', 'card-title'), False, False, 0)
        header.pack_start(app.label('75% · ANSI', 'badge-pill'), False, False, 0)
        switch = Gtk.Switch(active=True, valign=Gtk.Align.CENTER)
        switch.connect('notify::active', self.toggle_split)
        header.pack_end(switch, False, False, 0)
        header.pack_end(app.label('Split', 'row-title'), False, False, 0)
        inner.pack_start(header, False, False, 0)
        inner.pack_start(self, False, False, 0)
        footer = Gtk.Box(spacing=10)
        self.combo = Gtk.Label()
        self.combo.get_style_context().add_class('combo-pill')
        footer.pack_start(self.combo, False, False, 0)
        self.hint = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END, width_chars=1)
        self.hint.get_style_context().add_class('row-desc')
        footer.pack_start(self.hint, True, True, 0)
        inner.pack_start(footer, False, False, 0)

    def do_get_request_mode(self):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_get_preferred_height_for_width(self, width):
        height = min(360, math.ceil(width * PITCH_HEIGHT / PITCH_WIDTH))
        return height, height

    def bind(self, toggles, entry):
        self.toggles, self.entry = toggles, entry
        for toggle in toggles.values():
            toggle.connect('toggled', self.sync)
        entry.connect('changed', self.sync)
        self.sync()

    def toggle_split(self, switch, *_):
        self.split = switch.get_active()
        self.queue_draw()

    def sync(self, *_):
        self.mods = [name for name, toggle in self.toggles.items() if toggle.get_active()]
        self.key = self.entry.get_text().strip()
        self.selected = {name.casefold() for name in [*self.mods, self.key]}
        prefix = ' + '.join(self.mods).casefold()
        self.bound = {key for mods, key in self.actions if mods == prefix}
        self.update_hint()
        self.queue_draw()

    def update_hint(self):
        key = self.hover or self.key
        combo = ' + '.join([*self.mods, key] if key else self.mods)
        if self.hover in FIRMWARE:
            combo = key
            hint = 'Firmware key · Use the XKB name sent by your QMK layout.'
        elif self.hover in self.toggles:
            combo = key
            hint = 'Click to toggle this modifier.'
        elif key:
            hint = self.actions.get((' + '.join(self.mods).casefold(), key.casefold()), 'No active shortcut reported.')
        else:
            hint = 'Click a key to select it. Lit bars show assigned shortcuts.'
        self.combo.set_text(combo or 'No modifiers')
        self.hint.set_text(hint)
        self.hint.set_tooltip_text(hint)

    def hit(self, event):
        return key_at(event.x, event.y, self.get_allocated_width(), self.get_allocated_height(), self.split)

    def motion(self, _, event):
        self.highlight(self.hit(event))

    def highlight(self, name):
        if self.hover == name:
            return
        self.hover = name
        cursor = 'pointer' if name and name not in FIRMWARE else 'default'
        self.get_window().set_cursor(Gdk.Cursor.new_from_name(self.get_display(), cursor))
        self.update_hint()
        self.queue_draw()

    def press(self, _, event):
        if event.button != 1 or event.type != Gdk.EventType.BUTTON_PRESS:
            return False
        name = self.hit(event)
        if name in self.toggles:
            toggle = self.toggles[name]
            toggle.set_active(not toggle.get_active())
        elif name and name not in FIRMWARE:
            self.entry.set_text(name)
        return True

    def draw_board(self, _, cr):
        width, height = self.get_allocated_width(), self.get_allocated_height()
        cr.save()
        cr.transform(transform(0, width, height, self.split))
        cable(cr, self.split, self.colors[2])
        cr.restore()
        for side in (-1, 1):
            cr.save()
            cr.transform(transform(side, width, height, self.split))
            chassis(cr, side, self.colors[0], self.colors[2])
            for name, x, y, size in KEYS[side]:
                keycap(cr, name, x, y, size, self.colors, name.casefold() in self.selected,
                       name == self.hover, name.casefold() in self.bound)
            cr.restore()
