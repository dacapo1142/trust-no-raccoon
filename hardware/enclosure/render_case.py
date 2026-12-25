#!/usr/bin/env python3
"""Render the enclosure proposal round the real board (KiCad's Python).

    <KiCad>/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 hardware/enclosure/render_case.py [draft] [view ...]

The printed parts come from host_case.scad through OpenSCAD as STL; the display, which is no footprint
of the board, and the four screw heads are drawn here as boxes and cylinders. Everything is hung on a copy
of the board as the 3D model of one extra footprint at the board's north-west corner, and KiCad renders
the copy: the board and its parts in the pictures are the real ones. Nothing is written into the project's
board; the copies are in render/. plot_case.py puts the views on one sheet.
"""
import json
import os
import shutil
import struct
import subprocess
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
HOST = os.path.join(os.path.dirname(HERE), "host")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HOST, "tools"))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "common"))
import case_params as cp  # noqa: E402
import kicad_cli  # noqa: E402
import vrml  # noqa: E402

CLI = kicad_cli.quiet()
OPENSCAD = shutil.which("openscad") or "/opt/homebrew/bin/openscad"
WORK = os.path.join(HERE, "render")
OX, OY = json.load(open(os.path.join(HOST, "tools", "blocks.json")))["origin"]
FRONT, BACK, CAPS = (0.23, 0.25, 0.28), (0.60, 0.64, 0.68), (0.88, 0.52, 0.16)
# Parts of the board that are left out of these pictures: the two debug headers are fitted only on a board
# that is being debugged, and that board has no back cover on (PLAN.md 4.5). The board itself is not changed.
HIDE = ("J3", "J4")
T = cp.T_PCB
Z_COVER = cp.PLAN["parts"] + cp.PLAN["clear"]          # inner face of the back cover above the component side

# view: (parts as (name, how far it is lifted off its place), side, rotate, zoom). Found by trying.
ALL = (("front", 0), ("caps", 0), ("back", 0), ("display", 0), ("screws", 0))
VIEWS = {
    "front": (ALL, "bottom", "-30,0,20", 0.72),
    "back": (ALL, "top", "-40,0,-25", 0.72),
    "open": ((("front", 0), ("caps", 0), ("display", 0)), "top", "-40,0,-25", 0.72),
    "exploded": ((("front", -20), ("caps", -13), ("display", -7), ("back", 14), ("screws", -34)), "top", "-75,0,-30", 0.5),
    "cut": ((("front-cut", 0), ("caps-cut", 0), ("back-cut", 0), ("display", 0)), "top", "-55,0,-65", 0.8),
    "usb": (ALL, "top", "-72,0,180", 0.9),
    "pogo": (ALL, "top", "-72,0,0", 0.9),
}


def stl(name):
    """One printed part from OpenSCAD: name is front, caps or back, with -cut for the western half."""
    part, cut = name.split("-")[0], name.endswith("-cut")
    path = os.path.join(WORK, name + ".stl")
    subprocess.run([OPENSCAD, "-q", "-D", 'part="%s"' % part, "-D", "cut=%s" % ("true" if cut else "false"),
                    "-o", path, os.path.join(HERE, "host_case.scad")], check=True, capture_output=True)
    return path


def triangles(path):
    data = open(path, "rb").read()
    if data[:5] == b"solid" and b"facet" in data[:400]:
        nums = [float(v) for line in data.decode().splitlines() if line.strip().startswith("vertex") for v in line.split()[1:4]]
        return [tuple(nums[i:i + 9]) for i in range(0, len(nums), 9)]
    n = struct.unpack_from("<I", data, 80)[0]
    return [struct.unpack_from("<9f", data, 84 + 50 * i + 12) for i in range(n)]


def mesh(tris, color, dz):
    """A VRML shape of triangles in mm, lifted by dz."""
    index, points, faces = {}, [], []
    for t in tris:
        face = []
        for k in range(3):
            p = (round(t[3 * k], 4), round(t[3 * k + 1], 4), round(t[3 * k + 2] + dz, 4))
            if p not in index:
                index[p] = len(points)
                points.append(p)
            face.append(index[p])
        faces.append(face)
    return ("Shape { appearance Appearance { material Material { diffuseColor %g %g %g specularColor 0.15 0.15 0.15 "
            "shininess 0.2 } } geometry IndexedFaceSet { solid FALSE creaseAngle 0.5 coord Coordinate { point [ %s ] } "
            "coordIndex [ %s ] } }\n" % (color + (", ".join("%g %g %g" % p for p in points),
                                                  ", ".join("%d %d %d -1" % tuple(f) for f in faces))))


