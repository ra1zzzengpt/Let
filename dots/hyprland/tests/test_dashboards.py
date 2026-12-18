import datetime as dt
from types import SimpleNamespace
import cairo
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/waybar'))
import github_activity
import github_commits
import github_dashboard
import activity_popup
import activity_apps
import typing_sound


class GithubTest(unittest.TestCase):
    def test_levels_are_not_counts(self):
        day = dt.date(2026,12,16)
        data = github_activity.activity({(day-dt.timedelta(days=i)).isoformat():4
                                         for i in [1,2,5,6,7,8,9]},day)
        self.assertEqual((data['streak'],data['best'],data['active_days']), (2,5,7))

    def test_public_sections_cached_separately_and_external_urls_rejected(self):
        row = dict(html_url='https://github.com/me/repo/issues/1',title='Test',updated_at='2026-02-12',number=1)
        rows = [row,dict(row,html_url='https://bad.example/repo/issues/1')]
        repo = dict(html_url='https://github.com/me/repo',full_name='me/repo',stargazers_count=4,updated_at='2026-02-12')
        def stream(obj):return io.BytesIO(json.dumps(obj).encode())
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,XDG_CACHE_HOME=tmp), \
             patch.object(github_commits,'urlopen',side_effect=[stream({'items':rows}),stream([repo])]) as fetch:
            issues, stale = github_commits.load('me','issues')
            self.assertFalse(stale)
            self.assertEqual(len(issues),1)
            self.assertEqual(issues[0]['sha'],'#1')
            self.assertEqual(github_commits.load('me','repositories')[0][0]['sha'],'★ 4')
            self.assertEqual(github_commits.load('me','issues')[0],issues)
            self.assertEqual(fetch.call_count,2)
            with self.assertRaises(ValueError):github_commits.load('me','../../test')


@unittest.skipUnless(Gtk.init_check()[0], 'GTK display required')
class PanelTests(unittest.TestCase):
    def setUp(self):
        self.win=Gtk.OffscreenWindow()
        self.addCleanup(self.win.destroy)
        self.box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.win.add(self.box)
        typing_sound.attach_window(self.win)
        sound=patch.object(typing_sound,'play')
        sound.start()
        self.addCleanup(sound.stop)

    def test_tabs_are_lazy_and_late_results_do_not_replace_selected_page(self):
        with patch.object(github_dashboard.Dashboard,'fetch', autospec=True,
                          side_effect=lambda panel, key: panel.loaded.update({key: None})) as fetch:
            panel=github_dashboard.Dashboard(self.box,Gtk.Label(),'Example')
            self.win.show_all()
            self.assertEqual([x.args[1] for x in fetch.call_args_list],['calendar','commits'])
            panel.tabs['issues'].clicked()
            self.assertEqual(fetch.call_args.args[1],'issues')
            row=dict(title='Issue',url='https://github.com/test/test/issues/1',repo='test/test',sha='#1',date='2026-04-04')
            panel.publish('issues',[row],True)
            panel.publish('commits',[],False)
            self.assertEqual(panel.listing.get_children()[0].get_uri(),row['url'])
            self.assertIn('offline',panel.status.get_text())
            self.win.destroy()
            self.assertFalse(panel.publish('issues',[row],False))

    def draw_chart(self, panel):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 620, 250)
        area = SimpleNamespace(get_allocated_width=lambda: 620, get_allocated_height=lambda: 250)
        panel.chart.paint(area, cairo.Context(surface))
        return surface

    def test_grid_filter_and_leap_day_drill_down(self):
        activity = activity_popup.activity
        day = dt.date(2024, 2, 29)
        game = 'com.mojang.minecraft'
        with tempfile.TemporaryDirectory() as tmp, patch.object(activity, 'DB', Path(tmp)/'test.db'), \
             patch.object(activity_popup.ActivityPanel, 'load'), patch.object(activity_apps, 'installed', return_value={}):
            with activity.connect(initialize=True) as db:
                db.executemany('INSERT INTO usage VALUES(?,?,?,?)', [(day.isoformat(), 12, game, 120),
                                                                     (day.isoformat(), 13, 'Editor', 60)])
            panel = activity_popup.ActivityPanel(self.box, Gtk.Label())
            self.win.show_all()
            panel.select('week', day)
            panel.render(activity_apps.describe(activity.summary(day, 'week')))
            panel.buttons[game].clicked()
            self.assertIn('Minecraft', panel.heading.get_text())
            self.assertEqual(sum(panel.chart.cells), 120)
            self.draw_chart(panel)
            self.assertEqual(len(panel.chart.targets), 168)
            self.assertIn('2m', panel.chart.targets[3*24+12][4])
            panel.modes['line'].clicked()
            self.draw_chart(panel)
            self.assertEqual(panel.chart.bars[3], 120)
            panel.reset.clicked()
            self.assertEqual(panel.chart.bars[3], 180)
            panel.select('year', day)
            panel.render(activity_apps.describe(activity.summary(day, 'year')))
            self.draw_chart(panel)
            self.assertEqual(len(panel.chart.targets), 12)
            panel.modes['grid'].clicked()
            self.draw_chart(panel)
            self.assertEqual(len(panel.chart.targets), 366)
            x, y, *_ = panel.chart.targets[59]
            panel.chart.click(None, SimpleNamespace(button=1, x=x+1, y=y+1))
            self.assertEqual((panel.period, panel.day), ('day', day))

    def test_click_a_week_bar_to_drill_down_and_cancel_clear(self):
        with patch.object(activity_popup.ActivityPanel,'load') as load, \
             patch.object(activity_popup.activity,'DB',Path('/nonexistent/let-activity-test.db')):
            panel=activity_popup.ActivityPanel(self.box,Gtk.Label())
            self.win.show_all()
            panel.tabs['week'].clicked()
            panel.render(activity_popup.activity.summary(panel.day,panel.period))
            panel.modes['bars'].clicked()
            self.draw_chart(panel)
            x, y, *_ = panel.chart.targets[0]
            panel.chart.click(None, SimpleNamespace(button=1, x=x+1, y=y+1))
            self.assertEqual((panel.period,panel.day.weekday()), ('day',0))
            load.reset_mock()
            panel.clear.clicked()
            self.assertTrue(panel.cancel.get_visible())
            panel.cancel.clicked()
            load.assert_not_called()
            panel.clear.clicked()
            panel.clear.clicked()
            load.assert_called_once_with('clear')


if __name__ == '__main__':
    unittest.main()
