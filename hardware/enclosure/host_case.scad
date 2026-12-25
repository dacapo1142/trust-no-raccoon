// Seed TRNG host - printed enclosure, FIRST MODEL of the proposal in PLAN.md. Not printed, not fitted.
//
// Four parts: a front shell (front wall with the display window and the holes for two button caps, and the
// four side walls), the two caps, alike, and a flat back cover with four posts. Four M2.5 x 10 countersunk screws go in
// from the front, through the front shell's posts and the board's holes, into heat-set inserts in the cover's posts.
//
// Coordinates are those of a KiCad footprint at the board's north-west corner, so that the model can be
// laid on the board for a render without turning anything:
//   x east, y NORTH (the board's y with its sign changed), z out of the component side.
//   z 0 is the component side of the board, z -t_pcb the display side. The front of the device is DOWN.
//
// Every number comes from params.scad, which case_params.py writes from the board's placement.py.
//
//   openscad -D 'part="front"' -o front.stl host_case.scad
//   openscad -D 'part="back"'  -o back.stl  host_case.scad      add -D insert_d=3.6 for an insert of 4.0 mm, see INSERTS
//   openscad -D 'part="cap"'   -o cap.stl   host_case.scad      one cap, as it is printed (print two)
//   openscad -D 'part="trial"' -o trial.stl  host_case.scad      the button strip and two caps, on the bed
//   add -D cut=true for the western half only, to look inside

include <params.scad>

part = "all";    // "front", "back", "caps" (both, in their places), "cap" (one, on the bed), "trial" (below) or "all"
cut = false;
$fn = 48;

z_b    = -t_pcb;              // display side of the board
z_in   = z_b - front_in;      // inner face of the front wall
z_out  = z_in - front_t;      // the front of the device
z_top  = back_in;             // inner face of the back cover
x0 = -(gap + wall);  x1 = W + gap + wall;
y0 = -(H + gap + wall);  y1 = gap_n + wall;      // south and north outer faces

module outline(inset = 0) {
    r = max(corner - inset, 0.2);
    hull() for (x = [x0 + inset + r, x1 - inset - r], y = [y0 + inset + r, y1 - inset - r])
        translate([x, y]) circle(r);
}

module rounded(x, y, r) { hull() for (i = [-1, 1], j = [-1, 1]) translate([i * (x - r), j * (y - r)]) circle(r); }

// The hole of a cap: through the skin that is left of the wall, and behind it a pocket for the cap's lip.
module cap_cut(b) {
    ax = cap_a[0] / 2 + cap_fit;  ay = cap_a[1] / 2 + cap_fit;
    translate([b[0], b[1], z_out - 1]) linear_extrude(front_t + 2) rounded(ax, ay, cap_r + cap_fit);
    if (cap_bevel > 0) translate([b[0], b[1], z_out]) hull() {        // its front edge, opened at 45 degrees
        translate([0, 0, -0.1]) linear_extrude(0.001) rounded(ax + cap_bevel + 0.1, ay + cap_bevel + 0.1, cap_r + cap_fit + cap_bevel + 0.1);
        translate([0, 0, cap_bevel]) linear_extrude(0.001) rounded(ax, ay, cap_r + cap_fit);
    }
    translate([b[0] - cap_pocket[0], b[1] - cap_pocket[1], z_out + cap_skin])
        cube([2 * cap_pocket[0], 2 * cap_pocket[1], front_t]);
}

// A cap with its top on z 0, as it is printed and as it lies in the device, whose front is down.
module cap() {
    ax = cap_a[0] / 2;  ay = cap_a[1] / 2;  e = 0.001;
    z1 = cap_side;  z2 = z1 + cap_lip;  z3 = z2 + cap_lip_edge;      // the lip's slope, its edge, the end
    difference() {
        union() {
            hull() {
                linear_extrude(e) rounded(ax - cap_chamfer, ay - cap_chamfer, cap_r - cap_chamfer);
                translate([0, 0, cap_chamfer]) linear_extrude(e) rounded(ax, ay, cap_r);
            }
            translate([0, 0, cap_chamfer]) linear_extrude(z3 - cap_chamfer) rounded(ax, ay, cap_r);
            hull() {                                                  // the lip, north and south only
                translate([0, 0, z1]) linear_extrude(e) rounded(ax, ay, cap_r);
                translate([0, 0, z2]) linear_extrude(z3 - z2) rounded(ax, ay + cap_lip, cap_r);
            }
        }
        difference() {
            translate([0, 0, cap_plate]) linear_extrude(z3) rounded(ax - cap_wall, ay - cap_wall, max(cap_r - cap_wall, 0.4));
            cylinder(d = cap_boss_d, h = cap_plate + cap_boss_h);
        }
        // the east and west side end higher
        translate([-ax - 1, -(ay - cap_wall), cap_short]) cube([2 * ax + 2, 2 * (ay - cap_wall), z3]);
        // and the lip is shorter than the cap is wide; beside it the corners end higher still, over the display's cable
        for (i = [-1, 1]) translate([i * (cap_lip_w / 2 + 2) - 2, -ay - 2, cap_corner]) cube([4, 2 * ay + 4, z3]);
        // the lip's inner lower edge, cut back at 45 degrees over the switch's leads
        hull() {
            translate([0, 0, z3 - cap_relief]) linear_extrude(e) square([2 * (ax - cap_wall), 2 * (ay - cap_wall)], center = true);
            translate([0, 0, z3 + 0.1]) linear_extrude(e) square([2 * (ax - cap_wall), 2 * (ay - cap_wall + cap_relief + 0.1)], center = true);
        }
    }
}

