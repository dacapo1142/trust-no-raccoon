#!/usr/bin/env python3
"""Does the enclosure go together? Every printed part, the screws, the inserts and the real board with its parts (system Python).

    python3 hardware/enclosure/check_fit.py        about half a minute; prints one line per check

The printed parts come from host_case.scad through OpenSCAD. The board with its parts comes from host.kicad_pcb through
kicad-cli as STL; the five parts that have only a VRML model of ours (host/seed_trng.3dshapes) are added from those
files, at the places in placement.py. The debug J3 and J4 are left out, they are not fitted on a board in a case (PLAN.md 4.5). The two switches are KiCad's
model, not the ones that were bought: check_cap.py looks after those. The display is a box, with its tape.
"""
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import multiprocessing

import manifold3d as m3
import numpy as np
import trimesh

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "common"))
import case_params as c  # noqa: E402
import kicad_cli  # noqa: E402

BOARD = os.path.join(os.path.dirname(HERE), "host", "host.kicad_pcb")
T, wrong = c.T_PCB, []


def say(ok, text):
    print("%-4s %s" % ("ok" if ok else "BAD", text), flush=True)
    if not ok:
        wrong.append(text)


def solid(mesh):
    return m3.Manifold(m3.Mesh(np.asarray(mesh.vertices, dtype=np.float32), np.asarray(mesh.faces, dtype=np.uint32)))


def cyl(x, y, z0, z1, r0, r1=None):
    return m3.Manifold.cylinder(z1 - z0, r0, r0 if r1 is None else r1, 64).translate([x, y, z0])


def box(x0, y0, z0, x1, y1, z1):
    return m3.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def wrl_points(name, x, y, turned=False):
    """Points on the parts of one of our VRML models (written in mm), put on the board: z 0 is the component side."""
    out = []
    for p in re.findall(r"point \[(.*?)\]", open(os.path.join(os.path.dirname(BOARD), "seed_trng.3dshapes", name + ".wrl")).read(), re.S):
        hull = trimesh.convex.convex_hull(np.array(re.findall(r"-?\d+\.?\d*(?:e-?\d+)?", p), float).reshape(-1, 3))
        out += [hull.vertices, trimesh.sample.sample_surface(hull, 1500, seed=1)[0]]
    return np.vstack(out) * ([-1, -1, 1] if turned else [1, 1, 1]) + [x, -y, 0]


def deepest(vertices, faces, part):
    """How far the deepest of the points lies inside the mesh (negative: outside), and which one it is."""
    d = trimesh.proximity.signed_distance(trimesh.Trimesh(vertices, faces, process=False), part)
    return float(d.max()), part[int(d.argmax())]


