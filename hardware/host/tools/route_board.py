#!/usr/bin/env python3
"""Route the placed host board.

Run with system Python after generate_board.py:

    python3 tools/route_board.py [--variants N] [--passes N] [--apply] [--hand-only] [--reuse] [--leftovers-only]
                                 [--carry-over old/tracks.json]

Laid down by hand in manual(): the copper of the RP2354A core regulator, which
follows Raspberry Pi's minimal design, the ground vias in the MCU's exposed
pad, the crystal, the two inlets with the power mux, the boost converter's
switch node and supply, and the high-impedance nodes of TRNG B and C. Everything
else is routed by Freerouting through ../../common/freeroute.py, and pours()
adds the ground zones afterwards. The few connections Freerouting leaves open
are then joined by the grid router in ../../common/route_lib.py, see
leftovers().

Freerouting gives the same result for the same input, and a very different
one after a small change to it. --variants N runs N copies at once, each with
slightly different clearance rounding and fall-back width, and keeps the best.

After a small change to the board, --carry-over starts from the copper of an
earlier result instead of a Freerouting run: what still fits is kept and only
the rest is routed again, see carry_over().

The result is written to routing/routed.kicad_pcb, a copy of the board, and
checked there with KiCad's DRC and this project's rules. The board itself is
only replaced with --apply, because hand edits made to it in KiCad would be
lost.
"""
import math
import collections
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "common"))
sys.path.insert(0, HERE)
import freeroute  # noqa: E402
import placement as pl  # noqa: E402
import kicad_cli  # noqa: E402
import route_lib  # noqa: E402

NAME = "host"
PCB = os.path.join(ROOT, NAME + ".kicad_pcb")
WORK = os.environ.get("ROUTE_WORK") or os.path.join(ROOT, "routing")   # a variant works in its own folder
VARIANT = os.environ.get("ROUTE_VARIANT", "")                          # "rounding in um, neck width in um" of a variant
# What a variant changes: the amount added to every clearance in Freerouting's copy and its fall-back width.
VARIANTS = ((4, 150), (5, 150), (6, 150), (5, 140), (7, 160), (3, 145), (8, 155), (6, 140),
            (4, 145), (7, 150), (9, 150), (5, 155), (6, 160), (3, 150), (8, 150), (4, 140))
DEFAULT = "3,145"   # the variant a run without --variants uses
# Track corners moved after routing, for the last hundredths of a millimetre: (net, corner, where it goes).
# The list belongs to one routing result. A corner that is not found is left alone.
TOUCH_UP = ()
CLI = kicad_cli.quiet()   # kicad-cli, started so that it does not show in the Dock
PRO = os.path.join(ROOT, NAME + ".kicad_pro")
PLAN = json.load(open(os.path.join(HERE, "blocks.json")))
W, H = PLAN["board"]
NORTH = PLAN["north"]   # the north edge. The grid router works from y 0 and leaves the strip north of it alone
MX, MY = PLAN["mcu"]
VIA = (0.6, 0.3)

HAND_ROUTED = ("CORE_SWITCH", "HV_SWITCH")   # net classes the router must not touch
RELAY = ()   # nets that --carry-over does not take from the old copper but has laid again
ROUTE_FIRST = ()
POWER_FIRST = ()
# Narrow tracks the autorouter lays for these classes are widened afterwards where there is room, see leftovers().
WIDEN = {"POWER_IN": (0.5, 0.4, 0.3, 0.25), "POWER_RAIL": (0.3, 0.25), "HV": (0.25,), "USB_DATA": (0.2,), "QUIET": (0.2,)}
FINE_PITCH = ("U11", "J2", "J5", "U5", "U6", "U1")   # their pad gaps are close to the board minimum of 0.15 mm
STITCH = ("GND", "+3V3")   # nets with a plane: every surface pad of theirs gets a via close by, see leftovers()
KICAD_LAYER = {"F.Cu": "F", "In2.Cu": "I", "B.Cu": "B"}
ROUTABLE = (True, False, True, True)   # F, In2 and B carry tracks; In1 is the ground plane

def box_a(x0, y0, x1, y1):
    """A box of the first board's TRNG A, where that block lies now."""
    (ax, ay), (bx, by) = pl.trng_a(x0, y0), pl.trng_a(x1, y1)
    return (min(ax, bx), min(ay, by), max(ax, bx), max(ay, by))


def box_c(x0, y0, x1, y1):
    return pl.trng_c(x0, y0) + pl.trng_c(x1, y1)


# Areas in which the router lays copper only for the nets that have a pad there: name -> (box, layers).
# Core regulator: a line of the FW port once ran through it, 0.16 mm from the pad of the inductor that
# carries VREG_LX. The box is the one that keeps the ground pour out, see generate_board.py, less 1.05 mm
# on the west: the two USB lines come down there to pins 51 and 52, beside the inductor.
_KO = PLAN["fill_keepouts"]["KO_CORE_REG"]
LOCAL_ONLY = {"core regulator": ((_KO[0] + 1.05, _KO[1], _KO[2], _KO[3]), "F")}

# What belongs to each noise source: its area on the board and the nets that have business there. The supply
# rails count as its own. The boxes are the first board's, moved with the blocks. No other net may have track
# or a via inside such an area, on any layer: not on the top layer among the parts, and not under it on In2
# or B either, although the ground plane on In1 lies between. Until 2026-11-27 only the top layer was closed,
# and a QSPI line and the two UART lines ran under TRNG B and TRNG C. The grid router keeps other nets out,
# see grid(); Freerouting does not know these areas, so copper it lays there is found by foreign() and by
# carry_over(), which leaves the whole net out and has it laid again.
BLOCKS = {
    "TRNG A": (box_a(66.8, 47.2, 99.7, 64.6), ("TA_*", "NOISE*", "VHV*", "HV_*", "+3V3A_TA", "+3V3A", "TRNGA_*", "VSYS")),
    "TRNG B": (pl.trng_b(1.0, 54.0) + pl.trng_b(21.6, 74.2), ("TB_*", "TRNGB_*", "+3V3A_TB", "+3V3A")),
    "TRNG C": (box_c(46.0, 47.8, 56.8, 56.6), ("TC_*", "TRNGC_OSC", "+3V3A_TC", "+3V3A")),
}
TRNG_C_CORE = box_c(46.0, 51.4, 53.6, 56.4)   # U18, C57 and R56: closed to the router on every layer
# The high-impedance nodes of each noise source, and the nets allowed near them: fewer than in the block as
# a whole, so that for example the boost converter's nets stay away from the front end of TRNG A. Closed on
# every layer in the same way as the blocks. +3V3A is the analog rail all three hang on.
CORES = {   # name: (boxes, nets allowed)
    "TRNG A front end": ([box_a(74.8, 51.0, 88.6, 61.0)], ("TA_*", "NOISE*", "VHV*", "+3V3A_TA", "+3V3A")),
    "TRNG B hold nodes": ([pl.trng_b(3.5, 58.0) + pl.trng_b(19.5, 69.2), pl.trng_b(3.5, 69.2) + pl.trng_b(16.5, 71.5)],
                          ("TB_*", "TRNGB_*", "+3V3A_TB", "+3V3A")),
    "TRNG C oscillator": ([TRNG_C_CORE], ("TC_*", "+3V3A_TC")),
}


