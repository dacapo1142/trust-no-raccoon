"""Route a placed KiCad board with Freerouting.

Freerouting is a Java autorouter that reads a Specctra .dsn file and writes a
.ses session. The jar lies in ../tools/freerouting (see the README there); it
is run headless, with its usage reporting off and its settings and log kept in
the work folder, so nothing is sent anywhere and the user's own Freerouting
settings stay untouched.

Runs on system Python. The KiCad half is route_kicad.py, started as a
subprocess with KiCad's Python:

    hand.json -> seed -> Freerouting, signals -> reseed -> Freerouting, ground -> finish

The ground net is routed in a run of its own, after the signals. In one run
Freerouting 2.5.0 gives every ground pad its via to the plane in the first
pass and then loses them again while it rips up and retries the signals: on
the Meshtastic module it ended with 57 connections open, against 13 when the
ground net was kept out of the first run.

hand.json holds what is laid down by hand and must not be touched by the
router: {"tracks": [...], "vias": [...], "novia": [boxes], "notrack": [...],
"zones": [...], "least": width}. Recorder collects it through track, via,
zone, no_vias and no_tracks calls.
"""
import glob
import json
import os
import re
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
KICAD_PY = os.path.expanduser("~/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3")
JAR_DIR = os.path.join(os.path.dirname(HERE), "tools", "freerouting")
JAVA_NEEDED = 25   # Freerouting 2.5.0 is built for Java 25


def kicad(*args):
    """Run route_kicad.py with KiCad's Python and return what it printed."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.run([KICAD_PY, os.path.join(HERE, "route_kicad.py")] + list(args), capture_output=True, text=True, env=env)
    out = "\n".join(line for line in (p.stdout + p.stderr).splitlines() if "Fontconfig" not in line and "wxApp" not in line)
    if p.returncode:
        raise SystemExit("route_kicad.py %s failed:\n%s" % (args[0], out))
    return out


def _version(name):
    return tuple(int(n) for n in re.findall(r"\d+", os.path.basename(name)))


def jar():
    """The newest freerouting-*.jar in hardware/tools/freerouting, or the one FREEROUTING_JAR names."""
    named = os.environ.get("FREEROUTING_JAR")
    if named:
        return named
    jars = sorted(glob.glob(os.path.join(JAR_DIR, "freerouting-*.jar")), key=_version)
    if not jars:
        raise SystemExit("No freerouting-*.jar in %s. See the README there." % JAR_DIR)
    return jars[-1]


def java():
    """A Java runtime new enough for the jar: $JAVA, Homebrew's OpenJDK, then whatever is on PATH."""
    seen = []
    for exe in (os.environ.get("JAVA"), "/opt/homebrew/opt/openjdk/bin/java", shutil.which("java")):
        if not exe or not os.path.exists(exe):
            continue
        p = subprocess.run([exe, "-version"], capture_output=True, text=True)
        m = re.search(r'version "(\d+)', p.stdout + p.stderr)
        if m and int(m.group(1)) >= JAVA_NEEDED:
            return exe
        seen.append("%s is Java %s" % (exe, m.group(1) if m else "?"))
    raise SystemExit("Freerouting needs Java %d or newer. %s" % (JAVA_NEEDED, "; ".join(seen) or "No Java found."))


class Recorder:
    """Collects the hand-laid copper and the limits for the router, as plain data.

    least is the narrowest track the board allows. Freerouting narrows a
    track to three quarters of its width where it leaves some pins, also with
    automatic neck-down switched off; finish() widens those again.
    """

    def __init__(self, via=(0.45, 0.2), least=0.15, via_sizes=((0.45, 0.2), (0.6, 0.3))):
        self.data = {"tracks": [], "vias": [], "novia": [], "notrack": [], "zones": [], "least": least,
                     "via_sizes": [list(v) for v in via_sizes]}
        self.via_size = via

    def track(self, net, layer, pts, width):
        for a, b in zip(pts, pts[1:]):
            self.data["tracks"].append({"net": net, "layer": layer, "a": list(a), "b": list(b), "w": width})

    def via(self, net, x, y, d=None, drill=None):
        self.data["vias"].append({"net": net, "x": x, "y": y, "d": d or self.via_size[0], "drill": drill or self.via_size[1]})

    def no_vias(self, box):
        """The router places no via in this box. Hand-placed vias are not affected."""
        self.data["novia"].append(list(box))

    def no_tracks(self, box, layers):
        """The router lays no track and no via in this box on these layers ("F", "I", "B")."""
        self.data["notrack"].append({"box": list(box), "layers": layers})

    def zone(self, net, layer, name, poly, priority=0, solid=False, clearance=None, reserve=True):
        z = {"net": net, "layer": layer, "name": name, "poly": [list(p) for p in poly], "priority": priority, "solid": solid}
        if clearance:
            z["clearance"] = clearance
        self.data["zones"].append(z)

    def save(self, path):
        with open(path, "w") as f:
            json.dump(self.data, f, indent=1)


# mm added to every clearance in the router's copy, because it came back with 0.1482 mm for 0.15. The exact
# value is the one of the variant that did best on the Meshtastic module (see route_board.py --variants): with
# 0.005 the same board ended with five connections open, with 0.004 with none.
ROUNDING = 0.004
GROUND_CLASS = "GROUND_PLANE"   # these two only exist in the router's copy of the project
FIRST_CLASS = "ROUTE_FIRST"


