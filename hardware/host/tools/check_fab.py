#!/usr/bin/env python3
"""Check the manufacturing files in fab/ against each other, and draw the placement over the Gerbers (system Python).

    python3 tools/check_fab.py [--zoom x0 y0 x1 y1 out.png]

Reads only what export_fab.py wrote: the Gerbers, the drill files, the BOM, the placement file, and JLCPCB's
footprints (fab/placement.json carries them). It does not read the board, and the arithmetic is written
again here, so a wrong origin or a slip in export_fab.py's sums shows.

What it cannot show, because it starts from the same things as export_fab.py: that JLCPCB really turns its
own footprint counter-clockwise by the angle and puts its origin on the coordinates; that JLCPCB's
footprints are the ones in jlc_library.json; that a pad renumbered in jlc_parts.py (THEIR_PAD_IS_OURS: the
dot of L1) was renumbered rightly; that a C number is the right part for a position (export_fab.py checks
that against JLCPCB's description of the part). JLCPCB's placement preview is the check on those.

  1. The outline in the Gerber spans 0..W by 0..H and every hole of the drill files lies inside.
  2. BOM and placement file name the same parts, each once, each BOM line with a C number.
  3. Each part's JLCPCB footprint, turned and put where the placement file says, lands with every pad on an
     opening of the paste or the mask Gerber of the component side (its middle within 0.35 mm of the
     middle of an opening, or an opening inside it).
  4. Pad 1 of each part (A1 of a USB-C socket) is where the board has it: the part is the right way round.
  5. No via has an opening in either mask: the vias are covered.
  6. Each tooling hole (1.152 mm, not plated) has a mask opening of 1.448 mm on both sides, as JLCPCB asks.
  7. The folder holds the eleven Gerbers and the two drill files and nothing else.

Writes fab/placement-check.png: the mask openings of the component side in grey, JLCPCB's pads in green
where they land on an opening and in red where they do not, and pad 1 of each part twice: a blue dot where
the board has it, an orange ring where JLCPCB's footprint has it. Dot and ring must coincide.
"""
import csv
import json
import math
import os
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FAB = os.path.join(os.path.dirname(HERE), "fab")
GERBERS = os.path.join(FAB, "gerbers")
LAND = 0.35    # mm: how far the middle of a pad of theirs may lie from the middle of an opening
plt.rcParams["font.family"] = ["Heiti TC", "Arial Unicode MS", "sans-serif"]


def gerber(path):
    """A Gerber file as (flashes, strokes): flashes are (x, y, w, h) of each flashed aperture and of each
    filled region, strokes are the line segments drawn. Sizes are the bounding box of the aperture."""
    text = open(path).read()
    digits = int(re.search(r"%FSLAX\d(\d)Y\d\d\*%", text).group(1))
    scale = 10.0 ** -digits
    size = {}
    for code, kind, params in re.findall(r"%ADD(\d+)([A-Za-z_0-9]+),([^*]*)\*%", text):
        v = [float(p) for p in params.split("X") if p]
        if kind == "C":
            size[code] = (v[0], v[0])
        elif kind in ("R", "O"):
            size[code] = (v[0], v[1])
        elif kind == "RoundRect":       # KiCad's macro: corner radius, four corners, rotation
            xs, ys = v[1:9:2], v[2:9:2]
            size[code] = (max(xs) - min(xs) + 2 * abs(v[0]), max(ys) - min(ys) + 2 * abs(v[0]))
        else:                           # other macros of KiCad: polygons and turned shapes. Size unknown, small
            size[code] = (0.3, 0.3)
    for code, kind in re.findall(r"%ADD(\d+)([A-Za-z_0-9]+)\*%", text):
        size.setdefault(code, (0.3, 0.3))
    flashes, strokes = [], []
    current, x, y, region, inside, mode = None, 0.0, 0.0, [], False, 1
    for cmd in re.findall(r"[^*%\n]+\*", text):
        cmd = cmd[:-1]
        if cmd in ("G01", "G02", "G03", "G1", "G2", "G3"):
            mode = int(cmd[-1])
            continue
        if cmd == "G36":
            inside, region = True, []
            continue
        if cmd == "G37":
            if region:
                xs, ys = [p[0] for p in region], [p[1] for p in region]
                flashes.append(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, max(xs) - min(xs), max(ys) - min(ys)))
            inside = False
            continue
        m = re.fullmatch(r"(?:G54)?D(\d+)", cmd)
        if m and int(m.group(1)) >= 10:
            current = m.group(1)
            continue
        m = re.fullmatch(r"(G0?[123])?(?:X(-?\d+))?(?:Y(-?\d+))?(?:I(-?\d+))?(?:J(-?\d+))?D0?([123])", cmd)
        if not m:
            continue
        if m.group(1):
            mode = int(m.group(1)[-1])
        nx = int(m.group(2)) * scale if m.group(2) is not None else x
        ny = int(m.group(3)) * scale if m.group(3) is not None else y
        op = m.group(6)
        if inside:
            region.append((nx, ny))
        elif op == "3":
            w, h = size.get(current, (0.3, 0.3))
            flashes.append((nx, ny, w, h))
        elif op == "1" and mode == 1:
            strokes.append((x, y, nx, ny))
        elif op == "1":                 # an arc round (x + I, y + J): clockwise for G02, drawn as short chords
            cx, cy = x + int(m.group(4) or 0) * scale, y + int(m.group(5) or 0) * scale
            r, a0, a1 = math.hypot(x - cx, y - cy), math.atan2(y - cy, x - cx), math.atan2(ny - cy, nx - cx)
            if mode == 2 and a1 >= a0:
                a1 -= 2 * math.pi
            if mode == 3 and a1 <= a0:
                a1 += 2 * math.pi
            px, py = x, y
            for i in range(1, 13):
                a = a0 + (a1 - a0) * i / 12
                qx, qy = cx + r * math.cos(a), cy + r * math.sin(a)
                strokes.append((px, py, qx, qy))
                px, py = qx, qy
        x, y = nx, ny
    return flashes, strokes


