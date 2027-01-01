#!/usr/bin/env python3
"""GTK layer-shell wallpaper with optional supervised, muted video playback."""
from concurrent.futures import ThreadPoolExecutor
import fcntl
import math
import os
from pathlib import Path
import random
import signal
import time
import system_settings
from wallpaper_library import STATE, DEFAULT, ANIMATIONS, apply_random, read_settings, video_command

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GtkLayerShell', '0.1')
gi.require_foreign('cairo')
from gi.repository import Gdk, Gio, GLib, Gtk, GtkLayerShell as Layer
import cairo


DURATION = 0.55


class ShuffleTimer:
    """One timer per renderer, independent of the picker and monitor count."""
    def __init__(self, dispatch):
        self.dispatch = dispatch
        self.mode = 'off'
        self.timer = None

    def sync(self, settings, startup=False):
        mode = 'off' if settings.get('video') else settings.get('shuffle', 'off')
        if mode == self.mode:
            return  # A new current.png or a favorite edit must not reset the clock.
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
        self.mode = mode
        if mode == 'startup':
            if startup:
                self.dispatch(mode)
        elif mode != 'off':
            self.timer = GLib.timeout_add_seconds(int(mode) * 60, self.tick)

    def tick(self):
        self.dispatch(self.mode)
        return True


def paint(cr, w, h, image, alpha=1, zoom=1):
    factor = max(w/image.get_width(), h/image.get_height()) * zoom
    cr.save()
    cr.translate((w-image.get_width()*factor)/2, (h-image.get_height()*factor)/2)
    cr.scale(factor, factor)
    cr.set_source_surface(image, 0, 0)
    cr.get_source().set_extend(cairo.EXTEND_PAD)
    cr.paint_with_alpha(alpha)
    cr.restore()


def draw_frame(cr, w, h, old, image, transition, progress):
    if old is None or progress >= 1 or transition == 'off':
        paint(cr, w, h, image)
        return
    paint(cr, w, h, old)
    t = progress * progress * (3 - 2 * progress)
    cr.save()
    if transition == 'iris':
        cr.arc(w/2, h/2, math.hypot(w, h) * t / 2, 0, math.tau)
        cr.clip()
        paint(cr, w, h, image)
    elif transition == 'wipe':
        x = (w + h * .35) * t
        cr.move_to(0, 0)
        cr.line_to(x, 0)
        cr.line_to(x - h * .35, h)
        cr.line_to(0, h)
        cr.close_path()
        cr.clip()
        paint(cr, w, h, image)
    else:
        paint(cr, w, h, image, t, 1 + .12 * (1 - t) if transition == 'zoom' else 1)
    cr.restore()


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
    def image_stamp():
        try:
            stat = (STATE/'current.png').stat()
            return stat.st_ino, stat.st_mtime_ns
        except OSError:
            return None

    stamp = image_stamp()
    surface = load_image()
    previous = None
    transition = 'off'
    started = 0.0
    ticking = None
    windows = {}
    worker = ThreadPoolExecutor(max_workers=1)
    shuffle_job = None

    def shuffle(mode):
        nonlocal shuffle_job
        if shuffle_job is None or shuffle_job.done():
            shuffle_job = worker.submit(apply_random, mode)

    timer = ShuffleTimer(shuffle)
    player = None
    command = None

    def ended(child, result):
        nonlocal player, command
        child.wait_finish(result)
        if player is child:
            player = command = None
            for win in windows.values():
                win.show_all()

    def sync_video(settings):
        nonlocal player, command
        wanted = video_command(settings.get('video'))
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

    def draw(widget, cr):
        progress = (time.monotonic() - started) / DURATION
        draw_frame(cr, widget.get_allocated_width(), widget.get_allocated_height(),
                   previous, surface, transition, progress)
        return True

    def animate(widget, clock):
        nonlocal previous, ticking
        for win in windows.values(): win.queue_draw()
        if previous is None or time.monotonic() - started >= DURATION:
            previous = ticking = None
            return False
        return True

    def image_ready(future, requested):
        nonlocal surface, previous, transition, started, ticking
        if requested != stamp:
            return False
        settings = read_settings()
        transition = settings.get('transition', 'random')
        if (player or not windows or not Gtk.Settings.get_default().get_property('gtk-enable-animations')
                or not system_settings.read()['animations']):
            transition = 'off'
        elif transition == 'random':
            # Pick once, so every monitor and every frame uses the same effect.
            transition = random.choice(tuple(ANIMATIONS))
        previous = surface if transition != 'off' else None
        surface = future.result()
        started = time.monotonic()
        if previous is not None and ticking is None:
            ticking = next(iter(windows.values()))
            ticking.add_tick_callback(animate)
        for win in windows.values(): win.queue_draw()
        return False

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
        nonlocal ticking, previous
        win = windows.pop(monitor, None)
        if win:
            win.destroy()
            if win is ticking:
                ticking = previous = None
                for other in windows.values(): other.queue_draw()

    def reload():
        nonlocal stamp
        settings = read_settings()
        sync_video(settings)
        timer.sync(settings)
        # settings.json also changes for favorites and preferences. Only decode
        # and animate on an actual image replacement, never on a metadata edit.
        current = image_stamp()
        if current != stamp:
            stamp = current
            future = worker.submit(load_image)
            future.add_done_callback(lambda f: GLib.idle_add(image_ready, f, current))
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

    settings = read_settings()
    sync_video(settings)
    timer.sync(settings, startup=True)
    for i in range(display.get_n_monitors()):
        add_monitor(display, display.get_monitor(i))
    display.connect('monitor-added', add_monitor)
    display.connect('monitor-removed', remove_monitor)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGHUP, reload)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda: Gtk.main_quit() or False)
    try:
        Gtk.main()
    finally:
        timer.sync({})
        worker.shutdown(wait=False, cancel_futures=True)
        if player:
            player.force_exit()
            player.wait(None)


if __name__ == '__main__':
    main()
