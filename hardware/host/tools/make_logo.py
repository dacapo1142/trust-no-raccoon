#!/usr/bin/env python3
"""Put the user's two pictures together into the logo for the silkscreen of the display side.

  python3 tools/make_logo.py        reads logo/*.svg, writes tools/logo.json and logo.png

The two pictures are the user's (2026-12-06), kept as they came in logo/:

  evil_raccoon.svg              the emblem: a raccoon's head in a ring, white on a black disc
  cyber_raccoon_wordmark.svg    the wordmark: CYBER RACCOON, black on white, the two Os in a mask

The board is black and the silkscreen white. The emblem is drawn for that already: what is white inside
its disc is the ink, and the disc is the board. The wordmark is drawn for white paper, so it is turned
round: what is black in it is the ink, and the two Os and the pupils, white on the black mask, are board
showing through. Nothing is redrawn; the two are scaled and set beside each other (LAYOUT), the emblem on
the left, their middles on one line.

Only the few SVG words these two files use are read (rect, circle, ellipse, path with M L Q Z, g with
translate and scale, fill and stroke in #000, #fff or none); anything else stops the script, so that a new
picture is not silently drawn wrong.

What the printer cannot do is put right here and not left to it. JLCPCB asks for silkscreen lines of at
least 0.15 mm and recommends 0.2; for the gaps in hollow lettering it asks for more than 0.2 mm and
recommends 0.25. Ink spreads, so a gap is what fails first. Nothing here is under the recommended values:
no ink narrower than MIN_INK, no gap narrower than MIN_GAP. At this size the emblem has a few things finer
than that, and each kind is treated the same way everywhere:

  a thin neck of ink between two wider parts of ink is cut (above and below each pupil, at the top of the
  stripe on the forehead, where the mask meets the notch in each cheek): in the picture the dark parts
  all but touch there, so they are let touch;
  where two separate areas of ink are closer than MIN_GAP, the smaller is cut back (the teeth, which all
  but touch the lip: without the dark line between them they would run into the face);
  a thin dark line through one area of ink (the tick from the nose to the mouth) is widened to MIN_GAP;
  the tip of a sharp corner, of ink or of board, is rounded.

The result is as the logo is seen, from the display side: millimetres, x to the right, y down, the origin
in the middle of its box. generate_board.py reads logo.json and mirrors it onto the bottom silkscreen at
placement.LOGO. The areas are written as polygons without holes, because a KiCad graphic polygon has none:
an area with a hole is cut in two through the hole. This script needs shapely and matplotlib, which
KiCad's Python does not have; it is run only when a picture, the sizes or the layout change.

Earlier pictures (my own drawing of a raccoon, and a tracing of the user's first bitmap of the emblem) are
in routing/ (make_mascot-drawn.py, mascot-*.json, mascot-*.png).
"""
import json
import os
import re
import xml.etree.ElementTree as ET

from shapely import affinity
from shapely.geometry import LinearRing, LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import split, unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EMBLEM = os.path.join(ROOT, "logo", "evil_raccoon.svg")
WORDMARK = os.path.join(ROOT, "logo", "cyber_raccoon_wordmark.svg")
# Sizes in mm: the emblem across its ring, the wordmark across everything it draws, and the space between.
# "side" is the one on the board. "stacked" (the emblem above the wordmark) is kept as the other way to
# put the two together; it is taller than the room under the display's notes, which would have to move.
LAYOUTS = {"side": {"emblem": 20.0, "wordmark": 34.5, "gap": 2.5},
           "stacked": {"emblem": 22.0, "wordmark": 30.0, "gap": 2.0}}
LAYOUT = "side"
MIN_INK = 0.2           # no ink narrower than this (JLCPCB: 0.15 mm at least, 0.2 mm recommended)
MIN_GAP = 0.25          # no gap in or between ink narrower than this (JLCPCB: over 0.2 mm, 0.25 mm recommended)
AREAS = 31              # separate areas of ink in the result: the pictures' 26, and 5 more from the cut necks
SVG = "{http://www.w3.org/2000/svg}"
COLOUR = {"#000": "black", "#fff": "white", "none": None}
KNOWN = {"rect": {"x", "y", "width", "height", "fill"},
         "circle": {"cx", "cy", "r", "fill", "stroke", "stroke-width"},
         "ellipse": {"cx", "cy", "rx", "ry", "fill"},
         "path": {"d", "fill", "stroke", "stroke-width", "stroke-linejoin", "stroke-linecap"},
         "g": {"transform"}}


