import sys
from pathlib import Path
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/waybar'))
import wifi_status as wifi


class WifiTests(unittest.TestCase):
    def test_ssids_and_active_access_point_deduplication(self):
        data = r'*:Cafe\: work:41:WPA2:AA\:BB\:CC\:DD\:EE\:01:wlan0:5180 MHz:36:270 Mbit/s'+'\n'+r':Cafe\: work:95:WPA2:AA\:BB\:CC\:DD\:EE\:02:wlan0:2412 MHz:1:130 Mbit/s'+'\n'+r':Guest:75::AA\:BB\:CC\:DD\:EE\:03:wlan0:2412 MHz:1:130 Mbit/s'
        rows=wifi.networks(data)
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]['ssid'],'Cafe: work')
        self.assertTrue(rows[0]['active'])
        self.assertEqual(rows[0]['signal'],41)
        self.assertEqual(rows[1]['security'],'Open')

    def test_counter_reset_and_unknown(self):
        self.assertIsNone(wifi.rates(None,(5,10,20)))
        self.assertIsNone(wifi.rates((1,100,200),(6,50,250)))
        self.assertEqual(wifi.rates((1,100,200),(6,5100,2700)),(1000,500))
        self.assertEqual(wifi.speed(None),'—')
        self.assertEqual(wifi.speed(2048),'2.0 KiB/s')

    def test_password_only_on_stdin(self):
        with patch.object(wifi.subprocess,'run') as run:
            run.return_value.returncode=0;run.return_value.stdout=''
            wifi.connect({'bssid':'AA:BB:CC:DD:EE:FF','device':'wlan0'},'test-secret')
            args=run.call_args.args[0]
            self.assertNotIn('test-secret',args)
            self.assertIn('--ask',args)
            self.assertEqual(run.call_args.kwargs['input'],'test-secret\n')

    def test_errors_do_not_expose_command_output(self):
        with patch.object(wifi.subprocess,'run') as run:
            run.return_value.returncode=1;run.return_value.stderr='secret';run.return_value.stdout='secret'
            with self.assertRaises(RuntimeError) as error:wifi.radio(True)
            self.assertNotIn('secret',str(error.exception))

    def test_details_preserve_ipv6(self):
        self.assertEqual(wifi.details(r'IP6.ADDRESS[1]:fe80\:\:1234/64')['IP6.ADDRESS[1]'],'fe80::1234/64')
