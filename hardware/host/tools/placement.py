"""Where every part of the host board sits. Plain data: generate_board.py, route_board.py and the plots read it.

Coordinates are footprint origins in mm, seen from the component side: x from the west edge, y from the
north edge (see NORTH). Rotation is in degrees, counter-clockwise as KiCad shows it. A fourth entry "B" puts a
part on the other side; it is given as it would sit on the component side and is then mirrored left to right.

The board is the size of the finished device. The component side is the back of the device: every part
that a machine places is there, with the test pads beside the circuits they belong to. The other side is
the front: the display lies on it face out, with the two buttons in the ears below it. Seen from the
front, left and right are the other way round.

  top band      the two USB-C sockets, opening north, and the mounting holes
  under it      supply (west), ORing and USB switches (middle), FW port logic (east)
  left column   QSPI test pads, TRNG B, TRNG C
  middle        the MCU, with the display connector J5 south of it
  right column  TRNG A: amplifier north, noise source in the middle, boost converter south
  ears          west: the end of TRNG C and the debug headers. East: the pogo input, and at the south edge
                J6, the magnetic connector an external module snaps onto from the south. The display's
                FPC comes round the edge of the notch between the ears and goes north into J5.
"""
W, H = 70.0, 65.0      # the east and the south edge; the west edge is x 0
# The north edge, at y 0. The shells of the two USB-C sockets stand USB_SHELL_OUT past it (see J1_Y). The
# tools take the edge from here and work with it anywhere at or north of y 0: on 2026-11-28 it was at -1.4,
# on the shell fronts, for one day (revision A4). The board is W by H - NORTH.
NORTH = 0.0
# Printed on the front and written into the title block. A3 was the routed board, 70 x 65 mm. A4 had the
# north edge 1.4 mm further out, on the shell fronts (70 x 66.4 mm), and the changes of the review of
# 2026-11-28. A5 is A4 with the edge back at y 0. A6 was A5 with the north side of the FPC notch 0.5 mm
# further north (2026-11-30; given up after its review). A7 has the notch as on A5, the display 0.5 mm
# further south instead, and no copper on the top layer under the bare contacts of the display's cable.
# A8 is A7 with larger buttons: 6 x 6 mm switches on lands that take the common makes, 1 mm further from
# the notch and 0.8 mm further south (the user's choice of 2026-12-05). A9 is A8 with J6 1.5 mm further
# south, so that its face stands out of the enclosure's wall (the user's choice of 2026-12-05); it was never
# ordered. A10 is A9 with a lip of the board under J6 (POGO_LIP), so that the connector lies flat on the
# board by itself while it is soldered (the user's choice of 2026-12-05, from pogo-edge-options.png).
# A11 is A10 with the logo on the display side's silkscreen (LOGO; asked for by the user on 2026-12-06):
# copper, holes, outline, parts and the component side's silkscreen are those of A10.
REVISION, DATE = "A11", "2026-12-06"
RADIUS = 2.0           # outer corners
NOTCH = (29.0, 52.5, 41.0, 65.0)   # cut out of the south edge for the FPC; its north side is a board edge
NOTCH_RADIUS = 1.0