def manual(r):
    """Copper laid by hand. Coordinates are board mm; m() gives a point relative to the MCU centre."""
    m = lambda x, y: (round(MX + x, 4), round(MY + y, 4))

    # --- RP2354A core regulator, after Raspberry Pi's minimal design RPI-RP2350A-MINIMAL_R4-S1 (MIT licence),
    # which the RP2350 datasheet says to follow as closely as possible (section 6.3.8, figure 26). Parts C22
    # (CIN), C23 (COUT), L1, R22 and C24 stand where C6, C7, L1, R3 and C9 stand there. Differences:
    # - VREG_LX is 0.2 mm wide where it runs between the pads of the two capacitors, not 0.3 mm, so that it
    #   keeps 0.18 mm to them. The reference has 0.13 mm there.
    # - VREG_VIN and CIN get their 3.3 V through a via under the chip. The reference is a two-layer board and
    #   brings 3.3 V there in a ring of top copper under the chip.
    # - Vias are 0.6/0.3 mm, not 0.6/0.25 mm.
    # - The reference pours its regulator copper as zones. Here it is tracks of the same outline, because the
    #   area is closed to zone fills (KO_CORE_REG in generate_board.py) to keep the ground pour out of it.
    # VREG_LX: pin 48, up between the capacitor pads, to pad 2 of L1.
    r.track("VREG_LX", "F", [m(2.0, -3.45), m(2.0, -6.05)], 0.2)
    r.track("VREG_LX", "F", [m(2.0, -6.05), m(2.5, -6.55), m(2.7, -6.9)], 0.25)
    # Regulator output: pad 1 of L1 down to COUT, and two vias west of COUT. VREG_FB (pin 50) joins the vias
    # through a thin track of its own, as on the reference.
    r.track("+1V1", "F", [m(1.3, -7.6), m(1.3, -5.75)], 0.7)
    r.track("+1V1", "F", [m(0.5, -5.2), m(0.5, -5.8)], 0.6)
    r.track("+1V1", "F", [m(0.5, -5.5), m(1.4, -5.55)], 0.4)
    r.via("+1V1", *m(0.5, -5.2))
    r.via("+1V1", *m(0.5, -5.8))
    r.track("+1V1", "B", [m(0.5, -5.2), m(0.5, -5.8)], 0.6)   # both vias carry the current down, as on the reference
    r.track("+1V1", "F", [m(1.2, -3.45), m(1.13, -3.52), m(1.13, -4.125), m(0.925, -4.33), m(0.925, -5.45)], 0.15)
    # 3.3 V to VREG_VIN (pin 49) and CIN, from a via between the pin row and the exposed pad.
    r.via("+3V3", *m(1.6, -2.375))
    r.track("+3V3", "F", [m(1.6, -2.375), m(1.6, -4.1), m(1.485, -4.3), m(1.485, -4.61)], 0.2)
    # Power ground: pin 47 to CIN and COUT, and two vias east of them.
    r.track("GND", "F", [m(2.4, -3.45), m(2.4, -4.1), m(2.515, -4.3), m(2.515, -4.61)], 0.2)
    r.track("GND", "F", [m(2.55, -4.61), m(2.55, -5.55)], 0.3)
    r.track("GND", "F", [m(2.55, -4.75), m(3.1, -4.9), m(3.1, -5.5), m(2.55, -5.55)], 0.4)
    r.via("GND", *m(3.1, -4.9))
    r.via("GND", *m(3.1, -5.5))
    # VREG_AVDD: pin 46 to the filter capacitor C24 and on to R22; C24's ground through a via of its own.
    r.track("VREG_AVDD", "F", [m(2.8, -3.45), m(2.8, -3.6), m(3.64, -4.44), m(3.64, -4.97), m(4.2, -5.53)], 0.15)
    r.track("VREG_AVDD", "F", [m(4.2, -5.53), m(4.2, -6.39)], 0.2)
    r.track("GND", "F", [m(4.2, -4.57), m(4.2, -4.2), m(3.85, -3.85)], 0.4)
    r.via("GND", *m(3.85, -3.85))

    # --- IOVDD pins 11 and 20. Their capacitors C27 and C28 stand 2.4 and 3.5 mm away, but the lines of
    # GPIO6 to GPIO10 and of GPIO12 to GPIO15 fan out between pin and capacitor, with their vias in the way: a
    # track straight from pin 11 to C27 was tried on 2026-11-28 and left TRNGB_SW2EN without a route. Both
    # pins are joined under the chip (the router does that) and get a via of their own there, 1.1 mm from pin
    # 11, into the 3.3 V pour on In2. The capacitors have their own vias into the same pour.
    r.track("+3V3", "F", [m(-3.45, 1.2), m(-2.75, 1.2), m(-2.35, 0.8), m(-2.35, 0.7)], 0.2)
    r.via("+3V3", *m(-2.35, 0.7))

    # --- Exposed pad of the MCU: nine vias to the ground plane, on the 1.2 mm grid of the reference footprint.
    for dx in (-1.2, 0.0, 1.2):
        for dy in (-1.2, 0.0, 1.2):
            r.via("GND", *m(dx, dy))

    # --- Crystal: XIN, XOUT and the node behind the 1k resistor, short and on the top layer only. The crystal
    # stands west of centre, away from the display lines at J5. XIN runs down west of R23, turns west above
    # Y1 and comes down between its two upper pads. The area south of pins 16 to 19 is left free for their
    # vias: C28, the capacitor of pin 20, stands at the south-west corner of the chip instead.
    r.track("XIN", "F", [m(-0.8, 3.45), m(-0.8, 4.2), m(-1.1, 4.5), m(-1.1, 7.6), m(-1.6, 8.1), m(-3.7, 8.1),
                         m(-4.0, 8.4), m(-4.0, 10.2), m(-4.55, 10.75), m(-5.1, 11.05), m(-6.975, 11.05)], 0.2)
    r.track("XOUT", "F", [m(-0.4, 3.45), m(-0.4, 4.7), m(-0.3, 4.9), m(-0.3, 5.575)], 0.2)
    r.track("XTAL_R", "F", [m(-0.3, 7.225), m(-0.3, 8.6), m(-1.025, 9.35), m(-2.9, 9.35)], 0.2)

    # --- TRNG A, TRNG B and TRNG C keep the arrangement of the first board. Their hand-laid copper is written
    # in that board's coordinates and moved with them: a() and c() turn a point of the first board into
    # the point it has here.
    a = lambda pts: [pl.trng_a(x, y) for x, y in pts]
    c = lambda pts: [pl.trng_c(x, y) for x, y in pts]

    # Boost converter of TRNG A: the switch node HV_SW, kept short and inside the BOOST area.
    # L2 pad 2 to pin 1 of U12, and from there to the anode of D2.
    r.track("HV_SW", "F", a([(93.475, 52.6), (93.475, 55.05)]), 0.5)
    r.track("HV_SW", "F", a([(93.475, 55.05), (91.2, 55.05), (90.7, 55.25)]), 0.4)
    # Its output: the diode's cathode straight to C39, because the inductor current, up to 0.4 A, flows through
    # them in pulses. C39 and pin 2 of U12 each get a via to the ground plane beside the pad, so that the
    # loop closes under the parts.
    r.track("VHV", "F", a([(90.4, 51.95), (90.0, 51.0), (89.75, 49.6)]), 0.5)
    r.track("GND", "F", a([(91.55, 49.2), (91.55, 47.75)]), 0.4)
    r.via("GND", *pl.trng_a(91.55, 47.75))
    r.track("GND", "F", a([(93.8625, 56.0), (92.45, 56.0)]), 0.3)
    r.via("GND", *pl.trng_a(92.45, 56.0))
    r.track("GND", "F", a([(84.45, 51.8), (85.65, 51.8)]), 0.25)   # C42, which the routers found no via for
    r.via("GND", *pl.trng_a(85.65, 51.8))
    # Its supply. The converter draws its input current in pulses of up to 0.4 A, so this track stays off the
    # top layer: from the VSYS via beside the power mux it goes down to the bottom layer, east under
    # the FW port logic, south under the strip between the MCU and TRNG A, east again south of TRNG A, and
    # comes up beside pad 1 of L2. That keeps it behind the ground plane and west and south of TRNG A, where
    # that block has its outputs and its supply, not its input.
    vsys = pl.trng_a(96.5, 48.6)
    south = 52.1   # the row along which it passes south of TRNG A, at the north end of the east ear
    r.via("VSYS", 32.9, 11.4)   # the top copper that reaches this via is laid with the mux, below
    r.track("VSYS", "B", [(32.9, 11.4), (35.9, 14.4), (50.3, 14.4), (50.9, 15.0), (50.9, south - 0.6), (51.5, south),
                          (vsys[0] - 0.6, south), (vsys[0], south - 0.6), vsys], 0.5)
    r.via("VSYS", *vsys)
    r.track("VSYS", "F", a([(96.5, 48.6), (96.5, 49.9)]), 0.5)

    # --- The two inlets and the power mux U1 between them. Each socket's two VBUS pads get a via just south
    # of them and are joined on the bottom layer; a top track goes on to the mux: PWR to IN1 at its north-west,
    # FW to IN2 at its north-east. The two OUT pads lie south of those and are joined under the part; VSYS
    # leaves to the west, to its test pad, to the via of the boost feed and to the damper. The four pins of
    # the mux that are tied to ground (PR1, CP2, ST, GND) each get a via beside the part. Nothing is laid on
    # the top layer under the metal shells.
    for x in (24.48, 27.52):
        r.track("VBUS_PWR", "F", [(x, 5.08), (x, 6.9)], 0.5)
        r.via("VBUS_PWR", x, 6.9)
    r.track("VBUS_PWR", "B", [(24.48, 6.9), (27.52, 6.9)], 0.5)
    r.track("VBUS_PWR", "F", [(27.52, 6.9), (27.52, 7.5), (28.87, 8.85), (34.325, 8.85)], 0.4)
    for x in (41.6, 46.4):
        r.track("VBUS_FW", "F", [(x, 5.955), (x, 7.3)], 0.5)
        r.via("VBUS_FW", x, 7.3)
    r.track("VBUS_FW", "B", [(41.6, 7.3), (46.4, 7.3)], 0.5)
    r.track("VBUS_FW", "F", [(41.6, 7.3), (41.6, 7.6), (40.35, 8.85), (35.675, 8.85)], 0.4)
    r.track("VSYS", "F", [(34.325, 9.55), (35.675, 9.55)], 0.3)
    r.track("VSYS", "F", [(34.325, 9.55), (33.3, 9.55), (32.9, 9.95), (32.9, 11.4)], 0.4)
    r.track("VSYS", "F", [(32.9, 10.2), (30.8, 10.2)], 0.4)                               # test pad TP3
    r.track("VSYS", "F", [(32.9, 11.4), (32.9, 11.9), (32.5, 12.3), (31.725, 12.3)], 0.4)   # damper R9
    for pin, via in (((34.25, 8.05), (33.65, 8.05)), ((35.75, 8.05), (36.35, 8.05)),
                     ((34.25, 10.35), (33.65, 10.35)), ((35.75, 10.35), (36.35, 10.35))):
        r.track("GND", "F", [pin, via], 0.2)
        r.via("GND", *via)
    # The small nets at the mux, pin to part: its pins are 0.2 mm wide at 0.5 mm, and the grid router's
    # tracks did not end on them. Overvoltage dividers north of the part, each tapped off its inlet's track;
    # current-limit resistor and soft-start capacitor south of it.
    r.track("VBUS_PWR", "F", [(31.075, 7.4), (31.075, 8.85)], 0.2)
    r.track("OV_PWR", "F", [(32.725, 7.4), (33.6, 7.4), (34.0, 7.0), (34.2, 6.725)], 0.2)
    r.track("OV_PWR", "F", [(34.75, 8.05), (34.75, 7.5), (34.4, 7.15), (34.2, 6.725)], 0.2)
    r.track("VBUS_FW", "F", [(39.025, 7.9), (39.025, 8.85)], 0.2)
    r.track("OV_FW", "F", [(37.375, 7.9), (37.1, 7.7), (36.3, 6.9), (35.8, 6.725)], 0.2)
    r.track("OV_FW", "F", [(35.25, 8.05), (35.25, 7.5), (35.6, 7.15), (35.8, 6.725)], 0.2)
    r.track("MUX_ILM", "F", [(34.75, 10.35), (34.75, 11.0), (34.1, 11.65), (34.1, 11.675)], 0.2)
    r.track("MUX_SS", "F", [(35.25, 10.35), (35.25, 11.0), (35.9, 11.65), (35.9, 11.725)], 0.2)
    r.no_tracks((22.6, NORTH, 29.4, 4.2), "F")    # under the shell of J1
    r.no_tracks((40.6, NORTH, 47.4, 4.3), "F")    # under the shell of J2
    # With the north edge north of y 0 (revision A4 had it at -1.4), the strip between the edge and y 0
    # carries pours only. The shell fronts of the two sockets lie on it, the USB4125 with two bosses of its
    # steel underside 1 mm behind its front, and the grid router does not see north of y 0. Freerouting
    # does, so it is told to stay out as well.
    if NORTH < 0:
        r.no_tracks((0.0, NORTH, W, 0.0), "FIB")
        r.no_vias((0.0, NORTH, W, 0.0))

    # --- TRNG C: the oscillator's own nets, then a box round them that the router lays nothing in, on any
    # layer. The RC node is high impedance; on the first board's first run the autorouter took TRNG A's
    # amplified output under it on In2.
    r.track("TC_RC", "F", c([(48.375, 53.0), (50.2625, 53.0)]), 0.2)
    r.track("TC_RC", "F", c([(47.625, 55.6), (47.625, 54.1), (48.1, 53.6), (48.375, 53.3)]), 0.2)
    r.track("TC_OUT", "F", c([(52.5375, 53.95), (52.5375, 55.0), (53.1375, 55.6), (54.325, 55.6)]), 0.2)
    r.track("TC_OUT", "F", c([(52.5375, 55.0), (51.9375, 55.6), (49.175, 55.6)]), 0.2)
    r.track("+3V3A_TC", "F", c([(51.825, 50.4), (51.825, 51.2), (52.5375, 51.9), (52.5375, 52.05)]), 0.3)
    r.track("GND", "F", c([(50.2625, 53.95), (50.2625, 54.75)]), 0.25)
    r.via("GND", *pl.trng_c(50.2625, 54.75))
    r.track("GND", "F", c([(46.825, 53.0), (46.825, 51.85)]), 0.25)
    r.via("GND", *pl.trng_c(46.825, 51.85))
    r.no_tracks(TRNG_C_CORE, "FIB")

    # --- TRNG B: the two hold nodes, on the top layer only. Each joins an op-amp input, a comparator input,
    # a switch and a 220 pF capacitor. The paths are the ones the autorouter found on the first board; on this
    # board it took TB_B through two vias and along In2, where the 3.3 V plane is.
    b = lambda pts: [pl.trng_b(x, y) for x, y in pts]
    r.track("TB_A", "F", b([(10.025, 59.635), (8.95, 59.635), (8.65, 59.935), (8.65, 62.6), (7.55, 63.7),
                            (7.225, 64.2), (7.225, 64.6)]), 0.2)
    r.track("TB_A", "F", b([(5.3375, 64.6), (7.225, 64.6), (7.225, 66.8358), (9.5242, 69.135), (10.025, 69.135)]), 0.2)
    r.track("TB_B", "F", b([(14.975, 60.905), (15.225, 61.155), (15.225, 64.95), (17.1, 66.825), (17.3167, 67.04),
                            (17.3167, 68.5645), (15.4762, 70.405), (14.975, 70.405)]), 0.2)
    r.track("TB_B", "F", b([(15.225, 63.1154), (17.2077, 63.1154), (17.7116, 63.6193), (17.7116, 65.1038)]), 0.2)
    r.track("TB_B", "F", b([(17.7116, 65.1038), (18.4663, 65.1038), (18.7625, 65.4)]), 0.15)

    # --- Three lines that the autorouter had taken under TRNG B and TRNG C on In2: the QSPI_SD2 line to its
    # test pad and the two UART lines to J4. With both blocks closed on every layer the grid router found no
    # way for them, so they are laid here. Each keeps the vias and the ends of its old path.
    # QSPI_SD2: test pad TP14 to a via beside it, on In2 east and then south-east along the outside of the
    # other QSPI lines, 0.7 mm from QSPI_SCLK, to the via under the chip. It passes 1.5 mm north-east of
    # the corner of TRNG B.
    r.track("QSPI_SD2", "F", [(14.6, 19.6), (15.28, 20.28)], 0.2)
    r.via("QSPI_SD2", 15.28, 20.28)
    r.track("QSPI_SD2", "I", [(15.28, 20.28), (20.68, 20.28), (27.77, 27.37), (30.62, 27.37), (31.5, 28.25)], 0.2)
    r.via("QSPI_SD2", 31.5, 28.25)
    r.track("QSPI_SD2", "F", [(31.5, 27.35), (31.5, 28.25)], 0.2)
    # UART_TX: on In2 from the via under the chip south-west, between the lines of TRNGB_SW1EN and TRNGC_OSC.
    # The old path cut 0.4 mm off the south-east corner of TRNG B; this one turns 0.9 mm further south and
    # passes the corner with 0.3 mm between it and the copper. Then south, 1.4 mm east of TRNG C, and into J4.
    r.track("UART_TX", "F", [(30.05, 28.4), (30.546, 28.4), (31.039, 28.894)], 0.2)
    r.via("UART_TX", 31.039, 28.894)
    r.track("UART_TX", "I", [(31.039, 28.894), (29.66, 30.273), (29.66, 30.551), (28.149, 32.062), (27.942, 32.062),
                             (27.885, 32.12), (27.422, 32.12), (25.807, 33.735), (25.807, 39.893), (18.311, 47.389),
                             (18.311, 54.608), (11.078, 61.841)], 0.2)
    r.via("UART_TX", 11.078, 61.841)
    r.track("UART_TX", "F", [(11.078, 61.841), (10.532, 61.841), (9.418, 62.955), (8.66, 62.955)], 0.2)
    # UART_RX: on In2 south-west and then south, 0.7 mm east of TRNG B. The line of TRNGB_SW1EN ends on the
    # edge of that block and closes In2 there, so UART_RX goes down to the bottom layer at y 39.5, runs south
    # under the lines to TRNG C and the debug header, turns west 1.2 mm south of TRNG C and comes up beside
    # its pad of J4. Since A8 it steps 2.1 mm west north of the lands of button SW2: it ran through the
    # north-west one. It passes them 1.65 mm to the west, and 0.8 mm west of the line of SWCLK on In2, the
    # next layer, which it crosses in the step and does not lie on top of.
    r.track("UART_RX", "F", [(30.05, 28.8), (28.464, 28.8)], 0.15)
    r.via("UART_RX", 28.464, 28.8)
    r.track("UART_RX", "I", [(28.464, 28.8), (22.38, 34.884)], 0.15)
    r.track("UART_RX", "I", [(22.38, 34.884), (22.38, 39.5)], 0.2)
    r.via("UART_RX", 22.38, 39.5)
    r.track("UART_RX", "B", [(22.38, 39.5), (22.38, 48.4), (20.3, 50.48), (20.3, 56.1), (19.7, 56.7), (15.111, 56.7),
                             (12.166, 59.645)], 0.2)
    r.via("UART_RX", 12.166, 59.645)
    r.track("UART_RX", "F", [(12.166, 59.645), (11.2, 59.645)], 0.2)

    # --- The last piece of each button's line, laid by hand on A8 for the larger switches. The rest of both
    # lines is the router's and is carried over.
    # Button A: the router's track comes round the notch's north-east corner on the bottom layer and went on
    # south-east to the old switch, through the place of the new north-west land. It ends in that land now.
    ax, ay = pl.PLACE["UI"]["SW1"][0] - 2.25, pl.PLACE["UI"]["SW1"][1] - 4.1   # the north-west land of SW1
    r.track("BTN_A", "B", [(40.8955, 51.3001), (round(40.8955 + ay - 51.3001, 4), ay), (ax, ay)], 0.2)
    # Button B: the router's track comes south on In2 at x 27.7 and had its via where the north-east land of
    # SW2 is now. The via stands 0.4 mm north of that land instead, so that no hole is in a land that is
    # soldered by hand, and a short track goes into the land from the north.
    bx, by = pl.PLACE["UI"]["SW2"][0] + 2.25, pl.PLACE["UI"]["SW2"][1] - 4.1   # the north-east land of SW2
    r.track("BTN_B", "I", [(27.7, 45.8133), (27.7, 51.1)], 0.2)
    r.via("BTN_B", 27.7, 51.1)
    r.track("BTN_B", "B", [(27.7, 51.1), (27.7, round(by - (27.7 - bx), 4)), (bx, by)], 0.2)
    # The two ground lands of SW1 are its east ones and lie inside the area round the pogo contacts, where no
    # via may stand: the router found none for them and they had ground through the pour only. Each gets a
    # track west to a via between the switch's two rows of lands, 0.1 mm outside that area with its copper.
    gx = pl.POGO_ISOLATED[0] - 0.4
    for dy in (-4.1, 4.1):
        gy = pl.PLACE["UI"]["SW1"][1] + dy
        r.track("GND", "B", [(pl.PLACE["UI"]["SW1"][0] + 2.25, gy), (gx, gy)], 0.25)
        r.via("GND", gx, gy)

    # --- Round the contacts for an outside module (placement.py, POGO_ISOLATED): no via, and nothing on In2.
    # The nets of the contacts themselves are routed on the top layer only; other nets are kept out of the
    # top layer there in grid().
    r.no_vias(pl.POGO_ISOLATED)
    r.no_tracks(pl.POGO_ISOLATED, "I")

    # --- The notch in the south edge. The grid router only knows the board as a rectangle.
    # Closed: the notch and 0.35 mm round it. Its two inner corners are rounded, and so is the closed area:
    # as one rectangle it took a corner off the board that the track of button A to SW1 passes through, 0.7 mm
    # from the real edge, and that track was laid again in nine pieces when the edge moved on A6.
    nx0, ny0, nx1, ny1 = pl.NOTCH
    rad, m, step = pl.NOTCH_RADIUS, 0.35, 0.1
    r.no_tracks((nx0 - m, ny0 + rad, nx1 + m, ny1 + 0.5), "FIB")
    y = ny0 - m
    while y < ny0 + rad - 1e-9:                     # rows north of the corners' centres, each as wide as the arc
        dy = ny0 + rad - min(y + step, ny0 + rad)   # taken at the row's south side, where the arc is wider
        dx = math.sqrt(max((rad + m) ** 2 - dy ** 2, 0.0))
        r.no_tracks((nx0 + rad - dx, y, nx1 - rad + dx, y + step), "FIB")
        y += step
    # Under the bare contacts of the display's cable outside J5 the top layer stays empty (placement.py).
    r.no_tracks(pl.FPC_BARE, "F")


