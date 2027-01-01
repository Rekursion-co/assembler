# Test sheet: Motor cell

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

252 kg, 29 axes. [Text](../../../Motors/README.md), [drawings](../../../Motors/build/drawings.pdf), [wiring](../../../Motors/electrical/README.md). **The group Safety comes first, as far as it goes without cutter, wheel, laser and heater. None of these four is switched on before the whole group has passed.**

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Motors/build/drawings.pdf | inside the limits of the sheet | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | Before power | Insulation 500 V of the 230 V wires against earth, supplies unplugged | above 1 Mohm | insulation tester |  |  |  |
| 6 | First power | Supplies alone, then one fuse after the other | 24 and 48 V within 5 %, no fuse blows | multimeter |  |  |  |
| 7 | Safety | MO-1 Stop. Press the stop button of the cell while its axes move. Then press a stop button of the line. Then open a door of the line | Axes stop at once. K11 and K12 drop 1.5 s later, at most 0.3 s more. No start without the blue button | stop watch, lamp |  |  |  |
| 8 | Safety | MO-2 One contactor alone. Take K11 out of action by hand and stop the cell. The same with K12 | The cell stops with the other one. It does not start again until both work | voltmeter |  |  |  |
| 9 | Safety | MO-3 Switches of the laser box, without the laser. Put a lamp in place of the source. Lift the leaf, take the cover off, pull the drawer out, press stop. Then pull one wire of each switch | The lamp goes out at once each time and stays off until the wire is back. After cover and drawer it needs the blue button | lamp 230 V |  |  |  |
| 10 | Safety | MO-4 Light outside the closed box. Only by a laser safety officer: measure at 1080 nm and full power at the slit of the strip, at leaf, scrap drawer, roof and cable gland, and where fibre and smoke go out | Below the limit of class 1. We count with 1.95 mW, the officer sets the number | power meter for 1080 nm |  |  |  |
| 11 | Safety | MO-5 Time until the light is gone. Open leaf, cover and drawer in turn while the beam goes onto a cooled block. Only by the laser safety officer | Shorter than the time in which the opening gets wide enough for light. The officer sets the number | fast light sensor |  |  |  |
| 12 | Safety | MO-6 Limits of the heaters. Hold each thermostat in hot air. Then bridge the output of each temperature controller at low power | The second contactor drops each time and stays open until a person resets the thermostat | hot air gun, thermometer |  |  |  |
| 13 | Safety | MO-7 Run-down of the grinding wheel. Full speed, then take the power away. Five times | It stands less than 17 s after the contactors have opened, because then the doors of the line may open | stop watch, reflecting tape |  |  |  |
| 14 | Safety | MO-8 Air tank. Read the test mark of the tank. Raise the pressure slowly until the safety valve blows. Then shut off the pump and open the drain | The mark counts in your country. The valve blows at 8.5 bar, at most 10 % more. The tank gets empty | pressure gauge class 1.6 |  |  |  |
| 15 | Safety | MO-10 Test finger. Try every gap of the closed cell with a jointed test finger and a hand | No moving part and no live part is reached | test finger 12 x 80 mm |  |  |  |
| 16 | Axes | Coil: both ends | way 720.0 degrees, no knock | cellbench.py |  |  |  |
| 17 | Axes | Cut feed: turns | at least 1200 degrees a second both ways | cellbench.py |  |  |  |
| 18 | Axes | Cut Y: both ends | way 124.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 19 | Axes | Cut X: both ends | way 64.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 20 | Axes | Stacker turn: both ends | way 80.0 degrees, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 21 | Axes | Stacker lift: both ends | way 58.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 22 | Axes | Stacker lever: both ends | way 55.0 degrees, no knock | cellbench.py |  |  |  |
| 23 | Axes | Stacker pull: both ends | way 19.3 mm, no knock | cellbench.py |  |  |  |
| 24 | Axes | Door: both ends | way 160.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 25 | Axes | Press Z: both ends | way 158.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 26 | Axes | Press Z: brake | sinks at most 0.1 mm when it shuts, 2.6 kg hang on it | dial gauge |  |  |  |
| 27 | Axes | Grind Z: both ends | way 190.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 28 | Axes | Grind Z: brake | sinks at most 0.1 mm when it shuts, 3.0 kg hang on it | dial gauge |  |  |  |
| 29 | Axes | Grind C: both ends | way 720.0 degrees, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 30 | Axes | Grind X: both ends | way 40.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 31 | Axes | Grind spindle: turns | at least 144000 degrees a second both ways | cellbench.py |  |  |  |
| 32 | Axes | Wind Z: both ends | way 190.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 33 | Axes | Wind Z: brake | sinks at most 0.1 mm when it shuts, 2.6 kg hang on it | dial gauge |  |  |  |
| 34 | Axes | Wind C: both ends | way 720.0 degrees, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 35 | Axes | Wind X: both ends | way 40.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 36 | Axes | Join Z: both ends | way 190.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 37 | Axes | Join Z: brake | sinks at most 0.1 mm when it shuts, 3.8 kg hang on it | dial gauge |  |  |  |
| 38 | Axes | Join C: both ends | way 720.0 degrees, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 39 | Axes | Join X: both ends | way 64.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 40 | Axes | Join driver: turns | at least 360 degrees a second both ways | cellbench.py |  |  |  |
| 41 | Axes | Test load: turns | at least 14400 degrees a second both ways | cellbench.py |  |  |  |
| 42 | Axes | Test contacts: both ends | way 28.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 43 | Axes | Runner X: both ends | way 1060.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 44 | Axes | Runner Z: both ends | way 150.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 45 | Axes | Runner Z: brake | sinks at most 0.1 mm when it shuts, 3.1 kg hang on it | dial gauge |  |  |  |
| 46 | Axes | Runner arm: both ends | way 180.0 degrees, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 47 | Axes | Runner wrist: both ends | way 260.0 degrees, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 48 | Axes | Runner finger 1: both ends | way 29.8 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 49 | Axes | Runner finger 2: both ends | way 29.8 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 50 | Whole machine | python design/Control/cellbench.py Motors | every step says passed | cellbench.py |  |  |  |
| 51 | Function | MO-9 Signals that the program asks for. Take each of the five signals away in turn: powder air, glue air, power is on, laser has mains, suction | The program stops the job that needs the signal and names it | none |  |  |  |
| 52 | Function | MO-11 Force of press and pin. python cellbench.py Motors give | About 2,600 N under the press and 510 N under the joining head. The program compares | hanging scale 300 kg of the trials on a lever with equal arms |  |  |  |
| 53 | Trials | P15 Compare the first own motor with the bought one. Again with a motor that the cell has made: Hang weights on a lever and measure the holding torque, then the torque at 300, 600, 1000 and 1500 rpm against a brake. Measure the temperature of the winding by its resistance after two hours | At least 80 % of the torque of the bought motor at every speed and below 110 °C | see planning/trials.csv |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
