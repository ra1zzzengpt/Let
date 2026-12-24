"""Standard-library tests for the server agent and its Waybar client."""
import importlib.util
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path
import socketserver
import stat
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[4]
WAYBAR = ROOT / "dots/hyprland/config/waybar"
sys.path.insert(0, str(WAYBAR))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


agent = load("homelet_agent", ROOT / "apps/server/agent/agent.py")
client = load("homelet_server_status", WAYBAR / "server_status.py")

SAMPLE_STATUS = {
    "agent": {"version": "1.0.0", "sample_interval": 3, "generated_at": "2026-12-04T12:00:00Z"},
    "host": {
        "hostname": "srv", "os": "Arch Linux", "kernel": "6.8.0", "arch": "x86_64",
        "uptime_seconds": 93784, "load": [0.42, 0.51, 0.63],
        "processes": {"running": 3, "total": 412},
    },
    "cpu": {"model": "Example CPU", "cores": 4, "percent": 12.3, "per_core": [1, 2, 3, 4], "temperature_c": 48},
    "memory": {
        "total": 16 * 1024 ** 3, "used": 5 * 1024 ** 3, "available": 11 * 1024 ** 3,
        "percent": 31.3,
        "swap": {"total": 2 * 1024 ** 3, "used": 0, "free": 2 * 1024 ** 3, "percent": 0},
    },
    "disk": {"filesystems": [
        {"mount": "/", "fstype": "ext4", "device": "/dev/sda1",
         "total": 100 * 1024 ** 3, "used": 42 * 1024 ** 3, "percent": 42.0},
    ]},
    "network": {
        "interfaces": [{"name": "eth0", "rx_bytes": 1000, "tx_bytes": 2000,
                        "rx_bytes_per_second": 1024, "tx_bytes_per_second": 512}],
        "rx_bytes_per_second": 1024, "tx_bytes_per_second": 512,
    },
    "docker": {
        "available": True, "running": 2, "paused": 0, "stopped": 1, "total": 3,
        "containers": [
            {"name": "web", "image": "nginx:alpine", "state": "running",
             "status": "Up 3 days (healthy)", "health": "healthy"},
            {"name": "db", "image": "postgres:16", "state": "running", "status": "Up 3 days"},
            {"name": "old", "image": "redis:7", "state": "exited", "status": "Exited (0) 2 days ago"},
        ],
    },
}


