"""Shared WFF arc previews and editable-area checks. Angles start at twelve."""
import math
import subprocess
from PIL import Image, ImageChops, ImageDraw, ImageFont

SAMPLES = [('82%', 'BATTERY'), ('6430', 'STEPS'), ('05', 'DEC'),
           ('68', 'BPM'), ('07:42', 'SUNRISE'), ('SAT', 'DAY')]


def point(node, origin, angle, scale):
    a = math.radians(angle)
    return tuple(round((pos + float(node.get(center)) + float(node.get(dim))*factor/2)*scale)
                 for pos, center, dim, factor in zip(origin, ('centerX','centerY'), ('width','height'),
                                                     (math.sin(a), -math.cos(a))))


def band(draw, arc, origin, thickness, shade, scale):
    start, end = (int(arc.get(k)) for k in ('startAngle', 'endAngle'))
    points = [point(arc, origin, i/4, scale) for i in range(start*4, end*4+1)]
    draw.line(points, fill=shade, width=thickness*scale, joint='curve')
    radius = thickness*scale//2
    for x, y in (points[0], points[-1]):
        draw.ellipse((x-radius,y-radius,x+radius,y+radius), fill=shade)


def check_slots(face, scale):
    slots = face.findall('.//ComplicationSlot')
    assert sorted(int(s.get('slotId')) for s in slots) == list(range(1, 7))
    screen = Image.new('L', (450*scale, 450*scale))
    ImageDraw.Draw(screen).ellipse((0,0,screen.width-1,screen.height-1), fill=255)
    forbidden = Image.new('L', screen.size)
    for slot in slots:
        sid = slot.get('slotId')
        x, y, w, h = (int(slot.get(k)) for k in ('x','y','width','height'))
        assert slot.get('isCustomizable') == 'TRUE'
        assert set(slot.get('supportedTypes').split()) == {c.get('type') for c in slot.findall('Complication')}
        mask = Image.new('L', screen.size)
        draw = ImageDraw.Draw(mask)
        if sid in ('2', '5'):
            assert slot.find('BoundingOval') is not None and y+h/2 == 225
            draw.ellipse((x*scale,y*scale,(x+w)*scale-1,(y+h)*scale-1), fill=255)
        else:
            arc = slot.find('BoundingArc')
            layer = face.find(f'.//PartDraw[@name="arc_{sid}"]')
            assert layer.find('Variant[@mode="AMBIENT"]').get('value') == '0'
            for key in ('centerX','centerY','startAngle','endAngle','width','height'):
                assert arc.get(key) == layer.find('Arc').get(key)
            assert len(slot.findall('.//TextCircular')) >= 2
            band(draw, arc, (x,y), int(arc.get('thickness')), 255, scale)
        left, top, right, bottom = mask.getbbox()
        assert left >= x*scale and top >= y*scale and right <= (x+w)*scale and bottom <= (y+h)*scale
        assert ImageChops.subtract(mask, screen).getbbox() is None
        assert ImageChops.multiply(mask, forbidden).getbbox() is None
        forbidden = ImageChops.lighter(forbidden, mask)
    return screen, forbidden


def draw_slots(canvas, face, res, scale, ambient=False):
    font_path = subprocess.check_output(['fc-match', '-f', '%{file}', 'sans'], text=True).strip()
    for slot in face.findall('.//ComplicationSlot'):
        sid = slot.get('slotId')
        x, y, w, h = (int(slot.get(k)) for k in ('x','y','width','height'))
        value, label = SAMPLES[int(sid)-1]
        opacity = int(slot.find('Variant').get('value')) if ambient else 255
        if not opacity:
            continue
        ink = (opacity,)*3
        comp = slot.find('Complication[@type="SHORT_TEXT"]')
        draw = ImageDraw.Draw(canvas)
        if slot.find('BoundingArc') is not None:
            layer = 'rim' if ambient else 'arc'
            arc = face.find(f'.//PartDraw[@name="{layer}_{sid}"]/Arc')
            stroke = arc.find('Stroke')
            band(draw, arc, (x,y), int(stroke.get('thickness')), '#555555' if ambient else stroke.get('color'), scale)
            pic = comp.find('PartImage')
            cx = (x+int(pic.get('x'))+int(pic.get('width'))/2)*scale
            cy = (y+int(pic.get('y'))+int(pic.get('height'))/2)*scale
            r = 7*scale
            draw.ellipse((cx-r,cy-r,cx+r,cy+r), outline=ink, width=2*scale)
            t = comp.find('PartText/TextCircular')
            font = ImageFont.truetype(font_path, int(t.find('Font').get('size'))*scale)
            widths = [font.getlength(ch) for ch in value]
            offset = -sum(widths)/2
            sign = 1 if t.get('direction') == 'CLOCKWISE' else -1
            for ch, length in zip(value, widths):
                angle = (int(t.get('startAngle'))+int(t.get('endAngle')))/2
                angle += sign*math.degrees((offset+length/2)/(float(t.get('width'))/2*scale))
                offset += length
                tx, ty = point(t, (x,y), angle, scale)
                tile = Image.new('RGBA', (44*scale,44*scale))
                ImageDraw.Draw(tile).text((22*scale,22*scale),ch,font=font,fill=ink,anchor='mm')
                tile = tile.rotate(-angle+(180 if sign < 0 else 0), resample=Image.Resampling.BICUBIC)
                canvas.alpha_composite(tile, (tx-22*scale,ty-22*scale))
            continue
        shape = ('pixel_outline_' if ambient else 'pixel_shape_') + sid
        with Image.open(res/'drawable-nodpi'/(shape+'.png')) as image:
            canvas.alpha_composite(image.convert('RGBA').resize((w*scale,h*scale), Image.Resampling.LANCZOS), (x*scale,y*scale))
        draw.ellipse(((x+35)*scale,(y+11)*scale,(x+49)*scale,(y+25)*scale), outline=ink, width=2*scale)
        for part, text in zip(comp.findall('PartText'), [value,label]):
            font = ImageFont.truetype(font_path, int(part.find('Text/Font').get('size'))*scale)
            ty = (y+int(part.get('y'))+int(part.get('height'))/2)*scale
            draw.text(((x+w/2)*scale,ty),text,font=font,fill=ink,anchor='mm')
