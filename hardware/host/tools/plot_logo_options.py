#!/usr/bin/env python3
"""Draw the two ways of putting the emblem and the wordmark together, each in the display's frame.

  python3 tools/plot_logo_options.py        writes logo-layout-options.png

Left is the one on the board (make_logo.LAYOUT), right the other one of make_logo.LAYOUTS. Both are made
printable the same way. The three notes in the frame are drawn as grey bars where they are on the board
(their lengths from the board's render: 1.03 mm a letter at size 1.2, 0.82 mm at size 1.0), to show what a
layout would lie on. Seen from the display side.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import make_logo as ml  # noqa: E402
import placement as pl  # noqa: E402

plt.rcParams["font.family"] = ["Heiti TC", "Arial Unicode MS", "sans-serif"]
NOTES = ((3.0, 1.2, 21 * 1.03), (5.2, 1.0, 44 * 0.82), (7.4, 1.0, 38 * 0.82))   # below the frame's top, height, length


def main():
    x0, y0, x1, y1 = pl.DISPLAY
    left, right = pl.W - x1, pl.W - x0      # the frame as the display side sees it
    cx, cy = pl.W - pl.LOGO[0], pl.LOGO[1]
    fig, axes = plt.subplots(1, 2, figsize=(16, 6.2))
    for ax, layout in zip(axes, [ml.LAYOUT] + [k for k in ml.LAYOUTS if k != ml.LAYOUT]):
        ink = ml.printable(ml.compose(layout)[0])
        bx0, by0, bx1, by1 = ink.bounds
        ax.set_facecolor("#111111")
        ax.add_patch(Rectangle((left, y0), right - left, y1 - y0, facecolor="none", edgecolor="#f3f3ef", linewidth=0.8))
        hit = False
        for dy, h, length in NOTES:
            bar = (left + 2.0, y0 + dy - h / 2, left + 2.0 + length, y0 + dy + h / 2)
            over = ink.intersects(ml.box(bar[0] - cx, bar[1] - cy, bar[2] - cx, bar[3] - cy))
            hit = hit or over
            ax.add_patch(Rectangle(bar[:2], length, h, facecolor="#c0392b" if over else "#777777", edgecolor="none"))
        for p in ml.pieces(ink):
            q = ml.patch(p, "#f3f3ef")
            q.set_transform(matplotlib.transforms.Affine2D().translate(cx, cy) + ax.transData)
            ax.add_patch(q)
        size = ml.LAYOUTS[layout]
        name = "左右排（板子上現在這一版）" if layout == ml.LAYOUT else "上下排（另一種排法）"
        note = "壓到框裡的字（紅色），要用得先挪字" if hit else "框裡的三行字（灰色）不用動"
        ax.set_title("%s：圓徽 %g mm、字標寬 %g mm，整個 %.1f × %.1f mm；%s"
                     % (name, size["emblem"], size["wordmark"], bx1 - bx0, by1 - by0, note), fontsize=10.5)
        ax.set_xlim(left - 1.5, right + 1.5)
        ax.set_ylim(y1 + 1.5, y0 - 1.5)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
    fig.suptitle("logo 在螢幕框（62.8 × 42.82 mm）裡的兩種排法，同一個比例", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    out = os.path.join(ROOT, "logo-layout-options.png")
    fig.savefig(out, dpi=120)
    print(out)


if __name__ == "__main__":
    main()
