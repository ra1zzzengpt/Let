#!/usr/bin/env python3
"""Small read-only host metrics agent for the Let Waybar server widget.

The agent uses only the Python standard library. It reads host statistics from
/proc and /sys, and queries the Docker Engine API through the Docker socket.
It is meant to run in the container defined by this directory.
"""
from __future__ import annotations

import glob
import hmac
import http.client
import json
import os
from pathlib import Path
import platform
import re
import signal
import socket
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

VERSION = "1.0.0"
SCHEMA = 1

PROC_ROOT = Path(os.environ.get("AGENT_PROC_ROOT") or ("/host/proc" if Path("/host/proc/stat").is_file() else "/proc"))
SYS_ROOT = Path(os.environ.get("AGENT_SYS_ROOT") or ("/host/sys" if Path("/host/sys/class").is_dir() else "/sys"))
HOST_ROOT = Path(os.environ.get("AGENT_HOST_ROOT") or ("/host/root" if Path("/host/root/etc").is_dir() else "/"))
DOCKER_SOCKET = os.environ.get("AGENT_DOCKER_SOCKET", "/var/run/docker.sock")

PSEUDO_FILESYSTEMS = {
    "autofs", "binfmt_misc", "bpf", "cgroup", "cgroup2", "configfs", "debugfs",
    "devpts", "devtmpfs", "efivarfs", "fusectl", "hugetlbfs", "mqueue", "nsfs",
    "overlay", "proc", "pstore", "ramfs", "rpc_pipefs", "securityfs", "selinuxfs",
    "squashfs", "sysfs", "tmpfs", "tracefs",
}
REAL_FILESYSTEMS = {
    "btrfs", "exfat", "ext2", "ext3", "ext4", "f2fs", "jfs", "ntfs", "ntfs3",
    "reiserfs", "vfat", "xfs", "zfs",
}
SKIP_MOUNTPOINTS = {
    "/dev", "/proc", "/run", "/snap", "/sys",
    "/var/lib/containers", "/var/lib/docker", "/var/lib/kubelet",
}
CONTAINER_VIRTUAL_PREFIXES = ("veth", "docker", "br-", "virbr", "vnet", "tap")
MAX_DISKS = 12
MAX_CONTAINERS = 200


def read_text(path, default=""):
    try:
        return Path(path).read_text(errors="replace")
    except OSError:
        return default


def clamp_percent(value):
    return round(max(0.0, min(100.0, float(value))), 1)


def parse_meminfo(text):
    values = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, rest = line.split(":", 1)
        parts = rest.split()
        if not parts:
            continue
        try:
            amount = int(parts[0])
        except ValueError:
            continue
        if len(parts) > 1 and parts[1].lower() == "kb":
            amount *= 1024
        values[key] = amount
    total = values.get("MemTotal", 0)
    free = values.get("MemFree", 0)
    available = values.get("MemAvailable", free)
    buffers = values.get("Buffers", 0)
    cached = max(0, values.get("Cached", 0) + values.get("SReclaimable", 0) - values.get("Shmem", 0))
    used = max(0, total - available)
    swap_total = values.get("SwapTotal", 0)
    swap_free = values.get("SwapFree", 0)
    swap_used = max(0, swap_total - swap_free)
    return {
        "total": total,
        "used": used,
        "available": available,
        "free": free,
        "buffers": buffers,
        "cached": cached,
        "percent": clamp_percent(used / total * 100) if total else 0.0,
        "swap": {
            "total": swap_total,
            "used": swap_used,
            "free": swap_free,
            "percent": clamp_percent(swap_used / swap_total * 100) if swap_total else 0.0,
        },
    }


def parse_cpu_stat(text):
    result = {}
    for line in text.splitlines():
        parts = line.split()
        if not parts or (parts[0] != "cpu" and not re.fullmatch(r"cpu\d+", parts[0])):
            continue
        try:
            ticks = [int(value) for value in parts[1:9]]
        except ValueError:
            continue
        if len(ticks) < 8:
            ticks += [0] * (8 - len(ticks))
        result[parts[0]] = ticks
    return result


