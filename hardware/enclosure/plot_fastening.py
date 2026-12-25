#!/usr/bin/env python3
"""Ways to screw the enclosure together, drawn to scale side by side for the user to choose (system Python).

    python3 hardware/enclosure/plot_fastening.py        writes fastening-options.png

The model's first fastening (a square nut in a pocket open towards the board) does not hold the front shell:
PLAN.md section 4.3. Each column here is one way to do it: on top a cut north-south through the north-west
screw, below it the same corner of the front shell seen from the board's side, then what it needs and costs.
The north-west corner is drawn because the display's glass is closest there.

The shells' heights and the board come from case_params.py and placement.py. The fasteners are typed in
here, with where each number was read:
  screws      ISO 7045 pan head M2.5: head 5.0 x 2.0. ISO 7046 countersunk M2.5: head 4.7 x 1.5 (fasten.it)
  square nut  DIN 562 M2.5: 5.0 across (4.7 to 5.0), 1.6 thick (1.2 to 1.6) (fasten.it)
  hex nut     ISO 4032 M2.5: 5.0 across flats, 5.45 or more across corners, 2.0 thick (1.75 to 2.0) (fasten.it)
  inserts     no one standard. CNC Kitchen M2.5: 4.0 long, 4.6 across, hole 4.0, wall 1.6 (its retailers'
              table). SPIROL series 29 short M2.5: 3.56 long, 4.75 across. Unbranded ones are sold 2.5 to
              3 mm long and 3.5 to 4.0 across; the drawing takes 3.0 long, 4.0 across, hole 3.6
  self-tapping screws for plastic: EJOT's rule for its PT screws, hole 0.85 d and depth 2 d or more
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "host", "tools"))
import placement as pl  # noqa: E402
from case_params import (D, G, GN, HOLES, LAYER, PLAN, T_DISPLAY, T_PCB, WALL, WIN, Z_BACK_IN, Z_BACK_OUT,  # noqa: E402
                         Z_FRONT_IN, Z_FRONT_OUT)

PLAN = dict(PLAN, post=5.0, nut=(5.2, 1.7))      # the model as it was when this was drawn; option 4 has been built since
plt.rcParams["font.family"] = ["Heiti TC", "Arial Unicode MS", "sans-serif"]
GREEN, EDGE, CASE, CASE2, GLASS, STEEL, BRASS, BAD = "#cfe8cf", "#1b5e20", "#f1c9a5", "#e3b48a", "#bbdefb", "#b0bec5", "#ffd54f", "#b00020"
BROWN = "#8a3b12"

HX, HY = HOLES[0]                      # the north-west hole
BOARD_HOLE = 2.7
PAN, CSK = (5.0, 2.0), (4.7, 1.5)      # head diameter and height
SQUARE_NUT, HEX_NUT = (5.0, 1.6), (5.0, 2.0)
BACK_POST = PLAN["post"]
SKIN_MIN = 1.0                         # least plastic left at the front face under a hole, five layers
INSERT_WALL = 1.4                      # plastic round an insert's hole, the same in the front shell and the back cover
# How much further than drawn a screw's tip may reach: a 10 mm screw 0.29 mm long (js15, from memory) on a
# board 10 % thin (JLCPCB's tolerance, 0.16 mm). Review of 2026-12-05: the first drawing of the nut in a
# slot left 0.4 mm and the screw could have stopped on the front skin before it clamped anything.
REACH = 0.29 + 0.1 * T_PCB

# Heights z are from the board's display side, positive towards the front; the screw's length is counted
# from under its head, or from the top of a countersunk head.
OPTIONS = [
    dict(key="now", title="現在的模型（有缺陷）", post=PLAN["boss"], screw=("pan", 2.5, 10.0),
         pocket=(0.0, PLAN["nut"][1]), nut=(0.0, SQUARE_NUT[1]), bore=(PLAN["screw"], Z_FRONT_IN + 0.8)),
    dict(key="slot", title="① 螺帽從側面插", block=(6.5, 6.9), screw=("pan", 2.5, 10.0),
         pocket=(1.0, 3.4), nut=(1.0, 1.0 + SQUARE_NUT[1]), bore=(PLAN["screw"], 3.6)),
    dict(key="insert", title="② 短的熱熔銅套", post=3.6 + 2 * INSERT_WALL, fused=True, screw=("pan", 2.5, 10.0),
         insert=(0.0, 3.0, 4.0), bore=(3.6, 3.6)),
    dict(key="tap", title="③ 自攻螺絲直接鎖進塑膠", post=PLAN["boss"], screw=("pan", 2.6, 10.0), bore=(2.2, 3.6)),
    dict(key="front", title="④ 螺絲改從正面鎖", post=PLAN["boss"], screw=("csk", 2.5, 10.0),
         back_post=3.6 + 2 * INSERT_WALL, back_insert=(4.0, 4.0), back_bore=(3.6, 4.6)),
]


def tip(o):
    """Where the screw ends, as a height."""
    kind, _, length = o["screw"]
    return Z_BACK_OUT + length if kind == "pan" else Z_FRONT_OUT - length


def numbers(o):
    """What the drawing shows, worked out once: thread held, plastic left at the front, post to the glass."""
    n = {"tip": tip(o)}
    edge = HY + (o["block"][1] - HY if "block" in o else o["post"] / 2)
    n["glass"] = D[1] - edge
    if "bore" in o:
        n["skin"] = Z_FRONT_OUT - max(o["bore"][1], o.get("pocket", (0, 0))[1])
        n["spare"] = o["bore"][1] - n["tip"]
    if "nut" in o:
        n["held"] = min(n["tip"], o["nut"][1]) - o["nut"][0]
    elif "insert" in o:
        n["held"] = min(n["tip"], o["insert"][1]) - o["insert"][0]
    elif o["key"] == "tap":
        n["held"] = n["tip"]
    else:                                   # from the front, into an insert in the back cover's post
        top = -T_PCB
        n["held"] = top - max(n["tip"], top - o["back_insert"][0])
        n["skin"] = (top - o["back_bore"][1]) - Z_BACK_OUT          # left of the back cover under the hole
        n["spare"] = n["tip"] - (top - o["back_bore"][1])
    return n


def checks():
    """What has to hold for a drawing to be worth showing. The model as it is fails by its load path, not
    by a number, so it is left out."""
    for o in OPTIONS[1:]:
        n = numbers(o)
        assert n["skin"] >= SKIN_MIN - 1e-9, (o["key"], n)
        assert n["spare"] >= REACH + 0.2 - 1e-9, (o["key"], n)
        assert n["glass"] >= 0.8 - 1e-9, (o["key"], n)
        if "nut" in o:                                               # a hex nut has to fit under the lid as well
            assert o["pocket"][1] - o["pocket"][0] - HEX_NUT[1] >= 0.4 - 1e-9, o["pocket"]
        for z in [o["bore"][1]] + list(o.get("pocket", ())) if "bore" in o else [o["back_bore"][1]]:
            assert abs(z / LAYER - round(z / LAYER)) < 1e-6, (o["key"], z)   # Z_FRONT_OUT is on the layers too


def shell_section(ax, o):
    """The cut north-south through the screw: the horizontal axis is the board's y, the vertical one z."""
    y0, y1 = -(GN + WALL), 11.2
    # front shell: front wall, north wall down to the back cover. The window is not in this cut: it starts
    # at x 5.1 and the cut is at x 3.5. The glass starts at x 3.6 and is drawn, 0.1 mm behind the cut.
    ax.add_patch(Polygon([(y0, Z_FRONT_OUT), (y1, Z_FRONT_OUT), (y1, Z_FRONT_IN),
                          (-GN, Z_FRONT_IN), (-GN, Z_BACK_IN), (y0, Z_BACK_IN)], closed=True, fc=CASE, ec=BROWN, lw=1.0, zorder=2))
    ax.add_patch(Rectangle((y0, Z_BACK_OUT), y1 - y0, PLAN["back"], fc=CASE2, ec=BROWN, lw=1.0, zorder=2))     # back cover
    for a, b in ((0, HY - BOARD_HOLE / 2), (HY + BOARD_HOLE / 2, y1)):                                          # board
        ax.add_patch(Rectangle((a, -T_PCB), b - a, T_PCB, fc=GREEN, ec=EDGE, lw=1.0, zorder=3))
    ax.add_patch(Rectangle((D[1], PLAN["tape"]), y1 - D[1], T_DISPLAY, fc=GLASS, ec="#1565c0", lw=1.0, zorder=3))
    ax.text(D[1] + 1.7, PLAN["tape"] + T_DISPLAY / 2, "螢幕", ha="center", va="center", fontsize=9, zorder=4)
    # the front shell's post or block
    half = (o["block"][1] - HY) if "block" in o else o["post"] / 2
    north = -GN if "block" in o or o.get("fused") else HY - o["post"] / 2
    ax.add_patch(Rectangle((north, 0), HY + half - north, Z_FRONT_IN + 0.02, fc=CASE, ec=BROWN, lw=1.0, zorder=2))
    ax.plot([north + 0.02, HY + half - 0.02], [Z_FRONT_IN + 0.01] * 2, color=CASE, lw=1.6, zorder=2.5)          # one piece with the wall
    # the back cover's post
    bp = o.get("back_post", BACK_POST) / 2
    ax.add_patch(Rectangle((HY - bp, Z_BACK_IN - 0.02), 2 * bp, -T_PCB - Z_BACK_IN + 0.02, fc=CASE2, ec=BROWN, lw=1.0, zorder=2))
    ax.plot([HY - bp + 0.02, HY + bp - 0.02], [Z_BACK_IN - 0.01] * 2, color=CASE2, lw=1.6, zorder=2.5)
    white = dict(fc="white", ec=BROWN, lw=0.8, zorder=4)
    kind, d, length = o["screw"]
    if kind == "pan":
        ax.add_patch(Rectangle((HY - PLAN["screw"] / 2, Z_BACK_OUT - 0.02), PLAN["screw"], -T_PCB - Z_BACK_OUT + 0.02, **white))   # through cover and post
        if "pocket" in o:
            w = PLAN["nut"][0]
            ax.add_patch(Rectangle((HY - w / 2, o["pocket"][0]), w, o["pocket"][1] - o["pocket"][0], **white))
        bd, bz = o["bore"]
        ax.add_patch(Rectangle((HY - bd / 2, 0), bd, bz, **white))
        if "nut" in o:
            ax.add_patch(Rectangle((HY - SQUARE_NUT[0] / 2, o["nut"][0]), SQUARE_NUT[0], o["nut"][1] - o["nut"][0], fc=BRASS, ec="#8d6e00", lw=1.0, zorder=5))
        if "insert" in o:
            z0, z1, od = o["insert"]
            ax.add_patch(Rectangle((HY - od / 2, z0), od, z1 - z0, fc=BRASS, ec="#8d6e00", lw=1.0, hatch="|||", zorder=5))
        ax.add_patch(Rectangle((HY - d / 2, Z_BACK_OUT), d, length, fc=STEEL, ec="#37474f", lw=1.0, zorder=6))
        ax.add_patch(Rectangle((HY - PAN[0] / 2, Z_BACK_OUT - PAN[1]), PAN[0], PAN[1], fc=STEEL, ec="#37474f", lw=1.0, zorder=6))
    else:
        ax.add_patch(Rectangle((HY - PLAN["screw"] / 2, 0), PLAN["screw"], Z_FRONT_OUT + 0.02, **white))        # through the front shell
        bd, bz = o["back_bore"]
        ax.add_patch(Rectangle((HY - bd / 2, -T_PCB - bz), bd, bz, **white))
        il, iod = o["back_insert"]
        ax.add_patch(Rectangle((HY - iod / 2, -T_PCB - il), iod, il, fc=BRASS, ec="#8d6e00", lw=1.0, hatch="|||", zorder=5))
        ax.add_patch(Rectangle((HY - d / 2, Z_FRONT_OUT - length), d, length, fc=STEEL, ec="#37474f", lw=1.0, zorder=6))
        cone = (CSK[0] - d) / 2                                      # a 90 degree head
        ax.add_patch(Polygon([(HY - CSK[0] / 2, Z_FRONT_OUT), (HY + CSK[0] / 2, Z_FRONT_OUT), (HY + d / 2, Z_FRONT_OUT - cone),
                              (HY - d / 2, Z_FRONT_OUT - cone)], closed=True, fc=STEEL, ec="#37474f", lw=1.0, zorder=7))
    def tag(text, xy, at, color="#333333"):
        ax.annotate(text, xy=xy, xytext=at, ha="center", va="center", fontsize=9, color=color, zorder=9,
                    arrowprops=dict(arrowstyle="-", color=color, lw=0.7, shrinkA=1, shrinkB=1))
    if o["key"] == "now":
        tag("正面殼", (8.6, Z_FRONT_OUT - 0.5), (9.6, Z_FRONT_OUT + 0.7))
        tag("背蓋", (9.5, Z_BACK_OUT + 0.6), (9.5, Z_BACK_OUT - 1.2))
        tag("板子", (9.0, -T_PCB / 2), (9.9, -3.2))
        tag("螺帽貼著板子", (HY + 2.2, 0.8), (HY + 5.4, -4.6), BAD)
    elif o["key"] == "slot":
        tag("螺帽", (HY + 2.2, 1.8), (HY + 6.0, -3.4), "#8d6e00")
        tag("這層料被壓在\n螺帽和板子之間", (HY - 2.0, 0.5), (HY + 5.2, -5.2), BROWN)
    elif o["key"] == "insert":
        tag("銅套", (HY + 1.8, 1.5), (HY + 5.6, -3.4), "#8d6e00")
    elif o["key"] == "tap":
        tag("螺紋直接咬在\n塑膠上", (HY + 1.2, 1.4), (HY + 5.6, -3.8), BROWN)
    else:
        tag("螺絲頭", (HY + 1.9, Z_FRONT_OUT - 0.4), (HY + 5.4, Z_FRONT_OUT + 0.7), "#37474f")
        tag("銅套在\n背蓋的柱子裡", (HY + 1.9, -3.6), (HY + 6.0, -3.4), "#8d6e00")
    ax.text(y0 - 0.2, Z_FRONT_OUT + 0.55, "正面 ↑", ha="left", va="center", fontsize=8.5, color="#555555")
    ax.text(y0 - 0.2, Z_BACK_OUT - 2.75, "背面 ↓", ha="left", va="center", fontsize=8.5, color="#555555")
    ax.set_xlim(y0 - 0.6, y1)
    ax.set_ylim(Z_BACK_OUT - 3.2, Z_FRONT_OUT + 1.0)
    ax.set_aspect("equal")
    ax.axis("off")


