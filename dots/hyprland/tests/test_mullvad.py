import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/waybar'))
import mullvad_status as m

class MullvadTest(unittest.TestCase):
    def test_states_are_never_mistaken_for_connected(self):
        for state in ('connecting','disconnecting','error','unknown'):
            result=m.render({'state':state})
            self.assertNotEqual(result['class'],'connected')
            self.assertNotIn('',result['text'])
        self.assertEqual(m.render({'state':'disconnected'})['text'],'')
        self.assertEqual(m.render({'state':'disconnected','details':{'locked_down':True}})['class'],'blocked')
        self.assertEqual(m.render({'state':'connected','details':{'location':{'country':'Sweden'}}})['text'],'  Sweden')
    def test_warning_prefix_and_country_list(self):
        with patch.object(m,'run',return_value='Warning: account revoked\n{"state":"error"}\n'):
            self.assertEqual(m.status()['state'],'error')
        with patch.object(m,'run',return_value='Sweden (se)\n\tStockholm (sto)\nGermany (de)\n'):
            self.assertEqual(m.countries(),[('de','Germany'),('se','Sweden')])
    def test_country_actions_are_validated(self):
        with patch.object(m,'run') as run:
            m.action('country','se')
            self.assertEqual([c.args for c in run.call_args_list],[('relay','set','location','se'),('connect',)])
            with self.assertRaises(ValueError):m.action('country','se;exit')
            with self.assertRaises(ValueError):m.action('login')

class PopupStateTest(unittest.TestCase):
    def test_primary_action_matches_state(self):
        from vpn_popup import presentation
        for state,action in [('connected','disconnect'),('disconnected','connect'),('connecting','disconnect'),('disconnecting',None),('error','connect')]:
            self.assertEqual(presentation({'state':state})['action'],action)
        self.assertEqual(presentation({'state':'disconnected','details':{'locked_down':True}})['status'],'Internet blocked')
        view=presentation({'state':'connected','details':{'location':{'country':'Sweden','city':'Stockholm'}}})
        self.assertEqual((view['title'],view['detail']),('Sweden','Stockholm'))

if __name__=='__main__':unittest.main()
