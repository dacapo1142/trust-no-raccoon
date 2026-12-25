#!/usr/bin/env python3
"""Draw floorplan.png from placement.csv and blocks.json (system Python with matplotlib).

Two panels. The left one is the component side, the back of the device, in the coordinates of
placement.py. The right one is the front as the user sees it, which is the bottom side mirrored left
to right: the display, the two buttons, and the pins that come through from the back.
"""
import csv
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, Polygon, Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
plt.rcParams["font.family"] = ["Heiti TC", "Arial Unicode MS", "sans-serif"]

plan = json.load(open(os.path.join(HERE, "blocks.json")))
rows = list(csv.DictReader(open(os.path.join(ROOT, "placement.csv"))))
W, H = plan["board"]
N = plan["north"]
NX0, NY0, NX1, NY1 = plan["notch"]

STYLE = {
    "POWER": ("#CFE8C9", "USB-C 入口與電源"),
    "FW": ("#F3E1B3", "FW 孔：偵測、重置、資料線開關"),
    "MCU": ("#DAD5F2", "RP2354A"),
    "TRNG_A": ("#F6C6B3", "TRNG A：突崩雜訊（升壓在南端）"),
    "TRNG_B": ("#B9DDF3", "TRNG B：Infinite Noise"),
    "TRNG_C": ("#C9EBD9", "TRNG C：振盪器抖動"),
    "UI": ("#F7F0C4", "螢幕接頭、按鍵、Pogo 輸入"),
    "MECH": ("#FFFFFF", "固定孔、定位點"),
}
SMALL = ("R", "C", "L", "D", "TP", "Q", "H", "FID")
THROUGH = ("J1", "J2", "H1", "H2", "H3", "H4", "TH1", "TH2", "TH3")   # they take room on both sides


def box(r):
    return tuple(float(r[k]) for k in ("cx0", "cy0", "cx1", "cy1"))


def outline(flip):
    pts = [(x, y) for x, y, _ in plan["outline"]]
    return [(W - x if flip else x, y) for x, y in pts]


