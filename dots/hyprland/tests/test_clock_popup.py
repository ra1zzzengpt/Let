#!/usr/bin/env python3
"""Exercise the clock without creating a real alarm or accessing session state."""
from datetime import datetime
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import cairo
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/waybar'))
import clock_popup
import palettes
import typing_sound


class ClockTests(unittest.TestCase):
    def test_dial_tracks_local_time_and_palette(self):
        def render(hour, second=0, palette='mono'):
            surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 400, 280)
            clock_popup.draw_dial(cairo.Context(surface), 400, 280,
                                  datetime(2026, 12, 16, hour, 0, second), palettes.PALETTES[palette])
            return bytes(surface.get_data())

        noon = render(12)
        self.assertEqual(noon, render(0))
        self.assertNotEqual(noon, render(3))
        self.assertNotEqual(noon, render(12, 1))
        self.assertNotEqual(noon, render(12, palette='burgundy'))
        self.assertFalse(any(noon[:400 * 4]))  # transparent outside the scalloped outline
        self.assertTrue(any(noon[140 * 400 * 4:141 * 400 * 4]))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        runtime = patch.dict(os.environ, XDG_RUNTIME_DIR=tmp.name)
        runtime.start()
        self.addCleanup(runtime.stop)

    def panel(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.addCleanup(box.destroy)
        panel = clock_popup.ClockPanel(box, Gtk.Label())
        box.show_all()
        self.assertEqual(panel.stack.get_visible_child_name(), 'clock')
        return panel

    @unittest.skipUnless(Gtk.init_check()[0], 'GTK display required')
    def test_midnight_and_cleanup(self):
        with patch.object(clock_popup, 'datetime') as clock:
            clock.now.side_effect = [datetime(2026, 12, 31, 23, 59, 59), datetime(2027, 1, 1)]
            panel = self.panel()
            self.assertEqual(panel.digital.get_text(), '23:59')
            panel.stop()
            panel.tick()
            self.assertEqual(panel.digital.get_text(), '00:00')
            self.assertEqual(panel.date.get_text(), datetime(2027, 1, 1).strftime('%A, %-d %B'))
            panel.stack.get_parent().destroy()
            self.assertIsNone(panel.source)

    @unittest.skipUnless(Gtk.init_check()[0], 'GTK display required')
    @patch.object(typing_sound, 'play')
    def test_tab_clicks_with_feedback_installed_before_construction(self, play):
        window = Gtk.OffscreenWindow()
        self.addCleanup(window.destroy)
        typing_sound.attach_window(window)
        panel = self.panel()
        window.add(panel.stack.get_parent())
        window.show_all()
        tabs = panel.tabs.get_children()
        self.assertEqual([tab.get_label() for tab in tabs], ['Clock', 'Timer', 'Stopwatch', 'Focus'])
        for i in (1, 2, 3, 0):
            tabs[i].clicked()
            self.assertEqual(panel.stack.get_visible_child_name(), tabs[i].get_label().lower())
            self.assertEqual([t for t in tabs if t.get_state_flags() & Gtk.StateFlags.CHECKED], [tabs[i]])
        self.assertEqual(play.call_count, 4)

    @unittest.skipUnless(Gtk.init_check()[0], 'GTK display required')
    @patch('focus.notifications.refresh_bars')
    @patch('focus.notifications.mako')
    @patch('focus.execute')
    def test_focus_reopens_on_active_phase(self, execute, mako, refresh):
        panel = self.panel()
        panel.focus_presets.get_children()[0].clicked()
        self.assertEqual(panel.focus_digits.get_text(), '15:00')
        clock_popup.focus.start(15)
        panel.stack.get_parent().destroy()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.addCleanup(box.destroy)
        reopened = clock_popup.ClockPanel(box, Gtk.Label())
        box.show_all()
        self.assertEqual(reopened.stack.get_visible_child_name(), 'focus')
        self.assertEqual(reopened.focus_caption.get_text(), 'FOCUSING')
        self.assertFalse(reopened.focus_start.get_sensitive())
        clock_popup.focus.finish(reopened.focus_session['unit'])
        reopened.update_focus()
        self.assertEqual(reopened.focus_stop.get_label(), 'Skip break')
        self.assertIn('15 min focused', reopened.focus_stats.get_text())

    @unittest.skipUnless(Gtk.init_check()[0], 'GTK display required')
    @patch('timekeeper.execute')
    def test_timer_and_stopwatch_survive_switching_and_reopen(self, execute):
        panel = self.panel()
        panel.stack.set_visible_child_name('timer')
        panel.set_duration(15)
        panel.start.clicked()
        self.assertGreater(panel.keeper.remaining(), 0)
        panel.stack.set_visible_child_name('stopwatch')
        panel.toggle.clicked()
        panel.stack.get_parent().destroy()
        reopened = self.panel()
        self.assertEqual(reopened.timer_caption.get_text(), 'TIME REMAINING')
        self.assertEqual(reopened.watch_caption.get_text(), 'RUNNING')
        self.assertEqual(reopened.toggle.get_label(), 'Pause')
        execute.assert_called_once()


if __name__ == '__main__':
    unittest.main()
