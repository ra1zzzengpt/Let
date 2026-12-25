import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/waybar'))
import workspaces as ws
from workspaces import TURN_BASE, TURN_FRAMES, TURN_ICONS, payload, rotated_icon

class WorkspacesTest(unittest.TestCase):
    def test_active_icon_pill_keeps_its_shape_when_empty(self):
        windows = [{'class': 'kitty', 'workspace': {'id': 12}}]
        for mode in ('mixed', 'icons'):
            self.assertIn('pill', payload(12, 12, [], mode)['class'])
            self.assertIn('pill', payload(12, 12, windows, mode)['class'])
            self.assertNotIn('pill', payload(12, 13, windows, mode)['class'])
        self.assertNotIn('pill', payload(12, 12, windows, 'numbers')['class'])

    def test_expansion_and_filtering(self):
        windows=[{'class':'kitty', 'workspace':{'id':1}} for _ in range(8)]
        windows.append({'class':'firefox','workspace':{'id':2}})
        data=payload(1,1,windows,'icons')
        self.assertIn('expanded',data['class'])
        self.assertEqual(data['text'].count(''),6)
        self.assertTrue(data['text'].endswith('+2'))
        self.assertEqual(payload(1,2,windows,'numbers')['text'],'1')
        self.assertEqual(payload(3,2,windows,'icons')['text'],'3')
    def test_clion_uses_dev_clion_not_pycharm(self):
        windows = [{'class': 'jetbrains-clion', 'workspace': {'id': 5}}]
        self.assertEqual(payload(5, 1, windows, 'icons')['text'], '\ue78e')
        self.assertEqual(payload(5, 5, windows, 'icons', frame=5)['text'], rotated_icon('\ue78e', 5))

    def test_unknown_app_and_markup(self):
        row={'class':'<custom>', 'workspace':{'id':1}}
        data=payload(1,1,[row],'mixed')
        self.assertEqual(data['text'],'1  ')
        self.assertIn('&lt;custom&gt;',data['tooltip'])
        self.assertNotIn('expanded',data['class'])
    def test_active_icon_frames_rotate_only_the_icon_pill(self):
        windows=[{'class':'zen','workspace':{'id':1}}, {'class':'kitty','workspace':{'id':1}},
                 {'class':'spotify','workspace':{'id':2}}]
        turned=' '.join(rotated_icon(icon,4) for icon in ('󰖟',''))
        self.assertEqual(payload(1,1,windows,'icons',frame=4)['text'],turned)
        self.assertEqual(payload(2,1,windows,'icons',frame=4)['text'],'')
        self.assertEqual(payload(1,1,windows,'mixed',frame=4)['text'],'1  󰖟 ')
        self.assertEqual(payload(1,1,windows,'icons',frame=TURN_FRAMES)['text'],
                         payload(1,1,windows,'icons',frame=0)['text'])
        for index,icon in enumerate(TURN_ICONS):
            self.assertEqual(ord(rotated_icon(icon,0)),TURN_BASE+index*TURN_FRAMES)

    def test_window_focus_and_workspace_changes_turn_once_then_settle(self):
        turn = ws.IconTurn()
        clients = [{'class': 'kitty', 'workspace': {'id': 1}, 'address': '0x1', 'focusHistoryID': 0},
                   {'class': 'kitty', 'workspace': {'id': 1}, 'address': '0x2', 'focusHistoryID': 1},
                   {'class': 'zen', 'workspace': {'id': 2}, 'address': '0x3'}]
        self.assertIn(b'activewindowv2', ws.EVENTS)
        turn.update({'id': 1}, clients, 'icons', 0)
        self.assertEqual(turn.sample(0), (None, None))
        clients[0]['focusHistoryID'], clients[1]['focusHistoryID'] = 1, 0
        turn.update({'id': 1}, clients, 'icons', 1)
        self.assertEqual(turn.sample(1)[0], 0)
        turn.update({'id': 1}, clients, 'icons', 1.1)  # duplicate event
        self.assertEqual(turn.sample(1 + ws.TURN_SECONDS / 2)[0], TURN_FRAMES // 2)
        self.assertEqual(turn.sample(1 + ws.TURN_SECONDS), (None, None))
        turn.update({'id': 2, 'lastwindow': '0x3'}, clients, 'icons', 2)
        self.assertEqual(turn.sample(2)[0], 0)
        turn.update({'id': 1}, clients, 'icons', 2.1)
        self.assertEqual(turn.sample(2.1)[0], 0)
        turn.update({'id': 1}, clients, 'mixed', 2.2)
        self.assertEqual(turn.sample(2.2), (None, None))
        turn.update({'id': 2}, clients, 'numbers', 3)
        self.assertEqual(turn.sample(3), (None, None))
        turn.update({'id': 3}, clients, 'icons', 4)
        self.assertEqual(turn.sample(4), (None, None))

if __name__=='__main__':unittest.main()
