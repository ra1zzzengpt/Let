"""Validate palette references and package a standalone Spicetify theme."""
from configparser import ConfigParser
from pathlib import Path
import re
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

root = Path(__file__).resolve().parent
config = ConfigParser()
config.read(root / 'src/color.ini')
colors = config['Monochrome']
for value in colors.values():
    assert re.fullmatch(r'([\da-fA-F]{2})\1\1', value), value
css = (root / 'src/user.css').read_text()
assert css.count('{') == css.count('}') and '@import' not in css and 'url(' not in css
assert set(re.findall(r'var\(--spice-([\w-]+)', css)) <= set(colors)
out = root / 'dist/Let-Spicetify.zip'
out.parent.mkdir(exist_ok=True)
with ZipFile(out, 'w') as archive:
    for name in ('color.ini', 'user.css'):
        entry = ZipInfo('Let/' + name)
        entry.external_attr = 0o100644 << 16
        archive.writestr(entry, (root / 'src' / name).read_bytes(), compress_type=ZIP_DEFLATED)
print('Built', out)
