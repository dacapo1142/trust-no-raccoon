#!/usr/bin/env python3
"""Is the display's flex cable long enough? The path on this board, on SQFMI's Beepy and on this board before
the display was moved 0.5 mm south (A5), to scale (system Python).

    python3 tools/plot_fpc.py [fpc-path.png]

The cable of the LS027B7DH01 leaves the south edge of the glass on the display side, goes round the edge
of the notch to the component side and north into J5. Its length is fixed by Sharp; what the board decides
is how much of it the way round takes. This computes that way for two ways the cable can lie - drawn as
close round the edge as Sharp's smallest bend allows, and in the half circle it takes when nothing pulls on
it - and compares it with what the cable has left when its tip is home in J5. Each way is a string laid
round circles: the first 0.8 mm straight, then arcs joined by their common tangents, so no bend is tighter
than its circle and the cable's centre line stays half its thickness clear of the board's two corners.

The same sum for the Beepy board, which has the same display in the same connector and is sold, says what a
working arrangement leaves: the two unknowns below (the cable's exact length, how far it goes into the
connector) are the same on both boards, so "no longer a way round than Beepy's" does not depend on them.
Beepy's numbers are read from beepy.kicad_pcb (github.com/sqfmi/beepy-hardware, fetched 2026-11-30): the
glass reaches 2.10 mm PAST the edge of the cut-out there and the cable folds back through it; the face of
the connector's housing, which is its footprint's fab outline, is 5.85 mm from that edge; board 1.59 mm.

Sources. Sharp LCP-2110015A, page 23, figure 8-1. The cable's length is not dimensioned. Scaled off the
figure (17.4 px/mm on the render, checked on nine dimensions of the same figure by the reviewer of
2026-11-30) it is 13.78 mm from the glass edge to the tip in both views; my own first reading was 13.6 to
13.9 mm. The drawing gives +/- 0.5 mm on where the cable's two side notches are (4.46 mm from the glass
edge), taken here as the tolerance of its length. Bends: the text says 0.8 to 6.0 mm from the glass edge,
the drawing marks 0.8 mm and then 6.06 mm, which ends at 6.86 mm where the cable begins to narrow; inner
radius 0.45 mm or more, not towards the front, not touching the glass edge, no stress on the bond. The last
4 mm carry a stiffener and the last 3.5 mm are bare contacts. The cable is bonded on the front of the rear
glass, 0.81 mm above the display's back.

Hirose's catalogue of the FH34SRJ (2018-11), pages 3 and 4. The housing is 2.9 mm deep and its face, where
the cable goes in, is 0.15 mm OUTSIDE the outer end of the retention lands: on this board that is J5's
mouth. (Until the review of 2026-11-30 this file had the face 0.3 mm further in: it took the dimension
"(2.9)" of the land drawing, which runs from the hold-down's outer edge to the tips of the leads, for the
housing.) The catalogue does not say how far the cable goes in. 2.0 to 2.7 mm from the face is this file's
estimate: no more than the housing less a rear wall of 0.2 mm, and about the 2.5 +/- 0.3 mm of stiffener
of the cable Hirose recommends.
"""
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import placement as pl  # noqa: E402

plt.rcParams["font.family"] = ["Heiti TC", "Arial Unicode MS", "sans-serif"]

CABLE, TOL = 13.78, 0.5                           # from the glass edge to the tip, scaled off the drawing; tolerance
STRAIGHT, BEND_END = 0.8, 6.86                    # Sharp's bend area along the cable, from the glass edge
T_CABLE, R_MIN = 0.3, 0.45
T_REAR, T_FRONT, LEDGE, TAPE = 0.81, 0.83, 1.6, 0.15   # rear glass and film; front glass and film; ledge; tape
DEPTH = (2.0, 2.7)                                # how far the tip goes in past the housing's face: estimate
HOUSING = 2.9
J5_FACE = 1.8                                     # the housing's face south of J5's origin: the mouth
SLOT = 0.35                                       # height of the cable above the board where it enters J5: estimate
BEEPY = {"edge": -2.10, "to_face": 5.85, "thick": 1.59}
A5 = (2.48, 5.5)                                  # earlier boards: the notch's edge past the glass edge, and on to J5's mouth
A6 = (1.98, 5.0)                                  # the notch's edge 0.5 mm north; given up after its review
TIGHT, EASY = "#e65100", "#8e24aa"


