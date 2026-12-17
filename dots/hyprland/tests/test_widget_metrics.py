#!/usr/bin/env python3
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
root=Path(__file__).resolve().parents[1]/'config'
sys.path[:0]=[str(root/'hypr/material'),str(root/'waybar')]
from widget_metrics import drm_delta,Metrics

class MetricsTest(unittest.TestCase):
    def test_gpu_counter_delta_capacity_and_regression(self):
        key=('0000:00:02.0','1')
        old={key:{'render':(1000000000,2)}}
        value,current=drm_delta(old,{key:{'render':(2000000000,2)}},1)
        self.assertAlmostEqual(value,.5)
        value,regressed=drm_delta(current,{key:{'render':(1500000000,2)}},1)
        self.assertEqual(value,0);self.assertEqual(regressed,current)
    def test_new_gpu_clients_need_a_second_sample(self):
        self.assertIsNone(drm_delta({}, {('gpu','1'):{'render':(10**15,1)}},1)[0])
    def test_missing_metric_does_not_break_other_widgets(self):
        m=Metrics()
        with patch.object(m,'gpu_sample',side_effect=OSError()),patch.object(m,'memory_sample',return_value={'value':'1 GiB'}):
            result=m.sample({'gpu','memory'})
        self.assertEqual(result['gpu']['value'],'—')
        self.assertEqual(result['memory']['value'],'1 GiB')
    def test_gpu_temperature_reads_only_gpu_sensors(self):
        import tempfile
        import widget_metrics as m
        with tempfile.TemporaryDirectory() as tmp, patch.object(m.shutil, 'which', return_value=None):
            root = Path(tmp)
            hw = root/'card0/device/hwmon/hwmon1'
            hw.mkdir(parents=True)
            (hw/'temp1_input').write_text('61000')
            (hw/'temp1_label').write_text('mem')
            self.assertIsNone(m.gpu_temperature(root)[0])
            (hw/'temp1_label').write_text('edge')
            self.assertEqual(m.gpu_temperature(root)[0], 61)
            (hw/'temp1_input').write_text('nan')
            self.assertIsNone(m.gpu_temperature(root)[0])

    def test_nvidia_fallback(self):
        import widget_metrics as m
        with patch.object(m.shutil,'which',return_value='nvidia-smi'), patch.object(m.subprocess,'check_output',return_value='72'):
            self.assertEqual(m.gpu_temperature(Path('/missing'))[0], 72)

    def test_no_requested_metrics_does_no_work(self):
        self.assertEqual(Metrics().sample(set()),{})

if __name__=='__main__':unittest.main()
