#!/usr/bin/env python3
"""Generate pure-white monochrome Material 3 Expressive radial silhouettes for side slots.

Requires Pillow. Pure white (#FFFFFF) assets allow Wear OS Watch Face Format
to tint each badge dynamically with the active ColorConfiguration palette.
"""
from pathlib import Path
import math
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
# Slot 3 (left-bottom): 8-lobe soft scallop; Slot 4 (right-top): 6-lobe flower scallop.
SHAPES = {
    3: (8, 0.085, 0.0),
    4: (6, 0.095, math.pi / 6),
}


def main():
    out = ROOT / 'bubble/src/main/res/drawable-nodpi'
    out.mkdir(exist_ok=True)
    for slot_id, (lobes, amplitude, phase) in SHAPES.items():
        size = 504
        cx = cy = size / 2
        outer_r = size * 0.48
        points = []
        for step in range(1440):
            angle = math.tau * step / 1440
            radius = outer_r * (1.0 - amplitude + amplitude * math.cos(lobes * (angle - phase)))
            points.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))

        fill_im = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        ImageDraw.Draw(fill_im).polygon(points, fill=(255, 255, 255, 255))
        fill_im.resize((168, 168), Image.Resampling.LANCZOS).save(out / f'pixel_shape_{slot_id}.png')

        outline_r = size * 0.468
        outline_pts = []
        for step in range(1440):
            angle = math.tau * step / 1440
            radius = outline_r * (1.0 - amplitude + amplitude * math.cos(lobes * (angle - phase)))
            outline_pts.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))

        outline_im = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        ImageDraw.Draw(outline_im).line(
            outline_pts + [outline_pts[0]], fill=(255, 255, 255, 255), width=11, joint='curve'
        )
        outline_im.resize((168, 168), Image.Resampling.LANCZOS).save(out / f'pixel_outline_{slot_id}.png')
    print('Generated Material scalloped shapes for slots 3 and 4')


if __name__ == '__main__':
    main()
