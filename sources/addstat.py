#!/usr/bin/env python3
"""Add a STAT table to the static Hoale Egyptian Hieratic TTF.

    python3 sources/addstat.py in.ttf out.ttf

Run by gftools builder as a postCompile step (sources/config.yaml), since the
builder makes STAT tables for variable fonts only. The font has one style, so
the table has one value per axis: Weight 400 "Regular" (linked to 700, as
Google Fonts' gftools-gen-stat writes it) and Italic 0 "Roman" (linked to 1),
both elidable, with "Regular" (name ID 2) as the elided fallback name.
"""
import sys

from fontTools.otlLib.builder import buildStatTable
from fontTools.ttLib import TTFont

ELIDABLE = 0x2


def main(src, dst):
    font = TTFont(src)
    buildStatTable(
        font,
        [
            {"tag": "wght", "name": "Weight",
             "values": [{"value": 400, "name": "Regular", "flags": ELIDABLE, "linkedValue": 700}]},
            {"tag": "ital", "name": "Italic",
             "values": [{"value": 0, "name": "Roman", "flags": ELIDABLE, "linkedValue": 1}]},
        ],
        elidedFallbackName=2,
        macNames=False,
    )
    font.save(dst)


if __name__ == "__main__":
    main(*sys.argv[1:3])
