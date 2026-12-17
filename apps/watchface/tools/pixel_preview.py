#!/usr/bin/env python3
"""Preview and check both time rows against the actual Pixel hit regions."""
from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image, ImageChops, ImageDraw, ImageFont
from arc_layout import check_slots, draw_slots

res = Path(__file__).resolve().parents[1]/'pixel/src/main/res'
face = ET.parse(res/'raw/watchface.xml')
scale = 3
screen, forbidden = check_slots(face, scale)
canvas = Image.new('RGBA', screen.size, 'black')
clock = face.find('.//DigitalClock')
for row, sample in zip(clock.findall('TimeText'), ('20','48')):
    node = row.find('Font')
    font = ImageFont.truetype(str(res/'font'/(node.get('family')+'.ttf')), int(node.get('size'))*scale)
    w, h = (int(row.get(key))*scale for key in ('width','height'))
    x, y = ((int(clock.get(k))+int(row.get(k)))*scale for k in ('x','y'))
    for value in range(24 if row.get('format')=='hh' else 60):
        text = f'{value:02}'
        layer = Image.new('L', screen.size)
        ImageDraw.Draw(layer).text((x+w/2,y+h/2),text,font=font,anchor='mm',fill=255)
        bounds = layer.getbbox()
        assert bounds[0] >= x and bounds[1] >= y and bounds[2] <= x+w and bounds[3] <= y+h, (value,bounds)
        assert ImageChops.multiply(layer,forbidden).getbbox() is None, (row.get('format'),value)
        assert ImageChops.subtract(layer,screen).getbbox() is None
        if text == sample:
            canvas.paste(node.get('color'), (0,0,*canvas.size), layer)
draw_slots(canvas, face, res, scale)
canvas.convert('RGB').resize((450,450),Image.Resampling.LANCZOS).save(res/'drawable/preview.png')
print('PASS: 24 hours × 60 minutes, four arc and two side targets.')