def cpu_percent(previous, current):
    if not previous or not current:
        return 0.0
    previous_total = sum(previous[:8])
    current_total = sum(current[:8])
    previous_idle = previous[3] + previous[4]
    current_idle = current[3] + current[4]
    total_delta = current_total - previous_total
    idle_delta = current_idle - previous_idle
    if total_delta <= 0:
        return 0.0
    return clamp_percent((total_delta - idle_delta) / total_delta * 100)


def parse_loadavg(text):
    parts = text.split()
    try:
        load = [round(float(value), 2) for value in parts[:3]]
    except (ValueError, IndexError):
        load = [0.0, 0.0, 0.0]
    processes = {"running": 0, "total": 0}
    if len(parts) > 3 and "/" in parts[3]:
        try:
            running, total = parts[3].split("/", 1)
            processes = {"running": int(running), "total": int(total)}
        except ValueError:
            pass
    return load, processes


def parse_mounts(text):
    mounts = []
    seen = set()
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        device = parts[0].replace("\\040", " ")
        mount = parts[1].replace("\\040", " ")
        fstype = parts[2]
        if mount in seen:
            continue
        if any(mount == skip or mount.startswith(skip + "/") for skip in SKIP_MOUNTPOINTS):
            continue
        if fstype in PSEUDO_FILESYSTEMS and mount != "/":
            continue
        if not (fstype in REAL_FILESYSTEMS or device.startswith("/dev/") or mount == "/"):
            continue
        seen.add(mount)
        mounts.append({"device": device, "mount": mount, "fstype": fstype})
    return mounts


def parse_net_dev(text):
    result = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        name, values = line.split(":", 1)
        name = name.strip()
        parts = values.split()
        if not name or len(parts) < 9:
            continue
        try:
            result[name] = (int(parts[0]), int(parts[8]))
        except ValueError:
            continue
    return result


def parse_os_release(text):
    values = {}
    for line in text.splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values.get("PRETTY_NAME") or " ".join(
        part for part in (values.get("NAME"), values.get("VERSION")) if part
    ) or platform.system()


def parse_temperatures(sys_root=SYS_ROOT):
    sensors = []
    seen = set()

    def add(path, name):
        try:
            value = int(read_text(path).strip()) / 1000.0
        except ValueError:
            return
        if not -20 <= value <= 150:
            return
        key = (name, round(value, 1))
        if key in seen:
            return
        seen.add(key)
        sensors.append({"name": name, "celsius": round(value, 1)})

    for raw_path in sorted(glob.glob(str(sys_root / "class/thermal/thermal_zone*/temp"))):
        path = Path(raw_path)
        add(path, read_text(path.with_name("type")).strip() or path.parent.name)
    for raw_path in sorted(glob.glob(str(sys_root / "class/hwmon/hwmon*/temp*_input"))):
        path = Path(raw_path)
        label = path.with_name(path.name.replace("_input", "_label"))
        add(path, read_text(label).strip() or path.parent.name)
    sensors.sort(key=lambda item: item["celsius"], reverse=True)
    return sensors[:6]


def disk_usage(mounts, host_root=HOST_ROOT):
    filesystems = []
    for item in mounts:
        mount = item["mount"]
        path = host_root if mount == "/" else host_root / mount.lstrip("/")
        try:
            stats = os.statvfs(path)
        except OSError:
            continue
        total = stats.f_blocks * stats.f_frsize
        free = stats.f_bavail * stats.f_frsize
        used = max(0, (stats.f_blocks - stats.f_bfree) * stats.f_frsize)
        if total <= 0:
            continue
        filesystems.append({
            **item,
            "total": total,
            "used": used,
            "free": free,
            "percent": clamp_percent(used / (used + free) * 100) if used + free else 0.0,
        })
    filesystems.sort(key=lambda item: (item["mount"] != "/", item["mount"]))
    return filesystems[:MAX_DISKS]


class UnixHTTPConnection(http.client.HTTPConnection):
    def __init__(self, socket_path, timeout=3):
        super().__init__("localhost", timeout=timeout)
        self.socket_path = socket_path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.socket_path)