def pours(r):
    """Zones added after routing. They only add copper to connections that are already made."""
    whole = [(0.4, NORTH + 0.4), (W - 0.4, NORTH + 0.4), (W - 0.4, H - 0.4), (0.4, H - 0.4)]
    # Each zone is told how far to stay from other nets. Left alone a zone has KiCad's 0.5 mm, which on an
    # inner layer cuts a hole of 1.6 mm round every via: round the MCU those holes ran into slots 6 mm long.
    for layer in "FB":   # what is left of the two outer layers is poured with ground
        r.zone("GND", layer, "GND_" + layer, whole, clearance=0.3)
    # What is left of In2 becomes the 3.3 V plane: every via of that net then reaches it, whatever tracks the
    # router laid for the net. A piece of it that no via reaches is removed when the zone is filled. It stops
    # at y 0.4: a strip north of y 0, under the mouths of the two sockets when the edge is out there, has
    # ground on every layer and no supply.
    south_of_strip = [(0.4, 0.4), (W - 0.4, 0.4)] + whole[2:]
    r.zone("+3V3", "I", "P3V3_I", south_of_strip, clearance=0.2)


def drc(pcb):
    """KiCad's DRC on a board. Returns (violations that are not about silkscreen, unconnected items)."""
    out = pcb + ".drc.json"
    # --all-track-errors: without it KiCad reports only the first error of a track and hides the rest
    subprocess.run([CLI, "pcb", "drc", "--severity-all", "--all-track-errors", "--format", "json", "-o", out, pcb],
                   capture_output=True)
    with open(out) as f:
        d = json.load(f)
    return [v for v in d["violations"] if not v["type"].startswith("silk")], d["unconnected_items"]


