#!/usr/bin/env python3
"""Create the host board from its schematic: outline, stack-up and placed footprints.

Run with KiCad's bundled Python, because it needs the pcbnew module:

  ~/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 \\
      tools/generate_board.py [--force]

Every footprint comes from the schematic netlist with its nets, so the board
opens in KiCad with a complete ratsnest and nothing routed. This is only the
starting point: once the board has been edited in KiCad the .kicad_pcb file is
the master copy, and the script refuses to overwrite it unless --force is given.

The board is the size of the finished device. Every part a machine places is
on the top side, which is the back of the device; the display and the two
buttons are on the bottom side, which is its front. The positions are in
placement.py.

Four copper layers: parts and short tracks on F, a ground plane on In1,
the 3.3 V plane and long tracks on In2, long tracks and ground on B.
"""
import json
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "common"))
sys.path.insert(0, HERE)
import board_lib  # noqa: E402
import placement as pl  # noqa: E402

NAME = "host"
PCB = os.path.join(ROOT, NAME + ".kicad_pcb")
PRO = os.path.join(ROOT, NAME + ".kicad_pro")
W, H, N = pl.W, pl.H, pl.NORTH   # the board runs from y N to y H
OX, OY = 113.0, 75.0   # where x 0, y 0 of placement.py lies on the A4 sheet

def box_a(x0, y0, x1, y1):
    """A box of the first board's TRNG A, where that block lies now."""
    (ax, ay), (bx, by) = pl.trng_a(x0, y0), pl.trng_a(x1, y1)
    return (min(ax, bx), min(ay, by), max(ax, bx), max(ay, by))


PLANE_CLEARANCE = 0.2   # mm between a plane or pour on an inner layer and other nets' copper

# Named regions for the DRC rules. BOOST holds the 16 V switching converter of TRNG A.
AREAS = {"BOOST": box_a(88.7, 47.4, 99.7, 62.4)}

# The copper of the core regulator is laid by route_board.py after Raspberry Pi's layout. No ground pour on the
# top layer there: the RP2350 datasheet asks for the copper under the inductor and beside VREG_LX to be cut away.
FILL_KEEPOUTS = {"KO_CORE_REG": (pl.MX - 0.1, pl.MY - 8.5, pl.MX + 3.5, pl.MY - 3.9),
                 "KO_BOOST_L": box_a(92.6, 49.3, 97.4, 53.5)}

DRU = '''(version 1)

# Named rule areas are drawn on the board: BOOST.

(rule "boost_switch_node_stays_home"
\t(condition "A.hasNetclass('HV_SWITCH') && !A.enclosedByArea('BOOST')")
\t(constraint disallow track via))

# The USB4105 library land pattern puts two pads 0.194 mm from its plastic pegs.
(rule "usb4105_land_pattern_exception"
\t(condition "A.memberOfFootprint('J2')")
\t(constraint hole_clearance (min 0.19mm)))

# A screw or a locating pin goes through these holes: no copper, on any layer, nearer than 0.6 mm to the wall.
(rule "mounting_and_tooling_holes"
\t(condition "A.memberOfFootprint('H*') || A.memberOfFootprint('TH*')")
\t(constraint hole_clearance (min 0.6mm)))

# The contacts for an outside module, up to the optocoupler: other copper keeps 1.5 mm away on the same layer.
# On In1 and In2 under them nothing lies: the rule areas POGO_ISOLATED and POGO_NO_FILL. The bottom layer,
# 1.6 mm of board away, is left as it is (placement.py).
(rule "pogo_isolation"
\t(condition "A.hasNetclass('POGO_ISOLATED') && !B.hasNetclass('POGO_ISOLATED')")
\t(constraint clearance (min 1.5mm)))
'''


def update_project():
    """Add board rules to the project file. Net classes stay as generate_schematic.py wrote them."""
    with open(PRO) as f:
        pro = json.load(f)
    ds = pro.setdefault("board", {}).setdefault("design_settings", {})
    ds.setdefault("rules", {}).update(min_clearance=0.15, min_track_width=0.15, min_via_diameter=0.5,
                                      min_through_hole_diameter=0.3, min_copper_edge_clearance=0.3,
                                      min_hole_clearance=0.25, min_hole_to_hole=0.25, min_resolved_spokes=1,
                                      min_text_height=TEXT_MIN, min_text_thickness=0.15)
    ds["track_widths"] = [0.0, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5]
    ds["via_dimensions"] = [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.6, "drill": 0.3}]
    with open(PRO, "w") as f:
        json.dump(pro, f, indent=2)
        f.write("\n")
    with open(os.path.join(ROOT, NAME + ".kicad_dru"), "w") as f:
        f.write(DRU)