def docker_request(path, timeout=3, socket_path=DOCKER_SOCKET):
    connection = UnixHTTPConnection(socket_path, timeout=timeout)
    try:
        connection.request("GET", path, headers={"Host": "docker"})
        response = connection.getresponse()
        body = response.read(8 * 1024 * 1024)
        if response.status != 200:
            raise OSError(f"Docker API HTTP {response.status}")
        return json.loads(body)
    finally:
        connection.close()


def container_summary(items, now=None):
    now = now or time.time()
    containers = []
    for item in items or []:
        labels = item.get("Labels") or {}
        names = item.get("Names") or []
        name = (names[0] if names else item.get("Id", "")[:12]).lstrip("/")
        status = str(item.get("Status", ""))
        health_match = re.search(r"\((healthy|unhealthy|starting)\)", status)
        ports = []
        for port in item.get("Ports") or []:
            public, private = port.get("PublicPort"), port.get("PrivatePort")
            if public and private:
                ip = port.get("IP") or "0.0.0.0"
                ports.append(f"{ip}:{public}->{private}/{port.get('Type', 'tcp')}")
        created = item.get("Created")
        containers.append({
            "name": name,
            "image": str(item.get("Image", "")),
            "state": str(item.get("State", "unknown")),
            "status": status[:120],
            "health": health_match.group(1) if health_match else None,
            "project": labels.get("com.docker.compose.project"),
            "service": labels.get("com.docker.compose.service"),
            "ports": ports[:8],
            "created_at": datetime.fromtimestamp(created, timezone.utc).isoformat() if created else None,
            "uptime_seconds": max(0, int(now - created)) if created and item.get("State") == "running" else None,
        })
    containers.sort(key=lambda item: (item["state"] != "running", item["name"].lower()))
    return containers[:MAX_CONTAINERS]


def docker_status(socket_path=DOCKER_SOCKET):
    try:
        info = docker_request("/info", socket_path=socket_path)
        items = docker_request("/containers/json?all=1", socket_path=socket_path)
    except (OSError, ValueError, TypeError) as error:
        return {"available": False, "error": str(error)[:200]}
    try:
        containers = container_summary(items)
    except (OSError, ValueError, TypeError, AttributeError) as error:
        return {"available": False, "error": str(error)[:200]}
    states = [item["state"] for item in containers]
    return {
        "available": True,
        "server_version": info.get("ServerVersion"),
        "operating_system": info.get("OperatingSystem"),
        "running": states.count("running"),
        "paused": states.count("paused"),
        "stopped": sum(1 for state in states if state not in ("running", "paused")),
        "total": len(containers),
        "containers": containers,
    }


