#!/usr/bin/env python3
"""Put the renders of render_case.py on one sheet with a line under each (system Python).

    python3 hardware/enclosure/plot_case.py      writes case-render.png
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.image as mpimg  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
import sys  # noqa: E402
sys.path.insert(0, HERE)
import case_params as cp  # noqa: E402
plt.rcParams["font.family"] = ["Heiti TC", "Arial Unicode MS", "sans-serif"]

SHEET = [
    ("front", "正面：螢幕窗，下面兩顆是鍵帽"),
    ("back", "背面：背蓋（螺絲從正面鎖，背面是平的）"),
    ("open", "背蓋拿掉：板子放在正面殼裡"),
    ("exploded", "分解：由下往上是螺絲、正面殼、鍵帽、螢幕、板子、背蓋"),
    ("cut", "只留西半邊的殼：看殼裡面的高度"),
    ("usb", "北邊：兩個 USB-C 的座口和殼面齊平"),
    ("pogo", "南邊：J6 的座面比殼面凸出 %.1f mm" % cp.POGO_PROUD),
]


def main():
    fig, axes = plt.subplots(2, 4, figsize=(26, 10.6))
    cells = list(axes.flat)
    for ax, (name, text) in zip(cells, SHEET):
        ax.imshow(mpimg.imread(os.path.join(HERE, "render", "case-%s.png" % name)))
        ax.set_title(text, fontsize=13.5, pad=8)
        ax.axis("off")
    last = cells[len(SHEET)]
    last.axis("off")
    last.text(0.02, 0.92, "這是提案的第一個模型，沒有印過。\n\n"
              "板子和上面的零件是真的板檔；\n外殼來自 host_case.scad；\n螢幕和螺絲頭是簡化的方塊和圓柱。\n\n"
              "外形 %.1f × %.1f × %.1f mm（不含凸出的鍵帽）。\n\n"
              % (cp.OUT[2] - cp.OUT[0], cp.OUT[3] - cp.OUT[1], cp.Z_FRONT_OUT - cp.Z_BACK_OUT) +
              "除錯排針 J3、J4 沒有畫：焊上去會比背蓋高，\n裝殼的板子不焊。\n\n"
              "圖裡看不到的：排線、背蓋柱子裡的銅套。",
              fontsize=13, va="top", ha="left", linespacing=1.5, transform=last.transAxes)
    fig.suptitle("主機外殼提案的 3D 算圖（草案）", fontsize=18, y=0.985)
    fig.subplots_adjust(left=0.005, right=0.995, top=0.9, bottom=0.01, wspace=0.02, hspace=0.16)
    out = os.path.join(HERE, "case-render.png")
    fig.savefig(out, dpi=100, facecolor="white")
    print("wrote", out)


if __name__ == "__main__":
    main()
