import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/waybar'))
from workspaces import payload

class WorkspacesTest(unittest.TestCase):
    def test_expansion_and_filtering(self):
        windows=[{'class':'kitty', 'workspace':{'id':1}} for _ in range(8)]
        windows.append({'class':'firefox','workspace':{'id':2}})
        data=payload(1,1,windows,'icons')
        self.assertIn('expanded',data['class'])
        self.assertEqual(data['text'].count(''),6)
        self.assertTrue(data['text'].endswith('+2'))
        self.assertEqual(payload(1,2,windows,'numbers')['text'],'1')
        self.assertEqual(payload(3,2,windows,'icons')['text'],'3')
    def test_unknown_app_and_markup(self):
        row={'class':'<custom>', 'workspace':{'id':1}}
        data=payload(1,1,[row],'mixed')
        self.assertEqual(data['text'],'1  ')
        self.assertIn('&lt;custom&gt;',data['tooltip'])
        self.assertNotIn('expanded',data['class'])

if __name__=='__main__':unittest.main()
