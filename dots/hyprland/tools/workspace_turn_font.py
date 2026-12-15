#!/usr/bin/env python3
"""Build the tiny rotated workspace-icon font from Symbols Nerd Font Mono.

The font keeps only the workspace icons in Let's icon table, once per rotation
frame. The original glyph outlines are derived from Symbols Nerd Font Mono
3.5.1 (see config/waybar/WORKSPACE-TURN-LICENSE.txt). Requires fontTools and
the Nerd Font source package; the generated TTF is committed for runtime use.
"""
import math
from pathlib import Path
import sys

from fontTools import subset
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables._c_m_a_p import CmapSubtable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'config/waybar'))
import workspaces

SOURCE = Path('/usr/share/fonts/TTF/SymbolsNerdFontMono-Regular.ttf')
OUTPUT = ROOT/'config/waybar/workspace-turn.ttf'
FAMILY = 'Let Workspace Turn'


def main():
    source = TTFont(SOURCE)
    source_cmap = source.getBestCmap()
    source_glyphs = source.getGlyphSet()
    source_glyf = source['glyf']
    source_hmtx = source['hmtx']
    glyph_names = []
    for icon in workspaces.TURN_ICONS:
        name = source_cmap.get(ord(icon))
        if not name:
            raise SystemExit(f'Missing workspace icon U+{ord(icon):X} in {SOURCE}')
        glyph_names.append(name)

    # Keep the source metrics/name/license tables but start with an empty glyph set.
    font = TTFont(SOURCE, recalcTimestamp=False)
    options = subset.Options()
    options.name_IDs = ['*']
    options.name_legacy = True
    options.name_languages = ['*']
    options.notdef_outline = True
    options.recalc_bounds = True
    options.recalc_timestamp = False
    options.drop_tables += ['DSIG']
    sub = subset.Subsetter(options)
    sub.populate(glyphs=['.notdef'])
    sub.subset(font)

    order = list(font.getGlyphOrder())
    cmap = {}
    for index, name in enumerate(glyph_names):
        advance, _ = source_hmtx[name]
        glyph = source_glyf[name]
        glyph.recalcBounds(source_glyf)
        center_x = (glyph.xMin + glyph.xMax) / 2.0
        center_y = (glyph.yMin + glyph.yMax) / 2.0
        recording = DecomposingRecordingPen(source_glyphs)
        source_glyphs[name].draw(recording)
        for frame in range(workspaces.TURN_FRAMES):
            # Font coordinates point up; negative angles turn clockwise on screen.
            angle = -math.tau * frame / workspaces.TURN_FRAMES
            cos_a, sin_a = math.cos(angle), math.sin(angle)
            transform = (cos_a, sin_a, -sin_a, cos_a,
                         center_x - cos_a * center_x + sin_a * center_y,
                         center_y - sin_a * center_x - cos_a * center_y)
            pen = TTGlyphPen(None)
            recording.replay(TransformPen(pen, transform))
            rotated = pen.glyph()
            rotated.recalcBounds(font['glyf'])
            glyph_name = f'turn{index:02d}_{frame:02d}'
            order.append(glyph_name)
            font['glyf'][glyph_name] = rotated
            font['hmtx'].metrics[glyph_name] = (advance, getattr(rotated, 'xMin', 0))
            codepoint = workspaces.TURN_BASE + index * workspaces.TURN_FRAMES + frame
            cmap[codepoint] = glyph_name
            # Use the same outlines and metrics at rest, including on machines
            # with an older Symbols Nerd Font missing the CLion glyph.
            if frame == 0:
                cmap[ord(workspaces.TURN_ICONS[index])] = glyph_name

    font.setGlyphOrder(order)
    font['maxp'].numGlyphs = len(order)
    cmap_table = newTable('cmap')
    cmap_table.tableVersion = 0
    subtable = CmapSubtable.newSubtable(12)
    subtable.platformID = 3
    subtable.platEncID = 10
    subtable.language = 0
    subtable.cmap = cmap
    cmap_table.tables = [subtable]
    font['cmap'] = cmap_table

    name_table = font['name']
    for name_id in (1, 2, 3, 4, 6, 16, 17):
        name_table.removeNames(nameID=name_id)
    for name_id, value in ((1, FAMILY), (2, 'Regular'), (3, f'{FAMILY.replace(" ", "")}-Regular'),
                           (4, FAMILY), (6, f'{FAMILY.replace(" ", "")}-Regular'),
                           (16, FAMILY), (17, 'Regular')):
        name_table.setName(value, name_id, 3, 1, 0x409)
        name_table.setName(value, name_id, 1, 0, 0)
    name_table.setName('Derived glyph rotations from Nerd Fonts Symbols 3.5.1', 10, 3, 1, 0x409)
    font['OS/2'].usWeightClass = 400
    font.save(OUTPUT)
    print(f'Wrote {OUTPUT} with {len(glyph_names)} icons x {workspaces.TURN_FRAMES} frames')


if __name__ == '__main__':
    main()
