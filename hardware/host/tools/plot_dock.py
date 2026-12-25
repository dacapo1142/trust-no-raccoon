#!/usr/bin/env python3
"""Put the three renders of tools/render_dock.py into one labelled picture: dock-3d.png.

    python3 tools/plot_dock.py
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WORK = os.path.join(ROOT, "routing", "dock")
plt.rcParams["font.family"] = ["Heiti TC", "Arial Unicode MS", "sans-serif"]

# Per view: title, then labels as (text, point it names, where the text stands), in pixels of the 2400 x 1600 render.
VIEWS = (
    ("apart-host", "分開，從模組那一側看：主機這一半是平面接點",
     (("主機的 J6\n兩個平面接點，兩端各一顆磁鐵", (1270, 640), (1500, 1080)),
      ("主機背面", (1900, 250), None),
      ("外接模組（示意，還沒設計）", (560, 1300), None),
      ("模組的那一半", (900, 820), (330, 640)))),
    ("apart-module", "分開，從主機那一側看：模組這一半是彈簧針",
     (("兩支彈簧針", (1160, 570), (1480, 250)),
      ("磁鐵，一顆 N 一顆 S\n方向反了會被推開", (910, 640), (300, 1150)),
      ("主機的 J6（背後）\n兩支焊腳穿過板子", (1330, 850), (1750, 560)),
      ("主機背面", (1500, 1350), None))),
    ("mated", "吸上之後：兩塊板子在同一個平面，邊對邊",
     (("兩半靠磁鐵吸住\n彈簧針壓在平面接點上", (1270, 640), (1500, 1100)),
      ("主機背面", (1900, 250), None),
      ("外接模組", (700, 1250), None))),
)


def main():
    fig, axes = plt.subplots(1, 3, figsize=(24, 6.2), dpi=110)
    for ax, (name, title, labels) in zip(axes, VIEWS):
        ax.imshow(plt.imread(os.path.join(WORK, "dock-%s.png" % name)))
        ax.set_title(title, fontsize=15, pad=8)
        ax.axis("off")
        for text, point, at in labels:
            box = dict(boxstyle="round,pad=0.35", fc="white", ec="#333333", lw=0.8, alpha=0.92)
            if at is None:
                ax.text(*point, text, fontsize=12, ha="center", va="center", bbox=box)
            else:
                ax.annotate(text, xy=point, xytext=at, fontsize=12, ha="center", va="center", bbox=box,
                            arrowprops=dict(arrowstyle="->", color="#111111", lw=1.4))
    fig.suptitle("外接模組怎麼接上主機：板緣的直角磁吸 Pogo 連接器（LXWCONN 18061，2 腳）", fontsize=17, y=0.995)
    fig.tight_layout(rect=(0, 0, 1, 0.96), w_pad=0.6)
    out = os.path.join(ROOT, "dock-3d.png")
    fig.savefig(out)
    print("Wrote", out)


if __name__ == "__main__":
    main()
