#!/usr/bin/env python3
"""Waybar GitHub button stream: icon + persistent public commit count with local cache."""
import html
import json
import os
from pathlib import Path
import re
import tempfile
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

CACHE_TTL = 900  # 15 minutes


def _cache_path(username):
    root = Path(os.getenv('XDG_CACHE_HOME', Path.home() / '.cache')) / 'homelet' / 'github-count'
    return root / (username.lower() + '.json')


def format_count(count):
    if count is None or count < 0:
        return ''
    if count >= 100_000:
        return f'{count / 1000:.0f}k'
    if count >= 10_000:
        return f'{count / 1000:.1f}k'
    return str(count)


def fetch_commit_count(username):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}', username):
        raise ValueError('Invalid GitHub username')
    query = urlencode({'q': 'author:' + username, 'per_page': 1})
    req = Request(
        'https://api.github.com/search/commits?' + query,
        headers={
            'Accept': 'application/vnd.github+json',
            'User-Agent': 'Let-desktop',
            'X-GitHub-Api-Version': '2022-11-28',
        },
    )
    with urlopen(req, timeout=8) as resp:
        data = json.load(resp)
    total = data.get('total_count')
    if not isinstance(total, int) or total < 0:
        raise ValueError('Missing total_count')
    return total


def load_count(username):
    path = _cache_path(username)
    saved = None
    try:
        cached = json.loads(path.read_text())
        if isinstance(cached.get('count'), int) and cached['count'] >= 0:
            saved = cached
            if 0 <= time.time() - float(cached.get('fetched', 0)) < CACHE_TTL:
                return cached['count'], False
    except (OSError, ValueError, TypeError, KeyError):
        pass
    try:
        count = fetch_commit_count(username)
    except (OSError, ValueError, TypeError, KeyError):
        if saved is not None:
            return saved['count'], True
        return None, True
    tmp = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.count-')
        with os.fdopen(fd, 'w') as fh:
            json.dump({'count': count, 'fetched': time.time()}, fh)
        os.replace(tmp, path)
    except OSError:
        pass
    finally:
        if tmp:
            Path(tmp).unlink(missing_ok=True)
    return count, False


def bar_payload(config_path=None):
    cfg_path = config_path or Path(__file__).with_name('github.json')
    try:
        username = str(json.loads(cfg_path.read_text()).get('username') or '').strip()
    except (OSError, ValueError, TypeError, AttributeError):
        username = ''
    if not username:
        return {
            'text': '',
            'tooltip': 'GitHub activity\nSet your username in Settings → GitHub',
            'class': 'idle',
        }
    count, stale = load_count(username)
    if count is None:
        return {
            'text': '',
            'tooltip': html.escape(f'@{username} · GitHub activity (offline)\nClick to open dashboard'),
            'class': 'offline',
        }
    short = format_count(count)
    note = ' (cached)' if stale else ''
    return {
        'text': f'  {short}',
        'tooltip': html.escape(f'@{username} · {count:,} public commits{note}\nClick to open GitHub dashboard'),
        'class': 'active',
    }


def main():
    print(json.dumps(bar_payload(), ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
