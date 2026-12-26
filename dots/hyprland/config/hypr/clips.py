#!/usr/bin/env python3
"""Let Clips — record, trim, frame and share a local video."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time

import cairo
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_foreign('cairo')
from gi.repository import Gdk, Gio, GLib, Gtk, Pango

try:
    gi.require_version('Gst', '1.0')
    from gi.repository import Gst
except (ImportError, ValueError):
    Gst = None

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

# Hardware decoders can hand GPU DMABuf/CUDA buffers to CPU gtksink and produce black frames.
HW_DECODERS = (
    'nvh264dec', 'nvh265dec', 'nvav1dec', 'nvvp8dec', 'nvvp9dec',
    'vulkanh264dec', 'vaapidecodebin', 'vah264dec', 'vah265dec',
)
DEMUXERS = {
    '.mkv': 'matroskademux',
    '.webm': 'matroskademux',
    '.mp4': 'qtdemux',
    '.mov': 'qtdemux',
    '.m4v': 'qtdemux',
    '.ogg': 'oggdemux',
    '.ogv': 'oggdemux',
}


def add(parent, item, expand=False, style=None):
    if style:
        item.get_style_context().add_class(style)
    parent.pack_start(item, expand, expand, 0)
    return item


def button(box, text, callback, primary=False):
    item = add(box, Gtk.Button(label=text), style='primary' if primary else None)
    item.connect('clicked', lambda _: callback())
    return item


def open_folder(folder):
    folder = Path(folder)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        subprocess.Popen(['xdg-open', str(folder)], start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def stamp(seconds):
    minutes, rest = divmod(round(max(0.0, seconds) * 100), 6000)
    return f'{minutes:02}:{rest // 100:02}.{rest % 100:02}'


def window(width, height):
    win = Gtk.Window(title='Let Clips')
    win.set_default_size(width, height)
    win.get_style_context().add_class('clips')
    root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, border_width=18)
    win.add(root)
    heading = add(root, Gtk.Box(spacing=12))
    add(heading, Gtk.Label(label='Let Clips'), style='title')
    win.connect('destroy', lambda *_: Gtk.main_quit() if Gtk.main_level() else None)
    return win, root, heading


def gst_supported(path):
    """Return True only when GStreamer has gtksink, playbin, container demuxer & CPU decoder."""
    if Gst is None:
        return False
    for name in HW_DECODERS:
        factory = Gst.ElementFactory.find(name)
        if factory:
            factory.set_rank(Gst.Rank.NONE)
    if not (Gst.ElementFactory.find('playbin') and Gst.ElementFactory.find('gtksink')):
        return False
    demuxer = DEMUXERS.get(Path(path).suffix.lower())
    if demuxer and not Gst.ElementFactory.find(demuxer):
        return False
    if not (Gst.ElementFactory.find('avdec_h264') or Gst.ElementFactory.find('openh264dec')):
        return False
    return True


def _reap(proc):
    if proc is None:
        return
    try:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=0.4)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=0.4)
    except OSError:
        pass


class GstBackend:
    """Native GStreamer preview when all required demuxer/decoder plugins are installed."""
    def __init__(self, video, on_eos, on_error):
        self.video = video
        self.on_eos = on_eos
        self.on_error = on_error
        self.player = Gst.ElementFactory.make('playbin')
        sink = Gst.ElementFactory.make('gtksink')
        if not sink or not self.player:
            raise RuntimeError('GStreamer gtksink unavailable.')
        self.player.set_property('video-sink', sink)
        self.player.set_property('uri', video.path.as_uri())
        self.widget = sink.get_property('widget')
        self.bus = self.player.get_bus()
        self.bus.add_signal_watch()
        self.bus.connect('message', self._message)
        self.player.set_state(Gst.State.PAUSED)

    def _message(self, bus, message):
        if message.type == Gst.MessageType.EOS:
            self.on_eos()
        elif message.type == Gst.MessageType.ERROR:
            self.on_error()

    def play(self, start, end, mute):
        self.player.set_property('mute', mute)
        self.player.set_state(Gst.State.PLAYING)

    def pause(self):
        self.player.set_state(Gst.State.PAUSED)

    def seek(self, value):
        self.player.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH | Gst.SeekFlags.ACCURATE,
                                int(max(0.0, value) * Gst.SECOND))

    def set_mute(self, muted):
        self.player.set_property('mute', muted)

    def position(self):
        ok, pos = self.player.query_position(Gst.Format.TIME)
        return (pos / Gst.SECOND) if ok else None

    def cleanup(self):
        self.bus.remove_signal_watch()
        self.player.set_state(Gst.State.NULL)


class FFmpegBackend:
    """Zero-plugin FFmpeg + Cairo video preview (works even without gst-plugins-good)."""
    FPS = 30

    def __init__(self, video, on_eos, on_error):
        self.video = video
        self.on_eos = on_eos
        self.on_error = on_error
        self.size = media.preview_size(video)
        self.surface = None
        self.widget = Gtk.DrawingArea()
        self.widget.connect('draw', self._draw)
        self._lock = threading.Lock()
        self._closed = False
        self._play_gen = 0
        self._playing = False
        self._pos = 0.0
        self._vproc = None
        self._aproc = None
        self._aplay = None
        self._seek_event = threading.Event()
        self._seek_target = 0.0
        self._seek_pending = False
        threading.Thread(target=self._seek_loop, daemon=True).start()
        self.seek(0.0)

    def _draw(self, area, cr):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        cr.set_source_rgb(0.06, 0.06, 0.08)
        cr.paint()
        surf = self.surface
        if surf is None:
            return False
        left, top, _ = media.viewport(self.video, w, h)
        scale = min(w / self.size[0], h / self.size[1])
        cr.save()
        cr.translate(left, top)
        cr.scale(scale, scale)
        cr.set_source_surface(surf, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_BILINEAR)
        cr.paint()
        cr.restore()
        return False

    def _set_frame(self, buf, pos=None):
        if self._closed or buf is None:
            return
        w, h = self.size
        self.surface = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, w, h)
        if pos is not None:
            self._pos = pos
        self.widget.queue_draw()

    def _seek_loop(self):
        while not self._closed:
            self._seek_event.wait(0.5)
            self._seek_event.clear()
            while not self._closed:
                with self._lock:
                    if not self._seek_pending or self._playing:
                        break
                    target = self._seek_target
                    self._seek_pending = False
                buf = media.decode_frame(self.video, target, self.size)
                if buf is not None and not self._closed:
                    GLib.idle_add(self._set_frame, buf, target)

    def _stop_procs(self):
        with self._lock:
            self._playing = False
            self._play_gen += 1
            procs = (self._vproc, self._aproc, self._aplay)
            self._vproc = self._aproc = self._aplay = None
        for proc in procs:
            _reap(proc)

    def seek(self, value):
        value = max(0.0, min(self.video.duration, float(value)))
        self._stop_procs()
        with self._lock:
            self._pos = value
            self._seek_target = value
            self._seek_pending = True
        self._seek_event.set()

    def pause(self):
        self._stop_procs()

    def set_mute(self, muted):
        with self._lock:
            aproc, aplay = self._aproc, self._aplay
            if muted:
                self._aproc = self._aplay = None
        if muted:
            _reap(aproc)
            _reap(aplay)

    def position(self):
        return self._pos

    def play(self, start, end, mute):
        self._stop_procs()
        start = max(0.0, min(self.video.duration, float(start)))
        with self._lock:
            self._playing = True
            self._pos = start
            gen = self._play_gen
        threading.Thread(target=self._play_worker, args=(gen, start, end, mute), daemon=True).start()

    def _play_worker(self, gen, start, end, mute):
        w, h = self.size
        frame_bytes = w * h * 4
        vproc = aproc = aplay = None
        try:
            vproc = subprocess.Popen(media.stream_args(self.video, start, self.size, self.FPS),
                                     stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            if self.video.audio and not mute and shutil.which('paplay'):
                aproc = subprocess.Popen(media.audio_args(self.video, start),
                                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                aplay = subprocess.Popen(['paplay', '--raw', '--rate=48000', '--channels=2', '--format=s16ne',
                                          '--latency-msec=40', '--client-name=Let Clips'],
                                         stdin=aproc.stdout, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                aproc.stdout.close()
            with self._lock:
                if self._closed or self._play_gen != gen:
                    raise StopIteration
                self._vproc, self._aproc, self._aplay = vproc, aproc, aplay

            t0 = time.monotonic()
            idx = 0
            stream = vproc.stdout
            while not self._closed:
                with self._lock:
                    if self._play_gen != gen:
                        break
                chunk = bytearray()
                while len(chunk) < frame_bytes:
                    part = stream.read(frame_bytes - len(chunk))
                    if not part:
                        break
                    chunk.extend(part)
                if len(chunk) < frame_bytes:
                    GLib.idle_add(self._finish_eos, gen)
                    break
                pos = start + idx / self.FPS
                idx += 1
                if pos >= end:
                    GLib.idle_add(self._finish_eos, gen)
                    break
                wait = (t0 + idx / self.FPS) - time.monotonic()
                if wait > 0.002:
                    time.sleep(min(wait, 0.1))
                with self._lock:
                    if self._play_gen != gen:
                        break
                    self._pos = pos
                GLib.idle_add(self._set_frame, chunk, pos)
        except (OSError, StopIteration):
            pass
        finally:
            _reap(vproc)
            _reap(aproc)
            _reap(aplay)

    def _finish_eos(self, gen):
        with self._lock:
            if self._closed or self._play_gen != gen:
                return
        self.on_eos()

    def cleanup(self):
        self._closed = True
        self._seek_event.set()
        self._stop_procs()


class Home:
    def __init__(self):
        self.win, root, heading = window(520, 300)
        button(heading, 'Open video…', self.choose)
        button(heading, 'Open folder', lambda: open_folder(record.videos('Recordings')))
        add(root, Gtk.Label(label='Record your screen', xalign=0), style='muted')
        row = add(root, Gtk.Box(spacing=12, homogeneous=True))
        button(row, 'Select region', lambda: self.start('region'), True)
        button(row, 'Active display', lambda: self.start('full'))
        latest = record.latest_recording()
        if latest:
            button(root, f'Open latest · {latest.name}', lambda p=latest: self.open_file(p))
        prefs = record.load_prefs()
        audio_row = add(root, Gtk.Box(spacing=16))
        self.audio = add(audio_row, Gtk.CheckButton(label='Record system sound'))
        self.audio.set_active(prefs['audio'])
        self.mic = add(audio_row, Gtk.CheckButton(label='Record microphone'))
        self.mic.set_active(prefs['mic'])
        self.audio.connect('toggled', lambda *_: record.save_prefs(audio=self.audio.get_active()))
        self.mic.connect('toggled', lambda *_: record.save_prefs(mic=self.mic.get_active()))
        rec_dir = record.short_path(record.videos('Recordings'))
        clip_dir = record.short_path(record.videos('Clips'))
        folders = add(root, Gtk.Label(label=f'Recordings: {rec_dir}  ·  Clips: {clip_dir}', xalign=0), style='muted')
        folders.set_ellipsize(Pango.EllipsizeMode.END)
        folders.set_tooltip_text(f'Recordings: {record.videos("Recordings")}\nClips: {record.videos("Clips")}')
        add(root, Gtk.Label(label='Press Super + Shift + R, Ctrl + Print, or click REC to stop and edit.', xalign=0), style='muted')
        self.win.connect('key-press-event', lambda w, e: w.close() if e.keyval == Gdk.KEY_Escape else False)

    def start(self, mode):
        audio = self.audio.get_active()
        mic = self.mic.get_active()
        record.save_prefs(audio=audio, mic=mic)
        args = [sys.executable, str(Path(__file__).with_name('record.py')), mode,
                '--audio' if audio else '--no-audio',
                '--mic' if mic else '--no-mic']
        self.win.hide()
        Gdk.Display.get_default().sync()
        subprocess.Popen(args, start_new_session=True)
        self.win.destroy()

    def open_file(self, path):
        subprocess.Popen([sys.executable, str(Path(__file__)), str(path)])
        self.win.destroy()

    def choose(self):
        dialog = Gtk.FileChooserNative.new('Open video', self.win, Gtk.FileChooserAction.OPEN, 'Open', 'Cancel')
        dialog.set_local_only(True)
        dialog.set_current_folder(str(record.videos('Recordings')))
        videos = Gtk.FileFilter()
        videos.set_name('Video')
        videos.add_mime_type('video/*')
        dialog.add_filter(videos)
        if dialog.run() == Gtk.ResponseType.ACCEPT:
            self.open_file(dialog.get_filename())
        dialog.destroy()


class Editor:
    def __init__(self, video):
        self.video = video
        self.start, self.end = 0, video.duration
        self.crop = self.drag = self.job = None
        self.playing = False
        self.folder_target = video.path.parent
        self.win, root, heading = window(940, 660)
        self.win.connect('key-press-event', self.key)
        self.win.connect('delete-event', self.closing)
        name = add(heading, Gtk.Label(label=record.short_path(video.path), xalign=0), True, 'muted')
        name.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        name.set_tooltip_text(str(video.path))
        self.dimensions = add(heading, Gtk.Label(), style='time')
        button(heading, 'Open folder', lambda: open_folder(self.folder_target))
        self.tools = add(root, Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10), True)

        self.overlay = add(self.tools, Gtk.Overlay(), True)
        self.overlay.set_size_request(320, 180)
        self.stage = Gtk.Box()
        self.overlay.add(self.stage)
        self.canvas = Gtk.DrawingArea()
        self.overlay.add_overlay(self.canvas)
        self.canvas.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                               Gdk.EventMask.BUTTON1_MOTION_MASK)
        self.canvas.connect('button-press-event', self.begin_drag)
        self.canvas.connect('motion-notify-event', self.move_drag)
        self.canvas.connect('button-release-event', self.end_drag)
        self.canvas.connect('draw', self.draw_crop)

        self.backend = None
        self._mount_backend(prefer_gst=gst_supported(video.path))

        transport = add(self.tools, Gtk.Box(spacing=12), style='panel')
        self.play = button(transport, 'Play', self.toggle)
        self.position = add(transport, Gtk.Label(label=stamp(0)), style='time')
        self.timeline = add(transport, Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, video.duration, .01), True)
        self.timeline.set_draw_value(False)
        self.timeline.connect('change-value', self.scrub)
        add(transport, Gtk.Label(label=stamp(video.duration)), style='muted')
        self.mute = add(transport, Gtk.ToggleButton(label='Mute'))
        self.mute.set_sensitive(video.audio)
        self.mute.connect('toggled', lambda item: self.backend.set_mute(item.get_active()))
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
        self.info(f'Drag on the video to crop · I / O set start and end · Saved in {record.short_path(video.path.parent)}')
        self.refresh()
        self.timer = GLib.timeout_add(60, self.tick)
        self.win.connect('destroy', self.cleanup)

    def _mount_backend(self, prefer_gst=True):
        if self.backend is not None:
            self.backend.cleanup()
            for child in self.stage.get_children():
                self.stage.remove(child)
        if prefer_gst:
            try:
                self.backend = GstBackend(self.video, self._on_eos, self._fallback_to_ffmpeg)
            except RuntimeError:
                self.backend = FFmpegBackend(self.video, self._on_eos, self._on_error)
        else:
            self.backend = FFmpegBackend(self.video, self._on_eos, self._on_error)
        self.stage.pack_start(self.backend.widget, True, True, 0)
        self.backend.widget.show()

    def _fallback_to_ffmpeg(self):
        if isinstance(self.backend, FFmpegBackend):
            self._on_error()
            return
        pos = self.timeline.get_value() if hasattr(self, 'timeline') else 0.0
        self.playing = False
        if hasattr(self, 'play'):
            self.play.set_label('Play')
        self._mount_backend(prefer_gst=False)
        self.backend.seek(pos)

    def _on_eos(self):
        self.pause()
        self.seek(self.start)

    def _on_error(self):
        self.playing = False
        if hasattr(self, 'play'):
            self.play.set_sensitive(False)
        self.info('Preview unavailable. Check ffmpeg. You can still export.')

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
        self.backend.pause()
        self.play.set_label('Play')

    def seek(self, value):
        value = min(self.video.duration, max(0, value))
        self.timeline.set_value(value)
        self.position.set_text(stamp(value))
        self.backend.seek(value)

    def scrub(self, widget, kind, value):
        self.pause()
        self.seek(value)
        return True

    def toggle(self):
        if self.playing:
            self.pause()
        else:
            pos = self.timeline.get_value()
            if not self.start <= pos < self.end:
                pos = self.start
                self.seek(pos)
            self.backend.play(pos, self.end, self.mute.get_active())
            self.playing = True
            self.play.set_label('Pause')

    def tick(self):
        if self.playing:
            point = self.backend.position()
            if point is not None:
                if point >= self.end:
                    self.pause()
                    self.seek(self.start)
                else:
                    self.position.set_text(stamp(point))
                    self.timeline.set_value(point)
        return True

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
            self.folder_target = saved.parent
            shown = record.short_path(saved)
            self.info(f'Saved · {shown}')
            if copy:
                try:
                    subprocess.run(['wl-copy', '--type', 'text/uri-list'], input=(saved.as_uri() + '\r\n').encode(),
                                   check=True, timeout=4)
                    self.info(f'Saved and copied · {shown}')
                except (OSError, subprocess.SubprocessError):
                    self.info(f'Clipboard unavailable. Saved · {shown}')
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
        if self.backend is not None:
            self.backend.cleanup()


def main():
    os.umask(0o077)
    if Gst is not None:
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
