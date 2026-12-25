#!/usr/bin/env python3
"""display-install.png: how the display goes on the board, over the renders of the two sides (run in hardware/host).

Pin 1 of the display: Sharp LCP-2110015A figure 8-1 (circled 1 and 10, both views). Pins of J5: host.kicad_pcb."""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon, FancyArrowPatch, Circle
from PIL import Image

plt.rcParams["font.family"] = ["Heiti TC", "Arial Unicode MS", "sans-serif"]
RED, BLUE, GOLD, INK = "#d02a1e", "#1f6fb2", "#c98a00", "#222222"
fig = plt.figure(figsize=(15, 13.2), facecolor="white")
fig.text(0.03, 0.972, "螢幕安裝：第 1 腳的位置和排線的插法", fontsize=23, color=INK, weight="bold", va="center")
fig.text(0.03, 0.945, "先拔掉 USB 線。螢幕面朝外，排線繞過下緣的缺口，插進零件面的 J5", fontsize=15, color="#555555", va="center")

def side(rect, name, box, title):                      # picture in board millimetres; box is x0, x1, y0, y1 (y down)
    ax = fig.add_axes(rect); im = Image.open(name).convert("RGB")
    if "bottom" in name: k, ox, oy = 1475 / 70, 146, 142
    else: k, ox, oy = 2430 / 70, 268, 239
    ax.imshow(im, extent=((0 - ox) / k, (im.width - ox) / k, (im.height - oy) / k, (0 - oy) / k), interpolation="lanczos")
    ax.set_xlim(box[0], box[1]); ax.set_ylim(box[3], box[2]); ax.set_xticks([]); ax.set_yticks([]); ax.set_title(title, fontsize=17, loc="left", color=INK, pad=8)
    return ax

def note(ax, text, to, at, colour=RED, size=14, ha="center"):
    ax.annotate(text, xy=to, xytext=at, fontsize=size, color=colour, ha=ha, va="center", zorder=20, bbox=dict(boxstyle="round,pad=0.35", fc="white", ec=colour, lw=1.4),
                arrowprops=dict(arrowstyle="-|>", color=colour, lw=2))

a = side([0.03, 0.40, 0.455, 0.505], "render-bottom.png", (-2, 72, -3, 68), "① 正面（按鍵這一面）")
a.add_patch(Rectangle((3.55, 7.72), 62.8, 42.82, fc="#dfe7ea", ec=BLUE, lw=2.5, alpha=0.9, zorder=5))
a.text(35, 27, "螢幕，顯示面朝外\n對齊白色方框", fontsize=17, color=BLUE, ha="center", va="center", zorder=6)
cx = 34.95
a.add_patch(Polygon([(cx - 4.7, 50.54), (cx + 4.7, 50.54), (cx + 4.7, 52.4), (cx - 4.7, 52.4)], fc="#e0a030", ec=INK, lw=1, zorder=6))
a.text(cx + 3.6, 51.5, "1", fontsize=13, color=RED, weight="bold", ha="center", va="center", zorder=7); a.text(cx - 3.4, 51.5, "10", fontsize=12, color=INK, ha="center", va="center", zorder=7)
note(a, "排線第 1 腳在右邊\n板上印的「1」也在這一側", (40.2, 51.6), (56, 41.5)); note(a, "排線從這裡繞到背面", (cx, 52.6), (cx, 61.5), INK)

b = side([0.515, 0.40, 0.455, 0.505], "render-top.png", (19, 51, 37.5, 68.2), "② 零件面，J5 附近放大（左右和 ① 相反）")
X = lambda front: 70 - front
b.add_patch(Polygon([(X(cx) - 4.7, 52.2), (X(cx) + 4.7, 52.2), (X(cx) + 4.7, 51.1), (X(cx) + 2.75, 49.4), (X(cx) + 2.75, 46.9), (X(cx) - 2.75, 46.9), (X(cx) - 2.75, 49.4), (X(cx) - 4.7, 51.1)], fc="#e0a030", ec=INK, lw=1.2, alpha=0.93, zorder=6))
b.text(X(cx) - 2.05, 48.3, "1", fontsize=14, color=RED, weight="bold", ha="center", va="center", zorder=7); b.text(X(cx) + 1.9, 48.3, "10", fontsize=13, color=INK, ha="center", va="center", zorder=7)
b.add_patch(FancyArrowPatch((X(cx), 57.6), (X(cx), 53.0), arrowstyle="-|>", mutation_scale=26, color=RED, lw=3, zorder=8))
b.text(X(cx), 59.5, "排線從缺口\n這邊往上插", fontsize=14, color="white", ha="center", va="center", zorder=8)
note(b, "插座的掀蓋\n在排線的對面這一側", (X(cx) + 1.6, 44.3), (44, 39.8), BLUE)
note(b, "第 1 腳（SCLK）在左邊\n「TRNG C」那一側", (X(37.2), 47.6), (25.2, 40.3)); note(b, "第 10 腳（接地）在右邊\nU5 那一側", (X(32.7), 47.8), (45.6, 55.6), INK)

c = fig.add_axes([0.03, 0.025, 0.94, 0.315]); c.set_xlim(0, 60); c.set_ylim(-9.2, 8.6); c.axis("off")
c.text(0, 7.9, "③ 從側面看（示意，厚度放大）", fontsize=17, color=INK, va="center")
c.add_patch(Rectangle((8, -1.2), 31, 2.4, fc="#26352c", ec=INK)); c.text(17, 0, "電路板", fontsize=14, color="white", ha="center", va="center")
c.add_patch(Rectangle((8, 1.5), 27.5, 2.0, fc="#dfe7ea", ec=BLUE, lw=2)); c.text(20, 2.5, "螢幕（顯示面朝上）", fontsize=14, color=BLUE, ha="center", va="center")
import numpy as np
t = np.linspace(np.pi / 2, -np.pi / 2, 60); x0 = 40.2; R = 2.95
px = np.concatenate([[35.0], x0 + R * np.cos(t), [25.5]]); py = np.concatenate([[2.2], -0.75 + R * np.sin(t), [-3.7]])
c.plot(px, py, color="#e0a030", lw=7, solid_capstyle="butt", zorder=5)
c.add_patch(Rectangle((25.5, -4.35), 7.5, 0.36, fc="#8a5a00", ec="none", zorder=7))
c.plot([25.5, 32.2], [-3.33, -3.33], color="#ffd21f", lw=4, zorder=7)
c.add_patch(Rectangle((20.2, -5.3), 7.4, 4.1, fc="#f3f3ee", ec=INK, lw=1.5, zorder=4)); c.text(22.7, -3.4, "J5", fontsize=14, ha="center", va="center", zorder=8)
c.add_patch(Rectangle((17.6, -5.3), 2.6, 1.5, fc="#333333", ec=INK, zorder=4))
note(c, "掀蓋", (18.8, -5.2), (14.5, -7.6), BLUE); note(c, "金色接點那一面\n朝向電路板", (31.3, -3.2), (47.2, -5.0), GOLD, ha="left"); note(c, "看得到的這一面是補強片，沒有接點", (30, -4.5), (31.5, -7.8), "#8a5a00")
note(c, "只往背面折，弧度放鬆，不要壓出折痕\n排線總共最多折 3 次", (x0 + R, 0.2), (47.2, 3.6), RED, ha="left")
fig.savefig("display-install.png", dpi=110); print("ok")
