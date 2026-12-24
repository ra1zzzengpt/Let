"""Shared WFF color-theme resolver, bounding-area checks, and widget slot previews."""
import math
import re
import subprocess
from PIL import Image, ImageChops, ImageDraw, ImageFont

# Sample values for preview rendering (slot 1..6): (text, title, range_fraction_or_None)
SAMPLES = [
    ('THU 24', 'DATE', None),
    ('6430', 'STEPS', None),
    ('THU', 'DAY', None),
    ('68', 'BPM', None),
    ('07:42', 'SUNRISE', None),
    ('82%', 'BATTERY', 0.82),
]


def theme_palette(face, theme='0'):
    """Resolve a ColorConfiguration option by id or displayName suffix."""
    cfg = face.find('.//UserConfigurations/ColorConfiguration[@id="themeColor"]')
    if cfg is None:
        return ['#CBCBCB', '#E2E2E2', '#F5F5F5', '#9A9A9A', '#1D1E22', '#E0E2EC']
    options = cfg.findall('ColorOption')
    key = str(theme).lower()
    chosen = None
    for opt in options:
        if opt.get('id', '').lower() == key or opt.get('displayName', '').lower().endswith(key):
            chosen = opt
            break
    if chosen is None:
        default_id = cfg.get('defaultValue', '0')
        chosen = next((o for o in options if o.get('id') == default_id), options[0])
    return [c if len(c) == 7 else '#' + c[-6:] for c in chosen.get('colors', '').split()]


def resolve_color(value, palette, fallback='#FFFFFF'):
    if not value:
        return fallback
    m = re.fullmatch(r'\[CONFIGURATION\.themeColor\.(\d+)\]', value.strip())
    if m:
        idx = int(m.group(1))
        return palette[idx] if idx < len(palette) else fallback
    if len(value) == 9 and value.startswith('#'):
        return '#' + value[3:]
    return value


def hex_to_rgb(color):
    c = color.lstrip('#')
    if len(c) == 8:
        c = c[2:]
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def tint_image(im, color, alpha_scale=1.0):
    r, g, b = hex_to_rgb(color)
    rgba = im.convert('RGBA')
    _, _, _, a = rgba.split()
    if alpha_scale < 1.0:
        a = a.point(lambda v: round(v * alpha_scale))
    solid = Image.new('RGBA', rgba.size, (r, g, b, 255))
    solid.putalpha(a)
    return solid


def draw_bounding_mask(draw, slot, scale):
    x, y, w, h = (int(slot.get(k)) for k in ('x', 'y', 'width', 'height'))
    rbox = slot.find('BoundingRoundBox')
    oval = slot.find('BoundingOval')
    if rbox is not None:
        bx = (x + int(rbox.get('x', '0'))) * scale
        by = (y + int(rbox.get('y', '0'))) * scale
        bw = int(rbox.get('width')) * scale
        bh = int(rbox.get('height')) * scale
        rad = round(float(rbox.get('cornerRadius', '0')) * scale)
        draw.rounded_rectangle((bx, by, bx + bw - 1, by + bh - 1), radius=rad, fill=255)
        return
    if oval is not None:
        bx = (x + int(oval.get('x', '0'))) * scale
        by = (y + int(oval.get('y', '0'))) * scale
        bw = int(oval.get('width')) * scale
        bh = int(oval.get('height')) * scale
        draw.ellipse((bx, by, bx + bw - 1, by + bh - 1), fill=255)
        return
    raise AssertionError(f'Slot {slot.get("slotId")} missing supported bounding shape')


def check_slot_contents(slot, mask, scale):
    sx, sy = int(slot.get('x')), int(slot.get('y'))
    for comp in slot.findall('Complication'):
        for part in comp.findall('PartText') + comp.findall('PartImage'):
            px = (sx + int(part.get('x'))) * scale
            py = (sy + int(part.get('y'))) * scale
            pw = int(part.get('width')) * scale
            ph = int(part.get('height')) * scale
            if part.tag == 'PartText':
                font = part.find('Text/Font')
                assert font is not None and int(part.get('height')) >= int(font.get('size')) * 1.35, (
                    slot.get('slotId'), comp.get('type'), 'text box height too tight'
                )
            # Verify part center and inner bounds stay inside slot mask
            box = Image.new('L', mask.size)
            pad = max(1, 2 * scale)
            ImageDraw.Draw(box).rectangle((px + pad, py + pad, px + pw - pad, py + ph - pad), fill=255)
            # Only require PartImage to sit completely inside mask; PartText may have small horizontal padding in pills
            if part.tag == 'PartImage':
                assert ImageChops.subtract(box, mask).getbbox() is None, (
                    slot.get('slotId'), comp.get('type'), 'image clipped by bounding shape'
                )


