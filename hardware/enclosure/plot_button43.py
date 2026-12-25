#!/usr/bin/env python3
"""Three front shells for a 6 x 6 mm switch that is 4.3 mm high, to scale (system Python).

    python3 hardware/enclosure/plot_button43.py      writes button-43-options.png

The user decided on 2026-12-24 to buy a common 6 x 6 x 4.3 mm SMD tact switch over the counter (the shop's A2)
instead of the Omron B3FS-1000P, 3.1 mm high, that the shell in case_params.py is made for. The lands on the
board take both. The shop gives no maker, so FAMILY below holds four makers' drawings of the type; the picture
shows the commonest shape, and option 2 is checked against all four. MEASURE THE REAL ONE before the shell is
changed.

Heights z are from the board's display side, up = the front of the device. The board and the present shell
are read from case_params.py. Nothing here changes the model: the three are sketches to choose from.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import case_params as c  # noqa: E402
from case_params import PLAN, pl  # noqa: E402

# The button tongues' figures as they were when this was drawn; since 2026-12-25 the shell has caps instead.
PLAN = dict(PLAN, rest_gap=0.3, tongue=0.6, tongue_w=8.0, tongue_n=4.0, tongue_free=2.0, nub=1.0, slot=0.5)
from shapely.affinity import rotate  # noqa: E402
from shapely.geometry import Polygon as Shape, box  # noqa: E402

plt.rcParams["font.family"] = ["Heiti TC", "Arial Unicode MS", "sans-serif"]
GREEN, EDGE, CASE, CASE_E, MOVE, BODY, PLUNGER = "#cfe8cf", "#1b5e20", "#f1c9a5", "#8a3b12", "#f3a64b", "#8d9399", "#2b2f33"
GLASS, LEAD, RED, BLUE = "#bcd6ee", "#c9ccd0", "#b00020", "#1565c0"

# ---- the switch
SW = dict(body=6.2, body_h=3.5, rivet_h=3.8, rivet_at=2.2, rivet_d=1.15, plunger=3.5, top=4.3, tol=0.2,
          travel=0.25, travel_tol=0.2, span=9.0, shoulder=1.05)
# Above the board: body along the leads (north-south here) and across them, its top, the top of the rivets on
# its corners, the plunger's diameter and top. Read 2026-12-24. Diptronics' body stands 0.1 above its leads'
# undersides and its rivets are 0.5 high (scaled off the drawing at 600 dpi), C&K's 0.3; the other two show no
# figure, 0.3 taken. Travel 0.25 in all, +0.2 at the worst (Omron); height +-0.2 (Omron), +-0.1 (C&K).
FAMILY = {
    "HRO K2-1102SP": (6.0, 6.0, 3.5, 3.8, 3.4, 4.3),
    "C&K PTS645": (6.0, 6.0, 3.45, 3.75, 3.5, 4.3),
    "Diptronics DTSM-61": (6.2, 6.2, 3.6, 4.1, 3.5, 4.4),
    "Omron B3S": (6.0, 6.6, 3.4, 3.7, 3.3, 4.3),
}
# Omron's plungers are ivory or yellow and the A2 in the user's photograph is black, so it is not a B3S: its
# 6.6 mm body has to work at its nominal size only.
NOT_IT = "Omron B3S"
OFF = 0.5              # how far a switch may sit off its place under the shell, soldering and board together (PLAN.md 4.2)
REST = PLAN["rest_gap"]                                              # 0.3, as with the present button
DOWN_MAX = REST + SW["tol"] + SW["travel"] + SW["travel_tol"]
Z_IN, BACK = c.Z_FRONT_IN, -c.Z_BACK_OUT                             # inner face 2.2; the rest of the device 7.2
YB, XB = c.BUTTONS[0][1], c.BUTTONS[0][0]                            # button A, y 57, x 45

# ---- 1: an opening the finger goes to the switch through. The wall goes back to 1.6 mm. The hole takes the
# largest body of the family, OFF to each side, and 0.1 for the print.
A = dict(front=1.6, hole=max(max(f[:2]) for n, f in FAMILY.items() if n != NOT_IT) + 2 * OFF + 0.2)
A["out"] = Z_IN + A["front"]
A["proud"] = SW["top"] - A["out"]
assert A["proud"] - SW["tol"] > SW["travel"], "a low plunger would go below the wall's face when pressed"

# ---- 2: a cap of its own that goes over the switch like a lid. The wall stays 2.4 mm. fit is the user's own
# figure for the sliding cap of an earlier project. The boss is round.
B = dict(front=PLAN["front"], skin=1.0, half=4.8, wall=0.8, fit=0.15, lip=0.8, lip_edge=0.4, plate=0.6, boss_h=0.8, boss=3.4,
         chamfer=0.4, relief=0.7)
B["out"] = Z_IN + B["front"]
B["ceil"] = B["out"] - B["skin"]                                     # under it the wall is cut away for the lip
B["hole"] = B["half"] + B["fit"]
# The lip runs along the cap's north and south side only. Its upper side slopes at 45 degrees (the cap is
# printed with its top on the bed), and the edge of the shell's hole meets that slope `fit` out from the cap:
# (relief: over the switch's leads the lip's inner lower edge is cut back at 45 degrees)
# with the print 0.1 tighter there the cap sits 0.1 lower. So the gap at rest is larger than the tongue's 0.3.
B["slope"] = B["ceil"] + B["fit"]
B["top"] = B["slope"] + 2.4
B["under"] = B["top"] - B["plate"]
B["tip"] = B["under"] - B["boss_h"]                                  # the boss's end when the cap is all the way out
B["rest"] = B["tip"] - SW["top"]
B["bottom"] = B["slope"] - B["lip"] - B["lip_edge"]
B["pocket_ns"] = B["half"] + B["lip"] + 2 * B["fit"]
B["pocket_ew"] = B["half"] + 2 * B["fit"]
B["proud"] = B["top"] - B["out"]
DOWN = B["rest"] + SW["travel"]
assert min(B["tip"] - f[5] for f in FAMILY.values()) - SW["tol"] - 0.1 >= 0.05 - 1e-9     # never rests on a plunger
assert B["lip"] - 2 * B["fit"] >= 0.4 - 1e-9                         # the lip holds with the cap to one side
assert YB - B["pocket_ns"] > pl.DISPLAY[3] and YB + B["pocket_ns"] < c.H + c.G        # clear of glass and wall
assert XB - B["hole"] > pl.FPC[2]                                    # the cap is clear of the display's cable
assert c._on_layers(B["skin"], B["front"], B["plate"], B["plate"] + B["boss_h"], B["top"] - B["slope"], B["top"] - B["bottom"])


def cap_outline(boss=True, lip=True):
    """The cap in a section through the button, (across, z), the switch's place at 0."""
    n, w, e, k = B["half"], B["half"] - B["wall"], B["half"] + (B["lip"] if lip else 0.0), B["chamfer"]
    r = [(n - k, B["top"]), (n, B["top"] - k), (n, B["slope"]), (e, B["slope"] - (e - n)), (e, B["bottom"])]
    r += [(w + B["relief"], B["bottom"]), (w, B["bottom"] + B["relief"])] if lip else [(w, B["bottom"])]
    r += [(w, B["under"])]
    if boss:
        r += [(B["boss"] / 2, B["under"]), (B["boss"] / 2, B["tip"])]
    return r + [(-y, z) for y, z in reversed(r)]


