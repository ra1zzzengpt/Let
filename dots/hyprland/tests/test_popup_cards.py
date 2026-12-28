"""Deterministic popup tests: no network, MPRIS bus or audio device required."""
from pathlib import Path
import cairo
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/waybar'))
import media_popup as media
import weather_card as weather
import server_popup as server
from gi.repository import Gdk, GLib, Gtk, Playerctl


class ForecastTests(unittest.TestCase):
    def test_incoming_solar_arc_does_not_join_outgoing_hour_label(self):
        colors = next(iter(weather.palettes.PALETTES.values()))

        def frame(reset):
            surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 560, 374)
            cr = cairo.Context(surface)
            weather._hours(cr, 560, [dict(code=3)] * 6, 0, None, colors, -280)
            if reset:
                cr.new_path()
            cr.push_group()
            weather._summary(cr, 560, {}, dict(code=3), False, colors)
            cr.pop_group_to_source()
            cr.paint_with_alpha(.5)
            return bytes(surface.get_data())

        self.assertTrue(frame(False) == frame(True), 'Day transition leaked a Cairo path')

    def test_daylight_is_local_and_only_visible_between_sunrise_and_sunset(self):
        rise, setting = '2026-12-24T08:00', '2026-12-24T16:00'
        self.assertEqual(weather._daylight('2026-12-24T12:00', rise, setting), .5)
        self.assertIsNone(weather._daylight('2026-12-24T23:00', rise, setting))
        self.assertIsNone(weather._daylight(rise, rise, rise))
        self.assertIsNone(weather._daylight(rise, None, setting))

    def test_missing_today_does_not_promote_tomorrows_high(self):
        self.assertEqual(weather._days({}), [])
        tomorrow = dict(date='2026-12-25', high=15)
        data = dict(time='2026-12-24T18:00', daily=[tomorrow], hourly=[dict(temperature=4)])
        today, following = weather._days(data)
        self.assertEqual(today['slots'], data['hourly'])
        self.assertNotIn('high', today)
        self.assertEqual(following, tomorrow)
        self.assertEqual(data['daily'], [tomorrow])


