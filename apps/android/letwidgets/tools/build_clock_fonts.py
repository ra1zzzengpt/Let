#!/usr/bin/env python3
"""Rebuild bundled clock fonts from the recorded Inter source (requires fonttools).
Normal APK builds use the committed TTFs and do not need fonttools or network.
Usage: python tools/build_clock_fonts.py /path/to/Inter-variable.ttf
"""
import copy
import hashlib
from pathlib import Path
import sys
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphCoordinates
from fontTools.ttLib.tables.ttProgram import Program
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parents[1]
FACTORS = (1, 1.5, 2, 3, 4, 6, 8, 12)
SOURCE_SHA256 = '29160a80ff49ddcab2c97711247e08b1fab27a484a329ce8b813d820dc559031'

def stretch_y(y, cap, factor, name=""):
    # Extend the spaces between top/middle/bottom strokes. Preserve the stroke
    # bands and terminal curves rather than multiplying every stroke's thickness.
    extra = cap * (factor - 1)
    t = y / cap
    if name.startswith('four'):
        if t <= .12: shift = 0
        elif t < .245: shift = (t-.12)/.125*.32
        elif t <= .36: shift = .32
        elif t < .84: shift = .32+(t-.36)/.48*.68
        else: shift = 1
    elif name.startswith('one'):
        shift = max(0, min(1, (t-.1)/.63))
    elif t <= .18: shift = 0
    elif t < .40: shift = (t - .18) / .22 * .5
    elif t <= .60: shift = .5
    elif t < .82: shift = .5 + (t - .60) / .22 * .5
    else: shift = 1
    return round(y + extra * shift)

def build(source, weight=300, output_root=ROOT):
    if hashlib.sha256(source.read_bytes()).hexdigest() != SOURCE_SHA256:
        raise ValueError('Unexpected Inter source; use the version recorded in app/THIRD_PARTY_NOTICES.md')
    base = instantiateVariableFont(TTFont(source), {'wght': weight, 'opsz': 32}, inplace=True)
    options = subset.Options()
    options.layout_features = ['tnum', 'cv02']
    options.hinting = False
    options.name_IDs = ['*']
    options.name_languages = ['*']
    sub = subset.Subsetter(options=options)
    sub.populate(text='0123456789: ')
    sub.subset(base)
    # Flatten composites once; all height masters retain the same glyph advance widths.
    for name in base.getGlyphOrder():
        old = base['glyf'][name]
        if old.numberOfContours == 0: continue
        coords, ends, flags = old.getCoordinates(base['glyf'])
        new = Glyph(); new.numberOfContours = len(ends)
        new.coordinates = GlyphCoordinates(coords); new.endPtsOfContours = ends; new.flags = flags
        new.program = Program(); new.program.fromBytecode([])
        base['glyf'][name] = new
    cap = base['OS/2'].sCapHeight
    for name in base.getGlyphOrder():
        if name == 'one.tf':
            glyph = copy.deepcopy(base['glyf']['one'])
            shift = round((base['hmtx'][name][0] - base['hmtx']['one'][0])/2)
            glyph.coordinates = GlyphCoordinates((x+shift,y) for x,y in glyph.coordinates)
            glyph.recalcBounds(base['glyf']);base['glyf'][name] = glyph
        if name in ('four', 'four.tf') and name+'.ss01' in base['glyf']:
            base['glyf'][name] = copy.deepcopy(base['glyf'][name+'.ss01'])
        if name.startswith('colon'):
            glyph=base['glyf'][name];start=0
            # Time punctuation sits at 35%/65% of cap height, with small round dots.
            for end in glyph.endPtsOfContours:
                points=glyph.coordinates[start:end+1]
                cx=(min(x for x,y in points)+max(x for x,y in points))/2
                cy=(min(y for x,y in points)+max(y for x,y in points))/2
                center=cap*(.35 if cy<cap*.3 else .65)
                for index in range(start,end+1):
                    x,y=glyph.coordinates[index];glyph.coordinates[index]=(round(cx+(x-cx)*.6),round(center+(y-cy)*.6))
                start=end+1
            glyph.recalcBounds(base['glyf'])
    for factor in FACTORS:
        font = copy.deepcopy(base)
        for name in font.getGlyphOrder():
            glyph = font['glyf'][name]
            if glyph.numberOfContours > 0:
                if name.startswith('colon'):
                    start=0
                    for end in glyph.endPtsOfContours:
                        center=sum(y for x,y in glyph.coordinates[start:end+1])/(end-start+1)
                        shift=round(center*(factor-1))
                        for index in range(start,end+1):
                            x,y=glyph.coordinates[index];glyph.coordinates[index]=(x,y+shift)
                        start=end+1
                else:
                    glyph.coordinates = GlyphCoordinates((x, stretch_y(y, cap, factor, name)) for x, y in glyph.coordinates)
                glyph.recalcBounds(font['glyf'])
                font['hmtx'][name] = (font['hmtx'][name][0], glyph.xMin)
        glyphs = [g for g in font['glyf'].glyphs.values() if g.numberOfContours > 0]
        top = max(g.yMax for g in glyphs); bottom = min(g.yMin for g in glyphs)
        ascent = top + round(cap * .025); descent = bottom - round(cap * .025)
        font['hhea'].ascent = ascent; font['hhea'].descent = descent; font['hhea'].lineGap = 0
        os2 = font['OS/2']; os2.sTypoAscender = ascent; os2.sTypoDescender = descent; os2.sTypoLineGap = 0
        os2.usWinAscent = ascent; os2.usWinDescent = -descent; os2.sCapHeight = round(cap * factor)
        os2.fsSelection |= 1 << 7  # use these explicit typographic metrics
        tag = str(round(factor * 100)); family = 'Let Display ' + tag + (f' W{weight}' if weight != 300 else '')
        for name_id, value in {1:family,2:'Light',3:'LetDisplay-'+tag+'-Light-1.0',
                               4:family+' Light',6:'LetDisplay'+tag+'-Light',16:family,17:'Light'}.items():
            font['name'].removeNames(nameID=name_id)
            font['name'].setName(value,name_id,3,1,0x409)
        # Deterministic output; do not use the wall-clock build time.
        font.recalcTimestamp = False
        font.save(output_root/'app/src/main/res/font'/('clock_display_'+tag+'.ttf'))
    print('Built', len(FACTORS), 'Let Display height masters')

if __name__ == '__main__':
    build(Path(sys.argv[1]))