def pressed_at_edge(f, along, off, low, long):
    """Press the cap down at its very edge until the switch closes. The far side then hangs on the edge of the
    shell's hole and the cap turns about it. Returns the angle and the smallest gap to the switch's body, its
    rivets and its leads; `off` is the switch's offset towards the pressed edge."""
    top = f[5] - low - SW["travel"] - long
    plunger = box(off - f[4] / 2, 0, off + f[4] / 2, top)
    whole, skirt = Shape(cap_outline(True, along)), Shape(cap_outline(False, along))
    pivot = (-B["hole"], B["ceil"])
    lo, hi = 0.0, 25.0
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (lo, m) if rotate(whole, -m, origin=pivot).intersection(plunger).area > 1e-7 else (m, hi)
    b, r = (f[0] if along else f[1]) / 2, SW["rivet_d"] / 2
    switch = [box(off - b, 0, off + b, f[2])]
    switch += [box(off + i * SW["rivet_at"] - r, 0, off + i * SW["rivet_at"] + r, f[3]) for i in (-1, 1)]
    if along:                                                        # leads, 0.5 high with their solder
        switch += [box(off + min(i * b, i * SW["span"] / 2), 0, off + max(i * b, i * SW["span"] / 2), 0.5) for i in (-1, 1)]
        switch += [box(off + min(i * b, i * (b + 0.4)), 0, off + max(i * b, i * (b + 0.4)), 1.2) for i in (-1, 1)]
    t = rotate(skirt, -lo, origin=pivot)
    return lo, min(t.distance(q) for q in switch), max(0.0, B["out"] - min(z for y, z in t.exterior.coords if y > 0 and z > B["ceil"]))