def display(dz):
    """The LS027B7DH01 on the display side: the glass and, a hair proud of it, the active area."""
    d, a = cp.D, cp.ACTIVE
    z1 = -(T + cp.PLAN["tape"]) + dz
    z0 = z1 - cp.T_DISPLAY
    s = vrml.Scene()
    s.box(d[0], -d[3], z0, d[2], -d[1], z1, (0.16, 0.17, 0.18))
    s.box(d[0] + a[0], -(d[1] + a[1] + a[3]), z0 - 0.03, d[0] + a[0] + a[2], -(d[1] + a[1]), z0, (0.78, 0.80, 0.74))
    return "".join(s.shapes)


def screws(dz):
    s = vrml.Scene()                                       # countersunk, from the front: the front is down
    top = -T - cp.Z_FRONT_OUT + (cp.PLAN["csk"] - cp.CSK_HEAD) / 2 + dz
    for x, y in cp.HOLES:
        s.cyl_z(x, -y, top, top + 0.4, 2.35, vrml.NICKEL)
        if dz:
            s.cyl_z(x, -y, top + 0.4, top + 1.0, 1.7, vrml.NICKEL)
            s.cyl_z(x, -y, top + 1.0, top + cp.SCREW_LEN, 1.25, vrml.NICKEL)
    return "".join(s.shapes)


def board_with(name, parts):
    text = "#VRML V2.0 utf8\n"
    for part, dz in parts:
        if part == "display":
            text += display(dz)
        elif part == "screws":
            text += screws(dz)
        else:
            text += mesh(triangles(stl(part)), FRONT if part.startswith("front") else CAPS if part.startswith("caps") else BACK, dz)
    wrl = os.path.join(WORK, name + ".wrl")
    with open(wrl, "w") as f:
        f.write(text)
    link = os.path.join(WORK, "seed_trng.3dshapes")      # the copy lies in another folder: let it find the project's models
    if not os.path.exists(link):
        os.symlink(os.path.join(HOST, "seed_trng.3dshapes"), link)
    b = pcbnew.LoadBoard(os.path.join(HOST, "host.kicad_pcb"))
    for ref in HIDE:
        b.FindFootprintByReference(ref).Models().clear()
    fp = pcbnew.FOOTPRINT(b)
    fp.SetReference("CASE1")
    fp.SetValue("enclosure, proposal")
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    fp.SetPosition(pcbnew.VECTOR2I_MM(OX, OY))
    m3 = pcbnew.FP_3DMODEL()
    m3.m_Filename = wrl
    m3.m_Scale = pcbnew.VECTOR3D(vrml.SCALE, vrml.SCALE, vrml.SCALE)
    fp.Models().push_back(m3)
    b.Add(fp)
    out = os.path.join(WORK, name + ".kicad_pcb")
    b.Save(out)
    return out


def main():
    args = sys.argv[1:]
    os.makedirs(WORK, exist_ok=True)
    with open(os.path.join(HERE, "params.scad"), "w") as f:      # the model reads the numbers of today's board
        f.write(cp.scad())
    size = (1000, 750) if "draft" in args else (2400, 1800)
    trials = {}                       # "cut=-65,0,100@0.9": another angle for a view, to find a good one
    for a in args:
        if "=" in a:
            view, rest = a.split("=", 1)
            rotate, _, zoom = rest.partition("@")
            trials["%s~%s" % (view, rotate)] = (VIEWS[view][0], VIEWS[view][1], rotate, float(zoom or VIEWS[view][3]))
    todo = trials or {n: VIEWS[n] for n in ([a for a in args if a in VIEWS] or list(VIEWS))}
    for name, (parts, side, rotate, zoom) in todo.items():
        png = os.path.join(WORK, "case-%s.png" % name)
        subprocess.run([CLI, "pcb", "render", "--width", str(size[0]), "--height", str(size[1]), "--quality", "basic",
                        "--background", "opaque", "--side", side, "--rotate", rotate, "--zoom", str(zoom), "--perspective",
                        "-o", png, board_with(name.split("~")[0], parts)], check=True, capture_output=True)
        print("Wrote", png)
        if "keep" not in args:        # the copy of the board and its model are large and made again every time
            for ext in (".kicad_pcb", ".kicad_prl", ".kicad_pro", ".wrl"):
                path = os.path.join(WORK, name.split("~")[0] + ext)
                if os.path.exists(path):
                    os.remove(path)


if __name__ == "__main__":
    main()
