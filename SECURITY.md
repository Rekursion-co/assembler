# Safety and security

## Something could hurt somebody

Examples: a clamping that lets go, a stop that does not stop, a wire without a fuse, a program that moves where a hand can be.

1. Stop. Do not try it again to be sure.
2. Tell us at once with the issue form *Report a danger*. If it involves a real injury or private details, write to [contact@rekursion.co](mailto:contact@rekursion.co) instead.
3. A maintainer adds the label `severity: danger` and holds back the files until it is solved.

### Dangers that are not solved yet

Findings F04, F25, F28, F30, F54, F56, F107, F112, F113, F114, F119, F128, F140, F144, F145, F148, F149, F153, F154, F161, F169, F173, F182, F196, F199, F358 and F362 in [planning/findings.csv](planning/findings.csv). The files hold an answer to each. What is missing is a person who may judge it, or a test with real parts. F153, F154, F161 and F169 belong to machines that the first line does not have:

| Finding | What is missing |
|---|---|
| F04 Milling programs hold the block on too little metal | A machinist reviews five of the new programs. They stay out of the repository until then |
| F25 Supplies and feeds without protection at their source | A licensed electrician checks the lists and the cabinet drawings |
| F28 Safety controller without circuit or program | Tests V1 to V5 on a bench, a competent person, and an answer from the maker about three coils |
| F30 Heater cut-outs had the wrong rating | Test V9 with each heater |
| F54 No plan for fumes, static charge and paste storage | Test V10 with real fume, and a competent person |
| F128 The lid of the module N22 on a bench has not been judged | A person who may judge safety circuits (ISO 13849-2), and trial S8. In the line it stands behind the closed guard |
| F56 Hazards are not checked by a competent person | A competent person signs each of the 143 hazards |
| F107 Nobody has judged the laser box of the motor cell | Switches at door, roof and scrap drawer and the light traps are [designed](design/Motors/electrical/README.md) and calculated. A laser safety officer has to measure at every seam and sign. The laser stays unplugged until then |
| F112 Fine aluminium dust and sparks in the mill cell | The circuit reads which bin stands in and whether air flows. A competent person has to judge the dust |
| F113 Hatch and housing of the mill cell are not signed | The lock and its [circuit](design/Mill/electrical/README.md) are designed and played with every single fault. A competent person has to sign them and the housing that stops a broken cutter. The spindle stays unplugged until then |
| F114 The clamps of the mill pallets are only calculated | Trial P16 pulls on clamped blanks |
| F153 Nobody has signed the safety circuit of the long mill, with its doors, hatch and housing | The [circuit](design/LongMill/electrical/README.md) with three locks in two channels and a button to confirm at each opening is drawn and played, and the housing is calculated against a broken cutter. A competent person has to sign both. The spindle stays unplugged until then |
| F154 Aluminium dust and steel sparks meet in the long mill | Trays and a bin for each metal with a switch that tells which set is in, an earthed hose at the cutter, an extinguisher of class D, and a competent person who judges the dust |
| F119 Fan wheels and the own spindle turn faster than anything we have tested | Trial P19 turns every wheel too fast in a closed steel box, and a competent person judges the housing |
| F144 The grinding wheel of the lathe cell can burst | Locks and two speed sensors are in the [circuit](design/Lathe/electrical/README.md). A ring test for each wheel, and a competent person who signs circuit and housing. The cell stays unplugged until then |
| F145 Aluminium chips, steel dust and water in the lathe cell | The circuit reads the tray and the flow of the coolant. A competent person has to judge the dust and the cleaning between two metals |
| F148 Four hatches of the gauge cell share one lock | Lock, bar and springs are in the [circuit](design/Gauge/electrical/README.md). A competent person has to accept our own contacts, or bought switches take their place. The cell stays unplugged until then |
| F149 Aluminium dust and steel dust in the gauge cell | The circuit reads the cassette and watches the suction. A competent person has to judge the dust |
| F161 Nobody has signed the safety circuit of the axis cell, and it stands 2 m high | The [circuit](design/Axis/electrical/README.md) with locks in two channels for hatch, shutter and lift stops all motors, also the one under test. It is drawn and played. A platform with a rail is drawn in place of a ladder. A competent person has to sign the circuit, the one lock at the hatch and the separate stop circuit. The cell stays unplugged until then |
| F169 Nobody has signed the safety circuit of the tray lift | The [circuit](design/Lift/electrical/README.md) with a lock in two channels is drawn and played. A competent person has to sign it, the single lock and the separation from the line. The lift stays unplugged until then |
| F196 Nobody has tried with a test finger what a hand reaches in the four cells | Two gaps were found by calculation and closed. At the inspection a person tries every gap of the built cells with a test finger, the drives without power |
| F199 The leak test of our own motors passed a motor that was never tested | Both windings are tested now, and a test without voltage refuses the motor. Nobody has tried it with real motors: use only motors that a person has tested by hand until trial P15 has passed |
| F260 The grinding wheel of the motor cell has no lock, and nobody has measured how long it runs on | The doors of the guard open 17 s after the power is off. Our rough sum says 9 s. Measure it five times without a drive (test MO-7) before anybody opens a door with this cell in use |
| F182 The door to the aisle opened against its own steps | Door, steps and the higher guard are drawn and calculated. A competent person has to sign steps and railing |
| F358 The lift belts of N01 had no clamp that held them | Arm and toothed plate are drawn, one belt alone carries 629 N by calculation. Nobody has pulled at one: a technician hangs 130 kg on each belt for an hour before the lift carries anything |
| F362 The front posts of the tunnel stand under its bearers without a screw | The first line has no tunnel over the aisle, so nobody stands under it. Before the board loader N18 or the axis cell gets its place there, its posts need screws at the top and more stiffness. Until then nobody builds the tunnel |
| F140 A hanging axis on our step drive D4 can fall when it is switched on | The program now catches the rotor from every place, in the simulation only. 100 starts on a bench. Until then no axis that hangs runs on a D4 |
| F173 Nobody has tried on a bench that the brake of a hanging axis stays shut without its encoder | The brake now opens only after the encoder has followed a push of the motor, in the simulation only. Pull the plug 20 times on a bench, and try every plug once before a load hangs on its motor. Until then no axis that hangs runs on a D4 |
| F272 The main breaker of 50 A protected nothing behind it | The lists have a C32 with four poles and thicker wires now. A licensed electrician has to decide the breakers, the wire sizes and the feed of the building. Until then nobody connects the mains |
| F273 The batteries of the control supply had no fuse of their own | A fuse of 10 A beside the batteries is on the order list. The electrician has to agree with the 10 A |
| F339 A stator of 200 °C cools on its block in the motor cell | The cell asks nobody to open until the stator has less than 60 °C by calculation, 6 to 25 minutes. Nothing measures it. Hold a thermometer to the first stator of each kind before a hand goes in |

`design/Control/run.py` refuses to run on real hardware until the hazard list, the settings of the safety controller, the tests of the electrician and tests V1 to V11 are signed. `python design/Control/release.py` lists these 25 signatures. Each of the four cells asks for signatures of its own, also before its bench test: `python design/Control/release.py Motors`. The review of the milling programs (F04) is not one of them. Do not remove that lock to try something. Use the [bench test](design/Control/START.md) for one machine instead.

**These files are not a safety case.** The hazard list was made by design tools. No competent person has checked it. Laws for machines, electrical work and lifting apply where you live, and only you can follow them. You use everything here [at your own risk](DISCLAIMER.md).

## Keys, personal data and software faults

- Do not open a public issue. Use *Report a vulnerability* on the [security page](https://github.com/rekursion-co/assembler/security) or write to [contact@rekursion.co](mailto:contact@rekursion.co).
- If you pushed a key by accident, make it invalid first. Deleting the commit is not enough.
- The page of the control program wants the code from `site.json` for every order except *Stop*. Without a code it answers only on its own computer. The code travels without encryption, so keep the page on a separate network that no guest and no other machine uses. Never connect it to the internet.
