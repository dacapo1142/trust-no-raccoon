"""The KiCad half of routing: read a placed board's geometry, write copper back, and talk to an autorouter.

Needs KiCad's bundled Python (pcbnew). The callers run on system Python and
start this file as a subprocess:

    route_kicad.py extract board.kicad_pcb geometry.json
    route_kicad.py apply   board.kicad_pcb routes.json
    route_kicad.py seed    board.kicad_pcb hand.json seed.kicad_pcb seed.dsn
    route_kicad.py reseed  seed.kicad_pcb stage1.ses seed2.kicad_pcb seed2.dsn
    route_kicad.py finish  board.kicad_pcb hand.json stage1.ses [stage2.ses ...]
    route_kicad.py tracks  board.kicad_pcb tracks.json
    route_kicad.py prune   board.kicad_pcb ids.json
    route_kicad.py islands board.kicad_pcb GND islands.json
    route_kicad.py move    board.kicad_pcb moves.json
    route_kicad.py delete  board.kicad_pcb ids.json

extract and apply serve the grid router in route_lib.py. The others serve an
external autorouter that reads Specctra files (Freerouting, see freeroute.py).
seed writes a copy of the board with the hand-laid copper locked in place and
exports it as a .dsn file. reseed puts a session on that copy, locks what the
router laid and exports again, so a second run can only add to the first.
finish puts the hand-laid copper and the sessions on the board itself, adds
the zones and fills them. tracks lists the tracks and vias of a board, for
checks KiCad's DRC does not make. prune deletes the vias and track ends that
KiCad's DRC reports as dangling. islands lists the pieces of a net's pours on
the outer layers that have no via or plated hole in them. move shifts single
track corners, for the last hundredths of a millimetre of clearance. delete
takes named tracks and vias off the board.

Coordinates in the JSON files are millimetres from the board's auxiliary
origin, which a generator puts on the top-left corner or wherever its placement
data counts from, seen from the top. Layers are "F", "I" (In2.Cu) and "B", and on a
six-layer board also "J" (In3.Cu). In1.Cu, and In4.Cu on six layers, are
ground planes and carry no tracks.
"""
import json
import math
import sys

import pcbnew

LAYER = {"F": pcbnew.F_Cu, "I": pcbnew.In2_Cu, "J": pcbnew.In3_Cu, "B": pcbnew.B_Cu,
         "G": pcbnew.In1_Cu, "H": pcbnew.In4_Cu}
MADE = "ROUTER_"   # zones this script made carry this prefix, so apply can replace them


def _routable(board):
    """The letters of the layers that carry tracks, top to bottom."""
    return "FIJB" if board.GetCopperLayerCount() >= 6 else "FIB"


def _copper(board):
    """Every copper layer of the board, top to bottom."""
    inner = (pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu)[:board.GetCopperLayerCount() - 2]
    return (pcbnew.F_Cu,) + inner + (pcbnew.B_Cu,)


def _origin(board):
    o = board.GetDesignSettings().GetAuxOrigin()
    return pcbnew.ToMM(o.x), pcbnew.ToMM(o.y)


def _chain(chain, ox, oy):
    return [[round(pcbnew.ToMM(chain.CPoint(i).x) - ox, 4), round(pcbnew.ToMM(chain.CPoint(i).y) - oy, 4)]
            for i in range(chain.PointCount())]


