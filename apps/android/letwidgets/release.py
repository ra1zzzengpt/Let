#!/usr/bin/env python3
"""Tag-release helpers. Secrets are written only to runner temp files, never printed."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def metadata(tag, run_number):
    # All Git tags are supported, including names with slashes. Never put raw tag
    # text into shell source, a filesystem path or a multiline Actions output.
    name = re.sub(r'^v(?=\d)', '', tag)
    safe = re.sub(r'[^A-Za-z0-9._+\-]', '-', name).strip('.-') or 'release'
    if not safe[0].isalnum():
        safe = 'release-' + safe
    if safe != name or len(safe) > 80:
        safe = safe[:80] + '-' + hashlib.sha256(tag.encode()).hexdigest()[:10]
    code = 1000 + int(run_number)
    if not tag or not 1000 < code <= 2100000000:
        raise ValueError('Invalid tag or workflow run number')
    return safe, code


def prepare():
    version, code = metadata(os.environ['GITHUB_REF_NAME'], os.environ['GITHUB_RUN_NUMBER'])
    raw = os.environ.get('DEVWIDGETS_KEYSTORE_BASE64', '')
    password = os.environ.get('DEVWIDGETS_KEYSTORE_PASSWORD', '')
    if not raw or not password:
        raise ValueError('Set repository secrets DEVWIDGETS_KEYSTORE_BASE64 and DEVWIDGETS_KEYSTORE_PASSWORD using the existing standalone signing key.')
    try:
        key = base64.b64decode(''.join(raw.split()), validate=True)
    except ValueError:
        raise ValueError('DEVWIDGETS_KEYSTORE_BASE64 is not valid base64') from None
    if not key or '\n' in password.rstrip('\r\n') or '\r' in password.rstrip('\r\n'):
        raise ValueError('Signing material is empty or password contains multiple lines')
    folder = Path(os.environ['RUNNER_TEMP']) / 'devwidgets-signing'
    folder.mkdir(mode=0o700, exist_ok=True)
    folder.chmod(0o700)
    for name, value in (('release.p12', key), ('password.txt', password.rstrip('\r\n').encode())):
        path = folder / name
        with path.open('wb') as stream:
            os.chmod(path, 0o600)
            stream.write(value)
    with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
        output.write(f'version={version}\ncode={code}\n')
    print(f'Release version {version}, Android version code {code}. Signing material prepared.')


def run(args, **kwargs):
    return subprocess.run(args, check=True, text=True, **kwargs)


def release_assets(folder):
    checksums = folder / 'SHA256SUMS'
    assets = []
    for line in checksums.read_text().splitlines():
        digest, name = line.split()
        if not re.fullmatch(r'(?:Let|LetWidgets|Homelet|DevWidgets)-[A-Za-z0-9._+\-]+\.apk|(?:Let|LetWidgets|Homelet|DevWidgets)-source\.zip', name):
            raise ValueError('Unexpected release asset name')
        asset = folder / name
        if hashlib.sha256(asset.read_bytes()).hexdigest() != digest:
            raise ValueError('Release asset checksum mismatch: ' + name)
        assets.append(asset)
    if len(assets) != 2 or sum(p.suffix == '.apk' for p in assets) != 1 or sum(p.suffix == '.zip' for p in assets) != 1:
        raise ValueError('Expected exactly one newly built APK and one source archive')
    return assets + [checksums]


def publish():
    tag = os.environ['GITHUB_REF_NAME']
    repo = os.environ['GITHUB_REPOSITORY']
    folder = Path(os.environ['RUNNER_TEMP']) / 'devwidgets-release'
    assets = release_assets(folder)
    # A rerun may resume a partially uploaded draft, but never replaces a public release.
    existing = subprocess.run(['gh', 'release', 'view', '--repo', repo, '--json', 'isDraft', '--', tag], text=True, capture_output=True)
    if existing.returncode == 0 and not json.loads(existing.stdout)['isDraft']:
        print('Release already published; keeping its assets unchanged.')
        return
    if existing.returncode != 0:
        prior = subprocess.run(['git', 'describe', '--tags', '--abbrev=0', 'HEAD^'], text=True, capture_output=True)
        revision = prior.stdout.strip() + '..HEAD' if prior.returncode == 0 else 'HEAD'
        commits = run(['git', 'log', '--format=- %s (%h)', '--end-of-options', revision, '--'], capture_output=True).stdout
        notes = folder / 'release-notes.md'
        notes.write_text('## Commits\n\n' + (commits or 'No new commits since the preceding tag.\n'))
        run(['gh', 'release', 'create', '--repo', repo, '--verify-tag', '--draft',
             '--title', tag, '--generate-notes', '--notes-file', str(notes), '--', tag])
    run(['gh', 'release', 'upload', '--repo', repo, '--clobber', '--', tag, *map(str, assets)])
    # Publishing is the final step: failed builds/uploads leave no empty public release.
    run(['gh', 'release', 'edit', '--repo', repo, '--draft=false', '--', tag])


def cleanup():
    folder = Path(os.environ['RUNNER_TEMP']) / 'devwidgets-signing'
    for name in ('release.p12', 'password.txt'):
        (folder / name).unlink(missing_ok=True)
    if folder.exists():
        folder.rmdir()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'publish', 'cleanup'])
    args = parser.parse_args()
    try:
        {'prepare': prepare, 'publish': publish, 'cleanup': cleanup}[args.action]()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f'Release failed: {error}', file=sys.stderr)
        sys.exit(1)