TIPS = {}
for _n, _f in FAMILY.items():
    for _along in (True, False):
        for _off in (-OFF, 0.0, OFF):
            for _low, _long in ((0.0, 0.0), (SW["tol"], SW["travel_tol"])):
                TIPS[_n, _along, _off, _low] = pressed_at_edge(_f, _along, _off, _low, _long)
# Offset by OFF either way, the switch closes before anything else of the cap touches it.
TIP_GAP = min(v[1] for k, v in TIPS.items() if k[0] != NOT_IT)
assert min(v[1] for k, v in TIPS.items() if k[3] == 0) > 0.03
TIP_ANGLE = (min(v[0] for k, v in TIPS.items() if k[3] == 0 and k[2] == 0), max(v[0] for k, v in TIPS.items() if k[0] != NOT_IT))
# Round the boss: the rivets of a switch that sits OFF both ways.
BOSS_GAP = 2 ** 0.5 * (SW["rivet_at"] - OFF) - SW["rivet_d"] / 2 - B["boss"] / 2

# ---- 3: the present tongue, and the whole front wall 1.2 mm thicker.
C = dict(front=3.6, tongue=PLAN["tongue"])
C["out"] = Z_IN + C["front"]
C["tin"] = C["out"] - C["tongue"]
C["nub"] = C["tin"] - SW["top"] - REST
C["spare"] = C["tin"] - SW["rivet_h"] - DOWN_MAX * (1 + 1.5 * PLAN["tongue_free"] / (c.H + c.G - YB))
assert C["nub"] >= 0.4 - 1e-9 and C["spare"] >= 0.1, (C["nub"], C["spare"])
assert c._on_layers(C["front"], C["tongue"], C["tongue"] + C["nub"])

NOW = c.Z_FRONT_OUT + BACK
Y0, Y1, Z0, Z1 = 43.6, 67.4, -2.3, 7.3


def poly(ax, pts, fc, ec, z=2, lw=1.0, **k):
    ax.add_patch(Polygon(pts, closed=True, fc=fc, ec=ec, lw=lw, zorder=z, **k))


def rect(ax, y0, y1, z0, z1, fc, ec, z=2, lw=1.0, **k):
    ax.add_patch(Rectangle((y0, z0), y1 - y0, z1 - z0, fc=fc, ec=ec, lw=lw, zorder=z, **k))


def label(ax, text, at, to, colour="#333", ha="center", size=11):
    ax.annotate(text, xy=to, xytext=at, ha=ha, va="center", fontsize=size, color=colour, zorder=9,
                arrowprops=dict(arrowstyle="-", color=colour, lw=0.9, shrinkA=1, shrinkB=0))