def extract(pcb, out):
    b = pcbnew.LoadBoard(pcb)
    ox, oy = _origin(b)
    box = b.GetBoardEdgesBoundingBox()
    routable = _routable(b)
    data = {"origin": [ox, oy], "layers": routable,
            "board": [round(pcbnew.ToMM(box.GetWidth()), 3), round(pcbnew.ToMM(box.GetHeight()), 3)],
            "pads": [], "keepouts": [], "parts": {}}
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        fp.BuildCourtyardCaches()
        side = "B" if fp.GetLayer() == pcbnew.B_Cu else "F"
        cb = fp.GetCourtyard(pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd).BBox()
        data["parts"][ref] = {"side": side, "x": round(pcbnew.ToMM(fp.GetPosition().x) - ox, 4),
                              "y": round(pcbnew.ToMM(fp.GetPosition().y) - oy, 4),
                              "box": [round(pcbnew.ToMM(cb.GetLeft()) - ox, 3), round(pcbnew.ToMM(cb.GetTop()) - oy, 3),
                                      round(pcbnew.ToMM(cb.GetRight()) - ox, 3), round(pcbnew.ToMM(cb.GetBottom()) - oy, 3)]}
        for p in fp.Pads():
            layers = [n for n in routable if p.IsOnLayer(LAYER[n])]
            attr = p.GetAttribute()
            hole = attr in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
            if not layers and not hole:
                continue   # paste or mask apertures only
            poly = []
            if layers:
                ps = p.GetEffectivePolygon(LAYER[layers[0]], pcbnew.ERROR_INSIDE)
                if ps.OutlineCount():
                    poly = _chain(ps.Outline(0), ox, oy)
            d = p.GetDrillSize()
            data["pads"].append({
                "ref": ref, "num": p.GetNumber(), "net": p.GetNetname(),
                "x": round(pcbnew.ToMM(p.GetPosition().x) - ox, 4), "y": round(pcbnew.ToMM(p.GetPosition().y) - oy, 4),
                "layers": routable if hole else "".join(layers), "poly": poly,
                "drill": [round(pcbnew.ToMM(d.x), 3), round(pcbnew.ToMM(d.y), 3)] if hole else None,
                "plated": attr == pcbnew.PAD_ATTRIB_PTH})
        for z in fp.Zones():
            if z.GetIsRuleArea() and (z.GetDoNotAllowTracks() or z.GetDoNotAllowVias()):
                data["keepouts"].append({"name": ref, "poly": _chain(z.Outline().Outline(0), ox, oy)})
    for z in b.Zones():
        if z.GetIsRuleArea() and (z.GetDoNotAllowTracks() or z.GetDoNotAllowVias()):
            data["keepouts"].append({"name": z.GetZoneName(), "poly": _chain(z.Outline().Outline(0), ox, oy)})
    with open(out, "w") as f:
        json.dump(data, f)
    print("extracted %d pads, %d keep-outs" % (len(data["pads"]), len(data["keepouts"])))


def apply(pcb, routes):
    """Replace every track, via and router-made zone of the board with the ones in routes.json."""
    with open(routes) as f:
        r = json.load(f)
    b = pcbnew.LoadBoard(pcb)
    ox, oy = _origin(b)
    vec = lambda x, y: pcbnew.VECTOR2I_MM(ox + x, oy + y)
    _clear(b)
    nets = b.GetNetsByName()

    def net(name):
        if not nets.has_key(name):
            raise SystemExit("no such net on the board: " + name)
        return nets[name]

    for t in r["tracks"]:
        s = pcbnew.PCB_TRACK(b)
        s.SetStart(vec(*t["a"]))
        s.SetEnd(vec(*t["b"]))
        s.SetWidth(pcbnew.FromMM(t["w"]))
        s.SetLayer(LAYER[t["layer"]])
        s.SetNet(net(t["net"]))
        s.SetLocked(bool(t.get("hand")))
        b.Add(s)
    for v in r["vias"]:
        via = pcbnew.PCB_VIA(b)
        via.SetPosition(vec(v["x"], v["y"]))
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(v["d"]))
        via.SetDrill(pcbnew.FromMM(v["drill"]))
        via.SetNet(net(v["net"]))
        via.SetLocked(bool(v.get("hand")))
        b.Add(via)
    for zd in r["zones"]:
        _zone(b, zd)
    b.BuildConnectivity()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(pcb, b, True)
    print("applied %d tracks, %d vias, %d zones" % (len(r["tracks"]), len(r["vias"]), len(r["zones"])))


def _clear(b):
    """Delete every track and via, and the zones this script made.

    Delete, not Remove: Remove hands the item to Python, and when Python frees a few hundred of them KiCad's
    module loses its classes (zones and the net list then come back as bare objects without methods).
    """
    for item in [z for z in b.Zones() if z.GetZoneName().startswith(MADE)] + list(b.GetTracks()):
        b.Delete(item)


