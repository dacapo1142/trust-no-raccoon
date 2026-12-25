#!/usr/bin/env python3
"""cap-tolerance.png: one button seen from the front, how far the switch may sit off its place, next to the printed outline."""
import os, sys
sys.dont_write_bytecode = True; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle
import case_params as c
plt.rcParams["font.family"] = ["Heiti TC", "Arial Unicode MS", "sans-serif"]
fig, ax = plt.subplots(figsize=(9, 9), dpi=130); (w, h), t, (ox, oy) = c.PLAN["cap"], c.PLAN["cap_wall"], c.SWITCH_OFF
def rr(x, y, r, **k): ax.add_patch(FancyBboxPatch((-x + r, -y + r), 2 * (x - r), 2 * (y - r), boxstyle="round,pad=%g,rounding_size=%g" % (r, r), **k))
rr(w / 2, h / 2, 1.0, fc="#f2a64a", ec="#8a3b12", lw=1.2); rr(w / 2 - t, h / 2 - t, 0.4, fc="#1f2428", ec="#8a3b12", lw=1.0)
ax.add_patch(Rectangle((-3 - ox, -3 - oy), 6 + 2 * ox, 6 + 2 * oy, fc="#5b84b1", ec="#a9c7e8", lw=1.2, ls="--"))
ax.add_patch(Rectangle((-3, -3), 6, 6, fc="#7a838c", ec="white", lw=1.0)); ax.add_patch(Circle((0, 0), 1.7, fc="#23272b", ec="none")); ax.add_patch(Circle((0, 0), c.PLAN["cap_boss"][0] / 2, fc="none", ec="#f2a64a", lw=1.6, ls="--"))
for s in (-1, 1): ax.add_patch(Rectangle((s * 3.45 - .075, -2.8), .15, 5.6, fc="white", ec="none", zorder=5)); ax.add_patch(Rectangle((-1.2, s * 3.15 - .075), 2.4, .15, fc="white", ec="none", zorder=5))
def note(x, y, tx, ty, s): ax.annotate(s, (x, y), (tx, ty), fontsize=12.5, ha="center", va="center", arrowprops=dict(arrowstyle="-", color="#444", lw=1), zorder=9)
note(3.45, 2.2, 6.9, 6.3, "板子上印的白框線"); note(-3.6, 3.3, -5.6, 6.9, "藍色：開關本體可以在的範圍\n左右各 %.1f、上下各 %.1f mm" % (ox, oy)); note(-2.4, -2.4, -5.8, -6.6, "開關焊在正中間的位置"); note(0.7, -0.75, 4.6, -6.7, "虛線：鍵帽裡面的凸台 ø%.1f" % c.PLAN["cap_boss"][0]); note(w / 2 - .4, 0.3, 7.3, 0.3, "鍵帽\n%.1f × %.1f" % (w, h))
ax.set_xlim(-8.3, 8.6); ax.set_ylim(-7.6, 7.8); ax.set_aspect("equal"); ax.axis("off"); fig.tight_layout(); fig.savefig(os.path.join(HERE, "cap-tolerance.png")); print("wrote cap-tolerance.png")
