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


def load(username, section='commits'):
    """Share a ten-minute cache between desktop, lock widgets and the popup."""
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}', username):
        raise ValueError('Invalid GitHub username')
    if section not in ('commits', 'repositories', 'pulls', 'issues'):
        raise ValueError('Unknown GitHub section')
    root = Path(os.getenv('XDG_CACHE_HOME', Path.home() / '.cache')) / 'homelet' / ('github-' + section)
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
        rows = fetch(username) if section == 'commits' else public_rows(username, section)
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


def public_rows(username, section):
    if section == 'repositories':
        path = f'users/{username}/repos?sort=pushed&per_page=15'
    else:
        kind = 'pr' if section == 'pulls' else 'issue'
        path = 'search/issues?' + urlencode({'q': f'author:{username} is:{kind} is:open',
                                              'sort':'updated', 'per_page':15})
    request = Request('https://api.github.com/' + path, headers={
        'Accept':'application/vnd.github+json', 'User-Agent':'Let-desktop'})
    with urlopen(request, timeout=8) as response:
        data = json.load(response)
    results = data if section == 'repositories' else data['items']
    rows = []
    for result in results:
        url = result['html_url']
        if not re.fullmatch(r'https://github\.com/[\w.-]+/[\w.-]+(?:/(?:pull|issues)/\d+)?', url):
            continue
        if section == 'repositories':
            title = result['full_name']
            repo = result.get('language') or 'Repository'
            badge = f"★ {result['stargazers_count']}"
        else:
            title = result['title']
            repo = '/'.join(url.split('/')[3:5])
            badge = '#' + str(result['number'])
        rows.append(dict(title=title, repo=repo, sha=badge, url=url, date=result['updated_at'][:10]))
    return rows
