#!/usr/bin/env python3
"""Displays that could stand in for the Sharp LS027B7DH01, drawn to scale on the board (system Python).

    python3 tools/plot_display_options.py [display-options.png]

Each panel: the 70 x 65 mm board, the outline of the display module, its active area, and 24 words laid out
as the firmware would have to, with each character cell at its real size. Drawn on 2026-11-30 for the
question "which display if the brand rule is dropped for it"; nothing on the board has been changed.

Outlines and active areas: Sharp's drawing of the LS027B7DH01; 4D Systems' datasheet of the 2.4 inch IPS
panel with ST7789V (42.72 x 60.26 mm outline, 36.72 x 48.96 mm active), which is the generic panel many
makers sell; Waveshare's page of its 2 inch IPS module (58 x 35 mm board, 30.6 x 40.8 mm active); the
2.9 inch e-paper size is from memory and marked so.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
plt.rcParams["font.family"] = ["Heiti TC", "Arial Unicode MS", "sans-serif"]
W, H = 70.0, 65.0
WORDS = ("abandon ability able about above absent absorb abstract absurd abuse access accident "
         "account accuse achieve acid acoustic acquire across act action actor actress actual").split()

# name, note, module (w, h), active (w, h), pixels (w, h), columns, rows, cell in px (w, h), colours
SHOW = [
    ("Sharp LS027B7DH01（原設計）", "反射式、不用背光；Digi-Key 約 NT$1,174", (62.8, 42.82), (58.8, 35.28), (400, 240), 2, 12, (16, 20), ("#e9ebe4", "#111111")),
    ("2.4 吋 IPS TFT，ST7789V", "要背光；外形幾乎和原設計一樣；不限品牌約 NT$100–200（價格憑記憶）", (60.26, 42.72), (48.96, 36.72), (320, 240), 2, 12, (14, 20), ("#101418", "#f2f2f2")),
    ("2.0 吋 IPS TFT，ST7789V", "要背光；字比較小；不限品牌約 NT$100–200（價格憑記憶）", (58.0, 35.0), (40.8, 30.6), (320, 240), 2, 12, (14, 20), ("#101418", "#f2f2f2")),
    ("2.9 吋電子紙 296×128（尺寸憑記憶）", "不用背光；斷電後畫面還在；比板子寬", (79.0, 36.7), (66.9, 29.06), (296, 128), 3, 8, (8, 16), ("#f4f4f0", "#111111")),
]


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), "display-options.png")
    k = 0.105                         # inches per mm
    span = (88.0, 72.0)               # each panel shows this many mm
    fig, axes = plt.subplots(2, 2, figsize=(2 * span[0] * k + 0.6, 2 * span[1] * k + 1.5))
    for ax, (name, note, module, active, pixels, cols, rows, cell, (bg, fg)) in zip(axes.flat, SHOW):
        x0, y0 = (span[0] - W) / 2, 3.5
        ax.add_patch(Rectangle((x0, y0), W, H, fc="#cfe8cf", ec="#1b5e20", lw=1.5))
        mx, my = x0 + (W - module[0]) / 2, y0 + 7.2            # the display starts 7.2 mm below the north edge
        ax.add_patch(Rectangle((mx, my), module[0], module[1], fc="#b9bdc3", ec="#4a4f55", lw=1.0))
        ax_, ay = mx + (module[0] - active[0]) / 2, my + (module[1] - active[1]) / 2
        ax.add_patch(Rectangle((ax_, ay), active[0], active[1], fc=bg, ec="#222222", lw=0.8))
        pitch = active[0] / pixels[0]
        cw, ch = cell[0] * pitch, cell[1] * pitch
        col_w = active[0] / cols
        used_h = rows * ch
        for i, word in enumerate(WORDS):
            c, r = divmod(i, rows)
            tx = ax_ + c * col_w + (col_w - 11 * cw) / 2
            ty = ay + (active[1] - used_h) / 2 + (r + 0.5) * ch
            ax.text(tx, ty, "%2d %s" % (i + 1, word), family="Menlo", fontsize=ch * k * 72 * 0.74, color=fg, ha="left", va="center")
        ax.text(span[0] / 2, y0 + H - 6.0, "字格 %d × %d 點＝%.1f × %.1f mm" % (cell[0], cell[1], cw, ch), ha="center", va="center", fontsize=11, color="#1b5e20")
        ax.text(span[0] / 2, y0 + H - 11.0, "模組 %.1f × %.1f mm，顯示區 %.1f × %.1f mm，%d × %d 點" % (module[0], module[1], active[0], active[1], pixels[0], pixels[1]),
                ha="center", va="center", fontsize=9.5, color="#333333")
        ax.set_title("%s\n%s" % (name, note), fontsize=12.5, pad=8)
        ax.set_xlim(0, span[0])
        ax.set_ylim(span[1], 0)
        ax.set_aspect("equal")
        ax.axis("off")
    fig.suptitle("螢幕候選：按比例畫在 70 × 65 mm 的板子上，24 個字照實際大小排（綠色是板子，灰色是模組外形）", fontsize=14.5, y=0.995)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.01, wspace=0.02, hspace=0.16)
    fig.savefig(out, dpi=120, facecolor="white")
    print("wrote", out)


if __name__ == "__main__":
    main()
