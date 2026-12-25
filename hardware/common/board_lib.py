"""Board helpers shared by every generate_board.py.

Needs KiCad's bundled Python, because it imports pcbnew. A generator exports
the netlist of its schematic, makes one Board, places every footprint with
its nets and saves. Coordinates are millimetres from the origin given to
Board, which is the board's top left corner unless the generator says otherwise
(the seed-trng host had its north edge at a negative y for one revision), always as seen from the top; rotation is in degrees, counter-clockwise
as KiCad shows it. A part on the bottom is given as it would sit on top and
is then mirrored left to right about its origin.
"""
import csv
import glob
import os
import re
import subprocess
import tempfile

import pcbnew

import kicad_cli
from sch_lib import KICAD, find, parse

CLI = kicad_cli.quiet()   # kicad-cli, started so that it does not show in the Dock
FP_DIR = KICAD + "/footprints"
COMMON = os.path.dirname(os.path.abspath(__file__))

# JLCPCB JLC04161H-7628, 1.6 mm. Check it against the fab's current table before ordering.
STACKUP_4L_7628 = '''(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))
\t\t\t(layer "F.Paste" (type "Top Solder Paste"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "In1.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 2" (type "core") (thickness 1.065) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
\t\t\t(layer "In2.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 3" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))
\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))
\t\t\t(copper_finish "ENIG")
\t\t\t(dielectric_constraints no)
\t\t)'''


# JLCPCB JLC06161H-7628, 1.6 mm, read from jlcpcb.com/impedance on 2026-11-11. The outer prepreg is the same
# 7628 sheet as in JLC04161H-7628, so a 50 ohm line on the outer layers keeps its width. L2 and L5 are the ground
# planes; L3 and L4 carry signals, 0.2 mm apart and each 0.4 mm from its plane.
STACKUP_6L_7628 = '''(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))
\t\t\t(layer "F.Paste" (type "Top Solder Paste"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "In1.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 2" (type "core") (thickness 0.4) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
\t\t\t(layer "In2.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 3" (type "prepreg") (thickness 0.2028) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "In3.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 4" (type "core") (thickness 0.4) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
\t\t\t(layer "In4.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 5" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))
\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))
\t\t\t(copper_finish "ENIG")
\t\t\t(dielectric_constraints no)
\t\t)'''


def export_netlist(schematic):
    """Export the KiCad netlist of a schematic and return its path."""
    path = os.path.join(tempfile.mkdtemp(), "board.net")
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", path, schematic],
                   check=True, capture_output=True)
    return path


def read_netlist(path):
    """Return (parts, pins): parts[ref] describes a symbol, pins[(ref, pad)] is its net."""
    tree = parse(open(path, encoding="utf8").read())

    def text(node, tag):
        hit = find(node, tag)
        return str(hit[0][1]) if hit and len(hit[0]) > 1 else ""

    parts = {}
    for c in find(find(tree, "components")[0], "comp"):
        props = {text(p, "name"): text(p, "value") for p in find(c, "property")}
        fields = {str(f[1][1]): (str(f[2]) if len(f) > 2 else "") for f in find(find(c, "fields")[0], "field")} \
            if find(c, "fields") else {}
        sheet = find(c, "sheetpath")[0]
        parts[text(c, "ref")] = {
            "value": text(c, "value"), "footprint": text(c, "footprint"),
            "path": text(sheet, "tstamps") + text(c, "tstamps"),
            "sheetname": props.get("Sheetname", ""), "sheetfile": props.get("Sheetfile", ""),
            "dnp": "dnp" in props, "no_bom": "exclude_from_bom" in props, "status": props.get("Status", ""),
            "datasheet": fields.get("Datasheet", ""), "description": text(c, "description"),
            "note": fields.get("Note", ""),
        }
    pins = {}
    for n in find(find(tree, "nets")[0], "net"):
        name = text(n, "name")
        for node in find(n, "node"):
            pins[(text(node, "ref"), text(node, "pin"))] = name
    return parts, pins


