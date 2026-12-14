#!/usr/bin/env python3
"""Clean the UFO glyphs whose built outline fontspector warns about.

    python3 sources/cleanoutlines.py [--dry-run] [built.ttf] [glyph ...]

The designer's TTFs carry leftovers of their editor: contours that are a
single point or a line, segments drawn twice over. And the build removes
overlaps with skia-pathops, whose output is rounded to whole units afterwards;
for some glyphs that rounding brings back an overlap a unit wide. fontspector
reports these as outline_direction ("a path with no bounds"),
overlapping_path_segments and overlaps_bit.

This script looks for them in the built font (fonts/ttf by default) with the
same tests fontspector uses, and cleans those glyphs in the UFO: contours with
no area are dropped, overlaps are removed and the result is rounded, and
degenerate segments are dropped, until the outline passes. Glyphs named on
the command line are cleaned too (the overlap test here is a close stand-in
for fontspector's, not an exact one, so a glyph it misses can be named).
Lines a few units off vertical or horizontal (outline_semi_vertical) are made
straight in the glyphs it cleans. Every other glyph is left as it is,
overlapping strokes included, so the designer's drawing stays editable.

Each cleaned glyph is recorded in sources/cleaned-glyphs.json with digests of
the designer's drawing it replaced and of the cleaned one, so
sources/ttfupdate.py can still tell an untouched glyph from one edited by
hand. After a new version from the designer is
imported, build and run this script again.

Composite glyphs are not touched: the ones whose components overlap are
decomposed in the build, before overlaps are removed (the
com.github.googlei18n.ufo2ft.filters key of the UFO's lib.plist).
"""
import hashlib
import json
import sys
from pathlib import Path

import pathops
from fontTools.misc.bezierTools import segmentSegmentIntersections
from fontTools.pens.basePen import decomposeQuadraticSegment
from fontTools.pens.recordingPen import DecomposingRecordingPen, RecordingPen

ROOT = Path(__file__).resolve().parent.parent
UFO = ROOT / "sources/HoaleEgyptianHieratic-Regular.ufo"
BUILT = ROOT / "fonts/ttf/HoaleEgyptianHieratic-Regular.ttf"
CLEANED = ROOT / "sources/cleaned-glyphs.json"

# outline_semi_vertical: a line this many units or fewer off straight, and at
# least SEMI_MIN_LENGTH long, is made straight.
SEMI_MAX_OFF = 3
SEMI_MIN_LENGTH = 100
# A contour enclosing less than this (square units) is a sliver left by the
# editor, and is dropped.
SLIVER_AREA = 10
# A curve whose handle is this close to a sharp point, and turns back at it
# (the cosine of the turn below CUSP_COS), loops over the curve on the other
# side: it is made a line.
CUSP_HANDLE = 3
CUSP_COS = -0.9


def contours(value):
    """Split a RecordingPen value into one value per contour."""
    out = []
    for op, pts in value:
        if op == "moveTo":
            out.append([])
        if out:
            out[-1].append((op, pts))
    return out


def segments(contour):
    """(start, end) on-curve points of each segment, implied ones included,
    the way kurbo (and so fontspector) splits a TrueType contour."""
    segs = []
    start = last = None
    for op, pts in contour:
        if op == "moveTo":
            start = last = pts[0]
        elif op == "lineTo":
            segs.append((last, pts[0]))
            last = pts[0]
        elif op == "qCurveTo":
            if pts[-1] is None:  # a contour of off-curve points only
                return []
            for _, on in decomposeQuadraticSegment(pts):
                segs.append((last, on))
                last = on
        elif op == "curveTo":
            segs.append((last, pts[-1]))
            last = pts[-1]
        elif op == "closePath" and last != start:
            segs.append((last, start))
    return segs


def _points(contour):
    return [pt for _, pts in contour for pt in pts if pt is not None]


def _no_area(contour):
    pts = _points(contour)
    return len({p[0] for p in pts}) < 2 or len({p[1] for p in pts}) < 2


def _simplified_points(value, fill):
    path = pathops.Path(fillType=fill)
    pen = path.getPen()
    for op, pts in value:
        getattr(pen, op)(*pts)
    path.simplify(fix_winding=True)
    out = RecordingPen()
    path.draw(out)
    return sorted({(round(p[0], 2), round(p[1], 2)) for _, pts in out.value for p in pts if p})


def defects(value):
    """The fontspector warnings this drawing would get, as a sorted list."""
    found = set()
    seen = set()
    for contour in contours(value):
        if _no_area(contour):
            found.add("a path with no bounds")
        for a, b in segments(contour):
            a = (round(a[0]), round(a[1]))
            b = (round(b[0]), round(b[1]))
            if (a, b) in seen or (b, a) in seen:
                found.add("a segment drawn twice")
            seen.add((a, b))
    if value and _simplified_points(value, pathops.FillType.WINDING) != _simplified_points(
        value, pathops.FillType.EVEN_ODD
    ):
        found.add("overlaps")
    if any(_contour_loops(c)[2] for c in contours(value)):
        found.add("a loop at a sharp point")
    return sorted(found)


