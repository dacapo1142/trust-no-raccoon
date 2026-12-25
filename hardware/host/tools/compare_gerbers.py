#!/usr/bin/env python3
"""Compare two sets of Gerber and drill files as drawings, not as text.

  python3 tools/compare_gerbers.py OLD NEW      OLD and NEW are folders or .zip files

KiCad writes the objects of a board in the order the board file has them and numbers the apertures in the
order of first use, so two boards with the same copper give files that differ on thousands of lines once
the board has been generated anew. Here each file is read into what it draws: every flash with the shape
of its aperture, every stroke with its width and its two ends, every filled region with its corners. The
order, the aperture numbers, the dates and the attributes are dropped; a stroke may run either way and a
region may start at any corner. Two files are the same when they draw the same things the same number of
times. What is only in one of them is listed with the box it lies in, in the file's own millimetres.

A copper pour is one region of thousands of corners, cut open to each of its holes, and where it is cut
open depends on the order of the objects too. So regions that are left over on both sides are compared
once more as shapes (this needs shapely): when the area that is in one and not in the other is under
SAME_SHAPE mm2, they are the same drawing.

Exit status 0 when every file of both sets is the same, 1 otherwise. --expect NAME (may be repeated) names
files that are meant to differ: they are still listed, and the status is 1 if one of them does NOT differ
or if any other file does.
"""
import argparse
import collections
import os
import re
import sys
import zipfile


def read_set(path):
    """{file name: text} of a folder or a zip."""
    out = {}
    if os.path.isdir(path):
        for n in sorted(os.listdir(path)):
            p = os.path.join(path, n)
            if os.path.isfile(p):
                out[n] = open(p, errors="replace").read()
    else:
        with zipfile.ZipFile(path) as z:
            for n in sorted(z.namelist()):
                if not n.endswith("/"):
                    out[os.path.basename(n)] = z.read(n).decode(errors="replace")
    return out


def gerber(text):
    """What a Gerber file draws, as a Counter of things. Coordinates are integers in the file's unit."""
    fs = re.search(r"%FSLAX(\d)(\d)Y\d\d\*%", text)
    unit = re.search(r"%MO(MM|IN)\*%", text).group(1)
    head = ("format", fs.group(1), fs.group(2), unit)
    macros = {}
    for name, body in re.findall(r"%AM([^*]+)\*([^%]*)%", text):
        macros[name] = re.sub(r"\s+", "", body)
    aperture = {}
    for code, kind, params in re.findall(r"%ADD(\d+)([A-Za-z_0-9.$]+),?([^*]*)\*%", text):
        aperture[code] = (kind, params, macros.get(kind, ""))
    things = collections.Counter()
    things[head] += 1
    current, x, y, mode, dark = None, 0, 0, 1, True
    inside, contour, contours = False, [], []

    def close_region():
        for c in contours:
            if len(c) > 1 and c[0] == c[-1]:
                c = c[:-1]
            if not c:
                continue
            area = sum(c[i][0] * c[(i + 1) % len(c)][1] - c[(i + 1) % len(c)][0] * c[i][1] for i in range(len(c)))
            if area < 0:
                c = c[::-1]
            k = c.index(min(c))
            things[("region", dark, tuple(c[k:] + c[:k]))] += 1

    body = re.sub(r"%AM[^%]*%", "", text)
    for cmd in re.findall(r"[^*%\n]+\*", body):
        cmd = cmd[:-1].strip()
        if cmd.startswith(("G04", "TF", "TA", "TO", "TD", "FS", "MO", "AD")):
            continue
        if cmd in ("LPD", "LPC"):
            dark = cmd == "LPD"
            continue
        if cmd in ("G01", "G02", "G03", "G1", "G2", "G3"):
            mode = int(cmd[-1])
            continue
        if cmd in ("G74", "G75", "M02", "G90", "G71"):
            continue
        if cmd == "G36":
            inside, contour, contours = True, [], []
            continue
        if cmd == "G37":
            if contour:
                contours.append(contour)
            close_region()
            inside, contour, contours = False, [], []
            continue
        m = re.fullmatch(r"(?:G54)?D(\d+)", cmd)
        if m and int(m.group(1)) >= 10:
            current = m.group(1)
            continue
        m = re.fullmatch(r"(G0?[123])?(?:X(-?\d+))?(?:Y(-?\d+))?(?:I(-?\d+))?(?:J(-?\d+))?D0?([123])", cmd)
        if not m:
            raise SystemExit("compare_gerbers: a command this reader does not know: %r" % cmd)
        if m.group(1):
            mode = int(m.group(1)[-1])
        nx = int(m.group(2)) if m.group(2) is not None else x
        ny = int(m.group(3)) if m.group(3) is not None else y
        i, j = int(m.group(4) or 0), int(m.group(5) or 0)
        op = m.group(6)
        if inside:
            if op == "2":
                if contour:
                    contours.append(contour)
                contour = [(nx, ny)]
            elif mode == 1:
                contour.append((nx, ny))
            else:
                contour += [("arc", mode, x + i, y + j), (nx, ny)]
        elif op == "3":
            things[("flash", dark, aperture[current], nx, ny)] += 1
        elif op == "1" and mode == 1:
            a, b = sorted([(x, y), (nx, ny)])
            things[("stroke", dark, aperture[current], a, b)] += 1
        elif op == "1":
            a, b = (x, y), (nx, ny)
            centre = (x + i, y + j)
            if mode == 3:                      # the same arc drawn the other way round
                a, b, way = b, a, 2
            things[("arc", dark, aperture[current], a, b, centre)] += 1
        x, y = nx, ny
    return things, 10.0 ** -int(fs.group(2))


