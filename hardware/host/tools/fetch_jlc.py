#!/usr/bin/env python3
"""Read every part of jlc_parts.py from JLCPCB's parts library and its footprint from EasyEDA (system Python).

    python3 tools/fetch_jlc.py

Writes tools/jlc_library.json, which export_fab.py reads. Nothing but the C numbers of the table goes out.

For each part: maker, part number, package, basic or extended library, stock, prices, and the footprint
JLCPCB's own library has for it. The footprint is what JLCPCB turns by the rotation of the placement file
and puts at its coordinates, so export_fab.py lays it over the pads of the board to find both numbers.

Needs the package easyeda2kicad (pip install easyeda2kicad) for the footprints; the library record comes
from a public endpoint of jlcpcb.com that answers without a login.
"""
import datetime
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import jlc_parts  # noqa: E402

OUT = os.path.join(HERE, "jlc_library.json")
SEARCH = "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList/v2"
UNIT = 0.254   # EasyEDA's footprint unit, 10 mil, in mm


def library(code):
    """The record of one C number in JLCPCB's parts library."""
    body = json.dumps({"keyword": code, "currentPage": 1, "pageSize": 25, "searchSource": "search"})
    for attempt in range(4):
        out = subprocess.run(["curl", "-sS", "-m", "30", "-X", "POST", SEARCH, "-H", "Content-Type: application/json",
                              "-d", body], capture_output=True, text=True).stdout
        try:
            hits = ((json.loads(out).get("data") or {}).get("componentPageInfo") or {}).get("list") or []
        except ValueError:
            hits = []
        for c in hits:
            if c.get("componentCode") == code:
                prices = sorted((p.get("startNumber", 0), p.get("productPrice")) for p in c.get("componentPrices") or [])
                return {"brand": c.get("componentBrandEn"), "model": c.get("componentModelEn"),
                        "package": c.get("componentSpecificationEn"), "library": c.get("componentLibraryType"),
                        # 2 on the two parts the user's notes name as standard-assembly only (ESP32-S3-MINI-1,
                        # SK6805-EC15), 0 on every part of this board: taken to mean "standard only".
                        "product_type": c.get("componentProductType"),
                        "stock": c.get("stockCount"), "prices": prices,
                        "least": c.get("leastPatchNumber") or 0, "loss": c.get("lossNumber") or 0,
                        "describe": c.get("describe")}
        time.sleep(2)
    raise SystemExit("%s: not found in JLCPCB's parts library" % code)


def footprint(api, code):
    """The pads of JLCPCB's footprint for a part, in mm from the footprint's origin, y down as EasyEDA has it."""
    cad = None
    for wait in (0, 30, 60, 120, 240, 480):   # EasyEDA answers 403 for a while after some fifteen requests in a row
        if wait:
            print("  EasyEDA refused %s, waiting %d s" % (code, wait), flush=True)
        time.sleep(wait)
        cad = api.get_cad_data_of_component(lcsc_id=code)
        if cad:
            break
    if not cad:
        raise SystemExit("%s: EasyEDA gave no footprint. Run again: what was read is kept." % code)
    data = cad["packageDetail"]["dataStr"]
    ox, oy = float(data["head"]["x"]), float(data["head"]["y"])
    pads = []
    for line in data["shape"]:
        f = line.split("~")
        if f[0] != "PAD":
            continue
        pads.append({"n": f[8], "shape": f[1], "x": round((float(f[2]) - ox) * UNIT, 4), "y": round((float(f[3]) - oy) * UNIT, 4),
                     "w": round(float(f[4]) * UNIT, 4), "h": round(float(f[5]) * UNIT, 4), "layer": f[6],
                     "hole": round(float(f[9] or 0) * UNIT, 4), "rot": float(f[11] or 0)})
    # The pins of JLCPCB's symbol, number to name: for a part with two pads this is the only thing that
    # says which pad is which end (the cathode of a diode).
    pins = {}
    for line in cad.get("dataStr", {}).get("shape", []):
        seg = line.split("^^")
        if line.startswith("P~") and len(seg) > 4:
            name, number = seg[3].split("~"), seg[4].split("~")
            if len(name) > 4 and len(number) > 4:
                pins[number[4]] = name[4]
    # The body of the part as their footprint draws it (EasyEDA's component-shape layer, 99): for a part
    # whose body lies to one side of its pads this tells which way the part points.
    body = None
    for line in data["shape"]:
        f = line.split("~")
        if f[0] == "SOLIDREGION" and f[1] == "99":
            pts = re.findall(r"(-?\d+\.?\d*)[ ,](-?\d+\.?\d*)", f[3])
            xs = [(float(a) - ox) * UNIT for a, _ in pts]
            ys = [(float(b) - oy) * UNIT for _, b in pts]
            if xs:
                box = [min(xs), min(ys), max(xs), max(ys)]
                body = box if body is None else [min(body[0], box[0]), min(body[1], box[1]), max(body[2], box[2]), max(body[3], box[3])]
    return {"title": cad["packageDetail"].get("title"), "pads": pads, "pins": pins,
            "body": [round(v, 3) for v in body] if body else None}


def save(parts):
    with open(OUT, "w") as f:
        json.dump({"read": datetime.date.today().isoformat(), "parts": parts}, f, indent=1, ensure_ascii=False)


def main():
    from easyeda2kicad.easyeda.easyeda_api import EasyedaApi
    api = EasyedaApi()
    # Footprints do not change from day to day and are kept from the last run (--footprints reads them
    # again); stock and prices are read every time.
    kept = {}
    if os.path.exists(OUT) and "--footprints" not in sys.argv:
        kept = {c: r["footprint"] for c, r in json.load(open(OUT))["parts"].items()
                if r.get("footprint") and "pins" in r["footprint"]}
    parts = {}
    for code in jlc_parts.numbers():
        rec = library(code)
        if code in kept:
            rec["footprint"] = kept[code]
        else:
            rec["footprint"] = footprint(api, code)
            time.sleep(4)
        parts[code] = rec
        save(parts)
        print("%-10s %-28s %-26s %-7s stock %-9s %s, %d pads" % (code, (rec["brand"] or "")[:28], (rec["model"] or "")[:26],
              rec["library"], rec["stock"], rec["footprint"]["title"], len(rec["footprint"]["pads"])), flush=True)
        time.sleep(0.3)
    print("wrote", OUT, "with", len(parts), "parts")


if __name__ == "__main__":
    main()
