#!/usr/bin/env python3
"""Weather API contract: panel compatibility and optional forecast data."""
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/waybar'))
import weather

class WeatherTest(unittest.TestCase):
    def fetch(self, details=False, daily=None):
        data={'current':{'temperature_2m':-3,'apparent_temperature':-6,
              'wind_speed_10m':2,'weather_code':71,'is_day':0,'time':'2026-12-07T01:00'},
              'timezone':'Europe/Moscow','daily':daily or {}}
        with patch.object(Path,'read_text',return_value=json.dumps({'city':'A & B','latitude':55,'longitude':37})), patch.object(weather,'urlopen',return_value=io.StringIO(json.dumps(data))):
            return weather.weather(details=details)

    def test_panel_retries_offline_start_then_resumes_normal_interval(self):
        online = self.fetch()
        attempts = [OSError('DNS not ready')] * 6 + [online, TimeoutError()]
        output = io.StringIO()
        with patch.object(weather, 'weather', side_effect=attempts), \
             patch.object(weather.time, 'sleep', side_effect=[None] * 7 + [StopIteration]) as sleep, \
             patch.object(sys, 'stdout', output):
            with self.assertRaises(StopIteration):
                weather.run_panel(watch=True)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [5,10,20,40,60,60,1800,5])
        rows = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(rows[0]['class'], 'offline')
        self.assertEqual(rows[0]['alt'], '—°')
        self.assertEqual(rows[6], online)

    def test_one_shot_still_exits_offline(self):
        output = io.StringIO()
        with patch.object(weather, 'weather', side_effect=OSError()), \
             patch.object(weather.time, 'sleep') as sleep, patch.object(sys, 'stdout', output):
            weather.run_panel()
        sleep.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['class'], 'offline')

    def test_panel_contract(self):
        result=self.fetch()
        self.assertEqual(set(result),{'text','tooltip','class','alt'})
        self.assertEqual(result['alt'],'-3°')
        import xml.etree.ElementTree as ET
        self.assertIn('-3°',''.join(ET.fromstring('<root>'+result['text']+'</root>').itertext()))
        self.assertEqual(result['class'],'snow')
        self.assertIn('A &amp; B',result['tooltip'])

    def test_desktop_details_and_missing_daily(self):
        data=self.fetch(True)
        self.assertFalse(data['day'])
        self.assertEqual(data['code'],71)
        self.assertIsNone(data['high'])
        data=self.fetch(True,{'temperature_2m_max':[-1],'temperature_2m_min':[None]})
        self.assertEqual(data['high'],-1)
        self.assertIsNone(data['low'])

    def test_forecast_crosses_midnight_and_skips_invalid_samples(self):
        data={'current':{'temperature_2m':2,'apparent_temperature':0,'wind_speed_10m':1,
              'weather_code':3,'is_day':0,'time':'2026-12-07T23:30'},'timezone':'UTC',
              'hourly':{'time':['2026-12-07T23:00','2026-12-08T00:00','2026-12-08T01:00'],
              'precipitation_probability':[0,47,None],'temperature_2m':[2,3,None],'weather_code':[3,0,1],'is_day':[0,0,0]}}
        with patch.object(Path,'read_text',return_value=json.dumps({'city':'Test','latitude':0,'longitude':0})), patch.object(weather,'urlopen',return_value=io.StringIO(json.dumps(data))):
            result=weather.weather(details=True)
        self.assertEqual(len(result['hourly']),1)
        self.assertEqual(result['hourly'][0]['rain'],47)
        self.assertEqual(result['hourly'][0]['time'],'2026-12-08T00:00')
        self.assertIsNone(result['humidity'])

if __name__=='__main__':unittest.main()