# LS027B7DH01, Sharp drawing LD-28305A: module 62.8 x 42.82 mm, FPC centred on the active area,
# 31.4 mm from the left edge, 9.47 mm wide at its root. Its length is not dimensioned: 13.63 mm was my reading
# of that drawing, 13.78 mm is scaled off the drawing of LCP-2110015A (tools/plot_fpc.py).
# The display is on the other side of the board. Its glass ends 1.98 mm north of the notch edge (2.47 mm on
# Adafruit's board for this display) and starts 1.27 mm south of the sockets' rear stakes. Until A6 it was
# 0.5 mm further north; it is stuck on after its cable is in J5 and can be put where the cable lets it.
DISPLAY = (3.6, 7.7, 66.4, 50.52)
FPC_X = (DISPLAY[0] + DISPLAY[2]) / 2
# FPC length, worked out on 2026-11-30 and reviewed (tools/plot_fpc.py, LAYOUT.md section 6; the numbers are
# there and not repeated here: they were wrong twice). J5 has not moved since A5: its mouth, which is the
# face of its housing, is at y 47.0, 5.5 mm from the notch's edge (5.77 mm on Adafruit's board, 5.85 mm on
# Beepy's). The cable's way was shortened on A7 by moving the display 0.5 mm south, the user's choice of
# 2026-12-05: moving the notch's edge north instead (A6) left the part of the cable that Sharp allows to be
# bent only 0.1 to 0.8 mm past the edge on the component side; with the edge here it is 0.6 to 1.3 mm.
J5_MOUTH = 47.0
assert abs(NOTCH[1] - J5_MOUTH - 5.5) < 1e-9
FPC = (FPC_X - 4.74, J5_MOUTH + 0.4, FPC_X + 4.74, NOTCH[1])   # the FPC on the component side, south of J5
# The cable's contacts are bare for 3.5 mm from its tip (Sharp LCP-2110015A) and J5 is made for a cable with
# 1.5 mm (Hirose): with the tip 2.0 to 2.7 mm inside J5, 0.8 to 1.5 mm of bare contacts lie outside its mouth,
# facing the board. No copper on the top layer under them, so that only solder mask and bare laminate are
# there: the ten contacts are 4.8 mm wide, the box has 0.6 mm on each side and 0.5 mm at the south end.
# Found by the review of 2026-11-30; until then the ground pour lay there under the solder mask.
FPC_BARE = (FPC_X - 3.0, J5_MOUTH, FPC_X + 3.0, J5_MOUTH + 2.0)

# The two buttons: this far east and west of the middle of the display, and this far south.
BUTTON_DX, BUTTON_Y = 10.0, 57.0

# The shell of each USB-C socket stands USB_SHELL_OUT past the north edge. The user's rule, from boards that
# were built (the pitfalls notes, section 2): the shell of an edge connector must stand out past the
# edge, or the plug's overmould stops on the case before the plug is home. 1.4 mm is the user's figure from
# an earlier board of the user's (2026-11-13): the socket mouth is then level with the outside of a case wall of
# 1.2 to 1.5 mm. GCT's drawing of the USB4105 has "PCB Edge" on the shell front instead; that was tried on
# 2026-11-28 and taken back the next day. The shell front is 3.4 mm from the origin of the USB4125
# footprint and 3.675 mm from that of the USB4105. The slots of the front stakes end 0.5 mm (USB4105) and
# 0.6 mm (USB4125) from the edge. A mated plug's overmould stops 1.85 mm outside the shell front, 3.25 mm
# outside the edge.
USB_SHELL_OUT = 1.4
J1_X, J2_X = 26.0, 44.0
J1_Y, J2_Y = NORTH + 3.4 - USB_SHELL_OUT, NORTH + 3.675 - USB_SHELL_OUT

MX, MY = 33.5, 30.8   # centre of the RP2354A

# J6, the magnetic pogo connector for an external module, in the east ear, facing out of the south edge.
# A module lies south of the board, in the same plane, with the mating half on its own edge. The mating face
# is 5.65 mm from the footprint's origin (its hole row) and stands POGO_OUT past the board edge, so that the
# two faces meet before the two enclosures do: the south wall of the enclosure is 0.3 mm from the board and
# 1.2 mm thick (hardware/enclosure/case_params.py), and the face stands 0.3 mm out of it. The user's rule
# for connectors at an edge, as for the two USB-C sockets. 0.3 until A8: that was for two bare boards, and
# in the enclosure the face lay 1.2 mm inside the wall, where a module in a case of its own cannot reach.
POGO_X = 52.5
POGO_OUT = 1.8
POGO_FACE = 5.65
J6_Y = round(H + POGO_OUT - POGO_FACE, 3)
# Under J6 the board reaches POGO_LIP further south: a lip as wide as the connector's housing (13.2 mm; its
# side tabs lie north of the edge). Without it 1.8 of the housing's 4.0 mm hung past the edge with the
# magnets at that end, and JLCPCB solders the part without anybody holding it: in its 1.0 mm holes a 0.7 mm
# tail can lean about 10 degrees. The lip stops 0.3 mm inside the enclosure's outer face (the outline is
# +-0.2 mm and the lip must not stand out of the case), so the housing overhangs it by 0.6 mm. It carries
# no copper: the pours, the router and POGO_ISOLATED all end at y H. Its corners are rounded with
# LIP_RADIUS; the two at its root are inside corners, which a router bit cannot make sharp.
POGO_LIP = 1.2
POGO_LIP_X = (round(POGO_X - 6.6, 3), round(POGO_X + 6.6, 3))
LIP_RADIUS = 0.5
SOUTH = H + POGO_LIP    # the southernmost point of the outline; the manufacturing files count y from here
# The outline as corners (x, y, radius), clockwise seen from the component side.
OUTLINE = [(0, NORTH, RADIUS), (W, NORTH, RADIUS), (W, H, RADIUS),
           (POGO_LIP_X[1], H, LIP_RADIUS), (POGO_LIP_X[1], SOUTH, LIP_RADIUS),
           (POGO_LIP_X[0], SOUTH, LIP_RADIUS), (POGO_LIP_X[0], H, LIP_RADIUS),
           (NOTCH[2], H, NOTCH_RADIUS), (NOTCH[2], NOTCH[1], NOTCH_RADIUS),
           (NOTCH[0], NOTCH[1], NOTCH_RADIUS), (NOTCH[0], H, NOTCH_RADIUS), (0, H, RADIUS)]
