"""Small KiCad schematic writer shared by every generate_schematic.py.

It parses symbols out of the installed KiCad libraries, lays parts out on a
grid and writes .kicad_sch files. Every pin gets a short wire and a net label,
so the drawing is label-based rather than wired point to point.
"""
import copy
import os
import re
import uuid
from collections import defaultdict

KICAD = os.path.expanduser("~/Applications/KiCad/KiCad.app/Contents/SharedSupport")
SYMDIR = KICAD + "/symbols"
NS = uuid.UUID("7d9e3a10-6a5c-4b1e-9f55-1e7e1f2a0c01")
GRID = 2.54
STUB = 2.54
PAPER = {"A4": (297, 210), "A3": (420, 297), "A2": (594, 420), "A1": (841, 594)}


def uid(*keys):
    return str(uuid.uuid5(NS, "/".join(str(k) for k in keys)))


def snap(v, g=GRID):
    return round(round(v / g) * g, 2)


class Q(str):
    """A quoted S-expression atom. The text keeps its original escapes."""


TOKEN = re.compile(r'\s*(\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+)')


def parse(text):
    stack = [[]]
    for m in TOKEN.finditer(text):
        t = m.group(1)
        if t == "(":
            stack.append([])
        elif t == ")":
            done = stack.pop()
            stack[-1].append(done)
        elif t[0] == '"':
            stack[-1].append(Q(t[1:-1]))
        else:
            stack[-1].append(t)
    return stack[0][0]


def dump(x, depth=0):
    if not isinstance(x, list):
        return f'"{x}"' if isinstance(x, Q) else str(x)
    tab = "\t" * depth
    nested = any(isinstance(i, list) for i in x)
    if not nested:
        return tab + "(" + " ".join(dump(i) for i in x) + ")"
    head, tail = [], []
    for i in x:
        (tail if isinstance(i, list) or tail else head).append(i)
    out = tab + "(" + " ".join(dump(i) for i in head) + "\n"
    out += "\n".join(dump(i, depth + 1) if isinstance(i, list)
                     else "\t" * (depth + 1) + dump(i) for i in tail)
    return out + "\n" + tab + ")"


def find(tree, tag):
    return [x for x in tree if isinstance(x, list) and x and x[0] == tag]


def esc(text):
    return Q(str(text).replace("\\", "\\\\").replace('"', '\\"'))


FONT = ["font", ["size", "1.27", "1.27"]]
STROKE = ["stroke", ["width", "0"], ["type", "default"]]


def num(v):
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


class Pin:
    def __init__(self, tree, unit):
        at = find(tree, "at")[0]
        self.unit = unit
        self.etype = tree[1]
        self.x, self.y, self.angle = float(at[1]), float(at[2]), int(float(at[3]))
        self.name = str(find(tree, "name")[0][1])
        self.num = str(find(tree, "number")[0][1])


class Symbol:
    def __init__(self, libid, tree):
        self.libid = libid
        name = str(tree[1])
        self.tree = copy.deepcopy(tree)
        self.tree[1] = Q(libid)
        self.pins = []
        self.props = {str(p[1]): str(p[2]) for p in find(tree, "property")}
        for sub in find(tree, "symbol"):
            m = re.match(re.escape(name) + r"_(\d+)_(\d+)$", str(sub[1]))
            if not m or int(m.group(2)) > 1:
                continue
            for p in find(sub, "pin"):
                self.pins.append(Pin(p, int(m.group(1))))
        self.power = any(str(x[1]) == "yes" for x in find(tree, "power")) or bool(find(tree, "power"))