def corner_front(ax, o):
    """Option 4's corner seen from the front, as the user sees it: east and west change sides."""
    x0, y0 = -(G + WALL), -(GN + WALL)
    r = pl.RADIUS + G + WALL
    ax.add_patch(FancyBboxPatch((x0 + r, y0 + r), 60, 60, boxstyle="round,pad=%.2f" % r, fc=CASE, ec=BROWN, lw=1.0, zorder=1))
    c = PLAN["front"] - PLAN["window_lip"]
    ax.add_patch(Rectangle((WIN[0] - c, WIN[1] - c), 40, 40, fc="#ecd3b6", ec=BROWN, lw=0.9, zorder=2))        # the window's slope
    ax.add_patch(Rectangle((WIN[0], WIN[1]), 40, 40, fc="#e9ebe4", ec=BROWN, lw=1.2, zorder=3))
    ax.text(WIN[0] + 4.2, WIN[1] + 0.9, "螢幕窗", ha="center", va="center", fontsize=9, zorder=4)
    ax.add_patch(Circle((HX, HY), CSK[0] / 2, fc=STEEL, ec="#37474f", lw=1.0, zorder=5))
    for a, b in (((HX - 1.1, HY), (HX + 1.1, HY)), ((HX, HY - 1.1), (HX, HY + 1.1))):                           # the cross recess
        ax.plot([a[0], b[0]], [a[1], b[1]], color="#37474f", lw=1.6, zorder=6)
    ax.text(HX + 5.2, HY - 2.6, "螺絲頭 ø%.1f，和殼面齊平" % CSK[0], ha="center", va="center", fontsize=9, color="#37474f", zorder=6)
    ax.text(6.0, y0 - 0.1, "這一格是從正面看（你看到的樣子）", ha="center", va="bottom", fontsize=9.5, color="#333333")
    ax.set_xlim(13.6, x0 - 0.6)
    ax.set_ylim(11.0, y0 - 0.6)
    ax.set_aspect("equal")
    ax.axis("off")


