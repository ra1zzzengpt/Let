#!/usr/bin/env python3
"""Fetch Let server-agent status and render the Waybar SSH/server module.

Run without arguments for Waybar JSON, ``--pretty`` for a terminal summary or
``--raw`` for the agent response. The script makes one bounded HTTP request per
Waybar interval; it never logs in over SSH.
"""
from __future__ import annotations

import argparse
import getpass
import html
import json
import re
import os
import ssl
import subprocess
import sys
import time
from pathlib import Path
from urllib import error, request
from urllib.parse import urlsplit

try:
    from ssh_check import check as check_ssh
except ImportError:  # pragma: no cover - only when copied without ssh_check.py
    check_ssh = None

TIMEOUT = 3.0
USER_AGENT = "Let-Server-Status/1.0"
TOKEN_ENV = "HOMELET_AGENT_TOKEN"
DEFAULT_TOKEN_FILE = "agent.token"


def format_bytes(value, precision=1):
    try:
        value = float(value or 0)
    except (TypeError, ValueError):
        return "—"
    units = ("B", "KiB", "MiB", "GiB", "TiB", "PiB")
    if abs(value) < 1024:
        return f"{int(round(value))} B"
    for index in range(1, len(units)):
        value /= 1024
        if abs(value) < 1024 or index == len(units) - 1:
            return f"{value:.{precision}f} {units[index]}"
    return f"{value:.{precision}f} PiB"


def format_rate(value):
    return format_bytes(value) + "/s"


def short_bytes(value):
    try:
        value = float(value or 0)
    except (TypeError, ValueError):
        return "—"
    units = ("B", "K", "M", "G", "T", "P")
    for index, unit in enumerate(units):
        if abs(value) < 1024 or index == len(units) - 1:
            if unit in ("B", "K"):
                return f"{value:.0f}{unit}"
            return f"{value:.1f}{unit}"
        value /= 1024
    return "—"


def format_duration(seconds):
    try:
        seconds = int(max(0, float(seconds or 0)))
    except (TypeError, ValueError):
        return "—"
    days, seconds = divmod(seconds, 86400)
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    if days:
        return f"{days}d {hours}h"
    if hours:
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m"
    return f"{seconds}s"


def percent(value):
    try:
        return f"{float(value):.0f}%"
    except (TypeError, ValueError):
        return "—"


def default_config_path():
    return Path(__file__).with_name("ssh.json")


def cache_path():
    state = Path(os.getenv("XDG_STATE_HOME", Path.home() / ".local/state"))
    return state / "homelet/server-status.json"


def save_cache(status):
    path = cache_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(
        {"status": status, "cached": int(time.time())}, ensure_ascii=False, separators=(",", ":")
    )
    temp = path.with_suffix(".tmp")
    temp.write_text(data)
    os.replace(temp, path)


def load_cache():
    try:
        data = json.loads(cache_path().read_text())
    except (OSError, ValueError):
        return None, None
    status = data.get("status")
    if not isinstance(status, dict):
        return None, None
    return status, data.get("cached")


def _read_token(path):
    path = Path(path)
    try:
        value = path.read_text(encoding="utf-8").strip()
    except OSError as failure:
        raise ValueError(f"cannot read token file {path}: {failure.strerror or failure}") from None
    if not value:
        raise ValueError(f"token file {path} is empty")
    return value


def resolve_token(config, base_dir=None):
    """Return the bearer token from inline text, a file, a command or the environment.

    The order is deliberate: an explicit value in the config wins, then a token
    file, then a helper command (``pass``, ``secret-tool``, ``ssh ... cat``), then
    the ``HOMELET_AGENT_TOKEN`` environment variable.
    """
    token = str(config.get("token") or "").strip()
    if token:
        return token
    base = Path(base_dir or config.get("_dir") or ".").expanduser()
    token_file = str(config.get("token_file") or "").strip()
    if token_file:
        path = Path(token_file).expanduser()
        if not path.is_absolute():
            path = base / path
        return _read_token(path)
    command = str(config.get("token_command") or "").strip()
    if command:
        try:
            timeout = min(10.0, float(config.get("timeout", TIMEOUT)) + 2)
            result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=timeout)
        except (OSError, subprocess.SubprocessError) as failure:
            raise ValueError(f"token_command failed: {failure}") from None
        value = (result.stdout or "").strip()
        if result.returncode != 0 or not value:
            raise ValueError("token_command returned no token")
        return value
    environment = os.environ.get(TOKEN_ENV, "").strip()
    if environment:
        return environment
    return ""