def common(ax, out):
    """Board, glass, switch, south wall, and the wall between the window and the button up to y `north`."""
    rect(ax, Y0, c.H, -c.T_PCB, 0, GREEN, EDGE)
    rect(ax, Y0, pl.DISPLAY[3], PLAN["tape"], c.Z_GLASS, GLASS, "#5b7f9f")
    ax.text(Y0 + 0.3, (PLAN["tape"] + c.Z_GLASS) / 2, "螢幕", fontsize=11, va="center", color="#24506f")
    ax.text(Y0 + 0.3, -c.T_PCB / 2, "電路板", fontsize=11, va="center", color=EDGE)
    b, r = SW["body"] / 2, SW["rivet_d"] / 2
    for s in (-1, 1):
        rect(ax, *sorted((YB + s * (b - 0.1), YB + s * (b + 0.4))), 0.3, SW["shoulder"], LEAD, "#777", 3, 0.6)
        rect(ax, *sorted((YB + s * (b + 0.1), YB + s * SW["span"] / 2)), 0, 0.3, LEAD, "#777", 3, 0.6)
        rect(ax, YB + s * SW["rivet_at"] - r, YB + s * SW["rivet_at"] + r, SW["body_h"], SW["rivet_h"], "#5f656b", "#444", 3, 0.6)
    rect(ax, YB - b, YB + b, 0, SW["body_h"], BODY, "#444", 3, 0.8)
    rect(ax, YB - SW["plunger"] / 2, YB + SW["plunger"] / 2, SW["body_h"], SW["top"], PLUNGER, "none", 4)
    ax.text(YB, SW["body_h"] / 2, "A2 開關", fontsize=11, ha="center", va="center", color="white", zorder=5)
    rect(ax, c.H + c.G, c.OUT[3], Z0, out, CASE, CASE_E, 2)
    ax.plot([c.H + c.G + 0.03, c.OUT[3] - 0.03], [Z0, Z0], color="white", lw=2, zorder=3)


def window_edge(out):
    """The wall's edge at the window: straight for the lip, then out at 45 degrees. (y, z) from inside out."""
    y, lip = c.WIN[3], PLAN["window_lip"]
    return [(y, Z_IN), (y, Z_IN + lip), (y + out - Z_IN - lip, out)]


def height(ax, z0, z1, y, text, colour=BLUE, side=1):
    ax.annotate("", xy=(y, z1), xytext=(y, z0), arrowprops=dict(arrowstyle="<->", color=colour, lw=1.1, shrinkA=0, shrinkB=0), zorder=9)
    ax.text(y + 0.2 * side, (z0 + z1) / 2, text, fontsize=11, color=colour, va="center", ha="left" if side > 0 else "right", zorder=9,
            bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.85))


def depth(ax, out):
    """How deep the display's face lies below the front."""
    ax.plot([Y0, c.WIN[3] + 0.6], [out, out], color=BLUE, lw=0.8, ls=":", zorder=8)
    ax.annotate("", xy=(44.6, out), xytext=(44.6, c.Z_GLASS), arrowprops=dict(arrowstyle="<->", color=BLUE, lw=1.1, shrinkA=0, shrinkB=0), zorder=9)
    ax.text(Y0, out + 0.35, "螢幕陷進去 %.1f" % (out - c.Z_GLASS), fontsize=11, color=BLUE, va="center", ha="left", zorder=9)


def section_a(ax):
    o, h = A["out"], A["hole"] / 2
    common(ax, o)
    poly(ax, window_edge(o) + [(YB - h, o), (YB - h, Z_IN)], CASE, CASE_E)
    rect(ax, YB + h, c.H + c.G + 0.02, Z_IN, o, CASE, CASE_E)
    label(ax, "按壓頭高出殼面 %.1f mm" % A["proud"], (YB, 5.7), (YB, SW["top"]), RED)
    label(ax, "方孔 %.1f mm" % A["hole"], (51.0, 5.0), (YB - h, o - 0.3), CASE_E)
    height(ax, Z_IN, o, 49.3, "%.1f" % A["front"])
    depth(ax, o)


