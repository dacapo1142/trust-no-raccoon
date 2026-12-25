"""Schematic checks shared by every project's check_schematic.py.

Compares the KiCad netlist with the generator's intent file, runs ERC, checks
that symbol pins have footprint pads, and checks net classes by name.
"""
import csv
import json
import os
import re
import subprocess
import tempfile
from collections import Counter, defaultdict

import kicad_cli
from sch_lib import KICAD, find, parse

CLI = kicad_cli.quiet()   # kicad-cli, started so that it does not show in the Dock


def check(root, project, intent_path, class_expect, placement=None):
    """Run all checks and return the exit code.

    class_expect is a list of (net, net class). placement is an optional
    placement.csv to compare references and footprints with a placed board.
    """
    sch = os.path.join(root, f"{project}.kicad_sch")
    fails = []

    def fail(msg):
        fails.append(msg)
        print("FAIL", msg)

    def run(*args):
        subprocess.run([CLI, *args], check=True, capture_output=True)

    tmp = tempfile.mkdtemp()
    net_path, erc_path = os.path.join(tmp, "n.net"), os.path.join(tmp, "e.json")
    run("sch", "export", "netlist", "--format", "kicadsexpr", "-o", net_path, sch)
    run("sch", "erc", "--format", "json", "--severity-all", "-o", erc_path, sch)

    erc = json.load(open(erc_path))
    counts = Counter((v["severity"], v["type"]) for s in erc["sheets"] for v in s["violations"])
    print("ERC:", sum(counts.values()), "violations", dict(counts))
    for s in erc["sheets"]:
        for v in s["violations"]:
            print("   ", v["severity"], v["type"], v["description"][:90], [i["description"][:40] for i in v["items"]][:2])
    if any(sev == "error" for sev, _ in counts):
        fail("ERC reports errors")

    tree = parse(open(net_path, encoding="utf8").read())
    parts = json.load(open(intent_path))["parts"]
    comps = {str(find(c, "ref")[0][1]): c for c in find(find(tree, "components")[0], "comp")}
    nets = {}
    nodes = defaultdict(list)
    classes = {}
    for n in find(find(tree, "nets")[0], "net"):
        name = str(find(n, "name")[0][1])
        short = name.rsplit("/", 1)[-1] if name.startswith("/") else name
        if name.startswith("Net-(") or name.startswith("unconnected-"):
            short = name
        classes[short] = str(find(n, "class")[0][1]) if find(n, "class") else ""
        for node in find(n, "node"):
            ref, pin = str(find(node, "ref")[0][1]), str(find(node, "pin")[0][1])
            nets[(ref, pin)] = short
            nodes[short].append((ref, pin))

    # 1. every pin ended up on the net the generator asked for
    real = [r for r in comps if not r.startswith("#")]
    if set(real) != set(parts):
        fail(f"parts differ: {sorted(set(real) ^ set(parts))}")
    bad = 0
    for ref, info in parts.items():
        for pin, want in info["pins"].items():
            got = nets.get((ref, pin))
            if want is None:
                if got and not got.startswith("unconnected-"):
                    fail(f"{ref}.{pin} should be open, is on {got}"); bad += 1
            elif got != want:
                fail(f"{ref}.{pin} wanted {want}, got {got}"); bad += 1
    total = sum(len(i["pins"]) for i in parts.values())
    print(f"Net round trip: {total} pins, {bad} mismatches")

    # 2. symbol pins and footprint pads agree
    def pads(fp):
        lib, name = fp.split(":", 1)
        local = os.path.join(root, f"{lib}.pretty")
        shared = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"{lib}.pretty")
        base = next((d for d in (local, shared) if os.path.isdir(d)), f"{KICAD}/footprints/{lib}.pretty")
        text = open(f"{base}/{name}.kicad_mod", encoding="utf8").read()
        return {p for p in re.findall(r'\(pad "([^"]*)"', text) if p}

    libpins = {}
    for lp in find(find(tree, "libparts")[0], "libpart"):
        key = (str(find(lp, "lib")[0][1]), str(find(lp, "part")[0][1]))
        libpins[key] = {str(find(p, "num")[0][1]) for p in find(find(lp, "pins")[0], "pin")} if find(lp, "pins") else set()
    placeholder, checked = [], 0
    for ref in real:
        fp = str(find(comps[ref], "footprint")[0][1]) if find(comps[ref], "footprint") else ""
        if not fp:
            fail(f"{ref} has no footprint"); continue
        src = find(comps[ref], "libsource")[0]
        key = (str(find(src, "lib")[0][1]), str(find(src, "part")[0][1]))
        have, want = pads(fp), libpins.get(key, set())
        if not have and want:
            placeholder.append(ref); continue
        checked += 1
        if want - have:
            fail(f"{ref} {fp}: symbol pins without pads {sorted(want - have)}")
        if have - want:
            print(f"note {ref} {fp}: pads without symbol pins {sorted(have - want)}")
    print(f"Pin to pad: {checked} parts compared, no-pad placeholders {placeholder}")

    # 3. compare with placement.csv
    if placement:
        board = {r["ref"]: r for r in csv.DictReader(open(placement))}
        missing = sorted(set(board) - set(real))
        new = sorted(set(real) - set(board))
        changed = sorted(r for r in set(board) & set(real) if parts[r]["fp"] != board[r]["footprint"])
        print("On the board, not in the schematic:", missing)
        print("In the schematic, not on the board:", len(new))
        print("Footprint differs from the board:", [(r, board[r]["footprint"].split(":")[1], parts[r]["fp"].split(":")[1]) for r in changed])

    # 4. nets
    single = sorted(n for n, v in nodes.items() if len(v) == 1 and not n.startswith("unconnected-"))
    print("Single-pin nets:", single)
    for net, cls in class_expect:
        if classes.get(net) != cls:
            fail(f"net {net}: class {classes.get(net)}, wanted {cls}")
    print("Net classes checked. By class:", dict(Counter(classes.values())))
    print("Status:", dict(Counter(parts[r]["status"] for r in real)))
    print("Result:", "FAILED " + str(len(fails)) if fails else "OK")
    return 1 if fails else 0


