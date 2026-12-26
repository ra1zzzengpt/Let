#!/usr/bin/env python3
"""Validate publishable repository files without installing or opening applications."""
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'installers'))
from let import core


def public_files():
    result = subprocess.run(['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'],
                            cwd=ROOT, check=True, capture_output=True)
    return sorted({ROOT / name.decode() for name in result.stdout.split(b'\0')
                   if name and (ROOT / name.decode()).is_file()})


def check_file(path):
    suffix = path.suffix.lower()
    if suffix == '.py':
        ast.parse(path.read_text(), filename=str(path))
    elif suffix in ('.json', '.jsonc'):
        json.loads(path.read_text())
    elif suffix in ('.xml', '.icls'):
        ET.parse(path)
    elif suffix == '.sh':
        subprocess.run(['bash', '-n', str(path)], check=True)
    elif suffix == '.md':
        for target in re.findall(r'\[[^\]\n]*\]\(([^)\n]+)\)', path.read_text()):
            target = target.strip().strip('<>')
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            destination = path.parent / unquote(parsed.path)
            if not destination.exists():
                raise ValueError(f'Broken relative link: {target}')
    elif suffix in ('.zip', '.apk', '.tdesktop-theme'):
        with ZipFile(path) as archive:
            damaged = archive.testzip()
            if damaged:
                raise ValueError(f'Damaged archive entry: {damaged}')
    # A deleted tracked path is ignored during reorganization; new private files
    # must not appear in the publishable working-tree set.
    relative = path.relative_to(ROOT)
    if any(part in ('.local', '.toolchain', 'signing', '__pycache__') for part in relative.parts):
        raise ValueError('Local or generated file is tracked; remove it from the Git index.')
    if suffix in ('.p12', '.jks', '.keystore', '.pyc', '.idsig'):
        raise ValueError('Private key or intermediate file is tracked.')


def main():
    errors = []
    files = public_files()
    for path in files:
        try:
            check_file(path)
        except (OSError, ValueError, SyntaxError, BadZipFile, ET.ParseError, subprocess.SubprocessError) as error:
            errors.append(f'{path.relative_to(ROOT)}: {error}')
    try:
        artifacts = core.artifact_files(core.COMPONENTS)
        plan = json.loads((ROOT / 'installers/let/example-plan.json').read_text())
        core.validate_plan(plan)
        for app, brands in (('letwidgets', ('Let', 'LetWidgets', 'Homelet', 'DevWidgets')),
                            ('letisland', ('Let-Island',))):
            project = ROOT / 'apps/android' / app
            dist = project / 'dist'
            names = set()
            for line in (dist / 'SHA256SUMS').read_text().splitlines():
                expected, name = line.split()
                names.add(name)
                if hashlib.sha256((dist / name).read_bytes()).hexdigest() != expected:
                    raise ValueError(f'Checksum mismatch: {name}')
            version = ET.parse(project / 'app/src/main/AndroidManifest.xml').getroot().get(
                '{http://schemas.android.com/apk/res/android}versionName')
            if not any(f'{brand}-{version}{suffix}.apk' in names for brand in brands for suffix in ('', '-standalone')):
                raise ValueError(f'Current {app} APK is missing from SHA256SUMS')
    except (OSError, ValueError, ET.ParseError) as error:
        errors.append(str(error))
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        return 1
    print(f'Checked {len(files)} public files, {len(artifacts)} installer artifacts and APK checksums.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
