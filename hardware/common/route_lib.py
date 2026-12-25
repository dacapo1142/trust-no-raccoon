"""A small grid router for the boards generate_board.py makes.

Runs on system Python with numpy, scipy and Pillow. route_kicad.py, run by
KiCad's Python, supplies the pad geometry and writes the result back.

On its own it does not finish a dense board, because it cannot push tracks
aside. The boards are routed with Freerouting (freeroute.py), and this router
joins the few connections Freerouting leaves open: it searches every 0.1 mm,
so it finds a gap that is there, and it may take up and re-lay tracks that are
in the way.

The board is rasterised at RES mm. Tracks run on a grid of STEP raster cells
on the layers the geometry file names: "F" (F.Cu), "I" (In2.Cu) and "B" (B.Cu)
on four layers, with "J" (In3.Cu) between them on six. The other inner layers
are ground planes. A cell is open to a net when every piece of foreign copper is at least
its clearance plus half the track width away, measured with a distance
transform, so the spacing rules hold by construction. A net is joined piece by
piece with A*, nearest pair of pads first. When a net cannot be joined, the
router finds the cheapest way through the tracks of other nets, takes those
nets up, routes this one and then routes them again.

Copper put down by hand (track, via and zone called before route_all) is never
taken up. Run KiCad's DRC on the result: the raster is an approximation.
"""
import collections
import fnmatch
import heapq
import json
import math
import os
import subprocess

import copper_graph
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

RES = 0.05     # raster cell in mm
STEP = 2       # routing grid in raster cells: 0.1 mm
MARGIN = 0.03  # added to every clearance; shapes are also drawn one cell fat, so the raster errs on the safe side
HOLE = 0.25    # clearance from a bare hole to foreign copper
# Added to the width a via is tested with when the router looks for the nearest place a via fits, in ground(),
# stitch() and via_inside(). Such a via lands on the very edge of what the raster allows, and beside a
# diagonal track that was 0.137 mm from it where 0.15 mm is the rule.
VIA_SPARE = 0.1
KICAD_PY = os.path.expanduser("~/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3")
HERE = os.path.dirname(os.path.abspath(__file__))
LAYERS = "FIB"   # when the geometry file does not say
SQ2 = math.sqrt(2)
MOVES = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
         (1, 1, SQ2), (1, -1, SQ2), (-1, 1, SQ2), (-1, -1, SQ2)]


