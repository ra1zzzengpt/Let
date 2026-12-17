#!/usr/bin/env python3
"""Render the Bubble XML with illustrative complications; not a device screenshot."""
import argparse
import ast
import math
from arc_layout import draw_slots
from pathlib import Path
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / 'bubble/src/main/res'


def digit_value(expression, hour, minute, use_24=True):
    """Evaluate the clock's small WFF expression subset, without Python eval."""
    expression = expression.replace(
        '([IS_24_HOUR_MODE] ? [HOUR_0_23] : [HOUR_1_12])',
        str(hour if use_24 else (hour % 12 or 12)))
    expression = expression.replace('[MINUTE]', str(minute))

    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.BinOp):
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Div):
                return left / right
            if isinstance(node.op, ast.Mod):
                return left % right
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == 'floor' and len(node.args) == 1):
            return math.floor(visit(node.args[0]))
        raise ValueError(f'Unsupported clock expression: {expression}')

    value = visit(ast.parse(expression, mode='eval').body)
    assert value == int(value) and 0 <= value <= 9, (expression, value)
    return str(int(value))


def digit_layer(group, value, scale=3):
    """Apply font metrics, black outline and WFF's clockwise group rotation."""
    w, h = (int(group.get(k)) * scale for k in ('width', 'height'))
    layer = Image.new('RGBA', (w, h))
    draw = ImageDraw.Draw(layer)
    font_node = group.find('PartText/Text/Font')
    font = ImageFont.truetype(str(RES / 'font' / (font_node.get('family') + '.ttf')),
                              round(float(font_node.get('size')) * scale))
    ascent, descent = font.getmetrics()
    outline = font_node.find('Outline')
    draw.text((w / 2, (h - ascent - descent) / 2 + ascent), value,
              font=font, anchor='ms', fill=font_node.get('color'),
              stroke_width=round(float(outline.get('width')) * scale),
              stroke_fill=outline.get('color'))
    return layer.rotate(-float(group.get('angle', '0')),
                        resample=Image.Resampling.BICUBIC, expand=True)


def digit_position(clock, group, layer, scale=3):
    return tuple(round((int(clock.get(k)) + int(group.get(k))
                        + int(group.get(size)) / 2) * scale - extent / 2)
                 for k, size, extent in [('x', 'width', layer.width),
                                         ('y', 'height', layer.height)])


def render(hour=8, minute=20, use_24=True, ambient=False, scale=3):
    face = ET.parse(RES / 'raw/watchface.xml')
    canvas = Image.new('RGBA', (450 * scale, 450 * scale), 'black')
    clock = face.find('.//Group[@name="bubble_clock"]')
    digits = Image.new('RGBA', canvas.size)
    for group in clock.findall('Group'):
        value = digit_value(group.find('.//Parameter').get('expression'), hour, minute, use_24)
        layer = digit_layer(group, value, scale)
        digits.alpha_composite(layer, digit_position(clock, group, layer, scale))
    if ambient:
        alpha = int(clock.find('Variant[@mode="AMBIENT"]').get('value'))
        digits.putalpha(digits.getchannel('A').point(lambda a: round(a * alpha / 255)))
    canvas.alpha_composite(digits)
    draw_slots(canvas, face, RES, scale, ambient)
    return canvas.convert('RGB').resize((450, 450), Image.Resampling.LANCZOS)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--hour', type=int, choices=range(24), default=8)
    p.add_argument('--minute', type=int, choices=range(60), default=20)
    p.add_argument('--12-hour', dest='use_12', action='store_true')
    p.add_argument('--ambient', action='store_true')
    p.add_argument('--output', type=Path, default=RES / 'drawable/preview.png')
    args = p.parse_args()
    render(args.hour, args.minute, not args.use_12, args.ambient).save(args.output)
    print(args.output)


if __name__ == '__main__':
    main()
