#!/usr/bin/env python3
"""Draw the tracks of a board by layer, over its pads (system Python with matplotlib).

    python3 tools/plot_routing.py [board.kicad_pcb] [out.png] [x0 y0 x1 y1]

Without arguments it draws host.kicad_pcb to routing.png. With a box in board
millimetres it draws that part enlarged, with net names on the pads. Zone
fills are not drawn: red is F.Cu, green In2.Cu, blue B.Cu; In1.Cu is the
ground plane and carries no tracks. Yellow vias belong to a signal or supply
net, grey ones to ground. The view is from the component side; the dashed
rectangle is the display on the other side.
"""
import json
import os
import sys
import tempfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Circle, Polygon

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "common"))
import freeroute  # noqa: E402

args = sys.argv[1:]
pcb = args[0] if args else os.path.join(ROOT, "host.kicad_pcb")
out = args[1] if len(args) > 1 else os.path.join(ROOT, "routing.png")
plan = json.load(open(os.path.join(HERE, "blocks.json")))
W, H = plan["board"]
N = plan["north"]
box = tuple(map(float, args[2:6])) if len(args) >= 6 else (-2.0, N - 2.0, W + 2.0, H + 2.0)

tmp = tempfile.mkdtemp()
freeroute.kicad("extract", pcb, os.path.join(tmp, "g.json"))
freeroute.kicad("tracks", pcb, os.path.join(tmp, "t.json"))
geo = json.load(open(os.path.join(tmp, "g.json")))
cu = json.load(open(os.path.join(tmp, "t.json")))

w, h = box[2] - box[0], box[3] - box[1]
scale = min(26 / w, 20 / h)   # inches per mm
fig, ax = plt.subplots(figsize=(w * scale, h * scale), dpi=110)
pt = scale * 72               # points per mm
for p in geo["pads"]:
    if p["poly"]:
        ax.add_patch(Polygon(p["poly"], closed=True, fc="#E4E4E4" if p["net"] == "GND" else "#C8C8C8", ec="#888888",
                             lw=0.3, zorder=2))
    if p["drill"]:
        ax.add_patch(Circle((p["x"], p["y"]), max(p["drill"]) / 2, fc="white", ec="#444444", lw=0.4, zorder=6))
COLOUR = {"B.Cu": "#1E64C8", "In2.Cu": "#2E9E44", "F.Cu": "#D03030"}
for z, layer in enumerate(COLOUR):
    mine = [t for t in cu["tracks"] if t["layer"] == layer]
    ax.add_collection(LineCollection([(t["a"], t["b"]) for t in mine], colors=COLOUR[layer],
                                     linewidths=[t["w"] * pt for t in mine], alpha=0.75, capstyle="round", zorder=3 + z))
for v in cu["vias"]:
    ax.add_patch(Circle((v["x"], v["y"]), v["d"] / 2, fc="#B0B0B0" if v["net"] == "GND" else "#F0C000", ec="#333333",
                        lw=0.3, zorder=7))
    ax.add_patch(Circle((v["x"], v["y"]), v["drill"] / 2, fc="white", ec="none", zorder=8))
x0, y0, x1, y1 = plan["display"]   # on the other side of the board
ax.plot([x0, x1, x1, x0, x0], [y0, y0, y1, y1, y0], color="#5A6B7B", lw=0.8, ls="--", zorder=9)
nx0, ny0, nx1, ny1 = plan["notch"]
edge = [(x, y) for x, y, _ in plan["outline"]]
ax.plot([x for x, _ in edge + edge[:1]], [y for _, y in edge + edge[:1]], color="black", lw=1.2, zorder=9)
if w < 45:   # a close-up: say what is what
    for p in geo["pads"]:
        if box[0] < p["x"] < box[2] and box[1] < p["y"] < box[3] and p["net"] not in ("", "GND") \
                and not p["net"].startswith("unconnected"):
            ax.text(p["x"], p["y"], p["net"][:11], fontsize=max(3.5, min(6, 110 / w)), ha="center", va="center",
                    zorder=10, clip_on=True)
    for ref, d in geo["parts"].items():
        if box[0] < d["x"] < box[2] and box[1] < d["y"] < box[3]:
            ax.text(d["box"][0] + 0.1, d["box"][1] + 0.1, ref, fontsize=max(4, min(7, 130 / w)), ha="left", va="top",
                    color="#7A1FA2", zorder=10, clip_on=True)
ax.set_xlim(box[0], box[2])
ax.set_ylim(box[3], box[1])
ax.set_aspect("equal")
ax.grid(lw=0.2)
fig.tight_layout()
fig.savefig(out)
print("%s: %d tracks, %d vias" % (out, len(cu["tracks"]), len(cu["vias"])))