def kicad(*args):
    out = subprocess.run([KICAD_PY, os.path.join(HERE, "route_kicad.py"), *args], capture_output=True, text=True,
                         env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    if out.returncode:
        raise SystemExit(out.stderr[-2000:])
    return out.stdout.strip().splitlines()[-1]


class Router:
    def __init__(self, geo, project, size, edge=0.3, via=(0.6, 0.3), plane="GND", bare=("FID",)):
        """geo: geometry JSON from route_kicad.py. project: the .kicad_pro, for the net classes. size: (w, h) in mm.

        plane is the net of the In1.Cu plane: everything of that net with a hole or via counts as joined.
        bare lists reference prefixes whose pads have a wide solder mask opening that copper must stay out of.
        """
        self.plane = plane
        self.geo = json.load(open(geo))
        self.layers = self.geo.get("layers", LAYERS)   # routable layers, top to bottom
        self.nl = len(self.layers)
        self.w, self.h = size
        self.nx, self.ny = int(round(self.w / RES)) + 1, int(round(self.h / RES)) + 1
        self.gx, self.gy = (self.nx - 1) // STEP + 1, (self.ny - 1) // STEP + 1
        self.via_d, self.via_drill = via
        ns = json.load(open(project))["net_settings"]
        self.classes = {c["name"]: (c["track_width"], c["clearance"]) for c in ns["classes"]}
        self.patterns = [(p["pattern"], p["netclass"]) for p in ns["netclass_patterns"]]
        self.ids, self.names = {"": 0}, [""]
        self.clear = [0.0]                                  # clearance by net id
        self.fixed_copper = np.zeros((self.nl, self.ny, self.nx), np.int32)   # pads, holes, hand-laid copper: never taken up
        self.loose = np.zeros((self.nl, self.ny, self.nx), np.int32)          # what the router laid: may be taken up again
        self.copper = self.fixed_copper                                 # during set-up; both together afterwards
        self.by_hand = True                                             # until route_all starts, copper is fixed
        self.check_hand = True                                          # off while copper of a routed board is loaded
        self.soft_cost = 12.0                                           # see _astar: the price of crossing a laid track
        self.spare = []                                                 # nets route_all never takes up
        self.smd = np.zeros((self.nl, self.ny, self.nx), bool)          # surface pads, where no via may go
        self.fixed = np.zeros((self.nl, self.ny, self.nx), bool)        # shut to every net: keep-outs, board edge
        self.cost = np.ones((self.nl, self.gy, self.gx), np.float32)    # cost of a step, per layer
        self.pads = {}                                      # net -> [pad]
        self.links = {}                                     # net -> [(x, y)] where its layers are joined: holes, vias
        self.forbid_on = {}                                 # (net, layer index) -> where the net may not be on that layer
        self.tracks, self.vias, self.zones, self.failed = [], [], [], []
        self.misses = []                                    # (net, ref, pad, width, reason) for every failed try
        self.relaxed = np.zeros((self.ny, self.nx), bool)   # where only the smallest clearance applies
        self.forbid = {}                                    # net -> bool raster it must stay out of
        self.via_free = np.zeros((self.ny, self.nx), bool)  # where the router may not drop a via of its own
        self.shut = np.zeros((self.nl, self.ny, self.nx), bool)   # per layer: where the router lays no track
        yy, xx = np.mgrid[0:self.ny, 0:self.nx]
        near = np.minimum.reduce([xx, yy, self.nx - 1 - xx, self.ny - 1 - yy]) * RES
        self.edge = near                                    # distance to the board outline
        self.edge_clear = edge
        for k in self.geo["keepouts"]:
            self.fixed |= self._poly(k["poly"])[None]
        self.keep_dist = (ndimage.distance_transform_edt(~self.fixed[0]) * RES if self.fixed.any()
                          else np.full((self.ny, self.nx), 1e9))
        for p in self.geo["pads"]:
            nid = self.net_id(p["net"])
            for layer in p["layers"]:
                li = self.layers.index(layer)
                if p["poly"]:
                    m = self._poly(p["poly"])
                    if p["ref"].startswith(tuple(bare)):
                        m = ndimage.binary_dilation(m, iterations=int(round(0.75 / RES)))   # its mask opening
                    self.fixed_copper[li][m] = nid if nid else -1
                    if not p["drill"]:
                        self.smd[li] |= m
                if p["drill"]:   # the hole itself; a bare one keeps copper further off
                    grow = 0.0 if p["plated"] else 2 * (HOLE - min(c[1] for c in self.classes.values()))
                    m = self._line([(p["x"], p["y"]), (p["x"], p["y"])], max(p["drill"]) + grow)
                    self.fixed_copper[li][m & (self.fixed_copper[li] == 0)] = nid if nid else -1
            if p["net"] and not p["net"].startswith("unconnected"):
                self.pads.setdefault(p["net"], []).append(p)
                if p["drill"] and p["plated"]:
                    self.links.setdefault(p["net"], []).append((p["x"], p["y"]))
        self.copper = self.fixed_copper.copy()

    # ------------------------------------------------------------ helpers
    def net_id(self, name):
        if name not in self.ids:
            self.ids[name] = len(self.names)
            self.names.append(name)
            self.clear.append(self.net_class(name)[1])
        return self.ids[name]

    def net_class(self, name):
        bare = name.lstrip("/")
        for pattern, cls in self.patterns:
            if fnmatch.fnmatchcase(bare, pattern) or fnmatch.fnmatchcase(name, pattern):
                return self.classes[cls]
        return self.classes["Default"]

    def _poly(self, pts, fat=True):
        im = Image.new("1", (self.nx, self.ny), 0)
        ImageDraw.Draw(im).polygon([(x / RES, y / RES) for x, y in pts], fill=1, outline=1)
        m = np.array(im, bool)
        return ndimage.binary_dilation(m, structure=np.ones((3, 3))) if fat else m

    def _line(self, pts, width):
        im = Image.new("1", (self.nx, self.ny), 0)
        d = ImageDraw.Draw(im)
        px, r = [(x / RES, y / RES) for x, y in pts], width / RES / 2 + 1.0
        if len(px) > 1 and px[0] != px[-1]:
            d.line(px, fill=1, width=int(math.ceil(width / RES)) + 2)
        for x, y in px:
            d.ellipse([x - r, y - r, x + r, y + r], fill=1)
        return np.array(im, bool)

    def node(self, x, y):
        return int(round(y / RES / STEP)), int(round(x / RES / STEP))

    def xy(self, j, i):
        return round(i * STEP * RES, 4), round(j * STEP * RES, 4)

    # ------------------------------------------------ copper put down by hand
    def track(self, net, layer, pts, width=None):
        """A track along pts. Also used for what the router finds."""
        width = width or self.net_class(net)[0]
        nid, li = self.net_id(net), self.layers.index(layer)
        m = self._line(pts, width)
        (self.fixed_copper if self.by_hand else self.loose)[li][m] = nid
        self.copper[li][m] = nid
        for a, b in zip(pts, pts[1:]):
            if a != b:
                self.tracks.append({"net": net, "layer": layer, "a": list(a), "b": list(b), "w": width, "hand": self.by_hand})

    def via(self, net, x, y, d=None, drill=None):
        d, drill = d or self.via_d, drill or self.via_drill
        if not (0 <= x <= self.w and 0 <= y <= self.h):   # the raster would be read at the far end of the board
            raise SystemExit("via of %s at (%.2f, %.2f) is outside the router's grid" % (net, x, y))
        nid = self.net_id(net)
        m = self._line([(x, y), (x, y)], d)
        if self.by_hand and self.check_hand:     # a via placed by hand must itself be clear of everything
            need = self.net_class(net)[1]
            near = ndimage.binary_dilation(m, iterations=int(math.ceil(need / RES)))
            for li in range(self.nl):
                other = self.copper[li][near]
                clash = set(other[(other != 0) & (other != nid)].tolist())
                if clash and not self.relaxed[int(round(y / RES)), int(round(x / RES))]:
                    raise SystemExit("via of %s at (%.2f, %.2f) is too close to %s on %s" % (
                        net, x, y, ", ".join(self.names[c] if c > 0 else "a hole or bare pad" for c in clash), self.layers[li]))
        for li in range(self.nl):
            (self.fixed_copper if self.by_hand else self.loose)[li][m] = nid
            self.copper[li][m] = nid
        self.vias.append({"net": net, "x": x, "y": y, "d": d, "drill": drill, "hand": self.by_hand})
        self.links.setdefault(net, []).append((x, y))

    def zone(self, net, layer, name, poly, priority=0, solid=False, clearance=None, reserve=True):
        """A filled zone. reserve keeps other nets from routing through it on that layer."""
        z = {"net": net, "layer": layer, "name": name, "poly": [list(p) for p in poly], "priority": priority, "solid": solid}
        if clearance:
            z["clearance"] = clearance
        self.zones.append(z)
        if reserve and layer in self.layers:
            li, nid = self.layers.index(layer), self.net_id(net)
            m = self._poly(poly) & (self.copper[li] == 0)
            self.fixed_copper[li][m] = nid
            self.copper[li][m] = nid

    def relax(self, box):
        """Inside box only the smallest clearance applies, as a DRC rule must also say: pin escapes of fine-pitch parts."""
        x0, y0, x1, y1 = [int(round(v / RES)) for v in box]
        self.relaxed[max(y0, 0):max(y1 + 1, 0), max(x0, 0):max(x1 + 1, 0)] = True

    def keep_out(self, net, box, inside=True, layers=None):
        """Keep a net out of box on every layer, or with inside=False, keep it within box. layers: only on
        these layers; a via needs every layer, so it stays out of the box as well."""
        x0, y0, x1, y1 = [int(round(v / RES)) for v in box]
        m = np.zeros((self.ny, self.nx), bool)
        m[max(y0, 0):max(y1 + 1, 0), max(x0, 0):max(x1 + 1, 0)] = True
        m = m if inside else ~m
        if layers is None:
            self.forbid[net] = self.forbid.get(net, np.zeros((self.ny, self.nx), bool)) | m
        else:
            for layer in layers:
                key = (net, self.layers.index(layer))
                self.forbid_on[key] = self.forbid_on.get(key, np.zeros((self.ny, self.nx), bool)) | m

    def no_vias(self, box):
        """The router drops no via inside box. Vias placed by hand are not affected."""
        x0, y0, x1, y1 = [int(round(v / RES)) for v in box]
        self.via_free[max(y0, 0):max(y1 + 1, 0), max(x0, 0):max(x1 + 1, 0)] = True

    def no_tracks(self, box, layers):
        """The router lays no track and no via inside box on these layers. Copper put down by hand is not affected."""
        x0, y0, x1, y1 = [int(round(v / RES)) for v in box]
        for layer in layers:
            self.shut[self.layers.index(layer), max(y0, 0):max(y1 + 1, 0), max(x0, 0):max(x1 + 1, 0)] = True

    def penalty(self, layer, box, factor):
        """Make steps inside box (x0, y0, x1, y1) on a layer cost more, to keep stray nets out of an area."""
        (j0, i0), (j1, i1) = self.node(box[0], box[1]), self.node(box[2], box[3])
        self.cost[self.layers.index(layer), max(j0, 0):max(j1 + 1, 0), max(i0, 0):max(i1 + 1, 0)] *= factor

    # ------------------------------------------------------------- routing
    def _blocked(self, net, width, layers=None, copper=None):
        """Per layer: raster cells where the centre of a track of this net and width may not be."""
        copper = self.copper if copper is None else copper
        layers = layers or self.layers
        nid, clr = self.net_id(net), self.net_class(net)[1]
        table = np.array(self.clear)
        values = sorted({v for v in self.clear if v > 0} | {clr})
        shut = self.fixed[0] | (self.edge < self.edge_clear + width / 2) | (self.keep_dist < width / 2 + MARGIN)
        if net in self.forbid:
            shut = shut | self.forbid[net]
        out = []
        for li in range(self.nl):
            if self.layers[li] not in layers:
                out.append(np.ones((self.ny, self.nx), bool))
                continue
            c = copper[li]
            layer_shut = shut | ndimage.binary_dilation(self.shut[li], iterations=int(math.ceil(width / 2 / RES))) \
                if self.shut[li].any() else shut
            if (net, li) in self.forbid_on:
                layer_shut = layer_shut | self.forbid_on[(net, li)]
            foreign = (c != 0) & (c != nid)
            their = np.where(c > 0, table[np.maximum(c, 0)], values[0])   # holes and unnamed copper: the smallest
            b = layer_shut.copy()
            for v in values:
                m = foreign & (their == v)
                if m.any():
                    b |= ndimage.distance_transform_edt(~m) * RES < max(clr, v) + width / 2 + MARGIN
            if self.relaxed.any() and foreign.any():
                loose = layer_shut | (ndimage.distance_transform_edt(~foreign) * RES < values[0] + width / 2 + MARGIN)
                b = np.where(self.relaxed, loose, b)
            out.append(b)
        return out

    def _via_ok(self, blocked_v, pad_gap=0.05):
        """Nodes where a via fits, given the blocked maps for a track as wide as the via. pad_gap: the copper
        of the via stays this far from every surface-mount pad, also from one of its own net, so that solder
        mask can lie between the two and solder is not drawn off the pad into the hole."""
        ok = ~(np.logical_or.reduce(blocked_v) | self.via_free | np.logical_or.reduce(self.shut))
        for li in (0, self.nl - 1):
            if self.smd[li].any():
                ok &= ndimage.distance_transform_edt(~self.smd[li]) * RES > self.via_d / 2 + pad_gap
        return ok[::STEP, ::STEP]

    def _pieces(self, net):
        """Number the separate pieces of a net's copper, per node. Holes and vias join the layers; 0 is no copper."""
        nid = self.net_id(net)
        labs, total = [], 0
        for li in range(self.nl):
            lab, n = ndimage.label(self.copper[li] == nid, structure=np.ones((3, 3)))
            lab[lab > 0] += total
            labs.append(lab)
            total += n
        parent = list(range(total + 1))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        first = None
        for x, y in self.links.get(net, []):
            r, c = int(round(y / RES)), int(round(x / RES))
            here = [int(lab[r, c]) for lab in labs if lab[r, c]]
            for other in here[1:]:
                parent[find(other)] = find(here[0])
            if net == self.plane and here:      # the plane joins every hole and via of its net
                first = first or here[0]
                parent[find(here[0])] = find(first)
        root = np.array([find(a) for a in range(total + 1)], np.int32)
        return np.stack([root[lab[::STEP, ::STEP]] for lab in labs])

    def _pad_nodes(self, pad, open_):
        """Nodes on a pad from which a track may leave: inside its copper and clear of its neighbours."""
        nid = self.net_id(pad["net"])
        out = []
        j0, i0 = self.node(pad["x"], pad["y"])
        for li, layer in enumerate(self.layers):
            if layer not in pad["layers"]:
                continue
            for j in range(max(j0 - 12, 0), min(j0 + 13, self.gy)):
                for i in range(max(i0 - 12, 0), min(i0 + 13, self.gx)):
                    if open_[li][j, i] and self.copper[li][j * STEP, i * STEP] == nid:
                        x, y = self.xy(j, i)
                        if self._inside(pad, x, y):
                            out.append((li, j, i))
        return out

    @staticmethod
    def _inside(pad, x, y):
        pts = pad["poly"]
        if not pts:
            return False
        inside = False
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                inside = not inside
        return inside

    def _groups(self, net, pads, access):
        """Which piece of the net's copper each pad belongs to. A pad no node falls on is a piece of its own."""
        piece = self._pieces(net)
        of = []
        for k, p in enumerate(pads):
            ids = {int(piece[n]) for n in access[k]}
            ids |= {int(piece[(self.layers.index(l),) + self.node(p["x"], p["y"])]) for l in p["layers"]}
            ids.discard(0)
            of.append(min(ids) if ids else -(k + 1))
        return piece, of

    def _pairs(self, pads, of, skip=()):
        return sorted((abs(pads[a]["x"] - pads[b]["x"]) + abs(pads[a]["y"] - pads[b]["y"]), a, b)
                      for a in range(len(pads)) for b in range(len(pads))
                      if of[a] != of[b] and (min(of[a], of[b]), max(of[a], of[b])) not in skip)

    def _ends(self, piece, of, access, a, b, mask=None):
        """Source nodes of the piece of pad a, and goal nodes of the piece of pad b."""
        src = (piece == of[a]) if of[a] > 0 else np.zeros((self.nl, self.gy, self.gx), bool)
        dst = (piece == of[b]) if of[b] > 0 else np.zeros((self.nl, self.gy, self.gx), bool)
        if mask is not None:
            src, dst = src & mask, dst & mask
        for n in access[a]:
            src[n] = True
        goals = set(access[b]) | {tuple(int(v) for v in n) for n in np.argwhere(dst)}
        return src, goals

    def route(self, net, widths=None, layers=None, via_cost=20.0, quiet=True):
        """Join every pad of a net. widths: track widths to try, widest first. Returns the pieces left apart."""
        pads = self.pads.get(net, [])
        if len(pads) < 2:
            return 0
        widths = widths or [self.net_class(net)[0]]
        layers = layers or self.layers
        via_ok = self._via_ok(self._blocked(net, self.via_d)) if len(layers) > 1 else None
        left = len(pads)
        for w in widths:
            left = self._route(net, w, layers, via_cost, via_ok)
            if not left:
                break
        self.failed = [f for f in self.failed if f[0] != net]
        if left:
            self.failed.append((net, left))
        return left

    def _route(self, net, width, layers, via_cost, via_ok, tries=6):
        pads = self.pads[net]
        blocked = self._blocked(net, width, layers)
        open_ = [~b[::STEP, ::STEP] for b in blocked]
        access = [self._pad_nodes(p, open_) for p in pads]
        given_up = set()
        while True:
            piece, of = self._groups(net, pads, access)
            if len(set(of)) < 2:
                return 0
            pairs = self._pairs(pads, of, given_up)
            if not pairs or tries <= 0:
                return len(set(of)) - 1
            _, a, b = pairs[0]
            src, goals = self._ends(piece, of, access, a, b, np.stack(open_))
            path = None
            if goals and src.any():
                path = self._astar(src, goals, blocked, via_ok, via_cost, self.node(pads[b]["x"], pads[b]["y"]))
            if path is None:
                given_up.add((min(of[a], of[b]), max(of[a], of[b])))
                tries -= 1
                self.misses.append((net, pads[b]["ref"], pads[b]["num"], width,
                                    "no path" if goals and src.any() else "no way off the pad"))
                continue
            self._lay(net, path, width)

    def _astar(self, src, goals, blocked, via_ok, via_cost, aim, soft=None):
        """Cheapest path from the src nodes to any goal node.

        blocked are the full-resolution maps: a step is taken only if the raster cell half-way is free too.
        soft, if given, are the maps with the loose copper taken away. Cells shut only by loose copper may
        then be crossed at self.soft_cost each, which is how the nets in the way are found. A low price finds
        the shortest way through; a high one finds the way through the fewest tracks.
        """
        soft_cost = self.soft_cost
        gy, gx = self.gy, self.gx
        aj, ai = aim
        hard = soft if soft is not None else blocked
        best, prev, heap = {}, {}, []
        for li, j, i in np.argwhere(src):
            n = (int(li), int(j), int(i))
            best[n] = 0.0
            heapq.heappush(heap, (max(abs(j - aj), abs(i - ai)), 0.0, n))
        cost = self.cost
        while heap:
            f, g, n = heapq.heappop(heap)
            if g > best.get(n, 1e18):
                continue
            if n in goals:
                path = [n]
                while n in prev:
                    n = prev[n]
                    path.append(n)
                return path[::-1]
            li, j, i = n
            hb, fb = hard[li], blocked[li]
            r, c = j * STEP, i * STEP
            for dj, di, step in MOVES:
                j2, i2 = j + dj, i + di
                if not (0 <= j2 < gy and 0 <= i2 < gx):
                    continue
                m = (li, j2, i2)
                r2, c2 = j2 * STEP, i2 * STEP
                if (hb[r2, c2] or hb[r + dj, c + di]) and m not in goals:
                    continue
                g2 = g + step * cost[li, j2, i2]
                if soft is not None and (fb[r2, c2] or fb[r + dj, c + di]):
                    g2 += soft_cost
                if g2 < best.get(m, 1e18):
                    best[m], prev[m] = g2, n
                    dj2, di2 = abs(j2 - aj), abs(i2 - ai)
                    heapq.heappush(heap, (g2 + max(dj2, di2) + 0.414 * min(dj2, di2), g2, m))
            if via_ok is not None and via_ok[j, i]:
                for l2 in range(self.nl):
                    if l2 != li and not hard[l2][r, c]:
                        g2 = g + via_cost + (soft_cost if soft is not None and blocked[l2][r, c] else 0.0)
                        m = (l2, j, i)
                        if g2 < best.get(m, 1e18):
                            best[m], prev[m] = g2, n
                            heapq.heappush(heap, (g2 + max(abs(j - aj), abs(i - ai)), g2, m))
        return None

    def _anchor(self, net, layer, x, y, reach=0.3):
        """Where a track ending at (x, y) has to end for KiCad to count it as joined to the net's copper there:
        the centre of a via, the end of a track, or failing those the nearest point on a track's centre line.
        None when the point lies on a pad, or nothing of the net is within reach."""
        if any(layer in p["layers"] and self._inside(p, x, y) for p in self.pads.get(net, [])):
            return None
        # Just outside a pad of the net: a node of the 0.1 mm grid in the pad's raster image need not lie in the
        # pad itself, and a track that ends 0.03 mm outside a pad is not joined to it for KiCad. The anchor is
        # then a point 0.06 mm inside the pad's outline.
        best = None
        for p in self.pads.get(net, []):
            if layer not in p["layers"] or not p["poly"]:
                continue
            for a, b in zip(p["poly"], p["poly"][1:] + p["poly"][:1]):
                dx, dy = b[0] - a[0], b[1] - a[1]
                k = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy))) if (dx or dy) else 0.0
                qx, qy = a[0] + k * dx, a[1] + k * dy
                d = math.hypot(qx - x, qy - y)
                if d <= reach and (best is None or d < best[0]):
                    best = (d, qx, qy, p)
        if best:
            d, qx, qy, p = best
            n = math.hypot(p["x"] - qx, p["y"] - qy) or 1.0
            return qx + (p["x"] - qx) / n * 0.06, qy + (p["y"] - qy) / n * 0.06
        ends, lines = [], []
        for v in self.vias:
            if v["net"] == net:
                ends.append((math.hypot(v["x"] - x, v["y"] - y), v["x"], v["y"]))
        for t in self.tracks:
            if t["net"] != net or t["layer"] != layer:
                continue
            (ax, ay), (bx, by) = t["a"], t["b"]
            ends += [(math.hypot(ax - x, ay - y), ax, ay), (math.hypot(bx - x, by - y), bx, by)]
            dx, dy = bx - ax, by - ay
            k = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy))) if (dx or dy) else 0.0
            lines.append((math.hypot(ax + k * dx - x, ay + k * dy - y), ax + k * dx, ay + k * dy))
        for found in (ends, lines):
            near = [f for f in found if f[0] <= reach]
            if near:
                return min(near)[1:]
        return None

    def _join(self, net, layer, x, y, width, to=None):
        """A last short segment from a grid node to the exact place where the net's copper is. The grid is
        0.1 mm; a track that ends beside a centre line overlaps it in copper, but KiCad does not see a joint.
        The segment is only laid where it keeps its clearance."""
        to = to or self._anchor(net, layer, x, y)
        if not to or math.hypot(to[0] - x, to[1] - y) <= 0.001:
            return
        shut = self._blocked(net, width)[self.layers.index(layer)]
        n = max(2, int(math.ceil(math.hypot(to[0] - x, to[1] - y) / (RES / 2))))
        rows = np.clip(np.rint((y + (to[1] - y) * np.arange(n + 1) / n) / RES).astype(int), 0, self.ny - 1)
        cols = np.clip(np.rint((x + (to[0] - x) * np.arange(n + 1) / n) / RES).astype(int), 0, self.nx - 1)
        if not shut[rows, cols].any():
            self.track(net, layer, [(x, y), (round(to[0], 4), round(to[1], 4))], width)

    def mend(self, net):
        """Join the ends of a net's tracks that stop just short of its copper: a pad missed by a hair, a centre
        line beside the end. In the raster these count as joined, so the router sees nothing to do, while
        KiCad reports the connection open. Returns the number of ends it joined."""
        self.by_hand = False
        before = len(self.tracks)
        for t in [t for t in self.tracks if t["net"] == net and not t["hand"]]:
            for x, y in (t["a"], t["b"]):
                others = [o for o in self.tracks if o["net"] == net and o["layer"] == t["layer"] and o is not t]
                if any(math.hypot(e[0] - x, e[1] - y) <= 0.001 for o in others for e in (o["a"], o["b"])):
                    continue
                if any(v["net"] == net and math.hypot(v["x"] - x, v["y"] - y) <= 0.001 for v in self.vias):
                    continue
                to = self._anchor(net, t["layer"], x, y)
                if to:
                    self._join(net, t["layer"], x, y, t["w"], to)
        return len(self.tracks) - before

    def _lay(self, net, path, width):
        first = (self.layers[path[0][0]],) + self.xy(path[0][1], path[0][2])
        last = (self.layers[path[-1][0]],) + self.xy(path[-1][1], path[-1][2])
        before = [self._anchor(net, *first), self._anchor(net, *last)]   # looked up before the path is laid
        run = [path[0]]
        for a, b in zip(path, path[1:]):
            if a[0] != b[0]:
                self._emit(net, run, width)
                x, y = self.xy(a[1], a[2])
                self.via(net, x, y)
                run = [b]
            else:
                run.append(b)
        self._emit(net, run, width)
        for (layer, x, y), to in zip((first, last), before):
            if to:
                self._join(net, layer, x, y, width, to)

    def _emit(self, net, run, width):
        if len(run) < 2:
            return
        pts = [self.xy(run[0][1], run[0][2])]
        for a, b, c in zip(run, run[1:], run[2:]):
            if (b[1] - a[1], b[2] - a[2]) != (c[1] - b[1], c[2] - b[2]):
                pts.append(self.xy(b[1], b[2]))
        pts.append(self.xy(run[-1][1], run[-1][2]))
        self.track(net, self.layers[run[0][0]], pts, width)

    # ------------------------------------------------- taking nets up again
    def rip(self, net):
        """Take up everything the router laid for a net."""
        self.tracks = [t for t in self.tracks if t["net"] != net or t["hand"]]
        gone = [v for v in self.vias if v["net"] == net and not v["hand"]]
        self.vias = [v for v in self.vias if v["net"] != net or v["hand"]]
        for v in gone:
            self.links[net].remove((v["x"], v["y"]))
        self.loose[self.loose == self.net_id(net)] = 0
        self.copper = np.where(self.loose != 0, self.loose, self.fixed_copper)

    def _in_the_way(self, net, width, via_cost):
        """Nets whose loose copper blocks the nearest pieces of this net from each other."""
        pads = self.pads[net]
        blocked = self._blocked(net, width)
        keep = self.fixed_copper   # what may not be crossed: fixed copper and the tracks of the spared nets
        if self.spare:
            keep = np.where(np.isin(self.loose, [self.net_id(n) for n in self.spare]), self.loose, self.fixed_copper)
        soft = self._blocked(net, width, copper=keep)
        access = [self._pad_nodes(p, [~b[::STEP, ::STEP] for b in soft]) for p in pads]
        piece, of = self._groups(net, pads, access)
        via_soft = self._via_ok(self._blocked(net, self.via_d, copper=keep))
        nid = self.net_id(net)
        reach = int(math.ceil((max(self.clear) + max(width, self.via_d) / 2 + 2 * MARGIN) / RES))
        for _, a, b in self._pairs(pads, of)[:3]:
            src, goals = self._ends(piece, of, access, a, b)
            if not goals or not src.any():
                continue
            path = self._astar(src, goals, blocked, via_soft, via_cost, self.node(pads[b]["x"], pads[b]["y"]), soft=soft)
            if path is None:
                continue
            victims = set()
            for k, (li, j, i) in enumerate(path):
                r, c = j * STEP, i * STEP
                via = (k and path[k - 1][0] != li) or (k + 1 < len(path) and path[k + 1][0] != li)
                near = self.loose[:, max(r - reach, 0):r + reach + 1, max(c - reach, 0):c + reach + 1]
                if blocked[li][r, c] or via:
                    victims |= set(np.unique(near if via else near[li]).tolist())
            victims -= {0, nid}
            if victims:
                return [self.names[v] for v in victims]
        return []

    def _state(self):
        return ([dict(t) for t in self.tracks], [dict(v) for v in self.vias], {k: list(v) for k, v in self.links.items()},
                self.loose.copy(), self.fixed_copper.copy(), list(self.failed), list(self.misses))

    def _restore(self, state):
        self.tracks, self.vias, self.links, self.loose, self.fixed_copper, self.failed, self.misses = state
        self.copper = np.where(self.loose != 0, self.loose, self.fixed_copper)

    def route_all(self, order, widths, via_cost=20.0, rips=3, log=None, spare=(), most=None):
        """Route the nets in order. A net that cannot be joined may have other nets taken up for it.

        widths: net -> list of widths, widest first. spare lists nets that are never taken up. most is the
        largest number of nets that may be taken up for one net. The nets taken up are laid again at once, and
        if one of them, or the net itself, cannot be joined then, everything is put back as it was: a take-up
        never leaves the board with more open nets than before. rips is kept for older callers and not used.
        """
        self.by_hand = False
        self.spare = list(spare)
        for net in order:
            if not self.route(net, widths(net), via_cost=via_cost):
                continue
            victims = [v for v in self._in_the_way(net, widths(net)[-1], via_cost) if v not in spare]   # spared nets are only near
            if not victims or (most is not None and len(victims) > most):
                if log and victims:
                    log("  %s: left open, in the way are %s" % (net, ", ".join(victims)))
                continue
            state = self._state()
            for v in victims + [net]:
                self.rip(v)
            if any(self.route(n, widths(n), via_cost=via_cost) for n in [net] + victims):
                self._restore(state)
                self.failed = [f for f in self.failed if f[0] != net] + [(net, 1)]
                if log:
                    log("  %s: left open, taking up %s did not help" % (net, ", ".join(victims)))
            elif log:
                log("  %s: joined after taking up %s" % (net, ", ".join(victims)))

    def _hole_free(self, net):
        """Nodes where one more via of the net keeps its hole 0.25 mm from the holes the net already has.
        Copper of one net may touch, so nothing else stops two of its vias from sitting on each other."""
        im = Image.new("1", (self.nx, self.ny), 1)
        d = ImageDraw.Draw(im)
        spots = [(v["x"], v["y"], v["drill"]) for v in self.vias if v["net"] == net]
        spots += [(p["x"], p["y"], max(p["drill"])) for p in self.pads.get(net, []) if p["drill"]]
        for x, y, drill in spots:
            r = (HOLE + self.via_drill / 2 + drill / 2 + 0.05) / RES
            d.ellipse([x / RES - r, y / RES - r, x / RES + r, y / RES + r], fill=0)
        return np.array(im, bool)[::STEP, ::STEP]

    def _joined(self, net):
        """Node maps per layer of the net's copper that is joined to the plane through a hole or via."""
        pieces = self._pieces(net)
        for x, y in self.links.get(net, []):
            j, i = self.node(x, y)
            here = [int(pieces[li, j, i]) for li in range(self.nl) if pieces[li, j, i]]
            if here:
                return pieces == here[0]
        return np.zeros_like(pieces, bool)

    def _to_via(self, net, starts, li, reach, width, blocked, via_ok, linked):
        """A track on layer li from one of the start nodes to the nearest place for a via of the net, or to a hole
        or via it has. Lays the track and the via and returns True, or False when there is none within reach."""
        best, prev, heap, found = {}, {}, [], None
        for n in starts:
            best[n] = 0.0
            heapq.heappush(heap, (0.0, n))
        while heap:
            g, n = heapq.heappop(heap)
            if g > best[n] or g > reach:
                continue
            _, j, i = n
            if via_ok[j, i] or linked[j, i]:
                found = n
                break
            for dj, di, step in MOVES:
                j2, i2 = j + dj, i + di
                if (0 <= j2 < self.gy and 0 <= i2 < self.gx and not blocked[li][j2 * STEP, i2 * STEP]
                        and not blocked[li][j * STEP + dj, i * STEP + di]):
                    m = (li, j2, i2)
                    if g + step < best.get(m, 1e18):
                        best[m], prev[m] = g + step, n
                        heapq.heappush(heap, (g + step, m))
        if found is None:
            return False
        path = [found]
        while path[-1] in prev:
            path.append(prev[path[-1]])
        if len(path) > 1:
            self._emit(net, path[::-1], width)
        if linked[found[1], found[2]]:
            self._join(net, self.layers[li], *self.xy(found[1], found[2]), width)
        else:
            self.via(net, *self.xy(found[1], found[2]))
        return True

    def ground(self, net=None, reach=40, width=0.25):
        """Give every surface pad of the plane net that is not joined to the plane a via, or a track to copper
        that has one. Pads that already reach a hole or via through tracks are left as they are.
        Returns the number of pads it could not help."""
        net = net or self.plane
        self.by_hand = False
        blocked = self._blocked(net, width)
        open_ = [~b[::STEP, ::STEP] for b in blocked]
        joined, left = self._joined(net), 0
        self.helpless = []   # (reference, pad) of the pads it could not help
        for p in self.pads.get(net, []):
            if p["drill"]:
                continue
            li = self.layers.index(p["layers"][0])
            j, i = self.node(p["x"], p["y"])
            if joined[li, j, i]:
                continue
            via_ok = self._via_ok(self._blocked(net, self.via_d + VIA_SPARE), pad_gap=0.1) & self._hole_free(net)
            if self._to_via(net, self._pad_nodes(p, open_), li, reach, width, blocked, via_ok, joined[li]):
                joined = self._joined(net)
            else:
                left += 1
                self.helpless.append((p["ref"], p["num"]))
        return left

    def stitch(self, net, near=1.0, reach=4.0, widths=(0.25, 0.15), pad_gaps=(0.2, 0.1)):
        """Give every surface pad of a net that has a plane or pour of its own a via close by.

        route() and ground() only see to it that a pad is joined to its net somewhere; a capacitor's pad may
        then reach the plane through centimetres of thin track. Here a pad that has no hole or via of its net
        within `near` mm of track gets one: a short track on the pad's layer to the nearest place where a via
        fits, at most `reach` mm long. pad_gaps: the gap kept between the via and every pad, tried in turn.
        Returns (vias made, [(reference, pad) that got none])."""
        self.by_hand = False
        made, far = 0, []
        none = np.zeros((self.gy, self.gx), bool)
        tracks = {w: self._blocked(net, w) for w in widths}
        open_ = {w: [~b[::STEP, ::STEP] for b in tracks[w]] for w in widths}
        fits = {gap: self._via_ok(self._blocked(net, self.via_d + VIA_SPARE), pad_gap=gap) for gap in pad_gaps}
        # How far each pad is from a via is measured along the tracks as they are, not in the raster: there a
        # pad and a track of its net that pass 0.1 mm apart look joined.
        adj = copper_graph.graph(net, self.tracks, self.vias, self.geo["pads"], names=tuple(self.layers))
        is_hole = copper_graph.hole_test(net, self.vias, self.geo["pads"])
        for p in self.pads.get(net, []):
            if p["drill"]:
                continue
            li = self.layers.index(p["layers"][0])
            got = copper_graph.nearest(adj, ("pad", p["ref"], p["num"]), is_hole)
            if got and got[0] <= near:
                continue
            # A pad that has a via further off than `near` gets another only if that one is nearer. The
            # distance just found runs from the pad's centre; the search below starts at the pad's nodes, up
            # to the pad's half diagonal nearer. That much is taken off, and 0.1 mm more: without it a pad
            # with no room close by got one more via, beside the last, every time this ran.
            half = max(math.hypot(q[0] - p["x"], q[1] - p["y"]) for q in p["poly"])
            limit = min(reach, got[0] - half - 0.1) if got else reach
            if limit <= 0.3:
                continue
            free = self._hole_free(net)
            for gap, w in [(g, w) for g in pad_gaps for w in widths]:
                starts = self._pad_nodes(p, open_[w])
                if starts and self._to_via(net, starts, li, limit / (RES * STEP), w, tracks[w], fits[gap] & free, none):
                    made += 1
                    break
            else:
                far.append((p["ref"], p["num"]))
        return made, far

    def via_inside(self, poly, net=None, inset=0.3):
        """Drop a via of the plane net inside a polygon of its own copper, as near the middle as one fits.
        Returns its place; None when the net already has a hole or via inside, or when no via fits."""
        net = net or self.plane
        self.by_hand = False
        inside = self._poly(poly, fat=False)
        if any(inside[int(round(y / RES)), int(round(x / RES))] for x, y in self.links.get(net, [])):
            return None
        via_ok = self._via_ok(self._blocked(net, self.via_d + VIA_SPARE), pad_gap=0.1) & self._hole_free(net)
        tight = ndimage.binary_erosion(inside, iterations=int(round(inset / RES)))
        for mask in (tight, inside):
            ok = mask[::STEP, ::STEP][:self.gy, :self.gx] & via_ok
            if ok.any():
                js, is_ = np.nonzero(ok)
                cj, ci = np.nonzero(mask)[0].mean() / STEP, np.nonzero(mask)[1].mean() / STEP
                k = int(np.argmin((js - cj) ** 2 + (is_ - ci) ** 2))
                x, y = self.xy(int(js[k]), int(is_[k]))
                self.via(net, x, y)
                return x, y
        return None

    def widen(self, net, widths):
        """Widen the tracks the router laid for a net, each as far as the copper round it allows.

        widths: the widths to try, widest first. A track keeps its width when none of them fits. Returns the
        length widened in mm. An autorouter that falls back to a narrow track lays the whole connection
        narrow, also where there is room for more.
        """
        gained = 0.0
        maps = {}
        for t in self.tracks:
            if t["net"] != net or t.get("hand"):
                continue
            li = self.layers.index(t["layer"])
            (ax, ay), (bx, by) = t["a"], t["b"]
            length = math.hypot(bx - ax, by - ay)
            steps = max(1, int(math.ceil(length / (RES / 2))))
            for w in widths:
                if w <= t["w"] + 0.001:
                    break
                if w not in maps:   # tested as 0.06 mm wider than it will be: the raster is 0.05 mm
                    maps[w] = self._blocked(net, w + 0.06)
                rows = np.clip(np.rint((ay + (by - ay) * np.arange(steps + 1) / steps) / RES).astype(int), 0, self.ny - 1)
                cols = np.clip(np.rint((ax + (bx - ax) * np.arange(steps + 1) / steps) / RES).astype(int), 0, self.nx - 1)
                if not maps[w][li][rows, cols].any():
                    t["w"] = w
                    gained += length
                    break
        return gained

    # -------------------------------------------------------------- output
    def missing(self):
        """Pads the last width tried could not reach, as (net, ref, pad, reason)."""
        last = {}
        for net, ref, num, width, why in self.misses:
            last[(net, ref, num)] = why
        nets = {n for n, _ in self.failed}
        return [(n, ref, num, why) for (n, ref, num), why in last.items() if n in nets]

    def save(self, path):
        with open(path, "w") as f:
            json.dump({"tracks": self.tracks, "vias": self.vias, "zones": self.zones}, f)
