#!/usr/bin/env python3
"""Where the north board edge lies against the USB-C sockets: three ways, drawn to scale (system Python).

    python3 tools/plot_usb_edge.py [usb-edge-options.png]

The socket is the FW inlet J2, GCT USB4105-GF-A; the PWR inlet J1 (USB4125) has the same shell front and the
same distance from the front to its front stakes. Dimensions are from GCT's drawings of both parts
(USB4105 revision B4, USB4125 revision A6) and from placement.py. Coordinates are those of placement.py:
the sockets stay where they are and the edge moves. The board has the first of the three: the shells stand
1.4 mm past the edge, the user's rule and figure (see placement.py). Way A was chosen on 2026-11-28 on a
wrong account of where the 1.4 mm came from, and taken back on 2026-11-29.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import placement as pl  # noqa: E402

plt.rcParams["font.family"] = ["Heiti TC", "Arial Unicode MS", "sans-serif"]

FRONT = -1.4                         # y of the shell front
BODY = 7.35                          # shell length, USB4105
STAKE_F, STAKE_R = FRONT + 2.60, FRONT + 2.60 + 4.18   # centres of the front and rear stakes
GAP = 1.85                           # shell front to the plug's overmould when mated (GCT's mating view)
GLASS = pl.DISPLAY[1]                # north end of the display, on the other side of the board
X0 = pl.J2_X

GREEN, EDGE, SHELL, COPPER, PLUG, WALL = "#cfe8cf", "#1b5e20", "#9aa0a6", "#c98a2b", "#5b6b7a", "#f6c7a8"
WAYS = [
    ("板子現在的做法", 0.0, "外殼前緣超出板緣 1.4 mm", "板 70 × 65 mm",
     ["JLCPCB：零件超出板子。說明頁寫這種情形要用載具，", "而載具只列在 Standard 貼片的收費表裡"]),
    ("做法 A（試過一天，2026-11-29 改回）", FRONT, "板緣和外殼前緣切齊，GCT 圖面的畫法", "板 70 × 66.4 mm",
     ["JLCPCB：零件不超出板子，貼著板緣。", "Economic 貼片建議離板緣 0.3 mm 以上，這裡是 0"]),
    ("做法 B", FRONT - 0.5, "外殼前緣縮進板緣 0.5 mm", "板 70 × 66.9 mm",
     ["JLCPCB：符合 Economic 貼片", "「零件離板緣 0.3 mm 以上」的建議"]),
]


def oval(ax, x, y, w, h, **kw):
    r = min(w, h) / 2
    ax.add_patch(FancyBboxPatch((x - w / 2 + r, y - h / 2 + r), w - 2 * r, h - 2 * r,
                                boxstyle="round,pad=%f" % r, **kw))


def dim(ax, a, b, text, at, color="#b00020", side="v"):
    ax.annotate("", xy=a, xytext=b, arrowprops=dict(arrowstyle="<->", color=color, lw=1.6, shrinkA=0, shrinkB=0))
    ax.text(*at, text, color=color, fontsize=12.5, ha="center", va="center", fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.9))


def top(ax, edge):
    ax.add_patch(Rectangle((X0 - 9, edge), 18, 12, fc=GREEN, ec="none"))
    ax.plot([X0 - 9, X0 + 9], [edge, edge], color=EDGE, lw=2.5)
    ax.add_patch(Rectangle((X0 - 4.47, FRONT), 8.94, BODY, fc=SHELL, ec="#4a4f55", lw=1.2, alpha=0.55))
    for sx in (-4.32, 4.32):
        oval(ax, X0 + sx, STAKE_F, 1.0, 1.8, fc=COPPER, ec="none")
        oval(ax, X0 + sx, STAKE_F, 0.6, 1.4, fc="white", ec="none")
        oval(ax, X0 + sx, STAKE_R, 1.0, 2.1, fc=COPPER, ec="none")
        oval(ax, X0 + sx, STAKE_R, 0.6, 1.7, fc="white", ec="none")
    for px in (-3.2, -2.4, -1.75, -1.25, -0.75, -0.25, 0.25, 0.75, 1.25, 1.75, 2.4, 3.2):
        w = 0.6 if abs(px) > 2 else 0.3
        ax.add_patch(Rectangle((X0 + px - w / 2, FRONT + BODY + 0.33 - 1.15 / 2 - 0.33), w, 1.15, fc=COPPER, ec="none"))
    ax.plot([X0 - 9, X0 + 9], [GLASS, GLASS], color="#1565c0", lw=1.4, ls="--")
    ax.text(X0 + 8.8, GLASS + 0.55, "螢幕的上緣（在板子另一面）", color="#1565c0", fontsize=10.5, ha="right", va="center")
    ax.text(X0, FRONT + 3.5, "USB-C 母座\n（外殼）", fontsize=11.5, ha="center", va="center", color="#2b2f33")
    ax.text(X0 - 8.7, edge - 0.55, "板緣", color=EDGE, fontsize=12, ha="left", va="center", fontweight="bold")
    web = STAKE_F - 0.7 - edge
    x = X0 + 6.3
    ax.plot([X0 + 4.32, x + 0.5], [STAKE_F - 0.7, STAKE_F - 0.7], color="#b00020", lw=0.8, ls=":")
    dim(ax, (x, edge), (x, STAKE_F - 0.7), "%.1f mm" % web, (x + 1.55, (edge + STAKE_F - 0.7) / 2))
    ax.text(x + 0.2, STAKE_F + 0.75, "固定腳的槽孔\n到板緣", color="#b00020", fontsize=10.5, ha="center", va="center")
    ax.set_xlim(X0 - 9, X0 + 9)
    ax.set_ylim(8.4, -4.2)
    ax.set_aspect("equal")
    ax.axis("off")


def side(ax, edge):
    """A cut through the middle of the socket, seen from the east: outside (north) is left."""
    room = edge - (FRONT - GAP)
    ax.add_patch(Rectangle((FRONT - GAP, -2.6), room, 8.2, fc=WALL, ec="none", alpha=0.75))
    ax.add_patch(Rectangle((edge, -1.6), 9.2 - edge, 1.6, fc=GREEN, ec=EDGE, lw=1.5))
    ax.add_patch(Rectangle((GLASS, -2.6), 9.2 - GLASS, 1.0, fc="#bbdefb", ec="#1565c0", lw=1.0))
    ax.text(8.2, -3.05, "螢幕", color="#1565c0", fontsize=10.5, ha="center", va="center")
    ax.add_patch(Rectangle((FRONT, 0), BODY, 3.31, fc=SHELL, ec="#4a4f55", lw=1.2, alpha=0.55))
    for sy in (STAKE_F, STAKE_R):
        ax.add_patch(Rectangle((sy - 0.3, -0.95), 0.6, 0.95, fc="#6b7178", ec="none"))
    ax.add_patch(Rectangle((-9.5, 1.73 - 3.25), FRONT - GAP + 9.5, 6.5, fc=PLUG, ec="#2f3a45", lw=1.2))
    ax.add_patch(Rectangle((FRONT - GAP, 1.73 - 1.2), GAP + 4.8, 2.4, fc="#dfe3e8", ec="#2f3a45", lw=1.0))
    ax.text(-7.0, 1.73, "插頭\n（膠殼最高\n6.5 mm）", color="white", fontsize=10.5, ha="center", va="center")
    ax.text(FRONT + 5.0, 4.0, "母座", fontsize=11, ha="center", va="center", color="#2b2f33")
    ax.text((STAKE_F + STAKE_R) / 2, -0.8, "電路板", fontsize=10.5, ha="center", va="center", color=EDGE)
    dim(ax, (FRONT - GAP, 5.0), (edge, 5.0), "%.2f mm" % room, ((FRONT - GAP + edge) / 2, 5.85))
    ax.text((FRONT - GAP + edge) / 2, -3.4, "外殼壁加間隙\n最多這麼厚", color="#8a3b12", fontsize=10.5, ha="center", va="center")
    ax.set_xlim(-9.5, 9.2)
    ax.set_ylim(-4.2, 6.6)
    ax.set_aspect("equal")
    ax.axis("off")


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), "usb-edge-options.png")
    fig, axes = plt.subplots(2, 3, figsize=(17, 9.4), gridspec_kw=dict(height_ratios=[1.0, 0.86]))
    for col, (name, edge, what, size, notes) in enumerate(WAYS):
        top(axes[0][col], edge)
        axes[0][col].set_title("%s\n%s\n%s" % (name, what, size), fontsize=14, pad=10)
        side(axes[1][col], edge)
        axes[1][col].text(0.5, -0.02, "\n".join(notes), transform=axes[1][col].transAxes, fontsize=11.5,
                          ha="center", va="top", color="#333333")
    fig.text(0.012, 0.70, "從零件面\n往下看", fontsize=13, ha="left", va="center", color="#555555")
    fig.text(0.012, 0.30, "從側面看，\n插頭插到底", fontsize=13, ha="left", va="center", color="#555555")
    fig.suptitle("USB-C 母座和北邊板緣：三種做法（母座位置不變，移動的是板緣；按比例）", fontsize=17, y=0.985)
    fig.subplots_adjust(left=0.07, right=0.99, top=0.84, bottom=0.10, wspace=0.05, hspace=0.02)
    fig.savefig(out, dpi=110, facecolor="white")
    print("wrote", out)


if __name__ == "__main__":
    main()
