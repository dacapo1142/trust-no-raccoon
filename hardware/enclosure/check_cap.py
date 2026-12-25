#!/usr/bin/env python3
"""Press the button caps of host_case.scad every way a finger can and see what they touch (system Python with
numpy, trimesh, manifold3d; OpenSCAD). Ends with status 1 if something is wrong.

    python3 hardware/enclosure/check_cap.py

The cap and the piece of front shell round it are the model's own solids, exported afresh. The switches are those of
case_params.SWITCHES, drawn here: body, four rivets, plunger, leads with their solder.
  * At rest the cap touches neither the shell nor the switch, its lip holds it, and it goes in one way round only.
  * With the switch closed, the cap may lie on the plunger in any way the shell lets it: tilted to any side, twisted, to and
    fro. Among all those poses a search looks for the one nearest to the switch, the display and its cable; none may
    touch. The switch sits up to SWITCH_OFF off its place both ways, or askew as SWITCH_ASKEW says, at its nominal heights
    and with a low plunger and a long travel.
  * Printed TIGHT closer than drawn all round, the cap is still stopped by its lip before its head wedges in the hole.
The first version of this check tilted the cap without twisting it and called 0.114 mm what was 0.053 (review of
2026-12-25). Heights are above the display side of the board, x east, y north, the middle of the cap at 0.
"""
import itertools
import math
import multiprocessing as mp
import os
import subprocess
import sys
import tempfile

import manifold3d as m3
import numpy as np
import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import case_params as c  # noqa: E402

S, OFF = c.SWITCH, c.SWITCH_OFF
TOUCH = 2e-4                                    # mm3: less than this is the meshes' rounding, not contact
LEAST = 0.05                                    # mm that have to be left with everything at its worst at once
LEAST_USUAL = 0.10                              # and with the switch's nominal heights
(ASKEW, OFF_ASKEW), TIGHT = c.SWITCH_ASKEW, 0.05
M3 = m3.Manifold


def solid(path):
    t = trimesh.load(path)
    t.merge_vertices()
    s = M3(m3.Mesh(np.asarray(t.vertices, np.float32), np.asarray(t.faces, np.uint32)))
    assert s.status() == m3.Error.NoError and s.volume() > 0, path
    return s


def export(part, folder):
    """Write one part's STL."""
    path = os.path.join(folder, part + ".stl")
    subprocess.run(["openscad", "-q", "-D", 'part="%s"' % part, "-o", path, os.path.join(HERE, "host_case.scad")],
                   check=True, capture_output=True)


def box(x0, y0, z0, x1, y1, z1):
    return M3.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def rod(x, y, d, z0, z1):
    return M3.cylinder(z1 - z0, d / 2, d / 2, 48).translate([x, y, z0])


def up(s):
    """From the model's z (front down, 0 at the component side) to heights above the display side."""
    return s.mirror([0, 0, 1]).translate([0, 0, -c.T_PCB])


def switch(f, ox, oy, askew=0.0):
    """Everything of a switch but its plunger."""
    along, across, body, rivet = f[:4]
    p = [box(-across / 2, -along / 2, 0, across / 2, along / 2, body)]
    a = S["rivet_at"]
    p += [rod(i * a, j * a, S["rivet_d"], body - 0.1, rivet) for i in (-1, 1) for j in (-1, 1)]
    for i, j in itertools.product((-1, 1), (-1, 1)):          # a lead: 1.2 high where it leaves the body, then on its land
        x, w, b, e = i * S["lead_at"], S["lead_w"] / 2 + 0.35, along / 2, S["span"] / 2
        p.append(box(x - w, min(j * b, j * e), 0, x + w, max(j * b, j * e), 0.5))
        p.append(box(x - w, min(j * b, j * (b + 0.4)), 0, x + w, max(j * b, j * (b + 0.4)), 1.2))
    return sum(p[1:], p[0]).rotate([0, 0, askew]).translate([ox, oy, 0])


