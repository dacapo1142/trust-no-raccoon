#!/usr/bin/env python3
"""A first plan of the printed enclosure of the host, drawn to scale for review (system Python).

    python3 hardware/enclosure/plan_enclosure.py

Writes plan-front.png (the device seen from the front, and from the back with the back shell off) and
plan-sections.png (four cuts through it). Nothing here is a model to print yet: the numbers under PLAN are
proposals, and PLAN.md lists what is decided, what is proposed and what is open.

Every position of the board comes from hardware/host/tools/placement.py; nothing of the board is typed in
here a second time (the user's pitfalls notes, section 3.5). Heights of parts are from their drawings:
display 1.64 mm (Sharp LCP-2110015A), USB-C sockets 3.31 mm, pogo connector 4.0 mm (LXWCONN drawing),
buttons 4.3 mm (three makers' drawings of 6 x 6 mm switches; the shop's own has not been measured).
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

plt.rcParams["font.family"] = ["Heiti TC", "Arial Unicode MS", "sans-serif"]

from case_params import (CSK_HEAD, INSERTS, INSERT_LEN, SCREW_LEN, ACTIVE, BUTTONS, CAP_HOLE, CAP_POCKET, CAP_PROUD, CAP_REST, D, G, GN, H, HOLES, H_POGO, H_USB, LIP,  # noqa: E402
                         OUT, PLAN, PLUG, POGO_BODY, POGO_NOTCH, POGO_PROUD, SWITCH, SWITCHES, T_DISPLAY, T_PCB, USB_SHELL, W, WALL, WIN,
                         Z_BACK_IN, Z_BACK_OUT, Z_CAP_BOTTOM, Z_CAP_SKIN, Z_CAP_TIP, Z_CAP_TOP, Z_FRONT_IN, Z_FRONT_OUT, Z_GLASS,
                         Z_LIP_NOTCH, Z_NOTCH)

CAP = "#f3a64b"
SW = SWITCHES["C&K PTS645"]        # the one that is drawn: body along and across, its top, the rivets' top, plunger, its top
GREEN, EDGE, SHELL, CASE, GLASS, PART = "#cfe8cf", "#1b5e20", "#9aa0a6", "#f1c9a5", "#bbdefb", "#6b7178"


def board(ax, mirror):
    """The board outline with its notch. mirror: seen from the front, east and west change sides."""
    fx = (lambda x: W - x) if mirror else (lambda x: x)
    pts = [(x, y) for x, y, _ in pl.OUTLINE]          # with the notch and the lip under J6; corners drawn sharp
    ax.add_patch(Polygon([(fx(x), y) for x, y in pts], closed=True, fc=GREEN, ec=EDGE, lw=1.2, zorder=1))
    return fx


def rect(ax, fx, x0, y0, x1, y1, **kw):
    a, b = sorted((fx(x0), fx(x1)))
    ax.add_patch(Rectangle((a, y0), b - a, y1 - y0, **kw))


def outline(ax, **kw):
    ax.add_patch(FancyBboxPatch((OUT[0] + 2.5, OUT[1] + 2.5), OUT[2] - OUT[0] - 5, OUT[3] - OUT[1] - 5,
                                boxstyle="round,pad=2.5", **kw))


def front_and_back(path):
    fig, axes = plt.subplots(1, 2, figsize=(19, 9.6))
    # --- from the front
    ax = axes[0]
    outline(ax, fc=CASE, ec="#8a3b12", lw=1.6, zorder=0)
    fx = board(ax, True)
    ax.patches[-1].set_alpha(0.25)
    rect(ax, fx, D[0], D[1], D[2], D[3], fc="none", ec="#4a4f55", lw=1.0, ls="--", zorder=3)
    c = PLAN["front"] - PLAN["window_lip"]   # the window's sloping side, seen from the front
    rect(ax, fx, WIN[0] - c, WIN[1] - c, WIN[2] + c, WIN[3] + c, fc="#ecd3b6", ec="#8a3b12", lw=0.9, zorder=4)
    rect(ax, fx, *WIN, fc="#e9ebe4", ec="#8a3b12", lw=1.4, zorder=4)
    ax.text(W / 2, (WIN[1] + WIN[3]) / 2, "螢幕窗 %.1f × %.1f mm\n（顯示區 58.8 × 35.28 每邊多 %.1f）\n窗緣靠玻璃的 %.1f mm 是直的，往正面以 45° 斜開 %.1f mm"
            % (WIN[2] - WIN[0], WIN[3] - WIN[1], PLAN["window"], PLAN["window_lip"], c), ha="center", va="center", fontsize=12, zorder=5)
    ax.text(W / 2, D[3] - 1.7, "虛線：螢幕玻璃 62.8 × 42.82。窗下方 5 mm 是驅動電路，要遮光", ha="center", va="center", fontsize=9.5, color="#4a4f55", zorder=5)
    cx, cy = (v / 2 for v in PLAN["cap"])
    for x, y, name in BUTTONS:
        rect(ax, fx, x - CAP_POCKET[0], y - CAP_POCKET[1], x + CAP_POCKET[0], y + CAP_POCKET[1], fc="none", ec="#8a3b12", lw=0.8, ls=":", zorder=4)
        hx, hy = (v + PLAN["cap_bevel"] for v in CAP_HOLE)
        rect(ax, fx, x - hx, y - hy, x + hx, y + hy, fc="#ecd3b6", ec="#8a3b12", lw=0.9, zorder=4)
        rect(ax, fx, x - cx, y - cy, x + cx, y + cy, fc=CAP, ec="#8a3b12", lw=1.1, zorder=5)
        rect(ax, fx, x - SW[1] / 2, y - SW[0] / 2, x + SW[1] / 2, y + SW[0] / 2, fc="none", ec="#4a4f55", lw=0.9, ls="--", zorder=6)
        ax.add_patch(Circle((fx(x), y), SW[4] / 2, fc="none", ec="#4a4f55", lw=0.9, ls="--", zorder=6))
        ax.text(fx(x), y, name, ha="center", va="center", fontsize=11, zorder=7)
    ax.text(59.0, 56.5, "按鍵 A、B：\n獨立的鍵帽 %.1f × %.1f\n虛線：開關 6 × 6\n點線：殼內挖空的範圍" % (2 * cx, 2 * cy),
            ha="center", va="center", fontsize=9, color="#8a3b12", zorder=6)
    for x, y in HOLES:
        ax.add_patch(Circle((fx(x), y), PLAN["csk"] / 2, fc="white", ec="#8a3b12", lw=0.9, zorder=5))
        ax.add_patch(Circle((fx(x), y), 2.35, fc="#b0bec5", ec="#37474f", lw=0.9, zorder=6))
    for x, name in ((pl.J1_X, "PWR"), (pl.J2_X, "FW")):
        rect(ax, fx, x - USB_SHELL[0] / 2 - 0.3, OUT[1], x + USB_SHELL[0] / 2 + 0.3, OUT[1] + WALL + GN, fc="white", ec="#8a3b12", lw=1.0, zorder=6)
        ax.text(fx(x), OUT[1] - 1.8, "USB-C %s" % name, ha="center", va="center", fontsize=10.5)
    rect(ax, fx, pl.POGO_X - POGO_NOTCH / 2, H + G, pl.POGO_X + POGO_NOTCH / 2, OUT[3],
         fc="white", ec="#8a3b12", lw=1.0, zorder=6)
    ax.text(fx(pl.POGO_X), OUT[3] + 1.8, "Pogo 連接器 J6 的開口", ha="center", va="center", fontsize=10.5)
    ax.annotate("", xy=(OUT[0], OUT[3] + 5.0), xytext=(OUT[2], OUT[3] + 5.0), arrowprops=dict(arrowstyle="<->", color="#333333"))
    ax.text(W / 2, OUT[3] + 6.6, "外形寬 %.1f mm" % (OUT[2] - OUT[0]), ha="center", va="center", fontsize=11)
    ax.annotate("", xy=(OUT[2] + 4.0, OUT[1]), xytext=(OUT[2] + 4.0, OUT[3]), arrowprops=dict(arrowstyle="<->", color="#333333"))
    ax.text(OUT[2] + 5.4, H / 2, "外形高 %.1f mm" % (OUT[3] - OUT[1]), ha="center", va="center", fontsize=11, rotation=90)
    ax.set_title("從正面看（使用者看到的樣子）。四角是 M2.5 沉頭螺絲的頭", fontsize=13)
    # --- from the back, back cover off
    ax = axes[1]
    outline(ax, fc=CASE, ec="#8a3b12", lw=1.6, zorder=0)
    fx = board(ax, False)
    for x, name in ((pl.J1_X, "J1 PWR"), (pl.J2_X, "J2 FW")):
        rect(ax, fx, x - USB_SHELL[0] / 2, -pl.USB_SHELL_OUT, x + USB_SHELL[0] / 2, -pl.USB_SHELL_OUT + USB_SHELL[1], fc=SHELL, ec="#4a4f55", lw=1.0, zorder=3)
        ax.text(x, 2.2, "%s\n高 %.1f" % (name, H_USB), ha="center", va="center", fontsize=9.5, zorder=4)
    face = H + pl.POGO_OUT
    rect(ax, fx, pl.POGO_X - POGO_BODY[0] / 2, face - POGO_BODY[1], pl.POGO_X + POGO_BODY[0] / 2, face, fc=SHELL, ec="#4a4f55", lw=1.0, zorder=3)
    ax.text(pl.POGO_X, face - 2.0, "J6 高 %.1f" % H_POGO, ha="center", va="center", fontsize=9.5, zorder=4)
    for (x, y, w, h, name) in ((21.2, 60.0, 8.0, 2.6, "J3 SWD"), (11.2, 61.3, 2.6, 8.0, "J4 UART")):
        rect(ax, fx, x - w / 2, y - h / 2, x + w / 2, y + h / 2, fc="#e6d5f5", ec="#6a1b9a", lw=1.0, zorder=3)
        ax.text(x, y - h / 2 - 1.3, "%s\n焊上時高約 8.5" % name, ha="center", va="center", fontsize=8.5, color="#6a1b9a", zorder=4)
    f = pl.FPC
    rect(ax, fx, f[0], f[1], f[2], 55.0, fc="#ffe0b2", ec="#e65100", lw=1.0, zorder=3)   # y 55.0: a long cable bulges to about y 54.35 (LAYOUT.md section 6)
    ax.text(pl.FPC_X, f[1] + 2.0, "螢幕排線\n繞過缺口", ha="center", va="center", fontsize=9, color="#e65100", zorder=4)
    for x, y in HOLES:
        ax.add_patch(Circle((x, y), PLAN["post"] / 2, fc="none", ec="#555555", lw=0.9, ls=":", zorder=5))      # the back cover's post
        ax.add_patch(Circle((x, y), 1.35, fc="white", ec="#555555", lw=0.9, zorder=6))
    ax.text(W / 2, 30.0, "其餘零件高度不超過 1.8 mm\nTRNG 的晶片型號絲印和測試點都在這一面", ha="center", va="center", fontsize=11, color="#1b5e20", zorder=4)
    ax.set_title("從背面看，背蓋拿掉（零件面）。灰色是高的零件", fontsize=13)
    for ax in axes:
        ax.set_xlim(OUT[0] - 4, OUT[2] + 8)
        ax.set_ylim(OUT[3] + 8.5, OUT[1] - 4.5)
        ax.set_aspect("equal")
        ax.axis("off")
    fig.suptitle("主機外殼規劃（草案，給檢查用）：外形 %.1f × %.1f × %.1f mm，按比例" % (OUT[2] - OUT[0], OUT[3] - OUT[1], Z_FRONT_OUT - Z_BACK_OUT), fontsize=16, y=0.98)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.01, wspace=0.03)
    fig.savefig(path, dpi=105, facecolor="white")
    print("wrote", path)


def shells(ax, y0, y1, north=True, south=True, window=None, slot_south=None):
    """The two shells in a north-south cut between y0 and y1. window: (a, b) cut out of the front wall."""
    a, b = max(y0, OUT[1]), min(y1, OUT[3])
    lip, c = Z_FRONT_IN + PLAN["window_lip"], PLAN["front"] - PLAN["window_lip"]
    if not window:
        ax.add_patch(Rectangle((a, Z_FRONT_IN), b - a, PLAN["front"], fc=CASE, ec="#8a3b12", lw=1.0, zorder=2))
    else:   # the window's side: straight next to the glass, from there open at 45 degrees to the front
        if window[0] > a:
            ax.add_patch(Polygon([(a, Z_FRONT_IN), (window[0], Z_FRONT_IN), (window[0], lip), (window[0] - c, Z_FRONT_OUT),
                                  (a, Z_FRONT_OUT)], closed=True, fc=CASE, ec="#8a3b12", lw=1.0, zorder=2))
        if b > window[1]:
            ax.add_patch(Polygon([(b, Z_FRONT_IN), (window[1], Z_FRONT_IN), (window[1], lip), (window[1] + c, Z_FRONT_OUT),
                                  (b, Z_FRONT_OUT)], closed=True, fc=CASE, ec="#8a3b12", lw=1.0, zorder=2))
    ax.add_patch(Rectangle((a, Z_BACK_OUT), b - a, PLAN["back"], fc=CASE, ec="#8a3b12", lw=1.0, zorder=2))
    if north and y0 <= OUT[1]:
        ax.add_patch(Rectangle((OUT[1], Z_BACK_IN), WALL, Z_FRONT_IN - Z_BACK_IN, fc=CASE, ec="#8a3b12", lw=1.0, zorder=2))
    if south and y1 >= OUT[3]:
        ax.add_patch(Rectangle((OUT[3] - WALL, Z_BACK_IN), WALL, Z_FRONT_IN - Z_BACK_IN, fc=CASE, ec="#8a3b12", lw=1.0, zorder=2))


def pcb(ax, y0, y1):
    ax.add_patch(Rectangle((y0, -T_PCB), y1 - y0, T_PCB, fc=GREEN, ec=EDGE, lw=1.2, zorder=3))


def dim(ax, a, b, text, at, color="#b00020"):
    ax.annotate("", xy=a, xytext=b, arrowprops=dict(arrowstyle="<->", color=color, lw=1.3, shrinkA=0, shrinkB=0), zorder=8)
    ax.text(at[0], at[1], text, color=color, fontsize=10.5, ha="center", va="center", zorder=9,
            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.9))


def finish(ax, y0, y1, title):
    ax.set_xlim(y0, y1)
    ax.set_ylim(Z_BACK_OUT - 2.2, Z_FRONT_OUT + 2.6)
    ax.set_aspect("equal")
    ax.set_title(title, fontsize=12.5)
    ax.text(y0 + 0.2, Z_FRONT_OUT + 1.9, "正面（使用者）↑", fontsize=9.5, color="#555555", va="center")
    ax.text(y0 + 0.2, Z_BACK_OUT - 1.5, "背面 ↓", fontsize=9.5, color="#555555", va="center")
    ax.axis("off")


def sections(path):
    fig, axes = plt.subplots(2, 3, figsize=(25, 12.5))
    # --- A: through a USB-C socket
    ax, (y0, y1) = axes[0][0], (-9.5, 12.5)
    opening = (-T_PCB - H_USB - 0.3, -T_PCB + 0.0)
    ax.add_patch(Rectangle((OUT[1], Z_BACK_IN), WALL, opening[0] - Z_BACK_IN, fc=CASE, ec="#8a3b12", lw=1.0, zorder=2))
    ax.add_patch(Rectangle((OUT[1], opening[1]), WALL, Z_FRONT_IN - opening[1], fc=CASE, ec="#8a3b12", lw=1.0, zorder=2))
    shells(ax, y0, y1, north=False)
    pcb(ax, 0, y1)
    ax.add_patch(Rectangle((-pl.USB_SHELL_OUT, -T_PCB - H_USB), USB_SHELL[1], H_USB, fc=SHELL, ec="#4a4f55", lw=1.0, zorder=4))
    ax.text(2.4, -T_PCB - H_USB / 2, "USB-C 母座", ha="center", va="center", fontsize=10, zorder=5)
    zc = -T_PCB - H_USB / 2
    stop = -pl.USB_SHELL_OUT - PLUG[2]
    ax.add_patch(Rectangle((y0, zc - PLUG[1] / 2), stop - y0, PLUG[1], fc="#5b6b7a", ec="#2f3a45", lw=1.0, zorder=4))
    ax.add_patch(Rectangle((stop, zc - 1.2), PLUG[2] + 4.8, 2.4, fc="#dfe3e8", ec="#2f3a45", lw=0.8, zorder=6))
    ax.text((y0 + stop) / 2, zc, "插頭膠殼\n最高 6.5", ha="center", va="center", fontsize=9.5, color="white", zorder=5)
    ax.add_patch(Rectangle((D[1], PLAN["tape"]), y1 - D[1], T_DISPLAY, fc=GLASS, ec="#1565c0", lw=1.0, zorder=4))
    ax.text(10.0, PLAN["tape"] + T_DISPLAY / 2, "螢幕", ha="center", va="center", fontsize=10, zorder=5)
    dim(ax, (OUT[1], Z_FRONT_OUT + 0.7), (0, Z_FRONT_OUT + 0.7), "壁 %.1f＋間隙 %.1f＝%.1f" % (WALL, GN, WALL + GN), (-0.7, Z_FRONT_OUT + 1.6))
    dim(ax, (stop, Z_BACK_OUT - 0.7), (OUT[1], Z_BACK_OUT - 0.7), "%.2f" % (OUT[1] - stop), ((stop + OUT[1]) / 2, Z_BACK_OUT - 1.5))
    finish(ax, y0, y1, "A：切過 USB-C 母座。座口和殼面齊平，插頭膠殼離殼面 %.2f mm" % (OUT[1] - stop))
    # --- B: through a button, along its leads
    ax, (y0, y1) = axes[0][1], (44.0, 68.5)
    by = BUTTONS[0][1]
    shells(ax, y0, y1, window=(WIN[1], WIN[3]) if WIN[3] > y0 else None)
    lo, hi, k, v = by - CAP_HOLE[1], by + CAP_HOLE[1], PLAN["cap_bevel"], 0.03
    ax.add_patch(Rectangle((by - CAP_POCKET[1], Z_FRONT_IN - v), 2 * CAP_POCKET[1], Z_CAP_SKIN - Z_FRONT_IN + v, fc="white", ec="none", zorder=3))
    ax.add_patch(Polygon([(lo, Z_CAP_SKIN - v), (hi, Z_CAP_SKIN - v), (hi, Z_FRONT_OUT - k), (hi + k + v, Z_FRONT_OUT + v), (lo - k - v, Z_FRONT_OUT + v), (lo, Z_FRONT_OUT - k)],
                         closed=True, fc="white", ec="none", zorder=3))
    for i in (-1, 1):                                        # the edges the white has covered
        yy = [CAP_POCKET[1], CAP_POCKET[1], CAP_HOLE[1], CAP_HOLE[1], CAP_HOLE[1] + k]
        ax.plot([by + i * q for q in yy], [Z_FRONT_IN, Z_CAP_SKIN, Z_CAP_SKIN, Z_FRONT_OUT - k, Z_FRONT_OUT], color="#8a3b12", lw=1.0, zorder=4)
    a, wall, lip, r, f = PLAN["cap"][1] / 2, PLAN["cap_wall"], PLAN["cap_lip"], PLAN["cap_relief"], PLAN["cap_chamfer"]
    slope, under, boss = Z_CAP_TOP - PLAN["cap_side"], Z_CAP_TOP - PLAN["cap_plate"], PLAN["cap_boss"][0] / 2
    cap = [(a - f, Z_CAP_TOP), (a, Z_CAP_TOP - f), (a, slope), (a + lip, slope - lip), (a + lip, Z_CAP_BOTTOM), (a - wall + r, Z_CAP_BOTTOM),
           (a - wall, Z_CAP_BOTTOM + r), (a - wall, under), (boss, under), (boss, Z_CAP_TIP)]
    ax.add_patch(Polygon([(by + p, z) for p, z in cap] + [(by - p, z) for p, z in reversed(cap)], closed=True, fc=CAP, ec="#8a3b12", lw=1.0, zorder=6))
    pcb(ax, y0, H)
    ax.add_patch(Rectangle((y0, PLAN["tape"]), D[3] - y0, T_DISPLAY, fc=GLASS, ec="#1565c0", lw=1.0, zorder=4))
    ax.text(46.6, PLAN["tape"] + T_DISPLAY / 2, "螢幕", ha="center", va="center", fontsize=10, zorder=5)
    half = SW[0] / 2
    for s_ in (-1, 1):                                       # a lead at each end, on its land; a rivet behind it
        ax.add_patch(Rectangle((by + s_ * 4.1 - 1.1, -0.05), 2.2, 0.05, fc="#d4a017", ec="none", zorder=4))
        ax.plot([by + s_ * half, by + s_ * (half + 0.35), by + s_ * (half + 0.35), by + s_ * SWITCH["span"] / 2], [0.9, 0.9, 0.12, 0.12],
                color="#9aa0a6", lw=2.2, solid_capstyle="butt", zorder=5)
        ax.add_patch(Rectangle((by + s_ * SWITCH["rivet_at"] - SWITCH["rivet_d"] / 2, SW[2]), SWITCH["rivet_d"], SW[3] - SW[2], fc="#33373b", ec="none", zorder=5))
    ax.add_patch(Rectangle((by - half, 0), 2 * half, SW[2], fc=PART, ec="#333333", lw=0.8, zorder=5))
    ax.add_patch(Rectangle((by - SW[4] / 2, SW[2]), SW[4], SW[5] - SW[2], fc="#333333", ec="none", zorder=5))
    ax.text(by, -T_PCB - 1.7, "開關高 %.1f（三家圖面的標稱值，實物還沒有量）\n凸台平時離按壓頭 %.2f 到 %.2f" % (SW[5], *CAP_REST), ha="center", va="center", fontsize=10)
    ax.text(by, Z_CAP_TOP + 0.7, "鍵帽，凸出殼面 %.2f" % CAP_PROUD, ha="center", va="center", fontsize=10, color="#8a3b12")
    ax.text(by + PLAN["cap"][1] / 2 + 0.55, Z_CAP_BOTTOM - 0.45, "凸緣", ha="center", va="center", fontsize=9.5, color="#8a3b12", zorder=7)
    dim(ax, (by - CAP_POCKET[1] - 2.2, 0), (by - CAP_POCKET[1] - 2.2, Z_FRONT_IN), "%.2f" % Z_FRONT_IN, (by - CAP_POCKET[1] - 3.7, Z_FRONT_IN / 2 + 1.6))
    finish(ax, y0, y1, "B：切過按鍵，沿著引腳。鍵帽從殼內放進去，南北兩側的凸緣勾在\n%.1f mm 厚的壁後面；每邊 %.2f mm 的滑動間隙" % (PLAN["cap_skin"], PLAN["cap_fit"]))
    # --- C: through the pogo connector, as the board was until A8 and as it is since A10
    old = 0.3                                            # how far the face stood past the edge until A8
    for ax, out, lip, title in ((axes[1][0], old, 0.0, "C1：切過 Pogo 連接器，到 A8 版為止\n座面比殼面縮進 %.1f mm，模組那一半碰不到"),
                                (axes[1][1], pl.POGO_OUT, LIP, "C2：A10 版。J6 外移 %.1f mm，板子在它底下伸出 %.1f mm\n座面比殼面凸出 %.1f mm，兩半先碰到")):
        y0, y1 = 52.0, 72.5
        face = H + out
        floor = Z_LIP_NOTCH if lip else Z_NOTCH          # where the wall ends in the notch
        shells(ax, y0, y1, south=False)
        ax.add_patch(Rectangle((OUT[3] - WALL, floor), WALL, Z_FRONT_IN - floor, fc=CASE, ec="#8a3b12", lw=1.0, zorder=2))
        pcb(ax, y0, H + lip)
        ax.add_patch(Rectangle((face - POGO_BODY[1], -T_PCB - H_POGO), POGO_BODY[1], H_POGO, fc=SHELL, ec="#4a4f55", lw=1.0, zorder=4))
        ax.text(face - POGO_BODY[1] / 2, -T_PCB - H_POGO / 2, "J6", ha="center", va="center", fontsize=10, zorder=5)
        mate = max(face, OUT[3])
        ax.add_patch(Rectangle((mate, -T_PCB - H_POGO), POGO_BODY[1], H_POGO, fc="none", ec="#4a4f55", lw=1.0, ls="--", zorder=4))
        ax.text(mate + POGO_BODY[1] / 2, -T_PCB - H_POGO / 2, "模組的\n那一半", ha="center", va="center", fontsize=9, color="#4a4f55", zorder=5)
        if face < OUT[3]:
            dim(ax, (face, Z_BACK_OUT - 0.7), (OUT[3], Z_BACK_OUT - 0.7), "縮進 %.1f" % (OUT[3] - face), ((face + OUT[3]) / 2, Z_BACK_OUT - 1.5))
            finish(ax, y0, y1, title % (OUT[3] - face))
        else:
            ax.plot([H, H], [-T_PCB, 0], color=EDGE, lw=0.8, ls=":", zorder=4)
            dim(ax, (H + lip, Z_BACK_OUT - 0.7), (face, Z_BACK_OUT - 0.7), "超出那一塊 %.1f" % (out - lip), (face + 2.6, Z_BACK_OUT - 1.5))
            ax.text(58.0, 0.9, "伸出的一塊 %.1f mm，停在殼面內 %.1f mm；\n它上方的殼壁離它一層（%.1f mm）" % (lip, OUT[3] - H - lip, Z_LIP_NOTCH),
                    ha="center", va="center", fontsize=9.5, color=EDGE, zorder=6)
            finish(ax, y0, y1, title % (out - old, lip, POGO_PROUD))
    # --- D: through the notch, the FPC
    ax, (y0, y1) = axes[1][2], (42.0, 68.5)
    n = pl.NOTCH[1]
    shells(ax, y0, y1, window=(WIN[1], WIN[3]))
    pcb(ax, y0, n)
    ax.add_patch(Rectangle((y0, PLAN["tape"]), D[3] - y0, T_DISPLAY, fc=GLASS, ec="#1565c0", lw=1.0, zorder=4))
    ax.text(44.3, PLAN["tape"] + T_DISPLAY / 2, "螢幕", ha="center", va="center", fontsize=10, zorder=5)
    import numpy as np
    r = (T_PCB + 1.3) / 2
    zc = -T_PCB / 2 + 0.25
    t = np.linspace(np.pi / 2, -np.pi / 2, 30)
    ys = [D[3] - 1.0, n + 0.2] + list(n + 0.2 + r * np.cos(t)) + [n + 0.2, pl.J5_MOUTH]
    zs = [zc + r, zc + r] + list(zc + r * np.sin(t)) + [zc - r, zc - r]
    ax.plot(ys, zs, color="#e65100", lw=2.6, zorder=6)
    ax.text(n + r + 2.6, zc, "排線", ha="center", va="center", fontsize=10, color="#e65100")
    ax.add_patch(Rectangle((pl.J5_MOUTH - 3.6, -T_PCB - 1.0), 3.6, 1.0, fc=PART, ec="#333333", lw=0.8, zorder=4))
    ax.text(pl.J5_MOUTH - 1.8, -T_PCB - 1.9, "J5", ha="center", va="center", fontsize=10)
    ax.add_patch(Rectangle((n - 0.6, Z_BACK_IN), 5.2, Z_FRONT_IN - Z_BACK_IN, fc="none", ec="#e65100", lw=1.0, ls=":", zorder=5))
    ax.text(n + 8.2, Z_BACK_IN + 1.0, "虛線框：外殼在這裡\n不能有肋和柱", ha="center", va="center", fontsize=9.5, color="#e65100")
    finish(ax, y0, y1, "D：切過下緣缺口。螢幕排線從正面繞到背面插進 J5（排線的路徑是示意）")
    # --- E: through a screw, south-west corner
    ax, (y0, y1) = axes[0][2], (52.0, 68.5)
    hy = H - 3.5
    shells(ax, y0, y1)
    pcb(ax, y0, hy - 1.35)
    pcb(ax, hy + 1.35, H)
    for z0, z1, r in ((0.0, Z_FRONT_IN, PLAN["boss"] / 2), (Z_BACK_IN, -T_PCB, PLAN["post"] / 2)):      # the post of each shell
        ax.add_patch(Rectangle((hy - r, z0), 2 * r, z1 - z0, fc=CASE, ec="#8a3b12", lw=1.0, zorder=3))
    hole = dict(closed=True, fc="white", ec="#8a3b12", lw=0.8, zorder=4)
    s, k, i, le = PLAN["screw"] / 2, PLAN["csk"] / 2, PLAN["insert_hole"] / 2, PLAN["insert_lead"]
    zi, sunk = -T_PCB - PLAN["insert_deep"], (PLAN["csk"] - CSK_HEAD) / 2
    ax.add_patch(Polygon([(hy - s, 0), (hy - s, Z_FRONT_OUT - k + s), (hy - k, Z_FRONT_OUT), (hy + k, Z_FRONT_OUT), (hy + s, Z_FRONT_OUT - k + s), (hy + s, 0)], **hole))
    ax.add_patch(Polygon([(hy - i - le, -T_PCB), (hy - i, -T_PCB - le), (hy - i, zi), (hy + i, zi), (hy + i, -T_PCB - le), (hy + i + le, -T_PCB)], **hole))
    od = next(o for o, h in INSERTS.items() if h == PLAN["insert_hole"])
    ax.add_patch(Rectangle((hy - od / 2, -T_PCB - INSERT_LEN), od, INSERT_LEN, fc="#ffd54f", ec="#8d6e00", lw=1.0, hatch="|||", zorder=5))
    zt = Z_FRONT_OUT - sunk                                   # top of the head, an ISO 7046 one: 4.7 across, its cone 5.5
    ax.add_patch(Polygon([(hy - 2.35, zt), (hy - 2.35, zt - 0.4), (hy - 1.25, zt - 1.5), (hy - 1.25, zt - SCREW_LEN), (hy + 1.25, zt - SCREW_LEN),
                          (hy + 1.25, zt - 1.5), (hy + 2.35, zt - 0.4), (hy + 2.35, zt)], closed=True, fc="#b0bec5", ec="#37474f", lw=1.0, zorder=6))
    ax.annotate("M2.5 × 10 沉頭螺絲\n從正面鎖", (hy + 1.6, zt - 0.1), (hy + 2.4, Z_FRONT_OUT + 1.5), ha="center", va="center", fontsize=9.5, color="#37474f", arrowprops=dict(arrowstyle="-", color="#37474f", lw=0.8), zorder=8)
    ax.annotate("熱熔銅套，長 4\n壓進背蓋的柱子", (hy - od / 2 + 0.3, -T_PCB - 2.4), (hy - 7.6, -T_PCB - 2.4), ha="center", va="center", fontsize=9.5, color="#8d6e00", arrowprops=dict(arrowstyle="-", color="#8d6e00", lw=0.8), zorder=8)
    dim(ax, (hy - 4.6, 0.0), (hy - 4.6, Z_FRONT_IN), "%.2f" % Z_FRONT_IN, (hy - 6.4, Z_FRONT_IN / 2))
    finish(ax, y0, y1, "E：切過螺絲。螺絲頭壓住正面殼和板子，背蓋靠銅套拉住")
    fig.suptitle("主機外殼規劃（草案）：南北向的剖面，每一格各自按比例。橘色是外殼，綠色是電路板，藍色是螢幕", fontsize=16, y=0.985)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.92, bottom=0.01, wspace=0.03, hspace=0.12)
    fig.savefig(path, dpi=105, facecolor="white")
    print("wrote", path)


if __name__ == "__main__":
    front_and_back(os.path.join(HERE, "plan-front.png"))
    sections(os.path.join(HERE, "plan-sections.png"))
    print("outer %.1f x %.1f x %.1f mm; front wall inner face %.2f mm above the board; "
          "caps %.2f out of the wall, boss %.2f..%.2f above the plunger"
          % (OUT[2] - OUT[0], OUT[3] - OUT[1], Z_FRONT_OUT - Z_BACK_OUT, Z_FRONT_IN, CAP_PROUD, *CAP_REST))
