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
- ligatures are matched by the signs they join, not by glyph name (the
  designer's editor renumbers its `___12` names): a ligature the TTF no longer
  has loses its rule in features.fea, and its glyph is deleted unless another
  rule (the repository's own joins included) still uses it; a new ligature
  gets a glyph named after its signs and a rule at the end of the lookup;
- every other glyph is left alone, so the repository's own glyphs (the signs
  drawn as components of others, the Latin from Noto Sans) and its edits stay.
Outlines are copied the way sources/ttf2ufo.py did: contours reversed to the
PostScript direction a UFO expects. Glyphs drawn as components of a redrawn
glyph follow it, and a plain copy of it also takes its new advance.

The script stops without writing anything if a glyph it would redraw was
edited in the UFO (it no longer matches the old TTF, and is not one that
sources/cleanoutlines.py cleaned from it), if the new TTF drops a
code point, or if it has a new glyph that is neither encoded nor a ligature:
those need a person.

Afterwards it replaces the reference TTF with the new one and rewrites
tests/reference/glyph-renames.json for the new TTF's glyph names, so
tests/test_shaping.py checks the build against the new TTF.

A redrawn glyph comes in as the designer drew it, so it leaves
sources/cleaned-glyphs.json: build, then run sources/cleanoutlines.py again
to clean what fontspector would warn about in the new glyphs.

With --keep-dropped, what the new TTF no longer has stays in the UFO: a
code point it drops is kept as the UFO draws it, and a ligature it drops
keeps its rule and glyph. Only additions and redrawings come in:

    python3 sources/ttfupdate.py --keep-dropped "Hoale Cursive (11).ttf"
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cleanoutlines  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
UFO = ROOT / "sources/HoaleEgyptianHieratic-Regular.ufo"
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


def cleaned_from(record, glyph, old_drawing):
    """True if the UFO glyph is sources/cleanoutlines.py's cleaning of the
    old TTF's drawing, untouched since."""
    width, value = old_drawing
    return (
        record is not None
        and glyph.width == width
        and record["from"] == cleanoutlines.digest(value)
        and record["to"] == cleanoutlines.digest(ufo_drawing(glyph)[1])
    )


def ligatures(font):
    """{sequence of code points: ligature glyph name}."""
    reverse = {name: cp for cp, name in font.getBestCmap().items()}
    rules = {}
    for lookup in font["GSUB"].table.LookupList.Lookup:
        for sub in lookup.SubTable:
            for first, ligs in sub.ligatures.items():
                for lig in ligs:
                    sequence = tuple(reverse[g] for g in [first] + lig.Component)
                    rules.setdefault(sequence, lig.LigGlyph)
    return rules


def rule(sequence, glyph_names, lig):
    return "    sub %s by %s;" % (" ".join(glyph_names[cp] for cp in sequence), lig)


def main(new_path, keep_dropped=False):
    old, new = TTFont(REFERENCE), TTFont(new_path)
    renames = json.loads(RENAMES.read_text())
    ufo = ufoLib2.Font.open(UFO)
    features = ufo.features.text
    old_cmap, new_cmap = old.getBestCmap(), new.getBestCmap()
    old_ligs, new_ligs = ligatures(old), ligatures(new)
    cleaned = json.loads(cleanoutlines.CLEANED.read_text()) if cleanoutlines.CLEANED.exists() else {}
    problems = []

    for cp in sorted(old_cmap):
        if cp not in new_cmap and not keep_dropped:
            problems.append("U+%04X is gone from the new TTF" % cp)

    # Each glyph of the new TTF and its counterpart in the old one.
    counterpart = {".notdef": ".notdef"}
    for cp, name in new_cmap.items():
        if cp in old_cmap:
            counterpart[name] = old_cmap[cp]
    for sequence, name in new_ligs.items():
        if sequence in old_ligs:
            counterpart.setdefault(name, old_ligs[sequence])
    ufo_name = {cp: renames[name] for cp, name in old_cmap.items()}

    codepoints = {}
    for cp, name in new_cmap.items():
        codepoints.setdefault(name, []).append(cp)
    lig_glyphs = set(new_ligs.values())
    dropped_lig_glyphs = {g for s, g in old_ligs.items() if s not in new_ligs}
    # Glyphs of the old TTF that are neither encoded nor a ligature there:
    # leftovers of ligatures that an earlier TTF dropped (version 11's Z2).
    old_leftovers = set(old.getGlyphOrder()) - set(old_cmap.values()) - set(old_ligs.values())
    added, redrawn, new_names = [], [], {}
    for name in new.getGlyphOrder():
        if name in counterpart:
            old_name = counterpart[name]
            target = renames[old_name]
            new_names[name] = target
            if drawing(old, old_name) == drawing(new, name):
                continue
            if ufo_drawing(ufo[target]) != drawing(old, old_name) and not cleaned_from(
                cleaned.get(target), ufo[target], drawing(old, old_name)
            ):
                problems.append("%s was edited in the UFO; redraw it by hand" % target)
            redrawn.append((name, target))
        elif name in codepoints:
            target = agl_name(name, min(codepoints[name]))
            if target in ufo:
                problems.append("new glyph %s: the UFO already has %s" % (name, target))
            added.append((name, target))
            new_names[name] = target
            for cp in codepoints[name]:
                ufo_name[cp] = target
        elif keep_dropped and name in dropped_lig_glyphs:
            continue  # left over in the TTF from a ligature it dropped; the UFO keeps its own
        elif (
            keep_dropped
            and name in old_leftovers
            and drawing(old, name) == drawing(new, name)
        ):
            continue  # still left over from a ligature an earlier TTF dropped, unchanged
        elif name not in lig_glyphs:
            problems.append("new glyph %s is neither encoded nor a ligature" % name)

    # Ligatures the new TTF dropped or added, as rules of features.fea.
    removed_rules, added_rules = [], []
    for sequence in old_ligs:
        if sequence not in new_ligs and not keep_dropped:
            line = rule(sequence, ufo_name, renames[old_ligs[sequence]])
            if line + "\n" not in features:
                problems.append("no rule %r in features.fea" % line.strip())
            removed_rules.append(line)
    for sequence, name in new_ligs.items():
        if sequence not in old_ligs:
            if name not in new_names:
                target = "_".join(ufo_name[cp] for cp in sequence)
                if target in ufo:
                    problems.append("new ligature %s: the UFO already has it" % target)
                added.append((name, target))
                new_names[name] = target
            added_rules.append(rule(sequence, ufo_name, new_names[name]))
    if problems:
        print("Nothing written:\n  " + "\n  ".join(problems))
        return 1

    # Copies: glyphs that are one component of a redrawn glyph, unmoved and as
    # wide as it. They take its new advance too.
    copies = [
        (g, g.components[0].baseGlyph)
        for g in ufo
        if len(g.components) == 1
        and not len(g)
        and tuple(g.components[0].transformation) == (1, 0, 0, 1, 0, 0)
        and g.components[0].baseGlyph in {t for _, t in redrawn}
        and g.width == ufo[g.components[0].baseGlyph].width
    ]

    glyph_set = new.getGlyphSet()
    for name, target in added + redrawn:
        glyph = ufo[target] if target in ufo else ufo.newGlyph(target)
        glyph.clearContours()
        glyph.clearComponents()
        glyph.width = new["hmtx"][name][0]
        glyph.unicodes = sorted(codepoints.get(name, []))
        glyph_set[name].draw(ReverseContourPen(glyph.getPen()))
    for glyph, base in copies:
        glyph.width = ufo[base].width

    for line in removed_rules:
        features = features.replace(line + "\n", "", 1)
    end = "} hieratic_ligatures;"
    features = features.replace(end, "".join(l + "\n" for l in added_rules) + end, 1)
    ufo.features.text = features

    # A ligature glyph no rule uses any more, and nothing draws as a
    # component, is deleted.
    used = set()
    for line in features.splitlines():
        if line.strip().startswith("sub "):
            used.update(line.replace(";", " ").split())
    components = {c.baseGlyph for g in ufo for c in g.components}
    deleted = sorted(
        {renames[old_ligs[s]] for s in old_ligs if s not in new_ligs} - used - components
    )
    for name in deleted:
        del ufo[name]

    # New glyphs go in the glyph order before the first glyph with a higher
    # code point; new ligatures go at the end.
    order = [g for g in ufo.glyphOrder if g not in deleted]
    for name, target in sorted(added, key=lambda a: min(codepoints.get(a[0], [1 << 21]))):
        cp = min(codepoints.get(name, [1 << 21]))
        at = next(
            (i for i, g in enumerate(order) if g in ufo and ufo[g].unicodes and min(ufo[g].unicodes) > cp),
            len(order),
        )
        order.insert(at, target)
    ufo.glyphOrder = order
    ufo.save()

    for name in [t for _, t in redrawn] + deleted:
        cleaned.pop(name, None)
    cleanoutlines.CLEANED.write_text(json.dumps(dict(sorted(cleaned.items())), indent=1) + "\n")

    shutil.copyfile(new_path, REFERENCE)
    RENAMES.write_text(json.dumps(new_names, indent=1, ensure_ascii=False) + "\n")
    print("added %d: %s" % (len(added), " ".join(t for _, t in added)))
    print("redrawn %d: %s" % (len(redrawn), " ".join(t for _, t in redrawn)))
    print("ligature rules removed %d, added %d" % (len(removed_rules), len(added_rules)))
    print("glyphs deleted %d: %s" % (len(deleted), " ".join(deleted)))
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    keep = "--keep-dropped" in args
    sys.exit(main(next(a for a in args if a != "--keep-dropped"), keep_dropped=keep))