def string(start, circles, end, tail=4.0):
    """A string from start, first heading away from the display (+x), laid clockwise round circles
    [(centre, radius), ...] one after the other and on to end, then tail further in the same sense (-x).
    Returns its points. The first circle must touch the start: its centre is straight below it."""
    pts = [start]
    at = math.pi / 2                                # where the string is on the current circle, as an angle
    for i, (c, r) in enumerate(circles):
        if i + 1 < len(circles):                    # common tangent of two circles turned the same way
            c2, r2 = circles[i + 1]
            d = (c2[0] - c[0], c2[1] - c[1])
            leave = math.atan2(d[1], d[0]) + math.acos((r - r2) / math.hypot(*d))
        else:                                       # tangent from the last circle to the end point
            d = (end[0] - c[0], end[1] - c[1])
            leave = math.atan2(d[1], d[0]) + math.acos(r / math.hypot(*d))
        while leave > at + 1e-9:                    # clockwise: the angle only goes down
            leave -= 2 * math.pi
        n = max(2, int((at - leave) / 0.05))
        pts += [(c[0] + r * math.cos(at + (leave - at) * k / n), c[1] + r * math.sin(at + (leave - at) * k / n))
                for k in range(n + 1)]
        at = leave
    return pts + [end, (end[0] - tail, end[1])]


def length(points):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:]))


def cut(points, s):
    """The first s mm of a path."""
    done = 0.0
    for i, (a, b) in enumerate(zip(points, points[1:])):
        seg = math.hypot(b[0] - a[0], b[1] - a[1])
        if done + seg >= s:
            f = (s - done) / seg if seg else 0
            return points[:i + 1] + [(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)]
        done += seg
    return points


def paths(edge, face, thick):
    """Two ways for the cable from the glass edge (x 0; x is counted away from the display, z towards the
    front, z 0 the board's display side) to the face of the connector's housing, each carried on 4 mm into
    the connector. edge: the board's edge; face: the housing's face; both from the glass edge."""
    za, zb = TAPE + T_REAR, -(thick + SLOT)
    c, r = T_CABLE / 2, R_MIN + T_CABLE / 2
    k = (r - c) / math.sqrt(2)                      # a circle of radius r that passes a corner at distance c
    low = ((edge - k, -thick + k), r)               # round the corner of the component side
    go = lambda first, circles: [(0.0, za)] + string((first, za), circles, (face, zb))
    if edge > 0:                                    # the board reaches past the glass: round its edge
        loop = thick / 2 + c + 0.1                  # a half circle that clears the board's two corners by 0.25 mm
        return [
            ("拉到最緊（貼著板子的兩個角，用 Sharp 允許的最小彎曲半徑）", TIGHT,
             go(STRAIGHT, [((STRAIGHT, za - r), r), ((edge - k, -k), r), low])),
            ("放鬆的半圈（繞板緣，不碰板角）", EASY,
             go(STRAIGHT, [((STRAIGHT, za - loop), loop), ((edge, -thick / 2), loop)])),
        ]
    return [                                        # the glass overhangs a cut-out: fold back under it, then under the board
        ("拉到最緊（一出玻璃就對折，不管 0.8 mm 的規定）", TIGHT, go(0.0, [((0.0, za - r), r), low])),
        ("照 Sharp 的規定，先直走 0.8 mm 再對折", EASY, go(STRAIGHT, [((STRAIGHT, za - r), r), low])),
    ]


def sums(edge, face, thick):
    """For each way: name, colour, points, its length to the housing's face, and how much longer than that the
    cable is when its tip is home: (deepest, shallowest) for the cable as drawn."""
    out = []
    for name, color, pts in paths(edge, face, thick):
        way = length(pts) - 4.0
        out.append((name, color, pts, way, (CABLE - DEPTH[1] - way, CABLE - DEPTH[0] - way)))
    return out


