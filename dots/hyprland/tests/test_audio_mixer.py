import sys
from pathlib import Path
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/waybar'))
import audio_mixer as audio


class AudioTests(unittest.TestCase):
    def test_channels_default_and_distinct_app_streams(self):
        vol={'front-left':{'value':32768},'front-right':{'value':65536}}
        data=audio.normalize({'default_sink_name':'headset'},[{'index':2,'name':'headset','volume':vol,'mute':True}],
                             [{'index':5,'sink':2,'volume':vol,'properties':{'application.name':'Browser','media.name':'Video'}},
                              {'index':6,'sink':2,'volume':vol,'properties':{'application.name':'Browser','media.name':'Music'}}])
        self.assertEqual(data['default']['volume'],75)
        self.assertTrue(data['default']['mute'])
        self.assertEqual(len(data['apps']),2)
        self.assertIsNone(audio.volume({}))

    def test_volume_bounds_and_target_validation(self):
        with patch.object(audio,'run') as run:
            for value in [-1,151,float('nan')]:
                with self.assertRaises(ValueError):audio.set_volume('sink-input',42,value)
            with self.assertRaises(ValueError):audio.set_volume('sink-input','--all',50)
            run.assert_not_called()
            audio.set_volume('sink-input',42,51.2)
            run.assert_called_once_with('set-sink-input-volume','42','51%')

    def test_output_moves_only_previous_default_streams(self):
        data={'outputs':[{'name':'old'},{'name':'new'}],'default':{'index':1},'apps':[{'index':3,'sink':1},{'index':4,'sink':2}]}
        with patch.object(audio,'snapshot',return_value=data),patch.object(audio,'run') as run:
            audio.set_output('new',True)
            self.assertEqual([call.args for call in run.call_args_list],[('set-default-sink','new'),('move-sink-input','3','new')])

    def test_output_disappeared_never_changes_default(self):
        with patch.object(audio,'snapshot',return_value={'outputs':[]}),patch.object(audio,'run') as run:
            with self.assertRaises(ValueError):audio.set_output('gone',True)
            run.assert_not_called()
