# Scorecard: Build32

24 December 2026. Aim: parts for one line under US$162,075. **Verdict: not ready to build.** This repository started from it.

| Area | Result | Why |
|---|---|---|
| Own checks | 39 of 39 passed | 17 planted faults caught by the main check alone |
| Six independent reviews | 68 findings | 8 dangerous, 17 stop the build, 29 stop the work |
| Structure and motion | Mostly sound | No collisions, every screw can be reached, screws and motors have margin |
| Small slides | Partly failed | Five leave their guide or come close to it |
| Made parts | Failed | 888 metal parts without drawing, fits never finished, unsafe clamping |
| Electrical | Failed | No protection at the source, no cabinet drawings, 87 sensors without a product |
| Safety | Failed | No safety circuit, heater cut-outs of the wrong rating, no person has signed |
| Control | Failed | Moves run in simulation. The way to real drives, modules and safety input does not start, a crash or stop can leave a wrong position, and there are no recipes for heat, force and torque |
| Vision | Partly failed | Ten of 52 checks look at the wrong place or moment |
| Buying | Failed | 98 of 618 lines cannot be ordered as written |
| Price of the parts | US$146,449 middle, US$101,691 to 213,456 | Too low. Cables, sensors, safety parts and dearer actuators are missing |
| Build time | 26.6 days median, 28.3 worst of 200 runs | Needs three used mills. Does not include the work on the findings |

**What it taught us:** thirteen of the 28 recorded blind spots can be closed with a page of textbook formulas. We should have started with those. Eight more were tests that agreed with the program because both were written from the same assumption.
