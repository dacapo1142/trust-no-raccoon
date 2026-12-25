#!/usr/bin/env python3
"""Two ways to bring J6 1.5 mm further out, drawn to scale for the user to choose (system Python).

    python3 tools/plot_pogo_edge.py        writes pogo-edge-options.png

Since A9 the face of J6 stands 1.8 mm past the south edge, 0.3 mm out of the enclosure's wall. Left: the
connector alone moves and 1.8 of its 4.0 mm hang over the edge. Right: the board grows a lip under it that
stops 0.3 mm inside the enclosure's outer face, so that the connector overhangs the lip by 0.6 mm. On top a
cut north-south through the connector, front of the device up; below it the south edge seen from the
component side.

The board is read from placement.py, the connector from vrml.POGO (LXWCONN's drawing) and the enclosure
from hardware/enclosure/case_params.py. Where the magnets sit inside the housing and where the tails leave
it are not on the drawing: the magnets are drawn at the face, as the render model has them.

An independent review on 2026-12-05 found the dimensions right and the first notes wrong: the wall never
stops the housing (it would have to turn 15 degrees first), and a push on the module cannot be harder than
the magnets hold, so the load on the two tails is small either way. What tells the two apart is whether the
part lies flat by itself while JLCPCB solders it, and what JLCPCB sees past the board edge.
"""
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, Polygon, Rectangle  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "enclosure"))
import placement as pl  # noqa: E402
import vrml  # noqa: E402
from case_params import G, GN, LAYER, PLAN, T_PCB, WALL, Z_BACK_IN, Z_BACK_OUT, Z_FRONT_IN, Z_FRONT_OUT  # noqa: E402

plt.rcParams["font.family"] = ["Heiti TC", "Arial Unicode MS", "sans-serif"]
GREEN, EDGE, CASE, CASE2, BODY, BROWN, RED = "#cfe8cf", "#1b5e20", "#f1c9a5", "#e3b48a", "#5f666d", "#8a3b12", "#b00020"
C = vrml.POGO
W, H, X = pl.W, pl.H, pl.POGO_X
FACE = H + pl.POGO_OUT                  # the mating face
BACK = FACE - C["depth"]                # the housing's back
HOLES = pl.J6_Y
WALL_IN, WALL_OUT = H + G, H + G + WALL
PROUD = FACE - WALL_OUT                 # the face out of the enclosure
LIP = G + WALL - 0.3                    # a lip that stops 0.3 mm inside the enclosure's outer face: the board's
                                        # outline is +-0.2 mm and the lip must never stand out of the case
LIP_W = C["width"]                      # as wide as the housing: its side tabs lie north of the edge
NOTCH = C["over_tabs"] / 2 + PLAN["fit"]                     # half the notch of the model when the choice was made
                                                             # (15.8 mm; 14.8 since the review of A10)
UNDER = math.ceil(PLAN["fit"] / LAYER - 0.001) * LAYER       # the notch starts this far before the component side
HOLE, TAIL = 1.0, 0.7                   # the footprint's holes and the part's tails
TILT = math.degrees(math.atan((HOLE - TAIL) / T_PCB))        # how far a tail can lean in its hole


def notch_floor(lip):
    """Where the south wall ends under the connector, z from the display side. With a lip the notch has to let
    the board through: one layer before the display side."""
    return LAYER if lip else -T_PCB + UNDER


def rounded(x0, y0, x1, y1, r, n=12):
    """A rectangle with rounded corners as a polygon."""
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        pts += [(cx + r * math.cos(math.radians(a0 + 90 * i / n)), cy + r * math.sin(math.radians(a0 + 90 * i / n))) for i in range(n + 1)]
    return pts


