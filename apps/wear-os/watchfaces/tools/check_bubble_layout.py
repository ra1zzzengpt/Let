#!/usr/bin/env python3
"""Check actual XML expressions, color themes, glyphs, hit areas, and AOD visibility."""
import xml.etree.ElementTree as ET

from PIL import Image, ImageChops
from arc_layout import check_slots, theme_palette
from bubble_preview import RES, digit_layer, digit_position, digit_value


def main():
    face = ET.parse(RES / 'raw/watchface.xml')

    # Verify ColorConfiguration themes exist and define 6 valid ARGB colors each
    cfg = face.find('.//UserConfigurations/ColorConfiguration[@id="themeColor"]')
    assert cfg is not None, 'Missing themeColor ColorConfiguration'
    options = cfg.findall('ColorOption')
    assert len(options) >= 4, 'Expected multiple color palette options'
    for opt in options:
        colors = opt.get('colors', '').split()
        assert len(colors) == 6, (opt.get('id'), 'expected 6 theme palette colors')
        for c in colors:
            assert c.startswith('#') and len(c) in (7, 9), (opt.get('id'), c)
    palette = theme_palette(face, cfg.get('defaultValue', '0'))

    clock = face.find('.//Group[@name="bubble_clock"]')
    groups = clock.findall('Group')
    assert len(groups) == 4
    assert 0 < int(clock.find('Variant[@mode="AMBIENT"]').get('value')) < 255

    slots = face.findall('.//ComplicationSlot')
    assert len(slots) == len({s.get('slotId') for s in slots}) == 6
    # Verify rounding at native resolution and 3x oversampling
    check_slots(face, 1)
    scale = 3
    screen, forbidden = check_slots(face, scale)

    for slot in slots:
        assert int(slot.find('Variant[@mode="AMBIENT"]').get('value')) >= 150
        assert slot.find('Complication[@type="EMPTY"]/PartText') is not None
        sid = slot.get('slotId')
        background = face.find(f'.//*[@name="slot_background_{sid}"]')
        outline = face.find(f'.//*[@name="slot_outline_{sid}"]')
        assert background is not None and outline is not None, sid
        assert int(background.find('Variant[@mode="AMBIENT"]').get('value')) == 0, sid
        assert outline.get('alpha') == '0' and int(outline.find('Variant[@mode="AMBIENT"]').get('value')) > 0, sid

    # Exhaust all 1440 minutes in both device time formats using XML expressions.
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
                    layer = digit_layer(group, value, scale, palette)
                    original = ET.fromstring(ET.tostring(group))
                    original.set('angle', '0')
                    unrotated = digit_layer(original, value, scale, palette)
                    box = unrotated.getbbox()
                    assert box and box[0] > 0 and box[1] > 0, (index, value, 'top/left outline clipped')
                    assert box[2] < unrotated.width and box[3] < unrotated.height, (index, value, 'bottom/right outline clipped')
                    mask = Image.new('L', screen.size)
                    mask.paste(layer.getchannel('A'), digit_position(clock, group, layer, scale))
                    assert ImageChops.subtract(mask, screen).getbbox() is None, (index, value, 'digit outside screen')
                    assert ImageChops.multiply(mask, forbidden).getbbox() is None, (index, value, 'digit overlaps widget slot')
                expected_hour = hour if use_24 else (hour % 12 or 12)
                assert ''.join(digits) == f'{expected_hour:02}{minute:02}'

    print(
        f'PASS: 2880 time/format combinations, {len(options)} color themes; '
        'all Pixel Inflate digits stay inside the screen, avoid all six '
        'disjoint upright widget slots, and have unclipped outlines; AOD configured.'
    )


if __name__ == '__main__':
    main()
