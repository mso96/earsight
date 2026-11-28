// ===== MEASURE TOMORROW (5 min, ruler or caliper) =====
// [CONFIRMED from datasheets/product pages]  modules 22x22 mm, holes 2.7 mm; screen module 22x29 mm,
//   active area 10.8x21.7, glass 13.5x27.9; board 55x55 mm; encoder push travel ~0.5 mm; 12x12 tact switch
// [ESTIMATED - measure and edit]  case_w, case_top, module stack height (lid_top / glass_top),
//   port centres p1..p4, usb/rst_y/boot_y, stock knob diameter and height
// Tip: print lid_test_plate.stl first (2 mm plate, ~15 min) and lay it on the kit to check every hole.
// Sesli Goz - top cover (lid) for the Genesis Mini case
// ALL SIZES ARE ESTIMATES until the kit is measured - change them here.
case_w     = 66;    // case outer size (square)
case_top   = 22;    // z of the case's top edge (in the assembly)
skirt      = 6;     // how far the lid slides down over the case
lid_top    = 40.5;  // z of the lid's top surface: modules sit on ~8.5 mm female headers (estimate)
wall       = 1.8;
fit        = 0.9;   // clearance around the case - generous because the case size is estimated (shim with tape if loose)
// port centres (x, y) relative to the case centre
// measured from the official top-view render (board 55 mm): ports sit left of a button strip on the right edge
p1 = [-12.6,-10]; p2 = [10.4,-10]; p3 = [10.4,13]; p4 = [-12.6,13];
enc_hole   = 16;    // opening for the encoder shaft
cap_d      = 24;    // knob cap diameter
cap_gap    = 0.8;   // gap around the cap (so it turns freely)
recess_h   = 2.5;   // the cap sinks into a recess: no visible gap under it
btn_hole   = 10.8;  // tight round hole around the 10 mm button cap - hides the square housing
dish_d     = 18;    // shallow dish around the button: finger finds it by touch
dish_h     = 1.2;
// 0.96" IPS screen module (22 x 29 mm) in port 3; its extra length points to the top edge
// layout: P1 encoder, P2 LED button, P3 screen (diagonal to the knob, never hidden by it), P4 buzzer
btn_p = p2; buz_p = p4;
scr_c      = [10.4, 16.5];   // centre of the screen glass (port 3)
win_bot    = [11.4, 22.4];   // window size at the bottom - just over the 10.8 x 21.7 active area
glass_top  = 34.4;           // z just above the screen glass: the bezel tunnel stops here
tunnel_w   = 1.2;            // bezel wall: hides the module and pins around the glass
win_top    = [23, 33];       // funnel opening at the lid surface (45-degree walls: readable from the side)
usb        = [1.8, 13, 8];  // USB-C cut-out on the +x side: y centre, width, height
rst_y      = 16;            // RESET button (+x side), y centre
boot_y     = -14;           // BOOT button (+x side), y centre
btn_cut    = [8, 7];        // side button cut-outs: width, height
$fn = 64;

funnel_wall = 1.5;
module funnel(grow) hull() {
  translate([scr_c[0], scr_c[1], lid_top - 0.005]) cube([win_top[0] + 2*grow, win_top[1] + 2*grow, 0.01], center=true);
  translate([scr_c[0], scr_c[1], glass_top]) cube([win_bot[0] + 2*grow, win_bot[1] + 2*grow, 0.01], center=true);
}
module lid() {
  difference() {
    union() { lid_body(); intersection() { funnel(funnel_wall);
      translate([0,0,case_top]) linear_extrude(lid_top - case_top) offset(r=5) offset(delta=-5) square(case_w + 2*fit, center=true); } }
    // screen funnel: only the screen shows, walls slope at 45 degrees
    translate([0,0,0.01]) funnel(0);
    translate([scr_c[0], scr_c[1], lid_top]) cube([win_top[0], win_top[1], 2], center=true);
    translate([scr_c[0], scr_c[1], glass_top]) cube([win_bot[0], win_bot[1], 2], center=true);
  }
}
module lid_body() {
  lid_shell();
}
module lid_shell() {
  ow = case_w + 2*fit + 2*wall;
  z0 = case_top - skirt;
  difference() {
    union() {
      translate([0,0,z0]) linear_extrude(lid_top - z0)
        offset(r=6) offset(delta=-6) square(ow, center=true);
    }
    // hollow inside
    translate([0,0,z0 - 1]) linear_extrude(lid_top - z0 - wall + 1)
      offset(r=5) offset(delta=-5) square(case_w + 2*fit, center=true);
    // openings
    translate([p1[0], p1[1], lid_top - 5]) cylinder(d=enc_hole, h=10);
    // orientation dimple next to the encoder (points to the wrist) - a dimple, so the lid lies flat when printed top-down
    translate([p1[0], p1[1] - (cap_d/2 + cap_gap) - 3.2, lid_top + 0.4]) sphere(d=3.2, $fn=32);
    translate([p1[0], p1[1], lid_top - recess_h]) cylinder(d=cap_d + 2*cap_gap, h=10);
    translate([btn_p[0], btn_p[1], lid_top - 5]) cylinder(d=btn_hole, h=10);
    translate([btn_p[0], btn_p[1], lid_top - dish_h + 0.01]) cylinder(d1=btn_hole, d2=dish_d, h=dish_h);
    // buzzer grille
    for (dx=[-4.5,0,4.5]) for (dy=[-4.5,0,4.5])
      translate([buz_p[0] + dx, buz_p[1] + dy, lid_top - 5]) cylinder(d=2.2, h=10, $fn=16);
    // USB-C and RESET/BOOT cut-outs in the skirt
    for (c=[[usb[0], usb[1], usb[2]], [rst_y, btn_cut[0], btn_cut[1]], [boot_y, btn_cut[0], btn_cut[1]]])
      translate([ow/2 - wall - 2, c[0] - c[1]/2, z0 - 1]) cube([wall + 3, c[1], c[2] + 1]);
  }
}