def cap(ax, dz=0.0, ghost=False):
    pts = [(YB + y, z + dz) for y, z in cap_outline()]
    if ghost:
        poly(ax, pts, "none", RED, 8, 1.0, ls=":")
    else:
        poly(ax, pts, MOVE, CASE_E, 6)


def section_b(ax):
    o, k, h, p = B["out"], B["ceil"], B["hole"], B["pocket_ns"]
    common(ax, o)
    poly(ax, window_edge(o) + [(YB - h, o), (YB - h, k), (YB - p, k), (YB - p, Z_IN)], CASE, CASE_E)
    poly(ax, [(YB + h, o), (c.H + c.G + 0.02, o), (c.H + c.G + 0.02, Z_IN), (YB + p, Z_IN), (YB + p, k), (YB + h, k)], CASE, CASE_E)
    cap(ax)
    cap(ax, -DOWN, ghost=True)
    label(ax, "鍵帽 %.1f × %.1f mm，凸出 %.2f mm。紅虛線：按下去" % (2 * B["half"], 2 * B["half"], B["proud"]), (YB, 6.95), (YB, B["top"] - 0.2), RED)
    label(ax, "凸緣卡在殼裡，\n帽子掉不出來", (47.0, 6.45), (YB - B["half"] - 0.45, B["slope"] - 0.65), CASE_E)
    height(ax, Z_IN, o, 49.3, "%.1f" % B["front"])
    depth(ax, o)


def section_c(ax):
    o, t = C["out"], C["tin"]
    n, f = PLAN["tongue_n"], PLAN["tongue_free"]
    common(ax, o)
    poly(ax, window_edge(o) + [(YB - f - PLAN["slot"], o), (YB - f - PLAN["slot"], t), (YB - n, t), (YB - n, Z_IN)], CASE, CASE_E)
    poly(ax, [(YB - f, t), (YB - f, o), (c.H + c.G + 0.02, o), (c.H + c.G + 0.02, t)], MOVE, CASE_E, 6)
    r = PLAN["nub"] / 2
    poly(ax, [(YB - r - 0.4, t), (YB - r, t - C["nub"]), (YB + r, t - C["nub"]), (YB + r + 0.4, t)], MOVE, CASE_E, 6)
    label(ax, "彈片 0.6 mm，和現在同一種", (YB + 0.6, 6.75), (YB + 2.5, o - 0.2), RED)
    height(ax, Z_IN, o, 49.6, "%.1f" % C["front"])
    depth(ax, o)