B = "B"


def m(dx, dy, rot=0):
    """A position relative to the MCU, which sits at 0 degrees with pin 1 at its top-left corner."""
    return (round(MX + dx, 3), round(MY + dy, 3), rot)


# The three noise sources keep the arrangement of the first, larger board (2026-11-27, 100 x 80 mm), which
# was routed and checked. Each is moved as one piece; route_board.py moves its hand-laid copper the same way.
def trng_a(x, y, rot=None):
    """From the first board's coordinates to this one's: TRNG A turned a quarter clockwise into the east
    column, so that what was its north edge lies along the east edge of the board."""
    p = (round(116.7 - y, 4), round(x - 50.2, 4))
    return p if rot is None else p + ((rot + 270) % 360,)


def trng_b(x, y, rot=None):
    p = (round(x, 4), round(y - 30.7, 4))
    return p if rot is None else p + (rot,)


def trng_c(x, y, rot=None):
    p = (round(x - 40.0, 4), round(y - 1.1, 4))
    return p if rot is None else p + (rot,)


_A = {  # first-board positions
    "L2": (95.0, 51.4, 180), "U12": (95.0, 56.0, 0), "C38": (98.75, 54.6, 270), "D2": (90.4, 53.6, 270),
    "C39": (90.6, 49.2, 0), "R26": (96.0, 59.4, 0),
    "R25": (91.0, 58.0, 180), "R24": (91.0, 59.7, 0), "C40": (91.0, 61.4, 0),
    "R42": (91.0, 63.3, 0), "R43": (94.4, 63.3, 0), "TP16": (87.8, 62.6, 0),
    "R27": (87.6, 51.9, 180), "C41": (87.1, 49.8, 0), "R28": (83.7, 49.6, 180), "C42": (83.5, 51.8, 0),
    "R29": (82.9, 53.7, 180), "R30": (82.9, 55.4, 0), "R31": (82.9, 57.1, 0),
    "D3": (86.5, 55.2, 180), "Q3": (86.5, 58.8, 0),
    "C43": (79.6, 55.4, 180), "R32": (76.3, 55.4, 180), "R33": (76.3, 53.7, 0),
    "R34": (76.3, 52.0, 0), "R35": (79.5, 52.0, 0), "C44": (79.5, 53.7, 0),
    "U13": (70.7, 56.0, 180),
    "R36": (75.9, 57.75, 90), "R37": (78.7, 57.0, 0), "C46": (78.7, 58.7, 180),
    "R38": (68.6, 51.6, 180), "R39": (68.6, 49.9, 0), "C47": (71.8, 49.7, 0),
    "R41": (68.6, 48.2, 180), "TP18": (72.2, 51.8, 0),
    "R40": (71.0, 60.4, 180), "TP17": (73.9, 60.6, 0),
    "C45": (67.6, 60.3, 270), "R11": (67.6, 63.6, 90), "C11": (70.4, 62.9, 0),
}
_B = {
    "U14": (12.5, 59.0, 0), "U15": (12.5, 68.5, 0),
    "R44": (7.4, 57.7, 270), "R45": (7.4, 61.0, 270), "R48": (4.4, 57.0, 180), "TP19": (5.0, 59.6, 0),
    "U16": (4.2, 64.6, 180), "C52": (8.0, 64.6, 0), "R50": (5.6, 68.0, 0), "C51": (2.0, 68.4, 270),
    "R52": (2.0, 60.6, 90),
    "R46": (17.6, 59.0, 270), "R47": (19.4, 59.0, 90), "R49": (18.6, 55.9, 90), "TP20": (22.6, 60.2, 0),
    "U17": (19.9, 65.4, 0), "C54": (16.0, 64.0, 0), "C53": (20.0, 62.0, 180), "R51": (19.9, 68.8, 180),
    "R53": (23.4, 66.4, 270),
    "C49": (14.2, 55.0, 180), "C50": (12.4, 63.0, 180),
    "R54": (8.4, 73.0, 0), "C55": (11.8, 73.0, 0), "R55": (15.2, 73.0, 0),
    "R12": (7.8, 54.6, 0), "C12": (11.0, 54.6, 0),
}
_C = {
    "U18": (51.4, 53.0, 0), "C57": (47.6, 53.0, 180), "R56": (48.4, 55.6, 180), "C56": (52.6, 50.4, 0),
    "R57": (55.1, 55.6, 0), "TP21": (55.6, 52.6, 0), "R13": (49.2, 48.7, 0), "C13": (52.4, 48.7, 0),
}