def main():
    f = tempfile.mkdtemp()
    scad = lambda p, *more: subprocess.run(["openscad", "--backend=manifold", "-q", "-D", 'part="%s"' % p, *more, "-o", "%s/%s%s.stl" % (f, p, "".join(more[1:])), os.path.join(HERE, "host_case.scad")], check=True, capture_output=True)
    cli = kicad_cli.quiet() if hasattr(kicad_cli, "quiet") else "kicad-cli"
    cli = cli if isinstance(cli, (list, tuple)) else [cli]
    ox, oy = __import__("json").load(open(os.path.join(HERE, "..", "host", "tools", "blocks.json")))["origin"]
    pcb = lambda kind, *more: subprocess.run([*cli, "pcb", "export", kind, "--force", "--user-origin", "%gx%gmm" % (ox, oy), *more, "-o", f + "/board." + ("wrl" if kind == "vrml" else kind), BOARD], check=True, capture_output=True)
    with ThreadPoolExecutor() as pool:
        jobs = [pool.submit(scad, "front"), pool.submit(scad, "caps"), pool.submit(pcb, "stl")]
        jobs += [pool.submit(scad, "back", "-D", "insert_d=%g" % h) for h in c.INSERTS.values()]
        [j.result() for j in jobs]
    mesh = {n: trimesh.load("%s/%s.stl" % (f, n)) for n in ["front", "caps"] + ["backinsert_d=%g" % h for h in c.INSERTS.values()]}
    for n, m in mesh.items():
        say(m.is_watertight, "%s: closed mesh, %d solid(s)" % (n, len(m.split())))
    front, caps = solid(mesh["front"]), solid(mesh["caps"])
    d = c.D
    glass = box(d[0], -d[3], -T - c.Z_GLASS, d[2], -d[1], -T)
    say((front ^ glass).volume() < 1e-6, "display and front shell: %.2f mm apart" % front.min_gap(glass, 3.0))
    say((front ^ caps).volume() < 1e-3, "caps do not cut into the front shell")
    # The board with its parts. In the export x and y are ours; its board is 1.516 mm thick (no solder mask) from z 0 up,
    # and the parts stand on 1.55 to 1.6, so that a part may be up to 0.05 mm lower here than it is.
    stl = trimesh.load(f + "/board.stl")
    up = stl.face_normals[:, 2] > 0.99
    level = {round(z, 2): 0.0 for z in stl.triangles_center[up, 2]}
    for z, area in zip(stl.triangles_center[up, 2], stl.area_faces[up]):
        level[round(z, 2)] += area
    assert abs(max(level, key=level.get) - 1.52) < 0.02, "the board's component side is not where it was"
    pts = [np.vstack([stl.vertices, trimesh.sample.sample_surface(stl, 200000, seed=1)[0]]) - [0, 0, 1.6]]
    for ref, name in (("J6", "LXWCONN_18061-S10022BC302R_1x02_P2.80mm_Horizontal"), ("J5", "Hirose_FH34SRJ-10S-0.5SH_1x10-1MP_P0.50mm_Horizontal"),
                      ("U11", "QFN-60-1EP_7x7mm_P0.4mm_EP3.4x3.4mm_Vias1.2mm"), ("U1", "Texas_VQFN-HR-12_2x2.5mm_P0.5mm"), ("L1", "L_Abracon_AOTA-B201610S")):
        pts.append(wrl_points(name, *c.where(ref), turned=ref == "U1"))
        print("     %s: x %.2f..%.2f y %.2f..%.2f, %.2f high" % (ref, pts[-1][:, 0].min(), pts[-1][:, 0].max(), -pts[-1][:, 1].max(), -pts[-1][:, 1].min(), pts[-1][:, 2].max()))
    pts = np.vstack(pts)
    headers = np.zeros(len(pts), bool)
    for ref, r in (("J3", 6.5), ("J4", 6.5)):
        x, y = c.where(ref)
        headers |= (np.hypot(pts[:, 0] - x, pts[:, 1] + y) < r) & ((pts[:, 2] > 0.05) | (pts[:, 2] < -T - 0.05))
    print("     left out as J3/J4: %d of %d points; tallest of the others %.2f mm over the component side, %.2f under the display side" % (
        headers.sum(), len(pts), pts[~headers][:, 2].max(), -T - pts[~headers][:, 2].min()))
    pts = pts[~headers]
    with ProcessPoolExecutor(8, mp_context=multiprocessing.get_context("spawn")) as pool:
        jobs = {}
        for n, m in mesh.items():
            near = pts[((pts > m.bounds[0] - 1) & (pts < m.bounds[1] + 1)).all(axis=1)]
            jobs[n] = [pool.submit(deepest, m.vertices, m.faces, part) for part in np.array_split(near, max(1, len(near) // 20000))]
        for n, j in jobs.items():
            depth, p = max((k.result() for k in j), key=lambda r: r[0])
            say(depth <= 0.02, "%s and the board with its parts: deepest point %.3f mm inside, at x %.2f y %.2f z %.2f" % (n, depth, p[0], -p[1], p[2]))
    # The screws and inserts, at their nominal sizes: M2.5 shank, ISO 7046 head. For the cuts the screw is taken 0.02 mm out
    # of its seat: in it, its cone and the shell's touch, and both are polygons.
    z_head = -T - c.Z_FRONT_OUT + (c.PLAN["csk"] - c.CSK_HEAD) / 2
    for od, hole in c.INSERTS.items():
        back = solid(mesh["backinsert_d=%g" % hole])
        say((front ^ back).volume() < 1e-3 and (back ^ caps).volume() < 1e-6, "front shell and back cover (insert %.1f) do not cut into each other: %.4f mm3" % (od, (front ^ back).volume()))
        for x, y in c.HOLES:
            screw = cyl(x, -y, z_head, z_head + 0.4, 2.35) + cyl(x, -y, z_head + 0.4, z_head + 1.5, 2.35, 1.25) + cyl(x, -y, z_head + 1.5, z_head + c.SCREW_LEN, 1.25)
            insert = cyl(x, -y, 0, c.INSERT_LEN, od / 2)
            bite = (insert ^ back).volume()
            off = screw.translate([0, 0, -0.02])
            cut = (off ^ front).volume() + (off ^ back).volume() + (off ^ glass).volume() + (insert ^ glass).volume()
            probe = min(back.min_gap(cyl(x, -y, z_head + c.SCREW_LEN, z_head + c.SCREW_LEN + 0.01, 0.5), 3.0), 3.0)
            pad = pts[(np.hypot(pts[:, 0] - x, pts[:, 1] + y) < c.PLAN["post"] / 2 + 0.3) & (pts[:, 2] > 0.06)]
            say(cut < 1e-3 and bite > 3.0 and probe >= 0.5 and len(pad) == 0, "screw at x %.1f y %.1f: cuts nothing (%.4f mm3), %.2f mm left before its tip; the insert melts %.1f mm3; no part within 0.3 mm of the post" % (x, y, cut, probe, bite))
    print("%d things wrong" % len(wrong))
    return len(wrong)


if __name__ == "__main__":
    sys.exit(main())