def front(ax, o, kind):
    """The lower part of the front, as the user sees it: east and west change sides."""
    fx = lambda x: pl.W - x                                                        # noqa: E731
    x0, y0, x1, y1 = c.OUT
    r = pl.RADIUS + c.G + c.WALL
    ax.add_patch(FancyBboxPatch((x0 + r, 30 + r), x1 - x0 - 2 * r, y1 - 30 - 2 * r, boxstyle="round,pad=%g" % r, fc=CASE, ec=CASE_E, lw=1.4))
    s = o - Z_IN - PLAN["window_lip"]
    w = c.WIN
    ax.add_patch(Rectangle((fx(w[2]) - s, 30), w[2] - w[0] + 2 * s, w[3] + s - 30, fc="#dcae86", ec=CASE_E, lw=0.9))
    ax.add_patch(Rectangle((fx(w[2]), 30), w[2] - w[0], w[3] - 30, fc=GLASS, ec=CASE_E, lw=0.9))
    ax.text(35, 41.6, "螢幕", fontsize=12, ha="center", va="center", color="#24506f")
    for x, y, name in c.BUTTONS:
        X = fx(x)
        if kind == "a":
            h, b = A["hole"] / 2, SW["body"] / 2
            ax.add_patch(Rectangle((X - h, y - h), 2 * h, 2 * h, fc="#444", ec=CASE_E, lw=1.0))
            ax.add_patch(Rectangle((X - b, y - b), 2 * b, 2 * b, fc=BODY, ec="none"))
            for i in (-1, 1):
                for j in (-1, 1):
                    ax.add_patch(Circle((X + i * SW["rivet_at"], y + j * SW["rivet_at"]), SW["rivet_d"] / 2, fc="#5f656b", ec="none"))
            ax.add_patch(Circle((X, y), SW["plunger"] / 2, fc=PLUNGER, ec="none"))
        elif kind == "b":
            h, n = B["hole"], B["half"]
            ax.add_patch(Rectangle((X - h, y - h), 2 * h, 2 * h, fc="#444", ec="none"))
            ax.add_patch(FancyBboxPatch((X - n + 0.8, y - n + 0.8), 2 * n - 1.6, 2 * n - 1.6, boxstyle="round,pad=0.8", fc=MOVE, ec=CASE_E, lw=1.0))
            ax.text(X, y, name, fontsize=15, ha="center", va="center", color="#3b1a06")
        else:
            t, f = PLAN["tongue_w"] / 2, PLAN["tongue_free"]
            south = c.H + c.G
            ax.plot([X - t - 0.25, X - t - 0.25, X + t + 0.25, X + t + 0.25], [south, y - f - 0.25, y - f - 0.25, south], color="#444", lw=2.6, solid_joinstyle="miter")
            ax.text(X, y + 0.4, name, fontsize=15, ha="center", va="center", color="#3b1a06")
    ax.set_xlim(x0 - 0.8, x1 + 0.8)
    ax.set_ylim(y1 + 0.8, 38.5)
    ax.set_aspect("equal")
    ax.axis("off")


ROWS = [
    dict(kind="a", draw=section_a, o=A, title="① 開方孔，手指直接按開關",
         thick="殼厚 %.1f mm，按壓頭處 %.1f" % (A["out"] + BACK, SW["top"] + BACK),
         good="最薄、最簡單，沒有會動的殼件",
         bad=["開關整顆露在外面，四周有 %.1f mm 的縫，灰塵和光會進去；只有 ø3.5 的小圓頭可以按" % ((A["hole"] - SW["body"]) / 2),
              "手指的靜電會直接碰到開關的鐵殼；橫向的力由焊點承受；焊歪看得出來；螺絲的長度要重算"]),
    dict(kind="b", draw=section_b, o=B, title="② 獨立鍵帽，像蓋子罩住開關（我的建議）",
         thick="殼厚 %.1f mm，鍵帽處 %.1f" % (B["out"] + BACK, B["top"] + BACK + 1e-6),
         good="開關整顆蓋住，鍵帽大而且凸出來，手摸得到；殼的厚度和螺絲不用動；和你先前專案的按鍵蓋同一種道理",
         bad=["多印兩個小零件，滑動的間隙要試印；拆殼時鍵帽會掉出來，搖起來可能有聲音",
              "按在鍵帽邊緣會歪約 %.0f 度，最差 %.0f 度（照三家同型開關的尺寸算過，歪著也按得下去、不會卡）" % TIP_ANGLE]),
    dict(kind="c", draw=section_c, o=C, title="③ 保留彈片，整片正面加厚",
         thick="殼厚 %.1f mm，正面全平" % (C["out"] + BACK),
         good="正面是平的，沒有會掉的零件，沿用現在的做法",
         bad=["整片都變厚，螢幕陷得更深；彈片本身要多花大約 0.8 N 的力（估計），喀一聲比較不明顯",
              "螺絲要換長的；開關四角的鉚釘如果比較高（圓達那種），正面還要再加 0.2 mm"]),
]