def transform(text):
    """'translate(a,b) scale(s)' as (s, tx, ty): a point p goes to (tx + s x, ty + s y)."""
    s, tx, ty = 1.0, 0.0, 0.0
    for name, args in reversed(re.findall(r"(\w+)\(([^)]*)\)", text or "")):
        v = [float(a) for a in re.split(r"[ ,]+", args.strip())]
        if name == "scale" and len(v) == 1:
            s, tx, ty = s * v[0], tx * v[0], ty * v[0]
        elif name == "translate" and len(v) == 2:
            tx, ty = tx + v[0], ty + v[1]
        else:
            raise SystemExit("make_logo: a transform this reader does not know: %r" % text)
    return s, tx, ty


def subpaths(d):
    """[(points, closed)] of a path made of absolute M, L, Q and Z."""
    if re.sub(r"[MLQZ0-9.,\s-]", "", d):
        raise SystemExit("make_logo: a path command this reader does not know: %r" % d)
    out, pts = [], []
    for cmd, args in re.findall(r"([MLQZ])([^MLQZ]*)", d):
        v = [float(a) for a in re.findall(r"-?\d+(?:\.\d+)?", args)]
        if cmd == "M":
            if pts:
                out.append((pts, False))
            pts = [(v[i], v[i + 1]) for i in range(0, len(v), 2)]
        elif cmd == "L":
            pts += [(v[i], v[i + 1]) for i in range(0, len(v), 2)]
        elif cmd == "Q":
            for i in range(0, len(v), 4):
                (x0, y0), (cx, cy), (x1, y1) = pts[-1], v[i:i + 2], v[i + 2:i + 4]
                for k in range(1, 25):
                    t = k / 24
                    pts.append(((1 - t) ** 2 * x0 + 2 * t * (1 - t) * cx + t * t * x1,
                                (1 - t) ** 2 * y0 + 2 * t * (1 - t) * cy + t * t * y1))
        else:
            out.append((pts, True))
            pts = []
    if pts:
        out.append((pts, False))
    return out


def paint(path):
    """What an SVG file leaves black, in the file's own units: every shape in the order of the file, a
    white one taking away what is under it. Returns that, and the list of (tag, colour, shape)."""
    root = ET.parse(path).getroot()
    _, _, page_w, page_h = [float(v) for v in root.get("viewBox").split()]
    done = []

    def walk(node, s, tx, ty):
        for el in node:
            tag = el.tag.replace(SVG, "")
            if tag not in KNOWN or set(el.attrib) - KNOWN[tag]:
                raise SystemExit("make_logo: %s has <%s %s>, which this reader does not know"
                                 % (os.path.basename(path), tag, " ".join(sorted(el.attrib))))
            if tag == "g":
                cs, cx, cy = transform(el.get("transform"))
                walk(el, s * cs, tx + s * cx, ty + s * cy)
                continue
            assert el.get("fill") in COLOUR, "%s: <%s> without a fill this reader knows" % (path, tag)
            assert el.get("stroke-linejoin", "miter") == "miter" and el.get("stroke-linecap", "butt") == "butt"
            fill, line = COLOUR[el.get("fill")], COLOUR[el.get("stroke", "none")]
            width = float(el.get("stroke-width", 1))
            shapes = []
            if tag == "rect":
                w, h = [side if v == "100%" else float(v) for v, side in ((el.get("width"), page_w), (el.get("height"), page_h))]
                x, y = float(el.get("x", 0)), float(el.get("y", 0))
                shapes.append((fill, box(x, y, x + w, y + h)))
            elif tag == "circle":
                c, r = Point(float(el.get("cx")), float(el.get("cy"))), float(el.get("r"))
                if fill:
                    shapes.append((fill, c.buffer(r, 64)))
                if line:
                    shapes.append((line, c.buffer(r + width / 2, 64).difference(c.buffer(r - width / 2, 64))))
            elif tag == "ellipse":
                c = Point(float(el.get("cx")), float(el.get("cy")))
                shapes.append((fill, affinity.scale(c.buffer(1, 32), float(el.get("rx")), float(el.get("ry")))))
            else:
                for pts, closed in subpaths(el.get("d")):
                    if fill:
                        assert closed, "%s: a filled path that is not closed" % path
                        shapes.append((fill, Polygon(pts)))
                    if line:    # butt ends, mitred corners, as the file asks (SVG's own mitre limit is 4)
                        centre = LinearRing(pts) if closed else LineString(pts)
                        shapes.append((line, centre.buffer(width / 2, cap_style="flat", join_style="mitre", mitre_limit=4.0)))
            for colour, g in shapes:
                assert colour and g.is_valid and not g.is_empty, "%s: <%s> gives a shape that is not sound" % (path, tag)
                done.append((tag, colour, affinity.affine_transform(g, [s, 0, 0, s, tx, ty])))

    walk(root, 1.0, 0.0, 0.0)
    black = Polygon()
    for _, colour, g in done:
        black = black.union(g) if colour == "black" else black.difference(g)
    return black, done


