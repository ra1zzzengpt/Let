import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/waybar'))
import server_status


class SSHLaunchTests(unittest.TestCase):
    def test_user_host_and_port(self):
        self.assertEqual(
            server_status.ssh_command({'host': 'me@server', 'port': 2222}),
            ['wezterm', 'start', '--', 'ssh', '-p', '2222', '--', 'me@server'],
        )

    def test_configured_user_builds_destination(self):
        self.assertEqual(
            server_status.ssh_command({'host': '192.168.1.10', 'user': 'deploy', 'port': 2222}),
            ['wezterm', 'start', '--', 'ssh', '-p', '2222', '--', 'deploy@192.168.1.10'],
        )
        self.assertEqual(
            server_status.ssh_command({'host': 'old@192.168.1.10', 'user': 'deploy', 'port': 22}),
            ['wezterm', 'start', '--', 'ssh', '-p', '22', '--', 'deploy@192.168.1.10'],
        )

    def test_invalid_destinations(self):
        for host in ['', '-oProxyCommand=bad', 'host;bad', 'host\nother', 'https://example.com']:
            with self.subTest(host=host), self.assertRaises(ValueError):
                server_status.ssh_command({'host': host})

    def test_invalid_users(self):
        for user in ['-oProxyCommand=bad', 'user name', 'a@b', 'user;id', 'bad\nuser']:
            with self.subTest(user=user), self.assertRaises(ValueError):
                server_status.ssh_command({'host': '192.168.1.10', 'user': user})
        with self.assertRaises(ValueError):
            server_status.ssh_command({'host': 'old@', 'user': 'deploy'})

    def test_ipv6_and_alias(self):
        for host in ['my-server', '2001:db8::1']:
            self.assertEqual(server_status.ssh_command({'host': host})[-1], host)
        self.assertEqual(
            server_status.ssh_command({'host': '2001:db8::1', 'user': 'root'})[-1],
            'root@2001:db8::1',
        )
