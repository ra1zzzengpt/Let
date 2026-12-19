#!/usr/bin/env python3
"""Render a Pixel design preview using its XML layout, with illustrative data."""
from pathlib import Path
import xml.etree.ElementTree as E
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
res=ROOT/'pixel/src/main/res';face=E.parse(res/'raw/watchface.xml')
canvas=Image.new('RGB',(450,450),'black');d=ImageDraw.Draw(canvas)
c=face.find('.//DigitalClock')
for t,value in zip(c.findall('TimeText'), ['20','48']):
 f=t.find('Font')
 font=ImageFont.truetype(str(res/'font'/ (f.get('family')+'.ttf')),int(f.get('size')))
 b=d.textbbox((0,0),value,font=font)
 cx=int(c.get('x'))+int(t.get('x'))+int(t.get('width'))/2
 cy=int(c.get('y'))+int(t.get('y'))+int(t.get('height'))/2
 d.text((cx-(b[2]-b[0])/2-b[0],cy-(b[3]-b[1])/2-b[1]),value,font=font,fill=f.get('color'))
path='/usr/share/fonts/TTF/DejaVuSans.ttf'
if not Path(path).exists():path='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
for slot,value,label in zip(face.findall('.//ComplicationSlot'),['82%','6430','05','68','07:42','SAT'],['BATTERY','STEPS','DEC','BPM','SUNRISE','DAY']):
 x,y=int(slot.get('x')),int(slot.get('y'))
 resource=slot.find('.//PartImage[@name="shape_background"]/Image').get('resource')
 shape=Image.open(res/'drawable-nodpi'/ (resource+'.png')).convert('RGBA').resize((84,84),Image.Resampling.LANCZOS)
 canvas.paste(shape,(x,y),shape)
 d.ellipse((x+35,y+11,x+49,y+25),outline='#B8B8B8',width=2)
 d.text((x+42,y+32),value,font=ImageFont.truetype(path,22),anchor='mt',fill='#EEEEEE')
 d.text((x+42,y+61),label,font=ImageFont.truetype(path,12),anchor='mt',fill='#B8B8B8')
canvas.save(res/'drawable/preview.png')
# Check all times and disjoint hit areas; oval slots must fit the round display.
for t in c.findall('TimeText'):
 f=t.find('Font');font=ImageFont.truetype(str(res/'font'/(f.get('family')+'.ttf')),int(f.get('size')))
 for value in range(24 if t.get('format')=='hh' else 60):
  b=font.getbbox(f'{value:02}')
  assert b[2]-b[0]<=int(t.get('width')) and b[3]-b[1]<=int(t.get('height')), (value,b)
slots=face.findall('.//ComplicationSlot')
for i,s in enumerate(slots):
 x,y=int(s.get('x')),int(s.get('y'))
 assert ((x+42-225)**2+(y+42-225)**2)**.5+42<=225
 assert x+84<=113 or x>=337
 for other in slots[i+1:]:
  ox,oy=int(other.get('x')),int(other.get('y'))
  assert x+84<=ox or ox+84<=x or y+84<=oy or oy+84<=y
print('PASS: 1440 times fit; six larger slots fit and do not overlap.')