def corner_plan(ax, o):
    """The same corner of the front shell seen from the board's side, the board taken away: x east, y south."""
    if o["key"] == "front":
        return corner_front(ax, o)
    x0, y0 = -(G + WALL), -(GN + WALL)
    r = pl.RADIUS + G + WALL
    ax.add_patch(FancyBboxPatch((x0 + r, y0 + r), 60, 60, boxstyle="round,pad=%.2f" % r, fc=CASE, ec=BROWN, lw=1.0, zorder=1))
    ri = r - WALL
    ax.add_patch(FancyBboxPatch((x0 + WALL + ri, y0 + WALL + ri), 60, 60, boxstyle="round,pad=%.2f" % ri, fc="#f8e6d4", ec=BROWN, lw=0.8, zorder=2))
    ax.add_patch(Rectangle((D[0], D[1]), 40, 40, fc=GLASS, ec="#1565c0", lw=1.0, alpha=0.75, zorder=3))
    ax.text(D[0] + 5.6, D[1] + 1.5, "螢幕玻璃", ha="center", va="center", fontsize=9, zorder=4)
    if "block" in o:
        bx, by = o["block"]
        ax.add_patch(Rectangle((-G, -GN), bx + G, by + GN, fc=CASE, ec=BROWN, lw=1.0, zorder=4))
        w = PLAN["nut"][0]
        ax.add_patch(Rectangle((bx, HY - w / 2), 6.0, w, fc="#fdf3e7", ec=BROWN, lw=0.8, ls="--", zorder=4))             # the groove the nut comes in by
        ax.add_patch(Rectangle((HX - w / 2, HY - w / 2), bx - (HX - w / 2), w, fc="none", ec=BROWN, lw=0.9, ls=":", zorder=5))   # the pocket, under its lid
        ax.add_patch(Rectangle((bx + 0.9, HY - SQUARE_NUT[0] / 2), SQUARE_NUT[0], SQUARE_NUT[0], fc=BRASS, ec="#8d6e00", lw=1.0, zorder=6))
        ax.add_patch(Circle((bx + 0.9 + SQUARE_NUT[0] / 2, HY), 1.05, fc="white", ec="#8d6e00", lw=0.8, zorder=7))
        ax.annotate("", xy=(bx - 1.6, HY), xytext=(bx + 0.9, HY), arrowprops=dict(arrowstyle="->", color="#8d6e00", lw=1.6), zorder=8)
        ax.add_patch(Circle((HX, HY), PLAN["screw"] / 2, fc="white", ec=BROWN, lw=0.9, zorder=6))
        ax.text(bx + 3.4, HY - w / 2 - 0.75, "螺帽從這裡推進去", ha="center", va="center", fontsize=9, color="#8d6e00", zorder=8)
        ax.text(HX, by + 0.0 - 0.55, "點線：凹槽，上面有一層料蓋著", ha="center", va="center", fontsize=8, color=BROWN, zorder=8)
    else:
        ax.add_patch(Circle((HX, HY), o["post"] / 2, fc=CASE, ec=BROWN, lw=1.0, zorder=4))
        if o.get("fused"):                               # one piece with the corner: no slit between post and walls
            ax.add_patch(Rectangle((-G, -GN), HX + G, HY + GN, fc=CASE, ec="none", zorder=4.1))
            ax.plot([-G, -G, HX], [HY, -GN, -GN], color=CASE, lw=2.0, zorder=4.2)
            ax.plot([HX, HX + o["post"] / 2], [-GN, -GN], color=BROWN, lw=0.0)
            ax.add_patch(Rectangle((HX, -GN), o["post"] / 2, HY + GN, fc=CASE, ec="none", zorder=4.1))
            ax.add_patch(Rectangle((-G, HY), HX + G, o["post"] / 2, fc=CASE, ec="none", zorder=4.1))
            ax.plot([HX + o["post"] / 2, HX + o["post"] / 2], [-GN, HY], color=BROWN, lw=1.0, zorder=4.3)
            ax.plot([-G, HX], [HY + o["post"] / 2, HY + o["post"] / 2], color=BROWN, lw=1.0, zorder=4.3)
            ax.add_patch(Circle((HX, HY), o["post"] / 2, fc=CASE, ec="none", zorder=4.2))
            from matplotlib.patches import Arc
            ax.add_patch(Arc((HX, HY), o["post"], o["post"], theta1=0, theta2=90, ec=BROWN, lw=1.0, zorder=4.3))
        if o["key"] == "now":
            w = PLAN["nut"][0]
            ax.add_patch(Rectangle((HX - w / 2, HY - w / 2), w, w, fc="white", ec=BAD, lw=1.2, zorder=5))
            ax.add_patch(Rectangle((HX - 2.5, HY - 2.5), 5.0, 5.0, fc=BRASS, ec="#8d6e00", lw=1.0, zorder=6))
            ax.add_patch(Circle((HX, HY), 1.05, fc="white", ec="#8d6e00", lw=0.8, zorder=7))
        elif "insert" in o:
            ax.add_patch(Circle((HX, HY), o["insert"][2] / 2, fc=BRASS, ec="#8d6e00", lw=1.0, hatch="|||", zorder=6))
            ax.add_patch(Circle((HX, HY), 1.05, fc="white", ec="#8d6e00", lw=0.8, zorder=7))
        elif o["key"] == "tap":
            ax.add_patch(Circle((HX, HY), o["bore"][0] / 2, fc="white", ec=BROWN, lw=0.9, zorder=6))
        else:
            ax.add_patch(Circle((HX, HY), PLAN["screw"] / 2, fc="white", ec=BROWN, lw=0.9, zorder=6))
    ax.set_xlim(x0 - 0.6, 13.6)
    ax.set_ylim(11.0, y0 - 0.6)
    ax.set_aspect("equal")
    ax.axis("off")


