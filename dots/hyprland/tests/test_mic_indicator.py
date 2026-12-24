#!/usr/bin/env python3
"""Unit tests for Waybar microphone activity indicator."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/waybar'))
import mic_indicator as mic


class MicIndicatorTests(unittest.TestCase):
    def _sources(self, *, mute=False, state='IDLE'):
        return [
            {
                'index': 10,
                'name': 'alsa_output.pci.analog-stereo.monitor',
                'description': 'Monitor of Built-in Audio',
                'mute': False,
                'state': 'RUNNING',
                'properties': {'device.class': 'monitor'},
            },
            {
                'index': 42,
                'name': 'alsa_input.usb-FIFINE_AM8.mono-fallback',
                'description': 'FIFINE AM8',
                'mute': mute,
                'state': state,
                'properties': {'device.class': 'sound'},
            },
        ]

    def test_idle_when_only_monitor_is_running(self):
        outputs = [{'index': 1, 'source': 10, 'corked': False, 'properties': {'application.name': 'cava'}}]
        res = mic.evaluate({'default_source_name': 'alsa_input.usb-FIFINE_AM8.mono-fallback'}, self._sources(), outputs)
        self.assertEqual(res['class'], 'idle')
        self.assertEqual(res['text'], '●')
        self.assertIn('idle', res['tooltip'].lower())

    def test_active_when_app_records_unmuted_mic(self):
        outputs = [{'index': 7, 'source': 42, 'corked': False, 'properties': {'application.name': 'Discord <Web>'}}]
        res = mic.evaluate({'default_source_name': 'alsa_input.usb-FIFINE_AM8.mono-fallback'}, self._sources(), outputs)
        self.assertEqual(res['class'], 'active')
        self.assertIn('Discord &lt;Web&gt;', res['tooltip'])

    def test_idle_when_corked_or_peak_detect(self):
        outputs = [
            {'index': 7, 'source': 42, 'corked': True, 'properties': {'application.name': 'OBS'}},
            {'index': 8, 'source': 42, 'corked': False, 'properties': {'application.name': 'PulseAudio Volume Control', 'media.name': 'Peak detect'}},
        ]
        res = mic.evaluate({'default_source_name': 'alsa_input.usb-FIFINE_AM8.mono-fallback'}, self._sources(), outputs)
        self.assertEqual(res['class'], 'idle')

    def test_idle_and_muted_when_source_muted_even_with_listener(self):
        outputs = [{'index': 9, 'source': 42, 'corked': False, 'properties': {'application.name': 'Telegram'}}]
        res = mic.evaluate(
            {'default_source_name': 'alsa_input.usb-FIFINE_AM8.mono-fallback'},
            self._sources(mute=True, state='RUNNING'),
            outputs,
        )
        self.assertEqual(res['class'], 'idle')
        self.assertIn('muted', res['tooltip'].lower())
        self.assertIn('Telegram', res['tooltip'])

    def test_active_when_native_pipewire_marks_source_running(self):
        res = mic.evaluate(
            {'default_source_name': 'alsa_input.usb-FIFINE_AM8.mono-fallback'},
            self._sources(mute=False, state='RUNNING'),
            [],
        )
        self.assertEqual(res['class'], 'active')
        self.assertIn('FIFINE AM8', res['tooltip'])


if __name__ == '__main__':
    unittest.main()