def _union(value):
    """Overlaps removed (PostScript direction, as a UFO keeps it), rounded."""
    path = pathops.Path()
    pen = path.getPen()
    for op, pts in value:
        getattr(pen, op)(*pts)
    path.simplify(fix_winding=True, keep_starting_points=False, clockwise=False)
    rec = RecordingPen()
    path.draw(rec)
    out = []
    for op, pts in rec.value:
        out.append((op, tuple(None if p is None else (round(p[0]), round(p[1])) for p in pts)))
    return out


def _drop_degenerate(value):
    """Drop contours with no area, and segments that do not move."""
    out = []
    for contour in contours(value):
        if _no_area(contour):
            continue
        last = None
        for op, pts in contour:
            if op == "moveTo":
                last = pts[0]
            elif op in ("lineTo", "qCurveTo", "curveTo"):
                if all(p == last for p in pts):
                    continue
                last = pts[-1]
            out.append((op, pts))
    return out


def _r(p):
    return (round(p[0]), round(p[1]))


def _explicit(contour):
    """A contour as a list of segments with explicit end points:
    ("l", end) or ("q", off, end)."""
    segs = []
    start = last = None
    for op, pts in contour:
        if op == "moveTo":
            start = last = pts[0]
        elif op == "lineTo":
            segs.append(("l", pts[0]))
            last = pts[0]
        elif op == "qCurveTo":
            for off, on in decomposeQuadraticSegment(pts):
                segs.append(("q", off, on))
            last = pts[-1]
        elif op == "curveTo":
            raise ValueError("cubic curve in a TrueType outline")
        elif op == "closePath" and _r(last) != _r(start):
            segs.append(("l", start))
    return start, segs


def _drop_spikes(value):
    """Cut out spikes: a segment that is followed by one going straight back
    to where it started (they enclose a sliver fontspector reads as a
    segment drawn twice)."""
    out = []
    for contour in contours(value):
        if any(pts[-1] is None for op, pts in contour if op == "qCurveTo"):
            out += contour
            continue
        start, segs = _explicit(contour)
        changed = True
        spiked = False
        while changed and len(segs) > 2:
            changed = False
            n = len(segs)
            for i in range(n):
                prev_end = segs[i - 1][-1] if i else start
                j = (i + 1) % n
                if _r(segs[j][-1]) == _r(prev_end) and _r(segs[i][-1]) != _r(prev_end):
                    if j == 0:  # the spike wraps round the start point
                        start = segs[i - 1][-1]
                        segs = segs[1:i]
                    else:
                        segs = segs[:i] + segs[j + 1 :]
                    changed = spiked = True
                    break
        if not spiked:
            out += contour
            continue
        out.append(("moveTo", (_r(start),)))
        for seg in segs:
            if seg[0] == "l":
                out.append(("lineTo", (_r(seg[1]),)))
            else:
                out.append(("qCurveTo", (_r(seg[1]), _r(seg[2]))))
        out.append(("closePath", ()))
    return out


def _straighten(value):
    """Make lines a few units off vertical or horizontal straight."""
    out = []
    last = None
    for op, pts in value:
        if op == "lineTo" and last is not None:
            (x0, y0), (x1, y1) = last, pts[0]
            dx, dy = abs(x1 - x0), abs(y1 - y0)
            if 0 < dx <= SEMI_MAX_OFF and dy >= SEMI_MIN_LENGTH:
                pts = ((x0, y1),)
            elif 0 < dy <= SEMI_MAX_OFF and dx >= SEMI_MIN_LENGTH:
                pts = ((x1, y0),)
        if pts and pts[-1] is not None:
            last = pts[-1]
        out.append((op, pts))
    return out


def _drop_slivers(value):
    """Drop contours enclosing less than SLIVER_AREA square units."""
    out = []
    for contour in contours(value):
        path = pathops.Path()
        pen = path.getPen()
        for op, pts in contour:
            getattr(pen, op)(*pts)
        if abs(path.area) >= SLIVER_AREA:
            out += contour
    return out


def _back(a, b, c):
    """True if the turn a -> b -> c goes almost straight back."""
    u = (b[0] - a[0], b[1] - a[1])
    v = (c[0] - b[0], c[1] - b[1])
    nu, nv = (u[0] ** 2 + u[1] ** 2) ** 0.5, (v[0] ** 2 + v[1] ** 2) ** 0.5
    return nu > 0 and nv > 0 and (u[0] * v[0] + u[1] * v[1]) / (nu * nv) < CUSP_COS


def _short(a, b):
    return 0 < max(abs(a[0] - b[0]), abs(a[1] - b[1])) <= CUSP_HANDLE


