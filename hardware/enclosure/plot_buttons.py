#!/usr/bin/env python3
"""Which button? The present one and four larger ones against the front shell, to scale (system Python).

    python3 hardware/enclosure/plot_buttons.py      writes button-options.png

Per row: a cut through a button, east to west; the same button on the east ear of the board, seen from the
front; and what the choice costs. The shell's numbers are from case_params.py, the board's from placement.py;
the switches' are from their makers' drawings (Omron B3U and B3FS, Alps SKQG, Diptronics DTSM-6, Panasonic
EVQ-Q2; read 2026-12-05 and checked by an independent reviewer the same day).

The comparison is made with one nub, 1.0 mm across, on every switch: how far it may sit off the plunger's
centre and still land wholly on the plunger, (plunger - nub) / 2. Past that the nub hangs over the plunger's
edge; the switch still works, pressed off its centre. The shell model's nub is 2.0 mm today, wider than the
present switch's plunger.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, Rectangle  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "host", "tools"))
import placement as pl  # noqa: E402
from case_params import PLAN, T_PCB, Z_BACK_OUT, Z_FRONT_IN  # noqa: E402

# The button tongues' figures as they were when this was drawn; since 2026-12-25 the shell has caps instead.
PLAN = dict(PLAN, rest_gap=0.3, tongue=0.6, tongue_w=8.0, tongue_n=4.0, tongue_free=2.0, nub=1.0, slot=0.5)

plt.rcParams["font.family"] = ["Heiti TC", "Arial Unicode MS", "sans-serif"]
GREEN, EDGE, CASE, CASE_E, BODY, PLUNGER, PAD, RED = "#cfe8cf", "#1b5e20", "#f1c9a5", "#8a3b12", "#8d9399", "#2b2f33", "#d4a017", "#b00020"

TONGUE_W, NUB = 8.0, 1.0
NOW = Z_FRONT_IN + PLAN["front"] - Z_BACK_OUT          # the device's thickness today
# body: along the leads, across them, height; plunger: diameter, top; tol: on the height, up and down, or None
# where the maker gives none; pads: centres from the switch's centre along and across the leads, then the pad's
# size the same way; at: centre of button A on the board; front: thickness of the front wall; hole: the wall is
# open over the switch, no tongue
OPTIONS = [
    dict(key="now", title="現在：Omron B3U-1000P，3 × 2.5 mm，高 1.6 mm", body=(3.0, 2.5, 1.2), plunger=(1.5, 1.6), tol=(0.15, 0.10),
         pads=(1.7, 0.0, 0.9, 1.7), two=True, leads="ew", at=(44.0, 56.2), front=PLAN["front"],
         lines=["按壓頭 ø1.5，行程 0.15 mm，1.5 N", "外殼模型現在的凸點是 ø2.0，比按壓頭還大",
                "Omron 專用的焊墊，沒有別家可以換", "JLCPCB 料庫現貨 4 萬顆（2026-11-27 查）"]),
    dict(key="skqg", title="① 5.2 × 5.2 mm 低矮型，高 1.5 mm：Alps SKQGABE010", body=(5.2, 5.2, 1.2), plunger=(2.0, 1.5), tol=None,
         pads=(3.1, 1.85, 1.8, 1.1), leads="ns", at=(44.0, 56.2), front=PLAN["front"],
         lines=["按壓頭 ø2.0，行程 0.25 mm，1.57 N", "外殼不用改，按鍵位置不用動",
                "板子：按鍵底下的走線要讓開（Alps 規定本體下不走線）", "同焊墊的還有 C&K PTS526 等多家",
                "JLCPCB 料庫現貨：Alps 3.6 萬、C&K 1.5 萬顆"]),
    dict(key="b3fs", title="② 6 × 6 mm 通用焊墊，裝平頭型，高 3.1 mm：Omron B3FS-1000P", body=(6.0, 6.3, 2.6), plunger=(3.0, 3.1), tol=(0.2, 0.2),
         pads=(4.1, 2.25, 2.2, 1.4), leads="ns", at=(45.0, 57.0), front=2.4,
         lines=["按壓頭 ø3.0，行程 0.25 mm，0.98 N（-1002P 是 1.47 N）", "外殼：正面壁 1.6 → 2.4 mm，彈片加長 1 mm",
                "板子：兩顆按鍵各往外 1 mm、往南 0.8 mm，UART_RX 一段線要挪", "同一組焊墊以後可以換別的高度、別家的 6×6",
                "JLCPCB 料庫現貨 6.7 萬顆"]),
    dict(key="std", title="③ 6 × 6 mm 通用焊墊，裝最常見的 4.3 mm：圓達 DTSM-61 這一類", body=(6.2, 6.2, 3.5), plunger=(3.5, 4.3), tol=None,
         pads=(4.1, 2.25, 2.2, 1.4), leads="ns", at=(45.0, 57.0), front=PLAN["front"], hole=6.8,
         lines=["按壓頭 ø3.5，行程 0.25 mm，1.0／1.6／2.5 N 可選", "本體 3.5 mm 高，超過正面壁的內面 1.4 mm：",
                "  殼只能開 6.8 mm 的方孔，手指直接按開關", "  （要蓋住它，正面壁得做到 3.5 mm 厚）",
                "板子和 ② 完全相同，可以先做 ② 之後再換", "電子材料行最容易買到的一種"]),
    dict(key="evq", title="④ 6.5 × 6 mm 低矮型，高 2.0 mm：Panasonic EVQ-Q2 的 01W 系列", body=(6.5, 6.0, 1.8), plunger=(3.0, 2.0), tol=(0.2, 0.2),
         pads=(3.4, 2.0, 3.2, 1.0), leads="ns", at=(45.0, 57.0), front=PLAN["front"],
         lines=["按壓頭 ø3.0，行程 0.25 mm，0.5 到 3.5 N 可選", "按壓頭只比本體高 0.2 mm，比行程小：",
                "  凸點一偏出按壓頭就先壓到本體，按不下去", "外殼不用改厚度，只改凸點；板子和 ② 一樣要挪",
                "Panasonic 專用的焊墊，腳彎在本體底下，比較難焊",
                "JLCPCB 料庫 2.0 mm 高的沒有現貨（有貨的是 3.1 mm）"]),
]


def section(ax, o):
    zin, zout = Z_FRONT_IN, Z_FRONT_IN + o["front"]
    bw = o["body"][0] if o["leads"] == "ew" else o["body"][1]      # the cut runs east to west
    bh = o["body"][2]
    pd, ph = o["plunger"]
    ax.add_patch(Rectangle((-7.5, -T_PCB), 15, T_PCB, fc=GREEN, ec=EDGE, lw=1.0))
    ax.text(-7.2, -T_PCB / 2, "電路板", ha="left", va="center", fontsize=9, color=EDGE)
    ax.add_patch(Rectangle((-bw / 2, 0), bw, bh, fc=BODY, ec="#444", lw=0.8, zorder=3))
    ax.add_patch(Rectangle((-pd / 2, bh), pd, ph - bh, fc=PLUNGER, ec="none", zorder=3))
    if o.get("hole"):
        h = o["hole"] / 2
        for x0, x1 in ((-7.5, -h), (h, 7.5)):
            ax.add_patch(Rectangle((x0, zin), x1 - x0, zout - zin, fc=CASE, ec=CASE_E, lw=1.0, zorder=2))
        ax.text(0, ph + 0.55, "按壓頭高出殼面 %.2f mm，沒有彈片" % (ph - zout), ha="center", va="center", fontsize=10, color=RED)
    else:
        tin = zout - PLAN["tongue"]
        s = PLAN["slot"]
        for x0, x1 in ((-7.5, -TONGUE_W / 2 - s), (TONGUE_W / 2 + s, 7.5)):
            ax.add_patch(Rectangle((x0, zin), x1 - x0, zout - zin, fc=CASE, ec=CASE_E, lw=1.0, zorder=2))
        ax.add_patch(Rectangle((-TONGUE_W / 2, tin), TONGUE_W, PLAN["tongue"], fc="#f7dcc3", ec=CASE_E, lw=1.0, zorder=2))
        nub_z = ph + PLAN["rest_gap"]
        ax.add_patch(Rectangle((-NUB / 2, nub_z), NUB, tin - nub_z, fc="#f7dcc3", ec=CASE_E, lw=1.0, zorder=4))
        ax.text(0, zout + 0.55, "彈片厚 0.8，凸點 ø%.1f、高 %.2f" % (NUB, tin - nub_z), ha="center", va="center", fontsize=10, color=CASE_E)
    ax.text(-7.3, (zin + zout) / 2, "正面壁 %.1f" % o["front"], ha="left", va="center", fontsize=9, color=CASE_E, zorder=6)
    ax.axhline(zin, color="#999", lw=0.6, ls=":", zorder=1)
    ax.text(7.4, zin - 0.08, "螢幕決定的高度 %.2f" % zin, ha="right", va="top", fontsize=7.5, color="#777")
    ax.set_xlim(-7.6, 7.6)
    ax.set_ylim(-T_PCB - 0.3, 5.9)
    ax.set_aspect("equal")
    ax.axis("off")


def footprint(o):
    """Body and pads on the board in board coordinates."""
    along, across, lp, wp = o["pads"]
    cx, cy = o["at"]
    bl, bw, _ = o["body"]
    pads = []
    for sa in (-1, 1):
        for sc in ((0,) if o.get("two") else (-1, 1)):
            if o["leads"] == "ew":
                pads.append((cx + sa * along - lp / 2, cy + sc * across - wp / 2, lp, wp))
            else:
                pads.append((cx + sc * across - wp / 2, cy + sa * along - lp / 2, wp, lp))
    body = (cx - bl / 2, cy - bw / 2, bl, bw) if o["leads"] == "ew" else (cx - bw / 2, cy - bl / 2, bw, bl)
    return body, pads


def plan(ax, o):
    """Seen from the front: east and west change sides."""
    fx = lambda x: pl.W - x                                                     # noqa: E731
    n = pl.NOTCH
    x0, x1, y0, y1 = 38.5, 55.5, 49.6, pl.H
    ax.add_patch(Rectangle((fx(x1), y0), x1 - n[2], y1 - y0, fc=GREEN, ec="none"))
    ax.add_patch(Rectangle((fx(n[2]), y0), n[2] - x0, n[1] - y0, fc=GREEN, ec="none"))
    ax.plot([fx(x0), fx(n[2]), fx(n[2])], [n[1], n[1], y1], color=EDGE, lw=1.4)
    ax.plot([fx(n[2]), fx(x1)], [y1, y1], color=EDGE, lw=1.4)
    ax.plot([fx(x0), fx(x1)], [pl.DISPLAY[3], pl.DISPLAY[3]], color="#1565c0", lw=1.0, ls="--")
    ax.text(fx(x1) + 0.2, pl.DISPLAY[3] - 0.45, "螢幕玻璃的下緣", fontsize=8, color="#1565c0", va="center")
    ax.text(fx(39.7), 59.0, "排線\n缺口", fontsize=8.5, color="#555", ha="center", va="center")
    for px in (51.10, 53.90):
        ax.add_patch(Circle((fx(px), 59.65), 0.75, fc="#bbb", ec="#555", lw=0.8))
    ax.text(fx(52.5), 61.2, "J6 的腳", fontsize=8, color="#555", ha="center", va="center")
    body, pads = footprint(o)
    for p in pads:
        ax.add_patch(Rectangle((fx(p[0] + p[2]), p[1]), p[2], p[3], fc=PAD, ec="#7a5c00", lw=0.8, zorder=3))
    ax.add_patch(Rectangle((fx(body[0] + body[2]), body[1]), body[2], body[3], fc=BODY, ec="#444", lw=0.8, alpha=0.75, zorder=4))
    ax.add_patch(Circle((fx(o["at"][0]), o["at"][1]), o["plunger"][0] / 2, fc=PLUNGER, ec="none", zorder=5))
    ax.set_xlim(fx(x1), fx(x0))
    ax.set_ylim(y1 + 0.3, y0)
    ax.set_aspect("equal")
    ax.axis("off")


def words(ax, o):
    pd, ph = o["plunger"]
    zout = Z_FRONT_IN + o["front"]
    y = 0.97
    if o.get("hole"):
        ax.text(0, y, "沒有會動的殼件，不會按歪", fontsize=14, color=RED, weight="bold", va="top")
    else:
        ax.text(0, y, "凸點可以偏 ±%.2f mm" % ((pd - NUB) / 2), fontsize=14, color=RED, weight="bold", va="top")
    y -= 0.14
    thick = zout - Z_BACK_OUT
    ax.text(0, y, "整台厚 %.1f mm" % thick + ("（加厚 %.1f mm）" % (thick - NOW) if thick - NOW > 0.05 else "（不變）"), fontsize=11.5, va="top")
    y -= 0.115
    for line in o["lines"]:
        sub = line.startswith("  ")
        ax.text(0.035 if sub else 0, y, ("" if sub else "• ") + line.strip(), fontsize=10.5, va="top", color="#555" if sub else "#333")
        y -= 0.105
    if not o.get("hole"):
        gap = PLAN["rest_gap"]
        t = ("開關高度的公差算進去是 %.2f 到 %.2f mm" % (gap - o["tol"][0], gap + o["tol"][1])) if o["tol"] else "開關高度的公差 Alps 沒有標（C&K 同型 ±0.1）"
        ax.text(0, y, "• 凸點到按壓頭留 %.2f mm；%s" % (gap, t), fontsize=9.5, va="top", color="#555")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")


def main():
    n = len(OPTIONS)
    fig, axes = plt.subplots(n, 3, figsize=(15.5, 3.75 * n + 1.5), gridspec_kw={"width_ratios": [1.0, 0.72, 1.1]})
    for i, o in enumerate(OPTIONS):
        section(axes[i][0], o)
        plan(axes[i][1], o)
        words(axes[i][2], o)
        body, pads = footprint(o)
        zout = Z_FRONT_IN + o["front"]
        nub = None if o.get("hole") else zout - PLAN["tongue"] - (o["plunger"][1] + PLAN["rest_gap"])
        print("%-5s body x %.2f..%.2f y %.2f..%.2f; pads x %.2f..%.2f y %.2f..%.2f; pads to notch edge %.2f, to glass %.2f; "
              "front wall %.1f, device %.2f mm; nub %s"
              % (o["key"], body[0], body[0] + body[2], body[1], body[1] + body[3], min(p[0] for p in pads),
                 max(p[0] + p[2] for p in pads), min(p[1] for p in pads), max(p[1] + p[3] for p in pads),
                 min(p[0] for p in pads) - pl.NOTCH[2], min(p[1] for p in pads) - pl.DISPLAY[3],
                 o["front"], zout - Z_BACK_OUT, "none" if nub is None else "%.2f high" % nub))
    fig.suptitle("按鍵換大顆：和正面殼、板子的關係，每一格按比例\n"
                 "左：東西向的剖面（橘色是外殼，灰色是開關本體，黑色是按壓頭）。中：按鍵 A 在板子上，從正面看，黃色是焊墊\n"
                 "「凸點可以偏」＝ 用同一個 ø%.1f 的凸點，偏離按壓頭中心多少還整個壓在按壓頭上。"
                 "手焊的位置加上板子在殼裡的間隙，粗估會偏到 ±0.5 mm" % NUB, fontsize=13, y=0.995)
    fig.subplots_adjust(left=0.02, right=0.99, top=1 - 2.0 / (3.75 * n + 1.5), bottom=0.01, wspace=0.04, hspace=0.30)
    for i, o in enumerate(OPTIONS):                    # a row's title, above all three of its pictures
        top = max(a.get_position().y1 for a in axes[i])
        fig.text(0.02, top + 0.006, o["title"], fontsize=14.5, ha="left", va="bottom", weight="bold")
    out = os.path.join(HERE, "button-options.png")
    fig.savefig(out, dpi=100)
    print("wrote", out)


if __name__ == "__main__":
    main()
