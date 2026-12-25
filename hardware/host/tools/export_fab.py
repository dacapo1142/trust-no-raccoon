#!/usr/bin/env python3
"""The manufacturing files of the host board for JLCPCB, all from one run (KiCad's Python).

    $KPY tools/export_fab.py [--boards 5]

Writes into fab/:
    gerbers/, host-gerbers.zip   the eleven layers, the two drill files and their maps
    host-bom.csv                 Comment, Designator, Footprint, LCSC Part #
    host-cpl.csv                 Designator, Mid X, Mid Y, Layer, Rotation
    placement.json               what check_fab.py lays over the Gerbers and draws
    README.md                    what was written, from which board, and what to choose when ordering

Run tools/check_fab.py afterwards: it reads only the files written here and checks them against each other.

One origin for everything: the south-west corner of the rectangle round the outline, x to the east, y to the
north, so that every coordinate of every file lies in 0..W by 0..(SOUTH - NORTH). Since A10 the outline has a
lip under J6 that reaches placement.POGO_LIP past the south edge, so the origin lies that far south of the
board's own south-west corner. The board file keeps its own auxiliary origin (the
north-west corner, which the layout tools count from); the files are plotted from a copy that has the
auxiliary origin moved, and nothing else changed.

Where a part goes and how it is turned is not taken from the KiCad footprint. JLCPCB places its own
footprint of the part, turned by the angle of the placement file, with that footprint's origin on the
coordinates of the file. So for every part the pads of JLCPCB's footprint (tools/jlc_library.json, read by
fetch_jlc.py) are laid over the pads of the board, pad number on pad number, and the turn and the place
that make them fit are what is written. A part whose pads do not fit stops the run.
"""
import csv
import datetime
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "common"))
import jlc_parts  # noqa: E402
import kicad_cli  # noqa: E402
import placement as pl  # noqa: E402

NAME = "host"
PCB = os.path.join(ROOT, NAME + ".kicad_pcb")
FAB = os.path.join(ROOT, "fab")
PLAN = json.load(open(os.path.join(HERE, "blocks.json")))
LIBRARY = os.path.join(HERE, "jlc_library.json")
CLI = kicad_cli.quiet()
LAYERS = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
FIT = 0.35        # mm: how far a pad of JLCPCB's footprint may lie from the pad of the same number on the board
STRAY = 0.60      # mm: the same for pads that are matched by place because their numbers say nothing
# Pads of JLCPCB's footprints that have no pad on the board, by C number, each with the reason. Anything
# else that does not land on a pad stops the run.
# Pins where JLCPCB's name for a pin and the net on the board look contradictory and are not: the full line
# that pin_table() reports, each with the reason beside it.
PIN_NAMES_EXPLAINED = ()
NO_PAD_HERE = {}
# Pads of the board that JLCPCB's footprint does not have, likewise.
NOT_IN_THEIRS = {}


