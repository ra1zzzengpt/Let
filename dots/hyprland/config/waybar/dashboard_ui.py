"""Shared GTK components for the Let dashboards."""
from gi.repository import Gtk, Pango


def styled(widget, style):
    widget.get_style_context().add_class(style)
    return widget


def pack(parent, child, expand=False):
    parent.pack_start(child, expand, expand, 0)
    return child


def label(parent, text, style='muted', expand=False, align=0):
    return pack(parent, styled(Gtk.Label(label=text, xalign=align), style), expand)


def button(parent, text, callback):
    item = pack(parent, Gtk.Button(label=text), parent.get_homogeneous())
    item.connect('clicked', lambda _: callback())
    return item


def short(item, maximum=24):
    item.set_max_width_chars(maximum)
    item.set_ellipsize(Pango.EllipsizeMode.END)
    item.set_tooltip_text(item.get_text())
    return item


def color(cr, value, alpha=1):
    cr.set_source_rgba(*(int(value[i:i+2],16)/255 for i in (1,3,5)), alpha)


def stat(parent, value, name):
    card = pack(parent, styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2), 'dash-stat'), True)
    label(card, value, 'dash-value', align=.5)
    label(card, name, 'dash-sub', align=.5)
