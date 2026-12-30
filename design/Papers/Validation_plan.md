# Validation plan, draft

**For the whole line of 56 machines, the second line. The first line has its own papers in [FirstLine/Papers](../FirstLine/Papers/README.md): use those for the first build.**

Done after wiring, before the first automatic run. Each line is signed in [validation.csv](validation.csv).

| no | function | how | passes_if |
|---|---|---|---|
| V1 | Emergency stop | Press each of the 6 buttons while all axes run in the test program. Then each contact alone, with one wire lifted. Then ten lines of Electrical/Safety/faults.csv, chosen by the person who signs | Both contactors open every time, 1.5 s after the press. What happens is what the fault table says. No axis moves after the time in stopping.csv. The controller shows a fault with one wire lifted |
| V2 | Stopping way | Film the ten axes with the longest way at 240 pictures a second beside a ruler, five stops each | No way longer than 1.1 times stopping.csv |
| V3 | Doors | For each door: open button outside and inside while running; start with the door open; pull at the locked door with 1 kN; hold the lock relay K3 closed by hand and press reset; with power on, all axes standing still and nobody inside, pull each escape release with a cord that was tied to it before | Lock opens only 17 s after both contactors are open and only while the button is held. No start. Lock holds. No start with K3 held. The escape release inside stops the line at once |
| V4 | Restart from outside | Hang a padlock into the hasp of each door switch; try to close; press every reset button; take it away; close; press only the reset buttons of the other doors | No start until the own button of that door was pressed. Horn 5 s before power comes |
| V5 | Brakes | Run bench.py on every machine; hang 1.25 times the load of stopping.csv on each vertical axis for 10 min | Sinks less than 0.1 mm at switching, less than 0.5 mm in 10 min |
| V6 | Guard | Measure every opening and height; push 300 N outwards at the middle of each panel | Sizes as in guard.csv, panel stays in its frame |
| V7 | Loss of power | Open the main switch at full speed with parts held. Then switch the battery unit off too, stand inside and press the escape release of each door | Only light pieces on suction cups fall, everything else stays held for 60 s, vertical axes stay, computer shuts down by itself, no start when power returns. Each door opens from inside without power and without a tool |
| V8 | Instruction | Each person shows knife change, heater cleaning, trolley and lifting | Signed list |
| V9 | Heaters and fire | Bridge the controller output of each heater; test button of each smoke alarm | Each of the two limits opens its contactor below the temperature on its label, also with the other one bridged and with a broken thermocouple. Alarm stops the line |
| V10 | Noise, light, fumes | Measure noise and light during a full run. Air meter at every hood of Papers/fumes.csv. Smoke stick at both benches. Aldehydes in the breath of the person who solders, one shift | Below 80 dB(A) at the doors, no laser above class 2, at least the planned air at every hood, smoke goes into the hood, less than half of 0.1 mg/m3 |