def own_model(fp, name, project_dir):
    """KiCad's library has no 3D model for some of its own footprints (the file its footprint names is not
    there), and a footprint made for the project may name none. When the project has a model called after
    the footprint, <project>/<anything>.3dshapes/<name>.wrl, written in units of 0.1 inch as KiCad reads
    VRML, the footprint gets that one. A footprint whose model exists is left alone."""
    models_dir = os.path.join(os.path.dirname(FP_DIR), "3dmodels")
    for m in fp.Models():
        path = re.sub(r"\$\{KICAD\d*_3DMODEL_DIR\}", models_dir, m.m_Filename).replace("${KIPRJMOD}", project_dir)
        base = os.path.splitext(path)[0]
        if any(os.path.exists(base + ext) for ext in (".step", ".stp", ".wrl", ".stpZ", ".step.gz", ".wrz")):
            return
    for folder in sorted(glob.glob(os.path.join(project_dir, "*.3dshapes"))):
        if os.path.exists(os.path.join(folder, name + ".wrl")):
            fp.Models().clear()
            model = pcbnew.FP_3DMODEL()
            model.m_Filename = "${KIPRJMOD}/%s/%s.wrl" % (os.path.basename(folder), name)
            model.m_Scale = pcbnew.VECTOR3D(1 / 2.54, 1 / 2.54, 1 / 2.54)
            fp.Models().push_back(model)
            return


def load_footprint(spec, project_dir):
    """Load 'lib:name' from the project, then hardware/common, then the KiCad libraries."""
    lib, name = spec.split(":", 1)
    for base in (project_dir, COMMON, FP_DIR):
        folder = os.path.join(base, lib + ".pretty")
        if os.path.isdir(folder):
            fp = pcbnew.FootprintLoad(folder, name)
            if fp is not None:
                fp.SetFPID(pcbnew.LIB_ID(lib, name))
                own_model(fp, name, project_dir)
                return fp
    raise SystemExit("Footprint not found: " + spec)


