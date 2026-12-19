#!/usr/bin/env python3
"""Check every minute's glyph bounds and complication safe areas. Requires Pillow."""
from pathlib import Path
import xml.etree.ElementTree as E
from PIL import ImageFont
root=Path(__file__).resolve().parents[1]
face=E.parse(root/'app/src/main/res/raw/watchface.xml')
clock=face.find('.//TimeText');font=clock.find('Font')
f=ImageFont.truetype(str(root/'app/src/main/res/font'/ (font.get('family')+'.ttf')),int(font.get('size')))
for h in range(24):
    for m in range(60):
        box=f.getbbox(f'{h:02}:{m:02}')
        assert box[2]-box[0]<=int(clock.get('width'))
        assert box[3]-box[1]<=int(clock.get('height'))
slots=face.findall('.//ComplicationSlot')
assert len(slots)==6 and len({s.get('slotId') for s in slots})==6
for s in slots:
    x,y,w,h=[int(s.get(k)) for k in ('x','y','width','height')]
    for px in (x,x+w):
        for py in (y,y+h):
            assert (px-225)**2+(py-225)**2<225**2, 'Slot clipped by circular display'
    assert x+w<=105 or x>=345, 'Slot overlaps time'
    assert s.get('isCustomizable')=='TRUE'
    assert s.find('Variant[@mode="AMBIENT"]').get('value')=='0'
    assert set(s.get('supportedTypes').split())=={c.get('type') for c in s.findall('Complication')}
print('PASS: 1440 times fit; six editable slots fit the circular display and avoid the clock.')