def notes(o):
    n = numbers(o)
    if o["key"] == "now":
        return BAD, ["螺帽的凹槽朝板子開口。",
                     "螺絲鎖緊時螺帽直接貼在板子上，",
                     "正面殼沒有被夾住。",
                     "",
                     "凹槽 5.2 mm 見方，比 ø%.1f 的柱子大，" % o["post"],
                     "板子在柱子上幾乎沒有座面。"]
    if o["key"] == "slot":
        return "#222222", ["要買：M2.5 × 10 圓頭螺絲、M2.5 螺帽各 4 個",
                           "（薄方螺帽 5 × 1.6；一般六角螺帽 5 × 2.0 也放得下）",
                           "螺帽和板子之間有 %.1f mm 的料，鎖緊是壓這層料；" % o["pocket"][0],
                           "三件都被夾住，不用加熱，可以反覆拆裝",
                           "螺紋咬合：整顆螺帽（%.1f mm）" % n["held"],
                           "正面留下的料 %.1f mm" % n["skin"],
                           "代價：螺絲拿掉後螺帽是鬆的，會滑出來，要點一滴膠",
                           "　　　凹槽上面那層料是懸空搭橋印的，中間還有孔，",
                           "　　　要多印一層封住、印完再鑽穿，尺寸要試印",
                           "　　　柱子離玻璃 %.1f mm（現在是 1.2），螢幕是手貼的" % n["glass"],
                           "　　　背面凸出四個 2 mm 高的螺絲頭"]
    if o["key"] == "insert":
        return "#222222", ["要買：M2.5 × 10 圓頭螺絲、短的 M2.5 熱熔銅套各 4 個",
                           "（長 2.5 到 3 mm、外徑 3.5 到 4 mm 的通用品）",
                           "銅套用烙鐵從板子這一側壓進柱子，和柱頂齊平",
                           "可以反覆拆裝，裝好後沒有會掉的零件",
                           "螺紋咬合 %.1f mm" % n["held"],
                           "正面留下的料 %.1f mm；柱子離玻璃 %.1f mm" % (n["skin"], n["glass"]),
                           "代價：要用烙鐵；加熱的地方離正面只有 %.1f mm，" % n["skin"],
                           "　　　正面可能留痕，烙鐵頭不能伸過銅套",
                           "　　　正面殼只靠銅套咬住 3 mm 的塑膠固定",
                           "　　　孔徑要照買到的銅套試",
                           "　　　背面凸出四個 2 mm 高的螺絲頭"]
    if o["key"] == "tap":
        return "#222222", ["要買：M2.6 × 10 塑膠用自攻螺絲 4 支（要平尾的）",
                           "柱子留 ø%.1f 的底孔，螺絲自己攻出螺紋" % o["bore"][0],
                           "三件都被夾住，零件最少，不用加熱",
                           "螺絲伸進塑膠 %.1f mm，扣掉前端不完整的牙，" % n["held"],
                           "有效的螺紋大約 2 mm，不到螺絲直徑的 1 倍；",
                           "一般建議 2 倍以上（5.2 mm），這裡放不下",
                           "正面留下的料 %.1f mm；柱子離玻璃 %.1f mm" % (n["skin"], n["glass"]),
                           "代價：每拆裝一次塑膠的螺紋就磨掉一些，",
                           "　　　能拆裝的次數有限",
                           "　　　背面凸出四個 2 mm 高的螺絲頭"]
    return "#222222", ["要買：M2.5 × 10 平頭（沉頭）螺絲、M2.5 熱熔銅套各 4 個",
                       "銅套壓進背蓋的柱子，那邊有 %.1f mm 的料，" % (-T_PCB - Z_BACK_OUT),
                       "放得下一般 4 mm 長的銅套",
                       "螺絲頭直接夾住正面殼；可以反覆拆裝",
                       "螺紋咬合 %.1f mm；背面是平的" % n["held"],
                       "代價：正面四個角看得到螺絲頭",
                       "　　　要用烙鐵；加熱的地方離背面 %.1f mm" % n["skin"],
                       "　　　背蓋只靠銅套咬住 4 mm 的塑膠固定",
                       "　　　孔徑要照買到的銅套試",
                       "　　　背蓋的柱子要從 ø%.1f 加粗到 ø%.1f" % (BACK_POST, o["back_post"])]