def run(*args):
    r = subprocess.run([CLI] + list(args), capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("kicad-cli %s failed:\n%s%s" % (" ".join(args[:3]), r.stdout, r.stderr))
    return r.stdout


def mm(v):
    return pcbnew.ToMM(v)


def turn(x, y, deg):
    """Turn a point counter-clockwise as seen on the screen, where y runs down."""
    a = math.radians(deg)
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def classify(board):
    """Sort the footprints of the board: placed by JLCPCB, by hand, not fitted, no part. Every one is in one group."""
    placed, by_hand, dnp, no_part, wrong = [], [], [], [], []
    for f in board.GetFootprints():
        ref, value, fp = f.GetReference(), f.GetValue(), f.GetFPID().GetUniStringLibItemName()
        prefix = re.match(r"[A-Z]+", ref).group(0)
        if prefix in jlc_parts.NOT_A_PART:
            no_part.append(ref)
        elif ref in jlc_parts.BY_HAND:
            by_hand.append(ref)
        elif f.IsDNP():
            dnp.append(ref)
        else:
            part = jlc_parts.part(value, fp)
            if not part:
                wrong.append("%s: no JLCPCB part for %r on %s in jlc_parts.py" % (ref, value, fp))
                continue
            if f.GetLayer() != pcbnew.F_Cu:
                wrong.append("%s is on the display side; only the component side is assembled" % ref)
            note = " ".join(fl.GetText() for fl in f.GetFields() if fl.GetName() == "Note")
            named = re.findall(r"JLCPCB (C\d+)", note)
            if named and named[0] != part[0]:
                wrong.append("%s: the schematic's note says %s, jlc_parts.py says %s" % (ref, named[0], part[0]))
            placed.append((ref, f, part))
    for ref in jlc_parts.BY_HAND:
        if ref not in by_hand:
            wrong.append("%s is in BY_HAND and not on the board" % ref)
    if wrong:
        raise SystemExit("\n".join(wrong))
    return placed, sorted(by_hand, key=order), sorted(dnp, key=order), no_part


def order(ref):
    m = re.match(r"([A-Z]+)(\d+)", ref)
    return m.group(1), int(m.group(2))


def fit(ref, f, code, theirs):
    """Lay JLCPCB's footprint over the footprint on the board. Returns (angle, x, y, worst, how) with x, y
    the place of their footprint's origin in board coordinates (mm, KiCad's, y down)."""
    ours = [(p.GetNumber(), mm(p.GetPosition().x), mm(p.GetPosition().y)) for p in f.Pads()
            if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH and p.GetNumber() != ""]
    their = [(p["n"], p["x"], p["y"]) for p in theirs["pads"] if p["n"] != ""]
    count = lambda pads: {n: sum(1 for q in pads if q[0] == n) for n in {q[0] for q in pads}}
    co, ct = count(ours), count(their)
    names = sorted(n for n in co if co[n] == 1 and ct.get(n) == 1)
    if len(names) < 2:
        raise SystemExit("%s (%s): fewer than two pad numbers are in both footprints once: ours %s, theirs %s"
                         % (ref, code, sorted(co), sorted(ct)))
    o = {n: (x, y) for n, x, y in ours if n in names}
    t = {n: (x, y) for n, x, y in their if n in names}
    # Their land pattern need not be ours: pads of the same part may be longer or stand further out. So the
    # two are laid middle on middle (of the box round the pads that have a number in common), and they fit
    # when every pad of theirs is nearer to our pad of the same number than to any other pad of ours, and
    # no further from it than FIT.
    def middle(pts):
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    best = None
    for angle in (0, 90, 180, 270):
        moved = {n: turn(*t[n], angle) for n in names}
        (ax, ay), (bx, by) = middle(list(o.values())), middle(list(moved.values()))
        px, py = ax - bx, ay - by
        worst = max(math.hypot(moved[n][0] + px - o[n][0], moved[n][1] + py - o[n][1]) for n in names)
        if best is None or worst < best[3]:
            best = (angle, px, py, worst)
    angle, px, py, worst = best
    # Middle on middle again, now with every pad of theirs that has a pad of ours under it: pads whose
    # number occurs twice (the tab of a SOT-223, the shell of a socket) were left out above, and a part
    # must sit in the middle of the whole land pattern, not of the pads that happen to have a number alone.
    pairs = []
    for n, x, y in their:
        x, y = turn(x, y, angle)
        near = min(ours, key=lambda q: math.hypot(q[1] - x - px, q[2] - y - py))
        if math.hypot(near[1] - x - px, near[2] - y - py) < 1.0:
            pairs.append(((near[1], near[2]), (x, y)))
    (ax, ay), (bx, by) = middle([a for a, _ in pairs]), middle([b for _, b in pairs])
    px, py = ax - bx, ay - by
    worst = max(math.hypot(turn(*t[n], angle)[0] + px - o[n][0], turn(*t[n], angle)[1] + py - o[n][1]) for n in names)
    swapped = []
    for n in names:
        x, y = turn(*t[n], angle)
        x, y = x + px, y + py
        nearest = min(ours, key=lambda q: math.hypot(q[1] - x, q[2] - y))
        # Two of ours may share a place (the outer contacts of a 16-contact USB-C socket are one pad with two
        # numbers here and two narrow pads in theirs): then either number is the nearest.
        if math.hypot(o[n][0] - x, o[n][1] - y) > math.hypot(nearest[1] - x, nearest[2] - y) + 0.16:
            swapped.append("their %s lies on our %s" % (n, nearest[0]))
    if worst > FIT or swapped:
        raise SystemExit("%s (%s, %s): JLCPCB's footprint does not fit the board's, pad number on pad number: "
                         "%.2f mm off at best (turned %d)%s. Pads of both, from the footprint origins:\n  ours   %s\n  theirs %s"
                         % (ref, code, theirs["title"], worst, angle, "; " + ", ".join(swapped[:6]) if swapped else "",
                            [(n, round(x - mm(f.GetPosition().x), 2), round(y - mm(f.GetPosition().y), 2)) for n, x, y in ours],
                            their))
    # The pads whose numbers occur more than once (shells, thermal pads in pieces) or in one footprint
    # only: each of theirs must lie on one of ours and the other way round, by place.
    placed_theirs = [(n,) + tuple(a + b for a, b in zip(turn(x, y, angle), (px, py))) for n, x, y in their]
    stray_theirs = [n for n, x, y in placed_theirs
                    if min(math.hypot(x - ox, y - oy) for _, ox, oy in ours) > STRAY]
    stray_ours = [n for n, ox, oy in ours
                  if min(math.hypot(x - ox, y - oy) for _, x, y in placed_theirs) > STRAY]
    allowed_t, allowed_o = NO_PAD_HERE.get(code, {}), NOT_IN_THEIRS.get(code, {})
    bad_t = [n for n in stray_theirs if n not in allowed_t]
    bad_o = [n for n in stray_ours if n not in allowed_o]
    return angle, px, py, worst, len(names), bad_t, bad_o, placed_theirs


def agrees(value, footprint, rec):
    """Does the part of JLCPCB's library fit what the board calls the position? Compares the value on the
    board with JLCPCB's own description of the part, not with the table in jlc_parts.py: a C number typed
    into the wrong line of that table stops here. Returns what is wrong, or None."""
    text = (rec.get("describe") or "").replace("μ", "u").replace("µ", "u")
    size = re.match(r"[CR]_(\d{4})_", footprint)
    if size:
        if size.group(1) not in (rec.get("package") or ""):
            return "the board has %s, JLCPCB's part is %s" % (size.group(1), rec.get("package"))
        want = re.match(r"(\d+\.?\d*)([pnukM]?)", value)
        number = float(want.group(1))
        if footprint.startswith("C_"):
            mine = number * {"p": 1e-12, "n": 1e-9, "u": 1e-6}[want.group(2)]
            got = re.search(r"(\d+\.?\d*)\s*(pF|nF|uF)", text)
            theirs = float(got.group(1)) * {"pF": 1e-12, "nF": 1e-9, "uF": 1e-6}[got.group(2)] if got else None
            volts = re.search(r"(\d+)V", value)
            rated = re.search(r"(?<![\d.])(\d+\.?\d*)V(?![a-zA-Z])", text)
            if volts and (not rated or float(rated.group(1)) < float(volts.group(1))):
                return "the board asks for %s V, JLCPCB's part is rated %s" % (volts.group(1), rated.group(0) if rated else "?")
            if "C0G" in value and not re.search(r"C0G|NP0", text):
                return "the board asks for C0G, JLCPCB's part is not"
        else:
            mine = number * {"": 1.0, "k": 1e3, "M": 1e6}[want.group(2)]
            got = re.search(r"(\d+\.?\d*)\s*(mΩ|kΩ|MΩ|Ω)", text)
            theirs = float(got.group(1)) * {"mΩ": 1e-3, "Ω": 1.0, "kΩ": 1e3, "MΩ": 1e6}[got.group(2)] if got else None
            tolerance = re.search(r"(\d+\.?\d*)%", value)
            limit = float(tolerance.group(1)) if tolerance else 1.0
            got_tol = re.search(r"±(\d+\.?\d*)%", text)
            if mine and (not got_tol or float(got_tol.group(1)) > limit):
                return "the board asks for %g %%, JLCPCB's part is %s" % (limit, got_tol.group(0) if got_tol else "?")
        if theirs is None or abs(theirs - mine) > 1e-6 * max(mine, 1e-15):
            return "the board's value is %g, JLCPCB's part is %s" % (mine, got.group(0) if got else "not said")
        return None
    if rec["model"] not in value:      # everything else carries its part number as its value
        return "JLCPCB's part is %s" % rec["model"]
    return None


GROUND = ("GND", "VSS", "AGND", "DGND", "PGND", "V-", "VEE", "GROUND")
SUPPLY = ("VCC", "VDD", "VIN", "IN", "V+", "VS", "VBUS", "IOVDD", "DVDD", "AVDD", "VDDA")


def pin_table(placed, library):
    """For every part with three pads or more: pad number, the net on the board, the name JLCPCB's own symbol
    gives that pin. Two libraries drawn by different people; where they agree, the pin numbers are right.
    Returns the table as Markdown and the pads where a ground or supply name contradicts the net."""
    out, wrong = [], []
    for ref, f, part in sorted(placed, key=lambda r: order(r[0])):
        pins = library[part[0]]["footprint"].get("pins") or {}
        pads = {}
        for p in f.Pads():
            if p.GetNumber() != "":
                pads.setdefault(p.GetNumber(), p.GetNetname())
        if len(pads) < 3:
            continue
        out.append("\n### %s，%s（%s）\n\n| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |\n|---|---|---|" % (ref, part[2], part[0]))
        key = lambda n: (0, int(n), "") if n.isdigit() else (1, 0, n)
        for n in sorted(pads, key=key):
            theirs = pins.get(n, "")
            net = pads[n] if not pads[n].startswith("unconnected-") else "（不接）"
            out.append("| %s | %s | %s |" % (n, net or "（不接）", theirs or "（沒有這個編號）"))
            name = theirs.upper().strip()
            if name in GROUND and pads[n] != "GND":
                wrong.append("%s pad %s: JLCPCB calls it %s, the board has it on %s" % (ref, n, theirs, pads[n] or "nothing"))
            if name in SUPPLY and pads[n] == "GND":
                wrong.append("%s pad %s: JLCPCB calls it %s, the board has it on GND" % (ref, n, theirs))
    return "\n".join(out), wrong


def gerber_points(path):
    """Every coordinate of a Gerber or Excellon file, in mm."""
    text = open(path).read()
    if "%FSLAX" in text:
        digits = int(re.search(r"%FSLAX\d(\d)Y\d\d\*%", text).group(1))
        scale = 10.0 ** -digits
        return [(int(x) * scale, int(y) * scale) for x, y in re.findall(r"X(-?\d+)Y(-?\d+)", text)]
    return [(float(x), float(y)) for x, y in re.findall(r"X(-?\d+\.?\d*)Y(-?\d+\.?\d*)", text)]


def in_polygon(poly, x, y):
    """Whether (x, y) lies inside the polygon [(x, y)], by counting the edges a ray to the east crosses."""
    hit = False
    for i, (x0, y0) in enumerate(poly):
        x1, y1 = poly[(i + 1) % len(poly)]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            hit = not hit
    return hit


def main():
    boards = int(sys.argv[sys.argv.index("--boards") + 1]) if "--boards" in sys.argv else 5
    # A deliberate fault, to see the check on the origin stop the run (see LAYOUT.md): the placement file
    # is counted from an origin this far east of the one the Gerbers have.
    fault = float(sys.argv[sys.argv.index("--test-wrong-origin") + 1]) if "--test-wrong-origin" in sys.argv else 0.0
    W, N, S = pl.W, pl.NORTH, pl.SOUTH   # S: the south end of the outline, the lip under J6 included
    board = pcbnew.LoadBoard(PCB)

    # --- the board is the one the layout tools made, and it is clean
    ox, oy = PLAN["origin"]
    aux = board.GetDesignSettings().GetAuxOrigin()
    if abs(mm(aux.x) - ox) > 1e-6 or abs(mm(aux.y) - oy) > 1e-6:
        raise SystemExit("The board's auxiliary origin is (%s, %s), the layout tools' is (%s, %s)" % (mm(aux.x), mm(aux.y), ox, oy))
    x0 = y0 = 1e9
    x1 = y1 = -1e9
    for d in board.GetDrawings():
        if d.GetLayer() == pcbnew.Edge_Cuts:
            for p in (d.GetStart(), d.GetEnd()):
                x0, x1, y0, y1 = min(x0, mm(p.x)), max(x1, mm(p.x)), min(y0, mm(p.y)), max(y1, mm(p.y))
    want = (ox, oy + N, ox + W, oy + S)
    if max(abs(a - b) for a, b in zip((x0, y0, x1, y1), want)) > 1e-6:
        raise SystemExit("The outline on the board runs %s, placement.py says %s" % ((x0, y0, x1, y1), want))
    fx, fy = ox, oy + S     # the origin of every file: the south-west corner of the rectangle round the outline

    with tempfile.TemporaryDirectory() as tmp:
        report = os.path.join(tmp, "drc.json")
        run("pcb", "drc", "--schematic-parity", "--severity-all", "--format", "json", "-o", report, PCB)
        drc = json.load(open(report))
        found = {k: len(drc.get(k, [])) for k in ("violations", "unconnected_items", "schematic_parity")}
        if any(found.values()):
            raise SystemExit("The board is not clean, nothing written: %s" % found)

        placed, by_hand, dnp, no_part = classify(board)
        lib = json.load(open(LIBRARY))
        library = lib["parts"]
        for code, renumber in jlc_parts.THEIR_PAD_IS_OURS.items():   # see jlc_parts.py
            for pad in library[code]["footprint"]["pads"]:
                pad["n"] = renumber.get(pad["n"], pad["n"])

        # --- the copy the files are plotted from: the same board with the auxiliary origin in the south-west corner
        text = open(PCB).read()
        old = "(aux_axis_origin %s %s)" % (("%g" % ox), ("%g" % oy))
        if text.count(old) != 1:
            raise SystemExit("Did not find %s once in the board file" % old)
        copy = os.path.join(tmp, NAME + ".kicad_pcb")
        with open(copy, "w") as f:
            f.write(text.replace(old, "(aux_axis_origin %g %g)" % (fx, fy)))
        for ext in (".kicad_pro", ".kicad_dru"):
            if os.path.exists(os.path.join(ROOT, NAME + ext)):
                shutil.copy(os.path.join(ROOT, NAME + ext), os.path.join(tmp, NAME + ext))

        os.makedirs(FAB, exist_ok=True)
        gdir = os.path.join(FAB, "gerbers")
        shutil.rmtree(gdir, ignore_errors=True)
        os.makedirs(gdir)
        run("pcb", "export", "gerbers", "--layers", LAYERS, "--subtract-soldermask", "--use-drill-file-origin", "-o", gdir + "/", copy)
        run("pcb", "export", "drill", "--format", "excellon", "--drill-origin", "plot", "--excellon-units", "mm",
            "--excellon-zeros-format", "decimal", "--excellon-oval-format", "alternate", "--excellon-separate-th",
            "-o", gdir + "/", copy)
        # JLCPCB's guide asks for the Gerbers and the two drill files in the archive and nothing else: a file
        # with a name it does not know may have to be given a layer by hand. The drill maps are for people
        # and go into a folder of their own; the job file KiCad writes beside the Gerbers is removed.
        mdir = os.path.join(FAB, "drill-maps")
        shutil.rmtree(mdir, ignore_errors=True)
        os.makedirs(mdir)
        with tempfile.TemporaryDirectory() as scratch:
            run("pcb", "export", "drill", "--format", "excellon", "--drill-origin", "plot", "--excellon-units", "mm",
                "--excellon-separate-th", "--generate-map", "--map-format", "pdf", "-o", scratch + "/", copy)
            for name in os.listdir(scratch):
                if name.endswith(".pdf"):
                    shutil.copy(os.path.join(scratch, name), os.path.join(mdir, name))
        for name in os.listdir(gdir):
            if name.endswith(".gbrjob"):
                os.remove(os.path.join(gdir, name))
        pos = os.path.join(tmp, "pos.csv")
        run("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "front", "--use-drill-file-origin", "-o", pos, copy)
        kicad_pos = {r["Ref"]: (float(r["PosX"]), float(r["PosY"]), float(r["Rot"])) for r in csv.DictReader(open(pos))}

    # --- the files really have the origin in the corner: the outline spans 0..W by 0..S, no hole lies outside
    files = sorted(os.listdir(gdir))
    edge = [f for f in files if f.endswith(".gm1")]
    drills = [f for f in files if f.endswith(".drl")]
    if len(edge) != 1 or len(drills) != 2 or len(files) != 13 \
            or len([f for f in files if re.search(r"\.g(tl|bl|\d+|to|bo|ts|bs|tp|bp)$", f)]) != 10:
        raise SystemExit("Not the thirteen files expected in %s: %s" % (gdir, files))
    pts = gerber_points(os.path.join(gdir, edge[0]))
    span = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
    if max(abs(a - b) for a, b in zip(span, (0, 0, W, S - N))) > 1e-4:
        raise SystemExit("The outline in %s spans %s, not 0..%g by 0..%g" % (edge[0], span, W, S - N))
    holes = 0
    edge_poly = [(px, S - py) for px, py, _ in pl.OUTLINE]   # the outline's corners, counted from the files' origin
    assert not in_polygon(edge_poly, 1.0, pl.POGO_LIP / 2) and in_polygon(edge_poly, pl.POGO_X, pl.POGO_LIP / 2)
    for name in drills:
        for x, y in gerber_points(os.path.join(gdir, name)):
            holes += 1
            # inside the rectangle is not enough since A10: beside the lip under J6 the rectangle is empty
            if not (0 < x < W and 0 < y < S - N and in_polygon(edge_poly, x, y)):
                raise SystemExit("%s has a hole at (%g, %g), outside the board" % (name, x, y))

    # --- parts: the library has what the table says, and enough of it
    wrong, lines = [], {}
    for ref, f, part in placed:
        lines.setdefault(part[0], []).append(ref)
    for code, refs in lines.items():
        rec = library.get(code)
        want = next(p for p in jlc_parts.PARTS.values() if p[0] == code)
        if not rec:
            wrong.append("%s is not in jlc_library.json: run tools/fetch_jlc.py" % code)
            continue
        if rec["brand"] != want[1] or rec["model"] != want[2]:
            wrong.append("%s: the library has %s %s, the table %s %s" % (code, rec["brand"], rec["model"], want[1], want[2]))
        for ref, f, part in placed:
            if part[0] == code:
                said = agrees(f.GetValue(), f.GetFPID().GetUniStringLibItemName(), rec)
                if said:
                    wrong.append("%s (%r) and %s: %s" % (ref, f.GetValue(), code, said))
        need = max(len(refs) * boards + rec["loss"], rec["least"])
        if rec["stock"] < need:
            wrong.append("%s %s: %d in stock, %d needed for %d boards" % (code, want[2], rec["stock"], need, boards))
    considered = set(jlc_parts.PAD_1_IS) | set(jlc_parts.THEIR_PAD_IS_OURS) | set(jlc_parts.NO_DIRECTION)
    for ref, f, part in placed:
        fp = f.GetFPID().GetUniStringLibItemName()
        if len({p.GetNumber() for p in f.Pads() if p.GetNumber() != ""}) == 2 and not fp.startswith(("C_", "R_")) \
                and part[0] not in considered:
            wrong.append("%s (%s, %s) has two pads and is in none of PAD_1_IS, THEIR_PAD_IS_OURS, NO_DIRECTION in jlc_parts.py: "
                         "which way round must it go?" % (ref, f.GetValue(), part[0]))
    for code, names in jlc_parts.PAD_1_IS.items():
        if code in lines:
            got = (library[code]["footprint"].get("pins") or {}).get("1", "")
            if got.upper() not in names:
                wrong.append("%s: pin 1 of JLCPCB's symbol is %r, pad 1 on the board is %s" % (code, got, names[0]))
    if wrong:
        raise SystemExit("\n".join(wrong))

    # --- where each part goes
    rows, check, turned, shifted = [], [], [], []
    for ref, f, part in sorted(placed, key=lambda r: order(r[0])):
        code = part[0]
        angle, px, py, worst, n, bad_t, bad_o, theirs = fit(ref, f, code, library[code]["footprint"])
        # A part whose body lies to one side of its pads (the pogo connector): the body of their footprint
        # must lie where the board's footprint has the body, or the part points the wrong way though its
        # pads fit. Only footprints read with their body outline can be checked.
        body = library[code]["footprint"].get("body")
        if body:
            bx, by = turn((body[0] + body[2]) / 2, (body[1] + body[3]) / 2, angle)
            box = None
            for g in f.GraphicalItems():
                if g.GetClass() == "PCB_SHAPE" and g.GetLayer() == pcbnew.F_Fab:
                    r = g.GetBoundingBox()
                    q = (mm(r.GetLeft()), mm(r.GetTop()), mm(r.GetRight()), mm(r.GetBottom()))
                    box = q if box is None else (min(box[0], q[0]), min(box[1], q[1]), max(box[2], q[2]), max(box[3], q[3]))
            if box:
                off = math.hypot(bx + px - (box[0] + box[2]) / 2, by + py - (box[1] + box[3]) / 2)
                if off > 1.5:
                    wrong.append("%s (%s): the body of JLCPCB's footprint lies %.1f mm from the body of the board's footprint: "
                                 "the part points the wrong way" % (ref, code, off))
        if bad_t or bad_o:
            wrong.append("%s (%s, %s): pads of theirs without a pad here: %s; pads here that theirs lacks: %s"
                         % (ref, code, library[code]["footprint"]["title"], bad_t or "none", bad_o or "none"))
        kx, ky, krot = mm(f.GetPosition().x), mm(f.GetPosition().y), f.GetOrientationDegrees() % 360
        # KiCad's own placement export, from the copy with the new origin, must say the same as the board
        # read here and counted from the same corner. This is the check that the two origins are one.
        ex, ey, erot = kicad_pos[ref]
        mine = (kx - fx + fault, fy - ky)
        if abs(ex - mine[0]) > 1e-3 or abs(ey - mine[1]) > 1e-3:
            raise SystemExit("%s: KiCad's placement export has it at (%.3f, %.3f) from the Gerbers' origin, this program at "
                             "(%.3f, %.3f): the placement file would be %.3f, %.3f mm off the copper. Nothing written."
                             % (ref, ex, ey, mine[0], mine[1], mine[0] - ex, mine[1] - ey))
        x, y = px - fx + fault, fy - py
        rows.append([ref, "%.4fmm" % x, "%.4fmm" % y, "Top", "%d" % angle])
        d = (angle - krot) % 360
        if d > 1e-6 and 360 - d > 1e-6:
            turned.append((ref, part[2], krot, angle))
        if math.hypot(px - kx, py - ky) > 0.02:
            shifted.append((ref, part[2], round(px - kx, 3), round(ky - py, 3)))
        check.append({"ref": ref, "code": code, "x": round(x, 4), "y": round(y, 4), "rot": angle, "fit": round(worst, 3),
                      "numbers": n, "kicad_rot": krot,
                      "ours": [[p.GetNumber(), round(mm(p.GetPosition().x) - fx, 4), round(fy - mm(p.GetPosition().y), 4)]
                               for p in f.Pads() if p.GetNumber() != ""],
                      "theirs": [[n_, round(tx - fx, 4), round(fy - ty, 4)] for n_, tx, ty in theirs]})
    table, contradictions = pin_table(placed, library)
    wrong += [c for c in contradictions if c not in PIN_NAMES_EXPLAINED]
    if wrong:
        raise SystemExit("\n".join(wrong))

    # --- BOM, placement file: the same parts in both, and they are the parts of the board
    bom = []
    for code, refs in sorted(lines.items(), key=lambda kv: order(sorted(kv[1], key=order)[0])):
        want = next(p for p in jlc_parts.PARTS.values() if p[0] == code)
        bom.append(["%s %s" % (want[2], want[3]), ",".join(sorted(refs, key=order)), library[code]["package"], code])
    in_bom = {r for line in bom for r in line[1].split(",")}
    in_cpl = {r[0] for r in rows}
    on_board = {f.GetReference() for f in board.GetFootprints()}
    should = on_board - set(by_hand) - set(dnp) - set(no_part)
    if not (in_bom == in_cpl == should) or len(in_bom) != sum(len(line[1].split(",")) for line in bom):
        raise SystemExit("BOM, placement file and board do not name the same parts: only in BOM %s, only in the placement file %s, "
                         "missing %s" % (sorted(in_bom - in_cpl), sorted(in_cpl - in_bom), sorted(should - in_bom)))
    if (in_bom | in_cpl) & (set(by_hand) | set(dnp) | set(no_part)):
        raise SystemExit("A part that is not placed got into the files")

    with open(os.path.join(FAB, NAME + "-bom.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        w.writerows(bom)
    with open(os.path.join(FAB, NAME + "-cpl.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        w.writerows(rows)
    zpath = os.path.join(FAB, NAME + "-gerbers")
    if os.path.exists(zpath + ".zip"):
        os.remove(zpath + ".zip")
    shutil.make_archive(zpath, "zip", gdir)
    tb = board.GetTitleBlock()
    with open(os.path.join(FAB, "placement.json"), "w") as f:
        json.dump({"board": [W, S - N], "revision": pl.REVISION, "parts": check,
                   "library": {c: library[c]["footprint"] for c in lines}}, f)

    with open(os.path.join(FAB, "pins.md"), "w") as f:
        f.write("# 腳位對照：板上的網路和 JLCPCB 符號的腳名\n\n`tools/export_fab.py` 產生的。三個焊墊以上的零件每顆一張表："
                "焊墊編號、板上接的網路、JLCPCB 料庫裡這顆料的符號給那支腳的名字。\n兩邊的庫是不同的人畫的，"
                "名字和網路對得起來，表示腳位編號沒有錯位。名字是 GND 類而網路不是地、或名字是電源類而網路是地，"
                "程式會直接停下來。\n" + table + "\n")

    basic = sorted(c for c in lines if library[c]["library"] == "base")
    extended = sorted(c for c in lines if library[c]["library"] != "base")
    standard_only = sorted(c for c in lines if library[c]["product_type"] not in (0, None))
    cost = sum(len(refs) * (library[c]["prices"][0][1] or 0) for c, refs in lines.items())
    with open(os.path.join(FAB, "README.md"), "w") as f:
        f.write(README.format(
            date=datetime.date.today().isoformat(), rev=pl.REVISION, w=W, h=S - N, pogo=pl.POGO_OUT, over=pl.POGO_OUT - pl.POGO_LIP, lip=pl.POGO_LIP, lipw=pl.POGO_LIP_X[1] - pl.POGO_LIP_X[0], hb=pl.H - N, usb=pl.USB_SHELL_OUT, files="\n".join("- `gerbers/%s`" % n for n in files),
            lines=len(bom), parts=len(rows), basic=len(basic), extended=len(extended), holes=holes,
            standard=", ".join(standard_only) or "沒有", cost=cost, read=lib["read"], boards=boards,
            hand="\n".join("  - %s：%s" % (r, HAND_ZH.get(r, jlc_parts.BY_HAND[r])) for r in by_hand),
            dnp="、".join(dnp) or "沒有",
            turned="\n".join("| %s | %s | %g | %d |" % t for t in turned) or "| 沒有 | | | |",
            shifted="\n".join("| %s | %s | %+.3f | %+.3f |" % s for s in shifted) or "| 沒有 | | | |"))

    print("Board %s, %g x %g mm: DRC %s" % (tb.GetRevision(), W, S - N, found))
    print("Gerbers and drill files: %d files, outline 0..%g by 0..%g, %d drill hits inside the board" % (len(files), W, S - N, holes))
    print("BOM %d lines, %d parts placed; by hand %s; not fitted %s" % (len(bom), len(rows), by_hand, dnp))
    print("Library read %s: %d basic and %d extended part types; standard assembly only: %s; parts per board %.2f USD"
          % (lib["read"], len(basic), len(extended), standard_only or "none", cost))
    print("Turned against KiCad's angle: %d parts. Placed off KiCad's footprint origin: %d parts." % (len(turned), len(shifted)))
    print("Written to", FAB)


HAND_ZH = {
    "J3": "除錯排針，要除錯的板子才焊",
    "J4": "除錯排針，要除錯的板子才焊",
    "SW1": "在螢幕那一面；只貼零件面。Omron B3FS-1000P（JLCPCB 料庫 C271750），焊墊也收其他引腳跨距 8 到 9 mm 的 6 × 6 mm 貼片輕觸開關。"
           "要在貼螢幕之前焊：焊墊離玻璃的位置 1.3 mm、離排線 2.3 mm",
    "SW2": "同 SW1",
}

README = """# 主機 PoC 板的製造檔

`tools/export_fab.py` 在 {date} 從 `host.kicad_pcb`（{rev}）產生的，不要手改；板子有任何改動就整套重出。
產生之後要跑 `tools/check_fab.py`，它只讀這個資料夾裡的檔案互相核對，並畫出 `placement-check.png`。

| 檔案 | 內容 |
|---|---|
| `host-gerbers.zip` | 上傳給 JLCPCB 的板子檔：`gerbers/` 的全部內容，11 個 Gerber 和 2 個鑽孔檔 |
| `drill-maps/` | 鑽孔圖，給人看的，不上傳 |
| `host-bom.csv` | BOM，{lines} 行、{parts} 顆，每行都有 JLCPCB 編號 |
| `host-cpl.csv` | 貼片座標，{parts} 顆，全部在零件面（Top） |
| `placement.json` | 核對用：每顆零件在板上的焊墊，和 JLCPCB 封裝照座標檔擺上去的焊墊 |
| `pins.md` | 腳位對照：每支腳在板上接的網路，和 JLCPCB 符號給那支腳的名字 |
| `placement-check.png` | `tools/check_fab.py` 畫的：座標檔疊回 Gerber，每顆零件的第 1 腳 |

三份檔案同一個原點：板框外接矩形的西南角（從零件面看的左下角），x 向東、y 向北，板框是 0–{w:g} × 0–{h:g} mm。
板子本體是 {w:g} × {hb:g} mm；J6 底下的板子比南緣多伸出一塊 {lipw:g} × {lip:g} mm，所以原點在板子本身西南角的正南方 {lip:g} mm。
鑽孔檔共 {holes} 個座標，全部在板框內。

## 零件

- 料庫資料是 {read} 讀的（`tools/jlc_library.json`）。{basic} 種 basic 料、{extended} 種 extended 料。
- 料庫標成只能用 Standard 貼片的料：{standard}。
- 每片的零件費約 {cost:.2f} 美元（買 1 顆的單價，不含螢幕、手焊件、板子和貼片費）。庫存以 {boards} 片檢查過。
- 不貼的位置（電路圖標 DNP）：{dnp}。
- 自己焊、不在 BOM 和座標檔裡的：
{hand}
- **電感 L1 有方向，而且重要**：有白色圓點的一端要在板上絲印圓點那一端（第 1 腳，接 `+1V1` 和輸出電容）。
  JLCPCB 的封裝把圓點畫在它的第 2 腳那一端（和 Abracon 圖面的頂視圖一樣），所以座標檔裡 L1 比照編號多轉了 180°。
  這是從封裝上畫的圓點判讀的（封裝的 3D 模型白點也在同一側），JLCPCB 實際怎麼放定不了案：在擺放預覽裡看圓點的位置，
  並在訂單備註寫明，例如：
  `L1 (AOTA-B201610S3R3-101-T): the white polarity dot on the part must be at the end next to the silkscreen dot on the PCB (the pad on net +1V1, beside C23). Please do not align it by library pin 1.`

## 座標和旋轉怎麼來的

JLCPCB 貼的是它自己料庫的封裝：把那個封裝轉座標檔的角度，再把封裝的原點放到座標檔的位置。
所以這裡不直接用 KiCad 封裝的原點和角度，而是把每顆料的 JLCPCB 封裝疊到板上的焊墊，
同號的焊墊對同號，疊得上的那個角度和位置才寫進檔案。疊得上的意思是：JLCPCB 封裝的每個焊墊離板上同號的焊墊
最近，而且相距不超過 0.35 mm（兩邊的焊墊長度和外伸量可以不同）；有一顆疊不上就整套不輸出。
`pins.md` 另外列出三個焊墊以上的零件每支腳在板上接的網路和 JLCPCB 符號給的腳名。

角度和 KiCad 不同的零件：

| 零件 | 料號 | KiCad 的角度 | 座標檔的角度 |
|---|---|---|---|
{turned}

位置和 KiCad 封裝原點不同的零件（JLCPCB 封裝的原點不在同一處），單位 mm，向東、向北為正：

| 零件 | 料號 | 東西 | 南北 |
|---|---|---|---|
{shifted}

## 下單時要選的

依據在 DESIGN.md 第 7 節；JLCPCB 的頁面下單前要再對一次。

- 板子：4 層、{w:g} × {h:g} mm（含 J6 底下伸出的那一塊；本體 {w:g} × {hb:g} mm）、板厚 1.6 mm、疊構 JLC04161H-7628。
  下緣在 J6 底下多伸出的那一塊（{lipw:g} × {lip:g} mm）是刻意的，用來托住 J6，要照圖銑出來；它根部的兩個內角畫的是 R0.5，做到 R1.0 以內都可以。訂單備註可以寫：
  `The {lipw:g} x {lip:g} mm tab on the bottom edge, under J6, is intentional: please keep it. Its two inside corners are drawn R0.5; anything up to R1.0 is fine.`
  上傳後看預覽的層序：F、In1（地）、In2（3.3 V）、B。
- 顏色：防焊黑色、絲印白色（使用者 2026-12-06 決定）。螢幕面（Bottom）絲印中間的 logo 是照這個配色畫的：白墨是圖，黑板子是底；防焊換成別的顏色，圖的黑白就不是原來的樣子。
- 通孔：塞孔或蓋油。Gerber 裡通孔都沒有防焊開窗（`check_fab.py` 查過）。
- 表面處理：DESIGN.md 沒有定。板檔的疊構設定寫的是 ENIG；U11 的腳距是 0.4 mm。
- 定位孔：選「客戶已加」，板上有三個 1.152 mm 的孔。
- 訂單編號：選指定位置，零件面絲印有 `JLCJLCJLCJLC`。
- 貼片：Standard PCBA，只貼零件面（Top）；使用者 2026-12-06 決定用 Standard。4 層板的 Economic 只收綠色防焊，黑色要走 Standard（JLCPCB 的貼片能力頁，2026-12-06 讀）。
  同一頁寫 Standard 要工藝邊和光學定位點，單片尺寸從 70 × 70 mm 起。板上有 3 個光學定位點；板子是 {w:g} × {h:g} mm，工藝邊加在哪兩邊、由誰加，下單時要定。
  兩個 USB-C 母座的外殼超出北邊板緣 {usb:g} mm，J6 超出南邊板緣 {pogo:g} mm：工藝邊加在南北兩邊的話，連接點要避開它們（DESIGN.md 第 7 節），要不要載具也在下單時問。
- J6 是穿孔件，兩端有磁鐵。它底下的板子多伸出一塊托著本體，座面超出那一塊的邊緣 {over:g} mm（超出南邊板緣 {pogo:g} mm）。焊的時候本體要平貼在那一塊板子上、座面和那一塊的邊緣平行（焊腳 0.7 mm、孔 1.0 mm，不扶正會歪）。原廠圖面沒有寫能不能過波焊；下單時問 JLCPCB，例如：
  `J6 (C55509467, LXWCONN 18061-S10022BC302R) is a through-hole connector with two magnets. How will it be soldered: wave, selective or by hand? Heat may weaken the magnets, so hand or selective soldering is preferred. Its mating face stands {over:g} mm past the board edge under it; the two USB-C sockets stand {usb:g} mm past the opposite edge. Is that acceptable for Standard PCBA, and where can the edge rails go? Please seat J6 flat on the board tab under it, with its mating face parallel to the edge of the tab.`
- 上傳 BOM 和座標檔之後，在 JLCPCB 的擺放預覽逐顆看第 1 腳的圓點。座標檔的角度靠一個沒有證實的假設（LAYOUT.md 第 14 節），
  先看和 JLCPCB 推薦的 KiCad 外掛角度不同的 6 顆：U11、U3、U12、U1、U19、L1，再看兩個 USB-C 母座的位置和 J6 的方向（本體要朝板外、蓋在下緣伸出的那一塊上；它在座標檔裡轉了 180°，因為 JLCPCB 封裝的腳號和板上的相反），然後是其餘的。

## 檔案清單

{files}
"""

if __name__ == "__main__":
    main()
