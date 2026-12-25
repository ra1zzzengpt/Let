"""Stereo and rendering tests with synthetic PCM, no audio server or players."""
from array import array
import math
import io
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/waybar'))
import vibe_audio as audio
import vibe_popup as popup
import vibe_media as media


def tone(left, right, block=0):
    return array('h', (round(10000 * math.sin(math.tau * i * hz / audio.RATE))
                       for i in range(block * audio.FRAMES, (block + 1) * audio.FRAMES)
                       for hz in (left, right))).tobytes()


class AudioTests(unittest.TestCase):
    def test_attack_includes_treble_with_extra_bass_drive(self):
        for channel, pair in enumerate(((60, 1600), (1600, 60))):
            meter = audio.StereoMeter()
            for i in range(10):
                levels = meter.update(tone(*pair, i))
                self.assertGreater(levels[channel], .75)
                self.assertGreater(levels[1 - channel], .6)
                self.assertLess(levels[1 - channel], levels[channel])

    def test_non_bass_volume_and_channel_balance(self):
        meter = audio.StereoMeter()
        block = tone(10000, 0)
        quiet = array('h', (v // 8 for v in memoryview(block).cast('h'))).tobytes()
        low = meter.update(quiet)
        high = meter.update(block)
        self.assertGreater(low[0], .1)
        self.assertGreater(high[0], low[0] + .3)
        self.assertEqual(high[1], 0.)

    def test_silence_releases_and_stale_stream_returns_to_rest(self):
        meter = audio.StereoMeter()
        peak = meter.update(tone(70, 70))
        silence = bytes(4 * audio.FRAMES)
        tail = meter.update(silence)
        self.assertGreater(tail[0], 0)
        self.assertLess(tail[0], peak[0])
        for _ in range(40):
            self.assertEqual(meter.update(silence)[0], meter.levels[1])
        self.assertEqual(meter.levels, audio.SILENCE)
        monitor = audio.OutputMonitor()
        monitor.latest = 1., peak
        self.assertEqual(monitor.levels(1.01), peak)
        self.assertEqual(monitor.levels(1.3), audio.SILENCE)

    def test_no_default_input_fallback(self):
        with patch.object(audio.subprocess, 'check_output', side_effect=['out-1.2\n', '', 'bad name', OSError()]):
            self.assertEqual(audio.default_monitor(), 'out-1.2.monitor')
            for _ in range(3):
                self.assertIsNone(audio.default_monitor())

    def test_short_reads_reassembled_and_child_reaped_on_close(self):
        monitor = audio.OutputMonitor()
        monitor.source = 'test.monitor'
        data = tone(0, 60)
        process = Mock()
        chunks = iter([data[:5], data[5:]])

        def read(*_):
            chunk = next(chunks)
            if len(chunk) > 5:
                monitor.closed.set()
            return chunk

        with patch.object(audio.subprocess, 'Popen') as start, \
             patch.object(audio.select, 'select', return_value=([True], [], [])), \
             patch.object(audio.os, 'read', side_effect=read):
            start.return_value.__enter__.return_value = process
            monitor.capture(monitor.source)
        self.assertIn('--device=test.monitor', start.call_args.args[0])
        self.assertEqual(monitor.latest[1][0], 0.)
        self.assertGreater(monitor.latest[1][1], .75)
        process.terminate.assert_called_once()
        process.wait.assert_called_once()


class MediaTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {'HOMELET_VIBE_OFFLINE': '', 'HOMELET_SPOTIFY_TOKEN': ''})
        env.start()
        self.addCleanup(env.stop)
        http = patch.object(media, 'request', return_value=b'')
        self.http = http.start()
        self.addCleanup(http.stop)

    def test_mpris_selects_playing_and_converts_microseconds(self):
        bus = Mock()
        prefix = 'org.mpris.MediaPlayer2.'
        replies = [([prefix+'a', prefix+'b'],), ({'PlaybackStatus': 'Paused'},),
                   ({'PlaybackStatus': 'Playing', 'Position': 3250000,
                     'Metadata': {'xesam:artist': ['Artist'], 'mpris:length': 62000000}},)]
        bus.call_sync.side_effect = [Mock(unpack=Mock(return_value=v)) for v in replies]
        with patch.object(media.Gio, 'bus_get_sync', return_value=bus):
            track = media.sample()
        self.assertEqual((track['position'], track['length'], track['artist']), (3.25, 62, 'Artist'))

    def test_spotify_cover_only_from_known_image_host(self):
        key = 'a' * 40
        blob = io.BytesIO()
        media.Image.new('RGB', (70, 50)).save(blob, format='JPEG')
        self.http.return_value = blob.getvalue()
        cover = media.cover({'art': 'https://open.spotify.com/image/' + key})
        self.assertEqual(cover.get_width(), 70)
        self.assertEqual(self.http.call_args.args[:2], ('i.scdn.co', '/image/' + key))
        self.http.reset_mock()
        self.assertIsNone(media.cover({'art': 'https://i.scdn.co.example.org/image/' + key}))
        self.http.assert_not_called()
        self.http.return_value = b'invalid'
        self.assertIsNone(media.cover({'art': 'https://i.scdn.co/image/' + key}))

    def test_oembed_and_optional_search(self):
        image = 'b' * 40
        url = 'https://i.scdn.co/image/' + image
        with patch.object(media, 'metadata', return_value={'thumbnail_url': url}) as api:
            self.assertEqual(media.spotify_image({'trackid': '/com/spotify/track/' + 'a'*22}), image)
            self.assertEqual(api.call_args.args, ('open.spotify.com', '/oembed'))
        track = dict(title='Test', artist='Demo')
        hit = {'name': 'Test', 'artists': [{'name': 'Demo'}], 'album': {'images': [{'url': url}]}}
        with patch.dict(os.environ, HOMELET_SPOTIFY_TOKEN='dummy'), \
             patch.object(media, 'metadata', return_value={'tracks': {'items': [hit]}}):
            self.assertEqual(media.spotify_image(track), image)
            self.assertIsNone(media.spotify_image(dict(track, artist='Other')))

    def test_lrc_offsets_multiple_timestamps_and_instrumental_breaks(self):
        lines = media.Lyrics('[offset:+200]\n[00:01.50][00:07.500]A\n[00:03.50]B\n[00:05.00]')
        self.assertEqual(lines.index(1.2), -1)
        self.assertEqual(lines.index(1.3), 0)
        self.assertEqual(lines.index(6.0), 2)
        self.assertEqual(lines.lines, ['A', 'B', '', 'A'])

    def test_lyrics_match_recording_and_fall_back_offline(self):
        track = dict(title='Test', artist='Demo', length=100, text='A\nB')
        hit = dict(trackName='Test', artistName='Demo', duration=100, syncedLyrics='[00:02]C')
        with patch.object(media, 'metadata', return_value=[dict(hit, duration=180, syncedLyrics='[00:10]D'), hit]):
            self.assertEqual(media.lyrics(track).times, [2])
        with patch.dict(os.environ, HOMELET_VIBE_OFFLINE='1'):
            self.assertEqual(media.lyrics(track).lines, ['A', 'B'])
            self.assertIsNone(media.cover(dict(track, art='https://i.scdn.co/image/' + 'a'*40)))
        self.http.assert_not_called()


class VisualTests(unittest.TestCase):
    def setUp(self):
        self.vibe = popup.Vibe.__new__(popup.Vibe)
        self.vibe.area = Mock()
        self.vibe.audio = audio.OutputMonitor()
        self.vibe.colors = popup.palettes.PALETTES['mono']
        self.vibe.title = self.vibe.artist = ''
        self.vibe.cover = self.vibe.background = self.vibe.timer = None
        self.vibe.angle = self.vibe.last = 0.
        self.vibe.levels = audio.SILENCE
        self.vibe.motion = True
        self.vibe.loading = set()
        self.vibe.lyrics = media.Lyrics()
        self.vibe.reset_lines(0.)
        self.vibe.track = {}
        self.vibe.geometry = None
        self.vibe.resize()
        self.vibe.fetch = Mock()

    def test_pause_and_late_metadata_after_close(self):
        v = self.vibe
        with patch.object(popup.time, 'monotonic', side_effect=[.1, .2]):
            v.update(dict(status='playing', title='First'))
            v.tick()
            angle = v.angle
            self.assertGreater(angle, 0)
            v.update(dict(status='paused', title='First'))
            v.tick()
            self.assertEqual(angle, v.angle)
        v.stop()
        v.update(dict(title='Late'))
        self.assertEqual(v.title, 'First')

    def test_lyrics_pause_seek_and_stale_lookup(self):
        v = self.vibe
        track = dict(status='playing', stamp=10., position=1., title='Test', text='[00:02]A\n[00:05]B')
        v.update(track)
        self.assertEqual(v.line, -1)
        self.assertGreater(v.height, popup.HEIGHT)
        v.sync_line(11.5)
        self.assertEqual(v.line, 0)
        v.update(dict(track, status='paused', position=2.5))
        v.sync_line(60.)
        self.assertEqual(v.line, 0)
        v.update(dict(track, position=6.0))
        self.assertEqual(v.line, 1)
        v.update(track)
        self.assertEqual(v.line, -1)
        self.assertEqual(v.fetch.call_count, 2)
        old = v.track
        v.update(dict(title='Other'))
        v.received(old, 'lyrics', media.lyrics, media.Lyrics('[00:02]Old'))
        self.assertEqual(v.height, popup.HEIGHT)
        self.assertFalse(v.lyrics.lines)

    def test_timed_slide_eases_to_next_line_but_skips_seeks(self):
        v = self.vibe
        v.update(dict(status='playing', stamp=10., position=0.,
                      text='[00:00]A\n[00:01]B\n[00:02]C\n[00:03]D'))
        self.assertIsNone(v.slide)
        v.sync_line(11.)
        self.assertEqual((v.cursor, v.line), (0, 1))
        v.advance_slide(11.1)
        self.assertTrue(0 < v.cursor < 1)
        v.advance_slide(11.4)
        self.assertEqual(v.cursor, 1)
        self.assertIsNone(v.slide)
        v.sync_line(13.5)
        self.assertEqual(v.cursor, 3)
        self.assertIsNone(v.slide)
        v.sync_line(11.)
        self.assertEqual(v.cursor, 1)
        self.assertIsNone(v.slide)

    def test_fast_lines_manual_scroll_and_motion_switch(self):
        v = self.vibe
        v.update(dict(status='playing', stamp=5., position=0., text='[00:00]A\n[00:01]B\n[00:01.2]C'))
        v.sync_line(6.)
        v.advance_slide(6.12)
        self.assertEqual(v.cursor, 1)
        v.update(dict(text='A\nB\nC'))
        event = Mock(direction=popup.Gdk.ScrollDirection.DOWN)
        with patch.object(popup.time, 'monotonic', side_effect=[7., 7.1, 7.4]):
            v.scroll(None, event)
            v.tick()
            self.assertTrue(0 < v.cursor < 1)
            v.tick()
        self.assertEqual(v.cursor, 1)
        v.motion = False
        v.scroll(None, event)
        self.assertEqual(v.cursor, 2)
        self.assertIsNone(v.slide)

    def test_long_lines_move_without_repainting_the_record(self):
        v = self.vibe
        v.update(dict(text='First\n' + 'Тест переноса строки ' * 6 + '\nLast'))
        v.area.get_allocated_width.return_value = popup.WIDTH
        v.area.get_allocated_height.return_value = v.height
        v.area.get_scale_factor.return_value = 1

        def frame():
            surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, popup.WIDTH, v.height)
            v.draw(v.area, cairo.Context(surface))
            pixels = bytes(surface.get_data())
            split = (popup.HEIGHT - 14) * surface.get_stride()
            return pixels[:split], pixels[split:]

        stage, initial = frame()
        background = v.background
        v.move_line(1, 0.)
        v.advance_slide(.1)
        mid_stage, moving = frame()
        v.advance_slide(.4)
        _, settled = frame()
        self.assertEqual(stage, mid_stage)
        self.assertIs(v.background, background)
        self.assertNotEqual(initial, moving)
        self.assertNotEqual(moving, settled)

    def test_light_colors_follow_cover_edges_with_dark_fallback(self):
        raw = bytes([255, 0, 0, 0, 0, 0, 0, 0, 255])
        cover = popup.GdkPixbuf.Pixbuf.new_from_bytes(popup.GLib.Bytes.new(raw),
                    popup.GdkPixbuf.Colorspace.RGB, False, 8, 3, 1, 9)
        self.assertEqual(popup.light_colors(cover, '#cccccc'), ['#ff0000', '#cccccc', '#0000ff'])
        self.assertEqual(popup.light_colors(None, '#cccccc'), ['#cccccc'] * 3)

    def test_cover_and_speaker_render_independently(self):
        v = self.vibe
        v.area.get_allocated_width.return_value = 450
        v.area.get_allocated_height.return_value = 240
        v.area.get_scale_factor.return_value = 1

        def frame():
            surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 450, 240)
            v.draw(v.area, cairo.Context(surface))
            return bytes(surface.get_data())

        fallback = frame()
        cover = popup.GdkPixbuf.Pixbuf.new(popup.GdkPixbuf.Colorspace.RGB, False, 8, 90, 60)
        cover.fill(0xDDAA44FF)
        v.received(v.track, 'cover', media.cover, cover)
        rest = frame()
        self.assertNotEqual(rest, fallback)
        background = v.background
        v.levels = (1., 0.)
        kick = frame()
        self.assertIs(background, v.background)
        self.assertNotEqual(kick, rest)
        for y in range(240):
            right = slice((y * 450 + 225) * 4, (y + 1) * 450 * 4)
            self.assertEqual(kick[right], rest[right])


if __name__ == '__main__':
    unittest.main()
