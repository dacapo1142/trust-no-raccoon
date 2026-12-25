"""Simple 3D models as VRML text, for parts KiCad has no model of, and the model of the pogo connector.

A Scene collects boxes and cylinders in mm: x to the east, y to the north, z away from the board. KiCad
reads one VRML unit as 0.1 inch, so a model written here is attached with SCALE on all three axes.
Standard library only.
"""
import math

SCALE = 1 / 2.54

BLACK, GOLD, NICKEL, STEEL = (0.1, 0.1, 0.11), (0.85, 0.65, 0.2), (0.75, 0.76, 0.78), (0.7, 0.7, 0.72)

# LXWCONN 18061, right angle, 2 contacts at 2.80 mm, from the customer drawings of 18061-S10022BC302R (pads)
# and 18061-P10022BC302R (spring pins), rev. A, 2026-07-10. Origin: the middle of the two solder holes.
POGO = {
    "pitch": 2.80,
    "face": 5.65,        # from the hole row to the mating face
    "depth": 4.0,        # of the housing, from the mating face back
    "width": 13.2,       # of the housing, 15.2 over the two side tabs
    "over_tabs": 15.2,
    "height": 4.0,       # above the board
    "magnets": 9.2,      # centre to centre
    "plunger": 1.0,      # a spring pin stands this far out of the face; pressed flush when mated
    "tail": 1.65,        # the solder tail below the housing: it ends flush with a 1.6 mm board
}