# Short names printed beside the test pads in place of their references.
TP_NAMES = {"TP1": "VBUS_P", "TP2": "VBUS_F", "TP3": "VSYS", "TP4": "3V3", "TP5": "3V3A", "TP6": "5V", "TP7": "GND",
            "TP8": "FW_PR", "TP9": "RUN", "TP10": "SS", "TP11": "CLK", "TP12": "D0", "TP13": "D1", "TP14": "D2",
            "TP15": "D3", "TP16": "VHV", "TP17": "X11", "TP18": "X121", "TP19": "B1", "TP20": "B2", "TP21": "OSC",
            "TP22": "G", "TP23": "G", "TP24": "G", "TP25": "G", "TP26": "G", "TP27": "G"}
# The three noise sources are framed and named, so that they can be found and inspected by eye. Each frame runs
# in the gap round its block and has a title row; the types of its chips are listed in or beside the frame.
# What the packages themselves carry is a marking code, see LAYOUT.md.
FRAMES = {"TRNG A": (51.25, 13.0, 69.55, 52.1), "TRNG B": (0.75, 20.95, 24.35, 45.95), "TRNG C": (5.75, 46.45, 17.0, 55.65)}
# No text on the silkscreen is lower than TEXT_MIN or drawn with a thinner line than 0.15 mm: JLCPCB's
# capability page (read 2026-11-27) calls anything smaller unidentifiable. Where a text of that height is too
# long for its place, its letters are made narrower instead of lower. The same two limits are DRC rules.
TEXT_MIN = 1.0
# Fixed labels on the component side: (text, x, y, size) or (text, x, y, size, narrow). x, y is the left end of
# the text, at half its height; narrow is the width of the letters as a share of the normal width.
# The two names stand in the 8.5 mm between the outlines of the sockets: 0.8 mm from each outline, 1.25 mm apart.
LABELS = (("PWR", 31.55, 2.9, 1.0), ("FW", 36.2, 2.9, 1.0),
          # JLCPCB prints its order number in place of this text, and anywhere it likes when there is none.
          ("JLCJLCJLCJLC", 4.6, 6.7, 1.0),
          ("TRNG A", 51.9, 14.4, 1.6), ("avalanche", 61.3, 14.6, 1.0, 0.9),
          ("U13 TSV912 U12 TPS61040", 51.75, 50.05, 1.0, 0.8), ("D3 BZX84C12 Q3 MMBT3904", 51.75, 51.3, 1.0, 0.8),
          ("TRNG B", 1.3, 22.15, 1.6), ("infinite noise", 10.9, 22.4, 1.0, 0.9),
          ("U14 TSV912  U15 TLV3202", 1.3, 43.85, 1.0), ("U16 U17 LVC1G66", 1.3, 45.15, 1.0),
          ("TRNG C", 17.6, 47.7, 1.6), ("oscillator", 17.6, 49.4, 1.0), ("U18 LVC1G14", 17.6, 50.9, 1.0),
          ("TX", 7.74, 56.8, 1.0), ("RX", 10.28, 56.8, 1.0), ("GND", 12.7, 56.8, 1.0),
          ("CK", 25.0, 57.46, 1.0), ("GND", 25.0, 60.0, 1.0), ("IO", 25.0, 62.54, 1.0),
          # J6: which contact is which, and which magnet is which, in a row beside its two solder holes.
          ("N", pl.POGO_X - 6.9, pl.J6_Y, 1.0), ("P+", pl.POGO_X - 4.55, pl.J6_Y, 1.0),
          ("P-", pl.POGO_X + 2.4, pl.J6_Y, 1.0), ("S", pl.POGO_X + 5.95, pl.J6_Y, 1.0),
          ("POGO", 41.8, 58.0, 1.0))
