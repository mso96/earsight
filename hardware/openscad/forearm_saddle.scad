// Sesli Goz - minimal forearm saddle
// Smaller than the kit's case: the case overhangs it a little, so nothing sticks out.
// The velcro strap runs through a shallow channel underneath - no side wings.
width      = 56;   // across the arm (mm) - narrower than the top of a forearm
length     = 60;   // along the arm
thick      = 8;    // total height
arm_r      = 55;   // curve radius under the saddle (bigger = flatter)
arm_apex   = 2.5;  // where the arm curve peaks (sets material above the arm)
strap_w    = 27;   // velcro strap width + clearance
strap_d    = 2.5;  // channel depth for the strap
corner_r   = 10;   // soft rounded corners
$fn = 160;

module arm(r) translate([0, -1, arm_apex - arm_r + (r - arm_r)]) rotate([-90,0,0]) cylinder(r=r, h=length + 2);

difference() {
  translate([0, length/2, 0]) linear_extrude(thick)
    offset(r=corner_r) offset(delta=-corner_r) square([width, length], center=true);
  arm(arm_r);
  // strap channel: a deeper curve, only in the middle band
  intersection() {
    arm(arm_r + strap_d);
    translate([-50, length/2 - strap_w/2, -20]) cube([100, strap_w, 40]);
  }
}
