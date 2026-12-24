#!/usr/bin/env python3
"""The server widget never swaps its icon summary for text labels."""
import json
import os
import sys
import tempfile
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/waybar'))
import server_status

STATUS = {
    "host": {"hostname": "server"},
    "cpu": {"percent": 12},
    "memory": {"percent": 45},
    "docker": {"available": True, "running": 3},
}


def waybar_error(config, message, cached=None, cached_at=None):
    return server_status.waybar_error(config, message, None, cached, cached_at)


class CacheTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(self._unlink)
        self._env = os.environ.get('XDG_STATE_HOME')
        os.environ['XDG_STATE_HOME'] = self.tmp

    def _unlink(self):
        if self._env is None:
            os.environ.pop('XDG_STATE_HOME', None)
        else:
            os.environ['XDG_STATE_HOME'] = self._env

    def test_cache_round_trip(self):
        server_status.save_cache(STATUS)
        loaded, when = server_status.load_cache()
        self.assertEqual(loaded, STATUS)
        self.assertTrue(isinstance(when, int) and when > 0)

    def test_broken_cache_is_ignored(self):
        path = server_status.cache_path()
        path.parent.mkdir(parents=True)
        path.write_text('{broken')
        self.assertEqual(server_status.load_cache(), (None, None))

    def test_error_keeps_last_numbers_without_text(self):
        out = waybar_error({'host': 'h'}, ValueError('token rejected'), STATUS, 1700000000)
        self.assertEqual(out['text'], ' 12%  󰍛 45%  󰡨 3')
        self.assertEqual(out['class'], 'offline')
        self.assertNotIn('SSH', out['text'])
        self.assertIn('data may be stale', out['tooltip'])

    def test_error_without_cache_hides_module(self):
        out = waybar_error({}, ValueError('no config'))
        self.assertEqual(out['text'], '')
        self.assertIn('--pair', out['tooltip'])

    def test_waybar_tooltip_shows_only_host_and_port(self):
        out = server_status.waybar(STATUS, {'host': '192.168.1.50', 'user': 'admin', 'port': 2222})
        self.assertEqual(out['tooltip'], '192.168.1.50:2222')
        out_ipv6 = server_status.waybar(STATUS, {'host': '2001:db8::1', 'port': 22})
        self.assertEqual(out_ipv6['tooltip'], '[2001:db8::1]:22')
        out_embedded = server_status.waybar(STATUS, {'host': 'me@srv.local', 'port': 22})
        self.assertEqual(out_embedded['tooltip'], 'srv.local:22')


if __name__ == '__main__':
    unittest.main()