def boss_height(tilt, u, sx, sy, ox, oy, plunger):
    """How far the cap's middle is lifted for the boss, tilted, to lie on a plunger whose top is at 0."""
    t = np.linspace(0, 2 * math.pi, 144, endpoint=False)
    ring = np.c_[np.cos(t), np.sin(t)]
    r = c.PLAN["cap_boss"][0] / 2
    k = math.cos(tilt)
    # boss: its end is a disc in the tilted plane; h falls by tan(tilt) per mm along u
    disc = ring * r
    along = disc @ u
    onto = disc + np.outer(along * (k - 1), u) + [sx, sy]
    pl_ = ring * plunger / 2 + [ox, oy]
    pts = [q for q in onto if np.hypot(*(q - [ox, oy])) <= plunger / 2 + 1e-9]
    inside = [(q - [sx, sy]) for q in pl_]
    pts += [q for q, d in zip(pl_, inside) if np.hypot(*(d + np.dot(d, u) * (1 / k - 1) * u)) <= r + 1e-9]
    return max(math.tan(tilt) * np.dot(q - [sx, sy], u) for q in pts)


def pose(tilt, u, sx, sy, dz, part=None, twist=0.0):
    """The cap (or a part of it) twisted, then turned by tilt so that its side towards u goes down, about the middle of
    its boss's end. Angles in radians but for the twist."""
    axis = np.degrees(math.atan2(u[1], u[0]))
    q = (part or CAP).translate([0, 0, -c.Z_CAP_TIP]).rotate([0, 0, twist - axis]).rotate([0, math.degrees(tilt), 0]).rotate([0, 0, axis])
    return q.translate([sx, sy, c.Z_CAP_TIP + dz])


SHIFTS = np.linspace(-0.4, 0.4, 33)
LAST = [0.0]


def steepest(u, plunger, top, part, twist=0.0):
    """The largest tilt towards u, in degrees, to 0.03, at which the part still has a place in the hole, to or fro."""
    def free(a):
        for s in sorted(SHIFTS, key=lambda v: abs(v - LAST[0])):
            sx, sy = s * u
            if (pose(a, u, sx, sy, top - c.Z_CAP_TIP + boss_height(a, u, sx, sy, 0, 0, plunger), part, twist) ^ SHELL).volume() < TOUCH:
                LAST[0] = s
                return True
        return False
    lo, step = 0.0, 2.0
    if not free(0.0):
        return -1.0
    while step > 0.03:
        while lo < 25 and free(math.radians(lo + step)):
            lo += step
        step /= 2
    return lo


def heights(f, bad):
    """The top of a pressed plunger."""
    return f[5] - S["travel"] - (S["tol"] + S["travel_tol"] if bad else 0.0)


def wedge(job):
    """How much steeper than its lip lets it the cap could lie in the hole: (lip stops it at, its head alone wedges at)."""
    name, bad, twist, ang = job
    f, u = c.SWITCHES[name], np.array([math.cos(ang), math.sin(ang)])
    return job, tuple(steepest(u, f[4], heights(f, bad), p, twist) for p in (TIGHT_CAP, TIGHT_HEAD))


def press(job):
    """Search the poses of the cap on a closed switch for the one nearest to `what`: a random walk that is drawn to
    smaller gaps and narrows down. Returns the gap, the pose and the lowest point of the cap met on the way."""
    name, ox, oy, askew, bad, what, seed = job
    f = c.SWITCHES[name]
    top = heights(f, bad)
    aim = switch(f, ox, oy, askew) if what == "switch" else GLASS if what == "display" else CABLE
    rng = np.random.default_rng(seed)

    def look(v):
        t = math.radians(math.hypot(v[0], v[1]))
        u = np.array([v[0], v[1]]) / (math.hypot(v[0], v[1]) or 1.0) if t else np.array([1.0, 0.0])
        q = pose(t, u, v[3], v[4], top - c.Z_CAP_TIP + boss_height(t, u, v[3], v[4], ox, oy, f[4]), None, v[2])
        if (q ^ SHELL).volume() > TOUCH:
            return None
        return q.min_gap(aim, 3.0), q.bounding_box()[2]
    here = np.zeros(5)
    r = look(here)
    if r is None:
        return job, None
    now, best, low = r[0], (r[0], here), r[1]
    for i in range(STEPS):
        k = 1 - i / STEPS
        v = here + rng.normal(size=5) * [2.0, 2.0, 0.8, 0.08, 0.08] * (0.06 + 0.94 * k) * (rng.random(5) < 0.6)
        r = look(v)
        if r is None:
            continue
        low = min(low, r[1])
        if r[0] < now or rng.random() < math.exp((now - r[0]) / (0.08 * k * k + 2e-4)):
            now, here = r[0], v
        if r[0] < best[0]:
            best = (r[0], v)
    return job, (*best, low)


