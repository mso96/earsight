// Sesli Goz - big tactile cap that slides OVER the kit's existing encoder knob
// Crush ribs inside grip knobs of slightly different sizes.
cap_d      = 24;   // outer diameter (mm) - fits the 22 mm module footprint
cap_h      = 13.5;   // reaches down into the lid recess, so no gap shows (set from the measured knob height)
pocket_d   = 14;   // pocket diameter - a bit bigger than the existing knob
pocket_h   = 11;     // hollow depth: covers the stock knob down to the lid
grip_h     = 8;    // crush ribs only in the top part
rib_count  = 8;    // crush ribs inside the pocket
rib_depth  = 1.0;  // how far each rib sticks in (grips knobs pocket_d - 2*rib_depth .. pocket_d)
ridges     = 24;   // outside grip ridges
$fn = 96;

difference() {
  union() {
    cylinder(d=cap_d - 2, h=cap_h);
    for (i=[0:ridges-1]) rotate(i*360/ridges)
      translate([cap_d/2 - 1.6, 0, 0]) cylinder(d=2.4, h=cap_h, $fn=16);
    // pointer line + dot on top: direction by touch
    translate([0, -1.2, cap_h]) cube([cap_d/2 - 3, 2.4, 1.2]);
    translate([cap_d/2 - 4.5, 0, cap_h]) sphere(d=3.4, $fn=32);
  }
  // pocket with crush ribs left standing
  translate([0,0,-0.01]) difference() {
    cylinder(d=pocket_d, h=pocket_h);
    for (i=[0:rib_count-1]) rotate(i*360/rib_count)
      translate([pocket_d/2, 0, pocket_h - grip_h]) cylinder(d=2*rib_depth, h=grip_h, $fn=16);
  }
  translate([0,0,-10]) cylinder(d=100, h=10);
}