def load_config(path=None):
    path = Path(path or Path(__file__).with_name("ssh.json"))
    try:
        config = json.loads(path.read_text())
    except FileNotFoundError:
        raise ValueError(f"{path.name} not found") from None
    if not isinstance(config, dict):
        raise ValueError(f"{path.name} must contain a JSON object")
    config = dict(config)
    config["host"] = str(config.get("host", "")).strip()
    config["user"] = str(config.get("user", "")).strip()
    if config.get("port") is not None:
        try:
            config["port"] = int(config["port"])
        except (TypeError, ValueError):
            raise ValueError("Invalid SSH port") from None
        if not 1 <= config["port"] <= 65535:
            raise ValueError("Invalid SSH port")
    else:
        config["port"] = 22
    config["agent_url"] = str(config.get("agent_url", "")).strip()
    config["token"] = str(config.get("token", "")).strip()
    config["token_file"] = str(config.get("token_file", "")).strip()
    config["token_command"] = str(config.get("token_command", "")).strip()
    config["verify_tls"] = bool(config.get("verify_tls", True))
    config["fallback"] = bool(config.get("fallback", True))
    try:
        config["timeout"] = float(config.get("timeout", TIMEOUT))
    except (TypeError, ValueError):
        raise ValueError("Invalid timeout") from None
    if not 0.5 <= config["timeout"] <= 30:
        raise ValueError("Timeout must be between 0.5 and 30 seconds")
    config["_dir"] = str(path.resolve().parent)
    config["token"] = resolve_token(config)
    return config


def endpoint_url(config):
    raw = str(config.get("agent_url", "")).strip()
    if not raw:
        return None
    parsed = urlsplit(raw)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("agent_url must be an http:// or https:// URL")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("agent_url must not contain credentials, a query or a fragment")
    base = raw.rstrip("/")
    if base.endswith("/api/v1/status"):
        return base
    return base + "/api/v1/status"


def fetch(config):
    url = endpoint_url(config)
    if not url:
        raise ValueError("agent_url is not configured")
    headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    if config.get("token"):
        headers["Authorization"] = "Bearer " + config["token"]
    req = request.Request(url, headers=headers)
    context = ssl.create_default_context()
    if not config.get("verify_tls", True):
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    try:
        with request.urlopen(req, timeout=config.get("timeout", TIMEOUT), context=context) as response:
            body = response.read(2 * 1024 * 1024 + 1)
    except error.HTTPError as failure:
        try:
            payload = json.loads(failure.read(4096))
            message = payload.get("error") or f"HTTP {failure.code}"
        except (OSError, ValueError, AttributeError):
            message = f"HTTP {failure.code}"
        finally:
            failure.close()
        if failure.code == 401:
            message = "agent token rejected"
        raise OSError(message) from None
    except error.URLError as failure:
        raise OSError(str(failure.reason)) from None
    if len(body) > 2 * 1024 * 1024:
        raise ValueError("agent response is too large")
    try:
        status = json.loads(body)
    except ValueError:
        raise ValueError("agent returned invalid JSON") from None
    if not isinstance(status, dict) or not all(key in status for key in ("cpu", "memory", "host")):
        raise ValueError("agent returned an unexpected response")
    return status


def _write_private(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)