STEPS = 420


def load(folder):
    """The solids, in this process: manifold3d has threads of its own, a forked child would wait for them for ever."""
    global CAP, TIGHT_CAP, TIGHT_HEAD, SHELL, GLASS, CABLE
    whole, one = (solid(os.path.join(folder, n + ".stl")) for n in ("front", "cap"))
    CAP = one.mirror([0, 0, 1]).translate([0, 0, c.Z_CAP_TOP])                     # its top was on z 0, front down
    a, b, r = c.PLAN["cap"][0] / 2, c.PLAN["cap"][1] / 2, c.PLAN["cap_r"]
    k = [(a + TIGHT) / a, (b + TIGHT) / b, 1]
    head = M3.batch_hull([rod(i * (a - r), j * (b - r), 2 * r, 0, 9) for i in (-1, 1) for j in (-1, 1)])
    TIGHT_CAP, TIGHT_HEAD = CAP.scale(k), (CAP ^ head).scale(k)
    bx, by, _ = c.BUTTONS[0]
    SHELL = up(whole).translate([-bx, by, 0]) ^ box(-8, -7.5, 1.8, 8, 7.5, 9)
    # the display lies north of the caps. Its cable passes A on its west side and B on its east side, here it is on both, and
    # bulges to y 55.0 in the board's notch (LAYOUT.md section 6)
    n = min(b[1] for b in c.BUTTONS) - c.D[3]
    GLASS = box(-20, n, 0, 20, n + 3, c.Z_GLASS)
    d = min(bx - c.pl.FPC[2], c.pl.FPC[0] - c.BUTTONS[1][0])
    CABLE = box(d, by - 55.0, -2, d + 3, n, c.Z_GLASS) + box(-d - 3, by - 55.0, -2, -d, n, c.Z_GLASS)
    return up(whole)