def emblem():
    """The white of the emblem inside its black disc, and the disc, in the file's units."""
    black, done = paint(EMBLEM)
    disc = next(g for tag, colour, g in done if tag == "circle" and colour == "black")
    return disc.difference(black), disc


def wordmark():
    """The black of the wordmark in the file's units."""
    return paint(WORDMARK)[0]


def compose(layout=LAYOUT):
    """The two pictures put together, in mm, the middle of the whole at 0, 0. Also where the emblem went:
    (scale, x, y) takes a point of the emblem's file to x + scale * px, y + scale * py."""
    size = LAYOUTS[layout]
    e, w = emblem()[0], wordmark()
    ex0, ey0, ex1, ey1 = e.bounds
    wx0, wy0, wx1, wy1 = w.bounds
    se, sw = size["emblem"] / (ex1 - ex0), size["wordmark"] / (wx1 - wx0)
    ew, eh, ww, wh = size["emblem"], se * (ey1 - ey0), size["wordmark"], sw * (wy1 - wy0)
    if layout == "side":
        total = ew + size["gap"] + ww
        ec, wc = (-total / 2 + ew / 2, 0.0), (total / 2 - ww / 2, 0.0)
    else:
        total = eh + size["gap"] + wh
        ec, wc = (0.0, -total / 2 + eh / 2), (0.0, total / 2 - wh / 2)
    te = (se, ec[0] - se * (ex0 + ex1) / 2, ec[1] - se * (ey0 + ey1) / 2)
    tw = (sw, wc[0] - sw * (wx0 + wx1) / 2, wc[1] - sw * (wy0 + wy1) / 2)
    both = unary_union([affinity.affine_transform(g, [s, 0, 0, s, x, y]) for g, (s, x, y) in ((e, te), (w, tw))])
    return both, te


def pieces(g):
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and not p.is_empty]


def opened(g, r):       # thin ink goes
    return g.buffer(-r, 6).buffer(r, 6)


def closed(g, r):       # thin gaps are filled
    return g.buffer(r, 6).buffer(-r, 6)


def narrow(g):
    """The ink of g that is narrower than MIN_INK and the gaps that are narrower than MIN_GAP, as two areas
    in mm2. A sharp corner counts with the little that rounding it takes off."""
    ri, rg = MIN_INK / 2 - 0.01, MIN_GAP / 2 - 0.01
    ink = g.difference(g.buffer(-ri, 6).buffer(ri + 0.002, 6))
    gaps = g.buffer(rg, 6).buffer(-rg - 0.002, 6).difference(g)
    return ink.area, gaps.area


def apart(g, d):
    """Where two separate areas of ink are closer than d, the smaller one is cut back to d."""
    kept = []
    for p in sorted(pieces(g), key=lambda p: -p.area):
        if kept:
            p = p.difference(unary_union(kept).buffer(d, 8))
        kept += pieces(p)
    return unary_union(kept)


def widest(p):
    """The width of a thin piece at its widest: across the largest circle that fits in it."""
    lo, hi = 0.0, MIN_GAP
    for _ in range(14):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if p.buffer(-mid).is_empty else (mid, hi)
    return 2 * lo


