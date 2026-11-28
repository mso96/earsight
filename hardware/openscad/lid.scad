include <lid_module.scad>
// printed upside down (top on the bed) - no supports needed
translate([0,0,lid_top]) rotate([180,0,0]) translate([0,0,0]) lid();
