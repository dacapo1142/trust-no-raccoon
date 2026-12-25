#!/usr/bin/env python3
"""Render how an external module snaps onto the host: the real board with a mock module at its connector J6.

The module does not exist yet. The mock is a bare board with the mating half of the connector, the one with
the spring pins, on its edge; everything else on it is made up. The host side is the real board. Nothing is
written into the project's board: the mock goes into copies in the work folder routing/dock.

Run with KiCad's Python:
    <KiCad>/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 tools/render_dock.py
Then tools/plot_dock.py puts the three views into one picture.
"""
import os
import subprocess
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "common"))
import placement as pl  # noqa: E402
import vrml  # noqa: E402
import kicad_cli  # noqa: E402

CLI = kicad_cli.quiet()   # kicad-cli, started so that it does not show in the Dock
WORK = os.path.join(ROOT, "routing", "dock")
OX, OY = 113.0, 75.0   # board origin on the sheet, as in generate_board.py

MODULE = {"width": 22.0, "length": 30.0, "board": 1.6}   # made up
BOARD = (0.13, 0.2, 0.5)

# Views: name -> (how far the module is pulled away, rotation, pan). Found by trying.
VIEWS = {
    "apart-host": (7.0, "-55,0,-32", "0,0,0"),      # from the module's side: the host's flat contacts
    "apart-module": (7.0, "-55,0,-150", "0,0,0"),   # from the host's side: the module's spring pins
    "mated": (0.0, "-55,0,-32", "0,0,0"),
}


def module(apart):
    """VRML of the mock module. Origin: J6's hole row on the host's back; x east, y north, z off the back."""
    face = vrml.POGO["face"]
    s = vrml.Scene()
    # the module's own edge: its connector's face stands as far past it as J6's stands past the host's lip
    edge = -face - apart - (pl.POGO_OUT - pl.POGO_LIP)
    half = MODULE["width"] / 2
    s.box(-half, edge - MODULE["length"], -MODULE["board"], half, edge, 0.0, BOARD)
    s.box(-4.5, edge - MODULE["length"] - 1.0, 0.0, 4.5, edge - MODULE["length"] + 6.5, 3.2, vrml.STEEL)   # a USB-C socket
    s.box(-4.0, edge - 19.0, 0.0, 4.0, edge - 11.0, 1.0, vrml.BLACK)                                        # a chip
    mate = vrml.Scene(move=(0.0, -2 * face - apart, 0.0), turn=True)
    vrml.pogo_half(mate, pins=True, pressed=apart == 0)
    return s.text() + "".join(mate.shapes)


def board_with(name, apart):
    """A copy of the host board with the mock module in front of J6."""
    os.makedirs(WORK, exist_ok=True)
    wrl = os.path.join(WORK, name + ".wrl")
    with open(wrl, "w") as f:
        f.write(module(apart))
    link = os.path.join(WORK, "seed_trng.3dshapes")   # the copy lies in another folder: let it find the project's models
    if not os.path.exists(link):
        os.symlink(os.path.join(ROOT, "seed_trng.3dshapes"), link)
    b = pcbnew.LoadBoard(os.path.join(ROOT, "host.kicad_pcb"))
    fp = pcbnew.FOOTPRINT(b)
    fp.SetReference("MOCK1")
    fp.SetValue("module, not designed")
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    fp.SetPosition(pcbnew.VECTOR2I_MM(OX + pl.POGO_X, OY + pl.J6_Y))
    m3 = pcbnew.FP_3DMODEL()
    m3.m_Filename = wrl
    m3.m_Scale = pcbnew.VECTOR3D(vrml.SCALE, vrml.SCALE, vrml.SCALE)
    fp.Models().push_back(m3)
    b.Add(fp)
    out = os.path.join(WORK, name + ".kicad_pcb")
    b.Save(out)
    return out


def render(pcb, png, rotate, pan, size, zoom):
    # Turned about the joint. Plain shading on purpose: it shows the small parts more clearly than ray tracing.
    cx, cy = pl.POGO_X - pl.W / 2, -(pl.H + 3.0 - (pl.H + pl.NORTH) / 2)   # from the middle of the board
    subprocess.run([CLI, "pcb", "render", "--width", str(size[0]), "--height", str(size[1]), "--quality", "basic",
                    "--background", "opaque", "--pivot", "%.2f,%.2f,0" % (cx / 10, cy / 10), "--rotate", rotate,
                    "--zoom", str(zoom), "--pan", pan, "-o", png, pcb], check=True, capture_output=True)


def main():
    args = sys.argv[1:]   # view names to do only those; "draft" for small pictures; "wide" to find the pan
    names = [a for a in args if a in VIEWS] or list(VIEWS)
    for name in names:
        apart, rotate, pan = VIEWS[name]
        png = os.path.join(WORK, "dock-%s.png" % name)
        render(board_with(name, apart), png, rotate, pan, (1200, 800) if "draft" in args else (2400, 1600),
               0.8 if "wide" in args else 2.1)
        print("Wrote", png)


if __name__ == "__main__":
    main()
