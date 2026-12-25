"""Part shortcuts and the project writer shared by every schematic generator.

A generator makes one Kit per project, draws its sheets with the shortcuts
(directly or through blocks.py) and calls Kit.write() once at the end.
"""
import json
import os

from sch_lib import Q, Sheet, esc, make_symbol, num

R0603, C0603 = "Resistor_SMD:R_0603_1608Metric", "Capacitor_SMD:C_0603_1608Metric"
C0805, C1206 = "Capacitor_SMD:C_0805_2012Metric", "Capacitor_SMD:C_1206_3216Metric"
C1210 = "Capacitor_SMD:C_1210_3225Metric"
SOT23, SC70_6 = "Package_TO_SOT_SMD:SOT-23", "Package_TO_SOT_SMD:SOT-363_SC-70-6"
SOT23_5, TSOT6 = "Package_TO_SOT_SMD:SOT-23-5", "Package_TO_SOT_SMD:TSOT-23-6"
R0402, C0402 = "Resistor_SMD:R_0402_1005Metric", "Capacitor_SMD:C_0402_1005Metric"
L0402, L0805 = "Inductor_SMD:L_0402_1005Metric", "Inductor_SMD:L_0805_2012Metric"
D_SMB, D_SOD = "Diode_SMD:D_SMB", "Diode_SMD:D_SOD-123"
LED0805, LED0603 = "LED_SMD:LED_0805_2012Metric", "LED_SMD:LED_0603_1608Metric"
HDR = "Connector_PinHeader_2.54mm:PinHeader_"
TP_SMD = "TestPoint:TestPoint_Keystone_5000-5004_Miniature"
TP_PAD = "TestPoint:TestPoint_Pad_D1.0mm"


def needs_flag(items):
    types = {t for _, _, _, t in items}
    return "power_in" in types and "power_out" not in types