# Test pads that stand in a row too close for names of full width: each name goes right above its pad,
# with narrower letters. These are the six pads of the flash.
ROW_NAMES = ("TP10", "TP13", "TP14", "TP12", "TP11", "TP15")
ROW_NARROW = 0.85
# The MCU gets its type beside its reference too.
CHIP_NAMES = {"U11": "RP2354A"}
# Parts whose reference stays on the silkscreen. The others are found on the assembly drawing (F.Fab).
# The two buttons are marked A and B instead.
KEEP_REF = ("U", "J", "Q", "Y", "L")
KEEP_ALSO = ("D3",)   # the Zener of TRNG A: its type is in the frame's list, so its reference has to be found
# References put by hand where the search would leave them beside the wrong part: reference -> (x, y, size),
# the middle of the text. D3 stands between Q3 and the larger diode D2: its name goes beside its single pin,
# away from D2. J3 and J4 would both land between the two headers: J3 goes above its own. U3 makes room
# for the names of the flash test pads. Q1 keeps clear of the end of
# "U11 RP2354A", which would otherwise read as one word with it: it goes a row lower.
REF_AT = {"D3": (pl.trng_a(86.5, 55.2)[0] + 1.65, pl.trng_a(86.5, 55.2)[1] - 1.55, 1.0),
          "J3": (21.2, 55.0, 1.0), "U3": (10.0, 8.4, 1.0), "Q1": (49.6, 35.3, 1.0)}