module caps() { for (b = buttons) translate([b[0], b[1], z_b - cap_top]) cap(); }

// The display window: straight for win_lip next to the glass, from there to the front open at 45 degrees.
// The shell is printed front down, so the slope is one a printer makes without support.
module window_cut() {
    w = [win[2] - win[0], win[3] - win[1]];
    c = front_t - win_lip;
    translate([win[0], win[1], z_in - win_lip - 0.01]) cube([w[0], w[1], win_lip + 1]);
    hull() {
        translate([win[0], win[1], z_in - win_lip - 0.01]) cube([w[0], w[1], 0.02]);
        translate([win[0] - c - 0.01, win[1] - c - 0.01, z_out - 0.02]) cube([w[0] + 2 * c + 0.02, w[1] + 2 * c + 0.02, 0.01]);
    }
}

module front_shell() {
    union() {
        difference() {
            union() {
                translate([0, 0, z_out]) linear_extrude(front_t) outline();
                translate([0, 0, z_in - 0.01]) linear_extrude(z_top - z_in + 0.01)
                    difference() { outline(); outline(wall); }
                for (h = holes) translate([h[0], h[1], z_in - 0.01]) cylinder(d = boss_d, h = z_b - z_in + 0.01);
            }
            window_cut();
            // screws: the hole, and the countersink for the head in the front face
            for (h = holes) translate([h[0], h[1], z_out]) {
                translate([0, 0, -1]) cylinder(d = screw_d, h = front_t + front_in + 2);
                translate([0, 0, -0.1]) cylinder(d1 = csk_d + 0.2, d2 = screw_d, h = (csk_d - screw_d) / 2 + 0.1);
            }
            for (b = buttons) cap_cut(b);
            // notches for the two USB-C sockets and the pogo connector, open to the back cover. They start
            // under below the component side: fit, taken up to a whole number of layers
            under = ceil(fit / layer - 0.001) * layer;
            for (x = usb_x) translate([x - usb_w / 2 - fit, y1 - wall - 0.5, -under])
                cube([usb_w + 2 * fit, wall + 1, z_top + under + 1]);
            // The pogo connector's notch. Under the connector the board has a lip that goes through the wall,
            // so this notch starts one layer before the display side. It is pogo_notch wide: the housing and,
            // on each side, room for the radius the board house leaves in the two inside corners at the lip's
            // root (params.scad). The connector's side tabs stay inside the wall and do not need the notch.
            pogo_from = lip > 0 ? z_b - layer : -under;
            translate([pogo_x - pogo_notch / 2, y0 - 0.5, pogo_from])
                cube([pogo_notch, wall + 1, z_top - pogo_from + 1]);
        }
    }
}

module back_cover() {
    difference() {
        union() {
            translate([0, 0, z_top]) linear_extrude(back_t) outline();
            for (h = holes) translate([h[0], h[1], 0]) cylinder(d = post_d, h = z_top + 0.01);
            // tabs that close the notches above the connectors: a whole number of layers high, leaving at
            // least fit above the connector; none where less than a layer is left (the pogo connector)
            usb_tab = floor((z_top - usb_h - fit) / layer + 0.001) * layer;
            pogo_tab = floor((z_top - pogo_h - fit) / layer + 0.001) * layer;
            // Cut from the outline itself: faces that only nearly meet the cover's edge leave a mesh that is not closed.
            intersection() {
                translate([0, 0, z_top - max(usb_tab, pogo_tab)]) linear_extrude(max(usb_tab, pogo_tab) + back_t) outline();
                union() {
                    if (usb_tab > 0) for (x = usb_x) translate([x - usb_w / 2 - fit + 0.15, y1 - wall, z_top - usb_tab])
                        cube([usb_w + 2 * fit - 0.3, wall + 1, usb_tab + back_t / 2]);
                    if (pogo_tab > 0) translate([pogo_x - pogo_notch / 2 + 0.15, y0 - 1, z_top - pogo_tab])
                        cube([pogo_notch - 0.3, wall + 1, pogo_tab + back_t / 2]);
                }
            }
        }
        // the holes for the inserts, from the board's side, closed towards the back
        for (h = holes) translate([h[0], h[1], 0]) {
            translate([0, 0, -1]) cylinder(d = insert_d, h = insert_deep + 1);
            translate([0, 0, -0.1]) cylinder(d1 = insert_d + 2 * insert_lead + 0.2, d2 = insert_d, h = insert_lead + 0.1);
        }
    }
}

module half() { intersection() { children(); translate([x0 - 1, y0 - 1, z_out - 5]) cube([W / 2 - x0 + 1, y1 - y0 + 2, 40]); } }

// The front shell's southern strip, south of the display window, and both caps, laid out for one print: to try the
// buttons on the real board before the whole shell is printed. The board goes in from behind, as in the device.
module trial() {
    translate([0, -win[1], -z_out]) intersection() {
        front_shell();
        translate([x0 - 1, y0 - 1, z_out - 1]) cube([x1 - x0 + 2, win[1] - y0 + 1, 40]);
    }
    for (i = [0, 1]) translate([W / 2 - 10 + 20 * i, 10, 0]) cap();
}

module chosen() {
    if (part == "front" || part == "all") color("#3a3f47") front_shell();
    if (part == "caps" || part == "all") color("#e08a2e") caps();
    if (part == "back" || part == "all") color("#9aa3ad") back_cover();
    if (part == "cap") cap();
    if (part == "trial") trial();
}

if (cut) half() chosen(); else chosen();
