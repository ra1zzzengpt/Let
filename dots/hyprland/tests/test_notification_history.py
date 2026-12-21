import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/waybar'))
import notification_history as h

class HistoryTest(unittest.TestCase):
    def test_current_replaces_history_and_newest_first(self):
        current=[{'id':2,'app_name':'Chat','summary':'New','body':'Hello','actions':{'default':'Open'}}]
        history=[{'id':1,'summary':'Old'},{'id':2,'summary':'Replaced'}]
        rows=h.normalize(current,history)
        self.assertEqual([r['id'] for r in rows],[2,1])
        self.assertEqual(rows[0]['summary'],'New')
        self.assertTrue(rows[0]['active'] and rows[0]['open'])
        self.assertFalse(rows[1]['open'])
    def test_markup_bounds_and_bad_rows(self):
        self.assertEqual(h.plain('<b>A &amp; B</b><br>line',100),'A & B\nline')
        rows=h.normalize([], [{'id':i,'body':'x'*2000} for i in range(50)]+[{'id':'bad'}])
        self.assertEqual(len(rows),30);self.assertEqual(len(rows[0]['body']),1200)
        with self.assertRaises(ValueError):h.normalize({},[])
    def test_actions_are_explicit_and_ids_validated(self):
        with patch.object(h.notifications,'mako') as run:
            h.action('dismiss',3);h.action('open',4)
            self.assertEqual([c.args for c in run.call_args_list],[('dismiss','-n','3'),('invoke','-n','4','default')])
            with self.assertRaises(ValueError):h.action('open','3;exit')
            with self.assertRaises(ValueError):h.action('clear-history')

    def test_remove_snapshot_across_both_panels(self):
        recent = {i: {'id': i, 'summary': 'private'} for i in range(1, 36)}
        current = {36: {'id': 36}}
        with tempfile.TemporaryDirectory() as tmp, patch.object(h, 'state_file', return_value=Path(tmp)/'hidden'), \
             patch.object(h, 'owner', return_value=':1.10') as owner, \
             patch.object(h, 'buffers', side_effect=lambda: (current.copy(), recent.copy())), \
             patch.object(h.notifications, 'mako', return_value='') as mako:
            h.action('remove', (':1.10', {32}))
            before = h.snapshot()
            self.assertNotIn(32, before['ids'])
            self.assertEqual(len(before['rows']), 30)
            self.assertNotIn('private', h.state_file().read_text())
            current[37] = {'id': 37}
            mako.reset_mock()
            h.remove(before['owner'], before['ids'])
            mako.assert_called_once_with('dismiss', '-h', '-n', '36')
            recent[36] = current.pop(36)  # expired just as it was dismissed
            self.assertEqual(h.snapshot()['ids'], {37})
            owner.return_value = ':1.11'
            mako.reset_mock()
            h.remove(':1.10', {37})
            mako.assert_not_called()
            self.assertIn(32, h.snapshot()['ids'])

if __name__=='__main__':unittest.main()
