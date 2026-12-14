import sys
from pathlib import Path
import unittest
from unittest.mock import Mock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/waybar'))
import bluetooth_status as bt
from bluetooth_agent import Agent
from gi.repository import GLib


class BluetoothTests(unittest.TestCase):
    def test_device_order_battery_and_adapters(self):
        data=bt.unpack_devices({'/a':{bt.ADAPTER:{'Powered':True,'Alias':'USB'}},'/b':{bt.DEVICE:{'Alias':'Mouse','Connected':False,'Paired':True}},'/c':{bt.DEVICE:{'Alias':'Headset','Connected':True},'org.bluez.Battery1':{'Percentage':73}},'/d':{bt.DEVICE:{'Alias':'Phone'},'org.bluez.Battery1':{'Percentage':150}}})
        self.assertEqual([x['name'] for x in data['devices']],['Headset','Mouse','Phone'])
        self.assertEqual(data['devices'][0]['battery'],73)
        self.assertIsNone(data['devices'][1]['battery'])
        self.assertIsNone(data['devices'][2]['battery'])

    def test_profiles_skip_unavailable_and_match_address(self):
        cards=[{'name':'bluez_card.AA_BB_CC_DD_EE_FF','profiles':{'a2dp':{'description':'Music','available':'yes'},'headset':{'available':'no'},'off':{}},'active_profile':'a2dp'}]
        row=bt.audio_cards(cards)['AA:BB:CC:DD:EE:FF']
        self.assertEqual(row['options'],[('a2dp','Music')])

    def agent(self):
        agent=object.__new__(Agent);agent.owner=':1.55';agent.alive=True;agent.target='/device';agent.pending=None;agent.prompt=Mock()
        return agent

    def test_pair_confirmation_is_not_automatic(self):
        agent=self.agent();inv=Mock()
        agent.handle(None,':1.55',None,None,'RequestConfirmation',GLib.Variant('(ou)',('/device',123456)),inv)
        inv.return_value.assert_not_called()
        agent.answer('RequestConfirmation',True)
        inv.return_value.assert_called_once()
        self.assertIsNone(agent.pending)

    def test_unrelated_device_or_sender_rejected(self):
        for sender,path in [(':1.99','/device'),(':1.55','/other')]:
            agent=self.agent();inv=Mock()
            agent.handle(None,sender,None,None,'RequestAuthorization',GLib.Variant('(o)',(path,)),inv)
            inv.return_dbus_error.assert_called_once();agent.prompt.assert_not_called()

    def test_pin_validation_and_cancel(self):
        agent=self.agent();agent.pending=Mock();inv=agent.pending
        with self.assertRaises(ValueError):agent.answer('RequestPasskey',True,'1234567')
        inv.return_value.assert_not_called()
        agent.answer('RequestPasskey',True,'000123')
        self.assertEqual(inv.return_value.call_args.args[0].unpack(),(123,))
        agent.pending=Mock();inv=agent.pending;agent.answer('RequestPinCode',False)
        inv.return_dbus_error.assert_called_once()

    def test_stale_audio_profile_never_applies(self):
        with patch.object(bt,'snapshot',return_value={'audio':{}}),patch.object(bt.subprocess,'run') as run:
            with self.assertRaises(ValueError):bt.set_profile('gone','a2dp')
            run.assert_not_called()
