#!/usr/bin/env python3
"""Check actual XML expressions, rotated glyphs, hit areas and ambient visibility."""
import xml.etree.ElementTree as ET

from PIL import Image, ImageChops, ImageDraw

from bubble_preview import RES, digit_layer, digit_position, digit_value


def main():
    face = ET.parse(RES / 'raw/watchface.xml')
    clock = face.find('.//Group[@name="bubble_clock"]')
    groups = clock.findall('Group')
    assert len(groups) == 4
    assert 0 < int(clock.find('Variant[@mode="AMBIENT"]').get('value')) < 255
    slots = face.findall('.//ComplicationSlot')
    assert len(slots) == len({s.get('slotId') for s in slots}) == 6
    scale = 3
    screen = Image.new('L', (450 * scale, 450 * scale))
    ImageDraw.Draw(screen).ellipse((0, 0, 450*scale-1, 450*scale-1), fill=255)
    forbidden = Image.new('L', screen.size)
    draw = ImageDraw.Draw(forbidden)
    for i, slot in enumerate(slots):
        x, y, w, h = (int(slot.get(k)) for k in ('x', 'y', 'width', 'height'))
        assert ((x+w/2-225)**2+(y+h/2-225)**2)**.5 + max(w,h)/2 <= 225
        assert slot.get('isCustomizable') == 'TRUE'
        assert int(slot.find('Variant[@mode="AMBIENT"]').get('value')) >= 150
        assert set(slot.get('supportedTypes').split()) == {c.get('type') for c in slot.findall('Complication')}
        assert slot.find('Complication[@type="EMPTY"]/PartText') is not None
        background = face.find(f'.//PartImage[@name="slot_background_{slot.get("slotId")}"]')
        assert background is not None
        assert int(background.find('Variant').get('value')) == 0
        outline = face.find(f'.//PartImage[@name="slot_outline_{slot.get("slotId")}"]')
        assert outline is not None and outline.get('alpha') == '0'
        assert int(outline.find('Variant').get('value')) > 0
        draw.rectangle((x*scale, y*scale, (x+w)*scale-1, (y+h)*scale-1), fill=255)
        for other in slots[i+1:]:
            ox, oy, ow, oh = (int(other.get(k)) for k in ('x', 'y', 'width', 'height'))
            assert x+w <= ox or ox+ow <= x or y+h <= oy or oy+oh <= y

    # Exhaust all 1440 minutes in both device time formats, using the actual
    # expressions from XML. Cache each rendered glyph/position for geometry.
    checked = set()
    for use_24 in (True, False):
        for hour in range(24):
            for minute in range(60):
                digits = []
                for index, group in enumerate(groups):
                    parameters = group.findall('.//Parameter')
                    assert len(parameters) == 2
                    assert parameters[0].get('expression') == parameters[1].get('expression')
                    value = digit_value(parameters[0].get('expression'), hour, minute, use_24)
                    digits.append(value)
                    if (index, value) in checked:
                        continue
                    checked.add((index, value))
                    layer = digit_layer(group, value, scale)
                    # A nonempty margin proves the unrotated text is not cut
                    # by its container, including the five-unit outline.
                    original = ET.fromstring(ET.tostring(group))
                    original.set('angle', '0')
                    unrotated = digit_layer(original, value, scale)
                    box = unrotated.getbbox()
                    assert box and box[0] > 0 and box[1] > 0
                    assert box[2] < unrotated.width and box[3] < unrotated.height
                    mask = Image.new('L', screen.size)
                    mask.paste(layer.getchannel('A'), digit_position(clock, group, layer, scale))
                    assert ImageChops.subtract(mask, screen).getbbox() is None, (index, value, 'screen')
                    assert ImageChops.multiply(mask, forbidden).getbbox() is None, (index, value, 'slot')
                expected_hour = hour if use_24 else (hour % 12 or 12)
                assert ''.join(digits) == f'{expected_hour:02}{minute:02}'
    print('PASS: 2880 time/format combinations; rotated digits stay inside the screen,')
    print('avoid all six disjoint editable slots, and have unclipped outlines; AOD configured.')


if __name__ == '__main__':
    main()
