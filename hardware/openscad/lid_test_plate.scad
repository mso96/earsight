include <lid_module.scad>
// quick check: only the top plate with every opening, 2 mm thick (~15 min print)
// lay it on the kit: knob, button, screen and buzzer must line up
translate([0,0,-(lid_top - wall)]) intersection() {
  lid();
  translate([0,0,lid_top - wall]) linear_extrude(wall + 2) square(200, center=true);
}