def drill(path):
    """An Excellon file as [(diameter, x, y)]."""
    tools, hits, tool = {}, [], None
    for line in open(path):
        line = line.strip()
        m = re.fullmatch(r"T(\d+)C([\d.]+)", line)
        if m:
            tools[m.group(1)] = float(m.group(2))
            continue
        m = re.fullmatch(r"T(\d+)", line)
        if m:
            tool = m.group(1)
            continue
        for x, y in re.findall(r"X(-?[\d.]+)Y(-?[\d.]+)", line):
            hits.append((tools.get(tool, 0.0), float(x), float(y)))
    return hits


def turn(x, y, deg):
    """Counter-clockwise on the screen, y running down: as JLCPCB turns its footprint for the component side."""
    a = math.radians(deg)
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def find(suffix):
    names = [n for n in os.listdir(GERBERS) if n.lower().endswith(suffix)]
    if len(names) != 1:
        raise SystemExit("Expected one file ending in %s in %s, found %s" % (suffix, GERBERS, names))
    return os.path.join(GERBERS, names[0])


def main():
    data = json.load(open(os.path.join(FAB, "placement.json")))
    W, H = data["board"]
    faults = []

    # 1. outline and holes
    _, outline = gerber(find(".gm1"))
    xs = [v for s in outline for v in (s[0], s[2])]
    ys = [v for s in outline for v in (s[1], s[3])]
    span = (min(xs), min(ys), max(xs), max(ys))
    if max(abs(a - b) for a, b in zip(span, (0, 0, W, H))) > 1e-4:
        faults.append("outline spans %s, not 0..%g by 0..%g" % (span, W, H))
    pth, npth = drill(find("-pth.drl")), drill(find("-npth.drl"))
    # Inside the outline itself, not only the rectangle round it: since A10 the outline has a lip, and the
    # rectangle is empty beside it. A ray to the east from the hole crosses the outline an odd number of times.
    def in_outline(x, y):
        return sum(1 for x0, y0, x1, y1 in outline
                   if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0)) % 2 == 1
    if in_outline(-1.0, H / 2) or not in_outline(W / 2, H / 2):
        faults.append("the outline is not a closed line round the board")
    outside = [h for h in pth + npth if not (0 < h[1] < W and 0 < h[2] < H and in_outline(h[1], h[2]))]
    if outside:
        faults.append("%d holes outside the board, first %s" % (len(outside), outside[0]))

    # 2. BOM and placement file
    bom = list(csv.DictReader(open(os.path.join(FAB, "host-bom.csv"))))
    cpl = list(csv.DictReader(open(os.path.join(FAB, "host-cpl.csv"))))
    if list(bom[0].keys()) != ["Comment", "Designator", "Footprint", "LCSC Part #"]:
        faults.append("BOM columns are %s" % list(bom[0].keys()))
    if list(cpl[0].keys()) != ["Designator", "Mid X", "Mid Y", "Layer", "Rotation"]:
        faults.append("placement columns are %s" % list(cpl[0].keys()))
    in_bom = [r for line in bom for r in line["Designator"].split(",")]
    code_of = {r: line["LCSC Part #"] for line in bom for r in line["Designator"].split(",")}
    in_cpl = [r["Designator"] for r in cpl]
    if len(set(in_bom)) != len(in_bom) or len(set(in_cpl)) != len(in_cpl):
        faults.append("a designator occurs twice")
    if set(in_bom) != set(in_cpl):
        faults.append("only in BOM %s, only in the placement file %s" % (sorted(set(in_bom) - set(in_cpl)), sorted(set(in_cpl) - set(in_bom))))
    if any(not re.fullmatch(r"C\d+", line["LCSC Part #"]) for line in bom):
        faults.append("a BOM line has no C number")
    if any(r["Layer"] != "Top" for r in cpl):
        faults.append("a part is not on Top")

    # 3. their footprints, placed as the placement file says, on the openings of paste and mask
    paste, _ = gerber(find(".gtp"))
    mask, _ = gerber(find(".gts"))
    openings = paste + mask
    placed, missed, first_pads, wrong_way = [], [], [], []
    board_pads = {part["ref"]: part["ours"] for part in data["parts"]}
    for r in cpl:
        ref, code = r["Designator"], code_of.get(r["Designator"])
        X, Y, rot = float(r["Mid X"].replace("mm", "")), float(r["Mid Y"].replace("mm", "")), float(r["Rotation"])
        # The pad that tells which way round the part is: number 1, or A1 on a USB-C socket. Where the board
        # has it and where JLCPCB's footprint has it once placed must be the same spot.
        ours = board_pads[ref]
        first = "1" if any(q[0] == "1" for q in ours) else "A1" if any(q[0] == "A1" for q in ours) else ours[0][0]
        for p in data["library"][code]["pads"]:
            dx, dy = turn(p["x"], p["y"], rot)
            px, py = X + dx, Y - dy
            if p["n"] == first:
                mine = [q for q in ours if q[0] == first]
                off = min(math.hypot(px - q[1], py - q[2]) for q in mine)
                first_pads.append((px, py, [(q[1], q[2]) for q in mine]))
                if off > 0.5:
                    wrong_way.append("%s: pad %s of JLCPCB's footprint is %.2f mm from pad %s of the board" % (ref, first, off, first))
            w, h = (p["w"], p["h"]) if (rot + p["rot"]) % 180 == 0 else (p["h"], p["w"])
            d = min(math.hypot(px - o[0], py - o[1]) for o in openings)
            # A large pad need not have an opening on its middle: the thermal pad of U11 has its paste in
            # sixteen windows and its mask round nine dots. It lands if an opening lies within it.
            ok = d <= LAND or any(abs(o[0] - px) < w / 2 and abs(o[1] - py) < h / 2 for o in openings)
            placed.append((ref, p["n"], px, py, w, h, ok))
            if not ok:
                missed.append("%s pad %s of %s: %.2f mm from the nearest opening" % (ref, p["n"], code, d))
    if missed:
        faults.append("%d pads of JLCPCB's footprints do not land on an opening:\n    %s" % (len(missed), "\n    ".join(missed[:40])))
    if wrong_way:
        faults.append("%d parts are the wrong way round or out of place:\n    %s" % (len(wrong_way), "\n    ".join(wrong_way[:40])))
    if len(first_pads) != len(cpl):
        faults.append("%d of %d parts have no first pad in JLCPCB's footprint" % (len(cpl) - len(first_pads), len(cpl)))

    # 5. vias are covered: no opening of either mask on a via. The vias are the smallest plated holes.
    via = min(h[0] for h in pth)
    back, _ = gerber(find(".gbs"))
    open_vias = [h for h in pth if h[0] == via and any(abs(h[1] - o[0]) < 0.02 and abs(h[2] - o[1]) < 0.02 for o in mask + back)]
    if open_vias:
        faults.append("%d vias have a mask opening, first at (%.2f, %.2f)" % (len(open_vias), open_vias[0][1], open_vias[0][2]))

    # 6. tooling holes: 1.152 mm with the mask pulled back 0.148 mm, or JLCPCB drills its own
    tooling = [h for h in npth if abs(h[0] - 1.152) < 1e-6]
    for d, x, y in tooling:
        for side, flashes in (("component side", mask), ("display side", back)):
            got = [w for fx, fy, w, hh in flashes if abs(fx - x) < 0.02 and abs(fy - y) < 0.02]
            if not got or abs(max(got) - 1.448) > 0.005:
                faults.append("tooling hole at (%.2f, %.2f): mask opening on the %s is %s mm, not 1.448"
                              % (x, y, side, max(got) if got else "missing"))

    # 7. nothing in the folder that JLCPCB did not ask for
    names = sorted(os.listdir(GERBERS))
    odd = [n for n in names if not re.search(r"\.(gtl|gbl|g\d+|gto|gbo|gts|gbs|gtp|gbp|gm1|drl)$", n)]
    if odd or len(names) != 13:
        faults.append("the Gerber folder should hold 13 files, eleven layers and two drill files; it has %d, unexpected: %s" % (len(names), odd))

    # --- the picture
    zoom = None
    if "--zoom" in sys.argv:
        i = sys.argv.index("--zoom")
        zoom = tuple(map(float, sys.argv[i + 1:i + 5]))
        out = sys.argv[i + 5]
    else:
        out = os.path.join(FAB, "placement-check.png")
    box = zoom or (-1.5, -1.5, W + 1.5, H + 3.0)
    span_x, span_y = box[2] - box[0], box[3] - box[1]
    k = 26.0 / max(span_x, span_y)
    fig, ax = plt.subplots(figsize=(span_x * k, span_y * k + 0.8))
    small = bool(zoom) and max(span_x, span_y) < 30
    for x0, y0, x1, y1 in outline:
        ax.plot([x0, x1], [y0, y1], color="black", lw=1.4, zorder=1)
    for x, y, w, h in mask:
        ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, fc="#c9cdd2", ec="none", zorder=2))
    for d, x, y in pth + npth:
        ax.add_patch(plt.Circle((x, y), d / 2, fc="white", ec="#888888", lw=0.3, zorder=3))
    for ref, n, x, y, w, h, ok in placed:
        ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, fc="none", ec="#1b8a3a" if ok else "#d00000",
                               lw=1.0 if small else 0.5, zorder=5))
    for r in cpl:     # the body of their footprint, where it was read: which way a part with a body to one side points
        body = data["library"][code_of[r["Designator"]]].get("body")
        if body:
            X, Y, rot = float(r["Mid X"].replace("mm", "")), float(r["Mid Y"].replace("mm", "")), float(r["Rotation"])
            corners = [turn(bx, by, rot) for bx, by in ((body[0], body[1]), (body[2], body[1]), (body[2], body[3]), (body[0], body[3]))]
            xs, ys = [X + c[0] for c in corners], [Y - c[1] for c in corners]
            ax.plot(xs + xs[:1], ys + ys[:1], color="#1b8a3a", lw=1.0, ls="--", zorder=5)
    for x, y, mine in first_pads:
        for qx, qy in mine:
            ax.plot(qx, qy, "o", color="#1565c0", ms=4.5 if small else 2.2, zorder=6)
        ax.plot(x, y, "o", mfc="none", mec="#ef6c00", mew=1.6 if small else 0.9, ms=9 if small else 4.5, zorder=7)
    for r in cpl:
        X, Y = float(r["Mid X"].replace("mm", "")), float(r["Mid Y"].replace("mm", ""))
        if box[0] <= X <= box[2] and box[1] <= Y <= box[3]:
            ax.text(X, Y, "%s\n%d°" % (r["Designator"], float(r["Rotation"])), fontsize=8.5 if small else 4.6, ha="center", va="center",
                    color="#7b1fa2", zorder=8, linespacing=0.9)
    ax.set_xlim(box[0], box[2])
    ax.set_ylim(box[1], box[3])
    ax.set_aspect("equal")
    ax.set_xlabel("mm，原點在板框外接矩形的西南角（從零件面看的左下角），和 Gerber、鑽孔檔、座標檔相同")
    bad = sum(1 for p in placed if not p[6])
    ax.set_title("主機 PoC %s：座標檔疊回 Gerber。灰：零件面的防焊開窗；綠框：JLCPCB 封裝的焊墊照座標檔擺上去（紅框＝沒落在開窗上，%d 個）\n"
                 "藍點：板上的第 1 腳；橘圈：JLCPCB 封裝的第 1 腳，兩者要重合。紫字：零件編號和座標檔的角度。共 %d 顆、%d 個焊墊"
                 % (data["revision"], bad, len(cpl), len(placed)), fontsize=13 if not small else 11)
    fig.savefig(out, dpi=140, facecolor="white", bbox_inches="tight")
    print("wrote", out)

    print("outline %s; %d plated and %d unplated drill hits, all inside" % (span, len(pth), len(npth)))
    print("BOM %d lines, %d parts; placement file %d parts" % (len(bom), len(in_bom), len(cpl)))
    print("%d pads of JLCPCB's footprints placed, %d not on an opening; %d parts the wrong way round" % (len(placed), bad, len(wrong_way)))
    print("%d vias of %.2f mm, %d with a mask opening" % (sum(1 for h in pth if h[0] == via), via, len(open_vias)))
    print("%d tooling holes; %d files in the Gerber folder" % (len(tooling), len(names)))
    if faults:
        print("FAULTS:\n  " + "\n  ".join(faults))
        raise SystemExit(1)
    print("Result: OK")


if __name__ == "__main__":
    main()