def draw(path):
    checks()
    fig = plt.figure(figsize=(26, 13.8))
    gs = fig.add_gridspec(3, len(OPTIONS), height_ratios=[1.0, 0.86, 0.74], left=0.01, right=0.99, top=0.9, bottom=0.01, wspace=0.03, hspace=0.04)
    for i, o in enumerate(OPTIONS):
        ax = fig.add_subplot(gs[0, i])
        shell_section(ax, o)
        ax.set_title(o["title"], fontsize=15, color=BAD if o["key"] == "now" else "black", pad=8)
        ax = fig.add_subplot(gs[1, i])
        corner_plan(ax, o)
        ax = fig.add_subplot(gs[2, i])
        ax.axis("off")
        color, lines = notes(o)
        ax.text(0.03, 0.98, "\n".join(lines), ha="left", va="top", fontsize=10.8, color=color, linespacing=1.55, transform=ax.transAxes)
    fig.suptitle("外殼的螺絲怎麼鎖：四種做法（西北角，按比例）。上排是切過螺絲的剖面，中排是同一個角從板子那一面看正面殼（④ 是從正面看）\n"
                 "橘色是外殼（深一點的是背蓋），綠色是電路板，灰色是螺絲，黃色是螺帽或銅套", fontsize=15, y=0.985)
    fig.savefig(path, dpi=100, facecolor="white")
    print("wrote", path)
    for o in OPTIONS:
        print(o["key"], {k: round(v, 2) for k, v in numbers(o).items()})


if __name__ == "__main__":
    draw(os.path.join(HERE, "fastening-options.png"))