class Sampler:
    def __init__(self, interval=3.0):
        self.interval = max(1.0, min(60.0, float(interval)))
        self._lock = threading.Lock()
        self._snapshot = None
        self._stop = threading.Event()
        self._thread = None
        self._previous_cpu = None
        self._previous_net = None
        self._previous_net_time = None
        self._read_initial_cpu()

    def _read_initial_cpu(self):
        stat = read_text(PROC_ROOT / "stat")
        self._previous_cpu = parse_cpu_stat(stat)

    def start(self):
        # A short delta gives the first response a real CPU value instead of 0%.
        time.sleep(0.2)
        self._snapshot = self.sample()
        self._thread = threading.Thread(target=self._run, name="sampler", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _run(self):
        while not self._stop.wait(self.interval):
            try:
                snapshot = self.sample()
            except Exception as error:  # keep serving the last good snapshot
                print(f"sampler: {error}", file=sys.stderr, flush=True)
                continue
            with self._lock:
                self._snapshot = snapshot

    def snapshot(self):
        with self._lock:
            return self._snapshot

    def sample(self):
        started = time.monotonic()
        now = time.time()

        current_cpu = parse_cpu_stat(read_text(PROC_ROOT / "stat"))
        per_core = []
        for name in sorted((key for key in current_cpu if key != "cpu"), key=lambda key: int(key[3:])):
            per_core.append(cpu_percent(self._previous_cpu.get(name), current_cpu[name]))
        aggregate = cpu_percent(self._previous_cpu.get("cpu"), current_cpu.get("cpu")) if "cpu" in current_cpu else 0.0
        self._previous_cpu = current_cpu

        cpuinfo = read_text(PROC_ROOT / "cpuinfo")
        model = ""
        for line in cpuinfo.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                if key.strip() in ("model name", "Hardware", "Processor"):
                    model = value.strip()
                    break
        if not model:
            model = platform.processor() or "Unknown"
        load, processes = parse_loadavg(read_text(PROC_ROOT / "loadavg"))
        temperatures = parse_temperatures()

        network_now = parse_net_dev(read_text(PROC_ROOT / "1/net/dev") or read_text(PROC_ROOT / "net/dev"))
        elapsed = (started - self._previous_net_time) if self._previous_net_time else 0
        interfaces = []
        for name, (rx, tx) in sorted(network_now.items()):
            if name == "lo" or name.startswith(CONTAINER_VIRTUAL_PREFIXES):
                continue
            if not (SYS_ROOT / "class/net" / name).exists():
                continue
            previous = (self._previous_net or {}).get(name, (rx, tx))
            rx_rate = max(0, rx - previous[0]) / elapsed if elapsed > 0 else 0
            tx_rate = max(0, tx - previous[1]) / elapsed if elapsed > 0 else 0
            interfaces.append({
                "name": name,
                "rx_bytes": rx,
                "tx_bytes": tx,
                "rx_bytes_per_second": round(rx_rate, 1),
                "tx_bytes_per_second": round(tx_rate, 1),
            })
        self._previous_net = network_now
        self._previous_net_time = started
        interfaces.sort(key=lambda item: item["rx_bytes_per_second"] + item["tx_bytes_per_second"], reverse=True)

        uptime_text = read_text(PROC_ROOT / "uptime").split()
        try:
            uptime = int(float(uptime_text[0])) if uptime_text else 0
        except ValueError:
            uptime = 0
        hostname = read_text(HOST_ROOT / "etc/hostname").strip().splitlines()
        hostname = hostname[0] if hostname else platform.node()
        os_release_path = HOST_ROOT / "etc/os-release"
        if not os_release_path.is_file():
            os_release_path = HOST_ROOT / "usr/lib/os-release"
        os_name = parse_os_release(read_text(os_release_path))
        kernel = read_text(PROC_ROOT / "sys/kernel/osrelease").strip() or platform.release()

        snapshot = {
            "schema": SCHEMA,
            "agent": {
                "name": "homelet-agent",
                "version": VERSION,
                "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
                "sample_interval": self.interval,
                "collect_ms": round((time.monotonic() - started) * 1000, 1),
            },
            "host": {
                "hostname": hostname,
                "os": os_name,
                "kernel": kernel,
                "arch": platform.machine(),
                "uptime_seconds": uptime,
                "load": load,
                "processes": processes,
            },
            "cpu": {
                "model": model[:160],
                "cores": len(per_core),
                "percent": aggregate,
                "per_core": per_core,
                "temperature_c": temperatures[0]["celsius"] if temperatures else None,
                "temperatures": temperatures,
            },
            "memory": parse_meminfo(read_text(PROC_ROOT / "meminfo")),
            "disk": {"filesystems": disk_usage(parse_mounts(read_text(PROC_ROOT / "mounts")))},
            "network": {
                "interfaces": interfaces[:8],
                "rx_bytes_per_second": round(sum(item["rx_bytes_per_second"] for item in interfaces), 1),
                "tx_bytes_per_second": round(sum(item["tx_bytes_per_second"] for item in interfaces), 1),
            },
            "docker": docker_status(),
        }
        return snapshot


def authorized(headers, token):
    if not token:
        return True
    supplied = str(headers.get("X-Agent-Token", ""))
    authorization = str(headers.get("Authorization", ""))
    if authorization.lower().startswith("bearer "):
        supplied = authorization[7:].strip()
    return bool(supplied) and hmac.compare_digest(supplied.encode("utf-8"), token.encode("utf-8"))


class AgentHandler(BaseHTTPRequestHandler):
    server_version = "LetAgent/" + VERSION
    sys_version = ""

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/healthz":
            self.respond(200, {"status": "ok", "version": VERSION})
        elif path == "/":
            self.respond(200, {
                "name": "homelet-agent",
                "version": VERSION,
                "schema": SCHEMA,
                "endpoints": {"status": "/api/v1/status", "health": "/healthz"},
            })
        elif path == "/api/v1/status":
            if not authorized(self.headers, self.server.token):
                self.respond(401, {"error": "A valid agent token is required"}, {"WWW-Authenticate": 'Bearer realm="homelet-agent"'})
                return
            snapshot = self.server.sampler.snapshot()
            if snapshot is None:
                self.respond(503, {"error": "Metrics are not ready yet"})
                return
            self.respond(200, snapshot)
        else:
            self.respond(404, {"error": "Not found"})

    def do_POST(self):
        self.respond(405, {"error": "Method not allowed"})

    def do_HEAD(self):
        self.do_GET()

    def respond(self, code, payload, extra_headers=None):
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def log_message(self, fmt, *args):
        if self.path.startswith("/healthz"):
            return
        print(f"{self.address_string()} - {fmt % args}", file=sys.stderr, flush=True)


class AgentServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, sampler, token):
        super().__init__(address, AgentHandler)
        self.sampler = sampler
        self.token = token


