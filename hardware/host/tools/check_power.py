#!/usr/bin/env python3
"""How supply and ground actually reach the parts, which KiCad's DRC does not ask.

    python3 tools/check_power.py [tracks.json geometry.json] [--all]

The DRC is content when a pad is joined to its net somewhere. This script follows the copper. It builds a
graph of each net's tracks, vias and pads (pours are left out: a pour joins a pad through thin spokes, and
on In2 the 3.3 V pour is cut up by signal tracks) and reports:

  1. for every surface pad of a net that has a plane (GND on In1, +3V3 on In2): the length of track from the
     pad to the nearest via or plated hole of its net;
  2. for every supply pin of an IC: the length of track and the number of vias to the nearest capacitor on
     the same net.

Lengths are track centre lines in mm; a via counts 0 mm. Without arguments it reads routing/tracks.json and
routing/geometry.json, which route_board.py writes for the board it has just checked. Exit code 1 when a
limit below is exceeded. The graph is built by ../../common/copper_graph.py.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "common"))
from copper_graph import graph, hole_test, nearest  # noqa: E402
PLANES = ("GND", "+3V3")
SUPPLIES = ("+3V3", "+1V1", "+3V3A", "+3V3A_TA", "+3V3A_TB", "+3V3A_TC", "+5V_LCD", "VSYS")
PAD_TO_VIA = 2.0     # mm of track from a pad of a plane net to a via, at most
# Pads that are let off the first test, with the reason. The pins of ICs are not asked there at all: what
# counts for them is the way to their capacitor, which is the second test.
WAIVED = {
    "C22.1": "input capacitor of the core regulator: copper as on Raspberry Pi's reference layout",
    "C31.1": "between the MCU's east pins and C32: no room for a via beside it",
    "C34.2": "between the crystal's parts: no room for a via beside it",
}
PIN_TO_CAP = 6.5     # mm of track from an IC supply pin to a capacitor, at most
PIN_TO_VIA = 2.0     # or, on a net with a plane, this much track from the pin to a via into the plane
# Pins let off the second test, with the reason.
PIN_WAIVED = {
    "U11.23": "DVDD pin between the crystal and the SWD pins: no way out on the top layer; it goes down a via under "
              "the chip to the 1.1 V ring on the bottom layer and to C34 on In2",
    "U11.20": "IOVDD pin between the lines of GPIO12 to GPIO15 and the crystal: no way out on the top layer; it runs "
              "under the chip to the via it shares with pin 11",
}
# Pins that are on a supply net without drawing their supply from it: the mux's output and an enable input.
NOT_A_LOAD = ("U1.1", "U1.8", "U4.3")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    tracks_json = args[0] if args else os.path.join(ROOT, "routing", "tracks.json")
    geo_json = args[1] if len(args) > 1 else os.path.join(ROOT, "routing", "geometry.json")
    with open(tracks_json) as f:
        cu = json.load(f)
    with open(geo_json) as f:
        geo = json.load(f)
    pads, everything, bad = geo["pads"], "--all" in sys.argv, 0

    print("1. Track from each surface pad of a plane net to a via of that net (limit %.1f mm)" % PAD_TO_VIA)
    for net in PLANES:
        adj = graph(net, cu["tracks"], cu["vias"], pads)
        is_hole = hole_test(net, cu["vias"], pads)
        rows = []
        for p in pads:
            if p["net"] != net or p["drill"] or p["ref"][0] == "U":
                continue
            got = nearest(adj, ("pad", p["ref"], p["num"]), is_hole)
            rows.append((got[0] if got else 999.0, "%s.%s" % (p["ref"], p["num"])))
        rows.sort(reverse=True)
        over = [r for r in rows if r[0] > PAD_TO_VIA]
        far = [r for r in over if r[1] not in WAIVED]
        bad += len(far)
        print("  %-6s %3d pads, %3d vias: %d pads over the limit, %d of them let off; longest %s" % (
            net, len(rows), sum(v["net"] == net for v in cu["vias"]), len(over), len(over) - len(far),
            ", ".join("%s %s" % (n, "none" if d >= 999 else "%.1f" % d) for d, n in (rows if everything else rows[:8]))))
        for d, n in over:
            if n in WAIVED:
                print("         let off: %s %.1f mm, %s" % (n, d, WAIVED[n]))

    print("2. Track from each IC supply pin to a capacitor on the same net (limit %.1f mm)" % PIN_TO_CAP)
    for net in SUPPLIES:
        pins = [p for p in pads if p["net"] == net and p["ref"][0] == "U" and "%s.%s" % (p["ref"], p["num"]) not in NOT_A_LOAD]
        if not pins:
            continue
        adj = graph(net, cu["tracks"], cu["vias"], pads)
        is_cap = lambda node: node[0] == "pad" and node[1][0] == "C"
        is_hole = hole_test(net, cu["vias"], pads)
        rows, fed = [], {}
        for p in pins:
            name = "%s.%s" % (p["ref"], p["num"])
            got = nearest(adj, ("pad", p["ref"], p["num"]), is_cap)
            rows.append((got[0], got[1], name, "%s.%s" % got[2][1:]) if got else (999.0, 0, name, "none"))
            if net in PLANES:   # such a pin may also be fed through the plane
                via = nearest(adj, ("pad", p["ref"], p["num"]), is_hole)
                fed[name] = via[0] if via else 999.0
        rows.sort(reverse=True)
        long_ = [r for r in rows if r[0] > PIN_TO_CAP]
        far = [r for r in long_ if fed.get(r[2], 999.0) > PIN_TO_VIA and r[2] not in PIN_WAIVED]
        bad += len(far)
        for mm, n, pin, cap in long_:
            if fed.get(pin, 999.0) <= PIN_TO_VIA:
                print("         through the plane: %s has %.1f mm and %d vias of track to %s, but a via into the plane after %.1f mm"
                      % (pin, mm, n, cap, fed[pin]))
            elif pin in PIN_WAIVED:
                print("         let off: %s %.1f mm and %d vias to %s%s, %s" % (
                    pin, mm, n, cap, ", via into the plane after %.1f mm" % fed[pin] if pin in fed else "", PIN_WAIVED[pin]))
        print("  %-9s %2d pins, %d over the limit: %s" % (net, len(rows), len(far), "; ".join(
            "%s to %s %s" % (pin, cap, "no track" if mm >= 999 else "%.1f mm, %d vias" % (mm, n))
            for mm, n, pin, cap in (rows if everything else rows[:6]))))
    print("Result: %s" % ("OK" if not bad else "%d over a limit" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
