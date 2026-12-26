"""Stereo, shatter SFX, media and full-screen rendering tests with synthetic PCM."""
from array import array
import io
import math
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import wave

import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/waybar'))
import vibe_audio as audio
import vibe_media as media
import vibe_popup as popup
import vibe_sfx as sfx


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

    def test_multiband_separates_bass_treble_and_kick_transients(self):
        meter = audio.StereoMeter()
        silence = bytes(4 * audio.FRAMES)
        meter.update(silence)
        # Sudden 65 Hz kick on left, 6 kHz treble on right.
        meter.update(tone(65, 6000, 0))
        l_bass, _, l_hi, l_kick = meter.bands[0]
        r_bass, _, r_hi, r_kick = meter.bands[1]
        self.assertGreater(l_bass, 0.7)
        self.assertGreater(l_kick, 0.5)
        self.assertGreater(r_hi, 0.7)
        self.assertLess(r_bass, 0.1)
        self.assertEqual(r_kick, 0.0)
        self.assertLess(l_hi, 0.1)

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
        self.assertEqual(meter.bands, audio.SILENCE_BANDS)
        monitor = audio.OutputMonitor()
        monitor.latest = 1., peak
        monitor.latest_bands = 1., ((0.8, 0.4, 0.2, 0.5), (0.8, 0.4, 0.2, 0.5))
        self.assertEqual(monitor.levels(1.01), peak)
        self.assertEqual(monitor.levels(1.3), audio.SILENCE)
        self.assertEqual(monitor.bands(1.3), audio.SILENCE_BANDS)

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
        self.assertGreater(monitor.latest_bands[1][1][0], .75)
        process.terminate.assert_called_once()
        process.wait.assert_called_once()


