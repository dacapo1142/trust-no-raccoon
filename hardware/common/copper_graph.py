"""Follow a net's copper: tracks, vias and pads as a graph, without the pours.

KiCad's DRC is content when a pad is joined to its net somewhere. To ask how far the copper runs from a pad
to a via, or from a supply pin to its capacitor, the tracks have to be walked. A pour is left out on purpose:
it joins a pad through thin spokes, and on a routing layer it is cut up by signal tracks. Used by the grid
router, to decide which pads get a via of their own, and by tools/check_power.py of a board, to report.
Standard library only.
"""
import collections
import heapq
import math

SNAP = 0.02   # two points closer than this are one


def inside(poly, x, y, grow=0.0):
    """Point in polygon, or within grow of its outline."""
    hit = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
        if grow and dist_seg((x, y), (x1, y1), (x2, y2)) <= grow:
            return True
    return hit


def dist_seg(p, a, b):
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    k = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy))) if (dx or dy) else 0.0
    return math.hypot(ax + k * dx - px, ay + k * dy - py)


def graph(net, tracks, vias, pads, names=("F.Cu", "In2.Cu", "B.Cu")):
    """Nodes are (layer, x, y) rounded; pads are ("pad", ref, num). Returns adjacency {node: [(node, mm, vias)]}.
    names: what the tracks call the top layer, the inner routing layer and the bottom layer."""
    top, inner, bottom = names
    side = {"F": top, "B": bottom}
    adj = collections.defaultdict(list)

    def link(a, b, mm, n=0):
        adj[a].append((b, mm, n))
        adj[b].append((a, mm, n))

    key = lambda layer, x, y: (layer, round(x / SNAP) * SNAP, round(y / SNAP) * SNAP)
    segs = [t for t in tracks if t["net"] == net]
    spots = collections.defaultdict(list)   # layer -> points that may lie on a segment
    for t in segs:
        spots[t["layer"]] += [tuple(t["a"]), tuple(t["b"])]
    holes = [(v["x"], v["y"]) for v in vias if v["net"] == net]
    holes += [(p["x"], p["y"]) for p in pads if p["net"] == net and p["drill"]]
    for layer in names:
        spots[layer] += holes
    mine = [p for p in pads if p["net"] == net]
    for t in segs:   # cut each segment at every point of its net that lies on it, and where it crosses a pad
        a, b = tuple(t["a"]), tuple(t["b"])
        on = {a, b}
        for p in mine:
            if p["drill"] or side[p["layers"][0]] == t["layer"]:
                dx, dy = b[0] - a[0], b[1] - a[1]
                k = max(0.0, min(1.0, ((p["x"] - a[0]) * dx + (p["y"] - a[1]) * dy) / max(1e-9, dx * dx + dy * dy)))
                q = (a[0] + k * dx, a[1] + k * dy)
                if inside(p["poly"], q[0], q[1], grow=0.03):
                    on.add(q)
        for q in spots[t["layer"]]:
            if dist_seg(q, a, b) <= max(SNAP, t["w"] / 2):
                k = ((q[0] - a[0]) * (b[0] - a[0]) + (q[1] - a[1]) * (b[1] - a[1])) / max(1e-9, (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2)
                if -0.001 <= k <= 1.001:
                    on.add(q)
        line = sorted(on, key=lambda q: math.hypot(q[0] - a[0], q[1] - a[1]))
        for p, q in zip(line, line[1:]):
            link(key(t["layer"], *p), key(t["layer"], *q), math.hypot(q[0] - p[0], q[1] - p[1]))
    for x, y in holes:   # a via or plated hole joins the layers
        for l1, l2 in ((top, inner), (inner, bottom), (top, bottom)):
            link(key(l1, x, y), key(l2, x, y), 0.0, 1)
        adj[key(top, x, y)]   # so that the node exists
    for p in mine:
        me = ("pad", p["ref"], p["num"])
        adj[me]
        layers = names if p["drill"] else (side[p["layers"][0]],)
        for node in list(adj):
            if node[0] in layers and inside(p["poly"], node[1], node[2], grow=0.03):
                link(me, node, math.hypot(node[1] - p["x"], node[2] - p["y"]))
    return adj


def nearest(adj, start, goal):
    """Shortest way from start to a node goal() accepts: (mm, vias, node) or None."""
    best, heap = {start: (0.0, 0)}, [(0.0, 0, start)]
    while heap:
        mm, n, node = heapq.heappop(heap)
        if (mm, n) > best.get(node, (1e9, 0)):
            continue
        if node != start and goal(node):
            return mm, n, node
        for other, step, v in adj[node]:
            cand = (mm + step, n + v)
            if cand < best.get(other, (1e9, 0)):
                best[other] = cand
                heapq.heappush(heap, (cand[0], cand[1], other))
    return None


def hole_test(net, vias, pads):
    """A test for graph nodes: is this node a via or a plated hole of the net?"""
    snap = lambda v: round(v / SNAP) * SNAP
    holes = {(snap(v["x"]), snap(v["y"])) for v in vias if v["net"] == net}
    holes |= {(snap(p["x"]), snap(p["y"])) for p in pads if p["net"] == net and p["drill"]}
    return lambda node: node[0] != "pad" and (node[1], node[2]) in holes
