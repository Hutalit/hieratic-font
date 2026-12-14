#!/usr/bin/env python3
"""Check that the built font shapes exactly like the original TTF.

The repository's source was recovered from the designer's TTF and is kept up
to date with the designer's newer versions by sources/ttfupdate.py, which also replaces
the reference (tests/reference/HoaleCursive-Original.ttf). This test shapes the
same texts
with HarfBuzz in both fonts and compares, glyph by glyph, the glyph name (after
the renames in tests/reference/glyph-renames.json), the cluster, the advance
and the offsets. Texts:

- every character the original maps, alone and between two spaces;
- every ligature sequence of the original's GSUB, alone, with each mapped
  sign before and after it, and with a space or ZWNJ inside it;
- every pair of signs that occur in a ligature, both orders;
- random runs of the ligature signs and of all mapped characters;
each under HarfBuzz's own script guess and forced to Egyptian Hieroglyphs,
Latin and the default script, left to right and right to left, and with the
`clig` feature switched off; always with `calt` (the repository's two-sign
stacking) switched off.

When the font is redesigned on purpose, this test is expected to fail; update
the reference TTF together with that change. Spacing the repository changes
on purpose is listed in RESPACED (glyph: extra advance width), and the
expected advance of those glyphs is adjusted by it.

    python3 tests/test_shaping.py [built.ttf]
"""
import json
import random
import sys
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent

# Glyphs the repository respaces on purpose, with the advance width it adds:
# plus and equal are widened (and centred) to 586, the width of the other
# math signs from Noto Sans (fontspector math_signs_width).
RESPACED = {"plus": 48, "equal": 12}
ORIGINAL = ROOT / "tests/reference/HoaleCursive-Original.ttf"
BUILT = ROOT / "fonts/ttf/HoaleEgyptianHieratic-Regular.ttf"
RENAMES = ROOT / "tests/reference/glyph-renames.json"


class Shaper:
    def __init__(self, path):
        blob = hb.Blob.from_file_path(str(path))
        self.font = hb.Font(hb.Face(blob))
        self.names = TTFont(path).getGlyphOrder()

    def shape(self, text, script=None, direction=None, features=None):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        if script:
            buf.script = script
        if direction:
            buf.direction = direction
        hb.shape(self.font, buf, features or {})
        return [
            (self.names[i.codepoint], i.cluster, p.x_advance, p.y_advance, p.x_offset, p.y_offset)
            for i, p in zip(buf.glyph_infos, buf.glyph_positions)
        ]


def texts(original):
    cmap = original.getBestCmap()
    chars = [chr(c) for c in sorted(cmap) if c > 0x20]
    reverse = {}
    for cp, name in cmap.items():
        reverse.setdefault(name, chr(cp))
    sequences = []
    for lookup in original["GSUB"].table.LookupList.Lookup:
        for sub in lookup.SubTable:
            for first, ligs in sub.ligatures.items():
                for lig in ligs:
                    sequences.append("".join(reverse[g] for g in [first] + lig.Component))
    sequences = sorted(set(sequences))
    lig_chars = sorted({c for s in sequences for c in s})

    out = []
    for c in chars:
        out += [c, " %s " % c]
    for s in sequences:
        out.append(s)
        out += [c + s for c in chars] + [s + c for c in chars]
        for i in range(1, len(s)):
            out += [s[:i] + " " + s[i:], s[:i] + "‌" + s[i:]]
        out.append(s + s)
    out += [a + b for a in lig_chars for b in lig_chars]
    rng = random.Random(1)
    for _ in range(3000):
        out.append("".join(rng.choice(lig_chars) for _ in range(rng.randint(2, 12))))
    for _ in range(1000):
        out.append("".join(rng.choice(chars + [" "]) for _ in range(rng.randint(2, 20))))
    return out


def main(built=BUILT):
    original = TTFont(ORIGINAL)
    renames = json.loads(RENAMES.read_text())
    old, new = Shaper(ORIGINAL), Shaper(built)
    # Two-sign stacking (feature calt, sources/stacking.py) is the
    # repository's own and is checked by tests/test_stacking.py; it is off
    # here, where the font is compared with the designer's.
    settings = [
        {},
        {"script": "Egyp"},
        {"script": "Latn"},
        {"script": "Zyyy"},
        {"direction": "rtl"},
        {"features": {"clig": False}},
    ]
    for setting in settings:
        setting["features"] = {**setting.get("features", {}), "calt": False}
    corpus = texts(original)
    compared = differences = 0
    for text in corpus:
        for setting in settings:
            a = [
                (renames[g[0]], g[1], g[2] + RESPACED.get(renames[g[0]], 0)) + g[3:]
                for g in old.shape(text, **setting)
            ]
            b = new.shape(text, **setting)
            compared += 1
            if a != b:
                differences += 1
                if differences <= 20:
                    print("DIFF %r %s\n  original: %s\n  built:    %s" % (text, setting, a, b))
    print("%d texts x %d settings = %d runs compared, %d differ" % (len(corpus), len(settings), compared, differences))
    return 1 if differences else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
