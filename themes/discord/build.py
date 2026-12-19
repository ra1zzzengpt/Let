"""Validate the single-file Discord theme and copy it to dist."""
from pathlib import Path

root = Path(__file__).resolve().parent
css = (root / 'src/Let.theme.css').read_text()
assert '@name Let Monochrome' in css and '@version ' in css
assert css.count('{') == css.count('}') and '@import' not in css and 'url(' not in css
out = root / 'dist/Let.theme.css'
out.parent.mkdir(exist_ok=True)
out.write_text(css)
print('Built', out)