def report(pcb, limit=8):
    ox, oy = PLAN["origin"]
    where = lambda i: "%s (%.1f, %.1f)" % (re.sub(r" \[[^\]]*\]", "", i["description"])[:30], i["pos"]["x"] - ox, i["pos"]["y"] - oy)
    bad, open_ = drc(pcb)
    kinds = collections.Counter(v["type"] for v in bad)
    print("KiCad DRC: %d violations %s, %d connections open" % (len(bad), dict(kinds), len(open_)))
    shown = collections.Counter()
    for v in bad:
        if shown[v["type"]] < limit:
            shown[v["type"]] += 1
            print("  %s: %s" % (v["type"], "; ".join(where(i) for i in v["items"][:2])))
    nets = collections.defaultdict(list)
    for u in open_:
        m = re.search(r"\[([^\]]+)\]", u["items"][0]["description"])
        nets[m.group(1) if m else "?"].append(" <-> ".join(where(i) for i in u["items"][:2]))
    for net in sorted(nets, key=lambda n: (-len(nets[n]), n)):
        print("  open %-20s %2d  %s" % (net, len(nets[net]), " | ".join(nets[net][:2])))
    return len(bad), len(open_)


def open_items(pcb):
    """What KiCad's DRC reports as not connected: (net, [(description, x, y, layer)])."""
    ox, oy = PLAN["origin"]
    out = []
    for u in drc(pcb)[1]:
        m = re.search(r"\[([^\]]+)\]", u["items"][0]["description"])
        ends = []
        for i in u["items"][:2]:
            layer = next((v for k, v in KICAD_LAYER.items() if k in i["description"]), None)
            ends.append((i["description"], round(i["pos"]["x"] - ox, 3), round(i["pos"]["y"] - oy, 3), layer))
        out.append((m.group(1) if m else "", ends))
    return out