fig, axes = plt.subplots(1, 2, figsize=(26, 12.5), dpi=140)
for ax, side, flip, title in ((axes[0], "F", False, "背面（零件面），座標和 placement.py 相同"),
                              (axes[1], "B", True, "正面（使用者看到的那一面）")):
    fx = (lambda x: W - x) if flip else (lambda x: x)
    ax.add_patch(Polygon(outline(flip), closed=True, fc="#FBFBF8", ec="black", lw=1.8, zorder=1))
    x0, y0, x1, y1 = plan["display"]
    if side == "B":
        ax.add_patch(Rectangle((fx(x1), y0), x1 - x0, y1 - y0, fc="#EEF1F4", ec="#5A6B7B", lw=1.2, zorder=2))
        ax.text(W / 2, (y0 + y1) / 2, "螢幕 LS027B7DH01\n62.8 × 42.82 mm，貼在這一面", ha="center", va="center",
                fontsize=13, color="#5A6B7B", zorder=3)
        px0, py0, px1, py1 = plan["fpc"]
        ax.add_patch(Rectangle((fx(px1), y1), px1 - px0, NY0 - y1, fc="#F4E9D8", ec="#A67C3B", lw=1.0, zorder=2))
        ax.text(W / 2, NY0 + 2.6, "排線從這裡\n繞到背面", ha="center", va="center", fontsize=8, color="#A67C3B", zorder=3)
        ax.text(fx(px0) + 0.4, (y1 + NY0) / 2, "1", ha="left", va="center", fontsize=8, color="#A67C3B", zorder=3)
    else:
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="none", ec="#5A6B7B", ls=":", lw=1.0, zorder=2))
        ax.text(x1 - 0.5, y1 - 0.6, "螢幕在另一面", ha="right", va="bottom", fontsize=7, color="#5A6B7B", zorder=7)
        px0, py0, px1, py1 = plan["fpc"]
        ax.add_patch(Rectangle((px0, py0), px1 - px0, py1 - py0, fc="#F4E9D8", ec="#A67C3B", lw=1.0, zorder=2))
        ax.text((px0 + px1) / 2, (py0 + py1) / 2, "排線", ha="center", va="center", fontsize=8, color="#A67C3B", zorder=3)
        for name, (fx0, fy0, fx1, fy1) in plan.get("frames", {}).items():
            ax.add_patch(Rectangle((fx0, fy0), fx1 - fx0, fy1 - fy0, fc="none", ec="#222222", lw=1.3, zorder=5))
        for name, (ax0, ay0, ax1, ay1) in plan["areas"].items():
            ax.add_patch(Rectangle((ax0, ay0), ax1 - ax0, ay1 - ay0, fc="none", ec="#1565C0", ls="--", lw=1.0, zorder=3))
            ax.text(ax1 - 0.3, ay1 - 0.4, name, fontsize=7, color="#1565C0", ha="right", zorder=7)
        for name, (ax0, ay0, ax1, ay1) in plan["fill_keepouts"].items():
            ax.add_patch(Rectangle((ax0, ay0), ax1 - ax0, ay1 - ay0, fc="none", ec="#7A3DB8", ls=":", lw=1.0, zorder=3))
    for r in rows:
        bx0, by0, bx1, by1 = box(r)
        ref, mine = r["ref"], r["side"] == side
        if flip:
            bx0, bx1 = W - bx1, W - bx0
        if not mine:
            if ref in THROUGH:   # what comes through from the other side
                ax.add_patch(Rectangle((bx0, by0), bx1 - bx0, by1 - by0, fc="#EFEFEF", ec="#9A9A9A", ls=":", lw=0.9, zorder=3))
                ax.text((bx0 + bx1) / 2, (by0 + by1) / 2, ref, ha="center", va="center", fontsize=6, color="#9A9A9A", zorder=3)
            continue
        unfitted = r["dnp"] == "yes"
        ax.add_patch(Rectangle((bx0, by0), bx1 - bx0, by1 - by0, fc=STYLE[r["block"]][0], alpha=0.95,
                               ec="#C62828" if unfitted else "#333333", ls="--" if unfitted else "-",
                               lw=0.9 if unfitted else 0.5, zorder=4))
        if ref.startswith(("H", "FID", "TH")):
            continue
        small = ref.startswith(SMALL) and (bx1 - bx0) * (by1 - by0) < 9
        ax.text((bx0 + bx1) / 2, (by0 + by1) / 2, ref, ha="center", va="center", fontsize=4.6 if small else 8,
                rotation=90 if (by1 - by0) > 1.6 * (bx1 - bx0) and small else 0, color="#111111", zorder=6)
    for name, x in (("PWR", 26.0), ("FW", 44.0)):
        ax.text(fx(x), N - 2.2, name, ha="center", va="center", fontsize=10, weight="bold")
    if side == "B":
        for ref, name in (("SW1", "A"), ("SW2", "B")):
            r = next(r for r in rows if r["ref"] == ref)
            ax.text(W - float(r["x_mm"]), float(r["y_mm"]) + 6.6, name, ha="center", va="center", fontsize=10, weight="bold")   # as on the silkscreen
    ax.set_xlim(-3, W + 3)
    ax.set_ylim(H + 3, N - 4)
    ax.set_aspect("equal")
    ax.set_title(title, fontsize=13, loc="left")
axes[0].set_xlabel("mm（從零件面看；x 從西邊板緣算，y 0 在北邊板緣以南 %g mm）" % -N)
axes[1].set_xticks([])
fig.suptitle("主機 PoC 擺位圖，%g × %g mm，4 層：零件在背面，螢幕和按鍵在正面" % (W, H - N), fontsize=16, weight="bold", y=0.99)
handles = [Patch(fc=c, ec="#333333", label=t) for c, t in STYLE.values()]
handles += [Patch(fc="white", ec="#C62828", ls="--", label="預設不上件"),
            Patch(fc="#EFEFEF", ec="#9A9A9A", ls=":", label="從另一面穿過來的腳和孔"),
            Patch(fc="none", ec="#1565C0", ls="--", label="DRC 規則用的命名區域"),
            Patch(fc="none", ec="#7A3DB8", ls=":", label="零件面不鋪銅的區域")]
fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False, fontsize=10, bbox_to_anchor=(0.5, 0.005))
fig.tight_layout(rect=(0, 0.1, 1, 0.96))
fig.savefig(os.path.join(ROOT, "floorplan.png"))