def check_board(root, project):
    """Run KiCad DRC with the schematic parity test on a board and return the exit code.

    Unrouted connections and silkscreen warnings are counted but do not fail:
    a board that is only placed has plenty of both.
    """
    tmp = os.path.join(tempfile.mkdtemp(), "drc.json")
    subprocess.run([CLI, "pcb", "drc", "--schematic-parity", "--severity-all", "--all-track-errors", "--format", "json", "-o", tmp,
                    os.path.join(root, f"{project}.kicad_pcb")], check=True, capture_output=True)
    drc = json.load(open(tmp))
    fails = []
    parity = drc.get("schematic_parity", [])
    print("Schematic parity:", len(parity), "issues")
    for v in parity:
        print("   ", v["type"], v["description"][:100], [i["description"][:40] for i in v["items"]][:2])
    if parity:
        fails.append("board and schematic differ")
    counts = Counter((v["severity"], v["type"]) for v in drc.get("violations", []))
    print("DRC:", dict(counts))
    silk = ("silk_overlap", "silk_over_copper", "silk_edge_clearance")
    for v in drc.get("violations", []):
        if v["type"] not in silk:
            print("   ", v["severity"], v["type"], v["description"][:100], [i["description"][:45] for i in v["items"]][:2])
    if any(t not in silk for _, t in counts):
        fails.append("DRC reports problems other than silkscreen")
    print("Connections left to route:", len(drc.get("unconnected_items", [])))
    print("Result:", "FAILED " + "; ".join(fails) if fails else "OK")
    return 1 if fails else 0
