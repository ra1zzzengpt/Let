import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/hypr/material'))
from settings_motion import frame

class MotionTest(unittest.TestCase):
    def test_emblem_fades_out_and_settles_without_overshoot(self):
        self.assertEqual(frame(-1)['emblem_alpha'],0)
        self.assertEqual(frame(2)['emblem_alpha'],0)
        self.assertEqual(frame(1)['emblem_scale'],1)
        self.assertEqual(frame(1)['angle'],0)
        frames=[frame(i/100) for i in range(101)]
        self.assertTrue(all(0<=f['emblem_alpha']<=1 for f in frames))
        self.assertTrue(all(a['emblem_scale']<=b['emblem_scale'] for a,b in zip(frames,frames[1:])))
        self.assertTrue(all(a['angle']>=b['angle'] for a,b in zip(frames,frames[1:])))

if __name__=='__main__':unittest.main()