def main():
    print(open(os.path.join(HERE, "params.scad")).read() == c.scad() and "params.scad is up to date" or sys.exit("run case_params.py first"))
    folder = tempfile.mkdtemp(prefix="check_cap_")
    for part in ("front", "cap"):
        export(part, folder)
    shell = load(folder)
    bad = []

    def say(ok, text):
        print("%s %s" % ("ok  " if ok else "BAD ", text))
        if not ok:
            bad.append(text)

    # ---- at rest
    side = c.PLAN["cap_fit"]
    lift = 0.0
    while lift < 1 and (CAP.translate([0, 0, lift + 0.01]) ^ SHELL).volume() < TOUCH:
        lift += 0.01
    say(lift < 0.02 and (CAP ^ SHELL).volume() < TOUCH, "all the way out the cap's slopes touch the shell %.2f mm from where they are drawn" % lift)
    g = CAP.translate([0, 0, -0.45]).min_gap(SHELL, 1.0)
    say(abs(g - side) < 0.01, "cap to shell all round, a little pressed: %.3f mm" % g)
    held = min((CAP.rotate([0, 0, t]).translate([sx * side, sy * side, 1.0]) ^ SHELL).volume()
               for sx in (-1, 0, 1) for sy in (-1, 0, 1) for t in (-2, 0, 2))
    say(held > 0.5, "pushed to a side, twisted and pulled out, the lip holds: at least %.1f mm3 in the way" % held)
    turned = min((CAP.rotate([0, 0, 90 + t]).translate([sx, sy, -0.6]) ^ SHELL).volume() for t in (-2, 0, 2) for sx in (-0.2, 0, 0.2) for sy in (-0.2, 0, 0.2))
    say(turned > 0.3, "turned by 90 degrees the cap does not go in: %.1f mm3 in the way" % turned)
    for name, f in c.SWITCHES.items():
        g = min((switch(f, ox, oy, t) + rod(ox, oy, f[4], f[2], f[5] + S["tol"])).min_gap(SHELL, 3.0) for t, o in ((0, OFF), (ASKEW, OFF_ASKEW), (-ASKEW, OFF_ASKEW)) for ox in (-o[0], 0, o[0]) for oy in (-o[1], 0, o[1]))
        say(g > 0.3, "%s, off and askew: %.2f mm to the shell" % (name, g))
    for (x, y, n) in c.BUTTONS:                                                     # the real places, not the two caps' worst of both
        g = min((CAP.translate([x, -y, 0]) ^ shell).volume(), 9)
        say(g < TOUCH, "cap %s in its place does not cut into the shell" % n)

    # ---- pressed. Cap, hole and switch look the same in a mirror, so one quarter of the offsets stands for all, askew both ways
    offs = lambda o: [(0.0, 0.0), (o[0], 0.0), (0.0, o[1]), o]
    ways = [(o, 0.0) for o in offs(OFF)] + [(o, ASKEW) for o in offs(OFF_ASKEW)] + [(OFF_ASKEW, -ASKEW)]
    jobs = [(n, *o, t, b, "switch", seed) for n in c.SWITCHES for o, t in ways for b in (False, True) for seed in (1, 2)]
    jobs += [(n, *o, 0.0, True, w, 1) for n in c.SWITCHES for o in ((0.0, 0.0), OFF) for w in ("display", "cable")]
    tight = [(n, b, t, a * math.pi / 4) for n in c.SWITCHES for b in (False, True) for t in (0.0, 1.0) for a in range(3)]
    with mp.get_context("spawn").Pool(max(1, min(12, os.cpu_count() or 4)), load, (folder,)) as pool:
        a, w = pool.map_async(press, jobs, 1), pool.map_async(wedge, tight, 1)
        got, wedged = a.get(), w.get()
    say(all(r for _, r in got), "%d searches for the nearest pose, all with a cap that finds a place on the closed switch" % len(got))
    got = [(j, r) for j, r in got if r]
    for b, text, least in ((False, "nominal heights and travel", LEAST_USUAL), (True, "low plunger, long travel", LEAST)):
        for t, way in (((0.0,), "straight"), ((ASKEW, -ASKEW), "askew by %.0f degrees" % ASKEW)):
            j, (g, v, _) = min(((j, r) for j, r in got if j[4] == b and j[3] in t and j[5] == "switch"), key=lambda e: e[1][0])
            say(g >= least, "%s, switch %s: %.3f mm left to it (%s, off %.1f %.1f; cap tilted %.1f, twisted %+.1f deg)"
                % (text, way, g, j[0], j[1], j[2], math.hypot(v[0], v[1]), v[2]))
    for w in ("display", "cable"):
        g = min(r[0] for j, r in got if j[5] == w)
        say(g > 0.1, "pressed, %.2f mm left to the %s" % (g, w))
    low = min(r[2] for _, r in got)
    say(low > 0.3, "lowest point of a cap: %.2f mm above the board" % low)
    for t in (0.0, 1.0):
        for b in (False, True):
            j, (lip, head) = min(((j, r) for j, r in wedged if j[1] == b and j[2] == t), key=lambda e: e[1][1] - e[1][0])
            # twisted as well as everything else at its worst: shown, not judged. Whether it sticks then is a matter of friction
            say(head - lip > 0.1 or (t and b), "printed %.2f tight, twisted %.0f, %s: its lip stops it at %.1f deg, it would wedge at %.1f (%s, towards %d)"
                % (TIGHT, t, "low plunger, long travel" if b else "nominal", lip, head, j[0], round(math.degrees(j[3]))))
    print("%d things wrong" % len(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
