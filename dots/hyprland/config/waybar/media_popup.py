"""MPRIS turntable, output spectrum and compact mixer for the Waybar popup."""
import math
from pathlib import Path
import sys
import threading
import time

import cairo
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GdkPixbuf', '2.0')
gi.require_version('Playerctl', '2.0')
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango, Playerctl

from audio_popup import AudioPanel
from media_player import select_player
import palettes
import typing_sound

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'hypr/material'))
import widget_music
from widget_audio import Spectrum
from widgets import color, rounded


def _rgb(value):
    return tuple(int(value[i:i + 2], 16) / 255 for i in (1, 3, 5))


def _stamp(usec):
    seconds = max(0, int(usec) // 1_000_000)
    return f'{seconds // 60}:{seconds % 60:02}'


def _label(style, caption=''):
    label = Gtk.Label(label=caption, xalign=0, ellipsize=Pango.EllipsizeMode.END)
    label.set_single_line_mode(True)
    label.set_max_width_chars(1)  # Expand into the column; never widen it for metadata.
    label.get_style_context().add_class(style)
    return label


def _disc(cr, size, colors, cover, angle, levels):
    _, surface, raised, accent, fg, _ = colors
    cr.save()
    cr.translate(size / 2, size / 2)
    cr.scale(size / 224, size / 224)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    radius = 86 + 2 * sum(levels[:3]) / 300
    # Mirror the output bands around the spindle, interpolating the gaps.
    for i in range(96):
        band = min(i, 96 - i) * (len(levels) - 1) / 48
        a, b = math.floor(band), math.ceil(band)
        level = (levels[a] + (levels[b] - levels[a]) * (band - a)) / 100
        cr.rotate(math.tau / 96)
        color(cr, accent, .32 + .68 * level)
        cr.set_line_width(3.2)
        cr.move_to(0, radius + 5)
        cr.line_to(0, radius + 7 + 14 * level)
        cr.stroke()

    cr.arc(0, 0, radius, 0, math.tau)
    color(cr, surface)
    cr.fill_preserve()
    cr.save()
    cr.clip()
    cr.rotate(angle)
    if cover:
        w, h = cover.get_width(), cover.get_height()
        scale = radius * 2 / min(w, h)
        cr.scale(scale, scale)
        Gdk.cairo_set_source_pixbuf(cr, cover, -w / 2, -h / 2)
        cr.paint()
    else:
        # A pressed vinyl sleeve also works for players without local artwork.
        sheen = cairo.LinearGradient(-65, -60, 65, 60)
        for p, opacity in ((0, .03), (.28, .32), (.49, .03), (.72, .22), (1, .02)):
            sheen.add_color_stop_rgba(p, *_rgb(accent), opacity)
        cr.set_source(sheen)
        cr.paint()
        color(cr, accent)
        cr.arc(0, 0, 33, 0, math.tau)
        cr.fill()
        color(cr, surface, .75)
        cr.set_line_width(3)
        cr.arc(0, 0, 25, -.9, .8)
        cr.stroke()
    cr.restore()
    cr.set_line_width(1)
    for index in range(12):
        color(cr, fg if index % 2 == 0 else surface, .09 if cover else .23)
        cr.arc(0, 0, radius - index * 4.5, 0, math.tau)
        cr.stroke()
    for r, shade in ((13, accent), (12, surface), (8, raised), (4, surface)):
        color(cr, shade)
        cr.arc(0, 0, r, 0, math.tau)
        cr.fill()
    cr.restore()


def _wave(cr, width, height, colors, fraction, phase, dragging):
    _, surface, _, accent, fg, muted = colors
    cr.save()
    cr.translate(10, height / 2)
    span = max(1, width - 20)
    end = span * min(1, max(0, fraction))
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_width(4)
    if end + 12 < span:
        color(cr, muted, .27)
        cr.move_to(end + 12, 0)
        cr.line_to(span, 0)
        cr.stroke()
    color(cr, accent)
    if end > 0:
        for x in range(math.ceil(end)):
            fade = min(1, x / 10, (end - x) / 10)
            cr.line_to(x, 0 if dragging else 4 * fade * math.sin(.23 * x - phase))
        cr.line_to(end, 0)
        cr.stroke()
    for radius, shade in ((9, surface), (7 if dragging else 6, accent), (2, fg)):
        color(cr, shade)
        cr.arc(end, 0, radius, 0, math.tau)
        cr.fill()
    cr.restore()


class MediaCard:
    def __init__(self, box, header):
        self.colors = palettes.PALETTES[palettes.selected()]
        self.app = box.get_toplevel().get_application()
        self.manager = Playerctl.PlayerManager()
        self.players = {}
        self.buttons = {}
        self.alive = True
        self.playing = False
        self.length = self.position = 0
        self.drag = None
        self.track = self.art = self.cover = self.blur = None
        self.timer = self.animation = self.spectrum = None
        self.starting = False
        self.angle = 0
        self.last_frame = 0
        self.levels = [0] * 24
        box.set_spacing(12)
        box.get_style_context().add_class('media-popup')
        header.pack_start(Gtk.Image.new_from_icon_name('audio-x-generic-symbolic', Gtk.IconSize.BUTTON), False, False, 4)
        self.status = _label('popup-heading', 'Music')
        header.pack_start(self.status, True, True, 0)
        self.selector = Gtk.ComboBoxText(valign=Gtk.Align.CENTER)
        cell = self.selector.get_cells()[0]
        cell.set_property('ellipsize', Pango.EllipsizeMode.END)
        cell.set_property('max-width-chars', 19)
        self.selector.set_no_show_all(True)
        header.pack_start(self.selector, False, False, 0)

        self.hero = Gtk.Box(spacing=16)
        self.hero.connect('draw', self.background)
        box.pack_start(self.hero, False, False, 0)
        self.disc = Gtk.DrawingArea(valign=Gtk.Align.CENTER)
        self.disc.set_size_request(224, 224)
        self.disc.connect('draw', self.draw_disc)
        self.hero.pack_start(self.disc, False, False, 6)
        column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, valign=Gtk.Align.CENTER)
        column.set_size_request(270, -1)
        column.set_margin_end(18)
        self.hero.pack_start(column, True, True, 0)
        self.title = _label('media-title')
        self.artist = _label('media-artist')
        column.pack_start(self.title, False, False, 0)
        column.pack_start(self.artist, False, False, 0)
        pills = Gtk.Box(spacing=6)
        self.output = _label('media-pill', 'Audio')
        self.album = _label('media-pill')
        pills.pack_start(self.output, True, True, 0)
        pills.pack_start(self.album, True, True, 0)
        column.pack_start(pills, False, False, 3)
        self.wave = Gtk.DrawingArea()
        self.wave.set_size_request(-1, 28)
        self.wave.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                             Gdk.EventMask.BUTTON1_MOTION_MASK)
        self.wave.connect('draw', self.draw_wave)
        self.wave.connect('button-press-event', self.seek)
        self.wave.connect('motion-notify-event', self.seek)
        self.wave.connect('button-release-event', self.seek)
        column.pack_start(self.wave, False, False, 0)
        times = Gtk.Box()
        self.elapsed, self.duration = Gtk.Label(), Gtk.Label()
        times.get_style_context().add_class('media-times')
        times.pack_start(self.elapsed, False, False, 4)
        times.pack_end(self.duration, False, False, 4)
        column.pack_start(times, False, False, 0)
        controls = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
        controls.get_style_context().add_class('media-controls')
        for method, icon in (('shuffle', 'playlist-shuffle'), ('previous', 'skip-backward'),
                             ('play_pause', 'playback-start'), ('next', 'skip-forward'), ('loop', 'playlist-repeat')):
            button = Gtk.Button(valign=Gtk.Align.CENTER)
            self.buttons[method] = button
            self.icon(method, icon, method.capitalize())
            if method == 'play_pause':
                button.get_style_context().add_class('media-play')
            elif method in ('shuffle', 'loop'):
                button.get_style_context().add_class('media-aux')
            button.connect('clicked', self.action, method)
            controls.pack_start(button, False, False, 0)
        column.pack_start(controls, False, False, 3)
        self.lower_panel(box)
        self.message = _label('muted')
        self.message.set_no_show_all(True)
        box.pack_start(self.message, False, False, 0)
        self.handlers = [self.manager.connect('name-appeared', self.attach),
                         self.manager.connect('player-vanished', self.rebuild)]
        for name in self.manager.props.player_names:
            self.attach(self.manager, name, initial=True)
        self.changed = self.selector.connect('changed', self.update)
        self.rebuild()
        self.timer = GLib.timeout_add_seconds(1, self.update)
        box.connect('destroy', self.stop)

    def lower_panel(self, box):
        self.pages = Gtk.Stack(transition_type=Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        tabs = Gtk.StackSwitcher(stack=self.pages, halign=Gtk.Align.START)
        tabs.get_style_context().add_class('media-tabs')
        box.pack_start(tabs, False, False, 0)
        box.pack_start(self.pages, False, False, 0)
        self.graph = Gtk.DrawingArea()
        self.graph.set_size_request(-1, 165)
        self.graph.connect('draw', self.draw_levels)
        self.pages.add_titled(self.graph, 'spectrum', 'Spectrum')
        mixer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        streams = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.pages.add_titled(mixer, 'audio', 'Sound')
        self.pages.add_titled(streams, 'apps', 'Apps')
        self.mixer = AudioPanel(mixer, self.app, compact=True, streams_page=streams)
        self.mixer.icon.set_pixel_size(32)
        self.mixer.status.set_no_show_all(True)
        self.mixer.output_title.connect('notify::label', self.output_changed)
        self.lyrics = Gtk.Label(wrap=True, xalign=.5, yalign=0, justify=Gtk.Justification.CENTER,
                                wrap_mode=Pango.WrapMode.WORD_CHAR, max_width_chars=44)
        self.lyric_page = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.lyric_page.add(self.lyrics)

    def output_changed(self, label, *_):
        self.output.set_text(label.get_text())
        self.output.set_tooltip_text(label.get_text())
        self.sync_motion()

    def icon(self, key, icon, caption):
        button = self.buttons[key]
        if button.get_tooltip_text() == caption:
            return
        image = Gtk.Image.new_from_icon_name('media-' + icon + '-symbolic', Gtk.IconSize.BUTTON)
        image.set_pixel_size(22 if key == 'play_pause' else 16)
        button.set_image(image)
        button.set_tooltip_text(caption)
        button.get_accessible().set_name(caption)

    def background(self, area, cr):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        _, surface, raised, accent, *_ = self.colors
        cr.save()
        rounded(cr, 0, 0, w, h, 26)
        cr.clip()
        color(cr, raised)
        cr.paint()
        if self.blur:
            cr.save()
            cr.scale(w / 12, h / 12)
            Gdk.cairo_set_source_pixbuf(cr, self.blur, 0, 0)
            cr.get_source().set_extend(cairo.EXTEND_PAD)
            cr.paint_with_alpha(.28)
            cr.restore()
        glow = cairo.RadialGradient(114, 94, 20, 114, 114, w * .69)
        glow.add_color_stop_rgba(0, *_rgb(accent), .33)
        glow.add_color_stop_rgba(1, *_rgb(surface), .68)
        cr.set_source(glow)
        cr.paint()
        cr.restore()
        return False

    def draw_disc(self, area, cr):
        _disc(cr, area.get_allocated_width(), self.colors, self.cover, self.angle, self.levels)
        return False

    def draw_wave(self, area, cr):
        frac = self.drag if self.drag is not None else (self.position / self.length if self.length else 0)
        _wave(cr, area.get_allocated_width(), area.get_allocated_height(), self.colors,
              frac, self.angle * 18, self.drag is not None)
        return False

    def draw_levels(self, area, cr):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        _, surface, raised, accent, fg, muted = self.colors
        rounded(cr, 0, 0, w, h, 22)
        color(cr, raised, .82)
        cr.fill()
        step = (w - 36) / len(self.levels)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for i, level in enumerate(self.levels):
            x = 18 + (i + .5) * step
            cr.set_line_width(step * .60)
            color(cr, surface, .8)
            cr.move_to(x, 24)
            cr.line_to(x, h - 40)
            cr.stroke()
            color(cr, accent, .45 + level * .0055)
            cr.move_to(x, h - 40)
            cr.line_to(x, h - 40 - (h - 64) * level / 100)
            cr.stroke()
            color(cr, fg, .75)
            cr.set_line_width(2)
            cr.move_to(x - 2, h - 40 - (h - 64) * level / 100)
            cr.rel_line_to(4, 0)
            cr.stroke()
        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(11)
        color(cr, muted)
        caption = 'Mids'
        if not self.playing:
            caption = 'Playback paused' if self.players else 'Waiting for playback'
        elif not self.motion:
            caption = 'Animations off'
        elif self.spectrum and self.spectrum.error:
            caption = 'Spectrum unavailable'
        for x, name in ((20, 'Bass'), (w / 2 - cr.text_extents(caption).x_advance / 2, caption), (w - 54, 'Treble')):
            cr.move_to(x, h - 12)
            cr.show_text(name)
        return False

    def seek(self, area, event):
        if not area.is_sensitive():
            return False
        if event.type == Gdk.EventType.BUTTON_PRESS:
            if event.button != 1 or not self.length:
                return False
        elif self.drag is None:
            return False
        self.drag = min(1, max(0, (event.x - 10) / max(1, area.get_allocated_width() - 20)))
        position = int(self.drag * self.length)
        self.elapsed.set_text(_stamp(position))
        area.queue_draw()
        if event.type == Gdk.EventType.BUTTON_RELEASE:
            self.drag = None
            self.action(None, 'set_position', position)
        return True

    def action(self, _, method, *args):
        player = self.players.get(self.selector.get_active_id())
        if not player:
            return
        try:
            if method == 'shuffle':
                player.set_shuffle(not player.props.shuffle)
            elif method == 'loop':
                modes = (Playerctl.LoopStatus.NONE, Playerctl.LoopStatus.PLAYLIST, Playerctl.LoopStatus.TRACK)
                player.set_loop_status(modes[(modes.index(player.props.loop_status) + 1) % len(modes)])
            else:
                getattr(player, method)(*args)
            self.message.hide()
        except (GLib.Error, ValueError, AttributeError):
            self.message.set_text('This player did not accept the control.')
            self.message.show()
        self.update()

    def artwork(self, uri):
        if uri == self.art:
            return
        self.art = uri
        track = self.track
        self.cover = self.blur = None
        self.hero.queue_draw()
        if not uri:
            return

        def loaded(cover, blur):
            if self.alive and track == self.track and uri == self.art:
                self.cover, self.blur = cover, blur
                self.hero.queue_draw()

        def load():
            cover = widget_music.cover(uri)  # Bounded, local files only.
            blur = cover.scale_simple(12, 12, GdkPixbuf.InterpType.BILINEAR) if cover else None
            GLib.idle_add(loaded, cover, blur)

        threading.Thread(target=load, daemon=True).start()

    def update(self, *_):
        if not self.alive:
            return False
        player = self.players.get(self.selector.get_active_id())
        try:
            self.render(player)
        except (GLib.Error, ValueError, TypeError, AttributeError):
            self.render(None)
            self.status.set_text('Player unavailable')
        return True

    def render(self, player):
        props = player.props if player else None
        meta = props.metadata.unpack() if props and props.metadata else {}
        status = props.playback_status.value_nick.lower() if props else 'idle'
        self.playing = status == 'playing'
        self.status.set_text({'playing': 'Now playing', 'paused': 'Paused', 'stopped': 'Stopped'}.get(status, 'Music'))
        self.length = max(0, int(meta.get('mpris:length') or 0))
        # Streams can supply metadata and playback controls without a position.
        try:
            self.position = max(0, player.get_position()) if player else 0
        except GLib.Error:
            self.position = 0
        key = (self.selector.get_active_id(), meta.get('mpris:trackid'), meta.get('xesam:title'))
        if key != self.track:
            self.track, self.drag = key, None
            self.art = None  # Players may reuse the same local filename across tracks.
            self.message.hide()
            self.lyric_page.get_vadjustment().set_value(0)
        artists = meta.get('xesam:artist') or []
        artist = ', '.join(map(str, artists)) if isinstance(artists, list) else str(artists)
        for label, value in ((self.title, meta.get('xesam:title') or (props.player_name if props else 'Nothing playing')),
                             (self.artist, artist or ('Unknown artist' if props else 'Start music or a video')),
                             (self.album, meta.get('xesam:album') or (props.player_name if props else 'MPRIS'))):
            label.set_text(' '.join(str(value).split())[:500])
            label.set_tooltip_text(label.get_text())
        self.artwork(str(meta.get('mpris:artUrl') or ''))
        lyrics = str(meta.get('xesam:asText') or '').strip()[:32000]
        if lyrics != self.lyrics.get_text():
            self.lyrics.set_text(lyrics)
            if lyrics:
                if self.lyric_page.get_parent() is None:
                    self.pages.add_titled(self.lyric_page, 'lyrics', 'Lyrics')
                self.lyric_page.show_all()
            else:
                self.pages.remove(self.lyric_page)
        control = bool(props and props.can_control)
        seekable = bool(control and props.can_seek and self.length)
        self.wave.set_sensitive(seekable)
        if not seekable:
            self.drag = None
        if self.drag is None:
            self.elapsed.set_text(_stamp(self.position) if props else '—')
        self.duration.set_text(_stamp(self.length) if self.length else ('Live' if props else '—'))
        self.wave.queue_draw()
        self.icon('play_pause', 'playback-pause' if self.playing else 'playback-start', 'Pause' if self.playing else 'Play')
        loop = props.loop_status.value_nick.lower() if props else 'none'
        self.icon('loop', 'playlist-repeat-song' if loop == 'track' else 'playlist-repeat', 'Repeat: ' + loop.title())
        for name, enabled in (('shuffle', props and props.shuffle), ('loop', loop != 'none')):
            style = self.buttons[name].get_style_context()
            (style.add_class if enabled else style.remove_class)('media-aux-on')
        for method, button in self.buttons.items():
            allowed = control
            if control and method == 'play_pause':
                allowed = props.can_pause if self.playing else props.can_play
            elif control and method in ('previous', 'next'):
                allowed = getattr(props, 'can_go_' + method)
            button.set_sensitive(allowed)
        self.sync_motion()

    def attach(self, manager, name, initial=False):
        try:
            manager.manage_player(Playerctl.Player.new_from_name(name))
        except GLib.Error:
            return
        if not initial:
            self.rebuild()

    def rebuild(self, *_):
        selected = self.selector.get_active_id()
        self.players = {p.props.player_instance: p for p in self.manager.props.players}
        if selected not in self.players:
            best = select_player([{'instance': key, 'status': p.props.playback_status.value_nick.lower()}
                                  for key, p in self.players.items()])
            selected = best['instance'] if best else next(iter(self.players), None)
        with self.selector.handler_block(self.changed):
            self.selector.remove_all()
            for key, player in self.players.items():
                self.selector.append(key, key if len(self.players) > 1 else player.props.player_name)
            if selected:
                self.selector.set_active_id(selected)
        self.selector.set_visible(len(self.players) > 1)
        self.update()

    def sync_motion(self):
        animate = (self.disc.get_settings().get_property('gtk-enable-animations') and
                   typing_sound._settings().get('animations', True))
        self.pages.set_transition_duration(260 if animate else 0)
        self.motion = self.playing and animate
        output = self.mixer.data and self.mixer.data['default']
        if self.spectrum and (not self.motion or (output and self.spectrum.source and
                                                 self.spectrum.source != output['name'] + '.monitor')):
            self.retire(self.spectrum)
            self.spectrum = None
        if self.motion and not self.spectrum and not self.starting:
            self.starting = True
            if self.app:
                self.app.hold()
            threading.Thread(target=self.start_spectrum, daemon=True).start()
        if self.motion and not self.animation:
            self.last_frame = time.monotonic()
            self.animation = GLib.timeout_add(33, self.tick)
        elif not self.motion and self.animation:
            GLib.source_remove(self.animation)
            self.animation = None
            self.levels = [0] * 24
            self.disc.queue_draw()
        self.graph.queue_draw()

    def start_spectrum(self):
        spectrum = Spectrum(lambda: None)
        spectrum.sync(True)
        GLib.idle_add(self.started, spectrum)

    def started(self, spectrum):
        self.starting = False
        if self.alive and self.motion:
            self.spectrum = spectrum
        else:
            self.retire(spectrum)
        if self.app:
            self.app.release()

    def retire(self, spectrum):
        # Detach the GLib reader before waiting for CAVA off the GTK thread.
        if spectrum.watch is not None:
            GLib.source_remove(spectrum.watch)
            spectrum.watch = None
        if self.app:
            self.app.hold()

        def stop():
            try:
                spectrum.stop()
            finally:
                if self.app:
                    GLib.idle_add(self.app.release)

        threading.Thread(target=stop, daemon=True).start()

    def tick(self):
        now = time.monotonic()
        self.angle = (self.angle + min(.1, now - self.last_frame) * math.tau / 25) % math.tau
        self.last_frame = now
        if self.spectrum:
            self.levels = [a + (b - a) * (.58 if b > a else .23) for a, b in zip(self.levels, self.spectrum.values)]
        self.disc.queue_draw()
        self.wave.queue_draw()
        if self.graph.get_mapped():
            self.graph.queue_draw()
        return True

    def stop(self, *_):
        self.alive = False
        for timer in (self.timer, self.animation):
            if timer:
                GLib.source_remove(timer)
        if self.spectrum:
            self.retire(self.spectrum)
        for handler in self.handlers:
            self.manager.disconnect(handler)
        self.players.clear()


def add_media(box, header):
    MediaCard(box, header)
