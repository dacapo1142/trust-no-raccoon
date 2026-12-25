#!/usr/bin/env python3
"""Draw the display side of the board as it is ordered: black solder mask, white silkscreen.

  python3 tools/plot_logo.py        writes logo-on-board.png

Everything is read from the Gerber and drill files in fab/gerbers, not from the board file, so the picture
shows what the board house gets: the outline, the bottom silkscreen, the openings of the bottom solder
mask and the holes. It is drawn as the side is looked at, so x runs the other way than in the files.
The second view is the display's frame with the logo in it; there the via holes are drawn too, because
they lie under the ink. KiCad's own render (render-bottom.png) shows the same side in KiCad's colours,
with the parts.
"""
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, PathPatch
from matplotlib.path import Path
from shapely import make_valid
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import polygonize, unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import check_fab as cf  # noqa: E402
import compare_gerbers as cg  # noqa: E402
import placement as pl  # noqa: E402

GERBERS = os.path.join(ROOT, "fab", "gerbers")
plt.rcParams["font.family"] = ["Heiti TC", "Arial Unicode MS", "sans-serif"]


def chords(a, b, centre, scale):
    """The clockwise arc from a to b round centre as a list of points in mm."""
    (ax, ay), (bx, by), (cx, cy) = a, b, centre
    r = math.hypot(ax - cx, ay - cy)
    a0, a1 = math.atan2(ay - cy, ax - cx), math.atan2(by - cy, bx - cx)
    if a1 >= a0:
        a1 -= 2 * math.pi
    return [((cx + r * math.cos(a0 + (a1 - a0) * k / 16)) * scale, (cy + r * math.sin(a0 + (a1 - a0) * k / 16)) * scale)
            for k in range(17)]


def aperture(ap, x, y):
    """The shape of a flashed aperture at x, y (mm)."""
    kind, params, _ = ap
    v = [float(p) for p in params.split("X") if p]
    if kind == "C":
        return Point(x, y).buffer(v[0] / 2, 24)
    if kind == "R":
        return box(x - v[0] / 2, y - v[1] / 2, x + v[0] / 2, y + v[1] / 2)
    if kind == "O":
        w, h = v[0], v[1]
        r = min(w, h) / 2
        return LineString([(x - (w / 2 - r), y - (h / 2 - r)), (x + (w / 2 - r), y + (h / 2 - r))]).buffer(r, 12)
    if kind == "RoundRect":     # KiCad's macro: corner radius, then the four corners
        return Polygon([(x + v[i], y + v[i + 1]) for i in (1, 3, 5, 7)]).buffer(abs(v[0]), 8)
    return Point(x, y).buffer(0.15, 12)


def layer(name):
    """Everything a Gerber file draws, as one shape in mm."""
    things, scale = cg.gerber(open(os.path.join(GERBERS, name)).read())
    shapes = []
    for t in things:
        if t[0] == "region":
            if any(c[0] == "arc" for c in t[2]):
                continue
            shapes.append(make_valid(Polygon([(x * scale, y * scale) for x, y in t[2]])))
        elif t[0] == "flash":
            shapes.append(aperture(t[2], t[3] * scale, t[4] * scale))
        elif t[0] in ("stroke", "arc"):
            w = float(t[2][1].split("X")[0]) if t[2][0] == "C" else 0.1
            pts = [(t[3][0] * scale, t[3][1] * scale), (t[4][0] * scale, t[4][1] * scale)] if t[0] == "stroke" \
                else chords(t[3], t[4], t[5], scale)
            shapes.append(LineString(pts).buffer(max(w, 0.01) / 2, 8))
    return unary_union(shapes)


def outline():
    things, scale = cg.gerber(open(os.path.join(GERBERS, "host-Edge_Cuts.gm1")).read())
    lines = []
    for t in things:
        if t[0] == "stroke":
            lines.append(LineString([(t[3][0] * scale, t[3][1] * scale), (t[4][0] * scale, t[4][1] * scale)]))
        elif t[0] == "arc":
            lines.append(LineString(chords(t[3], t[4], t[5], scale)))
    merged = unary_union([l.buffer(0.002) for l in lines])      # close the hair gaps between chords and lines
    board = max(polygonize(unary_union(lines)), key=lambda p: p.area, default=None)
    if board is None or board.area < 1000:
        board = max((Polygon(r) for r in merged.interiors), key=lambda p: p.area)
    return board


def patch(shape, colour, width):
    """One patch of a shape with its holes, as it is seen from the display side. The holes are left open,
    not painted over: an island of ink inside a hole (the middle of an O) must stay."""
    verts, codes = [], []
    for p in getattr(shape, "geoms", [shape]):
        if p.geom_type != "Polygon" or p.is_empty:
            continue
        p = orient(p, 1.0)
        for ring in [p.exterior] + list(p.interiors):
            c = [(width - x, y) for x, y in ring.coords]
            verts += c
            codes += [Path.MOVETO] + [Path.LINETO] * (len(c) - 2) + [Path.CLOSEPOLY]
    return PathPatch(Path(verts, codes), facecolor=colour, edgecolor="none")


def main():
    width = pl.W
    board = outline()
    silk = layer("host-B_Silkscreen.gbo").intersection(board)
    mask = layer("host-B_Mask.gbs").intersection(board)
    holes = [(d, x, y) for n in ("host-PTH.drl", "host-NPTH.drl") for d, x, y in cf.drill(os.path.join(GERBERS, n))]
    fig, axes = plt.subplots(1, 2, figsize=(17, 7.4), gridspec_kw={"width_ratios": [1, 1.38]})
    x0, y0, x1, y1 = pl.DISPLAY
    views = (((-2, width + 2), (-2.5, pl.SOUTH - pl.NORTH + 3.5), "螢幕那一面，照下單的顏色：黑色防焊、白色絲印（零件沒畫）"),
             ((width - x1 - 1.5, width - x0 + 1.5), (pl.SOUTH - y1 - 1.5, pl.SOUTH - y0 + 1.5),
              "螢幕框放大：logo 在正中間；灰點是蓋在防焊底下的導通孔"))
    for ax, (xl, yl, title) in zip(axes, views):
        page, black, gold, white = "#d8d8d4", "#151515", "#c8a23a", "#f3f3ef"
        ax.set_facecolor(page)
        ax.add_patch(patch(board, black, width))
        ax.add_patch(patch(mask, gold, width))
        ax.add_patch(patch(silk.difference(mask), white, width))
        for d, x, y in holes:
            ax.add_patch(Circle((width - x, y), d / 2, facecolor=page if d > 0.5 else "#3a3a3a", edgecolor="none"))
        ax.set_xlim(*xl)
        ax.set_ylim(*yl)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(title, fontsize=11)
    axes[0].text(width - (x0 + x1) / 2, pl.SOUTH - y1 + 5.0, "螢幕貼在這個框裡，會蓋住 logo", color="#8a8a86",
                 ha="center", va="center", fontsize=11)
    for ref, name in (("SW1", "按鍵 A"), ("SW2", "按鍵 B")):
        x, y = pl.PLACE["UI"][ref][:2]
        axes[0].text(width - x, pl.SOUTH - y, name, color="#8a8a86", ha="center", va="center", fontsize=8)
    fig.suptitle("seed-trng 主機 %s：螢幕面絲印的 logo（從製造檔畫的）" % pl.REVISION, fontsize=14, y=0.985)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    out = os.path.join(ROOT, "logo-on-board.png")
    fig.savefig(out, dpi=130)
    print(out)


if __name__ == "__main__":
    main()