def pair_config(url, path=None, token=None, check=True):
    """Write ssh.json and agent.token without asking the user to edit JSON.

    ``token=None`` keeps the token already configured; an empty string switches
    the config to anonymous access.
    """
    raw = str(url or "").strip()
    if "://" not in raw:
        raw = "http://" + raw
    parsed = urlsplit(raw)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Agent URL must be an http:// or https:// address")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Agent URL must not contain credentials, a query or a fragment")
    path = Path(path or default_config_path()).expanduser()
    existing = {}
    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as failure:
            raise ValueError(f"Cannot read {path.name}: {failure}") from None
        if not isinstance(existing, dict):
            raise ValueError(f"{path.name} must contain a JSON object")
    try:
        port = int(existing.get("port") or 22)
    except (TypeError, ValueError):
        port = 22
    if not 1 <= port <= 65535:
        raise ValueError("Invalid SSH port")
    config = {
        "host": str(existing.get("host") or parsed.hostname or "").strip(),
        "user": str(existing.get("user", "")).strip(),
        "port": port,
        "agent_url": raw.rstrip("/"),
        "verify_tls": bool(existing.get("verify_tls", True)),
        "fallback": bool(existing.get("fallback", True)),
        "timeout": float(existing.get("timeout", TIMEOUT)),
    }
    if token is None:
        token = resolve_token({**existing, "_dir": str(path.parent)})
    token = str(token or "").strip()
    if token:
        config["token"] = token
    config["_dir"] = str(path.parent)
    if check:
        fetch(config)
    written = {"host": config["host"]}
    if config["user"]:
        written["user"] = config["user"]
    for key in ("port", "agent_url", "verify_tls", "fallback", "timeout"):
        written[key] = config[key]
    if token:
        _write_private(path.parent / DEFAULT_TOKEN_FILE, token + "\n")
        written["token_file"] = DEFAULT_TOKEN_FILE
    _write_private(path, json.dumps(written, ensure_ascii=False, indent=2) + "\n")
    return written


def pair_command(args):
    path = Path(args.config or default_config_path()).expanduser()
    token = args.token
    if args.token_file:
        try:
            token = Path(args.token_file).expanduser().read_text(encoding="utf-8").strip()
        except OSError as failure:
            raise ValueError(f"cannot read {args.token_file}: {failure}") from None
    if token is None:
        hint = "Enter — сохранить текущий" if path.exists() else "Enter — без токена"
        entered = getpass.getpass(f"Токен агента ({hint}): ").strip()
        token = entered or None
    config = pair_config(args.pair, path, token, check=not args.no_check)
    print(f"Saved {path}")
    print(f"Agent: {config['agent_url']}")
    print("Token: " + ("agent.token" if config.get("token_file") else "not set"))
    if config.get("host"):
        print(f"SSH fallback: {config['host']}:{config['port']}")
    return 0


def fallback_ssh(config):
    if not config.get("fallback", True) or not config.get("host") or check_ssh is None:
        return None
    try:
        return check_ssh(config["host"], config.get("port", 22), timeout=min(2.0, config.get("timeout", TIMEOUT)))
    except (OSError, ValueError):
        return None


def _root_filesystem(status):
    for item in (status.get("disk") or {}).get("filesystems") or []:
        if item.get("mount") == "/":
            return item
    return None


def _state_class(status):
    values = []
    for section, key in (("cpu", "percent"), ("memory", "percent")):
        try:
            values.append(float((status.get(section) or {}).get(key)))
        except (TypeError, ValueError):
            pass
    disk = _root_filesystem(status)
    if disk:
        try:
            values.append(float(disk.get("percent")))
        except (TypeError, ValueError):
            pass
    if any(value >= 90 for value in values):
        return "critical"
    if any(value >= 75 for value in values):
        return "warn"
    return "ok"


def waybar_text(status, config):
    cpu = status.get("cpu") or {}
    memory = status.get("memory") or {}
    docker = status.get("docker") or {}
    parts = []
    if cpu.get("percent") is not None:
        parts.append(f" {percent(cpu.get('percent'))}")
    if memory.get("percent") is not None:
        parts.append(f"󰍛 {percent(memory.get('percent'))}")
    if docker.get("available"):
        parts.append(f"󰡨 {int(docker.get('running') or 0)}")
    else:
        disk = _root_filesystem(status)
        if disk:
            parts.append(f"󰋊 {percent(disk.get('percent'))}")
    return "  ".join(parts) or "SSH"


