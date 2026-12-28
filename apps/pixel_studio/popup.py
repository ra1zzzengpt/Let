"""Center the updater like App Activity, with a dialog fallback outside Wayland."""
from pathlib import Path
import sys

import gi
from gi.repository import Gdk, Gtk

try:
    gi.require_version('GtkLayerShell', '0.1')
    from gi.repository import GtkLayerShell as Layer
except (ValueError, ImportError):
    Layer = None

# Use the same connector/scale matching as the Waybar panels, not the primary output.
sys.path.append(str(Path(__file__).resolve().parents[2] / 'dots/hyprland/config/waybar'))
import popup_position


def _center(win, monitor):
    Layer.init_for_window(win)
    Layer.set_namespace(win, 'minimal-popup')
    Layer.set_layer(win, Layer.Layer.OVERLAY)
    Layer.set_keyboard_mode(win, Layer.KeyboardMode.EXCLUSIVE)
    # No anchors. Ignore the Waybar reservation so the panel is centered on the output.
    Layer.set_exclusive_zone(win, -1)
    if monitor:
        Layer.set_monitor(win, monitor)


class UpdaterPopup:
    def __init__(self, win, root, width, height):
        self.win = win
        self.layered = Layer is not None and Layer.is_supported()
        self.choosing = False
        self.monitor = popup_position.resolve_monitor(popup_position.capture() if self.layered else None)
        win.set_decorated(False)
        win.set_resizable(False)
        if self.layered:
            _center(win, self.monitor)
            display = win.get_display()
            handler = display.connect('monitor-removed', self._monitor_removed)
            win.connect('destroy', lambda *_: display.disconnect(handler))
        else:
            win.set_type_hint(Gdk.WindowTypeHint.DIALOG)
            win.set_position(Gtk.WindowPosition.CENTER)
        # Constrain the natural size even when a notice grows or the display is scaled.
        self.frame = Gtk.ScrolledWindow()
        self.frame.add(root)
        win.add(self.frame)
        self.size = width, height
        self._resize()

    def _resize(self):
        width, height = self.size
        if self.monitor:
            bounds = self.monitor.get_geometry()
            if bounds.width > 40 and bounds.height > 40:
                width = min(width, bounds.width - 40)
                height = min(height, bounds.height - 40)
        self.frame.set_size_request(width, height)

    def _monitor_removed(self, display, monitor):
        if monitor == self.monitor:
            self.win.destroy()

    def activate_again(self, busy):
        if self.choosing:
            return
        if not self.layered:
            self.win.present()
            return
        if busy:
            return
        monitor = popup_position.resolve_monitor(popup_position.capture())
        if monitor == self.monitor:
            self.win.destroy()
        else:
            # Keep current tab, pending authorizations and the running ADB worker.
            self.win.hide()
            self.monitor = monitor
            self._resize()
            Layer.set_monitor(self.win, monitor)
            self.win.show()

    def choose(self, dialog):
        # A normal xdg toplevel would be behind the overlay and unable to receive keys.
        if self.layered:
            dialog.set_transient_for(None)
            _center(dialog, self.monitor)
        self.choosing = True
        try:
            if dialog.run() == Gtk.ResponseType.OK:
                return dialog.get_filename()
        finally:
            dialog.destroy()
            self.choosing = False