class SfxTests(unittest.TestCase):
    def test_shatter_wav_synthesis_caches_valid_stereo_pcm(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = sfx.ensure_shatter_wav(tmp)
            self.assertTrue(path.is_file())
            with wave.open(str(path), 'rb') as wav:
                self.assertEqual(wav.getnchannels(), 2)
                self.assertEqual(wav.getsampwidth(), 2)
                self.assertEqual(wav.getframerate(), sfx.SAMPLE_RATE)
                self.assertGreater(wav.getnframes(), sfx.SAMPLE_RATE)
            # Re-calling reuses cached file without re-synthesizing.
            with patch.object(sfx, 'synthesize_shatter', side_effect=AssertionError('rebuilt')):
                self.assertEqual(sfx.ensure_shatter_wav(tmp), path)

    def test_mute_env_suppresses_shatter_playback(self):
        with patch.dict(os.environ, {'HOMELET_VIBE_MUTE': '1'}), \
             patch.object(sfx.subprocess, 'run') as run:
            self.assertFalse(sfx.play_shatter())
            run.assert_not_called()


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
        replies = [([prefix + 'a', prefix + 'b'],), ({'PlaybackStatus': 'Paused'},),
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
            self.assertEqual(media.spotify_image({'trackid': '/com/spotify/track/' + 'a' * 22}), image)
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

    def test_lyrics_match_recording_remastered_and_fall_back_offline(self):
        track = dict(title='Test', artist='Demo', length=100, text='A\nB')
        hit = dict(trackName='Test', artistName='Demo', duration=100, syncedLyrics='[00:02]C')
        with patch.object(media, 'metadata', return_value=[dict(hit, duration=180, syncedLyrics='[00:10]D'), hit]):
            self.assertEqual(media.lyrics(track).times, [2])
        remastered = dict(title='Test - Remastered 2024', artist='Demo', length=100, text='')
        with patch.object(media, 'metadata', side_effect=[[], [hit]]):
            self.assertEqual(media.lyrics(remastered).times, [2])
        with patch.dict(os.environ, HOMELET_VIBE_OFFLINE='1'):
            self.assertEqual(media.lyrics(track).lines, ['A', 'B'])
            self.assertIsNone(media.cover(dict(track, art='https://i.scdn.co/image/' + 'a' * 40)))
        self.http.assert_not_called()


class VisualTests(unittest.TestCase):
    def setUp(self):
        self.vibe = popup.Vibe.__new__(popup.Vibe)
        self.vibe._init_state()
        self.vibe.area = Mock()
        self.vibe.area.get_allocated_width.return_value = 960
        self.vibe.area.get_allocated_height.return_value = 540
        self.vibe.area.get_scale_factor.return_value = 1
        self.vibe.colors = popup.palettes.PALETTES['mono']
        self.vibe.start_time = 0.0
        self.vibe.last = 0.0
        self.vibe._impact_l_done = self.vibe._impact_r_done = self.vibe._sfx_fired = True
        self.vibe.resize()
        self.vibe.fetch = Mock()

    def test_pause_and_late_metadata_after_close(self):
        v = self.vibe
        with patch.object(popup.time, 'monotonic', side_effect=[5.1, 5.2]):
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
        self.assertFalse(v.lyrics.lines)

    def test_timed_slide_eases_to_next_line_and_pulses_active_line(self):
        v = self.vibe
        v.update(dict(status='playing', stamp=10., position=0.,
                      text='[00:00]A\n[00:01]B\n[00:02]C\n[00:03]D'))
        self.assertIsNone(v.slide)
        v.sync_line(11.)
        self.assertEqual((v.cursor, v.line), (0, 1))
        self.assertGreater(v.line_pulse, 0.5)
        v.advance_slide(11.1)
        self.assertTrue(0 < v.cursor < 1)
        v.advance_slide(11.6)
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
        v.advance_slide(6.2)
        self.assertEqual(v.cursor, 1)
        v.update(dict(text='A\nB\nC'))
        event = Mock(direction=popup.Gdk.ScrollDirection.DOWN)
        with patch.object(popup.time, 'monotonic', side_effect=[7., 7.1, 7.6]):
            v.scroll(None, event)
            v.tick()
            self.assertTrue(0 < v.cursor < 1)
            v.tick()
        self.assertEqual(v.cursor, 1)
        v.motion = False
        v.scroll(None, event)
        self.assertEqual(v.cursor, 2)
        self.assertIsNone(v.slide)

    def test_speaker_drop_triggers_simultaneous_shatter_sfx_shards_and_shockwaves(self):
        v = self.vibe
        v._impact_l_done = v._impact_r_done = v._sfx_fired = False
        v.start_time = 10.0
        v.last = 10.0
        with patch.object(popup.vibe_sfx, 'play_shatter') as play:
            # Both speakers drop together symmetrically from the top.
            dy_l, _, _, _, _ = v._speaker_drop_state(-1, popup.DROP_START + 0.08, 1080)
            dy_r, _, _, _, _ = v._speaker_drop_state(1, popup.DROP_START + 0.08, 1080)
            self.assertLess(dy_l, -200)
            self.assertEqual(dy_l, dy_r)
            v._advance_fx(10.0 + popup.IMPACT_TIME - 0.05, 0.016, 1920, 1080)
            play.assert_not_called()
            # Simultaneous slam triggers shatter SFX once, both shard bursts, shake & 2 shockwaves.
            v._advance_fx(10.0 + popup.IMPACT_TIME + 0.01, 0.016, 1920, 1080)
            play.assert_called_once()
            self.assertGreater(len(v.shards), 60)
            self.assertEqual(len(v.shockwaves), 2)
            self.assertGreater(v._shake, 0.5)
            # Subsequent frames never re-fire the opening shatter SFX.
            v._advance_fx(10.0 + popup.IMPACT_TIME + 0.15, 0.016, 1920, 1080)
            play.assert_called_once()

    def test_lyrics_transition_keeps_cached_backdrop_and_updates_center(self):
        v = self.vibe
        v.update(dict(text='First\n' + 'Тест переноса строки ' * 4 + '\nLast'))
        w, h = 800, 450
        v.area.get_allocated_width.return_value = w
        v.area.get_allocated_height.return_value = h

        def frame():
            surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
            with patch.object(popup.time, 'monotonic', return_value=10.0):
                v.draw(v.area, cairo.Context(surface))
            return bytes(surface.get_data())

        initial = frame()
        background = v.background
        v.move_line(1, 10.0)
        v.advance_slide(10.12)
        moving = frame()
        v.advance_slide(10.6)
        settled = frame()
        self.assertIs(v.background, background)
        self.assertNotEqual(initial, moving)
        self.assertNotEqual(moving, settled)

    def test_light_colors_follow_cover_edges_with_dark_fallback(self):
        raw = bytes([255, 0, 0, 0, 0, 0, 0, 0, 255])
        cover = popup.GdkPixbuf.Pixbuf.new_from_bytes(popup.GLib.Bytes.new(raw),
                    popup.GdkPixbuf.Colorspace.RGB, False, 8, 3, 1, 9)
        colors = popup.light_colors(cover, '#cccccc')
        self.assertEqual(colors[1], '#cccccc')
        self.assertGreater(int(colors[0][1:3], 16), 200)
        self.assertGreater(int(colors[2][5:7], 16), 200)
        self.assertEqual(popup.light_colors(None, '#cccccc'), ['#cccccc'] * 3)

    def test_graded_cover_dims_edges_and_speakers_react_in_stereo(self):
        v = self.vibe
        w, h = 640, 360
        v.area.get_allocated_width.return_value = w
        v.area.get_allocated_height.return_value = h

        def render(now=10.0):
            surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
            with patch.object(popup.time, 'monotonic', return_value=now):
                v.draw(v.area, cairo.Context(surface))
            return surface, bytes(surface.get_data())

        _, fallback = render()
        cover = popup.GdkPixbuf.Pixbuf.new(popup.GdkPixbuf.Colorspace.RGB, False, 8, 120, 120)
        cover.fill(0xEEAA44FF)
        v.received(v.track, 'cover', media.cover, cover)
        surf, rest = render()
        self.assertNotEqual(rest, fallback)
        # Edge vignetting darkens outer corners relative to center of the graded cover.
        bg_data = bytes(v.background.get_data())
        stride = v.background.get_stride()
        corner = bg_data[4 * 4:4 * 4 + 3]
        center = bg_data[(h // 2) * stride + (w // 2) * 4:(h // 2) * stride + (w // 2) * 4 + 3]
        self.assertLess(sum(corner), sum(center))

        # Left channel kick moves left speaker without rebuilding backdrop.
        background = v.background
        v.levels = (1., 0.)
        v.bands = ((0.95, 0.6, 0.5, 0.3), (0., 0., 0., 0.))
        _, kick = render()
        self.assertIs(background, v.background)
        self.assertNotEqual(kick, rest)
        # Left half changes dramatically when driven by left stereo channel.
        left_diff = sum(1 for y in range(h)
                        if kick[y * w * 4:(y * w + w // 2) * 4] != rest[y * w * 4:(y * w + w // 2) * 4])
        self.assertGreater(left_diff, h // 3)


if __name__ == '__main__':
    unittest.main()
