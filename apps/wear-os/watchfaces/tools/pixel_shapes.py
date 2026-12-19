#!/usr/bin/env python3
"""Generate original monochrome radial silhouettes for the six Pixel slots.

Requires Pillow. Oversampled geometry keeps the small curved edges smooth.
These are local mathematical contours, not copied Google assets.
"""
from pathlib import Path
import math
import argparse
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
# Many-point star, rounded flower, clover, scalloped seal, bloom, soft star.
SHAPES = [(12, .085, 0), (8, .10, 0), (4, .13, math.pi/4),
          (16, .055, 0), (6, .11, math.pi/6), (5, .12, -math.pi/2)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--variant', choices=['pixel', 'bubble'], default='pixel')
    args = parser.parse_args()
    out = ROOT/args.variant/'src/main/res/drawable-nodpi'
    out.mkdir(exist_ok=True)
    for i, (lobes, amplitude, phase) in enumerate(SHAPES, 1):
        size = 336
        im = Image.new('RGBA', (size, size))
        points = []
        for step in range(1440):
            angle = 2*math.pi*step/1440
            radius = 160*(1-amplitude+amplitude*math.cos(lobes*(angle-phase)))
            points.append((168+radius*math.cos(angle),168+radius*math.sin(angle)))
        ImageDraw.Draw(im).polygon(points, fill='#353535' if args.variant == 'bubble' else '#292929')
        im.resize((168,168), Image.Resampling.LANCZOS).save(out/f'pixel_shape_{i}.png')
        if args.variant == 'bubble':
            outline = Image.new('RGBA', (size, size))
            ImageDraw.Draw(outline).line(points + [points[0]], fill='#787878', width=5, joint='curve')
            outline.resize((168,168), Image.Resampling.LANCZOS).save(out/f'pixel_outline_{i}.png')


if __name__ == '__main__':
    main()