@unittest.skipUnless(Gtk.init_check()[0], 'GTK display unavailable')
class CardTests(unittest.TestCase):
    def setUp(self):
        self.window = Gtk.Window()
        self.addCleanup(self.window.destroy)
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.window.add(self.box)
        self.header = Gtk.Box()
        self.box.add(self.header)

    def test_forecast_selection_stops_at_week_edges(self):
        with patch.object(weather.WeatherCard, 'fetch'):
            card = weather.WeatherCard(self.box, self.window, self.header)
        card.received(dict(daily=[dict(date=f'2026-12-{n}') for n in range(20, 27)]))
        self.assertFalse(card.back.get_sensitive())
        card.buttons[-1].clicked()
        card.key(None, SimpleNamespace(keyval=Gdk.KEY_Right))
        self.assertEqual(card.day, 6)
        self.assertFalse(card.forward.get_sensitive())
        card.key(None, SimpleNamespace(keyval=Gdk.KEY_Left))
        self.assertEqual(card.day, 5)
        self.assertTrue(card.buttons[5].get_state_flags() & Gtk.StateFlags.CHECKED)

    def test_day_code_and_hour_paging_do_not_bleed_across_midnight(self):
        dates = ['2026-12-24', '2026-12-25']
        hours = [dict(time=f'{day}T{h:02d}:00') for day in dates for h in range(24)]
        daily = [dict(date=date, slots=hours, code=0, dominant_code=3) for date in dates]
        self.assertEqual(weather._forecast_code(daily[0]), 0)
        with patch.object(weather.WeatherCard, 'fetch'):
            card = weather.WeatherCard(self.box, self.window, self.header)
        card.received(dict(time='2026-12-24T23:40', daily=daily))
        self.assertEqual(card.starts, [18, 0])
        self.assertFalse(card.hour_buttons[1].get_sensitive())
        card.hour_buttons[0].clicked()
        card.select(1)
        card.hour_buttons[1].clicked()
        self.assertEqual(card.starts, [12, 6])
        self.assertEqual(card.hours[1][6]['time'], '2026-12-25T06:00')

    def test_server_tabs_keep_selection_on_refresh_and_fall_back_to_ssh(self):
        sample = dict(cpu=dict(per_core=list(range(32))), docker=dict(
            available=True, containers=[dict(name='demo', state='running', image='x' * 100)]))
        status = Gtk.Label()
        # Run the mocked worker and its completion synchronously without real I/O.
        with patch.object(server.server_status, 'load_config', return_value={'host': 'demo'}), \
             patch.object(server.server_status, 'fetch', side_effect=[sample, sample, OSError()]), \
             patch.object(server.server_status, 'fallback_ssh', return_value='Status: SSH responding'), \
             patch.object(server.threading, 'Thread', side_effect=lambda target, **kw: SimpleNamespace(start=target)), \
             patch.object(GLib, 'idle_add', side_effect=lambda callback, *args: callback(*args)):
            server.add_server(self.box, self.window, status, self.header)
            pages = next(x for x in self.box.get_children() if isinstance(x, Gtk.Stack))
            self.assertEqual(len(pages.get_children()), 4)
            refresh = next(b for b in self.header.get_children() if b.get_tooltip_text() == 'Refresh metrics')
            tabs = next(x for x in self.box.get_children() if x.get_style_context().has_class('media-tabs'))
            buttons = tabs.get_children()
            self.assertEqual([b.get_label() for b in buttons], ['System', 'Storage', 'Network', 'Docker'])
            self.window.show_all()
            for i in (1, 2, 0, 3):
                buttons[i].clicked()
                self.assertEqual(pages.get_visible_child_name(), buttons[i].get_label())
                self.assertTrue(all(b.get_mapped() for b in buttons))
                self.assertEqual([b for b in buttons if b.get_state_flags() & Gtk.StateFlags.CHECKED], [buttons[i]])
            refresh.clicked()
            self.assertEqual(pages.get_visible_child_name(), 'Docker')
            self.assertTrue(all(b.get_mapped() for b in buttons))
            refresh.clicked()
            self.assertEqual(pages.get_visible_child_name(), 'System')
            self.assertIn('SSH reachable', status.get_text())

    def test_docker_overview_filters_all_agent_rows_and_preserves_query(self):
        rows = [dict(name=f'service-{n}', state='running', health='healthy') for n in range(199)]
        rows.append(dict(name='photos', state='running', health='unhealthy',
                         project='example', service='album', image='demo:1', ports=['9001->80/tcp']))
        docker = dict(available=True, containers=rows)
        pages, scroll, section = Gtk.Stack(), Gtk.ScrolledWindow(), Gtk.Box()
        self.box.add(pages)
        scroll.add(section)
        panel = server.DockerPanel(pages, scroll, section)
        ordered = server.container_list(docker)
        self.assertEqual(ordered[0]['name'], 'photos')
        panel.update(docker, ordered)
        panel.preview(self.box, docker, ordered)
        self.window.show_all()
        grid = next(child for child in self.box.get_children() if isinstance(child, Gtk.Grid))
        self.assertEqual(len(grid.get_children()), 6)
        grid.get_child_at(0, 0).clicked()
        self.assertEqual(panel.search.get_text(), 'photos')
        for query, n in [('healthy', 199), ('service-198', 1), ('DEMO:1', 1), ('9001', 1),
                         ('absent', 0), ('example/album', 1)]:
            panel.search.set_text(query)
            self.assertEqual(panel.count.get_text(), f'{n} / 200')
            self.assertEqual(panel.empty.get_visible(), n == 0)
        panel.update(dict(docker, running=200), ordered)
        pages.show_all()
        panel.filter_rows()
        self.assertEqual(panel.count.get_text(), '1 / 200')
        panel.open(None)
        self.assertEqual(panel.count.get_text(), '200 total')
        panel.update(dict(available=True, containers=[]), [])
        self.assertFalse(panel.search.get_sensitive())
        self.assertEqual(server.container_state(dict(state='exited', health='healthy')), 'exited')

    def test_stream_without_position_and_player_disappearance(self):
        meta = {'xesam:title': 'Test stream', 'xesam:asText': 'Test text'}
        props = SimpleNamespace(player_instance='demo', player_name='Demo',
                                metadata=SimpleNamespace(unpack=lambda: meta),
                                playback_status=Playerctl.PlaybackStatus.PAUSED,
                                loop_status=Playerctl.LoopStatus.NONE, shuffle=False,
                                can_control=True, can_seek=False, can_play=True,
                                can_go_previous=False, can_go_next=False)
        player = SimpleNamespace(props=props, get_position=Mock(side_effect=GLib.Error('Unavailable')))
        manager = Mock(props=SimpleNamespace(players=[player], player_names=[]))
        with patch.object(Playerctl, 'PlayerManager', return_value=manager), patch('audio_popup.AudioPanel.pump'):
            card = media.MediaCard(self.box, self.header)
        self.assertEqual(card.title.get_text(), 'Test stream')
        self.assertFalse(card.wave.get_sensitive())
        self.assertTrue(card.buttons['play_pause'].get_sensitive())
        self.assertIsNotNone(card.pages.get_child_by_name('lyrics'))
        self.assertTrue(card.mixer.scroll.is_ancestor(card.pages.get_child_by_name('apps')))
        manager.props.players.clear()
        card.rebuild()
        self.assertIsNone(card.pages.get_child_by_name('lyrics'))
        self.assertFalse(card.buttons['play_pause'].get_sensitive())
        self.assertIsNone(card.animation)


if __name__ == '__main__':
    unittest.main()
