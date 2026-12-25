"""The numbers of the enclosure proposal, in one place. Plain data: the drawings, the OpenSCAD model and the
render all read this file, and it reads the board from hardware/host/tools/placement.py (the user's pitfalls
notes, section 3.5: one source for every dimension).

Board coordinates as in placement.py: x from the west edge, y from the north edge, seen from the component
side. Heights z are from the board: plan_enclosure.py counts them from the display side up, the OpenSCAD
model from the component side (see host_case.scad).

    python3 hardware/enclosure/case_params.py      writes params.scad for host_case.scad
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "host", "tools"))
import placement as pl  # noqa: E402

# ---- the proposal, in mm ----------------------------------------------------------------------------
# Printed with layers of LAYER, the front shell with its front on the bed and the back cover with its outside
# on the bed. A height that does not fall on a layer is printed up to 0.1 mm off, and the offsets do not
# cancel: the review of 2026-12-05 sliced the first model and found the gap at the buttons (they had tongues
# then) at 0.10 mm instead of 0.25. So
# every height that sets a gap is a number of layers, counted from the bed; the asserts below check it.
LAYER = 0.2
PLAN = {
    "wall": 1.2,          # side walls: three lines of a 0.4 mm nozzle
    "front": 2.4,         # the front wall, with the display window and the two caps. 1.6 until 2026-12-05
    "back": 1.2,          # the back cover
    "gap": 0.3,           # board edge to the east, west and south wall (the user's figure on an earlier project)
    "gap_north": 0.2,     # board edge to the north wall: wall + gap = the 1.4 mm the USB-C shells stand out
    "front_in": 2.2,      # height of the front shell's posts: the wall's inner face above the board. It
                          # leaves 0.41 mm to the face of the display, which must not be pressed on (0.3 was
                          # the first proposal; display and tape are 1.79 mm, so on the layers it is 0.21 or 0.41)
    "tape": 0.15,         # double-sided tape between display and board
    "parts": 4.0,         # tallest part on the component side: the pogo connector
    "clear": 0.4,         # between the tallest part and the back cover: the cover's posts are 4.4 mm
    "window": 0.5,        # the window is this much larger than the active area, each side
    "window_lip": 0.8,    # the window's side is straight for this much next to the glass; from there to the
                          # front it opens at 45 degrees. A straight side 2.4 mm deep would hide the edge of
                          # the picture from 10 degrees off; the 1.6 mm wall did from 15, this does from 22
    # The caps on the two buttons (option 2 of button-43-options.png, the user's choice of 2026-12-25). A cap is
    # a lid over its switch: a plate with a boss that presses the plunger, a skirt round it, and at the skirt's
    # north and south side a lip that holds it behind the wall. It goes in from inside before the board does.
    "cap": (10.6, 10.0),  # its size, east-west and north-south. Inside, it has to go down beside a switch that sits off its place
    "cap_r": 1.0,         # radius of its corners
    "cap_wall": 0.8,      # its skirt: two lines
    "cap_plate": 0.6,     # its top, three layers
    "cap_boss": (2.0, 1.0),   # diameter and height of the boss. Wider than this (3.4 at first, then 2.4) its edge dips past the
                          # plunger and meets the switch's body when the cap is pressed at a corner
    "cap_side": 2.6,      # from its top down to where the lip begins
    "cap_lip": 0.8,       # how far the lip stands out. Its upper side slopes at 45 degrees, for the printer
    "cap_lip_edge": 0.4,  # the straight part under that slope
    "cap_lip_w": 9.2,     # how long the lip is, east to west: shorter than the cap, it goes down beside the display's cable
    "cap_relief": 1.0,    # 45 degree cut at the lip's inner lower edge, over the switch's leads
    "cap_short": 2.6,     # from its top down to the end of its east and west side, which have no lip: any longer
                          # and they swing against the switch's body when the cap is pressed there
    "cap_corner": 2.2,    # from its top down to the end of its corners, outside the lip's ends: pressed at a corner they come
                          # down on the display's cable
    "cap_chamfer": 0.4,   # round its top
    "cap_fit": 0.2,       # between cap and wall, each side. The user's sliding cap of an earlier project has 0.15; but that one is
                          # guided over 2.0 mm and this over 1.0, and printed 0.05 mm tighter it would wedge in its
                          # hole when a low switch is pressed at the cap's edge (review of 2026-12-25)
    "cap_skin": 1.0,      # the wall round a cap; behind it the wall is cut away for the lip
    "cap_room": (0.6, 0.8),   # behind the skin, east-west and north-south of the cap: pressed at one side, its lower
                          # end swings to the other. East-west less than the lip, or a cap turned by 90 degrees goes in
    "cap_bevel": 0.4,     # the hole's front edge opens at 45 degrees by this much
    # The screws (option 4 of fastening-options.png, built 2026-12-26): four M2.5 x 10 countersunk screws go in from the
    # front, through front shell and board, into heat-set inserts in the back cover's posts.
    "boss": 6.0,          # diameter of the posts of the front shell
    "post": 6.4,          # diameter of the posts of the back cover: 1.4 mm round the hole of the larger insert
    "screw": 2.8,         # hole for an M2.5 screw
    "csk": 5.8,           # diameter of the 90 degree countersink at the front face. The cone of an ISO 7046 head is 5.5
                          # across at its top, so the head lies 0.15 mm under the face
    "insert_hole": 3.2,   # diameter of the hole for the insert, see INSERTS
    "insert_deep": 4.6,   # its depth: insert 4.0 mm, the rest for the screw's tip and for melted plastic
    "insert_lead": 0.4,   # 45 degree lead-in at its mouth, for the plastic the insert pushes up: the board sits there
    "fit": 0.3,           # round a connector in its notch, each side
    # The notch of the pogo connector, on each side of its housing. The board's lip under the connector is as
    # wide as the housing and goes through the wall; the two inside corners at its root are routed with a
    # radius the board house chooses (drawn 0.5 mm; its narrowest slot is 1.0 mm, so 0.5 mm at the least and
    # perhaps 1.0). Beside the lip a 1.0 mm radius takes 0.47 mm at the wall's inner face when the board sits
    # 0.15 mm south of its place; 0.8 leaves 0.3 past that. The review of 2026-12-05 measured 0.215 mm at
    # these corners with 0.3, and found the old notch (over the side tabs, 15.8 mm) wider than it need be:
    # the tabs stay inside the wall.
    "pogo_side": 0.8,
}
# Inserts have no standard. Outer diameter: hole for it; the back cover is printed for the one that was bought. Both are
# sold 4 mm long. The holes are about 0.3 to 0.4 less than the insert, as makers of other sizes give them; NOT TRIED.
INSERTS = {3.5: 3.2, 4.0: 3.6}
SCREW_LEN, INSERT_LEN, CSK_HEAD = 10.0, 4.0, 5.5
T_PCB, T_DISPLAY, H_USB, H_POGO = 1.6, 1.64, 3.31, 4.0
# The switches: the shop's "A2", 6 x 6 x 4.3 mm, no brand on it. NOT MEASURED. These are the figures of three
# makers' switches of that kind (their drawings, read 2026-12-24), each cap has to work with all three:
# body along the leads (north-south on the board) and across them, top of the body, top of the rivets on its
# corners, the plunger's diameter and its top. Put the measured switch here in their place.
SWITCHES = {
    "HRO K2-1102SP": (6.0, 6.0, 3.5, 3.8, 3.4, 4.3),
    "C&K PTS645": (6.0, 6.0, 3.45, 3.75, 3.5, 4.3),
    "Diptronics DTSM-61": (6.2, 6.2, 3.6, 4.1, 3.5, 4.4),
}
# The plunger's top may be 0.2 mm off (Omron B3S; C&K 0.1), travel 0.25 and up to 0.2 more (Omron). The rivets
# are 1.15 mm across, 2.2 mm from the middle both ways; the leads are 4.5 mm apart and 9.0 over their ends.
SWITCH = dict(tol=0.2, travel=0.25, travel_tol=0.2, rivet_at=2.2, rivet_d=1.15, lead_at=2.25, lead_w=0.7, span=9.0)
# How far each switch really sits from its place on the board, (east, south) seen from the component side, in mm.
# They were soldered by hand and NOT MEASURED; cap and hole move by this much.
SWITCH_AT = {"A": (0.0, 0.0), "B": (0.0, 0.0)}
# What each cap allows on top of that, to either side: (east-west, north-south) for a switch that sits straight, and for
# one that is askew by up to so many degrees. The user sees the printed outline on all four sides of both bodies
# (2026-12-26). Its lines are 0.15 mm wide, 3.45 mm from the middle east and west and 3.15 north and south, so a body of
# 6.0 mm is less than 0.53 and 0.23 mm off, 0.15 more if the print is off by that; askew by 5 degrees its corners
# would cover the line 0.25 and 0.1 mm earlier.
SWITCH_OFF = (0.8, 0.5)
SWITCH_ASKEW = (5.0, (0.6, 0.3))
_seen = [v + 0.075 + 0.15 - 3.0 for v in (3.45, 3.15)]
_t = math.radians(SWITCH_ASKEW[0])
_turned = [s - (3.0 / math.cos(_t) - 3.0) - r * math.tan(_t) for s, r in zip(_seen, (2.8, 1.2))]
assert all(o >= s for o, s in zip(SWITCH_OFF + SWITCH_ASKEW[1], _seen + _turned)), (_seen, _turned)
ACTIVE = (2.0, 2.0, 58.8, 35.28)      # active area: left and top margin inside the module, width, height (Sharp)
USB_SHELL = (8.94, 7.35)              # width and length of a socket's shell
POGO_BODY = (13.2, 4.0)               # width and depth of the pogo connector's housing
POGO_OVER_TABS = 15.2
POGO_NOTCH = POGO_BODY[0] + 2 * PLAN["pogo_side"]      # width of the notch in the south wall
PLUG = (12.35, 6.5, 1.85)             # plug overmould: width (from memory), height, stop from the shell front


def where(ref):
    """Position of a part on the board, from placement.py."""
    for block in pl.PLACE.values():
        if isinstance(block, dict) and ref in block:
            return block[ref][0], block[ref][1]
    if ref in pl.PLACE:
        return pl.PLACE[ref][0], pl.PLACE[ref][1]
    raise KeyError(ref)


W, H = pl.W, pl.H
G, GN, WALL = PLAN["gap"], PLAN["gap_north"], PLAN["wall"]
OUT = (-(G + WALL), -(GN + WALL), W + G + WALL, H + G + WALL)       # outer outline, board coordinates
Z_GLASS = PLAN["tape"] + T_DISPLAY                                    # face of the display above the board
Z_FRONT_IN = PLAN["front_in"]                                         # inner face of the front wall
GLASS_GAP = Z_FRONT_IN - Z_GLASS                                      # from there to the face of the display
Z_FRONT_OUT = Z_FRONT_IN + PLAN["front"]
# The caps, above the board. The lip's slope meets the edge of the wall's hole cap_fit out from the cap, so a cap
# all the way out has the beginning of its slope that much above the skin's inner face.
Z_CAP_SKIN = Z_FRONT_OUT - PLAN["cap_skin"]                           # inner face of the wall round a cap
Z_CAP_TOP = Z_CAP_SKIN + PLAN["cap_fit"] + PLAN["cap_side"]
Z_CAP_TIP = Z_CAP_TOP - PLAN["cap_plate"] - PLAN["cap_boss"][1]       # the end of its boss
Z_CAP_BOTTOM = Z_CAP_TOP - PLAN["cap_side"] - PLAN["cap_lip"] - PLAN["cap_lip_edge"]
CAP_PROUD = Z_CAP_TOP - Z_FRONT_OUT                                   # how far it stands out of the wall
CAP_REST = tuple(f(Z_CAP_TIP - v[5] for v in SWITCHES.values()) for f in (min, max))      # boss to plunger at rest
CAP_HOLE = tuple(v / 2 + PLAN["cap_fit"] for v in PLAN["cap"])          # half the hole, east-west and north-south
CAP_POCKET = (PLAN["cap"][0] / 2 + PLAN["cap_room"][0], PLAN["cap"][1] / 2 + PLAN["cap_lip"] + PLAN["cap_room"][1])   # half, east-west and north-south
Z_BACK_IN = -(T_PCB + PLAN["parts"] + PLAN["clear"])
# The notches for the connectors start NOTCH_UNDER before the component side: fit, taken up to whole layers.
# Under J6 the board has a lip (placement.POGO_LIP) that goes through the south wall: J6's notch starts one
# layer before the display side instead, over its whole width (POGO_NOTCH), so the lip touches nothing.
# z of the two kinds of notch floor, from the display side:
NOTCH_UNDER = math.ceil(PLAN["fit"] / LAYER - 0.001) * LAYER
Z_NOTCH = -T_PCB + NOTCH_UNDER
Z_LIP_NOTCH = LAYER
LIP, LIP_X = pl.POGO_LIP, pl.POGO_LIP_X
POGO_PROUD = H + pl.POGO_OUT - OUT[3]                                 # J6's face out of the south wall
Z_BACK_OUT = Z_BACK_IN - PLAN["back"]
D = pl.DISPLAY
WIN = (D[0] + ACTIVE[0] - PLAN["window"], D[1] + ACTIVE[1] - PLAN["window"],
       D[0] + ACTIVE[0] + ACTIVE[2] + PLAN["window"], D[1] + ACTIVE[1] + ACTIVE[3] + PLAN["window"])
HOLES = [where(r) for r in ("H1", "H2", "H3", "H4")]
SWITCH_PLACE = [where("SW1") + ("A",), where("SW2") + ("B",)]
BUTTONS = [(x + SWITCH_AT[n][0], y + SWITCH_AT[n][1], n) for x, y, n in SWITCH_PLACE]             # the middle of each cap


def _on_layers(*heights):
    return all(abs(h / LAYER - round(h / LAYER)) < 1e-6 for h in heights)


# From the bed of the front shell: the skin round the caps, the wall's inner face, the posts' tops, the rim.
assert _on_layers(PLAN["cap_skin"], PLAN["cap_bevel"], PLAN["front"], PLAN["front"] + Z_FRONT_IN,
                  PLAN["front"] + Z_FRONT_IN + T_PCB + PLAN["parts"] + PLAN["clear"], PLAN["front"] - PLAN["window_lip"])
# From the bed of a cap, its top: plate, boss, the lip's slope, its edge, the skirt's end.
assert _on_layers(PLAN["cap_plate"], PLAN["cap_plate"] + PLAN["cap_boss"][1], PLAN["cap_side"], PLAN["cap_short"], PLAN["cap_corner"],
                  PLAN["cap_side"] + PLAN["cap_lip"], Z_CAP_TOP - Z_CAP_BOTTOM)
# From the bed of the back cover: the cover and its posts.
assert _on_layers(PLAN["back"], PLAN["back"] + PLAN["parts"] + PLAN["clear"])
assert _on_layers(PLAN["back"] + PLAN["parts"] + PLAN["clear"] - PLAN["insert_deep"], PLAN["insert_lead"])
# The screw's tip, from the board's component side into the back cover: past nearly all of the insert, and not on the
# hole's bottom, even with a screw 0.29 mm long (js15) and a board 10 % thin. 1.0 mm of the cover is left outside it.
SCREW_TIP = SCREW_LEN + (PLAN["csk"] - CSK_HEAD) / 2 - Z_FRONT_OUT - T_PCB
assert SCREW_TIP >= INSERT_LEN - 0.1 and PLAN["insert_deep"] - SCREW_TIP >= 0.29 + 0.1 * T_PCB + 0.2 - 1e-9, SCREW_TIP
assert Z_BACK_IN - PLAN["back"] + T_PCB + PLAN["insert_deep"] <= -1.0 + 1e-9
assert all(PLAN["post"] / 2 - d / 2 >= 1.4 - 1e-9 for d in INSERTS.values()) and PLAN["insert_hole"] in INSERTS.values()
assert GLASS_GAP >= 0.2, GLASS_GAP
# A cap never presses a plunger, not even one at the high end of its height: the lip's slope is printed in steps, and
# pushed to one side the cap hangs on the first of them, cap_fit lower than drawn. With all of that at once it just
# touches (4.4 mm +0.2); with a switch of 4.3 mm there are 0.3 to 0.5 mm. The lip still
# holds with the cap to one side; a cap turned by 90 degrees does not go into the pocket.
assert CAP_REST[0] - SWITCH["tol"] - PLAN["cap_fit"] >= -1e-9, CAP_REST
assert PLAN["cap_lip"] - 2 * PLAN["cap_fit"] >= 0.4 - 1e-9 and PLAN["cap_lip"] - PLAN["cap_room"][0] >= 0.2 - 1e-9
# In plan the lip stays clear of the display's glass, the pocket of the window's edge and of the south wall, and the lip's
# end of the display's cable, which passes west of A and east of B (nothing else of a cap comes down as low as the cable). What happens when a cap is pressed is in check_cap.py.
for _x, _y, _n in BUTTONS:
    assert _y - PLAN["cap"][1] / 2 - PLAN["cap_lip"] - PLAN["cap_fit"] - D[3] >= 0.4 and _y - CAP_POCKET[1] - WIN[3] >= 3.0, (_n, _y)
    assert H + G - _y - CAP_POCKET[1] >= 1.0, (_n, _y)
    assert max(_x - pl.FPC[2], pl.FPC[0] - _x) - PLAN["cap_lip_w"] / 2 - PLAN["cap_fit"] >= 0.2, (_n, _x)
    assert max(map(abs, SWITCH_AT[_n])) <= 1.0, "that far off its place a switch should be soldered again"
assert PLAN["window_lip"] < PLAN["front"]
# J6's face stands out of the wall and the board's lip does not, by more than the outline's +-0.2 mm; the
# lip's notch does not reach into the front wall.
assert abs(POGO_PROUD - 0.3) < 1e-9 and OUT[3] - (H + LIP) >= 0.3 - 1e-9, (POGO_PROUD, OUT[3] - H - LIP)
assert Z_LIP_NOTCH < Z_FRONT_IN and abs((LIP_X[1] - LIP_X[0]) - POGO_BODY[0]) < 1e-9
# The notch clears a 1.0 mm radius at the lip's root with the board 0.15 mm south of its place, by 0.3 mm.
_r, _d = 1.0, PLAN["gap"] - 0.15
assert PLAN["pogo_side"] - (_r - math.sqrt(_r * _r - (_r - _d) ** 2)) >= 0.3, PLAN["pogo_side"]


def scad():
    """The same numbers for OpenSCAD. There y runs north, so every y of the board changes its sign."""
    v = {
        "W": W, "H": H, "wall": WALL, "front_t": PLAN["front"], "back_t": PLAN["back"], "gap": G, "gap_n": GN,
        "t_pcb": T_PCB, "front_in": Z_FRONT_IN, "back_in": PLAN["parts"] + PLAN["clear"],
        "corner": pl.RADIUS + G + WALL,
        "holes": [[x, -y] for x, y in HOLES],
        "buttons": [[x, -y] for x, y, _ in BUTTONS],
        "win": [WIN[0], -WIN[3], WIN[2], -WIN[1]],
        "usb_x": [pl.J1_X, pl.J2_X], "usb_w": USB_SHELL[0], "usb_h": H_USB,
        "pogo_x": pl.POGO_X, "pogo_notch": POGO_NOTCH, "pogo_h": H_POGO, "lip": LIP,
        "win_lip": PLAN["window_lip"], "layer": LAYER,
        "cap_a": list(PLAN["cap"]), "cap_r": PLAN["cap_r"], "cap_wall": PLAN["cap_wall"], "cap_plate": PLAN["cap_plate"],
        "cap_boss_d": PLAN["cap_boss"][0], "cap_boss_h": PLAN["cap_boss"][1], "cap_side": PLAN["cap_side"],
        "cap_lip": PLAN["cap_lip"], "cap_lip_edge": PLAN["cap_lip_edge"], "cap_lip_w": PLAN["cap_lip_w"], "cap_relief": PLAN["cap_relief"],
        "cap_short": PLAN["cap_short"], "cap_corner": PLAN["cap_corner"], "cap_chamfer": PLAN["cap_chamfer"], "cap_fit": PLAN["cap_fit"], "cap_skin": PLAN["cap_skin"],
        "cap_bevel": PLAN["cap_bevel"],
        "cap_top": Z_CAP_TOP, "cap_pocket": list(CAP_POCKET),
        "boss_d": PLAN["boss"], "post_d": PLAN["post"], "screw_d": PLAN["screw"],
        "csk_d": PLAN["csk"], "insert_d": PLAN["insert_hole"], "insert_deep": PLAN["insert_deep"], "insert_lead": PLAN["insert_lead"],
        "fit": PLAN["fit"],
    }
    lines = ["// Written by case_params.py from hardware/host/tools/placement.py. Do not edit: run it again."]
    lines += ["%s = %s;" % (k, str(val).replace("(", "[").replace(")", "]")) for k, val in v.items()]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    with open(os.path.join(HERE, "params.scad"), "w") as f:
        f.write(scad())
    print("caps: top %.2f above the board, %.2f out of the wall, boss %.2f..%.2f above the plunger, pocket %.1f x %.1f"
          % (Z_CAP_TOP, CAP_PROUD, *CAP_REST, 2 * CAP_POCKET[0], 2 * CAP_POCKET[1]))
    print("wrote params.scad: outer %.1f x %.1f x %.1f mm" % (OUT[2] - OUT[0], OUT[3] - OUT[1], Z_FRONT_OUT - Z_BACK_OUT))