def make_symbol(name, ref, left, right, fp="", ds="", desc=""):
    """Rectangular symbol text. Rows are (pin name, numbers, type) or None."""
    def rows(side):
        return [r for r in side if r]
    width = max((len(r[0]) for r in rows(left)), default=0) + \
        max((len(r[0]) for r in rows(right)), default=0)
    half = max(snap((width * 0.9 + 4) / 2), 7.62)
    n = max(len(left), len(right))
    top = snap((n - 1) * GRID / 2, 1.27)
    bottom = top - (n - 1) * GRID
    prop = lambda key, val, y, hide: (
        f'(property "{key}" "{val}" (at 0 {num(y)} 0) '
        f'(effects (font (size 1.27 1.27)){" (hide yes)" if hide else ""}))')
    out = [f'(symbol "{name}" (exclude_from_sim no) (in_bom yes) (on_board yes)',
           prop("Reference", ref, top + 3.81, False),
           prop("Value", name, bottom - 3.81, False),
           prop("Footprint", fp, bottom - 6.35, True),
           prop("Datasheet", ds, bottom - 8.89, True),
           prop("Description", desc, bottom - 11.43, True),
           f'(symbol "{name}_0_1" (rectangle (start {num(-half)} {num(top + 2.54)}) '
           f'(end {num(half)} {num(bottom - 2.54)}) '
           '(stroke (width 0.254) (type default)) (fill (type background))))',
           f'(symbol "{name}_1_1"']
    for side, x, angle in ((left, -half - 2.54, 0), (right, half + 2.54, 180)):
        for i, row in enumerate(side):
            if not row:
                continue
            pname, numbers, etype = row
            numbers = numbers if isinstance(numbers, (list, tuple)) else [numbers]
            y = top - i * GRID
            for k, n_ in enumerate(numbers):
                hide = " (hide yes)" if k else ""
                # A hidden power_in pin would create a global net named after the pin.
                out.append(f'(pin {"passive" if k else etype} line (at {num(x)} {num(y)} {angle}) (length 2.54){hide} '
                           f'(name "{pname}" (effects (font (size 1.27 1.27)))) '
                           f'(number "{n_}" (effects (font (size 1.27 1.27)))))')
    out.append("))")
    return "\n".join(out)


class Project:
    def __init__(self, name, root_uuid_key="root", company="Seed TRNG",
                 date="2026-11-10"):
        self.name = name
        self.company, self.date = company, date
        self.root_uuid = uid(name, root_uuid_key)
        self.libs = {}
        self.symbols = {}
        self.custom = {}
        self.sheets = []
        self.conns = defaultdict(list)    # net -> [(sheet, ref, pin numbers, type)]
        self.parts = {}                   # ref -> info
        self.counters = defaultdict(int)
        self.power_serial = 0

    def lib(self, lib):
        if lib not in self.libs:
            with open(f"{SYMDIR}/{lib}.kicad_sym", encoding="utf8") as f:
                tree = parse(f.read())
            self.libs[lib] = {str(x[1]): x for x in find(tree, "symbol")}
        return self.libs[lib]

    def flat(self, lib, name):
        src = copy.deepcopy(self.lib(lib)[name])
        ext = find(src, "extends")
        if not ext:
            return src
        parent = self.flat(lib, str(ext[0][1]))
        pname = str(parent[1])
        out = copy.deepcopy(parent)
        out[1] = Q(name)
        props = {str(p[1]): p for p in find(src, "property")}
        for i, x in enumerate(out):
            if isinstance(x, list) and x and x[0] == "property" and str(x[1]) in props:
                out[i] = props[str(x[1])]
        for x in out:
            if isinstance(x, list) and x and x[0] == "symbol":
                x[1] = Q(name + str(x[1])[len(pname):])
        return out

    def add_custom(self, lib, text):
        tree = parse(text)
        self.custom[str(tree[1])] = (lib, text, tree)

    def sym(self, libid):
        if libid not in self.symbols:
            lib, name = libid.split(":", 1)
            tree = self.custom[name][2] if name in self.custom and self.custom[name][0] == lib \
                else self.flat(lib, name)
            self.symbols[libid] = Symbol(libid, tree)
        return self.symbols[libid]

    def next_ref(self, prefix):
        self.counters[prefix] += 1
        return f"{prefix}{self.counters[prefix]}"

    def next_power(self, prefix):
        self.power_serial += 1
        return f"{prefix}{self.power_serial:04d}"