class Board:
    """One board under construction. size is (width, height), origin its top left corner on the sheet."""

    def __init__(self, path, size, origin, title, revision, date, comment, layers=4):
        self.path, (self.w, self.h), (self.ox, self.oy) = path, size, origin
        self.dir = os.path.dirname(path)
        self.board = pcbnew.NewBoard(path)
        self.board.SetCopperLayerCount(layers)
        if layers == 4:
            self.board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
            self.board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
        elif layers == 6:   # L2 and L5 are ground planes, L3 and L4 carry signals
            self.board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
            self.board.SetLayerType(pcbnew.In4_Cu, pcbnew.LT_POWER)
        tb = self.board.GetTitleBlock()
        tb.SetTitle(title)
        tb.SetRevision(revision)
        tb.SetDate(date)
        tb.SetComment(0, comment)
        ds = self.board.GetDesignSettings()
        ds.SetAuxOrigin(self.vec(0, 0))
        ds.SetGridOrigin(self.vec(0, 0))
        self.nets, self.rows, self.thru = {}, [], {}

    def vec(self, x, y):
        return pcbnew.VECTOR2I_MM(self.ox + x, self.oy + y)

    # ----------------------------------------------------------- drawing
    def line(self, layer, x0, y0, x1, y1, width=0.1):
        s = pcbnew.PCB_SHAPE(self.board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(self.vec(x0, y0))
        s.SetEnd(self.vec(x1, y1))
        s.SetLayer(layer)
        s.SetWidth(pcbnew.FromMM(width))
        self.board.Add(s)

    def arc(self, layer, start, mid, end, width=0.1):
        s = pcbnew.PCB_SHAPE(self.board)
        s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetArcGeometry(self.vec(*start), self.vec(*mid), self.vec(*end))
        s.SetLayer(layer)
        s.SetWidth(pcbnew.FromMM(width))
        self.board.Add(s)

    def rect(self, layer, box, width=0.1):
        s = pcbnew.PCB_SHAPE(self.board)
        s.SetShape(pcbnew.SHAPE_T_RECT)
        s.SetStart(self.vec(box[0], box[1]))
        s.SetEnd(self.vec(box[2], box[3]))
        s.SetLayer(layer)
        s.SetWidth(pcbnew.FromMM(width))
        self.board.Add(s)

    def poly(self, layer, points):
        """A filled polygon without holes, with no line round it."""
        s = pcbnew.PCB_SHAPE(self.board)
        s.SetShape(pcbnew.SHAPE_T_POLY)
        s.SetPolyPoints(pcbnew.VECTOR_VECTOR2I([self.vec(x, y) for x, y in points]))
        s.SetFilled(True)
        s.SetLayer(layer)
        s.SetWidth(0)
        self.board.Add(s)

    def text(self, layer, x, y, text, size=1.0, mirrored=False, upright=False, narrow=1.0):
        """Text that starts at x, y. mirrored is for the bottom side: the text then reads correctly
        from below and runs towards smaller x as seen from the top. upright turns it a quarter, so that
        it starts at x, y and runs towards the top of the board. narrow below 1 makes the letters
        narrower and leaves their height and line width alone."""
        t = pcbnew.PCB_TEXT(self.board)
        t.SetText(text)
        t.SetPosition(self.vec(x, y))
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I_MM(size * narrow, size))
        t.SetTextThickness(pcbnew.FromMM(max(0.15, size * 0.15)))   # 0.15 mm is the thinnest line a fab prints
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
        if upright:
            t.SetTextAngleDegrees(90)
        if mirrored:
            t.SetMirrored(True)
        self.board.Add(t)

    def outline(self, radius=0.0):
        """Board edge: a rectangle, with rounded corners when radius is given."""
        w, h, r, e = self.w, self.h, radius, pcbnew.Edge_Cuts
        if not r:
            return self.rect(e, (0, 0, w, h))
        k = r * (1 - 0.5 ** 0.5)  # arc midpoint offset from the corner
        for a, b in (((r, 0), (w - r, 0)), ((w, r), (w, h - r)), ((w - r, h), (r, h)), ((0, h - r), (0, r))):
            self.line(e, a[0], a[1], b[0], b[1])
        self.arc(e, (0, r), (k, k), (r, 0))
        self.arc(e, (w - r, 0), (w - k, k), (w, r))
        self.arc(e, (w, h - r), (w - k, h - k), (w - r, h))
        self.arc(e, (r, h), (k, h - k), (0, h - r))

    def outline_path(self, path):
        """Board edge along a closed path of corners [(x, y, radius)], clockwise as seen from the top.

        Each corner is rounded with its radius; 0 leaves it sharp. Convex and concave corners both work,
        so the path can describe a board with a notch.
        """
        import math
        e, n, ends = pcbnew.Edge_Cuts, len(path), []
        for i, (x, y, r) in enumerate(path):
            px, py, _ = path[i - 1]
            qx, qy, _ = path[(i + 1) % n]
            ux, uy = px - x, py - y
            vx, vy = qx - x, qy - y
            lu, lv = math.hypot(ux, uy), math.hypot(vx, vy)
            ux, uy, vx, vy = ux / lu, uy / lu, vx / lv, vy / lv
            if not r:
                ends.append(((x, y), (x, y)))
                continue
            half = math.acos(max(-1.0, min(1.0, ux * vx + uy * vy))) / 2
            d = r / math.tan(half)                        # from the corner to where the arc starts
            a, c = (x + ux * d, y + uy * d), (x + vx * d, y + vy * d)
            bx, by = ux + vx, uy + vy
            lb = math.hypot(bx, by)
            k = r / math.sin(half) - r                    # from the corner to the middle of the arc
            self.arc(e, a, (x + bx / lb * k, y + by / lb * k), c)
            ends.append((a, c))
        for i in range(n):
            a, c = ends[i][1], ends[(i + 1) % n][0]
            self.line(e, a[0], a[1], c[0], c[1])

    # ---------------------------------------------------------- copper
    def net(self, name):
        if name not in self.nets:
            self.nets[name] = pcbnew.NETINFO_ITEM(self.board, name)
            self.board.Add(self.nets[name])
        return self.nets[name]

    def _outline(self, zone, box):
        outline = zone.Outline()
        outline.NewOutline()
        for px, py in ((box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3])):
            v = self.vec(px, py)
            outline.Append(v.x, v.y)

    def rule_area(self, name, box, keepout):
        """A named area for custom DRC rules. keepout also bans tracks, vias and zone fills on every copper layer."""
        z = pcbnew.ZONE(self.board)
        z.SetIsRuleArea(True)
        inner = (pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu)[:self.board.GetCopperLayerCount() - 2]
        layers = pcbnew.LSET()
        for layer in (pcbnew.F_Cu,) + inner + (pcbnew.B_Cu,):
            layers.AddLayer(layer)
        z.SetLayerSet(layers)
        z.SetZoneName(name)
        z.SetDoNotAllowTracks(keepout)
        z.SetDoNotAllowVias(keepout)
        z.SetDoNotAllowZoneFills(keepout)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        self._outline(z, box)
        self.board.Add(z)

    def part_keepout(self, name, box, side="F"):
        """An area of one side that no footprint may stand in. Tracks, vias and zone fills are allowed."""
        z = pcbnew.ZONE(self.board)
        z.SetIsRuleArea(True)
        ls = pcbnew.LSET()
        ls.AddLayer(pcbnew.B_Cu if side == "B" else pcbnew.F_Cu)
        z.SetLayerSet(ls)
        z.SetZoneName(name)
        z.SetDoNotAllowTracks(False)
        z.SetDoNotAllowVias(False)
        z.SetDoNotAllowZoneFills(False)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(True)
        self._outline(z, box)
        self.board.Add(z)

    def fill_keepout(self, name, box, layers):
        """An area on the given layers that zone fills stay out of. Tracks, vias and pads are still allowed."""
        z = pcbnew.ZONE(self.board)
        z.SetIsRuleArea(True)
        ls = pcbnew.LSET()
        for layer in layers:
            ls.AddLayer(layer)
        z.SetLayerSet(ls)
        z.SetZoneName(name)
        z.SetDoNotAllowTracks(False)
        z.SetDoNotAllowVias(False)
        z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        self._outline(z, box)
        self.board.Add(z)

    def plane(self, layer, net, name, inset=0.5, clearance=None, box=None):
        """A zone over the whole board. clearance: how far the fill stays from other nets' copper. A new zone
        has KiCad's 0.5 mm, which round a 0.6 mm via cuts a hole of 1.6 mm: vias closer together than that
        cut one long slot. box: the board's bounding box (x0, y0, x1, y1) when it does not start at 0, 0."""
        x0, y0, x1, y1 = box or (0, 0, self.w, self.h)
        z = pcbnew.ZONE(self.board)
        z.SetLayer(layer)
        z.SetNet(self.net(net))
        z.SetZoneName(name)
        if clearance:
            z.SetLocalClearance(pcbnew.FromMM(clearance))
        self._outline(z, (x0 + inset, y0 + inset, x1 - inset, y1 - inset))
        self.board.Add(z)

    def copper_keepout(self, name, box, layers):
        """An area on the given layers without tracks, vias or zone fills. Pads are allowed."""
        z = pcbnew.ZONE(self.board)
        z.SetIsRuleArea(True)
        ls = pcbnew.LSET()
        for layer in layers:
            ls.AddLayer(layer)
        z.SetLayerSet(ls)
        z.SetZoneName(name)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        self._outline(z, box)
        self.board.Add(z)

    # ------------------------------------------------------ footprints
    def place(self, ref, part, x, y, rot, pins, block="", hide_ref=False, side="F"):
        """Add one footprint with the nets of its schematic symbol.

        side "B" puts it on the bottom: the footprint as it would sit on top
        at this position and rotation, mirrored left to right about its
        origin, so x and y stay top-view coordinates and a pad that would be
        dx to the right on top ends up dx to the left.
        """
        fp = load_footprint(part["footprint"], self.dir)
        for item in fp.GraphicalItems():   # KiCad's library draws outlines 0.12 mm wide; JLCPCB prints 0.15 mm and up
            if item.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and hasattr(item, "GetWidth") and 0 < item.GetWidth() < pcbnew.FromMM(0.15):
                item.SetWidth(pcbnew.FromMM(0.15))
        fp.SetReference(ref)
        fp.SetValue(part["value"])
        fp.SetPath(pcbnew.KIID_PATH(part["path"]))
        fp.SetSheetname(part["sheetname"])
        fp.SetSheetfile(part["sheetfile"])
        fp.SetDNP(part["dnp"])
        fp.SetExcludedFromBOM(part["no_bom"])
        for name, value in (("Datasheet", part["datasheet"]), ("Description", part["description"]),
                            ("Status", part["status"]), ("Note", part.get("note", ""))):
            if value:
                fp.SetField(name, value)
                fp.GetField(name).SetVisible(False)
        used = set()
        for pad in fp.Pads():
            net = pins.get((ref, pad.GetNumber()))
            if net:
                pad.SetNet(self.net(net))
                used.add(pad.GetNumber())
        missing = {p for r, p in pins if r == ref} - used
        if missing:
            raise SystemExit("%s: schematic pins without pads %s" % (ref, sorted(missing)))
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(self.vec(x, y))
        if hide_ref:
            fp.Reference().SetVisible(False)
        self.board.Add(fp)
        if side == "B":
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.BuildCourtyardCaches()
        poly = fp.GetCourtyard(pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd)
        if poly.OutlineCount() == 0:
            raise SystemExit(ref + " has no courtyard on its side")
        bb = poly.BBox()
        mm = lambda v, o: round(pcbnew.ToMM(v) - o, 3)
        self.rows.append(dict(ref=ref, value=part["value"], block=block, footprint=part["footprint"],
                              status=part["status"], dnp="yes" if part["dnp"] else "", side=side,
                              x_mm=x, y_mm=y, rotation=rot,
                              cx0=mm(bb.GetLeft(), self.ox), cy0=mm(bb.GetTop(), self.oy),
                              cx1=mm(bb.GetRight(), self.ox), cy1=mm(bb.GetBottom(), self.oy)))
        # Pads with a hole take room on the other side too.
        holes = []
        for pad in fp.Pads():
            if pad.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
                pb = pad.GetBoundingBox()
                holes.append((mm(pb.GetLeft(), self.ox), mm(pb.GetTop(), self.oy),
                              mm(pb.GetRight(), self.ox), mm(pb.GetBottom(), self.oy)))
        if holes:
            self.thru[ref] = holes
        return fp

    # ------------------------------------------------------------ output
    def save(self, stackup, paper="A4"):
        """Write the board without touching the project file, then put in the stack-up and sheet size."""
        pcbnew.SaveBoard(self.path, self.board, True)
        with open(self.path) as f:
            text = f.read()
        text, n = re.subn(r"\(setup\n", lambda m: "(setup\n\t\t" + stackup + "\n", text, count=1)
        if n != 1:
            raise SystemExit("Could not insert the stack-up")
        if paper != "A4":
            text, n = re.subn(r'\(paper "A4"\)', '(paper "%s")' % paper, text, count=1)
            if n != 1:
                raise SystemExit("Could not set the sheet size")
        with open(self.path, "w") as f:
            f.write(text)

    def write_placement(self, path):
        with open(path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(self.rows[0]))
            writer.writeheader()
            writer.writerows(self.rows)


def overlaps(rows, gap=0.0, thru=None, inside=None):
    """Pairs of references that are in each other's way.

    Parts on the same side collide when their courtyard boxes overlap or come
    closer than gap. Parts on opposite sides collide only where one of them
    has pads with holes: thru maps a reference to those pad boxes. inside
    maps a container, such as a shield can, to the references placed within it.
    """
    thru, inside = thru or {}, inside or {}
    box = lambda r: (r["cx0"], r["cy0"], r["cx1"], r["cy1"])
    hit = lambda a, b: a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] + gap and b[1] < a[3] + gap
    hits = []
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            if b["ref"] in inside.get(a["ref"], ()) or a["ref"] in inside.get(b["ref"], ()):
                continue
            if a.get("side", "F") == b.get("side", "F"):
                bad = hit(box(a), box(b))
            else:
                bad = (any(hit(h, box(b)) for h in thru.get(a["ref"], ()))
                       or any(hit(h, box(a)) for h in thru.get(b["ref"], ())))
            if bad:
                hits.append((a["ref"], b["ref"]))
    return hits