def _hand(b, hand):
    """Tracks and vias laid down by hand. They are locked: the Specctra export marks locked copper as fixed,
    and the session import keeps it."""
    ox, oy = _origin(b)
    nets = b.GetNetsByName()
    for t in hand["tracks"]:
        s = pcbnew.PCB_TRACK(b)
        s.SetStart(pcbnew.VECTOR2I_MM(ox + t["a"][0], oy + t["a"][1]))
        s.SetEnd(pcbnew.VECTOR2I_MM(ox + t["b"][0], oy + t["b"][1]))
        s.SetWidth(pcbnew.FromMM(t["w"]))
        s.SetLayer(LAYER[t["layer"]])
        s.SetNet(nets[t["net"]])
        s.SetLocked(True)
        b.Add(s)
    for v in hand["vias"]:
        via = pcbnew.PCB_VIA(b)
        via.SetPosition(pcbnew.VECTOR2I_MM(ox + v["x"], oy + v["y"]))
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(v["d"]))
        via.SetDrill(pcbnew.FromMM(v["drill"]))
        via.SetNet(nets[v["net"]])
        via.SetLocked(True)
        b.Add(via)


def _zone(b, zd):
    ox, oy = _origin(b)
    z = pcbnew.ZONE(b)
    z.SetLayer(LAYER[zd["layer"]])
    z.SetNet(b.GetNetsByName()[zd["net"]])
    z.SetZoneName("%s%s" % (MADE, zd["name"]))
    z.SetAssignedPriority(zd.get("priority", 0))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if zd.get("solid") else pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetMinThickness(pcbnew.FromMM(zd.get("min_width", 0.2)))
    z.SetThermalReliefGap(pcbnew.FromMM(0.2))
    z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.3))
    if "clearance" in zd:
        z.SetLocalClearance(pcbnew.FromMM(zd["clearance"]))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    o = z.Outline()
    o.NewOutline()
    for x, y in zd["poly"]:
        p = pcbnew.VECTOR2I_MM(ox + x, oy + y)
        o.Append(p.x, p.y)
    b.Add(z)


def _keep_out(b, pts, layers, tracks):
    """A rule area that keeps the router's vias out, and its tracks too if tracks is set. pts are board mm."""
    ox, oy = _origin(b)
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True)
    ls = pcbnew.LSET()
    for layer in layers:
        ls.AddLayer(layer)
    z.SetLayerSet(ls)
    z.SetZoneName(MADE + "SEED")
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowTracks(tracks)
    z.SetDoNotAllowZoneFills(False)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    o = z.Outline()
    o.NewOutline()
    for x, y in pts:
        p = pcbnew.VECTOR2I_MM(ox + x, oy + y)
        o.Append(p.x, p.y)
    b.Add(z)


def _export(b, out_pcb, out_dsn):
    b.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
    b.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_SIGNAL)
    if b.GetCopperLayerCount() >= 6:
        b.SetLayerType(pcbnew.In3_Cu, pcbnew.LT_SIGNAL)
        b.SetLayerType(pcbnew.In4_Cu, pcbnew.LT_POWER)
    b.BuildConnectivity()
    pcbnew.SaveBoard(out_pcb, b, True)
    if not pcbnew.ExportSpecctraDSN(b, out_dsn):
        raise SystemExit("KiCad could not write " + out_dsn)


def seed(pcb, hand_json, out_pcb, out_dsn):
    """A copy of the placed board for the autorouter, and its Specctra file.

    The copy is loaded with the project file that lies next to it, so the
    caller can put the net classes the router should use there. A Specctra
    file cannot say everything the board knows, so the copy differs from the
    board in four ways:

    - KiCad writes every rule area as a keep-out, also the ones that only name
      a region or only stop zone fills. Those are left out.
    - The boxes in hand["novia"] become via keep-outs, the ones in
      hand["notrack"] keep-outs for tracks and vias on their layers.
    - A fiducial's pad clearance is not exported. Each fiducial gets a keep-out
      on its own layer, as wide as its solder mask opening or its clearance.
    - The signal layers inside are marked as such and the ground planes as planes.
    """
    with open(hand_json) as f:
        hand = json.load(f)
    b = pcbnew.LoadBoard(pcb)
    ox, oy = _origin(b)
    _clear(b)
    _hand(b, hand)
    for z in [z for z in b.Zones() if z.GetIsRuleArea() and not (z.GetDoNotAllowTracks() or z.GetDoNotAllowVias())]:
        b.Delete(z)
    every = _copper(b)
    for x0, y0, x1, y1 in hand.get("novia", ()):
        _keep_out(b, ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), every, False)
    for area in hand.get("notrack", ()):
        x0, y0, x1, y1 = area["box"]
        _keep_out(b, ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), [LAYER[n] for n in area["layers"]], True)
    fiducials = 0
    for fp in b.GetFootprints():
        if not fp.GetReference().startswith("FID"):
            continue
        for p in fp.Pads():
            layer = pcbnew.B_Cu if p.IsOnLayer(pcbnew.B_Cu) else pcbnew.F_Cu
            mask = pcbnew.B_Mask if layer == pcbnew.B_Cu else pcbnew.F_Mask
            half = pcbnew.ToMM(p.GetSize(layer).x) / 2
            clear = p.GetLocalClearance()
            reach = half + max(pcbnew.ToMM(clear) if clear else 0.0, pcbnew.ToMM(p.GetSolderMaskExpansion(mask))) + 0.05
            cx, cy = pcbnew.ToMM(p.GetPosition().x) - ox, pcbnew.ToMM(p.GetPosition().y) - oy
            r = reach / math.cos(math.pi / 16)   # a 16-sided ring round the circle
            _keep_out(b, [(cx + r * math.cos(k * math.pi / 8), cy + r * math.sin(k * math.pi / 8)) for k in range(16)],
                      (layer,), True)
            fiducials += 1
    _export(b, out_pcb, out_dsn)
    print("seed: %d hand tracks, %d hand vias, %d via keep-outs, %d fiducial keep-outs" % (
        len(hand["tracks"]), len(hand["vias"]), len(hand.get("novia", ())), fiducials))