class Scene:
    """Shapes in mm. turn swaps north and south, move shifts everything: for a part seen from the other side."""

    def __init__(self, move=(0.0, 0.0, 0.0), turn=False):
        self.move, self.turn, self.shapes = move, turn, []

    def _place(self, p):
        x, y, z = p
        if self.turn:
            x, y = -x, -y
        return x + self.move[0], y + self.move[1], z + self.move[2]

    def _shape(self, points, faces, color):
        pts = ", ".join("%.4f %.4f %.4f" % self._place(p) for p in points)
        idx = ", ".join(" ".join(map(str, f)) + " -1" for f in faces)
        glow = tuple(0.4 * v for v in color) if color in (GOLD, NICKEL) else (0.0, 0.0, 0.0)   # metal reads in any light
        self.shapes.append("Shape { appearance Appearance { material Material { diffuseColor %g %g %g "
                           "emissiveColor %g %g %g specularColor 0.3 0.3 0.3 shininess 0.4 } } "
                           "geometry IndexedFaceSet { solid FALSE coord Coordinate { point [ %s ] } "
                           "coordIndex [ %s ] } }\n" % (color + glow + (pts, idx)))

    def box(self, x0, y0, z0, x1, y1, z1, color):
        p = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        self._shape(p, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], color)

    def _prism(self, ring_a, ring_b, color):
        n = len(ring_a)
        faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
        faces += [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]
        self._shape(ring_a + ring_b, faces, color)

    def cyl_z(self, x, y, z0, z1, r, color, n=40):
        """A cylinder standing on the board."""
        ring = [(x + r * math.cos(2 * math.pi * k / n), y + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
        self._prism([(a, b, z0) for a, b in ring], [(a, b, z1) for a, b in ring], color)

    def cyl_y(self, x, z, y0, y1, r, color, n=40):
        """A cylinder lying north to south."""
        ring = [(x + r * math.cos(2 * math.pi * k / n), z + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
        self._prism([(a, y0, c) for a, c in ring], [(a, y1, c) for a, c in ring], color)

    def text(self):
        return "#VRML V2.0 utf8\n" + "".join(self.shapes)


def pogo_half(scene, pins, pressed=True):
    """One half of the connector, mating face to the south. pins: the half with spring pins, else flat pads.
    pressed: the spring pins are pushed in, as when mated. Outline from the drawing; details approximate,
    and magnets and contacts stand 0.15 mm out of the face so that a render shows them."""
    c = POGO
    y_face, y_back, h = -c["face"], -c["face"] + c["depth"], c["height"]
    r = h / 2
    half = c["width"] / 2 - r
    scene.box(-half, y_face, 0, half, y_back, h, BLACK)
    for x in (-half, half):   # the rounded ends
        scene.cyl_y(x, r, y_face, y_back, r, BLACK)
    scene.box(-c["over_tabs"] / 2, y_face + 2.0, 0.8, c["over_tabs"] / 2, y_face + 3.0, h - 0.8, BLACK)   # side tabs
    for x in (-c["magnets"] / 2, c["magnets"] / 2):
        scene.cyl_y(x, r, y_face - 0.15, y_face + 0.5, 1.7, NICKEL)
    for x in (-c["pitch"] / 2, c["pitch"] / 2):
        if pins:
            scene.cyl_y(x, r, y_face - 0.15, y_face + 0.5, 0.75, GOLD)
            if not pressed:
                scene.cyl_y(x, r, y_face - c["plunger"], y_face, 0.45, GOLD)
        else:
            scene.cyl_y(x, r, y_face - 0.15, y_face + 0.5, 0.95, GOLD)
        scene.cyl_y(x, r, y_back, 0.0, 0.35, GOLD)              # the tail leaves the back of the housing
        scene.cyl_z(x, 0.0, -c["tail"], r + 0.35, 0.35, GOLD)   # and turns down into the board


# ---- plain bodies for parts that KiCad's library has no 3D model of -----------------------------------
# A render without them shows bare lands where the MCU, the inlet switch, the display connector and the
# core inductor are. Each is a box of the part's outline with the mark that tells which way round it is;
# leads and lettering are left out. Footprint coordinates have y to the south, a Scene y to the north:
# every y below is the footprint's with its sign changed. Named after the footprint; board_lib.py hangs a
# model of that name on a footprint whose own model does not exist.
DARK, IVORY, MARK = (0.2, 0.2, 0.22), (0.86, 0.84, 0.78), (0.75, 0.75, 0.75)


def _qfn60(s):          # RP2354A: 7 x 7 x 0.85 mm; pin 1 is the top one of the west side
    s.box(-3.5, -3.5, 0.02, 3.5, 3.5, 0.87, BLACK)
    s.cyl_z(-2.7, 2.7, 0.87, 0.89, 0.35, MARK)


def _vqfn_hr12(s):      # TPS2121RUX: 2.0 x 2.5 x 1.0 mm; pin 1 on the west side, north of the middle
    s.box(-1.0, -1.25, 0.02, 1.0, 1.25, 1.0, BLACK)
    s.cyl_z(-0.65, 0.9, 1.0, 1.02, 0.18, MARK)


def _aota(s):           # AOTA-B201610S: 2.0 x 1.6 x 1.0 mm, the white dot at pad 1, as the footprint has it
    s.box(-1.0, -0.8, 0.0, 1.0, 0.8, 1.0, DARK)
    s.cyl_z(-0.6, 0.4, 1.0, 1.02, 0.2, (0.95, 0.95, 0.95))


def _fh34(s):           # FH34SRJ-10S: the footprint's body outline, 1 mm high. The FPC enters from the south
    s.box(-3.3, -1.5, 0.0, 3.3, 1.4, 0.55, IVORY)            # (the side of the two retention lands); the flip
    s.box(-3.3, -1.5, 0.55, 3.3, 0.2, 1.0, IVORY)            # lock is over the contacts on the north side
    s.box(-3.0, 0.2, 0.55, 3.0, 1.4, 1.0, (0.25, 0.22, 0.2))


SIMPLE = {
    "QFN-60-1EP_7x7mm_P0.4mm_EP3.4x3.4mm_Vias1.2mm": _qfn60,
    "Texas_VQFN-HR-12_2x2.5mm_P0.5mm": _vqfn_hr12,
    "L_Abracon_AOTA-B201610S": _aota,
    "Hirose_FH34SRJ-10S-0.5SH_1x10-1MP_P0.50mm_Horizontal": _fh34,
}


def write_simple(folder):
    """Write the plain bodies into a .3dshapes folder. Returns the names."""
    import os
    for name, draw in SIMPLE.items():
        scene = Scene()
        draw(scene)
        with open(os.path.join(folder, name + ".wrl"), "w") as f:
            f.write(scene.text())
    return list(SIMPLE)