def section(ax, lip):
    """Cut through the middle of the connector. Horizontal: the board's y, south to the right. Vertical: z from
    the board's display side, the front of the device up; the connector hangs under the board."""
    y0, y1 = 55.5, 72.3
    edge = H + (LIP if lip else 0)
    floor = notch_floor(lip)
    ax.add_patch(Rectangle((y0, -T_PCB), edge - y0, T_PCB, fc=GREEN, ec=EDGE, lw=1.0, zorder=3))
    if lip:
        ax.plot([H, H], [-T_PCB, 0], color=EDGE, lw=0.8, ls=":", zorder=4)
    # enclosure: front wall, the south wall down to the notch's floor, the back cover
    ax.add_patch(Polygon([(y0, Z_FRONT_IN), (WALL_IN, Z_FRONT_IN), (WALL_IN, floor), (WALL_OUT, floor), (WALL_OUT, Z_FRONT_OUT),
                          (y0, Z_FRONT_OUT)], closed=True, fc=CASE, ec=BROWN, lw=1.0, zorder=2))
    ax.add_patch(Rectangle((y0, Z_BACK_OUT), WALL_OUT - y0, PLAN["back"], fc=CASE2, ec=BROWN, lw=1.0, zorder=2))
    # the connector: housing, a contact and magnet at the face, the tail back to its hole and through the board
    top = -T_PCB
    ax.add_patch(Rectangle((BACK, top - C["height"]), C["depth"], C["height"], fc=BODY, ec="#222222", lw=1.0, zorder=5))
    ax.add_patch(Rectangle((FACE - 1.2, top - C["height"] / 2 - 1.3), 1.2, 2.6, fc="#c9ccd1", ec="#555555", lw=0.8, zorder=6))
    ax.plot([BACK, HOLES, HOLES], [top - 0.5, top - 0.5, 0.05], color="#d4a017", lw=2.6, solid_capstyle="butt", zorder=6)
    # the module's half, mated
    ax.add_patch(Rectangle((FACE, top - C["height"]), C["depth"], C["height"], fc="none", ec="#555555", lw=1.0, ls="--", zorder=5))
    ax.text(FACE + C["depth"] / 2, top - C["height"] / 2, "模組的\n那一半", ha="center", va="center", fontsize=9, color="#555555")
    ax.text(57.6, -T_PCB / 2, "板子", ha="center", va="center", fontsize=9.5, zorder=6)
    ax.text(BACK + 1.3, top - C["height"] + 0.65, "J6", ha="center", va="center", fontsize=10, color="white", zorder=7)
    ax.text(57.6, (Z_FRONT_IN + Z_FRONT_OUT) / 2, "正面殼", ha="center", va="center", fontsize=9.5)
    ax.text(57.6, Z_BACK_OUT + PLAN["back"] / 2, "背蓋", ha="center", va="center", fontsize=9.5)
    ax.annotate("磁鐵和接點\n在座面這一端", xy=(FACE - 0.6, top - C["height"] / 2 - 1.3), xytext=(FACE + 2.6, Z_BACK_OUT - 1.6),
                ha="center", va="center", fontsize=9, color="#444444", arrowprops=dict(arrowstyle="-", color="#444444", lw=0.7))

    def dim(a, b, z, text, color=RED):
        ax.annotate("", xy=(a, z), xytext=(b, z), arrowprops=dict(arrowstyle="<->", color=color, lw=1.1))
        ax.text((a + b) / 2, z + 0.55, text, ha="center", va="center", fontsize=9.5, color=color)
    over = FACE - edge
    dim(edge, FACE, Z_FRONT_OUT + 0.9, "懸在板緣外 %.1f" % over)
    dim(WALL_OUT, FACE, Z_BACK_OUT - 0.9, "凸出殼面 %.1f" % PROUD, "#444444")
    if lip:
        ax.annotate("板子多伸出的一塊，托著本體；\n殼壁的缺口要比現在多開 %.1f mm" % (floor - notch_floor(False)), xy=(H + LIP / 2, -T_PCB / 2),
                    xytext=(60.4, 1.15), ha="center", va="center", fontsize=9, color=EDGE, arrowprops=dict(arrowstyle="-", color=EDGE, lw=0.7))
    else:
        ax.annotate("本體有 %.1f mm 沒有貼著板子；\n殼壁在旁邊 %.1f mm，但扶不到它" % (over, UNDER), xy=(H + over / 2, top), xytext=(60.4, 1.15),
                    ha="center", va="center", fontsize=9, color=RED, arrowprops=dict(arrowstyle="-", color=RED, lw=0.7))
    ax.text(y0 + 0.1, Z_FRONT_OUT + 1.6, "正面 ↑", ha="left", va="center", fontsize=8.5, color="#555555")
    ax.text(y0 + 0.1, Z_BACK_OUT - 1.8, "背面 ↓", ha="left", va="center", fontsize=8.5, color="#555555")
    ax.set_xlim(y0, y1)
    ax.set_ylim(Z_BACK_OUT - 2.6, Z_FRONT_OUT + 2.2)
    ax.set_aspect("equal")
    ax.axis("off")


