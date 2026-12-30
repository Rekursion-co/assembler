# Operating manual: where everything stands

Made by `python design/src/first_papers.py`. Do not edit. Nothing here is signed, sent, measured or tested, and nothing has been built. This page is the contents. The texts themselves were written before anything was built: correct them while the line is started.

## Read before you touch anything

1. [Risks](../Risk_assessment.md) and the instruction [training.md](training.md)
2. [What each stop button, door and lock does](../../../Electrical/Safety/settings.md)
3. [What a stop button of the cells does, and what it does not](../../../Electrical/Cells/README.md)

## Computers, start and stop

- [1. Try it without hardware](../../../Control/START.md#1-try-it-without-hardware)
- [2. The control computer](../../../Control/START.md#2-the-control-computer)
- [3. Give every module its address](../../../Control/START.md#3-give-every-module-its-address)
- [4. Give every drive its place](../../../Control/START.md#4-give-every-drive-its-place)
- [5. One machine on the bench](../../../Control/START.md#5-one-machine-on-the-bench)
- [6. Teach the cameras and the places](../../../Control/START.md#6-teach-the-cameras-and-the-places)
- [7. The line](../../../Control/START.md#7-the-line)
- [8. The four cells beside the line, the axis cell, its tray lift and the long mill](../../../Control/START.md#8-the-four-cells-beside-the-line-the-axis-cell-its-tray-lift-and-the-long-mill)
- [After a stop](../../../Control/START.md#after-a-stop)
- [Backup](../../../Control/START.md#backup)

## Cells

| Cell | What it does and how it is served | Wiring, stop, hatches | Test sheet |
|---|---|---|---|
| Motor cell | [README](../../../Motors/README.md) | [electrical](../../../Motors/electrical/README.md) | [sheet](../Tests/Motors.md) |
| Mill cell | [README](../../../Mill/README.md) | [electrical](../../../Mill/electrical/README.md) | [sheet](../Tests/Mill.md) |
| Lathe cell | [README](../../../Lathe/README.md) | [electrical](../../../Lathe/electrical/README.md) | [sheet](../Tests/Lathe.md) |
| Gauge cell | [README](../../../Gauge/README.md) | [electrical](../../../Gauge/electrical/README.md) | [sheet](../Tests/Gauge.md) |
| Calibrator N22 | [README](../../../Modules/N22/README.md) | [hazards](../../../Modules/N22/hazards.csv) | [sheet](../Tests/N22.md) |

## Machines of the line

| Place | Name | Text | Test |
|---|---|---|---|
| A-Datum-press | Datum press | [what it does](../../../Machines/A-Datum-press/README.md) | [test sheet](../Tests/A-Datum-press.md) |
| A-Lead-comb | Lead comb | [what it does](../../../Machines/A-Lead-comb/README.md) | [test sheet](../Tests/A-Lead-comb.md) |
| A-Service-holder | Service holder | [what it does](../../../Machines/A-Service-holder/README.md) | [test sheet](../Tests/A-Service-holder.md) |
| C-Board-production | Board carrier transfer | [what it does](../../../Machines/C-Board-production/README.md) | [test sheet](../Tests/C-Board-production.md) |
| C-Passive-scanner | Board resistance scanner | [what it does](../../../Machines/C-Passive-scanner/README.md) | [test sheet](../Tests/C-Passive-scanner.md) |
| E-Drive | Motor drive check | [what it does](../../../Machines/E-Drive/README.md) | [test sheet](../Tests/E-Drive.md) |
| E-Harness | Cable harness check | [what it does](../../../Machines/E-Harness/README.md) | [test sheet](../Tests/E-Harness.md) |
| H-Assembly-jig | Frame splice jig | [what it does](../../../Machines/H-Assembly-jig/README.md) | [test sheet](../Tests/H-Assembly-jig.md) |
| H-Finger-jig | Gripper finger tester | [what it does](../../../Machines/H-Finger-jig/README.md) | [test sheet](../Tests/H-Finger-jig.md) |
| H-Form-press | Sheet folding press | [what it does](../../../Machines/H-Form-press/README.md) | [test sheet](../Tests/H-Form-press.md) |
| H-Polymer | 3D printer | [what it does](../../../Machines/H-Polymer/README.md) | [test sheet](../Tests/H-Polymer.md) |
| H-Stock-saw | Stock saw | [what it does](../../../Machines/H-Stock-saw/README.md) | [test sheet](../Tests/H-Stock-saw.md) |
| L-Dispatch-station | Dispatch station | [what it does](../../../Machines/L-Dispatch-station/README.md) | [test sheet](../Tests/L-Dispatch-station.md) |
| L-Issue-rack | Issue rack | [what it does](../../../Machines/L-Issue-rack/README.md) | [test sheet](../Tests/L-Issue-rack.md) |
| L-Lot-gate | Lot gate | [what it does](../../../Machines/L-Lot-gate/README.md) | [test sheet](../Tests/L-Lot-gate.md) |
| N01 | Lift and shuttle | [what it does](../../../Machines/N01/README.md) | [test sheet](../Tests/N01.md) |
| N02 | Dock bay | [what it does](../../../Machines/N02/README.md) | [test sheet](../Tests/N02.md) |
| N03 | Sheet feeder | [what it does](../../../Machines/N03/README.md) | [test sheet](../Tests/N03.md) |
| N04 | Sheet aligner | [what it does](../../../Machines/N04/README.md) | [test sheet](../Tests/N04.md) |
| N07 | Lead maker | [what it does](../../../Machines/N07/README.md) | [test sheet](../Tests/N07.md) |
| N08 | Placing machine | [what it does](../../../Machines/N08/README.md) | [test sheet](../Tests/N08.md) |
| N09 | Soldering oven | [what it does](../../../Machines/N09/README.md) | [test sheet](../Tests/N09.md) |
| N10 | Part release station | [what it does](../../../Machines/N10/README.md) | [test sheet](../Tests/N10.md) |
| N11 | Screwdriver | [what it does](../../../Machines/N11/README.md) | [test sheet](../Tests/N11.md) |
| N12 | Lifting legs | [what it does](../../../Machines/N12/README.md) | [test sheet](../Tests/N12.md) |
| N13 | Rail setting jig | [what it does](../../../Machines/N13/README.md) | [test sheet](../Tests/N13.md) |
| N14 | Panel handler | [what it does](../../../Machines/N14/README.md) | [test sheet](../Tests/N14.md) |
| N16 | Paste printer | [what it does](../../../Machines/N16/README.md) | [test sheet](../Tests/N16.md) |
| N17 | Tray port | [what it does](../../../Machines/N17/README.md) | [test sheet](../Tests/N17.md) |
| N18 | Board loader | [what it does](../../../Machines/N18/README.md) | [test sheet](../Tests/N18.md) |
| N19 | Tray sealer | [what it does](../../../Machines/N19/README.md) | [test sheet](../Tests/N19.md) |
| S-Reference-witness | Reference gauge | [what it does](../../../Machines/S-Reference-witness/README.md) | [test sheet](../Tests/S-Reference-witness.md) |
| S-Utility-witness | Supply gauge | [what it does](../../../Machines/S-Utility-witness/README.md) | [test sheet](../Tests/S-Utility-witness.md) |

## By hand

- [Crimps and screws of the board SB8](../../../Papers/Hand_steps_SB8.md), [insulation test](../../../Papers/Insulation_test.md), [hoods, gloves and fumes](../../../Papers/Fumes.md)
- [Maintenance and spare parts](Maintenance.md)

## Still missing

A page for each fault that the screen can show, with photos. It can only be written at the finished line.
