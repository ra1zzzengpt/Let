"""Unit tests for the About System page, hardware parsers and 3D model definitions."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gtk

CONFIG = Path(__file__).resolve().parents[1] / 'config'
sys.path[:0] = [str(CONFIG / 'waybar'), str(CONFIG / 'hypr/material')]
import settings
import settings_search
import system_overview as overview


class Parsers(unittest.TestCase):
    def test_every_feature_has_an_inspection_view(self):
        for key, _, _, _, _, parts in overview.MODELS:
            views = overview.INSPECT_VIEWS[key]
            self.assertEqual(set(views), {feature for _, feature in parts})
            for yaw, pitch, zoom in views.values():
                self.assertLessEqual(abs(pitch), 1.45)
                self.assertTrue(.7 <= zoom <= 1.65)
        self.assertLess(overview.INSPECT_VIEWS['cpu'][3][1], 0)

    def test_format_helpers(self):
        self.assertEqual(overview.format_bytes(0), '0 B')
        self.assertEqual(overview.format_bytes(1024 ** 3 * 16), '16.0 GiB')
        self.assertEqual(overview.format_bytes(None), '—')
        self.assertEqual(overview.format_uptime(59), '0m')
        self.assertEqual(overview.format_uptime(3665), '1h 1m')
        self.assertEqual(overview.format_uptime(90065), '1d 1h 1m')

    def test_os_and_memory(self):
        os_info = overview.parse_os_release('PRETTY_NAME="CachyOS Linux"\nID=cachyos\nBUILD_ID=rolling\n')
        self.assertEqual(os_info['name'], 'CachyOS Linux')
        self.assertEqual(os_info['build_id'], 'rolling')
        mem = overview.parse_meminfo(
            'MemTotal: 16384000 kB\nMemAvailable: 8192000 kB\nSwapTotal: 4096000 kB\nSwapFree: 3072000 kB\n'
        )
        self.assertAlmostEqual(mem['percent'], 50.0, places=1)
        self.assertAlmostEqual(mem['swap_percent'], 25.0, places=1)

    def test_cpu_gpu_and_storage(self):
        cpu_txt = '\n'.join([
            'processor\t: 0', 'vendor_id\t: GenuineIntel',
            'model name\t: 12th Gen Intel(R) Core(TM) i5-12400F', 'physical id\t: 0', 'core id\t\t: 0', '',
            'processor\t: 1', 'vendor_id\t: GenuineIntel',
            'model name\t: 12th Gen Intel(R) Core(TM) i5-12400F', 'physical id\t: 0', 'core id\t\t: 0', '',
            'processor\t: 2', 'vendor_id\t: GenuineIntel',
            'model name\t: 12th Gen Intel(R) Core(TM) i5-12400F', 'physical id\t: 0', 'core id\t\t: 1', '',
        ])
        cpu = overview.parse_cpuinfo(cpu_txt, max_mhz=4400.0, l3_cache='18M')
        self.assertEqual(cpu['vendor'], 'Intel')
        self.assertEqual(cpu['cores'], 2)
        self.assertEqual(cpu['threads'], 3)
        self.assertEqual(cpu['short_model'], 'Intel Core i5-12400F')
        self.assertAlmostEqual(cpu['max_ghz'], 4.4)

        gpu = overview.parse_nvidia_csv('NVIDIA GeForce RTX 5060, 8151, 512, 620.85.02, 46.5, 14.2, 155.0, 442, 405, 5')
        self.assertEqual(gpu['short_name'], 'GeForce RTX 5060')
        self.assertEqual(gpu['driver'], '620.85.02')
        self.assertAlmostEqual(gpu['vram_total_mib'], 8151.0)
        self.assertAlmostEqual(gpu['util'], 5.0)
        self.assertIsNone(overview.parse_nvidia_csv('bad line'))

        disks = overview.parse_lsblk(json.dumps({'blockdevices': [
            {'name': 'zram0', 'type': 'disk', 'size': 1000, 'tran': None, 'rota': False},
            {'name': 'sda', 'type': 'disk', 'model': 'WD Blue', 'size': 1000, 'tran': 'sata', 'rota': True},
            {'name': 'sdb', 'type': 'disk', 'model': 'SATA SSD', 'size': 2000, 'tran': 'sata', 'rota': False},
            {'name': 'nvme0n1', 'type': 'disk', 'model': 'XPG GAMMIX S11 Pro', 'size': 3000, 'tran': 'nvme', 'rota': False},
        ]}))
        self.assertEqual([d['kind'] for d in disks], ['NVMe SSD', 'SATA SSD', 'SATA HDD'])

    def test_search_and_shaders(self):
        import shutil
        import subprocess
        import tempfile
        for query in ('about system', 'rtx 5060', 'о системе', 'видеокарта'):
            self.assertIn('about_system', [row[0] for row in settings_search.search(query)])
        studio = (CONFIG / 'waybar/studio.frag').read_bytes()
        self.assertIn(b'// DEVICE', studio)
        validator = shutil.which('glslangValidator')
        with tempfile.TemporaryDirectory() as tmp:
            for key, *_ in overview.MODELS:
                raw = (CONFIG / f'waybar/{key}.frag').read_bytes()
                shader = raw.decode()
                self.assertIn('crop', shader, key)
                self.assertIn('offsetY', shader, key)
                self.assertIn('vec2 model(vec3 p)', shader, key)
                self.assertIn('void finishMaterial(', shader, key)
                if validator:
                    combined = Path(tmp) / f'{key}.frag'
                    combined.write_bytes(studio.replace(b'// DEVICE', raw))
                    res = subprocess.run([validator, str(combined)], capture_output=True, text=True)
                    self.assertEqual(res.returncode, 0, f'{key}.frag:\n{res.stdout}{res.stderr}')

    def test_summary_and_collect_resilience(self):
        info = overview.collect()
        text = overview.summary_text(info)
        self.assertIn('Kernel:', text)
        self.assertIn('CPU:', text)
        self.assertIn('GPU:', text)
        self.assertIn('Motherboard:', text)


@unittest.skipUnless(Gtk.init_check()[0], 'GTK display unavailable')
class Page(unittest.TestCase):
    def test_render_and_switch_models(self):
        app = settings.Settings()
        app.style()
        win = Gtk.OffscreenWindow()
        self.addCleanup(win.destroy)
        app.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        app.status = Gtk.Label()
        win.add(app.content)
        with patch.object(overview.GLib, 'timeout_add_seconds', return_value=1):
            app.page_about_system()
            win.show_all()
            toolbar = app.content.get_children()[1]
            tabs = toolbar.get_children()[0]
            self.assertEqual(len(tabs.get_children()), len(overview.MODELS))
            for btn, (key, *_) in zip(tabs.get_children(), overview.MODELS):
                btn.clicked()
                self.assertEqual(app.about_system_model, key)
            app.content.destroy()


if __name__ == '__main__':
    unittest.main()