PLACE = {
    # PWR socket and the supply. ORing between the two sockets, 3.3 V regulators to the west.
    "POWER": {
        "J1": (J1_X, J1_Y, 180),
        "R1": (18.8, 2.0, 0), "R2": (18.8, 3.7, 0), "R3": (18.8, 5.4, 0), "C1": (15.4, 5.4, 0), "TP1": (15.6, 2.8, 0),
        "TP7": (12.2, 2.8, 0),
        # The power mux between the two sockets, turned so that its two inputs face them: IN1 (PWR) at its
        # north-west, IN2 (FW) at its north-east, the two output pads south of those. Each overvoltage divider
        # stands on its inlet's side; current-limit resistor and soft-start capacitor south of the part.
        "U1": (35.0, 9.2, 180),
        "R7": (31.9, 7.4, 0), "R8": (34.2, 5.9, 90), "R60": (38.2, 7.9, 180), "R61": (35.8, 5.9, 90),
        "R62": (34.1, 12.5, 270), "C62": (35.9, 12.5, 270),
        "TP3": (30.8, 10.2, 0), "R9": (30.9, 12.3, 180), "C3": (27.4, 12.3, 180),
        "U3": (10.0, 12.6, 180), "C4": (16.6, 9.6, 0), "C5": (16.6, 12.6, 0), "TP4": (3.6, 10.0, 0),
        "U4": (21.5, 15.2, 0), "C6": (21.4, 12.5, 0), "C7": (25.6, 14.25, 0), "TP5": (25.4, 16.4, 0),
        # The display supply sits beside the display connector.
        "U5": (43.0, 47.6, 0), "C8": (43.6, 44.6, 0), "C10": (41.3, 50.6, 0), "C9": (44.5, 50.6, 0),
        "R10": (47.4, 46.9, 0), "TP6": (47.2, 49.4, 0),
        # The supply monitor is at the MCU's ADC pins.
        "R14": m(10.4, -4.8), "R15": m(10.4, -3.2), "C14": m(10.4, -1.6),
        # One RC per noise source, each at its block.
        "R11": trng_a(*_A["R11"]), "C11": trng_a(*_A["C11"]),
        "R12": trng_b(*_B["R12"]), "C12": trng_b(*_B["C12"]),
        "R13": trng_c(*_C["R13"]), "C13": trng_c(*_C["C13"]),
    },
    # FW socket, its data path down to the MCU, and the detect, reset and strap logic.
    "FW": {
        "J2": (J2_X, J2_Y, 180),
        "R4": (51.2, 2.0, 0), "R5": (51.2, 3.7, 0), "R6": (51.2, 5.4, 0), "C2": (54.6, 5.4, 0), "TP2": (54.6, 2.8, 0),
        "U6": (44.0, 8.6, 0),
        "U7": (31.0, 17.6, 90), "U8": (36.2, 17.6, 90), "C20": (28.0, 16.6, 270), "C21": (33.6, 16.6, 270),
        "R16": (47.4, 8.4, 0), "C15": (47.4, 10.1, 180), "U9": (51.8, 9.2, 0), "C16": (51.8, 12.0, 0),
        # D6 clamps the sense node of the FW detector and stands right under its capacitor C15. R63 is in
        # series with C18 and stands west of it, where the line of FW_PRESENT arrives; south of the line of
        # TRNGA_ADC_X121, which runs east along y 15.2.
        "D6": (47.6, 12.95, 0), "R63": (45.4, 16.3, 0),
        "U10": (57.2, 9.2, 0), "C17": (57.2, 12.0, 0), "TP8": (61.0, 8.8, 0),
        # In the strip between the MCU and TRNG A: reset pulse (C18, R17, D1, Q2) and boot strap (R18, C19, Q1).
        "C18": (48.5, 16.0, 0), "R17": (48.5, 17.7, 0), "D1": (48.5, 20.4, 0), "Q2": (48.5, 24.2, 0),
        "R18": (48.5, 27.0, 0), "C19": (48.5, 28.7, 0), "Q1": (48.5, 31.4, 0),
        "R19": (5.4, 19.6, 0),
        "R20": m(-1.7, -7.8, 270), "R21": m(-0.1, -7.8, 270),
    },
    # The regulator parts C22, C23, L1, R22, C24 are where Raspberry Pi's minimal design has them.
    "MCU": {
        "U11": m(0, 0),
        "C22": m(2.0, -4.61), "C23": m(2.0, -5.55), "L1": m(2.0, -7.2), "R22": m(4.2, -6.9, 270), "C24": m(4.2, -5.05, 270),
        "C25": m(-3.6, -7.8, 90),
        "C26": m(-6.6, -3.4, 180), "C33": m(-6.6, -1.0, 180), "C27": m(-6.6, 1.4, 180),
        "C28": m(-5.0, 5.2, 180), "R23": m(-0.3, 6.4, 270), "C34": m(1.3, 6.4, 270),
        "C29": m(6.2, 4.6), "C30": m(6.6, 1.6), "C35": m(6.6, 0.0), "C31": m(6.6, -3.1), "C32": m(6.6, -4.7),
        # The crystal stands west of centre, so that XIN keeps its distance from the display lines at J5.
        "Y1": m(-4.0, 10.2), "C36": m(-7.75, 11.05, 180), "C37": m(-0.25, 9.35),
        "TP9": m(4.0, 7.3),
        # QSPI test pads in one row north-west of the MCU, in the order the pins leave the chip:
        # SS, SD1, SD2, SD0, SCLK, SD3 from west to east.
        "TP10": (9.4, 19.6, 0), "TP13": (12.0, 19.6, 0), "TP14": (14.6, 19.6, 0),
        "TP12": (17.2, 19.6, 0), "TP11": (19.8, 19.6, 0), "TP15": (22.4, 19.6, 0),
        # Debug headers in the west ear. They are surface-mount, so the front stays free of pins.
        "J4": (11.2, 61.3, 90), "J3": (21.2, 60.0, 0),
    },
    # TP22 to TP27 are ground pads for the ground lead of a probe, each 2.5 to 2.9 mm from the analog test
    # pad it serves: TP22 by TP16, TP23 by TP17, TP24 by TP18, TP25 by TP19, TP26 by TP20, TP27 by TP21.
    "TRNG_A": dict({ref: trng_a(*v) for ref, v in _A.items() if ref not in ("R11", "C11")}, C48=m(10.4, 0.0),
                   TP22=(54.1, 35.06, 0), TP23=(53.56, 23.7, 0), TP24=(66.8, 24.3, 0)),
    "TRNG_B": dict({ref: trng_b(*v) for ref, v in _B.items() if ref not in ("R12", "C12")},
                   TP25=(5.0, 31.05, 0), TP26=(22.6, 26.96, 0)),
    "TRNG_C": dict({ref: trng_c(*v) for ref, v in _C.items() if ref not in ("R13", "C13")}, TP27=(15.6, 48.96, 0)),
    "UI": {
        # J5 opens south: the FPC comes round the notch edge from the front and runs north into it.
        "J5": (FPC_X, round(J5_MOUTH - 1.8, 3), 0),
        "C59": (37.6, 42.0, 0), "C60": (40.9, 44.0, 90), "C58": (29.2, 44.6, 90),
        # The two buttons are on the front, in the ears. Seen from the front A is on the left. They are
        # soldered by hand, 6 x 6 mm with a plunger of 3 mm (Omron B3FS-1000P; until A7 the 3 x 2.5 mm B3U
        # with a plunger of 1.5 mm, which a nub on the shell meets less surely). Their leads point north and
        # south: across the leads the lands are 5.9 mm wide and stand 1.05 mm from the notch, 4.0 mm from the
        # middle of the cable's 9.47 mm; along them they reach from 1.28 mm south of the glass to 2.8 mm from
        # the south edge. Each of a switch's two contacts is the pair of leads on one side of it, west or
        # east. SW1 has its contact on the west side, where the track of button A comes in from the notch's
        # corner, SW2 on the east side, on top of the via of button B; the other side of each is ground.
        "SW1": (FPC_X + BUTTON_DX, BUTTON_Y, 270, B), "SW2": (FPC_X - BUTTON_DX, BUTTON_Y, 90, B),
        # Pogo input in the east ear: the connector at the south edge, the TVS right behind its two holes,
        # the optocoupler and its parts north of that.
        "J6": (POGO_X, J6_Y, 0), "D5": (POGO_X, 57.2, 0),
        "R58": (47.6, 55.0, 90), "R59": (49.3, 55.0, 90), "D4": (52.6, 54.6, 0),
        "U19": (60.0, 54.5, 0), "C61": (65.6, 54.5, 90),
        # The series resistor of the optocoupler's output, on the board's side of U19, away from the contacts.
        "R64": (65.6, 56.9, 0),
    },
    "MECH": {
        "H1": (3.5, 3.5, 0), "H2": (66.5, 3.5, 0), "H3": (3.5, H - 3.5, 0), "H4": (66.5, H - 3.5, 0),
        # Fiducials at least 3.35 mm from an edge, which JLCPCB asks for.
        "FID1": (9.0, 3.6, 0), "FID2": (59.6, 3.6, 0), "FID3": (25.5, 53.9, 0),
        # Tooling holes for JLCPCB's assembly line, in three corners, clear of the display on the other side
        # and of the three noise sources.
        "TH1": (2.5, 16.5, 0), "TH2": (67.5, 10.0, 0), "TH3": (2.5, 53.5, 0),
    },
}
TITLES = {"POWER": "Inlets and rails", "FW": "FW port", "MCU": "RP2354A", "TRNG_A": "TRNG A, avalanche",
          "TRNG_B": "TRNG B, Infinite Noise", "TRNG_C": "TRNG C, oscillator", "UI": "Display, buttons, pogo",
          "MECH": "Mechanical"}