def grid(pcb, hand):
    """A grid router loaded with a board's pads and this board's limits. hand is the hand-laid data."""
    geo = os.path.join(WORK, "geometry.json")
    freeroute.kicad("extract", pcb, geo)
    r = route_lib.Router(geo, PRO, (W, H), via=VIA)
    for ref in FINE_PITCH:
        r.relax(r.geo["parts"][ref]["box"])
    for box in hand["novia"]:
        r.no_vias(box)
    for area in hand["notrack"]:
        r.no_tracks(area["box"], area["layers"])
    with open(PRO) as f:
        ns = json.load(f)["net_settings"]
    r.width = {c["name"]: c["track_width"] for c in ns["classes"]}
    by_values = {(c["track_width"], c["clearance"]): c["name"] for c in ns["classes"]}
    r.class_of = lambda net: by_values.get(r.net_class(net), "Default")
    for boxes, own in closed_areas():   # nothing foreign in a noise source or near its high-impedance nodes, on any layer
        for net in r.pads:
            if net != r.plane and not _own(net, own):
                for box in boxes:
                    r.keep_out(net, box)
    for net in r.pads:   # round the contacts for an outside module only their own nets, ground included
        if net not in pl.POGO_NETS:
            r.keep_out(net, pl.POGO_ISOLATED, layers="FI")
    for box, layers, home in locals_only(r.geo["pads"]):
        for net in r.pads:
            if net not in home:
                r.keep_out(net, box, layers=layers)
    r.check_hand = False
    return r


def closed_areas():
    """Every area that is closed to other nets on all layers: [(boxes, nets allowed)]."""
    return list(CORES.values()) + [([box], own) for box, own in BLOCKS.values()]


def _own(net, own):
    return any(fnmatch.fnmatchcase(net, p) for p in own)


def _inside(t, boxes, step=0.05):
    """How many mm of a track segment lie inside any of the boxes, by sampling along it."""
    (ax, ay), (bx, by) = t["a"], t["b"]
    length = t.get("length", ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5)
    steps = max(1, int(length / step))
    hits = sum(1 for k in range(steps + 1)
               if any(x0 <= ax + (bx - ax) * k / steps <= x1 and y0 <= ay + (by - ay) * k / steps <= y1
                      for x0, y0, x1, y1 in boxes))
    return length * hits / (steps + 1)


def trespassers(copper):
    """Nets with track or a via inside a noise source that is not theirs: {net: mm of track there}, and the
    nets of RELAY. copper is a listing as freeroute.kicad("tracks") writes it. Copper laid by hand is not
    asked: it is written in manual() and checked on its own with --hand-only."""
    found = collections.Counter()
    for boxes, own in closed_areas():
        for t in copper["tracks"]:
            if not t["locked"] and t["net"] != "GND" and not _own(t["net"], own):
                mm = _inside(t, boxes)
                if mm:
                    found[t["net"]] += mm
        for v in copper["vias"]:
            if not v["locked"] and v["net"] != "GND" and not _own(v["net"], own) and any(
                    x0 <= v["x"] <= x1 and y0 <= v["y"] <= y1 for x0, y0, x1, y1 in boxes):
                found[v["net"]] += 0.0
    for net in RELAY:
        found[net] += 0.0
    return dict(found)


def locals_only(pads):
    """LOCAL_ONLY with the nets that have a pad inside each area: [(box, layers, nets at home there)]."""
    out = []
    for box, layers in LOCAL_ONLY.values():
        home = {p["net"] for p in pads if box[0] <= p["x"] <= box[2] and box[1] <= p["y"] <= box[3]}
        out.append((box, layers, home))
    return out


def misplaced(hand, pads):
    """Tests for one router-laid track or via of an old result: does it lie where the router may lay nothing
    now? Such areas are added or widened between runs. Returns (track test, via test); each takes the item as
    freeroute.kicad("tracks") lists it. Only that item is left out, not its net: a supply net has too much
    copper to lay it all again for one crossing."""
    layer_of = {v: k for k, v in KICAD_LAYER.items()}
    areas = [(a["box"], {layer_of[c] for c in a["layers"]}) for a in hand["notrack"]]
    local = [(box, {layer_of[c] for c in layers}, home) for box, layers, home in locals_only(pads)]
    within = lambda v, b: b[0] <= v["x"] <= b[2] and b[1] <= v["y"] <= b[3]

    def track(t):
        if t["net"] == "GND":
            return False
        if any(t["layer"] in layers and _inside(t, [box]) for box, layers in areas):
            return True
        if any(t["layer"] in layers and t["net"] not in home and _inside(t, [box]) for box, layers, home in local):
            return True
        return t["net"] not in pl.POGO_NETS and t["layer"] != "B.Cu" and bool(_inside(t, [pl.POGO_ISOLATED]))

    smd = [p for p in pads if not p["drill"]]

    def crowds_a_pad(v):
        """The via's copper is nearer than 0.1 mm to a surface pad, its own net's included: no room for solder
        mask between the two, and solder can run off the pad into the hole."""
        for p in smd:
            if abs(p["x"] - v["x"]) > 3 or abs(p["y"] - v["y"]) > 3:
                continue
            gap = min(_gap((v["x"], v["y"]), a, b) for a, b in zip(p["poly"], p["poly"][1:] + p["poly"][:1]))
            if gap - v["d"] / 2 < 0.1:
                return True
        return False

    def via(v):
        if v["net"] in STITCH and crowds_a_pad(v):   # its pad gets a new one, further off, from stitch()
            return True
        if v["net"] == "GND":
            return False
        return (any(within(v, box) for box, _ in areas) or any(within(v, box) for box in hand["novia"])
                or within(v, pl.POGO_ISOLATED) or any(v["net"] not in home and within(v, box) for box, _, home in local))

    return track, via