def seed_project(src, dst, ground=None, classes=None, first=(), rounding=ROUNDING):
    """Copy a .kicad_pro for the router.

    ground names the plane net. It gets a net class of its own in the copy,
    so that a run can leave it out. first lists nets of the default class
    that get a class of their own too. classes overrides net classes for the router:
    {name: (track, clearance, via, drill)}.
    """
    with open(src) as f:
        pro = json.load(f)
    ns = pro["net_settings"]
    for c in ns["classes"]:
        if classes and c["name"] in classes:
            c["track_width"], c["clearance"], c["via_diameter"], c["via_drill"] = classes[c["name"]]
        c["clearance"] = round(c["clearance"] + rounding, 4)
    if ground:
        default = next(c for c in ns["classes"] if c["name"] == "Default")
        ns["classes"].append(dict(default, name=GROUND_CLASS, track_width=0.25, priority=len(ns["classes"])))
        ns["netclass_patterns"] = [p for p in ns.get("netclass_patterns") or [] if p["pattern"] != ground]
        ns["netclass_patterns"].append({"netclass": GROUND_CLASS, "pattern": ground})
    if first:
        default = next(c for c in ns["classes"] if c["name"] == "Default")
        ns["classes"].append(dict(default, name=FIRST_CLASS, priority=len(ns["classes"])))
        taken = {p["pattern"] for p in ns["netclass_patterns"]}
        ns["netclass_patterns"] += [{"netclass": FIRST_CLASS, "pattern": net} for net in first if net not in taken]
    with open(dst, "w") as f:
        json.dump(pro, f, indent=2)


def _run(work, name, dsn, ses, layers, passes, ignore, options):
    """One Freerouting run. Returns its last score line."""
    log = os.path.join(work, name + ".log")
    if os.path.exists(ses):
        os.remove(ses)
    cmd = [java(), "-Xmx2g", "-Djava.awt.headless=true", "-jar", jar(), "-de", dsn, "-do", ses, "-da",
           "--gui.enabled=false", "--api_server.enabled=false", "--mcp_server.enabled=false",
           "--router.layers.routable=" + ",".join("true" if x else "false" for x in layers),
           "--router.autorouter.max_passes=%d" % passes, "--router.optimizer.enabled=false",
           "--user_data_path=" + os.path.join(work, "state")]
    if ignore:
        cmd.append("--router.autorouter.ignore_net_classes=" + ",".join(ignore))
    with open(log, "w") as f:
        subprocess.run(cmd + list(options), stdout=f, stderr=subprocess.STDOUT, cwd=work)
    with open(log, errors="replace") as f:
        lines = f.read().splitlines()
    if not os.path.exists(ses):
        raise SystemExit("Freerouting wrote no session. Last lines of %s:\n%s" % (log, "\n".join(lines[-8:])))
    done = [line for line in lines if "Auto-routing stage completed" in line]
    return re.sub(r", using .*", "", done[-1].split("] ", 1)[-1]) if done else "no score line, see " + log


# Tracks keep their width up to the pin. A net that cannot be routed at its class width is retried at 0.15 mm,
# the board minimum, not at Freerouting's own 0.1 mm. With 0.25 mm here the retry failed for 25 more
# connections on the Meshtastic module, so the narrow tracks are accepted and widened afterwards where there
# is room, see route_lib.Router.widen. Copper stays 0.3 mm from the board edge.
OPTIONS = ("--router.automatic_neckdown=false", "--router.neck_width_um=150",
           "--router.copper_to_edge_clearance_um=300", "--router.hole_clearance_um=250")


def route(pcb, hand, work, ground="GND", ignore=(), first=(), passes=40, ground_passes=3,
          layers=(True, False, True, True), classes=None, options=OPTIONS, rounding=ROUNDING):
    """Route a placed board in two runs and return the session files. pcb itself is not changed.

    ignore lists net classes the router leaves alone (the hand-routed ones).
    first lists nets that get a net class of their own in the router's copy.
    Freerouting 2.5.0 has no setting for priority (the one in its online
    documentation is refused as unknown), but the grouping changes the order
    in which it takes the nets. rounding is added to every clearance in the
    router's copy; a slightly different value gives a different result, which
    is how variants of a run are made.
    layers says which copper layers it may route on, top to bottom.
    Call finish() with the result to put it on a board.
    """
    os.makedirs(work, exist_ok=True)
    base = os.path.splitext(pcb)[0]
    at = lambda name: os.path.join(work, name)
    shutil.copy(pcb, at("placed.kicad_pcb"))
    seed_project(base + ".kicad_pro", at("placed.kicad_pro"), ground, classes, first, rounding)
    for name in ("seed", "seed2"):   # the copies are loaded with the same project settings
        shutil.copy(at("placed.kicad_pro"), at(name + ".kicad_pro"))
    print(kicad("seed", at("placed.kicad_pcb"), hand, at("seed.kicad_pcb"), at("seed.dsn")), flush=True)
    score = _run(work, "signals", at("seed.dsn"), at("signals.ses"), layers, passes, tuple(ignore) + (GROUND_CLASS,), options)
    print("Freerouting, signals:", score, flush=True)
    print(kicad("reseed", at("seed.kicad_pcb"), at("signals.ses"), at("seed2.kicad_pcb"), at("seed2.dsn")), flush=True)
    score = _run(work, "ground", at("seed2.dsn"), at("ground.ses"), layers, ground_passes, ignore, options)
    print("Freerouting, ground and what was left:", score, flush=True)
    return [at("signals.ses"), at("ground.ses")]


def finish(pcb, hand, sessions):
    """Put the hand-laid copper and the sessions on the board itself, add the zones and fill them."""
    return kicad("finish", pcb, hand, *sessions)