class AgentTest(unittest.TestCase):
    def test_meminfo(self):
        memory = agent.parse_meminfo(
            "MemTotal: 1000 kB\nMemFree: 100 kB\nMemAvailable: 400 kB\n"
            "Buffers: 50 kB\nCached: 200 kB\nSwapTotal: 500 kB\nSwapFree: 300 kB\n"
        )
        self.assertEqual(memory["total"], 1024000)
        self.assertEqual(memory["used"], 614400)
        self.assertEqual(memory["percent"], 60.0)
        self.assertEqual(memory["swap"]["used"], 204800)
        self.assertEqual(memory["swap"]["percent"], 40.0)

    def test_cpu_usage(self):
        self.assertEqual(agent.cpu_percent([100, 0, 0, 900, 0, 0, 0, 0],
                                           [120, 0, 0, 980, 0, 0, 0, 0]), 20.0)
        self.assertEqual(agent.cpu_percent([1, 0, 0, 1, 0, 0, 0, 0],
                                           [2, 0, 0, 1, 0, 0, 0, 0]), 100.0)
        self.assertEqual(agent.cpu_percent([1, 0, 0, 1, 0, 0, 0, 0],
                                           [2, 0, 0, 2, 0, 0, 0, 0]), 50.0)
        self.assertEqual(agent.cpu_percent(None, [2, 0, 0, 2, 0, 0, 0, 0]), 0.0)

    def test_mount_filtering(self):
        mounts = agent.parse_mounts(
            "/dev/sda1 / ext4 rw 0 0\n"
            "tmpfs /run tmpfs rw 0 0\n"
            "/dev/sda2 /home ext4 rw 0 0\n"
            "overlay /var/lib/docker/overlay2/x overlay rw 0 0\n"
            "/dev/sda2 /home ext4 rw 0 0\n"
        )
        self.assertEqual([item["mount"] for item in mounts], ["/", "/home"])

    def test_net_parsing(self):
        result = agent.parse_net_dev(
            "Inter-|   Receive                                                |  Transmit\n"
            " face |bytes    packets errs drop fifo frame compressed multicast|bytes    packets errs drop fifo colls carrier compressed\n"
            "  eth0: 100 2 0 0 0 0 0 0 200 2 0 0 0 0 0 0\n"
            "    lo: 5 1 0 0 0 0 0 0 6 1 0 0 0 0 0 0\n"
        )
        self.assertEqual(result["eth0"], (100, 200))
        self.assertEqual(result["lo"], (5, 6))

    def test_temperatures(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            zone = root / "class/thermal/thermal_zone0"
            zone.mkdir(parents=True)
            (zone / "temp").write_text("45000\n")
            (zone / "type").write_text("x86_pkg_temp\n")
            sensor = root / "class/hwmon/hwmon0"
            sensor.mkdir(parents=True)
            (sensor / "temp1_input").write_text("39000\n")
            (sensor / "temp1_label").write_text("CPU\n")
            values = agent.parse_temperatures(root)
        self.assertEqual(values[0], {"name": "x86_pkg_temp", "celsius": 45.0})
        self.assertIn({"name": "CPU", "celsius": 39.0}, values)

    def test_container_summary(self):
        containers = agent.container_summary([{
            "Names": ["/web"], "Image": "nginx:alpine", "State": "running",
            "Status": "Up 2 hours (healthy)", "Created": 1000,
            "Labels": {"com.docker.compose.project": "site", "com.docker.compose.service": "web"},
            "Ports": [{"PublicPort": 8080, "PrivatePort": 80, "Type": "tcp", "IP": "0.0.0.0"}],
        }], now=2000)
        self.assertEqual(containers[0]["name"], "web")
        self.assertEqual(containers[0]["health"], "healthy")
        self.assertEqual(containers[0]["project"], "site")
        self.assertEqual(containers[0]["ports"], ["0.0.0.0:8080->80/tcp"])
        self.assertEqual(containers[0]["uptime_seconds"], 1000)

    def test_docker_socket(self):
        class UnixHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/info":
                    payload = {"ServerVersion": "27.0.0", "OperatingSystem": "Linux"}
                else:
                    payload = [{
                        "Names": ["/api"], "Image": "app:latest", "State": "running",
                        "Status": "Up 3 hours", "Labels": {},
                    }]
                body = json.dumps(payload).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        with tempfile.TemporaryDirectory() as temp:
            socket_path = str(Path(temp) / "docker.sock")
            server = socketserver.ThreadingUnixStreamServer(socket_path, UnixHandler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                status = agent.docker_status(socket_path)
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)
        self.assertTrue(status["available"])
        self.assertEqual(status["server_version"], "27.0.0")
        self.assertEqual(status["running"], 1)
        self.assertEqual(status["containers"][0]["name"], "api")

    def test_authorization(self):
        self.assertTrue(agent.authorized({}, ""))
        self.assertTrue(agent.authorized({"Authorization": "Bearer secret"}, "secret"))
        self.assertTrue(agent.authorized({"X-Agent-Token": "secret"}, "secret"))
        self.assertFalse(agent.authorized({}, "secret"))
        self.assertFalse(agent.authorized({"Authorization": "Bearer wrong"}, "secret"))

    def test_token_file(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "token"
            path.write_text("from-file\n")
            self.assertEqual(agent.resolve_token({"AGENT_TOKEN_FILE": str(path),
                                                  "AGENT_TOKEN": "inline"}), "from-file")
            self.assertEqual(agent.resolve_token({"AGENT_TOKEN": " inline "}), "inline")
            self.assertEqual(agent.resolve_token({}), "")
            with self.assertRaises(ValueError):
                agent.resolve_token({"AGENT_TOKEN_FILE": str(Path(temp) / "missing")})


class ClientTest(unittest.TestCase):
    def test_endpoint(self):
        self.assertEqual(client.endpoint_url({"agent_url": "http://srv:8787"}),
                         "http://srv:8787/api/v1/status")
        self.assertEqual(client.endpoint_url({"agent_url": "http://srv:8787/"}),
                         "http://srv:8787/api/v1/status")
        self.assertEqual(client.endpoint_url({"agent_url": "https://srv/api/v1/status"}),
                         "https://srv/api/v1/status")
        with self.assertRaises(ValueError):
            client.endpoint_url({"agent_url": "ftp://srv"})
        with self.assertRaises(ValueError):
            client.endpoint_url({"agent_url": "http://user:pass@srv"})

    def test_formatting(self):
        self.assertEqual(client.format_bytes(1024 ** 3), "1.0 GiB")
        self.assertEqual(client.short_bytes(5 * 1024 ** 3), "5.0G")
        self.assertEqual(client.format_duration(93784), "1d 2h")
        self.assertEqual(client.format_duration(3700), "1h 1m")
        self.assertEqual(client.percent(42.4), "42%")

    def test_waybar_payload(self):
        result = client.waybar(SAMPLE_STATUS, {"host": "srv", "port": 2222})
        self.assertEqual(result["class"], "ok")
        self.assertIn("12%", result["text"])
        self.assertIn("31%", result["text"])
        self.assertIn("󰡨 2", result["text"])
        self.assertEqual(result["tooltip"], "srv:2222")
        pretty = client.render_text(SAMPLE_STATUS, {"host": "srv"})
        self.assertIn("Docker 2 running", pretty)
        self.assertNotIn("(healthy) (healthy)", pretty)

    def test_without_metrics_ssh_details_only_appear_in_tooltip(self):
        for reason, fallback in (("timed out", "Status: SSH responding"),
                                 ("agent_url is not configured", "Status: SSH responding"),
                                 ("timed out", "Status: unreachable")):
            with self.subTest(reason=reason, fallback=fallback):
                result = client.waybar_error({"host": "srv"}, reason, fallback)
                self.assertEqual(result["text"], "")
                self.assertEqual(result["class"], "offline")
                self.assertIn(fallback, result["tooltip"])
                self.assertIn(reason, result["tooltip"])

    def test_stale_metrics_remain_visible_after_failure(self):
        config = {"host": "srv"}
        result = client.waybar_error(config, "timed out", cached=SAMPLE_STATUS)
        self.assertEqual(result["text"], client.waybar(SAMPLE_STATUS, config)["text"])
        self.assertEqual(result["class"], "offline")
        self.assertIn("data may be stale", result["tooltip"])

    def test_warning_classes(self):
        status = json.loads(json.dumps(SAMPLE_STATUS))
        status["cpu"]["percent"] = 91
        self.assertEqual(client.waybar(status, {})["class"], "critical")
        status["cpu"]["percent"] = 80
        self.assertEqual(client.waybar(status, {})["class"], "warn")

    def test_config(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "ssh.json"
            path.write_text(json.dumps({
                "host": "srv", "port": 2222, "agent_url": "http://srv:8787",
                "token": "secret", "timeout": 2, "fallback": False,
            }))
            config = client.load_config(path)
        self.assertEqual(config["port"], 2222)
        self.assertEqual(config["token"], "secret")
        self.assertFalse(config["fallback"])

    def test_token_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            (base / "agent.token").write_text("from-file\n")
            path = base / "ssh.json"
            path.write_text(json.dumps({"host": "srv", "token_file": "agent.token"}))
            self.assertEqual(client.load_config(path)["token"], "from-file")
            path.write_text(json.dumps({"host": "srv",
                                        "token_command": "printf 'from-command\\n'"}))
            self.assertEqual(client.load_config(path)["token"], "from-command")
            path.write_text(json.dumps({"host": "srv"}))
            old = os.environ.get(client.TOKEN_ENV)
            os.environ[client.TOKEN_ENV] = "from-env"
            try:
                self.assertEqual(client.load_config(path)["token"], "from-env")
            finally:
                if old is None:
                    del os.environ[client.TOKEN_ENV]
                else:
                    os.environ[client.TOKEN_ENV] = old

    def test_pair_writes_private_files(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "ssh.json"
            written = client.pair_config("srv:8787", path, token="secret", check=False)
            self.assertEqual(written["agent_url"], "http://srv:8787")
            self.assertEqual(written["token_file"], "agent.token")
            self.assertNotIn("token", written)
            self.assertEqual(client.load_config(path)["token"], "secret")
            token = Path(temp) / "agent.token"
            self.assertEqual(token.read_text(), "secret\n")
            self.assertEqual(stat.S_IMODE(token.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            # Re-pairing without a token keeps the configured token and SSH user.
            existing = json.loads(path.read_text())
            existing["user"] = "deploy"
            path.write_text(json.dumps(existing))
            written = client.pair_config("http://srv:8788", path, token=None, check=False)
            self.assertEqual(written["agent_url"], "http://srv:8788")
            self.assertEqual(written["user"], "deploy")
            self.assertEqual(client.load_config(path)["token"], "secret")
            self.assertEqual(client.load_config(path)["user"], "deploy")

    def test_fetch_and_auth(self):
        received = {}

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                received["path"] = self.path
                received["auth"] = self.headers.get("Authorization")
                if self.headers.get("Authorization") != "Bearer secret":
                    body = b'{"error":"denied"}'
                    self.send_response(401)
                else:
                    body = json.dumps(SAMPLE_STATUS).encode()
                    self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = server.server_address[1]
            config = {"agent_url": f"http://127.0.0.1:{port}", "token": "secret",
                      "verify_tls": True, "timeout": 2}
            status = client.fetch(config)
            self.assertEqual(status["host"]["hostname"], "srv")
            self.assertEqual(received["path"], "/api/v1/status")
            self.assertEqual(received["auth"], "Bearer secret")
            with self.assertRaises(OSError):
                client.fetch({**config, "token": "wrong"})
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
