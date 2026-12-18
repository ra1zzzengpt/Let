#!/usr/bin/env python3
"""Build the offline Waybar map from DB-IP Lite and public domain Natural Earth.

Usage: python tools/network_atlas.py ip.csv.gz land.geojson countries.geojson
See config/waybar/NETWORK-SOURCES.txt for source URLs and licensing.
"""
import gzip
from ipaddress import ip_address
import json
import lzma
from pathlib import Path
import sys

import cairo

OUT = Path(__file__).resolve().parents[1]/'config/waybar'


def index(source):
    # Each record is one big-endian range start followed by two ISO letters.
    # Check that every range ends immediately before the following record.
    tables = {4:bytearray(), 6:bytearray()}
    cursor = {4:0, 6:0}
    with gzip.open(source, 'rt') as rows:
        for row in rows:
            first, last, code = row.strip().split(',')
            lo, hi = ip_address(first), ip_address(last)
            if (lo.version != hi.version or int(lo) != cursor[lo.version] or hi < lo
                    or not code.isalpha() or len(code) != 2):
                raise ValueError(f'Invalid range starting at {lo}')
            tables[lo.version].extend(lo.packed + code.encode('ascii'))
            cursor[lo.version] = int(hi)+1
    if cursor != {4:2**32, 6:2**128}:
        raise ValueError('Incomplete DB-IP database')
    with lzma.open(OUT/'network-countries.xz', 'wb') as output:
        output.write(len(tables[4]).to_bytes(4, 'big'))
        output.write(tables[4])
        output.write(tables[6])


def atlas(land, countries):
    # Land-only dot mask, with Antarctica clipped for the traffic map.
    w, h = 216, 90
    mask = cairo.ImageSurface(cairo.FORMAT_A8, w, h)
    cr = cairo.Context(mask)
    cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    cr.scale(w/360, h/150)
    for feature in json.loads(Path(land).read_bytes())['features']:
        for ring in feature['geometry']['coordinates']:
            for lon, lat in ring:
                cr.line_to(lon+180, 90-lat)
            cr.close_path()
            cr.new_sub_path()
        cr.fill()
    pixels = mask.get_data()
    dots = [''.join('#' if pixels[y*mask.get_stride()+x] > 94 else ' ' for x in range(w)) for y in range(h)]
    points = {}
    for feature in json.loads(Path(countries).read_bytes())['features']:
        data = feature['properties']
        code = data['ISO_A2_EH']
        if len(code) == 2:
            points.setdefault(code, [data['NAME'], round(data['LABEL_X'], 2), round(data['LABEL_Y'], 2)])
    # Territories not labelled individually in Natural Earth admin-0.
    points.update(RE=['Réunion',55.5,-21.1], CC=['Cocos Islands',96.8,-12.1], TK=['Tokelau',-171.8,-9.2],
                  SJ=['Svalbard',16,78], GF=['French Guiana',-53,4], BV=['Bouvet Island',3.4,-54.4],
                  YT=['Mayotte',45.2,-12.8], MQ=['Martinique',-61,14.6], GP=['Guadeloupe',-61.5,16.2],
                  CX=['Christmas Island',105.6,-10.5], BQ=['Caribbean Netherlands',-68.3,12.2])
    points['US'][0] = 'United States'
    (OUT/'network-atlas.json').write_text(json.dumps(dict(dots=dots, countries=points),
                                                     ensure_ascii=False, sort_keys=True, indent=2)+'\n')


if __name__ == '__main__':
    atlas(*sys.argv[2:])
    index(sys.argv[1])
