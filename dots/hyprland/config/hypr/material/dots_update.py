"""GitHub release checks and one-shot updates for the installed Let desktop."""
import fcntl
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import NamedTuple
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zipfile import ZipFile

# Pin Let's repository ID across renames, independent of the GitHub widget account.
API = 'https://api.github.com/repositories/1474897389'
RECEIPT = 'hypr/material/release.json'
TAG = re.compile(r'v?([0-9]{1,6}\.[0-9]{1,6}(?:\.[0-9]{1,6})?)')


class Release(NamedTuple):
    tag: str
    url: str


def version(tag):
    match = TAG.fullmatch(tag)
    if not match:
        raise ValueError('Expected a stable release tag such as 1.0 or v1.2.3.')
    parts = match[1].split('.')
    return tuple(map(int, parts)) + (0,) * (3 - len(parts))


def current(config):
    data = json.loads((config / RECEIPT).read_text())
    tag = data['tag']
    version(tag)
    return tag


def source_receipt(root, tag=None):
    """Record pristine source hashes, never the user's customized copies."""
    if not tag:
        tag = (root / 'VERSION').read_text().strip()
        if (root.parents[1] / '.git').exists() and shutil.which('git'):
            result = subprocess.run(['git', 'describe', '--tags', '--abbrev=0', '--match', '[0-9]*',
                                     '--match', 'v[0-9]*'], cwd=root, capture_output=True, text=True, timeout=5)
            found = result.stdout.strip()
            if TAG.fullmatch(found) and version(found) > version(tag):
                tag = found
    version(tag)
    files = json.loads((root / 'material-update.json').read_text())
    hashes = {name: hashlib.sha256((root / 'config' / name).read_bytes()).hexdigest() for name in files}
    patch = hashlib.sha256((root / 'tools/material-lock.patch').read_bytes()).hexdigest()
    return (json.dumps({'tag': tag, 'files': hashes, 'lock_patch': patch}, indent=2) + '\n').encode()


def fetch(url, limit, timeout):
    request = Request(url, headers={'User-Agent': 'Let-Settings'})
    with urlopen(request, timeout=timeout) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError('Release download exceeds the size limit.')
    return data


def latest():
    try:
        data = json.loads(fetch(f'{API}/releases/latest', 1024**2, 10))
    except HTTPError as error:
        if error.code == 404:
            return None
        raise
    if data.get('draft') or data.get('prerelease'):
        return None
    tag = data.get('tag_name', '')
    version(tag)
    url = data.get('html_url', '')
    return Release(tag, url if url.startswith('https://github.com/') else '')


def unpack(data, root):
    # Only materialize regular files below dots/hyprland, never archive links.
    remaining = 32 * 1024**2
    with ZipFile(io.BytesIO(data)) as archive:
        for entry in archive.infolist():
            parts = Path(entry.filename).parts
            if entry.is_dir() or parts[1:3] != ('dots', 'hyprland'):
                continue
            remaining -= entry.file_size
            if remaining < 0 or '..' in parts or parts[0] == '/':
                raise ValueError('Invalid desktop release archive.')
            path = root.joinpath(*parts[3:])
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as output:
                output.write(archive.read(entry))
    for name in ('apply-material.py', 'material-update.json', 'config/hypr/material/dots_update.py'):
        if not (root / name).is_file():
            raise ValueError('This release does not contain a Let desktop update.')


def install(tag, config, state, *, sddm=False):
    version(tag)
    state.mkdir(parents=True, mode=0o700, exist_ok=True)
    with (state / 'installer.lock').open('a') as lock, tempfile.TemporaryDirectory(prefix='let-release-') as tmp:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('Another Let installation is in progress.') from None
        release = latest()
        if not release or release.tag != tag or version(tag) <= version(current(config)):
            raise RuntimeError('The release changed. Check for updates again.')
        root = Path(tmp)
        unpack(fetch(f'{API}/zipball/refs/tags/{tag}', 64 * 1024**2, 30), root)
        # Use the migrations shipped with this exact tag, not a local checkout or master.
        result = subprocess.run([sys.executable, '-I', str(root / 'apply-material.py'), '--release', tag,
                                 '--config-dir', str(config), '--state-dir', str(state / 'material-backups'),
                                 *(['--sddm'] if sddm else [])],
                                capture_output=True, text=True, timeout=1300)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or 'Could not apply the desktop release.')
        if current(config) != tag:
            raise RuntimeError('The desktop release was not installed.')
