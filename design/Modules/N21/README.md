# N21 Board finisher

A machine that is added to the line. It stands above the loader N18 and does two jobs on the same board: before the oven it places the parts that are too big for N08, after the oven it loads the program and tests the board with 64 probes.

![The module on the sole plate of N18](module.png)

> **Nothing here has been built or tested.** Drawings, programs, calculations and simulations only. [Use it at your own risk](../../../DISCLAIMER.md).

## What it is for

- **It makes our own electronics possible.** The boards [R1](../../../electronics/R1/README.md) and [D4](../../../electronics/D4/README.md) replace the small modules on the machine rails and the bought step drives.
- **Boards leave the line finished.** Of 22 useful kinds of boards in [projects.csv](../../../planning/projects.csv) the line could finish 3 alone. With N21 it is 15.

**What it costs and saves.** Its parts cost about US$1,500 before freight and reserve. The boards that it finishes save about US$9,500 on one line at the same basis. That saving comes from the boards: a board house can assemble them too, for about US$630 a line. Against a board house N21 has paid for itself after three more lines, or earlier with boards for other things. What it really brings is that the line makes finished electronics alone. [All cases](../../../planning/price_with_boards.csv).

The line runs without it. Drawings, prices and control of the line do not change until somebody adds it.

## What it can do

| | |
|---|---|
| Board | 160 x 120 x 2 mm, on the carrier of the line |
| Largest part | 25 x 25 x 22 mm, 25 g, leads at 0.5 mm |
| Parts at hand | six lanes for tape of 12 to 44 mm, four channels of 29 x 88 mm for parts from trays |
| Nozzles | Juki 505, 506 and 508, changed by itself |
| Time | about 19 s for each part, in the simulation |
| Test | 64 probes, 7 inputs to measure 0 to 5 V, 24 V and 48 V, program over SWD. On a panel each of up to 45 small boards by itself |
| Mass and size | 42 kg, 476 x 748 mm on the plate of N18, 760 mm high |

## Files

[Parts](parts.csv) · [Drawings](drawings.pdf) · [Holes](holes.csv) · [Screws and joints](joints.csv) · [Wires](wires.csv) · [Settings of its rail board](setup.csv) · [Things to buy](purchased.csv) · [Price](price.csv) · [Assembly](sequence.csv) · [Threads in N18](n18_holes.csv) · [Axes](axes.csv) · [Accuracy](accuracy.csv) · [Hazards](hazards.csv) · [Trials](trials.csv)

```sh
"C:/Program Files/FreeCAD 26.3/bin/python.exe" src/build.py            # collisions in 40 places
"C:/Program Files/FreeCAD 26.3/bin/python.exe" src/build.py --travel   # a part of 25 x 25 x 22 mm over the whole area
"C:/Program Files/FreeCAD 26.3/bin/python.exe" src/build.py --write    # STEP files and tables
python src/draw.py          # drawings and pictures
python ../tools/price.py N21 # price
python src/wires.py         # settings of its rail board out of the wiring list
python src/jobs.py          # jobs for every board in electronics/
python ../../Control/test_modules.py   # the real control program places the large parts of all boards and tests one
```

The Rust model `finisher` in `verify/` checks the tables without using any of these programs.

## Add it to the line

1. Make and buy the parts, assemble on a bench ([sequence.csv](sequence.csv), steps 1 to 21).
2. Do the trials M1 to M5 before it goes near the line.
3. Drill the eight threads in N18, lift the module in, close the window.
4. Write `"modules": {"N21": {"tester": "http://<address of its small computer>:8091"}}` into `design/Control/site.json`. The control program then joins its machine, its jobs and the longer way of N18.
5. Bench test and teaching: `python bench.py N21`, then the cameras.

## What is not proven

- **Sizes of bought parts.** Nozzles, their holder, the push magnet, the probes and the cable chains are drawn from data sheets or from similar parts. Measure them before drilling. The drawings say where.
- **Nobody has picked anything with it.** The simulation knows no slipping, no static charge and no tape that sticks.
- **The camera needs a clear outline.** A part with a ragged lower side has to be tried and may need a print of black plastic around the camera.
- **Reels are changed by a person**, and a person carries trays between most machines of the line.
