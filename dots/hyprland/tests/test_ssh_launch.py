import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/waybar'))
import server_status


class SSHLaunchTests(unittest.TestCase):
    def test_user_host_and_port(self):
        self.assertEqual(server_status.ssh_command({'host': 'me@server', 'port': 2222}), ['kitty', '-e', 'ssh', '-p', '2222', '--', 'me@server'])

    def test_invalid_destinations(self):
        for host in ['', '-oProxyCommand=bad', 'host;bad', 'host\nother', 'https://example.com']:
            with self.subTest(host=host), self.assertRaises(ValueError):
                server_status.ssh_command({'host': host})

    def test_ipv6_and_alias(self):
        for host in ['my-server', '2001:db8::1']:
            self.assertEqual(server_status.ssh_command({'host': host})[-1], host)