def check_slots(face, scale):
    slots = face.findall('.//ComplicationSlot')
    assert sorted(int(s.get('slotId')) for s in slots) == list(range(1, 7))
    screen = Image.new('L', (450 * scale, 450 * scale))
    ImageDraw.Draw(screen).ellipse((0, 0, screen.width - 1, screen.height - 1), fill=255)
    forbidden = Image.new('L', screen.size)
    for slot in slots:
        sid = slot.get('slotId')
        x, y, w, h = (int(slot.get(k)) for k in ('x', 'y', 'width', 'height'))
        assert slot.get('isCustomizable') == 'TRUE'
        assert set(slot.get('supportedTypes').split()) == {c.get('type') for c in slot.findall('Complication')}
        mask = Image.new('L', screen.size)
        draw_bounding_mask(ImageDraw.Draw(mask), slot, scale)
        left, top, right, bottom = mask.getbbox()
        assert left >= x * scale and top >= y * scale and right <= (x + w) * scale and bottom <= (y + h) * scale, sid
        assert ImageChops.subtract(mask, screen).getbbox() is None, (sid, 'outside circular screen')
        assert ImageChops.multiply(mask, forbidden).getbbox() is None, (sid, 'overlaps another slot')
        check_slot_contents(slot, mask, scale)
        forbidden = ImageChops.lighter(forbidden, mask)
    return screen, forbidden


def _draw_slot_icon(draw, sid, cx, cy, r, color, width):
    """Draw simple crisp monochrome vector icons for preview purposes."""
    if sid == '1':  # Calendar
        draw.rounded_rectangle((cx - r, cy - r * 0.85, cx + r, cy + r), radius=max(2, r * 0.25), outline=color, width=width)
        draw.line((cx - r, cy - r * 0.25, cx + r, cy - r * 0.25), fill=color, width=width)
    elif sid == '2':  # Steps (two dots/footprints)
        draw.ellipse((cx - r * 0.65, cy - r * 0.55, cx - r * 0.05, cy + r * 0.35), outline=color, width=width)
        draw.ellipse((cx + r * 0.05, cy - r * 0.15, cx + r * 0.65, cy + r * 0.75), outline=color, width=width)
    elif sid == '3':  # Spark / Day
        draw.polygon([(cx, cy - r), (cx + r * 0.3, cy - r * 0.3), (cx + r, cy),
                      (cx + r * 0.3, cy + r * 0.3), (cx, cy + r),
                      (cx - r * 0.3, cy + r * 0.3), (cx - r, cy),
                      (cx - r * 0.3, cy - r * 0.3)], outline=color, width=max(1, width - 1))
    elif sid == '4':  # Heart / Pulse
        draw.line([(cx - r, cy), (cx - r * 0.4, cy), (cx - r * 0.15, cy - r * 0.7),
                   (cx + r * 0.15, cy + r * 0.7), (cx + r * 0.4, cy), (cx + r, cy)],
                  fill=color, width=width, joint='curve')
    elif sid == '5':  # Sunrise
        draw.arc((cx - r * 0.7, cy - r * 0.35, cx + r * 0.7, cy + r * 1.05), 180, 360, fill=color, width=width)
        draw.line((cx - r, cy + r * 0.35, cx + r, cy + r * 0.35), fill=color, width=width)
        draw.line((cx, cy - r * 0.9, cx, cy - r * 0.55), fill=color, width=width)
    else:  # Battery
        draw.rounded_rectangle((cx - r * 0.95, cy - r * 0.55, cx + r * 0.75, cy + r * 0.55),
                               radius=max(2, r * 0.2), outline=color, width=width)
        draw.rectangle((cx + r * 0.78, cy - r * 0.25, cx + r * 1.02, cy + r * 0.25), fill=color)
        draw.rectangle((cx - r * 0.68, cy - r * 0.28, cx + r * 0.38, cy + r * 0.28), fill=color)