def silk(b, fps):
    """Outlines and labels that the footprints do not carry, and a free place for every reference that is kept.

    Test pads get a short net name instead of their reference. Names and references are put on the first side
    of their part where they lie clear of every courtyard, of the display and of the texts already placed.
    fps maps a reference to its footprint.
    """
    s = pcbnew.F_SilkS
    # The front: display outline, where its FPC leaves, and the two buttons. Text there is mirrored, and its
    # left end as read from the front is its right end in these coordinates.
    f = pcbnew.B_SilkS
    x0, y0, x1, y1 = pl.DISPLAY
    b.rect(f, pl.DISPLAY, 0.15)
    b.text(f, x1 - 2.0, y0 + 3.0, "LS027B7DH01, face out", 1.2, mirrored=True)
    b.text(f, x1 - 2.0, y0 + 5.2, "FPC round the notch edge into J5 on the back", 1.0, mirrored=True)
    b.text(f, x1 - 2.0, y0 + 7.4, "FPC terminal 1 is at the side marked 1", 1.0, mirrored=True)
    for x in (pl.FPC[0], pl.FPC[2]):
        b.line(f, x, y1, x, pl.NOTCH[1] - 0.4, 0.15)   # stops short of the notch edge
    b.text(f, pl.FPC[0] - 0.4, (y1 + pl.NOTCH[1]) / 2, "1", 1.2, mirrored=True)   # right of the FPC, seen from the front
    # Which socket is which, read from the front, and the board's name in the top band.
    b.text(f, pl.J1_X + 1.9, 3.2, "PWR", 1.2, mirrored=True)
    b.text(f, pl.J2_X + 1.3, 3.2, "FW", 1.2, mirrored=True)
    b.text(f, 63.0, 4.7, "seed-trng host", 1.0, mirrored=True)
    b.text(f, 63.0, 6.1, "PoC " + pl.REVISION, 1.0, mirrored=True)
    for ref, name in (("SW1", "A"), ("SW2", "B")):   # south of the switch's lands, 0.7 mm from the board edge
        x, y = pl.PLACE["UI"][ref][:2]
        b.text(f, x + 0.6, y + 6.6, name, 1.4, mirrored=True)
    # The logo. logo.json has it as it is seen from the display side, so x is mirrored here. It lies in the
    # middle of the display's frame, clear of the frame's line and of the three notes at the top of it.
    with open(os.path.join(HERE, "logo.json")) as fh:
        art = json.load(fh)
    cx, cy = pl.LOGO
    shapes = [[(cx - x, cy + y) for x, y in q] for q in art["polygons"]]
    xs, ys = [x for q in shapes for x, _ in q], [y for q in shapes for _, y in q]
    assert abs(min(xs) + max(xs) - x0 - x1) < 0.02 and abs(min(ys) + max(ys) - y0 - y1) < 0.02, "the logo is not in the middle of the display"
    assert min(xs) >= x0 + 2.0 and max(xs) <= x1 - 2.0 and max(ys) <= y1 - 2.0, \
        "the logo is %.2f..%.2f by %.2f..%.2f, the display's frame %s" % (min(xs), max(xs), min(ys), max(ys), pl.DISPLAY)
    # the last note's line is at y0 + 7.4 and its letters are 1.0 high
    assert min(ys) >= y0 + 7.4 + 0.5 + 2.0, "the logo starts at y %.2f, under the notes" % min(ys)
    for q in shapes:
        b.poly(f, q)
    # The back: where the FPC lies between the notch edge and J5.
    for x in (pl.FPC[0], pl.FPC[2]):
        b.line(s, x, pl.FPC[1], x, pl.FPC[3] - 0.4, 0.15)
    mine = [r for r in b.rows if r["side"] == "F"]
    taken = [(r["cx0"], r["cy0"], r["cx1"], r["cy1"]) for r in mine]
    taken += [box for name, (side, box) in pl.NO_PARTS.items() if side == "F"] + [pl.NOTCH]
    for ref, holes in b.thru.items():   # pins that come through from the other side
        taken += [h for h in holes if ref not in {r["ref"] for r in mine}]
    size = lambda text, h, narrow=1.0: (len(text) * h * narrow * 0.92 + 0.1, h)
    hit = lambda a, c: a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]

    GAP = 0.35   # room kept at both ends of a text, so that two texts in a row do not read as one

    def put(text, x, y, h, narrow=1.0, gap=GAP):
        w, _ = size(text, h, narrow)
        b.text(s, x, y, text, h, narrow=narrow)
        taken.append((x - gap, y - h / 2 - 0.1, x + w + gap, y + h / 2 + 0.1))

    for text, x, y, h, *narrow in LABELS:
        put(text, x, y, h, *narrow)
    row = {r["ref"]: r for r in b.rows}
    for ref in ROW_NAMES:
        r = row[ref]
        w, _ = size(TP_NAMES[ref], TEXT_MIN, ROW_NARROW)
        put(TP_NAMES[ref], (r["cx0"] + r["cx1"]) / 2 - w / 2, r["cy0"] - 0.45, TEXT_MIN, ROW_NARROW, gap=0.1)
    loose = []
    inside = lambda area: (area[0] > 0.6 and area[2] < W - 0.6 and area[1] > N + 0.6 and area[3] < H - 0.6
                           and not any(hit(area, t) for t in taken))

    def spot(box, text, h, reach=(0.15, 0.8, 1.6, 2.4), upright=True, narrow=1.0):
        """A free place for text beside box: (x, y, upright) of where it starts, or None.

        Tried first close to the box, then further away; at each distance the place nearest the middle of
        the box wins. Lying text is tried before text standing on end.
        """
        w, _ = size(text, h, narrow)
        bx0, by0, bx1, by1 = box
        cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
        steps = lambda a, c: [a + 0.4 * k for k in range(int((c - a) / 0.4) + 2)]
        for g in reach:
            flat = [(bx1 + g, y) for y in steps(by0, by1)] + [(bx0 - g - w, y) for y in steps(by0, by1)]
            flat += [(x, by0 - g - h / 2) for x in steps(bx0 - w, bx1)] + [(x, by1 + g + h / 2) for x in steps(bx0 - w, bx1)]
            flat.sort(key=lambda t: (t[0] + w / 2 - cx) ** 2 + (t[1] - cy) ** 2)
            for x, y in flat:
                if inside((x, y - h / 2, x + w, y + h / 2)):
                    return x, y, False
            if not upright:
                continue
            # Standing on end: the text starts at its lower end and runs up the board.
            up = [(bx1 + g + h / 2, y) for y in steps(by0, by1 + w)] + [(bx0 - g - h / 2, y) for y in steps(by0, by1 + w)]
            up += [(x, by0 - g) for x in steps(bx0, bx1)] + [(x, by1 + g + w) for x in steps(bx0, bx1)]
            up.sort(key=lambda t: (t[0] - cx) ** 2 + (t[1] - w / 2 - cy) ** 2)
            for x, y in up:
                if inside((x - h / 2, y - w, x + h / 2, y)):
                    return x, y, True
        return None

    def write(text, found, h, narrow=1.0):
        x, y, upright = found
        w, _ = size(text, h, narrow)
        b.text(s, x, y, text, h, upright=upright, narrow=narrow)
        taken.append((x - h / 2 - 0.1, y - w - GAP, x + h / 2 + 0.1, y + GAP) if upright
                     else (x - GAP, y - h / 2 - 0.1, x + w + GAP, y + h / 2 + 0.1))

    # The frames of the noise sources. Their lines count as taken, so that no text is printed across them.
    for name, (x0, y0, x1, y1) in FRAMES.items():
        b.rect(s, (x0, y0, x1, y1), 0.2)
        taken += [(x0 - 0.15, y0 - 0.15, x1 + 0.15, y0 + 0.15), (x0 - 0.15, y1 - 0.15, x1 + 0.15, y1 + 0.15),
                  (x0 - 0.15, y0, x0 + 0.15, y1), (x1 - 0.15, y0, x1 + 0.15, y1)]
    # Type names of the chips that matter, as "reference type" beside the part; the part's own reference text
    # is not shown then. Biggest text that finds a place.
    named = set()
    for ref, name in CHIP_NAMES.items():
        r = row[ref]
        for h in (TEXT_MIN,):
            found = spot((r["cx0"], r["cy0"], r["cx1"], r["cy1"]), "%s %s" % (ref, name), h, reach=(0.15, 0.8, 1.6, 2.4, 3.2))
            if found:
                write("%s %s" % (ref, name), found, h)
                fps[ref].Reference().SetVisible(False)
                named.add(ref)
                break
        else:
            loose.append("%s %s" % (ref, name))
    # References of the larger parts next, the biggest part first: it has the fewest places to choose from.
    kept = sorted((r for r in mine if (r["ref"].startswith(KEEP_REF) or r["ref"] in KEEP_ALSO) and r["ref"] not in named),
                  key=lambda r: -(r["cx1"] - r["cx0"]) * (r["cy1"] - r["cy0"]))
    for ref, (x, y, h) in REF_AT.items():
        w, _ = size(ref, h)
        t = fps[ref].Reference()
        t.SetVisible(True)
        t.SetTextSize(pcbnew.VECTOR2I_MM(h, h))
        t.SetTextThickness(pcbnew.FromMM(0.15))
        t.SetTextAngleDegrees(0)
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
        t.SetPosition(b.vec(x, y))
        taken.append((x - w / 2 - GAP, y - h / 2 - 0.1, x + w / 2 + GAP, y + h / 2 + 0.1))
    for r in kept:
        if r["ref"] in REF_AT:
            continue
        box = (r["cx0"], r["cy0"], r["cx1"], r["cy1"])
        h = TEXT_MIN   # lying if there is room, else standing on end
        found = spot(box, r["ref"], h, upright=False) or spot(box, r["ref"], h)
        if not found:
            loose.append(r["ref"])
            continue
        x, y, upright = found
        w, _ = size(r["ref"], h)
        t = fps[r["ref"]].Reference()
        t.SetVisible(True)
        t.SetTextSize(pcbnew.VECTOR2I_MM(h, h))
        t.SetTextThickness(pcbnew.FromMM(0.15))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
        if upright:
            t.SetTextAngleDegrees(90)
            t.SetPosition(b.vec(x, y - w / 2))
            taken.append((x - h / 2 - 0.1, y - w - GAP, x + h / 2 + 0.1, y + GAP))
        else:
            t.SetTextAngleDegrees(0)
            t.SetPosition(b.vec(x + w / 2, y))
            taken.append((x - GAP, y - h / 2 - 0.1, x + w + GAP, y + h / 2 + 0.1))
    for ref, text in TP_NAMES.items():
        if ref in ROW_NAMES:
            continue
        r = row[ref]
        for narrow in (1.0, ROW_NARROW):   # narrower letters where the name does not fit at full width
            found = spot((r["cx0"], r["cy0"], r["cx1"], r["cy1"]), text, TEXT_MIN, upright=False, narrow=narrow)
            if found:
                break
        if found:
            write(text, found, TEXT_MIN, narrow)
        else:
            loose.append(ref)
    return loose