def draw(ax, title, edge, face, thick, note=""):
    left_x = -12.6
    ax.add_patch(Rectangle((left_x, TAPE), -left_x, T_REAR, fc="#bbdefb", ec="#1565c0", lw=0.9))
    ax.add_patch(Rectangle((left_x, TAPE + T_REAR), -left_x - LEDGE, T_FRONT, fc="#d6eafc", ec="#1565c0", lw=0.9))
    ax.text(-9.0, TAPE + T_REAR + T_FRONT / 2, "螢幕，正面朝上", ha="center", va="center", fontsize=9)
    ax.add_patch(Rectangle((left_x, -thick), edge - left_x, thick, fc="#cfe8cf", ec="#1b5e20", lw=1.1))
    ax.text(-9.0, -thick / 2, "電路板", ha="center", va="center", fontsize=10, color="#1b5e20")
    ax.add_patch(Rectangle((face - HOUSING, -thick - 1.0), HOUSING, 1.0, fc="#e4dfd2", ec="#555555", lw=1.0))
    ax.add_patch(Rectangle((face - DEPTH[1], -thick - 1.0), DEPTH[1] - DEPTH[0], 1.0, fc="#66bb6a", ec="none", alpha=0.75))
    ax.text(face - HOUSING / 2, -thick - 1.5, "J5，綠色是排線末端要到的位置", ha="center", va="center", fontsize=9.5)
    # Where Sharp's bend area ends on the cable when the tip is home: measured back from the tip.
    b0, b1 = face - DEPTH[1] + (CABLE - BEND_END), face - DEPTH[0] + (CABLE - BEND_END)
    ax.add_patch(Rectangle((b0, -thick - 0.95), b1 - b0, 0.45, fc="#c62828", ec="none", alpha=0.85))
    ax.annotate("彎折區的終點，排線從這裡開始變窄\n（紅色的寬度來自插入深度）；離板緣 %.1f 到 %.1f mm" % (edge - b1, edge - b0),
                xy=((b0 + b1) / 2, -thick - 0.95), xytext=(face + 1.2, -thick - 2.75), fontsize=9, color="#c62828",
                ha="left", va="center", arrowprops=dict(arrowstyle="-", color="#c62828", lw=0.8))
    ax.plot([0, 0], [TAPE + T_REAR, TAPE + T_REAR + T_FRONT + 0.5], color="#1565c0", lw=0.8, ls=":")
    ax.text(0, TAPE + T_REAR + T_FRONT + 0.75, "玻璃邊緣", fontsize=9, color="#1565c0", ha="center")
    rows = sums(edge, face, thick)
    for k, (name, color, pts, way, (lo, hi)) in enumerate(rows):
        shown = cut(pts, way + DEPTH[0] if lo >= 0 else max(way + DEPTH[0] + lo, way))
        ax.plot([p[0] for p in shown], [p[1] for p in shown], color=color, lw=1.9, alpha=0.9, solid_capstyle="butt")
        if color == TIGHT:
            verdict = ("最短的排線（短 %.1f mm）插到最深時還多 %.1f mm" % (TOL, lo - TOL) if lo - TOL >= 0
                       else "最短的排線（短 %.1f mm）插到最深時差 %.1f mm" % (TOL, TOL - lo))
        elif lo >= 0:
            verdict = "排線比這條鬆 %.1f 到 %.1f mm" % (lo, hi)
        elif hi <= 0:
            verdict = "排線要比這條緊 %.1f 到 %.1f mm" % (-hi, -lo)
        else:
            verdict = "排線和這條差不多（緊 %.1f 到鬆 %.1f mm）" % (-lo, hi)
        ax.text(left_x + 0.2, 5.7 - 0.9 * k, "%s：到 J5 的口 %.1f mm → %s" % (name, way, verdict),
                fontsize=10.5, color=color, va="center")
    if note:
        ax.text(left_x + 0.2, 5.7 - 0.9 * len(rows), note, fontsize=10, color="#444444", va="center")
    ax.set_xlim(left_x - 0.2, 5.6)
    ax.set_ylim(-4.6, 6.3)
    ax.set_aspect("equal")
    ax.set_title(title, fontsize=12.5, loc="left", x=0.01)
    ax.axis("off")
    return rows


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), "fpc-path.png")
    glass = pl.DISPLAY[3]
    edge = pl.NOTCH[1] - glass                                   # the notch's edge past the glass edge
    assert abs(pl.J5_MOUTH - (pl.PLACE["UI"]["J5"][1] + J5_FACE)) < 1e-6
    face = pl.J5_MOUTH - glass                                   # the housing's face (negative: under the display)
    tight = lambda e, f, t: sums(e, f, t)[0][3]                  # the shortest way round to the housing's face
    ours = tight(edge, face, 1.6)
    beepy = tight(BEEPY["edge"], BEEPY["edge"] - BEEPY["to_face"], BEEPY["thick"])
    a5, a6 = tight(A5[0], A5[0] - A5[1], 1.6), tight(A6[0], A6[0] - A6[1], 1.6)
    end = lambda to_face: (to_face - (CABLE - BEND_END - DEPTH[0]), to_face - (CABLE - BEND_END - DEPTH[1]))
    cases = [
        ("一、這塊板子現在的樣子（%s）：板子比玻璃邊緣多出 %.2f mm，排線繞過板緣；板緣到 J5 的口 %.2f mm"
         % (pl.REVISION, edge, edge - face), edge, face, 1.6,
         "Adafruit 賣的同款螢幕板也是繞板緣：玻璃到板緣 2.47 mm，板緣到接頭的口 5.77 mm（接頭不同款）"),
        ("二、Beepy（同一片螢幕、同一顆接頭，量產品）：玻璃比板緣多出 %.2f mm，排線對折後從缺口穿到背面；板緣到接頭的口 %.2f mm"
         % (-BEEPY["edge"], BEEPY["to_face"]), BEEPY["edge"], BEEPY["edge"] - BEEPY["to_face"], BEEPY["thick"],
         "它最緊的繞法比這塊板子多用 %.1f mm" % (beepy - ours)),
        ("三、A5（螢幕在北邊 0.5 mm 的地方）：板子比玻璃多出 %.2f mm；板緣到 J5 的口 %.2f mm" % A5, A5[0], A5[0] - A5[1], 1.6,
         "%s 把螢幕往南移 0.5 mm，路徑少 %.1f mm，板緣到 J5 沒變。放棄的 A6（缺口北緣往北移 0.5 mm）路徑再少 %.1f mm，但彎折區的終點離板緣只有 %.1f 到 %.1f mm"
         % ((pl.REVISION, a5 - ours, ours - a6) + end(A6[1]))),
    ]
    fig, axes = plt.subplots(3, 1, figsize=(13.5, 17.0))
    table = [(title, draw(ax, title, e, f, t, note)) for ax, (title, e, f, t, note) in zip(axes, cases)]
    fig.suptitle("螢幕排線夠不夠長：從側面看，按比例\n排線從玻璃邊緣到末端 %.2f mm（從圖上按比例量的），公差 ± %.1f mm；末端插進 J5 的口 %.1f 到 %.1f mm（估計值）"
                 % ((CABLE, TOL) + DEPTH), fontsize=14, y=0.992)
    fig.subplots_adjust(left=0.02, right=0.98, top=0.93, bottom=0.01, hspace=0.16)
    fig.savefig(out, dpi=110, facecolor="white")
    print("wrote", out)
    print("cable %.2f +/- %.1f mm, tip %.1f to %.1f mm past the housing's face: it has %.2f to %.2f mm for the way round"
          % (CABLE, TOL, DEPTH[0], DEPTH[1], CABLE - DEPTH[1], CABLE - DEPTH[0]))
    for (title, rows), (_, e, f, t, _) in zip(table, cases):
        print(title.split("：")[0])
        for name, _, _, way, (lo, hi) in rows:
            print("   way %.2f mm; cable longer than it by %.2f to %.2f (%.2f to %.2f short cable, %.2f to %.2f long)   %s"
                  % (way, lo, hi, lo - TOL, hi - TOL, lo + TOL, hi + TOL, name))
        end = (CABLE - DEPTH[1] - (e - f), CABLE - DEPTH[0] - (e - f))
        print("   the cable passes the board's edge on the component side %.2f to %.2f mm from the glass (%.2f to %.2f long cable); bend area ends %.2f"
              % (end[0], end[1], end[0] + TOL, end[1] + TOL, BEND_END))
        print("   bend area's end lies %.2f to %.2f mm north of the edge" % (BEND_END - end[1], BEND_END - end[0]))


if __name__ == "__main__":
    main()
