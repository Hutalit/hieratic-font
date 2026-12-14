#!/usr/bin/env python3
"""One-off import of the original Hoale Cursive TTF into an editable UFO.

The font was first published only as a compiled TTF. This script recovers the
source that the repository now builds from:

    python3 sources/ttf2ufo.py tests/reference/HoaleCursive-Original.ttf \
        sources/HoaleEgyptianHieratic-Regular.ufo

It is kept for provenance only. The UFO is the hand-edited source from now on;
do not rerun this over it.

That reference TTF has since been replaced by newer versions from the
designer (see sources/ttfupdate.py); the one imported here is in the git
history, at commit 3361c76.

What it does:
- copies every glyph's outline and advance (contours are reversed to the
  PostScript direction a UFO expects; fontmake reverses them back for the TTF);
- renames glyphs to valid AGL names: `u1300a` becomes `u1300A`, and the
  unnamed ligature glyphs (`___73`, `____14`) are named after the signs they
  replace (`u1320E_u1308B`);
- writes the single GSUB `clig` lookup as `features.fea`, in the original
  rule order, dropping exact duplicate rules;
- drops the GPOS `kern` feature and the legacy `kern` table, which were both
  empty in the original.
The rename table is saved as `tests/reference/glyph-renames.json`, so the
shaping test can compare the new font with the original.
"""
import json
import sys
from collections import OrderedDict
from pathlib import Path

import ufoLib2
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.ttLib import TTFont


def agl_name(codepoint):
    if codepoint <= 0xFFFF:
        return "uni%04X" % codepoint
    return "u%05X" % codepoint


def main(ttf_path, ufo_path):
    font = TTFont(ttf_path)
    cmap = font.getBestCmap()
    glyph_order = font.getGlyphOrder()

    # Encoded glyphs get the standard name for their code point.
    unicodes = {}
    for cp, name in cmap.items():
        unicodes.setdefault(name, []).append(cp)
    renames = {}
    special = {".notdef": ".notdef", ".null": "uni0000", "nonmarkingreturn": "uni000D", "space": "space"}
    for name in glyph_order:
        if name in special:
            renames[name] = special[name]
        elif name in unicodes:
            renames[name] = agl_name(min(unicodes[name]))

    # Ligature rules, in the order the original lookup lists them.
    gsub = font["GSUB"].table
    assert len(gsub.LookupList.Lookup) == 1
    lookup = gsub.LookupList.Lookup[0]
    assert lookup.LookupType == 4 and lookup.LookupFlag == 0
    rules = OrderedDict()
    for subtable in lookup.SubTable:
        for first, ligatures in subtable.ligatures.items():
            for lig in ligatures:
                sequence = tuple([first] + lig.Component)
                if sequence in rules:
                    assert rules[sequence] == lig.LigGlyph
                    continue
                rules[sequence] = lig.LigGlyph

    # Unencoded ligature glyphs are named after the first sequence they replace.
    for sequence, lig in rules.items():
        if lig not in renames:
            renames[lig] = "_".join(renames[g] for g in sequence)
    missing = [g for g in glyph_order if g not in renames]
    assert not missing, missing
    assert len(set(renames.values())) == len(renames), "glyph names collide"

    # Empty positioning tables: nothing to carry over.
    if "GPOS" in font:
        for lk in font["GPOS"].table.LookupList.Lookup:
            assert lk.SubTableCount == 0 or all(
                getattr(st, "ExtSubTable", st).Format is None for st in lk.SubTable
            ), "GPOS is not empty"
    if "kern" in font:
        assert all(not st.kernTable for st in font["kern"].kernTables), "kern is not empty"

    ufo = ufoLib2.Font()
    glyph_set = font.getGlyphSet()
    hmtx = font["hmtx"]
    for name in glyph_order:
        new = renames[name]
        glyph = ufo.newGlyph(new)
        glyph.width = hmtx[name][0]
        glyph.unicodes = sorted(unicodes.get(name, []))
        glyph_set[name].draw(ReverseContourPen(glyph.getPen()))
    ufo.glyphOrder = [renames[g] for g in glyph_order]

    head, hhea, os2, post = font["head"], font["hhea"], font["OS/2"], font["post"]
    info = ufo.info
    info.familyName = "Hoale Egyptian Hieratic"
    info.styleName = "Regular"
    info.styleMapFamilyName = "Hoale Egyptian Hieratic"
    info.styleMapStyleName = "regular"
    info.versionMajor = 1
    info.versionMinor = 0
    info.unitsPerEm = head.unitsPerEm
    info.ascender = hhea.ascent
    info.descender = hhea.descent
    info.xHeight = os2.sxHeight
    info.capHeight = os2.sCapHeight
    info.italicAngle = 0
    info.postscriptUnderlinePosition = post.underlinePosition
    info.postscriptUnderlineThickness = post.underlineThickness
    info.openTypeHheaAscender = hhea.ascent
    info.openTypeHheaDescender = hhea.descent
    info.openTypeHheaLineGap = hhea.lineGap
    info.openTypeOS2TypoAscender = os2.sTypoAscender
    info.openTypeOS2TypoDescender = os2.sTypoDescender
    info.openTypeOS2TypoLineGap = os2.sTypoLineGap
    info.openTypeOS2WinAscent = os2.usWinAscent
    info.openTypeOS2WinDescent = os2.usWinDescent
    info.openTypeOS2WeightClass = os2.usWeightClass
    info.openTypeOS2WidthClass = os2.usWidthClass
    info.openTypeOS2Type = []

    lines = [
        "# Imported from the original Hoale Cursive TTF by sources/ttf2ufo.py.",
        "# The only layout of the font: hand-made ligatures of hieratic sign",
        "# groups, in the order of the original lookup.",
        "",
        "languagesystem DFLT dflt;",
        "languagesystem latn dflt;",
        "",
        "lookup hieratic_ligatures {",
    ]
    for sequence, lig in rules.items():
        lines.append("    sub %s by %s;" % (" ".join(renames[g] for g in sequence), renames[lig]))
    lines += ["} hieratic_ligatures;", "", "feature clig {", "    lookup hieratic_ligatures;", "} clig;", ""]
    ufo.features.text = "\n".join(lines)

    ufo.save(ufo_path, overwrite=True)
    Path("tests/reference").mkdir(parents=True, exist_ok=True)
    Path("tests/reference/glyph-renames.json").write_text(
        json.dumps(renames, indent=1, ensure_ascii=False) + "\n"
    )
    print("%d glyphs, %d ligature rules -> %s" % (len(glyph_order), len(rules), ufo_path))


if __name__ == "__main__":
    main(*sys.argv[1:3])
