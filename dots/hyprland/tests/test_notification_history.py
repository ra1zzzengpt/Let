import sys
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

if __name__=='__main__':unittest.main()
