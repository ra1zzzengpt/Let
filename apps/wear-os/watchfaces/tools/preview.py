#!/usr/bin/env python3
"""Draw a design preview, not a screenshot of the Wear OS renderer. Requires Pillow."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
ROOT = Path(__file__).resolve().parents[1]
res = ROOT/'app/src/main/res'
canvas = Image.new('RGB', (450, 450), '#000000')
d = ImageDraw.Draw(canvas)
f = ImageFont.truetype(str(res/'font/clock_display_400.ttf'), 90)
b = d.textbbox((0, 0), '20:48', font=f)
d.text((225-(b[2]-b[0])/2-b[0],225-(b[3]-b[1])/2-b[1]),'20:48',font=f,fill='#F4F4F4')
font_path='/usr/share/fonts/TTF/DejaVuSans.ttf'
if not Path(font_path).exists():font_path='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
font=ImageFont.truetype(font_path,20); small=ImageFont.truetype(font_path,11)
for (x,y),value,label in zip([(33,112),(17,189),(33,266),(345,112),(361,189),(345,266)],['82%','6430','05','68','07:42','SAT'],['BATTERY','STEPS','DEC','BPM','SUNRISE','DAY']):
 d.ellipse((x+30,y+7,x+42,y+19),outline='#888888',width=2)
 d.text((x+36,y+25),value,font=font,anchor='mt',fill='#DDDDDD')
 d.text((x+36,y+52),label,font=small,anchor='mt',fill='#999999')
canvas.save(res/'drawable/preview.png')
