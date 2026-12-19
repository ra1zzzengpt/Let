#!/usr/bin/env python3
"""Package unsigned Firefox test extensions with a root manifest and fixed timestamps."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent


def build(name):
    root = ROOT / name
    src = root / 'src'
    manifest = json.loads((src / 'manifest.json').read_text())
    assert manifest['manifest_version'] == 3
    files = {path.relative_to(src).as_posix(): path.read_bytes() for path in src.rglob('*') if path.is_file()}
    references = list(manifest.get('icons', {}).values()) + list(manifest.get('chrome_url_overrides', {}).values())
    if 'action' in manifest:
        references.append(manifest['action']['default_popup'])
    for script in manifest.get('content_scripts', []):
        references += script.get('js', []) + script.get('css', [])
    assert all(path in files for path in references)
    out = root / 'dist' / f"let-{name}-{manifest['version']}.zip"
    out.parent.mkdir(exist_ok=True)
    with ZipFile(out, 'w') as archive:
        for path, content in sorted(files.items()):
            info = ZipInfo(path)
            info.external_attr = 0o100644 << 16
            archive.writestr(info, content, compress_type=ZIP_DEFLATED, compresslevel=9)
    print('Built', out.relative_to(ROOT))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('component', nargs='?', choices=sorted(f.parent.parent.name for f in ROOT.glob('*/src/manifest.json')))
    args = parser.parse_args()
    for folder in sorted(ROOT.glob('*/src/manifest.json')):
        if not args.component or folder.parent.parent.name == args.component:
            build(folder.parent.parent.name)
