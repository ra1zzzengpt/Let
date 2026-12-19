#!/usr/bin/env python3
"""Waybar status/toggle for Mako's Do Not Disturb mode."""
import json
import os
import subprocess
import sys

MODE = "do-not-disturb"
FOCUS = "let-focus"


def mako(*args):
    return subprocess.run(["makoctl", *args], check=True, capture_output=True,
                          text=True, timeout=3).stdout


def refresh_bars():
    # Refresh every bar owned by this user after the toggle has completed.
    try:
        subprocess.run(["pkill", "-RTMIN+7", "-u", str(os.getuid()), "-x", "waybar"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
    except (OSError, subprocess.SubprocessError):
        pass  # The periodic status update is also available.


def main():
    if sys.argv[1:] not in ([], ["toggle"]):
        print("Usage: notifications.py [toggle]", file=sys.stderr)
        return 2
    toggle = bool(sys.argv[1:])
    failed = False
    try:
        if toggle:
            # Atomic toggle preserves any other active Mako modes.
            mako("mode", "-t", MODE)
        modes = mako("mode").splitlines()
        if os.environ.get('XDG_RUNTIME_DIR'):
            import focus
            modes = focus.reconcile(modes)
        paused = MODE in modes or FOCUS in modes
        detail = "Do Not Disturb on" if MODE in modes else "Do Not Disturb off"
        if FOCUS in modes:
            detail = "Focus active · " + detail
        status = {
            "text": "\uf1f6" if paused else "\uf0f3",
            "class": "dnd" if paused else "enabled",
            "tooltip": detail + "\nClick for Notification Center · Right-click to toggle Do Not Disturb",
        }
    except (OSError, subprocess.SubprocessError, ValueError, RuntimeError):
        failed = True
        status = {"text": "\uf0f3 ?", "class": "unavailable",
                  "tooltip": "Mako unavailable — check that the notification service is running"}
        if toggle:
            print("Could not toggle notifications: Mako is unavailable.", file=sys.stderr)
    if toggle:
        refresh_bars()
    print(json.dumps(status, ensure_ascii=False))
    # Status queries always return JSON, even when the session bus is unavailable.
    return 1 if toggle and failed else 0


if __name__ == "__main__":
    sys.exit(main())
