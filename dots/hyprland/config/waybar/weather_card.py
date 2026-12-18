"""On-demand full weather face for Waybar, using Let's desktop artwork."""
from pathlib import Path
import sys
import threading

from gi.repository import Gtk, GLib
import palettes
import weather

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'hypr/material'))
from widgets import weather_face


def add_weather(box, window):
    colors = palettes.PALETTES[palettes.selected()]
    area = Gtk.DrawingArea()
    area.set_size_request(510, 408)
    reading = None

    def draw(_, cr):
        cr.save()
        cr.scale(1.7, 1.7)
        weather_face(cr, reading or {}, colors, reading == {}, panel=True)
        cr.restore()
        return False

    def received(data):
        nonlocal reading
        if area.get_parent() is not None:
            reading = data
            area.queue_draw()
        return False

    def fetch():
        try:
            data = weather.weather(details=True)
        except weather.ERRORS:
            data = {}
        GLib.idle_add(received, data)

    area.connect('draw', draw)
    box.pack_start(area, False, False, 0)
    threading.Thread(target=fetch, daemon=True).start()