def reseed(seed_pcb, ses, out_pcb, out_dsn):
    """Put a session on the seed copy, lock everything and export again for the next run."""
    b = pcbnew.LoadBoard(seed_pcb)
    fixed = len(b.GetTracks())
    if not pcbnew.ImportSpecctraSES(b, ses):
        raise SystemExit("KiCad could not read " + ses)
    for t in b.GetTracks():
        t.SetLocked(True)
    _export(b, out_pcb, out_dsn)
    print("reseed: %d tracks and vias locked, %d of them from the session" % (len(b.GetTracks()), len(b.GetTracks()) - fixed))


def finish(pcb, hand_json, *sessions):
    """Put the hand-laid copper and the router's sessions on the placed board, add the zones and fill them.

    A session only holds what its run added, and importing one removes every
    track that is not locked. So each session is locked before the next one
    is read, and at the end only the hand-laid copper stays locked. Tracks
    narrower than hand["least"] are widened to it; KiCad's DRC then shows
    whether one of them needed to be narrow.
    """
    with open(hand_json) as f:
        hand = json.load(f)
    b = pcbnew.LoadBoard(pcb)
    _clear(b)
    _hand(b, hand)
    by_hand = {t.m_Uuid.AsString() for t in b.GetTracks()}
    for ses in sessions:
        for t in b.GetTracks():
            t.SetLocked(True)
        if not pcbnew.ImportSpecctraSES(b, ses):
            raise SystemExit("KiCad could not read " + ses)
    least, widened = pcbnew.FromMM(hand.get("least", 0.0)), 0
    drill = {pcbnew.FromMM(d): pcbnew.FromMM(h) for d, h in hand.get("via_sizes", ())}   # diameter -> drill
    # The router ends many tracks with a stub of half a micrometre to the exact centre of a pin. They carry
    # nothing, and KiCad reports some of them as dangling.
    for t in [t for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T and t.m_Uuid.AsString() not in by_hand
              and t.GetLength() < pcbnew.FromMM(0.01)]:
        b.Delete(t)
    for t in b.GetTracks():
        t.SetLocked(t.m_Uuid.AsString() in by_hand)
        if t.Type() == pcbnew.PCB_VIA_T:
            want = drill.get(t.GetWidth(pcbnew.F_Cu))
            if want and not t.IsLocked() and t.GetDrill() != want:
                t.SetDrill(want)   # the router now and then pairs a via with the drill of a larger one
        elif t.GetWidth() < least:
            t.SetWidth(least)   # the router's neck-down at a pin
            widened += 1
    for zd in hand.get("zones", ()):
        _zone(b, zd)
    b.BuildConnectivity()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(pcb, b, True)
    tracks = [t for t in b.GetTracks()]
    vias = sum(1 for t in tracks if t.Type() == pcbnew.PCB_VIA_T)
    print("finish: %d tracks and %d vias on the board, %d of them laid by hand, %d widened to %.2f mm, %d zones added" % (
        len(tracks) - vias, vias, len(by_hand), widened, hand.get("least", 0.0), len(hand.get("zones", ()))))


