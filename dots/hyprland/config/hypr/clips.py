#!/usr/bin/env python3
"""Let Clips — record, trim, frame and share a local video."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('Gst', '1.0')
gi.require_foreign('cairo')
from gi.repository import Gdk, Gio, GLib, Gst, Gtk, Pango

import clip_media as media
import record


CSS = b'''
window { background: @surface; color: @text; }
.clips * { font-family: 'Google Sans', sans-serif; font-size: 14px; color: @text; }
.clips .title { color: @primary; font-size: 24px; font-weight: bold; }
.clips .muted { color: @muted; font-size: 13px; }
.clips .time { font-feature-settings: 'tnum'; font-weight: bold; color: @primary; }
.clips .panel { background: @raised; border-radius: 20px; padding: 10px 14px; }
.clips button { border-radius: 18px; border: 0; padding: 9px 16px; background: @raised; box-shadow: none; text-shadow: none; }
.clips button:disabled { opacity: 0.45; }
.clips button:hover { background: alpha(@primary, 0.25); }
.clips button:focus { box-shadow: inset 0 0 0 1px @primary; }
.clips button.primary, .clips button:checked { background: @primary; }
.clips button.primary label, .clips button:checked label { color: @on_primary; }
.clips scale trough { min-height: 7px; background: alpha(@primary, 0.25); border-radius: 8px; }
.clips scale highlight { background: @primary; }
.clips scale slider { background: @primary; min-width: 16px; min-height: 16px; border: none; }
'''


def add(parent, item, expand=False, style=None):
    if style:
        item.get_style_context().add_class(style)
    parent.pack_start(item, expand, expand, 0)
    return item


def button(box, text, callback, primary=False):
    item = add(box, Gtk.Button(label=text), style='primary' if primary else None)
    item.connect('clicked', lambda _: callback())
    return item


def stamp(seconds):
    minutes, rest = divmod(round(seconds * 100), 6000)
    return f'{minutes:02}:{rest // 100:02}.{rest % 100:02}'


def window(width, height):
    win = Gtk.Window(title='Let Clips')
    win.set_default_size(width, height)
    win.get_style_context().add_class('clips')
    root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, border_width=18)
    win.add(root)
    heading = add(root, Gtk.Box(spacing=16))
    add(heading, Gtk.Label(label='Let Clips'), style='title')
    win.connect('destroy', lambda *_: Gtk.main_quit() if Gtk.main_level() else None)
    return win, root, heading


class Home:
    def __init__(self):
        self.win, root, heading = window(460, 220)
        button(heading, 'Open video…', self.choose)
        add(root, Gtk.Label(label='Record your screen', xalign=0), style='muted')
        row = add(root, Gtk.Box(spacing=12, homogeneous=True))
        button(row, 'Select region', lambda: self.start('region'), True)
        button(row, 'Active display', lambda: self.start('full'))
        self.audio = add(root, Gtk.CheckButton(label='Include system sound · no microphone'))
        add(root, Gtk.Label(label='Press Ctrl + Print or click REC to stop and edit.', xalign=0), style='muted')
        self.win.connect('key-press-event', lambda w, e: w.close() if e.keyval == Gdk.KEY_Escape else False)

    def start(self, mode):
        args = [sys.executable, str(Path(__file__).with_name('record.py')), mode]
        if self.audio.get_active():
            args.append('--audio')
        self.win.hide()
        Gdk.Display.get_default().sync()
        subprocess.Popen(args, start_new_session=True)
        self.win.destroy()

    def choose(self):
        dialog = Gtk.FileChooserNative.new('Open video', self.win, Gtk.FileChooserAction.OPEN, 'Open', 'Cancel')
        dialog.set_local_only(True)
        videos = Gtk.FileFilter()
        videos.set_name('Video')
        videos.add_mime_type('video/*')
        dialog.add_filter(videos)
        if dialog.run() == Gtk.ResponseType.ACCEPT:
            subprocess.Popen([sys.executable, str(Path(__file__)), dialog.get_filename()])
            self.win.destroy()
        dialog.destroy()


class Editor:
    def __init__(self, video):
        self.video = video
        self.start, self.end = 0, video.duration
        self.crop = self.drag = self.job = None
        self.playing = False
        self.win, root, heading = window(940, 660)
        self.win.connect('key-press-event', self.key)
        self.win.connect('delete-event', self.closing)
        name = add(heading, Gtk.Label(label=video.path.name, xalign=0), True, 'muted')
        name.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        name.set_tooltip_text(str(video.path))
        self.dimensions = add(heading, Gtk.Label(), style='time')
        self.tools = add(root, Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10), True)
        self.player = Gst.ElementFactory.make('playbin')
        sink = Gst.ElementFactory.make('gtksink')
        if not sink or not self.player:
            raise RuntimeError('Install gst-plugin-gtk and gst-plugins-base for the video preview.')
        self.player.set_property('video-sink', sink)
        self.player.set_property('uri', video.path.as_uri())
        self.bus = self.player.get_bus()
        self.bus.add_signal_watch()
        self.bus.connect('message', self.message)
        overlay = add(self.tools, Gtk.Overlay(), True)
        overlay.set_size_request(320, 180)
        overlay.add(sink.get_property('widget'))
        self.canvas = Gtk.DrawingArea()
        overlay.add_overlay(self.canvas)
        self.canvas.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                               Gdk.EventMask.BUTTON1_MOTION_MASK)
        self.canvas.connect('button-press-event', self.begin_drag)
        self.canvas.connect('motion-notify-event', self.move_drag)
        self.canvas.connect('button-release-event', self.end_drag)
        self.canvas.connect('draw', self.draw_crop)

        transport = add(self.tools, Gtk.Box(spacing=12), style='panel')
        self.play = button(transport, 'Play', self.toggle)
        self.position = add(transport, Gtk.Label(label=stamp(0)), style='time')
        self.timeline = add(transport, Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, video.duration, .01), True)
        self.timeline.set_draw_value(False)
        self.timeline.connect('change-value', self.scrub)
        add(transport, Gtk.Label(label=stamp(video.duration)), style='muted')
        self.mute = add(transport, Gtk.ToggleButton(label='Mute'))
        self.mute.set_sensitive(video.audio)
        self.mute.connect('toggled', lambda item: self.player.set_property('mute', item.get_active()))
        edit = add(self.tools, Gtk.Box(spacing=8))
        self.mark_in = button(edit, 'Set start', lambda: self.mark(True))
        self.mark_out = button(edit, 'Set end', lambda: self.mark(False))
        self.length = add(edit, Gtk.Label(xalign=.5), True, 'time')
        button(edit, 'Reset edits', self.reset)
        footer = add(root, Gtk.Box(spacing=8))
        self.status = add(footer, Gtk.Label(xalign=0), True, 'muted')
        self.status.set_ellipsize(Pango.EllipsizeMode.END)
        self.spinner = add(footer, Gtk.Spinner())
        self.cancel = button(footer, 'Cancel', self.abort)
        self.cancel.set_no_show_all(True)
        self.actions = add(footer, Gtk.Box(spacing=8))
        button(self.actions, 'Save GIF', lambda: self.export('.gif'))
        button(self.actions, 'Save MP4', lambda: self.export('.mp4'))
        button(self.actions, 'Save & copy', lambda: self.export('.mp4', True), True)
        self.info('Drag on the video to crop. I / O set start and end.')
        self.refresh()
        self.player.set_state(Gst.State.PAUSED)
        self.timer = GLib.timeout_add(60, self.tick)
        self.win.connect('destroy', self.cleanup)

    def info(self, text):
        self.status.set_text(text)
        self.status.set_tooltip_text(text)

    def refresh(self):
        self.mark_in.set_label('Start  ' + stamp(self.start))
        self.mark_out.set_label('End  ' + stamp(self.end))
        self.length.set_text('Clip  ' + stamp(self.end - self.start))
        self.timeline.clear_marks()
        for value in (self.start, self.end):
            self.timeline.add_mark(value, Gtk.PositionType.BOTTOM, None)
        width, height = self.crop[2:] if self.crop else (self.video.width, self.video.height)
        self.dimensions.set_text(f'{width} × {height}')
        self.canvas.queue_draw()

    def reset(self):
        self.crop = None
        self.start, self.end = 0, self.video.duration
        self.mute.set_active(False)
        self.refresh()
        self.seek(0)

    def begin_drag(self, widget, event):
        if event.button == 1:
            self.pause()
            self.drag = (event.x, event.y)

    def move_drag(self, widget, event):
        if self.drag:
            size = widget.get_allocated_width(), widget.get_allocated_height()
            self.crop = media.crop_box(self.video, size, self.drag, (event.x, event.y))
            self.refresh()

    def end_drag(self, widget, event):
        self.move_drag(widget, event)
        self.drag = None

    def draw_crop(self, widget, cr):
        if not self.crop:
            return
        width, height = widget.get_allocated_width(), widget.get_allocated_height()
        left, top, scale = media.viewport(self.video, width, height)
        x, y, w, h = self.crop
        cr.rectangle(0, 0, width, height)
        cr.rectangle(left + (x + w) * scale, top + y * scale, -w * scale, h * scale)
        cr.set_source_rgba(0, 0, 0, .66)
        cr.fill()
        cr.rectangle(left + x * scale, top + y * scale, w * scale, h * scale)
        cr.set_source_rgb(1, 1, 1)
        cr.set_line_width(2)
        cr.stroke()

    def mark(self, first):
        point = self.timeline.get_value()
        if first and point < self.end:
            self.start = point
        elif not first and point > self.start:
            self.end = point
        else:
            self.info('Start must be before end.')
            return
        self.refresh()

    def pause(self):
        self.playing = False
        self.player.set_state(Gst.State.PAUSED)
        self.play.set_label('Play')

    def seek(self, value):
        value = min(self.video.duration, max(0, value))
        self.timeline.set_value(value)
        self.position.set_text(stamp(value))
        self.player.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH | Gst.SeekFlags.ACCURATE, int(value * Gst.SECOND))

    def scrub(self, widget, kind, value):
        self.pause()
        self.seek(value)
        return True

    def toggle(self):
        if self.playing:
            self.pause()
        else:
            if not self.start <= self.timeline.get_value() < self.end:
                self.seek(self.start)
            self.player.set_state(Gst.State.PLAYING)
            self.playing = True
            self.play.set_label('Pause')

    def tick(self):
        if self.playing:
            ok, pos = self.player.query_position(Gst.Format.TIME)
            if ok:
                point = pos / Gst.SECOND
                if point >= self.end:
                    self.pause()
                    self.seek(self.start)
                else:
                    self.position.set_text(stamp(point))
                    self.timeline.set_value(point)
        return True

    def message(self, bus, message):
        if message.type == Gst.MessageType.EOS:
            self.pause()
            self.seek(self.start)
        elif message.type == Gst.MessageType.ERROR:
            self.playing = False
            self.play.set_sensitive(False)
            self.info('Preview unavailable. Check gst-libav. You can still export.')

    def key(self, win, event):
        if event.keyval == Gdk.KEY_Escape:
            win.close()
            return True
        if self.job:
            return False
        action = {Gdk.KEY_space: self.toggle, Gdk.KEY_i: lambda: self.mark(True),
                  Gdk.KEY_o: lambda: self.mark(False), Gdk.KEY_Return: lambda: self.export('.mp4', True)}.get(event.keyval)
        if action:
            action()
            return True
        return False

    def export(self, suffix, copy=False):
        if self.job:
            return
        self.pause()
        self.cancelled = False
        self.temp = None
        try:
            directory = record.videos('Clips')
            with tempfile.NamedTemporaryFile(dir=directory, prefix='.export-', suffix=suffix, delete=False) as out:
                self.temp = Path(out.name)
            args = media.export_args(self.video, self.temp, self.start, self.end, self.crop, self.mute.get_active())
            self.job = Gio.Subprocess.new(args, Gio.SubprocessFlags.STDERR_PIPE)
        except (ValueError, OSError, GLib.Error) as error:
            if self.temp:
                self.temp.unlink(missing_ok=True)
            self.info(str(error))
            return
        self.actions.hide()
        self.cancel.show()
        self.spinner.start()
        self.tools.set_sensitive(False)
        self.info('Exporting clip…')
        self.job.communicate_utf8_async(None, None, self.finished, copy)

    def finished(self, job, result, copy):
        try:
            _, _, error = job.communicate_utf8_finish(result)
            if self.cancelled:
                self.info('Export cancelled.')
                return
            if not job.get_successful() or not self.temp.stat().st_size:
                self.info(error.strip() or 'Could not export this selection.')
                return
            name = time.strftime('Clip-%Y%m%d-%H%M%S-') + self.temp.stem.removeprefix('.export-')
            saved = self.temp.with_name(name + self.temp.suffix)
            self.temp.rename(saved)
            self.info(f'Saved · {saved}')
            if copy:
                try:
                    subprocess.run(['wl-copy', '--type', 'text/uri-list'], input=(saved.as_uri() + '\r\n').encode(),
                                   check=True, timeout=4)
                    self.info(f'Saved and copied · {saved}')
                except (OSError, subprocess.SubprocessError):
                    self.info(f'Clipboard unavailable. Saved · {saved}')
        except (GLib.Error, OSError) as error:
            self.info(str(error))
        finally:
            self.temp.unlink(missing_ok=True)
            self.job = None
            self.spinner.stop()
            self.tools.set_sensitive(True)
            self.cancel.hide()
            self.actions.show()

    def abort(self):
        if self.job:
            self.cancelled = True
            self.job.force_exit()

    def closing(self, *_):
        if self.job:
            self.info('Export in progress. Cancel it before closing.')
            return True
        return False

    def cleanup(self, *_):
        GLib.source_remove(self.timer)
        self.bus.remove_signal_watch()
        self.player.set_state(Gst.State.NULL)


def main():
    os.umask(0o077)
    Gst.init(None)
    style = Gtk.CssProvider()
    colors = Path(__file__).resolve().parents[1] / 'waybar/colors.css'
    style.load_from_data(colors.read_bytes() + CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    try:
        app = Editor(media.probe(Path(sys.argv[1]))) if sys.argv[1:] else Home()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        record.notify(f'Could not open video: {error}')
        return 1
    app.win.show_all()
    Gtk.main()
    return 0


if __name__ == '__main__':
    sys.exit(main())