def _loop_cusps(start, segs):
    """Indexes of the curves in an explicit contour (see _explicit) with a
    handle within CUSP_HANDLE units of a sharp point, pointing back along the
    curve on the other side: the two curves cross in a loop too small to see."""
    found = set()
    n = len(segs)
    ends = [start] + [seg[-1] for seg in segs[:-1]]  # where each segment starts
    for k, seg in enumerate(segs):
        if seg[0] != "q":
            continue
        a, off, b = ends[k], seg[1], seg[2]
        before = segs[k - 1]
        into_a = before[1] if before[0] == "q" else ends[k - 1]
        after = segs[(k + 1) % n]
        out_b = after[1]
        if _short(a, off) and _back(into_a, a, off) and _cross(
            _piece(ends[k - 1], before), (a, off, b)
        ):
            found.add(k)
        if _short(off, b) and _back(off, b, out_b) and _cross(
            (a, off, b), _piece(b, after)
        ):
            found.add(k)
    return found


def _piece(begin, seg):
    return (begin, seg[1], seg[2]) if seg[0] == "q" else (begin, seg[1])


def _cross(s1, s2):
    """True if two segments meeting end to start also cross each other."""
    joint = s1[-1]
    for x in segmentSegmentIntersections(s1, s2):
        away = max(abs(x.pt[0] - joint[0]), abs(x.pt[1] - joint[1]))
        if 0 <= x.t1 <= 1 and 0 <= x.t2 <= 1 and away > 1e-3:
            return True
    return False


def _contour_loops(contour):
    if any(op == "qCurveTo" and pts[-1] is None for op, pts in contour):
        return None, None, set()
    start, segs = _explicit(contour)
    return start, segs, _loop_cusps(start, segs) if len(segs) > 1 else set()


def _flatten_cusps(value):
    """Make those curves straight lines."""
    out = []
    for contour in contours(value):
        start, segs, loops = _contour_loops(contour)
        if not loops:
            out += contour
            continue
        out.append(("moveTo", (_r(start),)))
        for k, seg in enumerate(segs):
            if seg[0] == "l" or k in loops:
                out.append(("lineTo", (_r(seg[-1]),)))
            else:
                out.append(("qCurveTo", (_r(seg[1]), _r(seg[2]))))
        out.append(("closePath", ()))
    return out


def _tidy(value):
    return _drop_slivers(_drop_degenerate(_drop_spikes(value)))


def passes(value):
    """True if the drawing, and what the build's overlap removal makes of it,
    have none of the fontspector defects."""
    return not defects(value) and not defects(_union(value))


def clean(value):
    """The drawing with the fontspector defects removed, as far as it goes."""
    value = _drop_degenerate(value)
    for _ in range(10):
        value = _tidy(_union(_flatten_cusps(_straighten(value))))
        if passes(value):
            break
    return value


def drawing(glyph):
    pen = RecordingPen()
    glyph.draw(pen)
    return pen.value


def digest(value):
    """A digest of a drawing, to recognise it later."""
    text = json.dumps([[op, [list(p) if p else None for p in pts]] for op, pts in value])
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def flagged_in_build(path):
    """{glyph name: fontspector defects} for the built TTF."""
    from fontTools.ttLib import TTFont

    font = TTFont(path)
    glyph_set = font.getGlyphSet()
    out = {}
    for name in font.getGlyphOrder():
        rec = DecomposingRecordingPen(glyph_set)
        glyph_set[name].draw(rec)
        found = defects(rec.value)
        if found:
            out[name] = found
    return out


def main(argv):
    import ufoLib2

    dry = "--dry-run" in argv
    argv = [a for a in argv if a != "--dry-run"]
    built = BUILT
    if argv and argv[0].endswith(".ttf"):
        built = Path(argv.pop(0))
    ufo = ufoLib2.Font.open(UFO)
    record = json.loads(CLEANED.read_text()) if CLEANED.exists() else {}

    todo = {n: d for n, d in flagged_in_build(built).items() if n in ufo}
    for name in argv:
        todo.setdefault(name, ["named on the command line"])
    count = 0
    for name in sorted(todo, key=ufo.glyphOrder.index):
        glyph = ufo[name]
        if glyph.components:
            print("%s: %s (composite, left to the build)" % (name, ", ".join(todo[name])))
            continue
        before = drawing(glyph)
        if passes(before):
            print("%s: %s (already clean in the UFO)" % (name, ", ".join(todo[name])))
            continue
        after = clean(before)
        left = defects(after) + ["after overlap removal: " + d for d in defects(_union(after))]
        print("%s: %s%s" % (name, ", ".join(todo[name]), "; still: " + ", ".join(left) if left else ""))
        count += 1
        if dry:
            continue
        glyph.clearContours()
        pen = glyph.getPen()
        for op, pts in after:
            getattr(pen, op)(*pts)
        # The designer's drawing (the first time round) and the cleaned one.
        record[name] = {"from": record.get(name, {}).get("from", digest(before)), "to": digest(after)}
    if not dry:
        ufo.save()
        # Saving can still change the drawing (a closing line back to the
        # start point is left implicit), so the cleaned digest is taken from
        # the saved glyph, as sources/ttfupdate.py will read it.
        saved = ufoLib2.Font.open(UFO)
        for name in record:
            if name in todo and name in saved:
                record[name]["to"] = digest(drawing(saved[name]))
        CLEANED.write_text(json.dumps(dict(sorted(record.items())), indent=1) + "\n")
    print("%s %d glyphs" % ("would clean" if dry else "cleaned", count))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