def main():
    if os.path.exists(PCB) and "--force" not in sys.argv:
        raise SystemExit(PCB + " already exists. Edit it in KiCad, or pass --force.")
    parts, pins = board_lib.read_netlist(board_lib.export_netlist(os.path.join(ROOT, NAME + ".kicad_sch")))
    where = {ref: (block, xyr) for block, refs in pl.PLACE.items() for ref, xyr in refs.items()}
    if sum(len(v) for v in pl.PLACE.values()) != len(where):
        raise SystemExit("A reference is placed twice")
    if set(where) != set(parts):
        raise SystemExit("Placement and schematic differ: %s" % sorted(set(where) ^ set(parts)))

    b = board_lib.Board(PCB, (W, H), (OX, OY), "Seed TRNG host, PoC", pl.REVISION + " placement only", pl.DATE,
                        "Generated start point: footprints and nets from the schematic, no routing", layers=4)
    b.outline_path(pl.OUTLINE)
    for name in sorted(set(pins.values())):
        b.net(name)
    number = lambda r: (r.rstrip("0123456789"), int(r[len(r.rstrip("0123456789")):] or 0))
    fps = {}
    for ref in sorted(parts, key=number):
        block, (x, y, rot, *side) = where[ref]
        side = side[0] if side else "F"
        fps[ref] = b.place(ref, parts[ref], x, y, rot, pins, block=block, side=side,
                           hide_ref=side == "B" or not ref.startswith(KEEP_REF) or ref in CHIP_NAMES
                           or ref.startswith("H"))

    for name, (side, box) in pl.NO_PARTS.items():
        b.part_keepout(name, box, side)
    for name, box in FILL_KEEPOUTS.items():
        b.fill_keepout(name, box, [pcbnew.F_Cu])
    for name, box in AREAS.items():
        b.rule_area(name, box, False)
        b.rect(pcbnew.Cmts_User, box, 0.15)
        b.text(pcbnew.Cmts_User, box[0] + 0.6, box[3] - 1.4, name, 1.0)
    unnamed = silk(b, fps)
    # Under the top side: the reference of everything on it. 0.2 mm round other nets' vias, so that the
    # holes it gets round them stay apart.
    b.plane(pcbnew.In1_Cu, "GND", "GND_L2", clearance=PLANE_CLEARANCE, box=(0, N, W, H))
    # Round the contacts for an outside module: nothing on the two inner layers, no pour on the top layer.
    b.copper_keepout("POGO_ISOLATED", pl.POGO_ISOLATED, [pcbnew.In1_Cu, pcbnew.In2_Cu])
    b.fill_keepout("POGO_NO_FILL", pl.POGO_ISOLATED, [pcbnew.F_Cu])
    # Under the bare contacts of the display's cable outside J5: no copper on the top layer (placement.py).
    b.copper_keepout("FPC_CONTACTS", pl.FPC_BARE, [pcbnew.F_Cu])

    problems = []
    for a, c in board_lib.overlaps(b.rows, thru=b.thru):
        if (a, c) not in pl.CLEAR and (c, a) not in pl.CLEAR:
            problems.append("in each other's way: %s %s" % (a, c))
    hit = lambda a, c: a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]
    for name, (side, box) in pl.NO_PARTS.items():
        for r in b.rows:
            if r["side"] == side and hit((r["cx0"], r["cy0"], r["cx1"], r["cy1"]), box):
                problems.append("%s is inside %s" % (r["ref"], name))
            elif r["side"] != side and any(hit(h, box) for h in b.thru.get(r["ref"], ())):
                problems.append("%s comes through into %s" % (r["ref"], name))
    for r in b.rows:
        if hit((r["cx0"], r["cy0"], r["cx1"], r["cy1"]), pl.NOTCH):
            problems.append("%s is in the notch" % r["ref"])
    if unnamed:
        problems.append("no room on the silkscreen for %s" % ", ".join(unnamed))
    for r in b.rows:
        allow = pl.OVERHANG.get(r["ref"], 0.0)
        if r["cx0"] < -allow or r["cy0"] < N - allow or r["cx1"] > W + allow or r["cy1"] > H + allow:
            problems.append("%s reaches past the board edge" % r["ref"])
    b.save(board_lib.STACKUP_4L_7628)
    update_project()
    b.write_placement(os.path.join(ROOT, "placement.csv"))
    with open(os.path.join(HERE, "blocks.json"), "w") as f:
        json.dump({"board": [W, H], "north": N, "south": pl.SOUTH, "outline": pl.OUTLINE,
                   "origin": [OX, OY], "radius": pl.RADIUS, "notch": pl.NOTCH,
                   "titles": pl.TITLES,
                   "no_parts": pl.NO_PARTS, "display": pl.DISPLAY, "fpc": pl.FPC, "frames": FRAMES,
                   "areas": AREAS,
                   "fill_keepouts": FILL_KEEPOUTS, "overhang": pl.OVERHANG,
                   "mcu": [pl.MX, pl.MY]}, f, indent=1)
    print("Wrote %s: %d footprints, %d nets" % (PCB, len(b.rows), len(b.nets)))
    print("\n".join("FAIL " + p for p in problems) or "Nothing in the way of anything else, every part on the board")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