# Areas that stay free of parts, by side: on the front the display, on the component side the strip of
# board the FPC lies on between the notch edge and J5.
# The logo (tools/make_logo.py, logo.png): the user's emblem and wordmark side by side, white silkscreen on
# the display side, in the middle of the display's frame, where the user asked for it on 2026-12-06. This
# is the middle of the logo's box as the F side sees it; the logo itself is mirrored onto the other side.
# The display is stuck on over it, so it is seen on the bare board only. Under it are tracks and tented
# vias, as under the notes in the same frame.
LOGO = ((DISPLAY[0] + DISPLAY[2]) / 2, (DISPLAY[1] + DISPLAY[3]) / 2)
NO_PARTS = {"FPC": ("F", FPC), "DISPLAY": ("B", DISPLAY)}

# The copper on the contacts' side of the optocoupler: J6, D5, R58, R59, D4 and pins 1 and 3 of U19. The
# rest of the board keeps out of this box: no pour and no other net's copper on the component side, nothing
# at all on In1 and In2, which lie 0.2 mm under it, and no via. It reaches 1.4 to 1.5 mm past that copper
# (1.425 mm from the pads of R58). The bottom layer is 1.6 mm of board away and is left as it is: the two
# ground lands of button SW1 and the supply track of the boost converter lie there, and the ground pour.
POGO_ISOLATED = (45.7, 51.0, 59.4, H)
POGO_NETS = ("POGO_P", "POGO_N", "OPTO_A", "OPTO_K")

# How far a courtyard may reach past the board edge, in mm: past y 0 and y H, the lip not counted. The
# courtyards of the two sockets reach 0.5 mm past their shell fronts.
OVERHANG = {"J1": USB_SHELL_OUT + 0.6, "J2": USB_SHELL_OUT + 0.6, "J6": POGO_OUT + 0.3}

# Pairs the courtyard test reports that are not in each other's way.
# The core regulator parts are 0402 and stand as close as on Raspberry Pi's minimal design, which is
# closer than KiCad's courtyards for these packages allow.
CLEAR = (("C24", "R22"), ("C24", "U11"), ("C22", "U11"))
