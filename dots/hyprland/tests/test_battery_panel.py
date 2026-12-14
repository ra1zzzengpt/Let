import sys
from pathlib import Path
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/waybar'))
import battery_status as battery


class BatteryTests(unittest.TestCase):
    def display(self, **values):
        return dict(IsPresent=True,Type=2,State=2,Percentage=50,Energy=30,EnergyFull=60,EnergyRate=10,**values)

    def test_upower_estimate_preferred(self):
        result=battery.normalize(self.display(TimeToEmpty=7200),[],True)
        self.assertEqual(result['time'],'2 h 00 min')
        self.assertFalse(result['estimated'])

    def test_calculated_estimate_and_unknown_rate(self):
        data=self.display();result=battery.normalize(data,[],True)
        self.assertEqual(result['time'],'3 h 00 min')
        self.assertTrue(result['estimated'])
        data['EnergyRate']=0
        self.assertIsNone(battery.normalize(data,[],True)['time'])
        data['State']=4;data['TimeToEmpty']=3600
        self.assertIsNone(battery.normalize(data,[],False)['time'])

    def test_charging_time_and_weighted_health(self):
        data=self.display();data.update(State=1,Energy=40,EnergyRate=20)
        result=battery.normalize(data,[{'EnergyFull':60,'EnergyFullDesign':80},{'EnergyFull':30,'EnergyFullDesign':40}],False)
        self.assertEqual(result['time'],'1 h 00 min')
        self.assertEqual(result['health'],75)
        self.assertIsNone(battery.normalize(data,[{'EnergyFull':60}],False)['health'])

    def test_no_battery_and_invalid_values(self):
        result=battery.normalize({},[],False)
        self.assertFalse(result['present']);self.assertIsNone(result['percentage'])
        for value in (None,-1,0,float('nan')):self.assertIsNone(battery.duration(value))

    def test_unsupported_profile_does_not_write(self):
        data={'available':['balanced','power-saver'],'active':'balanced','inhibited':'','service':'test','path':'/test'}
        with patch.object(battery,'power_profiles',return_value=data),patch.object(battery,'call') as call:
            with self.assertRaises(ValueError):battery.set_profile('performance')
            call.assert_not_called()

    def test_profile_change_is_explicit_and_verified(self):
        data={'available':['balanced','power-saver'],'active':'balanced','inhibited':'','service':'test','path':'/test'}
        with patch.object(battery,'power_profiles',side_effect=[data,dict(data,active='power-saver')]),patch.object(battery,'call') as call:
            battery.set_profile('power-saver')
            self.assertEqual(call.call_args.args[4].unpack(),('test','ActiveProfile','power-saver'))