def main():
    fig = plt.figure(figsize=(16, 17.6))
    fig.suptitle("A2 按鍵（6 × 6 × 4.3 mm）配三種正面殼，按比例", fontsize=21, weight="bold", y=0.988)
    fig.text(0.5, 0.957, "左：從按鍵 A 中間切開的剖面，正面朝上。右：正面看到的樣子（比例比左邊小）。橘色是殼，深橘色是會動的部分", fontsize=13.5, ha="center", color="#444")
    fig.text(0.5, 0.010, "開關照四家同型的原廠圖面畫，店裡的 A2 還沒有量過；買到之後量實物，尺寸會跟著微調。現在的殼厚 %.1f mm" % NOW, fontsize=13.5, ha="center", color="#444")
    H = 0.305
    for i, row in enumerate(ROWS):
        top = 0.938 - i * (H + 0.004)
        o = row["o"]
        fig.text(0.03, top, row["title"], fontsize=17.5, weight="bold", va="top")
        fig.text(0.97, top, row["thick"], fontsize=16, va="top", ha="right", color=RED, weight="bold")
        ax = fig.add_axes([0.02, top - H + 0.083, 0.485, 0.195])
        row["draw"](ax)
        ax.set_xlim(Y0, Y1)
        ax.set_ylim(Z0, Z1)
        ax.set_aspect("equal")
        ax.axis("off")
        front(fig.add_axes([0.515, top - H + 0.083, 0.47, 0.195]), o["out"], row["kind"])
        fig.text(0.03, top - H + 0.066, "好處：" + row["good"], fontsize=13.5, va="top", color="#1b5e20")
        fig.text(0.03, top - H + 0.046, "代價：" + row["bad"][0], fontsize=13.5, va="top", color="#7a1f1f")
        fig.text(0.03, top - H + 0.028, "　　　" + row["bad"][1], fontsize=13.5, va="top", color="#7a1f1f")
        if i < 2:
            fig.add_artist(plt.Line2D([0.02, 0.98], [top - H + 0.008] * 2, color="#bbb", lw=1))
    out = os.path.join(HERE, "button-43-options.png")
    fig.savefig(out, dpi=100)
    print("wrote", out)
    print("1: wall %.1f, device %.1f, hole %.1f, plunger proud %.2f (low switch, pressed: %.2f)"
          % (A["front"], A["out"] + BACK, A["hole"], A["proud"], A["proud"] - SW["tol"] - SW["travel"]))
    print("2: wall %.1f, device %.1f, cap %.1f, proud %.2f, over the caps %.2f; z top %.2f under %.2f tip %.2f slope %.2f bottom %.2f; rest %.2f, press %.2f; "
          "pressed at an edge %.1f to %.1f deg, least gap to a switch %.3f, boss to rivets %.2f; pocket y %.2f..%.2f, cap x %.2f..%.2f"
          % (B["front"], B["out"] + BACK, 2 * B["half"], B["proud"], B["top"] + BACK, B["top"], B["under"], B["tip"], B["slope"], B["bottom"], B["rest"], DOWN,
             TIP_ANGLE[0], TIP_ANGLE[1], TIP_GAP, BOSS_GAP, YB - B["pocket_ns"], YB + B["pocket_ns"], XB - B["half"], XB + B["half"]))
    for k, v in sorted(TIPS.items(), key=lambda t: t[1][1])[:4]:
        print("   tightest: %-20s %s offset %+.1f %s  %.1f deg, gap %.3f" % (k[0], "north-south" if k[1] else "east-west  ", k[2], "low, long travel" if k[3] else "nominal         ", v[0], v[1]))
    print("3: wall %.1f, device %.1f, nub %.2f, spare over rivets %.3f, glass %.2f below the face, window at the face %.1f x %.1f"
          % (C["front"], C["out"] + BACK, C["nub"], C["spare"], C["out"] - c.Z_GLASS, c.WIN[2] - c.WIN[0] + 2 * (C["front"] - 0.8), c.WIN[3] - c.WIN[1] + 2 * (C["front"] - 0.8)))
    assert TIP_GAP >= 0.08 and BOSS_GAP >= 0.1, (TIP_GAP, BOSS_GAP)


if __name__ == "__main__":
    main()