class Kit:
    """Shortcuts bound to one project.

    board maps a reference to a placement.csv row. A part that is already on
    the board takes its footprint and status from there unless told otherwise.
    policy is a project's own package choice: a function (ref, value,
    footprint) -> footprint that every shortcut runs its footprint through,
    so a compact board can shrink the passives of a shared block. For a
    two-pin part it may return (footprint, value) to restate the value as
    well, for example to add the voltage rating a smaller capacitor needs.
    A part placed with keep=True skips it.
    """

    def __init__(self, project, local, board=None, policy=None):
        self.P, self.LOCAL, self.BOARD, self.POLICY = project, local, board or {}, policy

    def custom(self, name, ref, left, right, fp="", ds="", desc=""):
        self.P.add_custom(self.LOCAL, make_symbol(name, ref, left, right, fp, ds, desc))

    def footprint(self, ref, fp, default, value=None, keep=False):
        if not fp:
            fp = self.BOARD[ref]["footprint"] if ref in self.BOARD else default
        if self.POLICY and not keep and value is not None:
            fp = self.POLICY(ref, value, fp)
        return fp

    def status_of(self, ref, status):
        if status:
            return status
        return self.BOARD[ref]["status"] if ref in self.BOARD else "candidate"

    def part(self, sh, ref, libid, value, nets, fp="", status="", **kw):
        if ref is None:
            raise SystemExit("part needs a reference")
        default = self.P.sym(libid).props.get("Footprint", "")
        sh.place(ref, libid, value, nets, fp=self.footprint(ref, fp, default, value, kw.pop("keep", False)),
                 status=self.status_of(ref, status), **kw)

    def two(self, sh, prefix, libid, value, a, b, ref=None, fp="", default="", **kw):
        ref = ref or self.P.next_ref(prefix)
        fp = self.footprint(ref, fp, default, value, kw.pop("keep", False))
        if isinstance(fp, tuple):
            fp, value = fp
        sh.place(ref, libid, value, {"1": a, "2": b}, fp=fp,
                 status=self.status_of(ref, kw.pop("status", "")), **kw)
        return ref

    def R(self, sh, value, a, b, ref=None, fp="", **kw):
        return self.two(sh, "R", "Device:R", value, a, b, ref, fp, R0603, **kw)

    def C(self, sh, value, a, b="GND", ref=None, fp="", **kw):
        return self.two(sh, "C", "Device:C", value, a, b, ref, fp, C0603, **kw)

    def L(self, sh, value, a, b, ref=None, fp="", **kw):
        return self.two(sh, "L", "Device:L", value, a, b, ref, fp, "", **kw)

    def D(self, sh, libid, value, anode, cathode, ref=None, fp="", default=D_SMB, **kw):
        ref = ref or self.P.next_ref("D")
        sh.place(ref, libid, value, {"A": anode, "K": cathode}, fp=self.footprint(ref, fp, default, value),
                 status=self.status_of(ref, kw.pop("status", "")), **kw)
        return ref

    def SCH(self, sh, value, anode, cathode, ref=None, **kw):
        return self.D(sh, "Device:D_Schottky", value, anode, cathode, ref, **kw)

    def conn(self, sh, ref, value, nets, fp="", **kw):
        n = len(nets)
        sh.place(ref, f"Connector_Generic:Conn_01x{n:02d}", value,
                 {str(i + 1): v for i, v in enumerate(nets)},
                 fp=self.footprint(ref, fp, f"{HDR}1x{n:02d}_P2.54mm_Vertical", value),
                 status=self.status_of(ref, kw.pop("status", "dev-only" if ref not in self.BOARD else "")), **kw)

    def conn2(self, sh, ref, value, nets, fp="", **kw):
        n = len(nets) // 2
        sh.place(ref, f"Connector_Generic:Conn_02x{n:02d}_Odd_Even", value,
                 {str(i + 1): v for i, v in enumerate(nets)},
                 fp=self.footprint(ref, fp, f"{HDR}2x{n:02d}_P2.54mm_Vertical", value),
                 status=self.status_of(ref, kw.pop("status", "dev-only" if ref not in self.BOARD else "")), **kw)

    def TP(self, sh, net, ref=None, value=None, fp=""):
        ref = ref or self.P.next_ref("TP")
        sh.place(ref, "Connector:TestPoint", value or net, {"1": net},
                 fp=self.footprint(ref, fp, TP_SMD, value or net),
                 status=self.status_of(ref, "dev-only" if ref not in self.BOARD else ""))
        return ref

    # ------------------------------------------------------------ file output
    def write(self, root_dir, title, summary, notes, version, intent_path, lib_descr, force=False):
        """Write every sheet, the root sheet, the symbol library and the intent file.

        summary maps a sheet name to its one-line description on the root sheet.
        notes is a list of (heading, [lines]) printed below the sheet boxes.
        """
        P = self.P
        root_file = os.path.join(root_dir, f"{P.name}.kicad_sch")
        if os.path.exists(root_file) and not force:
            raise SystemExit(f"{root_file} exists. KiCad edits would be lost. Use --force to overwrite.")

        for net, items in sorted(P.conns.items()):
            if needs_flag(items):
                sheet = next(s for s in P.sheets if s.name == items[0][0])
                sheet.flag(net)

        # Every net uses a global label. Names are unique across the design, the net
        # classes match on the bare name, and the labels draw consistently.
        global_nets = set(P.conns)

        for sheet in P.sheets:
            with open(os.path.join(root_dir, f"{sheet.name}.kicad_sch"), "w", encoding="utf8") as f:
                f.write(sheet.render(version, global_nets))

        root = Sheet(P, "root", title, "A3", is_root=True)
        root.text(25.4, 22.86, "Sheets. Nets cross between sheets through global labels of the same name.",
                  size=2.54, bold=True)
        boxes, cols = [], 3
        w, h = 110.0, 20.32
        for i, sheet in enumerate(P.sheets):
            x = 25.4 + (i % cols) * (w + 12.7)
            y = 33.02 + (i // cols) * (h + 12.7)
            root.text(x + 2.54, y + 11.43, summary[sheet.name], size=1.524)
            boxes.append(["sheet", ["at", num(x), num(y)], ["size", num(w), num(h)],
                          ["fields_autoplaced", "yes"],
                          ["stroke", ["width", "0.1524"], ["type", "solid"]],
                          ["fill", ["color", "0", "0", "0", "0.0000"]],
                          ["uuid", Q(sheet.sheet_uuid)],
                          ["property", Q("Sheetname"), esc(sheet.title), ["at", num(x), num(y - 0.71), "0"],
                           ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "left", "bottom"]]],
                          ["property", Q("Sheetfile"), Q(f"{sheet.name}.kicad_sch"),
                           ["at", num(x), num(y + h + 0.59), "0"],
                           ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "left", "top"]]],
                          ["instances", ["project", Q(P.name), ["path", Q(f"/{P.root_uuid}"), ["page", Q(str(i + 2))]]]]])
        rows = -(-len(P.sheets) // cols)
        y = 33.02 + rows * (h + 12.7)
        for heading, lines in notes:
            root.text(25.4, y, heading, size=1.905, bold=True)
            y += 3.81
            for line in lines:
                root.text(25.4, y, line, size=1.524)
                y += 3.302
            y += 2.54
        with open(root_file, "w", encoding="utf8") as f:
            f.write(root.render(version, global_nets, extra=boxes))

        custom_text = "\n".join(text for _, text, _ in P.custom.values())
        with open(os.path.join(root_dir, f"{self.LOCAL}.kicad_sym"), "w", encoding="utf8") as f:
            f.write("(kicad_symbol_lib (version 20241209) (generator \"seed_trng_generator\") "
                    "(generator_version \"10.0\")\n" + custom_text + "\n)\n")
        with open(os.path.join(root_dir, "sym-lib-table"), "w") as f:
            f.write('(sym_lib_table\n\t(version 7)\n'
                    f'\t(lib (name "{self.LOCAL}")(type "KiCad")(uri "${{KIPRJMOD}}/{self.LOCAL}.kicad_sym")(options "")'
                    f'(descr "{lib_descr}"))\n)\n')

        with open(intent_path, "w") as f:
            json.dump({"parts": P.parts}, f, indent=1, sort_keys=True)
        print(f"{len(P.parts)} parts, {len(P.conns)} nets, {len(P.sheets)} sheets written")
