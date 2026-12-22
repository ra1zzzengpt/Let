import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / 'config'
sys.path.insert(0, str(ROOT/'waybar'))
import wireless_battery as w


class Wireless(unittest.TestCase):
    def test_empty_and_no_fake_zero(self):
        self.assertEqual(w.render([], None)['text'], '')
        self.assertNotIn('%', w.render([], (None, 'unavailable'))['text'])
        result = w.render([('Mouse <1>', 12), ('Keys', 100)], (0, 'estimated'))
        self.assertIn('0%', result['text'])
        self.assertIn('&lt;1&gt;', result['tooltip'])
        self.assertEqual(result['class'], ['critical', 'connected'])

    def test_only_headphones_enable_highlight(self):
        for headset in (None, (None, 'waiting')):
            self.assertEqual(w.render([('Mouse', 10)], headset)['class'], 'critical')
        self.assertEqual(w.render([], (None, 'waiting'))['class'], 'unknown')
        self.assertEqual(w.render([], (70, 'estimated'))['class'], ['normal', 'connected'])
        with tempfile.TemporaryDirectory() as tmp, patch.object(w.bluez, 'call') as call:
            for icon, connected, expected in [('audio-headset', False, False), ('input-mouse', True, False),
                                               ('audio-headphones', True, True), ('audio-headset', True, True)]:
                data = {'a': {w.bluez.DEVICE: {'Icon': icon, 'Connected': connected}}}
                call.return_value.unpack.return_value = [data]
                devices, headphones = w.peripherals(Path(tmp))
                self.assertEqual(headphones, expected)
                row = w.render(devices, None, headphones)
                self.assertEqual('connected' in row['class'], expected)
                self.assertEqual(bool(row['text']), expected)

    def test_headset_waits_for_audio_and_shares_cache(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(w, 'query', return_value=(42, 'estimate')) as run:
            card = Path(tmp)
            cache = card/'sample'
            for name in ('pcm0p', 'pcm0c'):
                status = card/name/'sub0/status'
                status.parent.mkdir(parents=True)
                status.write_text('closed')
            status.write_text('state: RUNNING')
            self.assertIsNone(w.sample(card, cache, 'tool', 1000)[0])
            run.assert_not_called()
            status.write_text('closed')
            for now in (1001, 1002, 1900):
                self.assertEqual(w.sample(card, cache, 'tool', now)[0], 42)
            run.assert_called_once()
            status.write_text('state: RUNNING')
            self.assertIsNone(w.sample(card, cache, 'tool', 1901)[0])

    def test_receiver_and_cli(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(w.shutil, 'which', return_value='g435-tray'), \
                patch.dict(w.os.environ, XDG_RUNTIME_DIR=tmp), patch.object(w.subprocess, 'run') as run:
            sound = Path(tmp)
            card = sound/'card1'
            status = card/'pcm0p/sub0/status'
            status.parent.mkdir(parents=True)
            status.write_text('closed')
            (card/'usbid').write_text('046d:0acb')
            run.return_value.returncode = 0
            run.return_value.stdout = '94% (4140 mV)'
            self.assertEqual(w.g435(sound)[0], 94)
            self.assertEqual(run.call_args.args[0], ['g435-tray', '--once'])
            (card/'usbid').write_text('0000:0000')
            self.assertIsNone(w.g435(sound))

    def test_popup_only_reads_current_receiver_cache(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(w.os.environ, XDG_RUNTIME_DIR=tmp), \
                patch.object(w.shutil, 'which', return_value='g435-tray'), \
                patch.object(w.time, 'time', return_value=2000), patch.object(w, 'query') as query:
            sound = Path(tmp)
            card = sound/'card1'
            card.mkdir()
            (card/'usbid').write_text('046d:0adf')
            cache = sound/'let-g435.json'
            self.assertIsNone(w.g435(sound, cache_only=True)[0])
            self.assertFalse(cache.exists())
            for level, stamp, expected in [(0, 1101, 0), (91, 1100, None), (100, 1999, 100),
                                           (True, 1999, None), (101, 1999, None), (45, 2001, None)]:
                cache.write_text(json.dumps(dict(level=level, stamp=stamp, note='estimate')))
                self.assertEqual(w.g435(sound, cache_only=True)[0], expected)
            cache.write_text('{')
            self.assertIsNone(w.g435(sound, cache_only=True)[0])
            (card/'usbid').unlink()
            self.assertIsNone(w.g435(sound, cache_only=True))
            query.assert_not_called()

    def test_no_laptop_or_disconnected_device(self):
        data = {'a': {w.bluez.DEVICE: {'Connected': True, 'Alias': 'Mouse'}, 'org.bluez.Battery1': {'Percentage': 17}},
                'b': {w.bluez.DEVICE: {'Connected': False}, 'org.bluez.Battery1': {'Percentage': 88}}}
        with tempfile.TemporaryDirectory() as tmp, patch.object(w.bluez, 'call') as call:
            call.return_value.unpack.return_value = [data]
            for scope in ('System', 'Device'):
                path = Path(tmp)/scope
                path.mkdir()
                (path/'scope').write_text(scope)
                (path/'capacity').write_text('22')
            self.assertEqual(w.peripherals(Path(tmp)), ([('Mouse', 17), ('Device', 22)], False))


if __name__ == '__main__':
    unittest.main()