class Sheet:
    def __init__(self, proj, name, title, paper="A3", is_root=False):
        self.p, self.name, self.title, self.paper = proj, name, title, paper
        self.is_root = is_root
        self.uuid = proj.root_uuid if is_root else uid(proj.name, "file", name)
        self.sheet_uuid = uid(proj.name, "sheet", name)
        self.path = f"/{proj.root_uuid}" + ("" if is_root else f"/{self.sheet_uuid}")
        w, h = PAPER[paper]
        self.x0, self.y0 = 15.24, 17.78
        self.xmax, self.ymax = w - 12.7, h - 12.7
        self.cx, self.cy, self.rowh = self.x0, self.y0, 0.0
        self.items, self.pending, self.used = [], [], {}
        self.pending_flags = []
        self.serial = 0
        if not is_root:
            proj.sheets.append(self)

    def _uid(self, *k):
        self.serial += 1
        return uid(self.p.name, self.name, self.serial, *k)

    # ------------------------------------------------------------ flow layout
    def newline(self):
        if self.rowh:
            self.cy += self.rowh + 2.54
        self.cx, self.rowh = self.x0, 0.0

    def alloc(self, w, h):
        if self.cx > self.x0 and self.cx + w > self.xmax:
            self.newline()
        x, y = self.cx, self.cy
        if y + h > self.ymax:
            raise SystemExit(f"sheet {self.name}: out of room at y={y:.1f}, need {h:.1f}")
        self.cx += w + 2.54
        self.rowh = max(self.rowh, h)
        return x, y

    def section(self, text, note=None):
        self.newline()
        self.cy = snap(self.cy + 2.54)
        self.text(self.x0, self.cy, text, size=2.54, bold=True)
        self.cy += 3.81
        for line in ([note] if isinstance(note, str) else note or []):
            self.text(self.x0, self.cy, line)
            self.cy += 2.54
        self.cy = snap(self.cy + 1.27)

    def text(self, x, y, text, size=1.27, bold=False):
        font = ["font", ["size", num(size), num(size)]]
        if bold:
            font.append(["bold", "yes"])
        self.items.append(["text", esc(text), ["exclude_from_sim", "no"],
                           ["at", num(x), num(y), "0"],
                           ["effects", font, ["justify", "left", "bottom"]],
                           ["uuid", Q(self._uid("t"))]])

    # ---------------------------------------------------------------- symbols
    def place(self, ref, libid, value, nets, fp="", unit=1, status="", dnp=False,
              note="", nc_rest=False, ds="", in_bom=True):
        sym = self.p.sym(libid)
        pins = [p for p in sym.pins if p.unit in (unit, 0)]
        groups = defaultdict(list)
        for p in pins:
            groups[(p.x, p.y, p.angle)].append(p)
        seen, placed = set(), []
        for (x, y, angle), ps in groups.items():
            want = set()
            for p in ps:
                if p.num in nets:
                    want.add(nets[p.num]); seen.add(p.num)
                elif p.name in nets:
                    want.add(nets[p.name]); seen.add(p.name)
                elif p.etype == "no_connect":
                    want.add("__nopin__")
                elif nc_rest:
                    want.add(None)
                else:
                    raise SystemExit(f"{ref}: pin {p.num} {p.name} has no net")
            want.discard("__nopin__") if len(want) > 1 else None
            if len(want) != 1:
                raise SystemExit(f"{ref}: conflicting nets at stacked pins {[p.num for p in ps]}: {want}")
            net = want.pop()
            placed.append((x, -y, angle, ps, net))
        unused = set(nets) - seen
        if unused:
            raise SystemExit(f"{ref}: no such pins {sorted(unused)} on {libid}")

        two = len(placed) == 2 and all(a in (90, 270) for _, _, a, _, _ in placed)
        tw = lambda n: 0 if n in (None, "GND", "__nopin__") else len(n) * 1.05 + 4
        side = lambda a: {0: "L", 180: "R", 90: "B", 270: "T"}[a]
        ext = {"L": 0, "R": 0, "T": 0, "B": 0}
        for x, y, a, ps, net in placed:
            s = side(a)
            if net == "__nopin__":
                continue
            ext[s] = max(ext[s], STUB + (5.08 if net == "GND" else tw(net) if not two else 1.27))
        xs, ys = [p[0] for p in placed] or [0], [p[1] for p in placed] or [0]
        if two:
            label_w = max(tw(n) for _, _, _, _, n in placed)
            right = max(label_w, 2.54 + max(len(value), len(ref)) * 1.05)
            box = (min(xs) - 2.54, min(ys) - ext["T"] - 2.54, max(xs) + right, max(ys) + ext["B"] + 2.54)
        else:
            half = max(len(value), len(ref)) * 0.6
            box = (min(min(xs) - ext["L"] - 1.27, -half), min(ys) - ext["T"] - 5.08,
                   max(max(xs) + ext["R"] + 1.27, half), max(ys) + ext["B"] + 5.08)
        if not placed:
            box = (-2.54, -5.08, 2.54 + len(value) * 1.05, 5.08)
        w, h = box[2] - box[0], box[3] - box[1]
        cx, cy = self.alloc(w, h)
        ox, oy = snap(cx - box[0]), snap(cy - box[1])

        reference, val = (["at", num(ox + 3.81), num(oy - 1.27), "0"], ["at", num(ox + 3.81), num(oy + 1.27), "0"]) \
            if two else (["at", num(ox), num(oy + min(ys) - ext["T"] - 3.81), "0"],
                         ["at", num(ox), num(oy + max(ys) + ext["B"] + 3.81), "0"])
        just = [["justify", "left"]] if two else []
        hide = [["hide", "yes"]]
        def prop(key, value_, at, extra):
            return ["property", Q(key), esc(value_), at, ["effects", copy.deepcopy(FONT)] + extra]
        props = [prop("Reference", ref, reference, just), prop("Value", value, val, just)]
        at0 = ["at", num(ox), num(oy), "0"]
        props += [prop("Footprint", fp, at0, hide),
                  prop("Datasheet", ds or sym.props.get("Datasheet", "~"), at0, hide),
                  prop("Description", sym.props.get("Description", ""), at0, hide)]
        if status:
            props.append(prop("Status", status, at0, hide))
        if note:
            props.append(prop("Note", note, at0, hide))
        pin_ids = []
        for p in pins:
            pin_ids.append(["pin", Q(p.num), ["uuid", Q(self._uid(ref, "pin", p.num))]])
        inst = ["instances", ["project", Q(self.p.name),
                              ["path", Q(self.path), ["reference", Q(ref)], ["unit", str(unit)]]]]
        self.items.append(["symbol", ["lib_id", Q(libid)], at0, ["unit", str(unit)],
                           ["exclude_from_sim", "no"], ["in_bom", "yes" if in_bom else "no"], ["on_board", "yes"],
                           ["dnp", "yes" if dnp else "no"], ["uuid", Q(self._uid(ref))]]
                          + props + pin_ids + [inst])
        self.used[libid] = sym
        info = self.p.parts.setdefault(ref, {"lib": libid, "value": value, "fp": fp, "status": status,
                                             "sheet": self.name, "dnp": dnp, "note": note, "pins": {}})
        # A reference may come back only as another unit of the same part.
        units = info.setdefault("units", [])
        if info["lib"] != libid or unit in units:
            raise SystemExit(f"{ref}: reference used twice ({info['lib']} and {libid}, unit {unit})")
        units.append(unit)
        for x, y, a, ps, net in placed:
            if net == "__nopin__":
                continue
            px, py = ox + x, oy + y
            nums = [p.num for p in ps]
            if net is None:
                self.items.append(["no_connect", ["at", num(px), num(py)], ["uuid", Q(self._uid("nc"))]])
                for n_ in nums:
                    info["pins"][n_] = None
                continue
            for p in ps:
                info["pins"][p.num] = net
                self.p.conns[net].append((self.name, ref, p.num, p.etype))
            d = {"L": (-1, 0), "R": (1, 0), "T": (0, -1), "B": (0, 1)}[side(a)]
            ex, ey = round(px + d[0] * STUB, 2), round(py + d[1] * STUB, 2)
            self.wire(px, py, ex, ey)
            if net == "GND":
                rot = {"B": 0, "T": 180, "L": 270, "R": 90}[side(a)]
                self.power("GND", ex, ey, rot)
            else:
                ang = {"L": 180, "R": 0, "T": 90, "B": 270}[side(a)]
                if two:
                    ang = 0
                self.pending.append((ex, ey, ang, net))

    def wire(self, x1, y1, x2, y2):
        self.items.append(["wire", ["pts", ["xy", num(x1), num(y1)], ["xy", num(x2), num(y2)]],
                           copy.deepcopy(STROKE), ["uuid", Q(self._uid("w"))]])

    def power(self, name, x, y, rot=0):
        libid = f"power:{name}"
        sym = self.p.sym(libid)
        self.used[libid] = sym
        prefix = "#FLG" if name == "PWR_FLAG" else "#PWR"
        ref = self.p.next_power(prefix)
        at = ["at", num(x), num(y), str(rot)]
        hide = ["hide", "yes"]
        def prop(key, value):
            return ["property", Q(key), Q(value), copy.deepcopy(at), ["effects", copy.deepcopy(FONT), hide]]
        pins = [["pin", Q(p.num), ["uuid", Q(self._uid(ref, p.num))]] for p in sym.pins]
        inst = ["instances", ["project", Q(self.p.name),
                              ["path", Q(self.path), ["reference", Q(ref)], ["unit", "1"]]]]
        self.items.append(["symbol", ["lib_id", Q(libid)], at, ["unit", "1"],
                           ["exclude_from_sim", "no"], ["in_bom", "no"], ["on_board", "yes"],
                           ["dnp", "no"], ["uuid", Q(self._uid(ref))],
                           prop("Reference", ref), prop("Value", name),
                           prop("Footprint", ""), prop("Datasheet", ""), prop("Description", "")]
                          + pins + [inst])

    def flag(self, net):
        """Mark a rail as driven, for nets fed only through passive parts."""
        self.pending_flags.append(net)

    def _layout_flags(self):
        if not self.pending_flags:
            return
        self.newline()
        for net in self.pending_flags:
            w = len(net) * 1.05 + 9
            x, y = self.alloc(w, 12.7)
            x, y = snap(x + 2.54), snap(y + 7.62)
            self.power("PWR_FLAG", x, y)
            self.wire(x, y, x, y + 2.54)
            self.pending.append((x, y + 2.54, 0, net))

    # --------------------------------------------------------------- rendering
    def _labels(self, global_nets):
        out = []
        for x, y, ang, net in self.pending:
            at = ["at", num(x), num(y), str(ang)]
            uu = ["uuid", Q(self._uid("l", net))]
            if net in global_nets:
                just = ["justify", "left" if ang in (0, 90) else "right"]
                out.append(["global_label", esc(net), ["shape", "passive"], at,
                            ["effects", copy.deepcopy(FONT), just], uu])
            else:
                just = ["justify", "left" if ang in (0, 90) else "right", "bottom"]
                out.append(["label", esc(net), at, ["effects", copy.deepcopy(FONT), just], uu])
        return out

    def render(self, version, global_nets, extra=None):
        self._layout_flags()
        lib_symbols = ["lib_symbols"] + [s.tree for _, s in sorted(self.used.items())]
        title = ["title_block", ["title", esc(self.title)], ["date", Q(self.p.date)], ["rev", Q("0.1")],
                 ["company", Q(self.p.company)],
                 ["comment", "1", Q("Draft. Not fabricated or measured.")]]
        body = ["kicad_sch", ["version", str(version)], ["generator", Q("seed_trng_generator")],
                ["generator_version", Q("10.0")], ["uuid", Q(self.uuid)], ["paper", Q(self.paper)],
                title, lib_symbols]
        body += self.items + self._labels(global_nets) + (extra or [])
        if self.is_root:
            body.append(["sheet_instances", ["path", Q("/"), ["page", Q("1")]]])
        body.append(["embedded_fonts", "no"])
        return dump(body) + "\n"