def to_via_centres(tracks, vias):
    """Short tracks from every track end that lies on a via of its net but off its centre, to the centre.
    A router may end a track 0.3 mm off: the two then touch by a sliver, which KiCad counts as joined."""
    more = []
    near = lambda p, q: abs(p[0] - q[0]) < 0.002 and abs(p[1] - q[1]) < 0.002
    for t in tracks:
        for end in (t["a"], t["b"]):
            for v in vias:
                d = ((v["x"] - end[0]) ** 2 + (v["y"] - end[1]) ** 2) ** 0.5
                if v["net"] != t["net"] or not 0.05 < d <= v["d"] / 2 + t["w"] / 2:
                    continue
                centre = (v["x"], v["y"])
                if any(o["net"] == t["net"] and o["layer"] == t["layer"] and
                       ((near(o["a"], end) and near(o["b"], centre)) or (near(o["b"], end) and near(o["a"], centre)))
                       for o in tracks + more):
                    continue   # that stub is there already
                more.append({"net": t["net"], "layer": t["layer"], "a": list(end), "b": [v["x"], v["y"]], "w": t["w"]})
    return more


def power_first(rec):
    """Lay the power nets of POWER_FIRST on the placed board, after the hand-laid copper and before Freerouting.

    In3 is preferred: it lies between the two ground planes' sides and leaves the outer layers to the parts. The
    result is added to the hand-laid data, so Freerouting and the steps after it treat it as fixed.
    """
    r = grid(PCB, rec.data)
    for t in rec.data["tracks"]:
        r.track(t["net"], t["layer"], [tuple(t["a"]), tuple(t["b"])], t["w"])
    for v in rec.data["vias"]:
        r.via(v["net"], v["x"], v["y"], v["d"], v["drill"])
    r.by_hand = False
    r.via_d, r.via_drill = 0.6, 0.3
    whole = (0, 0, W, H)
    for layer, factor in (("F", 2.0), ("I", 1.6), ("B", 1.3)):
        r.penalty(layer, whole, factor)
    tracks, vias, open_ = len(r.tracks), len(r.vias), []
    for net, tries in POWER_FIRST:
        if r.route(net, list(tries)):
            open_.append(net)
    for t in r.tracks[tracks:]:
        rec.track(t["net"], t["layer"], [t["a"], t["b"]], t["w"])
    for v in r.vias[vias:]:
        rec.via(v["net"], v["x"], v["y"], v["d"], v["drill"])
    print("Power first: %d tracks and %d vias for %d nets, not finished: %s" % (
        len(r.tracks) - tracks, len(r.vias) - vias, len(POWER_FIRST), open_ or "none"), flush=True)


def leftovers(pcb, hand_json, rounds=3):
    """Join what Freerouting left open with the grid router.

    The routed board is loaded as it is. Hand-laid copper stays; what Freerouting laid may be taken up and laid
    again when it is in the way. Signal nets are joined pad to pad. Copper of the ground net that hangs loose is
    taken to a via. The board is written back and checked again, a few times, because a pour can change.
    """
    with open(hand_json) as f:
        hand = json.load(f)
    for n in range(rounds):
        todo = open_items(pcb)
        if not todo and n:
            break
        listing, out = (os.path.join(WORK, name) for name in ("tracks.json", "leftovers.json"))
        freeroute.kicad("tracks", pcb, listing)
        r = grid(pcb, hand)
        with open(listing) as f:
            board = json.load(f)
        seen = set()
        for t in board["tracks"]:
            key = (t["net"], t["layer"], tuple(t["a"]), tuple(t["b"]))
            if key in seen or key[:2] + (key[3], key[2]) in seen:
                continue   # the same segment twice
            seen.add(key)
            r.by_hand = t["locked"]
            r.track(t["net"], KICAD_LAYER[t["layer"]], [tuple(t["a"]), tuple(t["b"])], t["w"])
        for v in board["vias"]:
            r.by_hand = v["locked"]
            r.via(v["net"], v["x"], v["y"], v["d"], v["drill"])
        r.by_hand = False
        before = len(r.tracks), len(r.vias)
        nets = sorted({net for net, _ in todo if net and net != r.plane})

        def tries(net):   # the class width first, then narrower
            wide = r.width[r.class_of(net)]
            return sorted({wide, min(wide, 0.25), 0.15}, reverse=True)

        power = [net for net in r.pads if tries(net)[0] > 0.25]
        # Look for the way through the fewest tracks, not the shortest way, and take up two nets at most for one
        # connection. With six allowed and no way back, one open connection grew into 57 on this board.
        r.soft_cost = 80.0
        mended = {net: r.mend(net) for net in nets}   # ends that stop a hair short of a pad: no routing needed
        if any(mended.values()):
            print("  track ends joined to the copper they stopped short of: %s" % {n: k for n, k in mended.items() if k}, flush=True)
        r.route_all(nets, tries, log=lambda text: print(text, flush=True), spare=[r.plane] + power, most=2)
        # Ground: first every ground pad that reaches no via gets one. Then the pieces of the pours that still
        # have none: a piece that touches a pad hangs loose with it, and KiCad does not say where.
        vias_before = len(r.vias)
        helpless = r.ground()
        if helpless:   # what is left gets a longer search with a track of the smallest width
            helpless = r.ground(reach=90, width=0.15)
        # Then a via close to every pad of the two nets that have a plane: ground on In1, 3.3 V on In2. Being
        # joined somewhere is not enough for a decoupling capacitor.
        for net in STITCH:
            total = 0
            for _ in range(4):   # again until it adds nothing: a via for one pad can open a nearer way for another
                made, far = r.stitch(net)
                total += made
                if not made:
                    break
            print("  %s: %d vias added beside pads; no place for one within reach at %s" % (
                net, total, ["%s.%s" % f for f in far] or "none"), flush=True)
        pieces = os.path.join(WORK, "islands.json")
        freeroute.kicad("islands", pcb, r.plane, pieces)
        with open(pieces) as f:
            for piece in json.load(f):
                r.via_inside(piece["poly"])
        grounded = len(r.vias) - vias_before
        # Tracks the autorouter laid narrower than their class get the width back wherever there is room.
        wider = sum(r.widen(net, WIDEN[r.class_of(net)]) for net in r.pads if r.class_of(net) in WIDEN)
        for t in r.tracks:
            t["hand"] = bool(t.get("hand"))
        with open(out, "w") as f:
            json.dump({"tracks": r.tracks, "vias": r.vias, "zones": [dict(z) for z in hand["zones"]]}, f)
        freeroute.kicad("apply", pcb, out)
        left = [(net, k) for net, k in r.failed if net in nets]
        print("Grid router, round %d: %d nets tried, %d not joined %s; %d ground vias added, %d ground pads without one %s; "
              "%d tracks and %d vias more; %.0f mm of narrow track widened" % (
                  n + 1, len(nets), len(left), [net for net, _ in left], grounded, helpless,
                  ["%s.%s" % h for h in r.helpless], len(r.tracks) - before[0], len(r.vias) - before[1], wider), flush=True)


# DRC findings that mean a carried-over track or via no longer fits the board.
MISFITS = ("clearance", "hole_clearance", "shorting_items", "tracks_crossing", "items_not_allowed",
           "copper_edge_clearance", "hole_to_hole", "drill_out_of_range", "annular_width")


