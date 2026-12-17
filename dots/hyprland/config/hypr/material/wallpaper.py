#!/usr/bin/env python3
"""GTK layer-shell wallpaper with optional supervised, muted video playback."""
import fcntl
import os
from pathlib import Path
import signal
import time
from wallpaper_library import STATE, DEFAULT, read_settings, video_command

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GtkLayerShell', '0.1')
gi.require_foreign('cairo')
from gi.repository import Gdk, Gio, GLib, Gtk, GtkLayerShell as Layer
import cairo


def main():
    runtime = Path(os.environ['XDG_RUNTIME_DIR']) / 'homelet-material-wallpaper.lock'
    lock = runtime.open('w')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return
    display = Gdk.Display.get_default()
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    def load_image():
        try: return cairo.ImageSurface.create_from_png(str(STATE/'current.png'))
        except (OSError, cairo.Error): return cairo.ImageSurface.create_from_png(str(DEFAULT))
    surface = [load_image()]
    previous = [None]
    started = [0.0]
    ticking = [False]
    windows = {}

    player = None
    command = None

    def ended(child, result):
        nonlocal player, command
        child.wait_finish(result)
        if player is child:
            player = command = None
            for win in windows.values():
                win.show_all()

    def sync_video():
        nonlocal player, command
        wanted = video_command(read_settings().get('video'))
        if wanted == command:
            return
        if player:
            player.force_exit()
            player = command = None
        if wanted:
            try:
                player = Gio.Subprocess.new(wanted, Gio.SubprocessFlags.NONE)
            except GLib.Error:
                pass  # Keep the static fallback if the optional player disappears.
            else:
                command = wanted
                player.wait_async(None, ended)
        for win in windows.values():
            win.hide() if player else win.show_all()

    def paint(widget, cr, image, alpha=1):
        w, h = widget.get_allocated_width(), widget.get_allocated_height()
        factor = max(w/image.get_width(), h/image.get_height())
        cr.save()
        cr.translate((w-image.get_width()*factor)/2, (h-image.get_height()*factor)/2)
        cr.scale(factor, factor)
        cr.set_source_surface(image, 0, 0)
        cr.paint_with_alpha(alpha)
        cr.restore()

    def draw(widget, cr):
        progress = min(1.0, (time.monotonic()-started[0])/.45)
        if previous[0] is not None and progress < 1:
            paint(widget, cr, previous[0])
            paint(widget, cr, surface[0], 1-(1-progress)**3)
        else:
            paint(widget, cr, surface[0])
        return True

    def animate(widget, clock):
        for win in windows.values(): win.queue_draw()
        if time.monotonic()-started[0] >= .45:
            previous[0] = None; ticking[0] = False
            return False
        return True

    def add_monitor(_, monitor):
        win = Gtk.Window()
        win.set_title('Let wallpaper')
        win.set_accept_focus(False)
        Layer.init_for_window(win)
        Layer.set_namespace(win, 'homelet-wallpaper')
        Layer.set_monitor(win, monitor)
        Layer.set_layer(win, Layer.Layer.BACKGROUND)
        Layer.set_keyboard_mode(win, Layer.KeyboardMode.NONE)
        Layer.set_exclusive_zone(win, -1)
        for edge in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_anchor(win, edge, True)
        win.connect('draw', draw)
        win.connect('realize', lambda w: w.get_window().input_shape_combine_region(cairo.Region(), 0, 0))
        windows[monitor] = win
        if not player:
            win.show_all()

    def remove_monitor(_, monitor):
        win = windows.pop(monitor, None)
        if win:
            win.destroy()

    def reload():
        sync_video()
        previous[0], surface[0] = surface[0], load_image()
        started[0] = time.monotonic()
        if not player and not ticking[0] and windows:
            ticking[0] = True
            next(iter(windows.values())).add_tick_callback(animate)
        for win in windows.values(): win.queue_draw()
        return True

    pending = [None]
    def changed(monitor, file, other, event):
        if not any(f and f.get_basename() in ('current.png', 'settings.json') for f in (file, other)): return
        if pending[0]: GLib.source_remove(pending[0])
        def refresh():
            pending[0] = None; reload(); return False
        pending[0] = GLib.timeout_add(100, refresh)
    watcher = Gio.File.new_for_path(str(STATE)).monitor_directory(Gio.FileMonitorFlags.NONE, None)
    watcher.connect('changed', changed)

    sync_video()
    for i in range(display.get_n_monitors()):
        add_monitor(display, display.get_monitor(i))
    display.connect('monitor-added', add_monitor)
    display.connect('monitor-removed', remove_monitor)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGHUP, reload)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda: Gtk.main_quit() or False)
    try:
        Gtk.main()
    finally:
        if player:
            player.force_exit()
            player.wait(None)


if __name__ == '__main__':
    main()
