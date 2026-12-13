import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/waybar'))
import media_player as m

class MediaTest(unittest.TestCase):
    def test_prefers_playing_then_stable_instance(self):
        paused={'instance':'a','status':'paused'};playing={'instance':'b','status':'playing'}
        self.assertEqual(m.select_player([paused,playing]),playing)
        self.assertEqual(m.select_player([playing,paused]),playing)
        self.assertIsNone(m.select_player([{'instance':'a','status':'stopped'}]))
    def test_markup_and_separate_button(self):
        row={'instance':'test','status':'playing','title':'A < B','artist':'A & B','can_toggle':True}
        self.assertIn('A &lt; B',m.render(row)['text'])
        self.assertEqual(m.render(row,True)['text'],'')
        row['status']='paused';self.assertEqual(m.render(row,True)['text'],'')
        self.assertEqual(m.render(None)['text'],'')
    def test_toggle_only_targets_displayed_player_and_rejects_stale_data(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'media.json'
            with patch.object(m,'state_path',return_value=path),patch.object(m.subprocess,'run') as run:
                row={'instance':'firefox.instance_123','status':'playing','can_toggle':True}
                path.write_text(json.dumps({'updated':time.time(),'player':row}));m.toggle()
                self.assertEqual(run.call_args.args[0],['playerctl','--player=firefox.instance_123','play-pause'])
                run.reset_mock();path.write_text(json.dumps({'updated':time.time()-80,'player':row}));m.toggle();run.assert_not_called()
                row['instance']='one,two';path.write_text(json.dumps({'updated':time.time(),'player':row}));self.assertIsNone(m.read_state())

if __name__=='__main__':unittest.main()