def carry_over(routed, hand_json, old_json, rounds=10):
    """Start from the copper of an earlier routing result instead of a Freerouting run.

    For a small change to the placement: a full run gives a new board every time and may not finish at all,
    while most of the old copper still fits. old_json is the tracks.json of the earlier result. The hand-laid
    copper is taken from this script as it is now; of the old result everything a router laid is put on the
    board with it. KiCad's DRC then says what no longer fits (a track across a new hole, a via in a new
    keep-out), and those tracks and vias are deleted, until it finds no more. A net with copper inside a
    noise source that is not its own, see trespassers(), is left out as a whole. The connections this leaves
    open, and the ones that are new, are left to leftovers().
    """
    with open(hand_json) as f:
        hand = json.load(f)
    with open(old_json) as f:
        old = json.load(f)
    tracks = [dict(t, hand=True) for t in hand["tracks"]]
    vias = [dict(v, hand=True) for v in hand["vias"]]
    fixed = {(v["net"], round(v["x"], 2), round(v["y"], 2)) for v in vias}
    # A net that a router took through a noise source that is not its own is not carried over at all: the
    # grid router lays it again, and it knows the closed areas.
    again = trespassers(old)
    if again:
        print("not carried over, they cross a closed area and are laid again: %s" % {n: round(v, 1) for n, v in sorted(again.items())})
    geo = os.path.join(WORK, "geometry.json")
    freeroute.kicad("extract", routed, geo)
    with open(geo) as f:
        bad_track, bad_via = misplaced(hand, json.load(f)["pads"])
    left_out = collections.Counter()
    # An old track that lies wholly on a hand-laid one of the same net is not put on the board a second time.
    # That happens when a path the router once found has since been written into manual().
    covered = lambda t, layer: any(h["net"] == t["net"] and h["layer"] == layer and h["w"] >= t["w"] - 0.001 and
                                   _gap(t["a"], h["a"], h["b"]) < 0.002 and _gap(t["b"], h["a"], h["b"]) < 0.002
                                   for h in hand["tracks"])
    twice = set()   # the same segment listed a second time is not put on the board a second time
    for t in old["tracks"]:
        if not t["locked"] and t["net"] not in again and not covered(t, KICAD_LAYER[t["layer"]]):
            ends = tuple(sorted((tuple(round(c, 3) for c in t["a"]), tuple(round(c, 3) for c in t["b"]))))
            if (t["net"], t["layer"], ends) in twice:
                continue
            twice.add((t["net"], t["layer"], ends))
            if bad_track(t):
                left_out[t["net"]] += 1
            else:
                tracks.append({"net": t["net"], "layer": KICAD_LAYER[t["layer"]], "a": t["a"], "b": t["b"], "w": t["w"]})
    for v in old["vias"]:
        if not v["locked"] and v["net"] not in again and (v["net"], round(v["x"], 2), round(v["y"], 2)) not in fixed:
            if bad_via(v):
                left_out[v["net"]] += 1
            else:
                vias.append({"net": v["net"], "x": v["x"], "y": v["y"], "d": v["d"], "drill": v["drill"]})
    if left_out:
        print("left out, they lie where the router may lay nothing now: %s" % dict(sorted(left_out.items())))
    stubs = to_via_centres(tracks[len(hand["tracks"]):], vias)
    if stubs:
        print("track ends joined to the centre of their via: %s" % sorted({t["net"] for t in stubs}))
        tracks += stubs
    carried, ids_json = os.path.join(WORK, "carried.json"), os.path.join(WORK, "misfits.json")
    with open(carried, "w") as f:
        json.dump({"tracks": tracks, "vias": vias, "zones": hand["zones"]}, f)
    print("carry over: %d tracks and %d vias from %s, %d and %d laid by hand" % (
        len(tracks) - len(hand["tracks"]), len(vias) - len(hand["vias"]), old_json, len(hand["tracks"]), len(hand["vias"])))
    print(freeroute.kicad("apply", routed, carried), flush=True)
    for _ in range(rounds):
        ids = sorted({i["uuid"] for v in drc(routed)[0] if v["type"] in MISFITS for i in v["items"]})
        if not ids:
            break
        with open(ids_json, "w") as f:
            json.dump(ids, f)
        done = freeroute.kicad("delete", routed, ids_json)
        print(done, flush=True)
        if not int(re.search(r"\d+", done).group()):
            break   # what is left is not a track or via of the old result


def prune(pcb, rounds=12):
    """Delete what the routers left dangling: vias on one layer only and track stubs that end nowhere.

    Taking a stub away can leave the next segment dangling, so it is repeated until nothing changes.
    """
    ids_json, total = os.path.join(WORK, "dangling.json"), 0
    for _ in range(rounds):
        ids = [i["uuid"] for v in drc(pcb)[0] if v["type"] in ("via_dangling", "track_dangling") for i in v["items"][:1]]
        if not ids:
            break
        with open(ids_json, "w") as f:
            json.dump(ids, f)
        done = sum(int(n) for n in re.findall(r"\d+", freeroute.kicad("prune", pcb, ids_json)))
        total += done
        if not done:
            break
    print("Dangling vias and track ends deleted or cut back: %d" % total)


def touch_up(pcb):
    """Move the corners listed in TOUCH_UP."""
    if TOUCH_UP:
        moves = os.path.join(WORK, "moves.json")
        with open(moves, "w") as f:
            json.dump(TOUCH_UP, f)
        print(freeroute.kicad("move", pcb, moves), flush=True)


def widths(pcb):
    """Tracks that are narrower than their net class. The router falls back to 0.15 mm when a net cannot be
    routed at its class width; on a power net that has to be looked at."""
    out = os.path.join(WORK, "tracks.json")
    freeroute.kicad("tracks", pcb, out)
    with open(out) as f:
        data = json.load(f)
    with open(os.path.join(ROOT, NAME + ".kicad_pro")) as f:
        want = {c["name"]: c["track_width"] for c in json.load(f)["net_settings"]["classes"]}
    thin = collections.defaultdict(lambda: [0.0, 9.9, 0.0])   # (net, class): narrow length, narrowest, whole length
    for t in data["tracks"]:
        cls = t["class"].split(",")[0]
        entry = thin[(t["net"], cls)]
        entry[2] += t["length"]
        if not t["locked"] and t["w"] < want.get(cls, want["Default"]) - 0.001:
            entry[0] += t["length"]
            entry[1] = min(entry[1], t["w"])
    rows = sorted((k, v) for k, v in thin.items() if v[0] > 0)
    print("Tracks narrower than their net class: %d nets" % len(rows))
    for (net, cls), (short, least, whole) in rows:
        print("  %-18s %-10s %.1f of %.1f mm at %.2f mm, class width %.2f" % (net, cls, short, whole, least, want.get(cls, want["Default"])))
    print("Vias: %d" % len(data["vias"]), dict(collections.Counter("%.2f/%.2f" % (v["d"], v["drill"]) for v in data["vias"])))
    return len(rows)


def _gap(p, a, b):
    """Distance from point p to the segment a-b."""
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    k = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy))) if (dx or dy) else 0.0
    return ((ax + k * dx - px) ** 2 + (ay + k * dy - py) ** 2) ** 0.5


def foreign(pcb):
    """What KiCad's DRC does not ask: which nets cross a noise source that is not theirs.

    Lists, for each area of CORES and each block of BLOCKS, the nets that have track inside it and are not on
    its list, with the length, and their vias there. Every layer counts. For the blocks the top layer and the
    two layers behind the ground plane are listed apart, because a line among the parts is the worse of the
    two. Returns the number of findings; a clean board has none.
    """
    out = os.path.join(WORK, "tracks.json")
    freeroute.kicad("tracks", pcb, out)
    with open(out) as f:
        data = json.load(f)
    found = 0
    stray = lambda net, own: net != "GND" and not _own(net, own)
    for name, (boxes, own) in CORES.items():
        hits = collections.Counter()
        for t in data["tracks"]:
            if stray(t["net"], own):
                mm = _inside(t, boxes, 0.1)
                if mm:
                    hits["%s on %s" % (t["net"], t["layer"])] += mm
        found += len(hits)
        print("%s: other nets near its high-impedance nodes, any layer, mm: %s" % (
            name, {n: round(v, 1) for n, v in sorted(hits.items())} or "none"))
    for name, (box, own) in BLOCKS.items():
        hits = {"F.Cu": collections.Counter(), "below": collections.Counter()}
        for t in data["tracks"]:
            if stray(t["net"], own):
                mm = _inside(t, [box])
                if mm:
                    hits["F.Cu" if t["layer"] == "F.Cu" else "below"][t["net"]] += mm
        top = {n: round(v, 2) for n, v in sorted(hits["F.Cu"].items())}
        low = {n: round(v, 2) for n, v in sorted(hits["below"].items())}
        x0, y0, x1, y1 = box
        vias = sorted({v["net"] for v in data["vias"] if stray(v["net"], own) and x0 <= v["x"] <= x1 and y0 <= v["y"] <= y1})
        found += len(top) + len(low) + len(vias)
        print("%s: other nets on the top layer inside its area, mm: %s" % (name, top or "none"))
        print("%s: other nets under it on In2 or B, mm: %s" % (name, low or "none"))
        print("%s: vias of other nets inside its area: %s" % (name, vias or "none"))
    return found


