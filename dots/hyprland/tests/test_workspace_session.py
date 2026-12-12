import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/waybar'))
import workspace_session as s

class SessionTest(unittest.TestCase):
    def test_custom_quoted_arguments_and_class_matching(self):
        app, = s.parse_apps({'apps':[{'name':'Editor','workspace':8,'command':'code --folder-uri "file:///a b"','classes':['Code']} ]})
        self.assertEqual(app.args,('--folder-uri','file:///a b'))
        self.assertTrue(s.matches(app,{'class':'CODE'}))
        self.assertFalse(s.matches(app,{'class':'code','mapped':False}))
    def test_legacy_and_validation(self):
        self.assertEqual(s.parse_apps({'apps':[{'name':'Kitty','workspace':9}]})[0].workspace,9)
        for row in ({'name':'X','command':'x','classes':[]}, {'name':'Kitty','workspace':0}, {'name':'X','command':'"','classes':['x']}):
            with self.assertRaises(ValueError):s.parse_apps({'apps':[row]})
        with self.assertRaises(ValueError):s.parse_apps({'apps':[{'name':'Kitty'},{'name':'Kitty'}]})
        self.assertEqual(s.parse_apps({'apps':[]}),())

if __name__=='__main__':unittest.main()
