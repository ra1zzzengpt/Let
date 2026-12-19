"""Shared WFF arc previews and editable-area checks. Angles start at twelve."""
import math
import subprocess
from PIL import Image, ImageChops, ImageDraw, ImageFont

SAMPLES = [('82%', 'BATTERY'), ('6430', 'STEPS'), ('05', 'DEC'),
           ('68', 'BPM'), ('07:42', 'SUNRISE'), ('SAT', 'DAY')]


def point(node, origin, angle, scale):
    a = math.radians(angle)
    # WFF BoundingArc specifies the OUTER oval; its whole thickness goes
    # inwards. Pillow strokes are centred on their path. A plain visible Arc
    # is already a path, not the complication's clipping boundary.
    inset = float(node.get('thickness')) if node.tag == 'BoundingArc' else 0
    return tuple(round((pos + float(node.get(center)) + (float(node.get(dim))-inset)*factor/2)*scale)
                 for pos, center, dim, factor in zip(origin, ('centerX','centerY'), ('width','height'),
                                                     (math.sin(a), -math.cos(a))))


def band(draw, arc, origin, thickness, shade, scale):
    start, end = (int(arc.get(k)) for k in ('startAngle', 'endAngle'))
    if arc.tag == 'BoundingArc':
        # Like WFF, Pillow's arc draws inward from the outer ellipse. Avoid
        # raster gaps between sampled line segments when testing the mask.
        cx, cy = (int(arc.get(k)) + offset for k, offset in zip(('centerX','centerY'), origin))
        rx, ry = (int(arc.get(k))/2 for k in ('width','height'))
        draw.arc(((cx-rx)*scale, (cy-ry)*scale, (cx+rx)*scale, (cy+ry)*scale),
                 start-90, end-90, fill=shade, width=thickness*scale)
        points = [point(arc, origin, a, scale) for a in (start, end)]
    else:
        points = [point(arc, origin, i/4, scale) for i in range(start*4, end*4+1)]
        draw.line(points, fill=shade, width=thickness*scale, joint='curve')
    radius = thickness*scale//2
    for x, y in (points[0], points[-1]):
        draw.ellipse((x-radius,y-radius,x+radius,y+radius), fill=shade)


def center(part, origin, scale):
    return tuple(round((pos + int(part.get(k)) + int(part.get(dim))/2)*scale)
                 for pos, k, dim in zip(origin, ('x','y'), ('width','height')))


def rotated_box(part, origin, scale):
    cx, cy = center(part, origin, scale)
    a = math.radians(float(part.get('angle', '0')))
    w, h = (int(part.get(k))*scale/2 for k in ('width','height'))
    return [(cx + dx*math.cos(a) - dy*math.sin(a), cy + dx*math.sin(a) + dy*math.cos(a))
            for dx, dy in ((-w,-h), (w,-h), (w,h), (-w,h))]


def check_arc(slot, layer, origin, mask, scale):
    # Test the complete text/image boxes, not just the sample label in the preview.
    track = layer.find('Arc')
    thickness = int(track.find('Stroke').get('thickness'))
    assert 0 < thickness <= 10
    painted = Image.new('L', mask.size)
    band(ImageDraw.Draw(painted), track, origin, thickness, 255, scale)
    assert not ImageChops.subtract(painted, mask).getbbox(), (slot.get('slotId'), 'track clipped')
    assert not slot.findall('.//TextCircular')
    for comp in slot.findall('Complication'):
        occupied = painted.copy()
        for part in comp.findall('PartText') + comp.findall('PartImage'):
            if part.tag == 'PartText':
                font = part.find('Text/Font')
                assert font is not None and int(part.get('height')) >= int(font.get('size')) * 1.4
            box = Image.new('L', mask.size)
            ImageDraw.Draw(box).polygon(rotated_box(part, origin, scale), fill=255)
            assert not ImageChops.subtract(box, mask).getbbox(), (slot.get('slotId'), part.tag, 'clip')
            assert not ImageChops.multiply(box, occupied).getbbox(), (slot.get('slotId'), part.tag, 'overlap')
            occupied = ImageChops.lighter(occupied, box)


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
            for key in ('centerX','centerY','endAngle'):
                assert arc.get(key) == layer.find('Arc').get(key)
            band(draw, arc, (x,y), int(arc.get('thickness')), 255, scale)
            check_arc(slot, layer, (x,y), mask, scale)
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
            if not ambient:
                dot = face.find(f'.//PartDraw[@name="arc_{sid}"]/Ellipse')
                cx, cy = center(dot, (x,y), scale)
                r = int(dot.get('width'))*scale/2
                draw.ellipse((cx-r,cy-r,cx+r,cy+r),fill=dot.find('Fill').get('color'))
            pic = comp.find('PartImage')
            cx, cy = center(pic, (x,y), scale)
            r = 7*scale
            draw.ellipse((cx-r,cy-r,cx+r,cy+r), outline=ink, width=2*scale)
            part = comp.find('PartText')
            font = ImageFont.truetype(font_path, int(part.find('Text/Font').get('size'))*scale)
            tx, ty = center(part, (x,y), scale)
            tile = Image.new('RGBA', tuple(int(part.get(k))*scale for k in ('width','height')))
            assert font.getlength(value) <= tile.width
            ImageDraw.Draw(tile).text((tile.width/2,tile.height/2),value,font=font,fill=ink,anchor='mm')
            tile = tile.rotate(-float(part.get('angle')), expand=True, resample=Image.Resampling.BICUBIC)
            canvas.alpha_composite(tile, (tx-tile.width//2,ty-tile.height//2))
            continue
        shape = ('pixel_outline_' if ambient else 'pixel_shape_') + sid
        with Image.open(res/'drawable-nodpi'/(shape+'.png')) as image:
            canvas.alpha_composite(image.convert('RGBA').resize((w*scale,h*scale), Image.Resampling.LANCZOS), (x*scale,y*scale))
        draw.ellipse(((x+35)*scale,(y+11)*scale,(x+49)*scale,(y+25)*scale), outline=ink, width=2*scale)
        for part, text in zip(comp.findall('PartText'), [value,label]):
            font = ImageFont.truetype(font_path, int(part.find('Text/Font').get('size'))*scale)
            ty = (y+int(part.get('y'))+int(part.get('height'))/2)*scale
            draw.text(((x+w/2)*scale,ty),text,font=font,fill=ink,anchor='mm')
