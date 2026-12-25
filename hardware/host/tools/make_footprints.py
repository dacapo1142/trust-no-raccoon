#!/usr/bin/env python3
"""Write the project footprints that KiCad's own libraries do not have.

Pad sizes and positions come from the manufacturers' recommended land
patterns, or from Raspberry Pi's RP2350 minimal design for the two parts of
the core regulator. Body outlines are approximate and are there for
orientation only.

    python3 tools/make_footprints.py
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "seed_trng.pretty")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "common"))
import kicad_cli  # noqa: E402
SMD = '(layers "F.Cu" "F.Mask" "F.Paste")'
NO_PASTE = '(layers "F.Cu" "F.Mask")'


def text(kind, value, y, layer):
    return (f'\t(property "{kind}" "{value}" (at 0 {y} 0) (layer "{layer}")\n'
            '\t\t(effects (font (size 1 1) (thickness 0.15))))\n')


def line(x1, y1, x2, y2, layer, width):
    return (f'\t(fp_line (start {x1} {y1}) (end {x2} {y2}) '
            f'(stroke (width {width}) (type solid)) (layer "{layer}"))\n')


def rect(x1, y1, x2, y2, layer, width):
    return "".join(line(*p, layer, width) for p in
                   ((x1, y1, x2, y1), (x2, y1, x2, y2), (x2, y2, x1, y2), (x1, y2, x1, y1)))


def circle(x, y, r, layer, width, fill="none"):
    return (f'\t(fp_circle (center {x} {y}) (end {x + r} {y}) '
            f'(stroke (width {width}) (type solid)) (fill {fill}) (layer "{layer}"))\n')


def pad(name, x, y, w, h, layers=SMD):
    return f'\t(pad "{name}" smd rect (at {x} {y}) (size {w} {h}) {layers})\n'


def paste(x, y, w, h):
    """A stencil opening of its own, for a land whose paste is not as large as its copper."""
    return pad("", x, y, w, h, '(layers "F.Paste")')


def footprint(name, descr, tags, body, ref_y, val_y, fab=0.5):
    """fab is the height of the reference printed inside the body outline on F.Fab, for the assembly drawing."""
    inside = (f'\t(fp_text user "${{REFERENCE}}" (at 0 0 0) (layer "F.Fab")\n'
              f'\t\t(effects (font (size {fab} {fab}) (thickness {round(fab * 0.15, 3)}))))\n')
    return (f'(footprint "{name}"\n\t(version 20241229)\n\t(generator "seed_trng_generator")\n'
            f'\t(layer "F.Cu")\n\t(descr "{descr}")\n\t(tags "{tags}")\n'
            + text("Reference", "REF**", ref_y, "F.SilkS") + text("Value", name, val_y, "F.Fab")
            + "\t(attr smd)\n" + body + inside + ")\n")


def write(name, content):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name + ".kicad_mod"), "w", encoding="utf8") as f:
        f.write(content)
    print("wrote", name)


# Abracon AOTA-B201610S3R3-101-T, body 2.0 x 1.6 mm.
# Lands as on Raspberry Pi's RP2350 minimal design (RPI-RP2350A-MINIMAL_R4-S1, MIT licence):
# two lands of 0.7 x 1.7 mm, centres 1.4 mm apart. The RP2350 datasheet asks for its regulator
# layout to be followed as closely as possible, so the lands are the ones that layout was verified with.
# Abracon's own datasheet (revision A, 2024-09-13) recommends larger lands: 1.0 x 1.6 mm with a 1.0 mm gap.
# Pad 1 is the end with the white polarity dot. On an RP2350 it goes to the
# regulator output capacitor, pad 2 to VREG_LX (RP2350 datasheet figure 26).
name = "L_Abracon_AOTA-B201610S"
body = (pad("1", -0.7, 0, 0.7, 1.7) + pad("2", 0.7, 0, 0.7, 1.7)
        + rect(-1.0, -0.8, 1.0, 0.8, "F.Fab", 0.1) + circle(-0.6, -0.4, 0.15, "F.Fab", 0.1)
        + circle(-1.3, -1.1, 0.1, "F.SilkS", 0.12, "solid")
        + rect(-1.25, -1.1, 1.25, 1.1, "F.CrtYd", 0.05))
write(name, footprint(name, "Abracon AOTA-B201610S 2.0x1.6 mm molded inductor, pad 1 at the polarity dot. "
                            "Lands as on the Raspberry Pi RP2350 minimal design.", "inductor Abracon 2016 0806 polarity", body, -1.9, 1.9))

# 0402 capacitor with the lands of Raspberry Pi's RP2350 minimal design ("capc1005x50_wide"):
# 0.47 x 0.55 mm, centres 1.03 mm apart, which leaves a 0.56 mm gap. On that design the VREG_LX
# track runs through this gap under the regulator's input and output capacitors.
name = "C_0402_1005Metric_Gap0.56mm"
body = (pad("1", -0.515, 0, 0.47, 0.55) + pad("2", 0.515, 0, 0.47, 0.55)
        + rect(-0.5, -0.25, 0.5, 0.25, "F.Fab", 0.1)
        + rect(-0.9, -0.4, 0.9, 0.4, "F.CrtYd", 0.05)
        # the part is an ordinary 0402: KiCad's model of one
        + '\t(model "${KICAD10_3DMODEL_DIR}/Capacitor_SMD.3dshapes/C_0402_1005Metric.step" (offset (xyz 0 0 0)) '
          '(scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n')
write(name, footprint(name, "0402 capacitor, lands 0.47 x 0.55 mm with a 0.56 mm gap, as on the Raspberry Pi "
                            "RP2350 minimal design.", "capacitor 0402 1005 wide gap", body, -1.2, 1.2, fab=0.25))

# Hirose FH34SRJ-10S-0.5SH(50), catalogue page 4, recommended PCB mounting pattern:
# contact lands 0.3 x 0.8 mm at 0.5 mm pitch, span B = 4.5 mm; two retention lands
# 0.4 x 0.8 mm, inner distance E = 6.1 mm, outer distance F = 6.9 mm; the two rows
# are 2.5 mm apart centre to centre (3.3 mm over the outer edges).
# Contact 1 is at +x in the drawing's top view, with the contact row away from the viewer's side.
# SQFMI's Beepy board (github.com/sqfmi/beepy-hardware, 2023-09-08) has the same lands for the same part,
# with the contacts numbered the other way round.
name = "Hirose_FH34SRJ-10S-0.5SH_1x10-1MP_P0.50mm_Horizontal"
# Same page, recommended stencil pattern for a 0.1 mm stencil: 0.25 x 0.65 mm on each contact land, flush with
# the outer end of the land, and the retention lands in full. Paste as large as the contact lands is half
# as much again and can bridge at this pitch or creep into the connector, which is 1 mm high.
body = "".join(pad(str(n), round(2.25 - 0.5 * (n - 1), 2), -1.25, 0.3, 0.8, NO_PASTE)
               + paste(round(2.25 - 0.5 * (n - 1), 2), -1.325, 0.25, 0.65) for n in range(1, 11))
body += pad("MP", -3.25, 1.25, 0.4, 0.8) + pad("MP", 3.25, 1.25, 0.4, 0.8)
body += (rect(-3.3, -1.4, 3.3, 1.5, "F.Fab", 0.1) + circle(2.25, -0.4, 0.15, "F.Fab", 0.1)
         + line(-3.4, -1.5, -2.7, -1.5, "F.SilkS", 0.12) + line(2.7, -1.5, 3.4, -1.5, "F.SilkS", 0.12)
         + line(-3.4, -1.5, -3.4, 0.6, "F.SilkS", 0.12) + line(3.4, -1.5, 3.4, 0.6, "F.SilkS", 0.12)
         + circle(2.9, -2.0, 0.1, "F.SilkS", 0.12, "solid")
         + rect(-3.95, -2.15, 3.95, 2.15, "F.CrtYd", 0.05))
write(name, footprint(name, "Hirose FH34SRJ, 10 contacts, 0.5 mm pitch, top and bottom contact, back-flip. "
                            "Lands from the Hirose catalogue; body outline approximate.",
                      "connector Hirose FH34SRJ FPC FFC horizontal", body, -3.2, 3.2, fab=1.0))

# LXWCONN 18061-S10022BC302R: the flat-contact half of a magnetic pogo connector, right angle, 2 contacts at
# 2.80 mm. From the customer drawing rev. A of 2026-07-10: the mating face
# 5.65 mm from the hole row, housing 13.2 x 4.0 mm (15.2 over the side tabs) and 4.0 mm high. The origin is
# the middle of the two holes and the mating face points to +y. Seen from outside onto the face, board below,
# the N magnet is on the left: that is contact 1 here. The spring-pin half 18061-P10022BC302R has the same
# land pattern. Nothing but the two solder tails holds the part on the board.
import placement as pl  # noqa: E402
import vrml  # noqa: E402

c = vrml.POGO
assert abs((pl.POGO_LIP_X[1] - pl.POGO_LIP_X[0]) - c["width"]) < 1e-9, "the board's lip is as wide as the housing"
assert 2.0 >= pl.POGO_OUT + 0.1, "the side tabs end 2.0 mm behind the face: north of the board edge, clear of the lip's root"
name = "LXWCONN_18061-S10022BC302R_1x02_P2.80mm_Horizontal"
x, w, t = c["pitch"] / 2, c["width"] / 2, c["over_tabs"] / 2
back, face = c["face"] - c["depth"], c["face"]
# The drawing asks for 0.85 mm holes in 1.30 mm pads. The holes here are 1.0 mm in 1.5 mm pads: JLCPCB's
# record of the part says "2.54 mm" in one field and "2.8 mm" in another, and a 1.0 mm hole takes a 0.7 mm
# tail at either pitch. JLCPCB solders the part since 2026-11-30 (by hand before): in a 1.0 mm hole a
# 0.7 mm tail can lean about 10 degrees, so the housing has to lie flat on the board by itself.
body = "".join(f'\t(pad "{n}" thru_hole circle (at {px} 0) (size 1.5 1.5) (drill 1.0) (layers "*.Cu" "*.Mask"))\n'
               for n, px in (("1", -x), ("2", x)))
body += (rect(-w, back, w, face, "F.Fab", 0.1) + rect(-t, face - 3.0, -w, face - 2.0, "F.Fab", 0.1)
         + rect(w, face - 3.0, t, face - 2.0, "F.Fab", 0.1)
         # The silkscreen stops 0.9 mm short of the board edge: the face stands past it by placement.POGO_OUT
         # (1.8 mm since A9; the lines were drawn for 0.3 mm and two of them crossed the edge).
         + line(-w - 0.15, back - 0.15, w + 0.15, back - 0.15, "F.SilkS", 0.12)
         + line(-w - 0.15, back - 0.15, -w - 0.15, face - pl.POGO_OUT - 0.9, "F.SilkS", 0.12)
         + line(w + 0.15, back - 0.15, w + 0.15, face - pl.POGO_OUT - 0.9, "F.SilkS", 0.12)
         + rect(-t - 0.25, -0.9, t + 0.25, face + 0.25, "F.CrtYd", 0.05)
         + f'\t(model "${{KIPRJMOD}}/seed_trng.3dshapes/{name}.wrl" (offset (xyz 0 0 0)) '
           f'(scale (xyz {vrml.SCALE:.6f} {vrml.SCALE:.6f} {vrml.SCALE:.6f})) (rotate (xyz 0 0 0)))\n')
write(name, footprint(name, "LXWCONN 18061, magnetic pogo connector, flat-contact half, right angle, 2 contacts, "
                            "2.80 mm pitch. Lands from the LXWCONN drawing; body outline from the same drawing.",
                      "connector magnetic pogo LXWCONN 18061 horizontal", body, -2.0, 7.0, fab=1.0)
      .replace("(attr smd)", "(attr through_hole)"))
scene = vrml.Scene()
vrml.pogo_half(scene, pins=False)
shapes = os.path.join(os.path.dirname(HERE), "seed_trng.3dshapes")
os.makedirs(shapes, exist_ok=True)
with open(os.path.join(shapes, name + ".wrl"), "w") as f:
    f.write(scene.text())
print("wrote", name + ".wrl")
# Plain bodies for the parts KiCad's library has no model of (the MCU, the inlet switch, the display
# connector, the core inductor): see vrml.py. board_lib.py hangs them on the footprints by name.
for made in vrml.write_simple(shapes):
    print("wrote", made + ".wrl")


# Tactile switch with a body of 6 x 6 mm and four gull-wing leads, soldered by hand: one set of lands for the
# common makes, so that the switch can be changed for another height or another maker's without a new board.
# The makers' own lands, as distances from the middle along the leads and across them:
#   Omron B3FS (lead span 8.0 mm, body 6.0 x 6.3):   1.6 x 1.4 mm at 4.0 / 2.25, that is 3.2 to 4.8 mm
#   Omron B3S (lead span 9.0 mm, body 6.0 x 6.6):    1.55 x 1.3 mm at 3.975 / 2.25, 3.2 to 4.75 mm
#   Diptronics DTSM-6 (lead span 9.0 mm, body 6.2):  9.50 mm over the lands, 6.40 between, 1.30 wide, 4.50 pitch
# The lands here are 2.2 x 1.4 mm at 4.1 / 2.25: from the body's side at 3.0 mm to 5.2 mm, which is 1.2 mm past
# the toe of a B3FS and 0.7 mm past the toe of the two with a 9.0 mm span, room for the iron. A switch with a
# 10 mm span (TE FSM) would have 0.2 mm left and is not meant to go here.
# The leads run along x. Pad 1 is the pair at -y, pad 2 the pair at +y, as on KiCad's SW_SPST_Omron_B3FS-100xP:
# each of the two contacts is a strip that goes through the body and comes out at both ends (Omron's drawing
# "Terminal Arrangement/Internal Connection": terminals 1-2 are one strip, 3-4 the other, each pair facing
# each other across the body). The model is KiCad's of the B3FS-100xP, 3.1 mm high.
# Omron: dimensions without a tolerance of their own are +-0.4 mm, so the lead span is 7.6 to 8.4 mm.
name = "SW_Tactile_6x6mm_SMD_4Lead_Span8-9mm_HandSolder"
body = ("".join(pad(n, sx * 4.1, y, 2.2, 1.4) for n, y in (("1", -2.25), ("2", 2.25)) for sx in (-1, 1))
        + rect(-3.0, -3.15, 3.0, 3.15, "F.Fab", 0.1) + circle(0, 0, 1.5, "F.Fab", 0.1)
        # the two sides without leads, outside the widest body (6.6 mm), and the middle of each side with leads
        + line(-2.8, -3.45, 2.8, -3.45, "F.SilkS", 0.12) + line(-2.8, 3.45, 2.8, 3.45, "F.SilkS", 0.12)
        + line(-3.15, -1.2, -3.15, 1.2, "F.SilkS", 0.12) + line(3.15, -1.2, 3.15, 1.2, "F.SilkS", 0.12)
        + rect(-5.45, -3.6, 5.45, 3.6, "F.CrtYd", 0.05)
        + '\t(model "${KICAD10_3DMODEL_DIR}/Button_Switch_SMD.3dshapes/SW_SPST_Omron_B3FS-100xP.step" '
          '(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n')
write(name, footprint(name, "Tactile switch, 6 x 6 mm, four gull-wing leads, lead span 8 to 9 mm: Omron B3FS and B3S, "
                            "Diptronics DTSM-6 and the like. Lands longer than the makers', for soldering by hand.",
                      "tactile switch 6x6 SMD B3FS B3S DTSM-6", body, -4.4, 4.4, fab=1.0))


# Tooling hole for JLCPCB's assembly line: 1.152 mm, not plated, solder mask pulled back 0.148 mm, as its help
# page "How to add tooling holes for PCB assembly order" asks. Two or three in opposite corners; when a board
# has none, or holes that are not as the page says, JLCPCB drills its own where it sees fit.
# The mask opening is the size of the pad, 1.152 + 2 x 0.148 mm. A pad of the hole's size with a mask margin
# does not work: KiCad plots no margin for a pad that is on the mask layers only, and the opening comes out
# as large as the hole (found by the review of the manufacturing files, 2026-11-29; check_fab.py looks now).
name = "ToolingHole_JLCPCB_1.152mm"
body = ('\t(pad "" np_thru_hole circle (at 0 0) (size 1.448 1.448) (drill 1.152) (layers "*.Mask"))\n'
        + circle(0, 0, 1.0, "F.CrtYd", 0.05) + circle(0, 0, 1.0, "B.CrtYd", 0.05) + circle(0, 0, 0.7, "F.Fab", 0.1))
write(name, footprint(name, "Tooling hole for JLCPCB assembly, 1.152 mm, not plated", "tooling hole JLCPCB", body, -1.9, 1.9)
      .replace("(attr smd)", "(attr exclude_from_pos_files exclude_from_bom)"))


# RP2350A / RP2354A in QFN-60: KiCad's own footprint with another exposed pad. Nine ground vias stand in that
# pad on a 1.2 mm grid, as in Raspberry Pi's footprint rpi_rp2350a_vias (minimal design R4-S1, MIT licence);
# route_board.py lays them. KiCad's footprint prints nine squares of paste, each right on top of one of them,
# and leaves the pad bare all over, so the paste would run down the holes. Raspberry Pi's footprint covers
# each via with a dot of solder mask and prints the paste in sixteen windows between the dots. That is done
# here: the windows are the reference's, the mask is the pad's opening less a dot of 0.6 mm on each via.
def qfn60_with_vias():
    src = os.path.join(kicad_cli.KICAD, "SharedSupport", "footprints", "Package_DFN_QFN.pretty",
                       "QFN-60-1EP_7x7mm_P0.4mm_EP3.4x3.4mm.kicad_mod")
    with open(src, encoding="utf8") as f:
        text_ = f.read()
    old_name, new_name = "QFN-60-1EP_7x7mm_P0.4mm_EP3.4x3.4mm", "QFN-60-1EP_7x7mm_P0.4mm_EP3.4x3.4mm_Vias1.2mm"
    out, i, dropped, bared = [], 0, 0, 0
    while True:   # copy the file, pad by pad
        j = text_.find("\t(pad ", i)
        if j < 0:
            out.append(text_[i:])
            break
        out.append(text_[i:j])
        depth, k = 0, j + 1
        while True:
            depth += {"(": 1, ")": -1}.get(text_[k], 0)
            k += 1
            if depth == 0:
                break
        block = text_[j:k + 1]   # with its line end
        if block.lstrip().startswith('(pad ""') and '"F.Paste"' in block:
            dropped += 1          # one of KiCad's nine squares of paste
        elif block.lstrip().startswith('(pad "61"'):
            assert '(layers "F.Cu" "F.Mask")' in block
            out.append(block.replace('(layers "F.Cu" "F.Mask")', '(layers "F.Cu")'))
            bared += 1
        else:
            out.append(block)
        i = k + 1
    assert (dropped, bared) == (9, 1), (dropped, bared)
    body_ = "".join(out).rstrip()
    assert body_.endswith(")")
    body_ = body_[:-1].rstrip() + "\n"
    extra = ""
    for sx in (-1, 1):
        for sy in (-1, 1):   # Raspberry Pi's sixteen windows, 4.42 mm2 in all
            extra += paste(sx * 1.525, sy * 1.525, 0.25, 0.25) + paste(sx * 0.625, sy * 0.625, 0.75, 0.75)
            extra += paste(sx * 1.45, sy * 0.6, 0.4, 0.6) + paste(sx * 0.6, sy * 1.45, 0.6, 0.4)
    grid, dot, vias = (-1.8, -1.2, 0.0, 1.2, 1.8), 0.3, (-1.2, 0.0, 1.2)
    for xa, xb in zip(grid, grid[1:]):
        for ya, yb in zip(grid, grid[1:]):   # the opening in sixteen pieces, each cut back round the vias at its corners
            corners = [((xa, ya), (0, -1), (1, 0)), ((xb, ya), (1, 0), (0, 1)), ((xb, yb), (0, 1), (-1, 0)), ((xa, yb), (-1, 0), (0, -1))]
            pts = []
            for (cx, cy), (ix, iy), (ox, oy) in corners:   # corner, the way in, the way out
                if cx in vias and cy in vias:
                    for step in range(7):
                        a = math.radians(15 * step)
                        pts.append((cx + dot * (-ix * math.cos(a) + ox * math.sin(a)), cy + dot * (-iy * math.cos(a) + oy * math.sin(a))))
                else:
                    pts.append((cx, cy))
            xy = " ".join("(xy %.4f %.4f)" % q for q in pts)
            extra += f'\t(fp_poly (pts {xy}) (stroke (width 0) (type solid)) (fill yes) (layer "F.Mask"))\n'
    body_ = body_.replace(f'(footprint "{old_name}"', f'(footprint "{new_name}"', 1).replace(
        f'(property "Value" "{old_name}"', f'(property "Value" "{new_name}"', 1)
    write(new_name, body_ + extra + ")\n")


qfn60_with_vias()
