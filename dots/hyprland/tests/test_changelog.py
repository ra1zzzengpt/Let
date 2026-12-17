import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'config/hypr/material'))
import changelog


class HistoryTest(unittest.TestCase):
    def test_history_opens_on_demand_and_can_switch_to_commits(self):
        import settings
        from unittest.mock import Mock
        from gi.repository import Gtk
        if not Gtk.init_check()[0]:
            self.skipTest('No GTK display')
        app = settings.Settings()
        app.content = Gtk.Box()
        self.addCleanup(app.content.destroy)
        def find(node, kind):
            if isinstance(node, kind):
                yield node
            if isinstance(node, Gtk.Container):
                for child in node.get_children():
                    yield from find(child, kind)
        batch = [('Release', '2026-12-17', 'Test notes', '')]
        with patch.object(changelog, 'entries', return_value=(batch, False)) as load, \
             patch.object(settings.threading, 'Thread', side_effect=lambda target, **kw: Mock(start=target)), \
             patch.object(settings.GLib, 'idle_add', side_effect=lambda cb,*args: cb(*args)):
            changelog.attach(app)
            load.assert_not_called()
            next(find(app.content, Gtk.Expander)).set_expanded(True)
            load.assert_called_once_with('releases', 1)
            self.assertIn('Test notes', [c.get_text() for c in find(app.content, Gtk.Label)])
            next(find(app.content, Gtk.ComboBoxText)).set_active_id('commits')
            load.assert_called_with('commits', 1)

    @patch.object(changelog.dots_update, 'fetch')
    def test_releases_and_commits(self, fetch):
        fetch.return_value = json.dumps([{'tag_name':'v1', 'html_url':'file:///tmp', 'body':'## Changes\n- **Fix**'}])
        rows, more = changelog.entries('releases', 2)
        self.assertEqual(rows, [('v1', '', 'Changes\n• Fix', '')])
        self.assertFalse(more)
        self.assertIn('page=2', fetch.call_args.args[0])
        fetch.return_value = json.dumps([{'sha':'123456789', 'commit':{'message':'Title\n\nDescription',
                                          'author':{'date':'2026-12-01T00:00'}}}] * changelog.PAGE)
        rows, more = changelog.entries('commits', 1)
        self.assertTrue(more)
        self.assertEqual(rows[0][:3], ('1234567 · Title','2026-12-01','Description'))


if __name__ == '__main__': unittest.main()