def render_text(status, config, footer=True):
    host = status.get("host") or {}
    cpu = status.get("cpu") or {}
    memory = status.get("memory") or {}
    docker = status.get("docker") or {}
    network = status.get("network") or {}
    lines = [host.get("hostname") or config.get("host") or "server"]
    meta = []
    if host.get("os"):
        meta.append(host["os"])
    if host.get("kernel"):
        meta.append("kernel " + host["kernel"])
    if host.get("arch"):
        meta.append(host["arch"])
    if meta:
        lines.append(" · ".join(meta))

    bits = []
    if cpu.get("percent") is not None:
        bits.append("CPU " + percent(cpu.get("percent")))
    if cpu.get("cores"):
        bits.append(f"{cpu['cores']} cores")
    load = host.get("load") or []
    if len(load) >= 3:
        bits.append("load " + " ".join(f"{float(value):.2f}" for value in load[:3]))
    if cpu.get("temperature_c") is not None:
        bits.append(f"{float(cpu['temperature_c']):.0f} °C")
    if bits:
        lines.append(" · ".join(bits))

    if memory.get("total"):
        lines.append(
            f"RAM {format_bytes(memory.get('used'))} / {format_bytes(memory.get('total'))} "
            f"({percent(memory.get('percent'))})"
        )
    swap = memory.get("swap") or {}
    if swap.get("total"):
        lines.append(f"Swap {format_bytes(swap.get('used'))} / {format_bytes(swap.get('total'))} ({percent(swap.get('percent'))})")

    for disk in ((status.get("disk") or {}).get("filesystems") or [])[:4]:
        lines.append(
            f"Disk {disk.get('mount')} {percent(disk.get('percent'))} · "
            f"{format_bytes(disk.get('used'))} / {format_bytes(disk.get('total'))}"
        )

    interfaces = network.get("interfaces") or []
    if interfaces:
        total = (f"Net ↓ {format_rate(network.get('rx_bytes_per_second'))} "
                 f"↑ {format_rate(network.get('tx_bytes_per_second'))}")
        if len(interfaces) == 1 and interfaces[0].get("name"):
            total += " · " + str(interfaces[0]["name"])
        lines.append(total)

    if docker.get("available"):
        lines.append(
            f"Docker {int(docker.get('running') or 0)} running · "
            f"{int(docker.get('paused') or 0)} paused · {int(docker.get('stopped') or 0)} stopped"
        )
        containers = docker.get("containers") or []
        for container in containers[:6]:
            state = str(container.get("status") or container.get("state") or "")
            if container.get("health") and f"({container['health']})" not in state:
                state += f" ({container['health']})"
            lines.append(f"  {container.get('name')} · {container.get('image')} · {state}")
        if len(containers) > 6:
            lines.append(f"  +{len(containers) - 6} more")
    elif docker.get("error"):
        lines.append("Docker unavailable: " + str(docker["error"]))

    if host.get("uptime_seconds"):
        processes = host.get("processes") or {}
        line = "Uptime " + format_duration(host.get("uptime_seconds"))
        if processes.get("total"):
            line += f" · {processes.get('running', 0)}/{processes.get('total')} processes"
        lines.append(line)
    if footer:
        lines.append("Click for details")
    return "\n".join(lines)


def waybar_tooltip(config, status=None):
    """Return a concise host:port label for Waybar hover tooltips."""
    host = str(config.get("host") or "").strip()
    if "@" in host:
        host = host.rsplit("@", 1)[1].strip()
    if not host:
        agent_url = str(config.get("agent_url") or "").strip()
        if agent_url:
            try:
                host = urlsplit(agent_url).hostname or ""
            except ValueError:
                host = ""
    if not host and isinstance(status, dict):
        host = str((status.get("host") or {}).get("hostname") or "").strip()
    if not host:
        return "server"
    try:
        port = int(config.get("port") or 22)
    except (TypeError, ValueError):
        port = 22
    if ":" in host and not host.startswith("["):
        return f"[{host}]:{port}"
    return f"{host}:{port}"


def waybar(status, config):
    return {
        "text": waybar_text(status, config),
        "tooltip": html.escape(waybar_tooltip(config, status)),
        "class": _state_class(status),
    }


