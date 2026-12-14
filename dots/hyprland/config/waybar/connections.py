#!/usr/bin/env python3
"""On-demand Fuzzel menus for connections and session actions."""
import os
import re
import subprocess
import sys
import popup_position

ENV = dict(os.environ, LC_ALL="C.UTF-8", LANGUAGE="en")
MENU = ["fuzzel", "--dmenu", "--lines=8", "--minimal-lines",
        "--horizontal-pad=20", "--vertical-pad=16", "--no-sort"]


def run(args, text="", timeout=35):
    return subprocess.run(args, input=text, text=True, capture_output=True,
                          env=ENV, timeout=timeout)


def checked(args, **kwargs):
    result = run(args, **kwargs)
    if result.returncode:
        # Do not display command arguments or captured output: they can contain secrets.
        raise RuntimeError("Command failed. Check the adapter and connection.")
    return result.stdout


def notify(message):
    run(["notify-send", "Connections", message])


def label(value):
    return "".join(c if c.isprintable() else " " for c in value)


def choose(title, rows):
    result = run(MENU + ["--index", "--only-match", "--prompt", title + ": "],
                 text="\n".join(label(row) for row in rows) + "\n", timeout=None)
    if result.returncode:
        if result.stderr.strip():
            print(result.stderr.strip(), file=sys.stderr)
        return None
    try:
        index = int(result.stdout.strip())
        return index if 0 <= index < len(rows) else None
    except ValueError:
        return None


def fields(line):
    """Decode nmcli's escaped colons/backslashes without changing SSIDs."""
    result, value, escaped = [], "", False
    for char in line:
        if escaped:
            value += char
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == ":":
            result.append(value)
            value = ""
        else:
            value += char
    result.append(value)
    return result


def wifi():
    from pathlib import Path
    subprocess.run([sys.executable, str(Path(__file__).with_name('popups.py')), 'wifi'], check=False)


def bt_devices(property_name=None):
    command = ["bluetoothctl", "devices"]
    if property_name:
        command.append(property_name)
    result = {}
    for line in checked(command).splitlines():
        match = re.match(r"Device ([0-9A-Fa-f:]{17}) (.*)", line)
        if match:
            result[match[1]] = match[2]
    return result


def bluetooth():
    from pathlib import Path
    subprocess.run([sys.executable, str(Path(__file__).with_name('popups.py')), 'bluetooth'], check=False)


if __name__ == "__main__":
    MENU.extend(popup_position.fuzzel_args(popup_position.capture()))
    try:
        {"wifi": wifi, "bluetooth": bluetooth}[sys.argv[1]]()
    except (OSError, subprocess.TimeoutExpired, RuntimeError) as error:
        message = str(error) if isinstance(error, RuntimeError) else "Connection unavailable or request timed out."
        notify(message)