def parse_port(value):
    try:
        port = int(value)
    except (TypeError, ValueError):
        raise ValueError("AGENT_PORT must be a number") from None
    if not 1 <= port <= 65535:
        raise ValueError("AGENT_PORT must be between 1 and 65535")
    return port


def resolve_token(environment=None):
    """Read the bearer token from AGENT_TOKEN or from AGENT_TOKEN_FILE.

    The file form works with Docker secrets and avoids putting the token into
    the environment. An explicitly set file wins over AGENT_TOKEN.
    """
    environment = os.environ if environment is None else environment
    token = str(environment.get("AGENT_TOKEN", "") or "").strip()
    token_file = str(environment.get("AGENT_TOKEN_FILE", "") or "").strip()
    if token_file:
        try:
            token = Path(token_file).read_text(encoding="utf-8").strip()
        except OSError as failure:
            raise ValueError(f"AGENT_TOKEN_FILE: {failure}") from None
        if not token:
            raise ValueError("AGENT_TOKEN_FILE is empty")
    return token


def main():
    try:
        token = resolve_token()
    except ValueError as failure:
        raise SystemExit(str(failure)) from None
    allow_anonymous = os.environ.get("AGENT_ALLOW_ANONYMOUS", "").lower() in ("1", "true", "yes")
    if token == "replace-with-a-long-random-token" and not allow_anonymous:
        raise SystemExit("AGENT_TOKEN is still the example value; set a real token "
                         "(for example: openssl rand -hex 32).")
    if not token and not allow_anonymous:
        raise SystemExit("AGENT_TOKEN is required. Set a long random token, "
                         "or AGENT_ALLOW_ANONYMOUS=1 for local use only.")
    bind = os.environ.get("AGENT_BIND", "0.0.0.0").strip() or "0.0.0.0"
    port = parse_port(os.environ.get("AGENT_PORT", "8787"))
    interval = float(os.environ.get("AGENT_INTERVAL", "3"))

    sampler = Sampler(interval)
    sampler.start()
    server = AgentServer((bind, port), sampler, token)
    stopping = threading.Event()

    def stop(signum, frame):
        if stopping.is_set():
            return
        stopping.set()
        sampler.stop()
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    print(f"homelet-agent {VERSION} listening on {bind}:{port} (auth {'on' if token else 'off'})", flush=True)
    try:
        server.serve_forever(poll_interval=0.5)
    finally:
        sampler.stop()
        server.server_close()


if __name__ == "__main__":
    main()
