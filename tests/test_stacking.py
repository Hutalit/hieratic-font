#!/usr/bin/env python3
"""Check the two-sign stacking of the built font (sources/stacking.py).

The rule, from sources/stacking.txt: the hand-drawn groups come first; then,
reading from the start, a sign takes the next sign into one block when the
two stack (both half-block, or one half-block and one partner sign that fit
at full size), the first above the second, and the reading goes on after
the block. This test models that rule on the font's own shaping with `calt`
off (groups only) and checks the font with `calt` on against the model:

- every two listed signs, in both orders;
- each listed sign between two others and after a ZWNJ;
- random runs of listed signs mixed with other signs, spaces and ZWNJs;
- in a block, the first sign stands above the second, both inside one
  advance, and nothing stacks with `calt` off.

    python3 tests/test_stacking.py [built.ttf]
"""
import random
import sys
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "sources"))
import stacking  # noqa: E402

BUILT = ROOT / "fonts/ttf/HoaleEgyptianHieratic-Regular.ttf"
ZWNJ = "‌"


def main(built=BUILT):
    font = hb.Font(hb.Face(hb.Blob.from_file_path(str(built))))
    tt = TTFont(built)
    names = tt.getGlyphOrder()
    cmap = tt.getBestCmap()
    lone = {name: cp for cp, name in cmap.items()}
    lists = stacking.read_list()
    half, partners = lists["half-block"], lists["partners"]
    listed = half + partners

    def shape(text, calt=True):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(font, buf, {"calt": calt})
        return [(names[i.codepoint], p.x_advance, p.x_offset, p.y_offset)
                for i, p in zip(buf.glyph_infos, buf.glyph_positions)]

    def stacks(a, b):
        """The size two lone signs stack at, from the font's own GSUB, or
        None: shaped alone with calt on, they come out as stack glyphs."""
        got = shape(chr(a) + chr(b))
        if len(got) == 2 and ".st" in got[0][0]:
            return int(got[0][0].split(".st")[1])
        return None

    rule = stacking.pairs(_signs(), half, partners)  # the rule, on the UFO's measurements
    pair_size = {}
    problems = []
    for a in listed:
        for b in listed:
            groups = shape(chr(a) + chr(b), calt=False)
            got = shape(chr(a) + chr(b))
            if len(groups) == 1:  # a hand-drawn group: it stays
                if got != groups:
                    problems.append("group %s%s became %s" % (chr(a), chr(b), got))
                continue
            size = stacks(a, b)
            expected = rule.get((a, b))
            if size != expected:
                problems.append("%s%s: stacked at %s, expected %s" % (chr(a), chr(b), size, expected))
                continue
            if size:
                pair_size[(a, b)] = size
                (na, adv_a, _, ya), (nb, adv_b, _, yb) = got
                if adv_a != 0 or adv_b <= 0 or ya <= yb:
                    problems.append("%s%s: not one block, first above (%s)" % (chr(a), chr(b), got))
            elif got != groups:
                problems.append("%s%s should not stack: %s" % (chr(a), chr(b), got))

    def model(text):
        """The expected glyph names: the groups (calt off), then the pairs."""
        base = [g[0] for g in shape(text, calt=False)]
        out, i = [], 0
        while i < len(base):
            a, b = lone.get(base[i]), lone.get(base[i + 1]) if i + 1 < len(base) else None
            size = pair_size.get((a, b))
            if size:
                out += ["%s.st%d" % (base[i], size), "%s.st%d" % (base[i + 1], size)]
                i += 2
            else:
                out.append(base[i])
                i += 1
        return out

    others = [c for c in sorted(cmap) if 0x13000 <= c < 0x13430 and c not in listed]
    rng = random.Random(14)
    texts = []
    for c in listed:
        texts += [chr(listed[0]) + chr(c) + chr(listed[-1]), chr(c) + ZWNJ + chr(listed[1]),
                  chr(c) * 3, chr(c) * 4]
    pool = [chr(c) for c in listed] * 4 + [chr(c) for c in others] + [" ", ZWNJ]
    texts += ["".join(rng.choice(pool) for _ in range(rng.randint(2, 14))) for _ in range(5000)]
    for text in texts:
        got = [g[0] for g in shape(text)]
        if got != model(text):
            problems.append("%r: %s, expected %s" % (text, got, model(text)))
    for text in texts[:500]:
        if any(".st" in g[0] for g in shape(text, calt=False)):
            problems.append("%r stacks with calt off" % text)

    for p in problems[:20]:
        print(p)
    print("%d stacking pairs, %d texts checked, %d problems" % (len(pair_size), len(texts), len(problems)))
    return 1 if problems else 0


_cache = []


def _signs():
    """The measurements sources/stacking.py takes from the UFO."""
    if not _cache:
        import ufoLib2
        from fontTools.pens.boundsPen import BoundsPen
        ufo = ufoLib2.Font.open(stacking.UFO)
        by_cp = {cp: g.name for g in ufo for cp in g.unicodes if not stacking.SUFFIX.search(g.name)}
        lists = stacking.read_list()
        signs = {}
        for c in lists["half-block"] + lists["partners"]:
            pen = BoundsPen(ufo)
            ufo[by_cp[c]].draw(pen)
            x0, y0, x1, y1 = pen.bounds
            signs[c] = {"height": y1 - y0}
        _cache.append(signs)
    return _cache[0]


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
