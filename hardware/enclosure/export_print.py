#!/usr/bin/env python3
"""Write the files to print into print/, every part lying on the bed the way it is printed, no supports (system Python).

    python3 hardware/enclosure/export_print.py
"""
import os
import subprocess
import sys
import tempfile

import manifold3d as m3
import numpy as np
import trimesh

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import case_params as c  # noqa: E402


def part(name, *defines):
    path = os.path.join(tempfile.mkdtemp(), name + ".stl")
    more = [a for d in defines for a in ("-D", d)]
    subprocess.run(["openscad", "-q", "-D", 'part="%s"' % name, *more, "-o", path, os.path.join(HERE, "host_case.scad")], check=True)
    return trimesh.load(path)


def bed(mesh, over=False):
    """Middle of the part on x 0, y 0, its lowest face on z 0; over: turned upside down first."""
    mesh = mesh.copy()
    if over:
        mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0]))
    lo, hi = mesh.bounds
    mesh.apply_translation([-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]])
    return mesh


def main():
    assert open(os.path.join(HERE, "params.scad")).read() == c.scad(), "params.scad is old: run case_params.py"
    left = part("cap")
    right = left.copy()
    left.apply_translation([-10, 0, 0])
    right.apply_translation([10, 0, 0])
    files = {"front-shell": bed(part("front")), "caps-x2": bed(trimesh.util.concatenate([left, right])), "button-trial": bed(part("trial"))}
    for od, hole in c.INSERTS.items():
        files["back-cover-insert-%.1f" % od] = bed(part("back", "insert_d=%g" % hole), over=True)
    os.makedirs(os.path.join(HERE, "print"), exist_ok=True)
    for name, mesh in files.items():
        path = os.path.join(HERE, "print", name + ".stl")
        # Slivers thinner than a micrometre fall flat in an STL, which holds 32 bit numbers: take them out first.
        body = m3.Manifold(m3.Mesh(np.float32(mesh.vertices), np.uint32(mesh.faces))).simplify(0.002)
        assert abs(body.volume() - mesh.volume) < 0.05, name
        mesh = trimesh.Trimesh(body.to_mesh().vert_properties[:, :3], body.to_mesh().tri_verts)
        mesh.export(path)
        mesh = trimesh.load(path)
        assert mesh.is_watertight and mesh.area_faces.min() > 0, name
        print("print/%s.stl  %s mm, %d solid(s), %.2f cm3" % (name, " x ".join("%.1f" % v for v in mesh.extents), len(mesh.split()), mesh.volume / 1000))


if __name__ == "__main__":
    main()