def plan(ax, lip):
    """The south edge from the component side: x east, y south."""
    x0, x1, y0, y1 = 40.0, W + G + WALL + 0.4, 57.0, 69.2
    # the enclosure's walls, with the notch of the model as it stands
    r = pl.RADIUS + G + WALL
    ax.add_patch(Polygon(rounded(-G - WALL, -GN - WALL, W + G + WALL, H + G + WALL, r), closed=True, fc=CASE, ec=BROWN, lw=1.0, zorder=0))
    ax.add_patch(Polygon(rounded(-G, -GN, W + G, H + G, r - WALL), closed=True, fc="white", ec=BROWN, lw=1.0, zorder=0.5))
    ax.add_patch(Rectangle((X - NOTCH, WALL_IN - 0.06), 2 * NOTCH, WALL + 0.12, fc="white", ec="none", zorder=0.7))
    for s in (-1, 1):
        ax.plot([X + s * NOTCH] * 2, [WALL_IN, WALL_OUT], color=BROWN, lw=1.0, zorder=0.8)
    # the board: its south-east corner is an arc
    R = pl.RADIUS
    pts = [(x0, y0 - 5), (W, y0 - 5)] + [(W - R + R * math.cos(math.radians(a)), H - R + R * math.sin(math.radians(a))) for a in range(0, 91, 6)]
    if lip:
        pts += [(X + LIP_W / 2, H), (X + LIP_W / 2, H + LIP), (X - LIP_W / 2, H + LIP), (X - LIP_W / 2, H)]
    pts += [(x0, H)]
    ax.add_patch(Polygon(pts, closed=True, fc=GREEN, ec=EDGE, lw=1.2, zorder=2))
    w, t = C["width"] / 2, C["over_tabs"] / 2
    ax.add_patch(Rectangle((X - w, BACK), 2 * w, C["depth"], fc=BODY, ec="#222222", lw=1.0, alpha=0.6, zorder=4))
    for s in (-1, 1):
        ax.add_patch(Rectangle((X + w if s > 0 else X - t, FACE - 3.0), t - w, 1.0, fc=BODY, ec="#222222", lw=1.0, alpha=0.6, zorder=4))
        ax.add_patch(Circle((X + s * C["pitch"] / 2, HOLES), 0.75, fc="#d4a017", ec="#7a5c00", lw=0.8, zorder=5))
    ax.add_patch(Circle(pl.PLACE["MECH"]["H4"][:2], 1.35, fc="white", ec=EDGE, lw=1.0, zorder=3))
    ax.text(X, BACK + C["depth"] / 2, "J6", ha="center", va="center", fontsize=11, color="white", zorder=6)
    ax.text(43.0, 60.2, "板子（零件面）", ha="center", va="center", fontsize=9.5)
    ax.text(42.2, WALL_IN + WALL / 2, "殼壁", ha="center", va="center", fontsize=9)
    ax.text(X, HOLES - 1.5, "兩支焊腳", ha="center", va="center", fontsize=9, color="#7a5c00")
    if lip:
        ax.annotate("多伸出的一塊 %.1f × %.1f mm，\n停在殼面內 %.1f mm" % (LIP_W, LIP, WALL_OUT - H - LIP), xy=(X - LIP_W / 2 + 0.3, H + LIP / 2),
                    xytext=(43.4, 68.3), ha="center", va="center", fontsize=9.5, color=EDGE, arrowprops=dict(arrowstyle="-", color=EDGE, lw=0.7))
    else:
        ax.annotate("板緣是直的", xy=(43.2, H), xytext=(44.0, 68.4), ha="center", va="center",
                    fontsize=9.5, color=EDGE, arrowprops=dict(arrowstyle="-", color=EDGE, lw=0.7))
    ax.set_xlim(x0, x1)
    ax.set_ylim(y1, y0)
    ax.set_aspect("equal")
    ax.axis("off")


def glue(edge):
    """The area of the housing that lies on the board, mm2: where epoxy under it can hold."""
    return (edge - BACK) * C["width"]