def draw_slots(canvas, face, res, scale, ambient=False, theme='0'):
    palette = theme_palette(face, theme)
    bold_font_path = subprocess.check_output(['fc-match', '-f', '%{file}', 'sans:bold'], text=True).strip()
    reg_font_path = subprocess.check_output(['fc-match', '-f', '%{file}', 'sans'], text=True).strip()
    draw = ImageDraw.Draw(canvas)

    for slot in face.findall('.//ComplicationSlot'):
        sid = slot.get('slotId')
        x, y, w, h = (int(slot.get(k)) for k in ('x', 'y', 'width', 'height'))
        value, label, frac = SAMPLES[int(sid) - 1]
        slot_alpha = int(slot.find('Variant[@mode="AMBIENT"]').get('value')) if ambient else 255
        if not slot_alpha:
            continue

        bg_name = f'slot_outline_{sid}' if ambient else f'slot_background_{sid}'
        bg_node = face.find(f'.//*[@name="{bg_name}"]')
        if bg_node is not None:
            if bg_node.tag == 'PartDraw':
                rr = bg_node.find('RoundRectangle')
                rx = (x + float(rr.get('x'))) * scale
                ry = (y + float(rr.get('y'))) * scale
                rw = float(rr.get('width')) * scale
                rh = float(rr.get('height')) * scale
                rad = round(float(rr.get('cornerRadiusX')) * scale)
                fill_el = rr.find('Fill')
                stroke_el = rr.find('Stroke')
                if fill_el is not None:
                    col = resolve_color(bg_node.get('tintColor'), palette, fill_el.get('color'))
                    draw.rounded_rectangle((rx, ry, rx + rw, ry + rh), radius=rad, fill=col)
                elif stroke_el is not None:
                    alpha = int(bg_node.find('Variant[@mode="AMBIENT"]').get('value')) if ambient else 255
                    rgb = hex_to_rgb(stroke_el.get('color'))
                    col = tuple(round(c * alpha / 255) for c in rgb)
                    draw.rounded_rectangle((rx, ry, rx + rw, ry + rh), radius=rad,
                                           outline=col, width=round(float(stroke_el.get('thickness')) * scale))
            elif bg_node.tag == 'PartImage':
                img_res = bg_node.find('Image').get('resource')
                with Image.open(res / 'drawable-nodpi' / f'{img_res}.png') as im:
                    resized = im.convert('RGBA').resize((w * scale, h * scale), Image.Resampling.LANCZOS)
                    if ambient:
                        alpha = int(bg_node.find('Variant[@mode="AMBIENT"]').get('value')) / 255.0
                        tinted = tint_image(resized, '#8E9098', alpha)
                    else:
                        col = resolve_color(bg_node.get('tintColor'), palette, '#25262B')
                        tinted = tint_image(resized, col, 1.0)
                    canvas.alpha_composite(tinted, (x * scale, y * scale))

        comp_type = 'RANGED_VALUE' if (frac is not None and slot.find('Complication[@type="RANGED_VALUE"]') is not None) else 'SHORT_TEXT'
        comp = slot.find(f'Complication[@type="{comp_type}"]')

        # Draw progress line/arc for RANGED_VALUE in active mode
        if comp_type == 'RANGED_VALUE' and not ambient:
            for pdraw in comp.findall('PartDraw'):
                line = pdraw.find('Line')
                if line is not None:
                    sx1 = (x + float(line.get('startX'))) * scale
                    sy1 = (y + float(line.get('startY'))) * scale
                    sx2 = (x + float(line.get('endX'))) * scale
                    sy2 = (y + float(line.get('endY'))) * scale
                    stroke = line.find('Stroke')
                    thick = round(float(stroke.get('thickness')) * scale)
                    if line.find('Transform') is not None:
                        sx2 = sx1 + (sx2 - sx1) * frac
                    col = resolve_color(pdraw.get('tintColor'), palette, stroke.get('color'))
                    draw.line((sx1, sy1, sx2, sy2), fill=col, width=thick)
                    cap_r = thick / 2
                    for ex, ey in ((sx1, sy1), (sx2, sy2)):
                        draw.ellipse((ex - cap_r, ey - cap_r, ex + cap_r, ey + cap_r), fill=col)

        # Draw icon
        pic = comp.find('PartImage')
        if pic is not None:
            icx = (x + int(pic.get('x')) + int(pic.get('width')) / 2) * scale
            icy = (y + int(pic.get('y')) + int(pic.get('height')) / 2) * scale
            ir = int(pic.get('width')) * scale * 0.42
            if ambient:
                icol = (slot_alpha, slot_alpha, slot_alpha)
            else:
                icol = resolve_color(pic.get('tintColor'), palette, '#E0E2EC')
            _draw_slot_icon(draw, sid, icx, icy, ir, icol, max(2, round(1.8 * scale)))

        # Draw text parts
        texts = [value, label]
        for idx, (part, txt) in enumerate(zip(comp.findall('PartText'), texts)):
            fnode = part.find('Text/Font')
            fsize = round(float(fnode.get('size')) * scale)
            font = ImageFont.truetype(bold_font_path if idx == 0 else reg_font_path, fsize)
            tx = (x + int(part.get('x')) + int(part.get('width')) / 2) * scale
            ty = (y + int(part.get('y')) + int(part.get('height')) / 2) * scale
            base_rgb = hex_to_rgb(fnode.get('color'))
            if ambient:
                col = tuple(round(c * slot_alpha / 255) for c in base_rgb)
            else:
                col = base_rgb
            draw.text((tx, ty), txt, font=font, fill=col, anchor='mm')
