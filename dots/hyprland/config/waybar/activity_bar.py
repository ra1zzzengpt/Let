#!/usr/bin/env python3
"""Waybar App Activity module: Digital Wellbeing hourglass icon + today's focus time."""
import datetime as dt
import html
import json
import sqlite3

import app_activity as activity

ICON = '󰔟'


def format_today(seconds):
    """Format today's active time compactly for Waybar (e.g. 0m, 42m, 3h, 3h 25m)."""
    total_minutes = int(max(0, float(seconds or 0)) // 60)
    if total_minutes < 60:
        return f'{total_minutes}m'
    hours, minutes = divmod(total_minutes, 60)
    return f'{hours}h {minutes:02d}m' if minutes else f'{hours}h'


def bar_payload(day=None):
    today = day or dt.date.today()
    try:
        data = activity.summary(today, 'day')
    except (OSError, sqlite3.Error, ValueError):
        return {
            'text': f'{ICON} 0m',
            'tooltip': 'App activity · unavailable',
            'class': 'paused',
        }

    total = float(data.get('total') or 0.0)
    enabled = bool(data.get('enabled', True))
    compact = format_today(total)
    lines = [f'Today · {activity.duration(total)}' + ('' if enabled else ' (paused)')]
    for name, secs in (data.get('apps') or [])[:3]:
        if secs >= 60:
            lines.append(f'{name} · {activity.duration(secs)}')
    lines.append('Click for details')
    return {
        'text': f'{ICON} {compact}',
        'tooltip': html.escape('\n'.join(lines)),
        'class': 'active' if enabled else 'paused',
    }


def main():
    print(json.dumps(bar_payload(), ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
