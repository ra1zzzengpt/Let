"""Recent public authored commits, independent of contribution intensity."""
import json
import os
from pathlib import Path
import tempfile
import time
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def fetch(username):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}', username):
        raise ValueError('Invalid GitHub username')
    query = urlencode({'q': 'author:' + username, 'sort': 'committer-date', 'order': 'desc', 'per_page': 5})
    request = Request('https://api.github.com/search/commits?' + query,
                      headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'Let-desktop', 'X-GitHub-Api-Version': '2022-11-28'})
    with urlopen(request, timeout=8) as response:
        data = json.load(response)
    return normalize(data)


def normalize(data):
    rows = []
    for item in data.get('items', [])[:5]:
        url = str(item.get('html_url', ''))
        if not re.fullmatch(r'https://github\.com/[^/\s]+/[^/\s]+/commit/[0-9a-fA-F]+', url):
            continue
        commit = item.get('commit') or {}
        message = str(commit.get('message') or 'Untitled commit').splitlines()[0][:160]
        rows.append({'url': url, 'title': message, 'repo': str((item.get('repository') or {}).get('full_name', '')),
                     'sha': str(item.get('sha', ''))[:7], 'date': str((commit.get('committer') or {}).get('date', ''))[:10]})
    return rows


def load(username):
    """Share a ten-minute cache between desktop, lock widgets and the popup."""
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}', username):
        raise ValueError('Invalid GitHub username')
    root = Path(os.getenv('XDG_CACHE_HOME', Path.home() / '.cache')) / 'homelet/github-commits'
    path = root / (username.lower() + '.json')
    saved = None
    try:
        cached = json.loads(path.read_text())
        if isinstance(cached.get('rows'), list) and all(isinstance(row, dict) and all(key in row for key in ('title','repo','sha','date','url')) for row in cached['rows']):
            saved = cached
            if 0 <= time.time() - cached['fetched'] < 600:
                return cached['rows'], False
    except (OSError, ValueError, TypeError, KeyError):
        pass
    try:
        rows = fetch(username)
    except (OSError, ValueError, TypeError, KeyError):
        if saved is not None:
            return saved['rows'], True
        raise
    temporary = None
    try:
        root.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(dir=root, prefix='.commits-')
        with os.fdopen(fd, 'w') as stream:
            json.dump({'rows': rows, 'fetched': time.time()}, stream)
        os.replace(temporary, path)
    except OSError:
        pass
    finally:
        if temporary:
            Path(temporary).unlink(missing_ok=True)
    return rows, False


def add_commits(box, username):
    import threading
    from gi.repository import Gtk, GLib
    alive = [True]
    box.connect('destroy', lambda *_: alive.__setitem__(0, False))
    heading = Gtk.Label(label='Recent public commits', xalign=0)
    heading.get_style_context().add_class('section')
    box.pack_start(heading, False, False, 8)
    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    status = Gtk.Label(label='Loading commits…', xalign=0, wrap=True)
    status.get_style_context().add_class('muted')
    box.pack_start(content, False, False, 0)
    box.pack_start(status, False, False, 0)

    def render(rows, error):
        if not alive[0]:
            return False
        status.set_text(error or ('No public commits found' if not rows else 'Public commits indexed by GitHub'))
        for row in rows:
            link = Gtk.LinkButton(uri=row['url'])
            labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            title = Gtk.Label(label=row['title'], xalign=0, wrap=True)
            title.set_max_width_chars(55)
            detail = Gtk.Label(label=f"{row['repo']} · {row['sha']} · {row['date']}", xalign=0)
            detail.get_style_context().add_class('muted')
            labels.pack_start(title, False, False, 0)
            labels.pack_start(detail, False, False, 0)
            if link.get_child():
                link.remove(link.get_child())
            link.add(labels)
            content.pack_start(link, False, False, 0)
        content.show_all()
        return False

    def worker():
        try:
            rows, stale = load(username)
            GLib.idle_add(render, rows, 'Cached public commits · offline' if stale else None)
        except (OSError, ValueError, TypeError, KeyError):
            GLib.idle_add(render, [], 'Commits unavailable · check connection or GitHub rate limit')
    threading.Thread(target=worker, daemon=True).start()
