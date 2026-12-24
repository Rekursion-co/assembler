// Loose sample only. Nominal mm.
$fn=128;
od=16; bore=4.2; height=10;
difference(){cylinder(d=od,h=height);translate([0,0,-1])cylinder(d=bore,h=height+2);}
