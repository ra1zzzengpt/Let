#!/usr/bin/env python3
"""Render the Wear OS Bubble watchface XML with illustrative complications."""
import argparse
import ast
import math
from pathlib import Path
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw, ImageFont
from arc_layout import draw_slots, resolve_color, theme_palette

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / 'bubble/src/main/res'


def digit_value(expression, hour, minute, use_24=True):
    """Evaluate the clock's small WFF expression subset, without Python eval."""
    expression = expression.replace(
        '([IS_24_HOUR_MODE] ? [HOUR_0_23] : [HOUR_1_12])',
        str(hour if use_24 else (hour % 12 or 12)),
    )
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
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == 'floor'
            and len(node.args) == 1
        ):
            return math.floor(visit(node.args[0]))
        raise ValueError(f'Unsupported clock expression: {expression}')

    value = visit(ast.parse(expression, mode='eval').body)
    assert value == int(value) and 0 <= value <= 9, (expression, value)
    return str(int(value))


def digit_layer(group, value, scale=3, palette=None):
    """Apply font metrics, black halo outline, theme tint, and optional group rotation."""
    w, h = (int(group.get(k)) * scale for k in ('width', 'height'))
    layer = Image.new('RGBA', (w, h))
    draw = ImageDraw.Draw(layer)
    parts = group.findall('PartText')
    outline_part = parts[0]
    fill_part = parts[-1]
    outline_font_node = outline_part.find('Text/Font')
    fill_font_node = fill_part.find('Text/Font')
    font = ImageFont.truetype(
        str(RES / 'font' / (fill_font_node.get('family') + '.ttf')),
        round(float(fill_font_node.get('size')) * scale),
    )
    ascent, descent = font.getmetrics()
    outline = outline_font_node.find('Outline')
    fill_color = resolve_color(
        fill_part.get('tintColor'),
        palette or ['#CBCBCB', '#E2E2E2', '#F5F5F5', '#9A9A9A', '#1D1E22', '#E0E2EC'],
        fill_font_node.get('color'),
    )
    draw.text(
        (w / 2, (h - ascent - descent) / 2 + ascent),
        value,
        font=font,
        anchor='ms',
        fill=fill_color,
        stroke_width=round(float(outline.get('width')) * scale),
        stroke_fill=outline.get('color'),
    )
    angle = float(group.get('angle', '0'))
    if angle:
        return layer.rotate(-angle, resample=Image.Resampling.BICUBIC, expand=True)
    return layer


def digit_position(clock, group, layer, scale=3):
    return tuple(
        round(
            (int(clock.get(k)) + int(group.get(k)) + int(group.get(size)) / 2) * scale - extent / 2
        )
        for k, size, extent in [('x', 'width', layer.width), ('y', 'height', layer.height)]
    )


def render(hour=8, minute=20, use_24=True, ambient=False, scale=3, theme='0'):
    face = ET.parse(RES / 'raw/watchface.xml')
    palette = theme_palette(face, theme)
    canvas = Image.new('RGBA', (450 * scale, 450 * scale), 'black')
    clock = face.find('.//Group[@name="bubble_clock"]')
    digits = Image.new('RGBA', canvas.size)
    for group in clock.findall('Group'):
        value = digit_value(group.find('.//Parameter').get('expression'), hour, minute, use_24)
        layer = digit_layer(group, value, scale, palette)
        digits.alpha_composite(layer, digit_position(clock, group, layer, scale))
    if ambient:
        alpha = int(clock.find('Variant[@mode="AMBIENT"]').get('value'))
        digits.putalpha(digits.getchannel('A').point(lambda a: round(a * alpha / 255)))
    canvas.alpha_composite(digits)
    draw_slots(canvas, face, RES, scale, ambient, theme=theme)
    return canvas.convert('RGB').resize((450, 450), Image.Resampling.LANCZOS)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--hour', type=int, choices=range(24), default=8)
    p.add_argument('--minute', type=int, choices=range(60), default=20)
    p.add_argument('--12-hour', dest='use_12', action='store_true')
    p.add_argument('--ambient', action='store_true')
    p.add_argument('--theme', default='0', help='Theme id (0-5) or name (mono/indigo/plum/sage/copper/ice)')
    p.add_argument('--output', type=Path, default=RES / 'drawable/preview.png')
    args = p.parse_args()
    render(args.hour, args.minute, not args.use_12, args.ambient, theme=args.theme).save(args.output)
    print(args.output)


if __name__ == '__main__':
    main()