NOTES = [
    ["板框不變，70 × 65 mm；板子現在就是這樣（A9）",
     "本體深 %.1f mm，有 %.1f mm 懸在板緣外，磁鐵就在懸空的那一端" % (C["depth"], pl.POGO_OUT),
     "JLCPCB 焊的時候沒有人扶：重心估計就在板緣附近，零件可能往外傾",
     "　（腳 %.1f mm、孔 %.1f mm，最多歪約 %.0f°），座面歪了磁鐵就吸不正。" % (TAIL, HOLE, TILT),
     "　這是估計：磁鐵多大多重，圖面沒有標",
     "本體底下能點膠的面積 %.0f mm²（A8 是 %.0f mm²）" % (glue(H), glue(H) + (pl.POGO_OUT - 0.3) * C["width"]),
     "對 JLCPCB 是零件超出板緣 %.1f mm" % pl.POGO_OUT,
     "補救的辦法：J6 改回自己手焊再補膠（11-30 你決定交給 JLCPCB 焊）"],
    ["板框在 J6 底下多一塊 %.1f × %.1f mm，外形變 70 × %.1f mm" % (LIP_W, LIP, H + LIP),
     "本體只懸出 %.1f mm（A8 是 0.3 mm），自己就放得平" % (pl.POGO_OUT - LIP),
     "本體底下能點膠的面積 %.0f mm²" % glue(H + LIP),
     "對 JLCPCB 是零件超出板緣 %.1f mm" % (pl.POGO_OUT - LIP),
     "代價：",
     "　從外殼的開口看得到那一塊板邊（縮在殼面內 %.1f mm，上面不鋪銅）" % (WALL_OUT - H - LIP),
     "　殼壁的缺口要多開 %.1f mm；按鍵 A 彈片的根有一段就在這面變矮的牆上，還沒重算" % (notch_floor(True) - notch_floor(False)),
     "　板框、製造檔的原點（往南 %.1f mm）和核對程式都要改，改完要再審一次" % LIP],
]
COMMON = ("兩種做法相同的：座面的位置（比殼面凸出 %.1f mm，各種公差加起來大約 ±0.35 mm）、走線、零件。\n"
          "使用時焊腳受的力兩種都不大：模組是磁鐵吸住的，推它的力不會超過磁鐵的吸力。Economic PCBA 收不收超出板緣的零件，兩種都還要問 JLCPCB" % PROUD)


def draw(path):
    fig = plt.figure(figsize=(17, 12.8))
    gs = fig.add_gridspec(3, 2, height_ratios=[1.0, 0.82, 0.46], left=0.02, right=0.98, top=0.875, bottom=0.01, wspace=0.05, hspace=0.05)
    for i, (lip, title) in enumerate(((False, "甲：只有 J6 往外移（之前的圖畫的做法）"), (True, "乙：板子在 J6 底下跟著伸出一塊"))):
        ax = fig.add_subplot(gs[0, i])
        section(ax, lip)
        ax.set_title(title, fontsize=15, pad=6)
        plan(fig.add_subplot(gs[1, i]), lip)
        ax = fig.add_subplot(gs[2, i])
        ax.axis("off")
        ax.text(0.04, 0.98, "\n".join(NOTES[i]), ha="left", va="top", fontsize=11, linespacing=1.55, transform=ax.transAxes)
    fig.suptitle("J6 外移 1.5 mm 的兩種做法（按比例）。上：南北向切過 J6 的剖面，正面朝上；下：從零件面看板子的下緣。"
                 "綠色是電路板，橘色是外殼，深灰是 J6\n" + COMMON, fontsize=12.5, y=0.99)
    fig.savefig(path, dpi=100, facecolor="white")
    print("wrote", path)


if __name__ == "__main__":
    assert abs(PROUD - 0.3) < 1e-9 and abs(LIP - 1.2) < 1e-9 and abs(UNDER - 0.4) < 1e-9, (PROUD, LIP, UNDER)
    print("tilt %.1f deg; glue %.1f / %.1f mm2; notch %.1f mm deeper; overhang %.1f / %.1f" % (
        TILT, glue(H), glue(H + LIP), notch_floor(True) - notch_floor(False), pl.POGO_OUT, pl.POGO_OUT - LIP))
    draw(os.path.join(os.path.dirname(HERE), "pogo-edge-options.png"))