def put_on_board(routed):
    """Replace the board with the routed copy and say so in its title block."""
    with open(routed) as f:
        text = f.read()
    text = re.sub(r'\(rev "[^"]*"\)', '(rev "%s routed, four layers, 70 x %g mm, %g over the lip under J6")' % (pl.REVISION, H - NORTH, PLAN["south"] - NORTH), text, count=1)
    text = re.sub(r'\(comment 1 "[^"]*"\)',
                  '(comment 1 "Routed by tools/route_board.py: core regulator and boost switch node by hand, Freerouting 2.5.0, grid router. Reviewed 2026-11-28 by model reviewers that did not have the design conversation, not by a person. Not built.")',
                  text, count=1)
    with open(PCB, "w") as f:
        f.write(text)
    print("Copied the result to", PCB)
    # The report beside the board has to be this board's. Until 2026-11-12 nothing rewrote it, and the one lying
    # there was a day old and listed two clearance errors of an earlier attempt.
    bad, open_ = drc(PCB)
    print("DRC report beside it rewritten: %d violations that are not about silkscreen, %d connections open" % (len(bad), len(open_)))


def variants(count, passes):
    """Run count copies of this script side by side, each in its own folder with its own entry of VARIANTS,
    and copy the best result, fewest open connections first, then fewest DRC violations, then fewest nets
    across a noise source, to routing/. Those nets are laid again by a run with --carry-over."""
    runs = []
    for k in range(1, count + 1):
        work = os.path.join(WORK, "v%d" % k)
        shutil.rmtree(work, ignore_errors=True)
        os.makedirs(work)
        env = dict(os.environ, ROUTE_WORK=work, ROUTE_VARIANT="%d,%d" % VARIANTS[(k - 1) % len(VARIANTS)])
        log = open(os.path.join(work, "run.log"), "w")
        runs.append((k, work, subprocess.Popen([sys.executable, "-B", os.path.abspath(__file__), "--passes", str(passes)],
                                               env=env, stdout=log, stderr=subprocess.STDOUT)))
    results = []
    for k, work, p in runs:
        p.wait()
        try:
            with open(os.path.join(work, "result.json")) as f:
                res = json.load(f)
        except OSError:
            print("variant %d failed, see %s" % (k, os.path.join(work, "run.log")))
            continue
        results.append((res["open"], res["violations"], res.get("strays", 0), k, work))
        print("variant %d (rounding um, neck um: %s): %d connections open, %d DRC violations, %d nets across a noise source" % (
            k, res["variant"], res["open"], res["violations"], res.get("strays", 0)))
    if not results:
        raise SystemExit("No variant finished.")
    open_, bad, strays, k, work = min(results)
    for name in os.listdir(work):
        src = os.path.join(work, name)
        if os.path.isfile(src):
            shutil.copy(src, os.path.join(WORK, name))
    print("Kept variant %d: %d connections open, %d DRC violations. Its files are in %s" % (k, open_, bad, WORK))
    with open(os.path.join(work, "run.log")) as f:
        print(f.read())
    return open_, bad


def main():
    passes = int(sys.argv[sys.argv.index("--passes") + 1]) if "--passes" in sys.argv else 40
    if "--variants" in sys.argv:
        os.makedirs(WORK, exist_ok=True)
        open_, bad = variants(int(sys.argv[sys.argv.index("--variants") + 1]), passes)
        if "--apply" in sys.argv:
            put_on_board(os.path.join(WORK, "routed.kicad_pcb"))
        return 1 if bad or open_ else 0
    os.makedirs(WORK, exist_ok=True)
    hand = os.path.join(WORK, "hand.json")
    r = freeroute.Recorder(via=VIA)
    manual(r)
    pours(r)
    if POWER_FIRST:
        power_first(r)
    r.save(hand)
    routed = os.path.join(WORK, "routed.kicad_pcb")
    for ext in (".kicad_pro", ".kicad_dru"):
        shutil.copy(os.path.join(ROOT, NAME + ext), os.path.join(WORK, "routed" + ext))
    with open(os.path.join(ROOT, "fp-lib-table")) as f:   # the copy lies one folder deeper than the board
        table = f.read().replace("${KIPRJMOD}", ROOT)
    with open(os.path.join(WORK, "fp-lib-table"), "w") as f:
        f.write(table)
    if "--leftovers-only" in sys.argv:   # carry on from the board the last run left in the work folder
        leftovers(routed, hand)
        prune(routed)
        touch_up(routed)
        report(routed)
        widths(routed)
        return 0
    carried = sys.argv[sys.argv.index("--carry-over") + 1] if "--carry-over" in sys.argv else None
    if carried:                     # the copper of an earlier result, see carry_over()
        sessions = ["carried"]
    elif "--hand-only" in sys.argv:   # only the hand-laid copper and the zones, to check them on their own
        sessions = []
    elif "--reuse" in sys.argv:     # the sessions of the last Freerouting run, with the steps after it done again
        sessions = [os.path.join(WORK, name) for name in ("signals.ses", "ground.ses")]
    else:
        um, neck = (VARIANT or DEFAULT).split(",")
        rounding = int(um) / 1000.0
        options = tuple(o for o in freeroute.OPTIONS if "neck_width_um" not in o) + ("--router.neck_width_um=" + neck,)
        sessions = freeroute.route(PCB, hand, WORK, ignore=HAND_ROUTED, first=ROUTE_FIRST, passes=passes, layers=ROUTABLE,
                                   options=options, rounding=rounding)
    shutil.copy(PCB, routed)
    if carried:
        carry_over(routed, hand, carried)
    else:
        print(freeroute.finish(routed, hand, sessions), flush=True)
    if sessions and "--no-leftovers" not in sys.argv:
        for again in range(3):
            leftovers(routed, hand)
            prune(routed)
            # Pruning can take a whole connection away again: a track the grid router ended beside a pad or a
            # centre line, not on it, is a dangling end for KiCad. Then the connection is laid once more.
            if not drc(routed)[1]:
                break
            print("connections open after pruning: once more", flush=True)
        touch_up(routed)
    bad, open_ = report(routed)
    widths(routed)
    strays = foreign(routed)
    freeroute.kicad("extract", routed, os.path.join(WORK, "geometry.json"))   # of this board, for check_power.py
    weak = subprocess.run([sys.executable, "-B", os.path.join(HERE, "check_power.py"), os.path.join(WORK, "tracks.json"),
                           os.path.join(WORK, "geometry.json")]).returncode
    with open(os.path.join(WORK, "result.json"), "w") as f:
        json.dump({"violations": bad, "open": open_, "strays": strays, "weak_supply": weak, "variant": VARIANT or DEFAULT}, f)
    if "--apply" in sys.argv:
        put_on_board(routed)
    elif not bad and not open_ and not strays and not weak:
        print("Clean. Run again with --apply to put it on the board.")
    elif not bad and not open_ and strays:
        print("DRC is clean, but %d nets cross a noise source: run again with --carry-over %s to have them laid again."
              % (strays, os.path.join(WORK, "tracks.json")))
    elif not bad and not open_:
        print("DRC is clean, but check_power.py is not content, see above.")
    return 1 if bad or open_ or strays or weak else 0


if __name__ == "__main__":
    sys.exit(main())