def tracks(pcb, out):
    """Every track and via of a board: net, net class, layer, width, ends."""
    b = pcbnew.LoadBoard(pcb)
    ox, oy = _origin(b)
    data = {"tracks": [], "vias": []}
    for t in b.GetTracks():
        item = {"net": t.GetNetname(), "class": t.GetNetClassName(), "locked": t.IsLocked()}
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            item.update(x=round(pcbnew.ToMM(p.x) - ox, 4), y=round(pcbnew.ToMM(p.y) - oy, 4),
                        d=pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)), drill=pcbnew.ToMM(t.GetDrill()))
            data["vias"].append(item)
        else:
            a, e = t.GetStart(), t.GetEnd()
            item.update(layer=b.GetLayerName(t.GetLayer()), w=pcbnew.ToMM(t.GetWidth()), length=round(pcbnew.ToMM(t.GetLength()), 4),
                        a=[round(pcbnew.ToMM(a.x) - ox, 4), round(pcbnew.ToMM(a.y) - oy, 4)],
                        b=[round(pcbnew.ToMM(e.x) - ox, 4), round(pcbnew.ToMM(e.y) - oy, 4)])
            data["tracks"].append(item)
    with open(out, "w") as f:
        json.dump(data, f)
    print("tracks: %d tracks, %d vias" % (len(data["tracks"]), len(data["vias"])))


def prune(pcb, ids_json):
    """Delete dangling vias and cut back dangling track ends. Locked items stay.

    ids.json lists the UUIDs of the items KiCad's DRC reports as dangling. A track segment whose end dangles
    may still carry a connection further along: a via or another track of its net can sit on it. Such a
    segment is shortened to the last thing on it; it is deleted only when nothing is on it but what holds
    its other end.
    """
    with open(ids_json) as f:
        ids = set(json.load(f))
    b = pcbnew.LoadBoard(pcb)
    ox, oy = _origin(b)
    xy = lambda p: (pcbnew.ToMM(p.x) - ox, pcbnew.ToMM(p.y) - oy)
    items = list(b.GetTracks())
    is_via = {id(t): t.Type() == pcbnew.PCB_VIA_T for t in items}
    named = [t for t in items if t.m_Uuid.AsString() in ids and not t.IsLocked()]
    doomed = [t for t in named if is_via[id(t)]]
    going = {id(t) for t in doomed}
    points = {}   # net -> [(x, y, reach, item)]: via centres and track ends, with how far their copper reaches
    for t in items:
        if id(t) in going:
            continue
        if is_via[id(t)]:
            points.setdefault(t.GetNetCode(), []).append(xy(t.GetPosition()) + (pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) / 2, t))
        else:
            for p in (t.GetStart(), t.GetEnd()):
                points.setdefault(t.GetNetCode(), []).append(xy(p) + (pcbnew.ToMM(t.GetWidth()) / 2, t))
    pads = {}
    for fp in b.GetFootprints():
        for p in fp.Pads():
            pads.setdefault(p.GetNetCode(), []).append(p)
    cuts = []
    for t in named:
        if is_via[id(t)]:
            continue
        ends = (t.GetStart(), t.GetEnd())
        half = pcbnew.ToMM(t.GetWidth()) / 2
        others = [(px, py, reach) for px, py, reach, other in points.get(t.GetNetCode(), ())
                  if other is not t and (is_via[id(other)] or other.GetLayer() == t.GetLayer())]

        def held(k):   # does a track end, a via or a pad of the net sit exactly on this end?
            x, y = xy(ends[k])
            return (any(math.hypot(px - x, py - y) < 0.01 for px, py, reach in others)
                    or any(p.IsOnLayer(t.GetLayer()) and p.HitTest(ends[k]) for p in pads.get(t.GetNetCode(), ())))

        state = [held(0), held(1)]
        if all(state):
            continue          # KiCad sees a gap this test does not: leave it alone
        if not any(state):
            doomed.append(t)  # an island
            continue
        free_k = state.index(False)
        free, hold = xy(ends[free_k]), xy(ends[1 - free_k])
        dx, dy = free[0] - hold[0], free[1] - hold[1]
        length, last = math.hypot(dx, dy), 0.0
        for px, py, reach in others:
            along = ((px - hold[0]) * dx + (py - hold[1]) * dy) / length if length else 0.0
            off = abs((px - hold[0]) * dy - (py - hold[1]) * dx) / length if length else 0.0
            if 0.02 < along <= length and off <= half + reach:
                last = max(last, along)
        if last <= 0.02:
            doomed.append(t)
        elif last < length - 0.001:
            cuts.append((t, free_k, pcbnew.VECTOR2I_MM(ox + hold[0] + dx * last / length, oy + hold[1] + dy * last / length)))
    for t, which, end in cuts:
        (t.SetStart if which == 0 else t.SetEnd)(end)
    deleted, cut = len(doomed), len(cuts)
    for t in doomed:
        b.Delete(t)
    b.BuildConnectivity()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(pcb, b, True)
    print("prune: %d deleted, %d cut back" % (deleted, cut))