def waybar_error(config, message, fallback=None, cached=None, cached_at=None):
    endpoint = waybar_tooltip(config, cached)
    if "not configured" in str(message):
        hint = "Run `server_status.py --pair http://server:8787`; see apps/server/agent."
    elif "token" in str(message).lower():
        hint = "Token rejected: re-run --pair or update agent.token."
    else:
        hint = "Check the agent container, firewall and token; re-run --pair."
    if cached is not None:
        # Keep showing the last good numbers instead of switching to a plain
        # "SSH ok" label; the widget just dims until the agent answers again.
        when = time.strftime("%H:%M", time.localtime(cached_at)) if cached_at else "?"
        lines = [endpoint, f"Last update {when} · data may be stale", str(message)]
        if fallback:
            lines.append(fallback)
        return {
            "text": waybar_text(cached, config),
            "tooltip": html.escape("\n".join(lines)),
            "class": "offline",
        }
    # No data yet: hide the module instead of showing text like "SSH ok".
    lines = [endpoint, str(message), hint]
    if fallback:
        lines.append(fallback)
    return {"text": "", "tooltip": html.escape("\n".join(lines)), "class": "offline"}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Show Let server-agent metrics in Waybar")
    parser.add_argument("--config", type=Path, help="Path to ssh.json")
    parser.add_argument("--pretty", action="store_true", help="Print a terminal summary")
    parser.add_argument("--raw", action="store_true", help="Print the raw agent JSON")
    parser.add_argument("--pair", metavar="URL", help="Write ssh.json and agent.token for an agent URL")
    parser.add_argument("--token", help="Token for --pair (otherwise prompt)")
    parser.add_argument("--token-file", type=Path, help="Read the --pair token from a file")
    parser.add_argument("--no-check", action="store_true", help="Do not verify the agent during --pair")
    parser.add_argument("--check", action="store_true", help="Validate the config and agent connection")
    args = parser.parse_args(argv)

    if args.pair:
        try:
            return pair_command(args)
        except (OSError, ValueError) as failure:
            print(f"Pair failed: {failure}", file=sys.stderr)
            return 1

    if args.check:
        try:
            config = load_config(args.config)
            status = fetch(config)
        except (OSError, ValueError) as failure:
            print(f"Check failed: {failure}", file=sys.stderr)
            return 1
        host = status.get("host") or {}
        version = (status.get("agent") or {}).get("version", "?")
        print(f"OK: {host.get('hostname') or config.get('host') or 'server'} · agent {version}")
        return 0

    try:
        config = load_config(args.config)
    except (OSError, ValueError) as failure:
        if args.pretty or args.raw:
            print(f"Server status: {failure}", file=sys.stderr)
            return 1
        print(json.dumps(waybar_error({}, failure), ensure_ascii=False))
        return 0

    try:
        status = fetch(config)
    except (OSError, ValueError) as failure:
        if args.pretty or args.raw:
            print(f"Server status: {failure}", file=sys.stderr)
            print(fallback_ssh(config) or "", file=sys.stderr)
            return 1
        cached, cached_at = load_cache()
        print(json.dumps(waybar_error(config, failure, fallback_ssh(config), cached, cached_at),
                         ensure_ascii=False))
        return 0

    if args.raw:
        print(json.dumps(status, ensure_ascii=False, indent=2))
    elif args.pretty:
        print(render_text(status, config, footer=False))
    else:
        save_cache(status)
        print(json.dumps(waybar(status, config), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())


SSH_USER_RE = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.-]*')
SSH_HOST_RE = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.:%-]*')
SSH_TARGET_RE = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.:@%-]*')


def ssh_command(config):
    """Build WezTerm argv without interpreting server configuration as shell code."""
    host = str(config.get('host', '')).strip()
    user = str(config.get('user', '')).strip()
    if user:
        if not SSH_USER_RE.fullmatch(user):
            raise ValueError('Set a valid SSH user in Settings → Server')
        if '@' in host:
            host = host.rsplit('@', 1)[1].strip()
        if not SSH_HOST_RE.fullmatch(host):
            raise ValueError('Set a valid SSH host in Settings → Server')
        target = f'{user}@{host}'
    else:
        if not SSH_TARGET_RE.fullmatch(host):
            raise ValueError('Set a valid SSH host or user@host in Settings → Server')
        target = host
    port = int(config.get('port') or 22)
    if not 1 <= port <= 65535:
        raise ValueError('Invalid SSH port')
    return ['wezterm', 'start', '--', 'ssh', '-p', str(port), '--', target]