def lines(g):
    """The thin dark lines of g that run between two wider dark parts, each widened to a little over
    MIN_GAP. A thin piece of dark that touches wider dark in one place only is the tip of a corner, and is
    not one of these."""
    r = MIN_GAP / 2
    dark = box(*g.bounds).buffer(1.0).difference(g)
    wide = dark.buffer(-r, 6).buffer(r + 0.002, 6)
    out = []
    for p in pieces(dark.difference(wide)):
        if p.area > 1e-4 and len([e for e in pieces(p.buffer(0.02).intersection(wide)) if e.area > 1e-5]) >= 2:
            out.append(p.buffer(max(0.005, (MIN_GAP + 0.01 - widest(p)) / 2), 6))
    return unary_union(out)


def printable(g):
    """g with no ink narrower than MIN_INK and no gap narrower than MIN_GAP; see the top of the file for
    what is done to what."""
    for _ in range(6):
        g = opened(g, MIN_INK / 2)          # thin ink goes: necks are cut, sharp tips are rounded
        g = apart(g, MIN_GAP + 0.005)       # two areas too close: the smaller is cut back
        g = g.difference(lines(g))          # a thin dark line through one area is widened
        g = closed(g, MIN_GAP / 2)          # what is still thin and dark is the tip of a corner: filled
        if max(narrow(g)) < 0.004:
            break
    return g


def without_holes(p):
    """Cut a polygon with holes into polygons without, through each hole in turn."""
    if not p.interiors:
        return [p]
    hole = Polygon(p.interiors[0]).representative_point()
    x0, y0, x1, y1 = p.bounds
    out = []
    for piece in split(p, LineString([(hole.x, y0 - 1), (hole.x, y1 + 1)])).geoms:
        out += without_holes(piece)
    return out


def descent(raw, ink):
    """For every area of the pictures, the areas of the result that came from it; and the areas of the
    result that came from more than one (which must not be: two things have run together)."""
    old, new = pieces(raw), pieces(ink)
    from_old = [[j for j, q in enumerate(new) if p.intersection(q).area > 1e-4] for p in old]
    merged = [j for j, q in enumerate(new) if len([i for i, p in enumerate(old) if p.intersection(q).area > 1e-4]) != 1]
    return old, new, from_old, merged


def patch(p, colour):
    """A matplotlib patch of a polygon with its holes."""
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path
    p = orient(p, 1.0)
    verts, codes = [], []
    for ring in [p.exterior] + list(p.interiors):
        c = list(ring.coords)
        verts += c
        codes += [Path.MOVETO] + [Path.LINETO] * (len(c) - 2) + [Path.CLOSEPOLY]
    return PathPatch(Path(verts, codes), facecolor=colour, edgecolor="none")


