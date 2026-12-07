#!/usr/bin/env python3
"""Bring a newer TTF from the designer into the UFO source.

The designer still draws in a font editor of their own and sends compiled
TTFs. This script compares a new TTF with the one the UFO was last brought
up to date with (tests/reference/HoaleCursive-Original.ttf) and copies over
only what changed in between:

    python3 sources/ttfupdate.py "Hoale Cursive (7).ttf"

- a glyph that is new in the TTF is added, with a valid AGL name (the TTF's
  own name when the AGL knows it for that code point, as `exclam`, otherwise
  `u131CC`), and put in the glyph order among the code points around it;
- a glyph whose outline or advance changed is redrawn from the TTF;
- every other glyph is left alone, so the repository's own glyphs (the signs
  drawn as components of others, the Latin from Noto Sans) and its edits stay.
Outlines are copied the way sources/ttf2ufo.py did: contours reversed to the
PostScript direction a UFO expects. Glyphs drawn as components of a redrawn
glyph follow it.

The script stops without writing anything if a glyph it would redraw was
edited in the UFO (it no longer matches the old TTF), if the new TTF drops a
glyph or a code point, or if its ligatures changed: those need a person.

Afterwards it replaces the reference TTF with the new one and adds the new
names to tests/reference/glyph-renames.json, so tests/test_shaping.py checks
the build against the new TTF.
"""
import json
import shutil
import sys
from pathlib import Path

import ufoLib2
from fontTools.agl import toUnicode
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
UFO = ROOT / "sources/HoaleCursive-Regular.ufo"
REFERENCE = ROOT / "tests/reference/HoaleCursive-Original.ttf"
RENAMES = ROOT / "tests/reference/glyph-renames.json"


def agl_name(name, codepoint):
    if toUnicode(name) == chr(codepoint):
        return name
    if codepoint <= 0xFFFF:
        return "uni%04X" % codepoint
    return "u%05X" % codepoint


def drawing(font, name):
    """The glyph's advance and its outline as the UFO stores it."""
    pen = RecordingPen()
    font.getGlyphSet()[name].draw(ReverseContourPen(pen))
    return font["hmtx"][name][0], pen.value


def ufo_drawing(glyph):
    pen = RecordingPen()
    glyph.draw(pen)
    return glyph.width, pen.value


def ligatures(font):
    rules = {}
    for lookup in font["GSUB"].table.LookupList.Lookup:
        for sub in lookup.SubTable:
            for first, ligs in sub.ligatures.items():
                for lig in ligs:
                    rules.setdefault(tuple([first] + lig.Component), lig.LigGlyph)
    return rules


def main(new_path):
    old, new = TTFont(REFERENCE), TTFont(new_path)
    renames = json.loads(RENAMES.read_text())
    ufo = ufoLib2.Font.open(UFO)
    old_cmap, new_cmap = old.getBestCmap(), new.getBestCmap()
    problems = []

    dropped = sorted(set(old.getGlyphOrder()) - set(new.getGlyphOrder()))
    if dropped:
        problems.append("glyphs dropped by the new TTF: %s" % dropped)
    for cp in sorted(old_cmap):
        if new_cmap.get(cp) != old_cmap[cp]:
            problems.append("U+%04X is %s in the new TTF, was %s" % (cp, new_cmap.get(cp), old_cmap[cp]))
    if ligatures(old) != ligatures(new):
        problems.append("the ligatures changed")

    added, redrawn = [], []
    codepoints = {}
    for cp, name in new_cmap.items():
        codepoints.setdefault(name, []).append(cp)
    for name in new.getGlyphOrder():
        if name in renames:
            if drawing(old, name) == drawing(new, name):
                continue
            target = renames[name]
            if ufo_drawing(ufo[target]) != drawing(old, name):
                problems.append("%s was edited in the UFO; redraw it by hand" % target)
            redrawn.append((name, target))
        else:
            if name not in codepoints:
                problems.append("new unencoded glyph %s" % name)
                continue
            target = agl_name(name, min(codepoints[name]))
            if target in ufo or target in renames.values():
                problems.append("new glyph %s: the UFO already has %s" % (name, target))
            added.append((name, target))
    if problems:
        print("Nothing written:\n  " + "\n  ".join(problems))
        return 1

    glyph_set = new.getGlyphSet()
    for name, target in added + redrawn:
        glyph = ufo[target] if target in ufo else ufo.newGlyph(target)
        glyph.clearContours()
        glyph.clearComponents()
        glyph.width = new["hmtx"][name][0]
        glyph.unicodes = sorted(codepoints.get(name, []))
        glyph_set[name].draw(ReverseContourPen(glyph.getPen()))

    # New glyphs go in the glyph order before the first glyph with a higher
    # code point.
    order = list(ufo.glyphOrder)
    for name, target in sorted(added, key=lambda a: min(codepoints[a[0]])):
        cp = min(codepoints[name])
        at = next(
            (i for i, g in enumerate(order) if g in ufo and ufo[g].unicodes and min(ufo[g].unicodes) > cp),
            len(order),
        )
        order.insert(at, target)
        renames[name] = target
    ufo.glyphOrder = order
    ufo.save()

    shutil.copyfile(new_path, REFERENCE)
    RENAMES.write_text(json.dumps(renames, indent=1, ensure_ascii=False) + "\n")
    print("added %d: %s" % (len(added), " ".join(t for _, t in added)))
    print("redrawn %d: %s" % (len(redrawn), " ".join(t for _, t in redrawn)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