def drill(text):
    """What an Excellon file drills and routs: a Counter of (diameter, x, y) and of slots."""
    things = collections.Counter()
    tools, tool, scale = {}, None, 1.0
    for line in text.splitlines():
        line = line.strip()
        if line.startswith(";") or not line:
            continue
        m = re.fullmatch(r"T(\d+)C([\d.]+)", line)
        if m:
            tools[m.group(1)] = m.group(2)
            continue
        m = re.fullmatch(r"T(\d+)", line)
        if m:
            tool = m.group(1)
            continue
        if re.match(r"[XYG]", line) and re.search(r"[XY]-?[\d.]+", line):
            things[("hole", tools.get(tool), line)] += 1
        else:
            things[("word", line)] += 1
    return things, scale


SAME_SHAPE = 1e-4   # mm2. A track of 0.1 mm that is 0.1 mm longer is a hundred times this.


def same_shape(gone, come, scale):
    """Take the regions out of gone and come when both draw the same shape. Returns how many were taken out,
    and the area in mm2 that is in one and not in the other (None when there was nothing to compare)."""
    a = [t for t in gone.elements() if t[0] == "region"]
    b = [t for t in come.elements() if t[0] == "region"]
    if not a or not b:
        return 0, None
    try:
        from shapely import make_valid
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
    except ImportError:
        return 0, None

    def shape(regions, dark):
        return unary_union([make_valid(Polygon([(x * scale, y * scale) for x, y in t[2]]))
                            for t in regions if t[1] is dark and not any(c[0] == "arc" for c in t[2])])

    if any(c[0] == "arc" for t in a + b for c in t[2]):
        return 0, None
    off = sum(shape(a, dark).symmetric_difference(shape(b, dark)).area for dark in (True, False))
    if off >= SAME_SHAPE:
        return 0, off
    for t in a:
        gone[t] -= 1
    for t in b:
        come[t] -= 1
    gone += collections.Counter()
    come += collections.Counter()
    return len(a) + len(b), off


def box(thing, scale):
    pts = []

    def walk(v):
        if isinstance(v, tuple) and len(v) == 2 and all(isinstance(c, int) for c in v):
            pts.append(v)
        elif isinstance(v, tuple):
            for c in v:
                walk(c)

    walk(thing[2:] if thing[0] == "region" else thing[3:] if thing[0] in ("stroke", "arc") else ())
    if thing[0] == "flash":
        pts.append((thing[3], thing[4]))
    if not pts:
        return None
    xs, ys = [p[0] * scale for p in pts], [p[1] * scale for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--expect", action="append", default=[], help="a file that is meant to differ")
    args = ap.parse_args()
    old, new = read_set(args.old), read_set(args.new)
    bad = False
    for name in sorted(set(old) | set(new)):
        if name not in old or name not in new:
            print("%-26s only in %s" % (name, args.old if name in old else args.new))
            bad = True
            continue
        reader = drill if name.lower().endswith((".drl", ".xln", ".txt")) else gerber
        a, scale = reader(old[name])
        b, _ = reader(new[name])
        gone, come = a - b, b - a
        recut, off = same_shape(gone, come, scale) if reader is gerber else (0, None)
        same = not gone and not come
        meant = name in args.expect
        note = "" if not recut else "; %d regions cut open elsewhere, the same shape to %.6f mm2" % (recut, off)
        if off is not None and not recut:
            note = "; regions left over on both sides differ by %.4f mm2" % off
        if same:
            print("%-26s the same drawing: %d things%s%s" % (name, sum(a.values()), note, "  BUT IT WAS MEANT TO DIFFER" if meant else ""))
            bad = bad or meant
            continue
        bad = bad or not meant
        print("%-26s DIFFERS%s: %d things only in the old, %d only in the new, %d in both%s"
              % (name, " (as meant)" if meant else "", sum(gone.values()), sum(come.values()), sum((a & b).values()), note))
        for label, part in (("old", gone), ("new", come)):
            kinds = collections.Counter(t[0] for t in part.elements())
            boxes = [bx for bx in (box(t, scale) for t in part) if bx]
            if boxes:
                print("     only in the %s: %s, inside x %.2f..%.2f y %.2f..%.2f"
                      % (label, dict(kinds), min(b[0] for b in boxes), max(b[2] for b in boxes),
                         min(b[1] for b in boxes), max(b[3] for b in boxes)))
            elif part:
                print("     only in the %s: %s" % (label, dict(kinds)))
    print("Result: %s" % ("DIFFERENT where it should not be, or the same where it should differ" if bad else "as expected"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