def main():
    raw, (se, ex, ey) = compose()
    ink = printable(raw).simplify(0.002)
    parts = [q for p in pieces(ink) for q in without_holes(p)]
    outlines = [[[round(x, 4), round(y, 4)] for x, y in q.exterior.coords[:-1]] for q in parts]
    x0, y0, x1, y1 = ink.bounds
    changed = raw.symmetric_difference(ink)

    # The picture first, so that a result that fails a check below can be looked at.
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = ["Heiti TC", "Arial Unicode MS", "sans-serif"]
    black, white, page, pink = "#111111", "#f3f3ef", "#ffffff", "#ff4fa0"
    fig = plt.figure(figsize=(16, 9.6))
    grid = fig.add_gridspec(2, 4, height_ratios=[1.25, 1])
    e, disc = emblem()
    w = wordmark()
    ax = fig.add_subplot(grid[0, 0])
    ax.set_facecolor(page)
    ax.add_patch(patch(disc, black))
    for p in pieces(e):
        ax.add_patch(patch(p, page))
    ax.set_xlim(0, 512)
    ax.set_ylim(512, 0)
    ax.set_title("你給的圓徽（evil_raccoon.svg）", fontsize=11)
    views = [ax]
    ax = fig.add_subplot(grid[0, 1])
    ax.set_facecolor(page)
    for p in pieces(w):
        ax.add_patch(patch(p, black))
    ax.set_xlim(0, 734)
    ax.set_ylim(436, -98)
    ax.set_title("你給的字標（cyber_raccoon_wordmark.svg）", fontsize=11)
    views.append(ax)
    ax = fig.add_subplot(grid[0, 2:])
    ax.set_facecolor(black)
    for p in pieces(ink):
        ax.add_patch(patch(p, white))
    ax.set_xlim(x0 - 2.5, x1 + 2.5)
    ax.set_ylim(y1 + 6.0, y0 - 6.0)
    ax.set_title("組起來的絲印：%.1f × %.1f mm，白色是墨、黑色是板子；墨最細 %g mm、空隙最窄 %g mm"
                 % (x1 - x0, y1 - y0, MIN_INK, MIN_GAP), fontsize=11)
    views.append(ax)
    # close-ups of the emblem, in the pixels of its file
    for k, (name, (px0, py0, px1, py1)) in enumerate((("嘴", (176, 340, 336, 420)), ("右眼", (268, 236, 372, 296)),
                                                    ("頭頂", (226, 128, 286, 164)), ("右邊眼罩的角", (384, 250, 444, 300)))):
        ax = fig.add_subplot(grid[1, k])
        ax.set_facecolor(black)
        for p in pieces(ink):
            ax.add_patch(patch(p, white))
        for p in pieces(changed):
            if p.area > 0.0003:
                q = patch(p, pink)
                q.set_alpha(0.8)
                ax.add_patch(q)
        ax.set_xlim(ex + se * px0, ex + se * px1)
        ax.set_ylim(ey + se * py1, ey + se * py0)
        ax.set_title("放大：%s（畫面寬 %.1f mm）" % (name, se * (px1 - px0)), fontsize=10)
        views.append(ax)
    for ax in views:
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
    fig.text(0.5, 0.015, "下排的粉紅色：為了印得出來而改掉的地方（比 %g mm 細的墨、比 %g mm 窄的空隙）。牙齒往內縮到離嘴唇 %g mm，"
             "瞳孔上下、頭頂、眼罩的角原本只差一點點就碰到的地方讓它們碰到。" % (MIN_INK, MIN_GAP, MIN_GAP), ha="center", fontsize=11)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(os.path.join(ROOT, "logo.png"), dpi=130)

    thin, gaps = narrow(ink)
    assert thin < 0.004 and gaps < 0.004, "ink under %g mm: %.4f mm2; gaps under %g mm: %.4f mm2" % (MIN_INK, thin, MIN_GAP, gaps)
    assert abs(x0 + x1) < 0.02 and abs(y0 + y1) < 0.02, "the logo's middle is at %.3f, %.3f" % ((x0 + x1) / 2, (y0 + y1) / 2)
    assert not any(q.interiors for q in parts) and abs(sum(q.area for q in parts) - ink.area) < 1e-6
    old, new, from_old, merged = descent(raw, ink)
    for i, hits in enumerate(from_old):
        c = old[i].representative_point()
        assert hits, "an area of %.3f mm2 at %.2f, %.2f is gone" % (old[i].area, c.x, c.y)
        if len(hits) > 1:
            print("cut into %d: the area of %.2f mm2 at %.2f, %.2f" % (len(hits), old[i].area, c.x, c.y))
    assert not merged, "areas have run together: %s" % [tuple(round(v, 2) for v in new[j].representative_point().coords[0]) for j in merged]
    assert len(new) == AREAS, "%d areas of ink, %d were expected" % (len(new), AREAS)
    data = {"layout": LAYOUT, "width": round(x1 - x0, 3), "height": round(y1 - y0, 3), "min_ink": MIN_INK, "min_gap": MIN_GAP,
            "ink_mm2": round(ink.area, 3), "polygons": outlines}
    with open(os.path.join(HERE, "logo.json"), "w") as f:
        json.dump(data, f, separators=(",", ":"))
        f.write("\n")
    print("%.2f x %.2f mm; %d areas of ink (the pictures: %d), %d polygons without holes, %d points"
          % (x1 - x0, y1 - y0, len(new), len(old), len(parts), sum(len(q) for q in outlines)))
    print("ink %.1f mm2 (the pictures: %.1f); changed to make it printable: %.2f mm2" % (ink.area, raw.area, changed.area))
    print("logo.json, logo.png")


if __name__ == "__main__":
    main()