def islands(pcb, net, out):
    """Pieces of the pours of a net on F.Cu and B.Cu that contain no via and no plated hole of the net.

    KiCad keeps a piece of a pour that touches a pad. If the pad has no via of its own, pad and piece hang
    loose together, and the DRC reports it as one zone not connected to another without saying where.
    """
    b = pcbnew.LoadBoard(pcb)
    ox, oy = _origin(b)
    code = b.GetNetsByName()[net].GetNetCode()
    links = [t.GetPosition() for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetCode() == code]
    links += [p.GetPosition() for fp in b.GetFootprints() for p in fp.Pads()
              if p.GetNetCode() == code and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
    found = []
    for z in b.Zones():
        if z.GetIsRuleArea() or z.GetNetCode() != code:
            continue
        for name, layer in (("F", pcbnew.F_Cu), ("B", pcbnew.B_Cu)):
            if not z.IsOnLayer(layer):
                continue
            polys = z.GetFilledPolysList(layer)
            for i in range(polys.OutlineCount()):
                if not any(polys.Contains(p, i) for p in links):
                    found.append({"layer": name, "poly": _chain(polys.Outline(i), ox, oy)})
    with open(out, "w") as f:
        json.dump(found, f)
    print("islands: %d pieces of the %s pours without a via" % (len(found), net))


def move(pcb, moves_json):
    """Shift track corners: [[net, [x, y], [new x, new y]], ...].

    Every track end of that net within 2 um of the first point is put on the second, so the segments that
    meet there stay joined. Hand-laid tracks are moved too: the list names each point. A point that is not
    found is left alone and counted, so a list written for one routing result does nothing to the next.
    """
    with open(moves_json) as f:
        moves = json.load(f)
    b = pcbnew.LoadBoard(pcb)
    ox, oy = _origin(b)
    done, missed = 0, 0
    for net, old, new in moves:
        at, to = pcbnew.VECTOR2I_MM(ox + old[0], oy + old[1]), pcbnew.VECTOR2I_MM(ox + new[0], oy + new[1])
        found = 0
        for t in b.GetTracks():
            if t.Type() == pcbnew.PCB_VIA_T or t.GetNetname() != net:
                continue
            for get, put in ((t.GetStart, t.SetStart), (t.GetEnd, t.SetEnd)):
                p = get()
                if abs(p.x - at.x) <= 2000 and abs(p.y - at.y) <= 2000:
                    put(to)
                    found += 1
        done += found
        missed += not found
    if done:
        b.BuildConnectivity()
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        pcbnew.SaveBoard(pcb, b, True)
    print("move: %d track ends moved, %d points not found" % (done, missed))


def delete(pcb, ids_json):
    """Delete the tracks and vias whose UUIDs are listed. Locked items and everything else stay."""
    with open(ids_json) as f:
        ids = set(json.load(f))
    b = pcbnew.LoadBoard(pcb)
    doomed = [t for t in b.GetTracks() if t.m_Uuid.AsString() in ids and not t.IsLocked()]
    for t in doomed:
        b.Delete(t)
    b.BuildConnectivity()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(pcb, b, True)
    print("delete: %d tracks and vias taken off" % len(doomed))


if __name__ == "__main__":
    {"extract": extract, "apply": apply, "seed": seed, "reseed": reseed, "finish": finish, "tracks": tracks,
     "prune": prune, "islands": islands, "move": move, "delete": delete}[sys.argv[1]](*sys.argv[2:])
