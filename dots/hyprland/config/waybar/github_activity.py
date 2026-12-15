"""Fetch public GitHub contribution levels, with a six-hour local cache."""
import datetime as dt
import json
import os
import re
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen


class Contributions(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        date, level = attrs.get("data-date"), attrs.get("data-level")
        if date and level and tag in ("td", "rect"):
            dt.date.fromisoformat(date)
            value = int(level)
            if 0 <= value <= 4:
                self.days[date] = value


def load(username):
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?", username):
        raise ValueError("Invalid GitHub username")
    cache = Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache"))) / "minimal-hyprland" / (username + ".json")
    saved = None
    try:
        saved = json.loads(cache.read_text())
        if not isinstance(saved.get('days'), dict) or not saved['days']:
            saved = None
        if saved and time.time() - saved['fetched'] < 21600:
            return saved, False
    except (OSError, ValueError, TypeError, KeyError):
        saved = None
    try:
        request = Request(f"https://github.com/users/{username}/contributions", headers={"User-Agent": "minimal-hyprland", "Accept": "text/html"})
        with urlopen(request, timeout=12) as response:
            page = response.read(2_000_000).decode("utf-8")
        parser = Contributions()
        parser.feed(page)
        if len(parser.days) < 300:
            raise ValueError("GitHub did not return a calendar: the profile is unavailable or the page format has changed")
        saved = {"days": parser.days, "fetched": time.time()}
        try:
            cache.parent.mkdir(parents=True, exist_ok=True)
            temporary = cache.with_suffix('.tmp')
            temporary.write_text(json.dumps(saved))
            temporary.replace(cache)
        except OSError:
            pass  # The graph can still be shown if the cache is not writable.
        return saved, False
    except (OSError, ValueError):
        if saved:
            return saved, True
        raise


def activity(days, today=None):
    today = today or dt.date.today()
    clean = {}
    for key, value in days.items():
        try: day = dt.date.fromisoformat(key)
        except (ValueError, TypeError): continue
        if day <= today and isinstance(value, int) and 0 <= value <= 4:
            clean[day.isoformat()] = value
    # GitHub counts all contributions, not just commits; levels are not counts.
    cursor = today if clean.get(today.isoformat(), 0) else today-dt.timedelta(days=1)
    streak = 0
    while clean.get(cursor.isoformat(), 0):
        streak += 1
        cursor -= dt.timedelta(days=1)
    recent = [clean.get((today-dt.timedelta(days=i)).isoformat()) for i in range(30)]
    best = run = 0
    for i in reversed(range(365)):
        run = run+1 if clean.get((today-dt.timedelta(days=i)).isoformat()) else 0
        best = max(best, run)
    return {'best':best, 'days':clean, 'streak':streak, 'active_days':sum(bool(v) for v in recent),
            'observed_days':sum(v is not None for v in recent)}
