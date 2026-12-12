import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/hypr/material'))
from settings_motion import frame

class MotionTest(unittest.TestCase):
    def test_endpoints_and_monotonic_content_reveal(self):
        self.assertEqual(frame(-1)['opacity'],0)
        self.assertEqual(frame(2)['opacity'],1)
        self.assertEqual(frame(1)['emblem_alpha'],0)
        self.assertEqual(frame(1)['scale'],1)
        self.assertEqual(frame(1)['offset'],0)
        frames=[frame(i/100) for i in range(101)]
        self.assertTrue(all(a['scale']<=b['scale'] for a,b in zip(frames,frames[1:])))
        self.assertTrue(all(a['offset']>=b['offset'] for a,b in zip(frames,frames[1:])))
        self.assertGreater(frame(.25)['emblem_alpha'],.9)
        self.assertEqual(frame(.8)['emblem_alpha'],0)

if __name__=='__main__':unittest.main()
