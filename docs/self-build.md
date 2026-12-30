# Making itself

Can an Assembler build an Assembler? **Not today.** These are the numbers from `python evals/selfbuild.py`:

| Question | Today | Kind of number |
|---|---|---|
| Made parts that fit into one of its own machines | <!-- fit -->98 %<!-- /fit --> | Size only. An upper limit |
| Screws of a size that N11 can drive (up to M3) | <!-- screws -->10 %<!-- /screws --> | Size only. An upper limit |
| Price of the parts that is raw material | <!-- raw -->25 %<!-- /raw --> | Estimate |
| Parts of itself that it has really made | 0 | Nothing has been built |

## What stands in the way

- **Its mill is not built.** H-Mill-drill travels 84 x 70 x 35 mm, too little for three of five made parts. The [mill cell](../design/Mill/README.md) takes most of the others, but it exists only as files and in the simulation. The same is true for the [long mill](../design/LongMill/README.md), which takes parts up to 2.4 m. Together they would make 80 % of the milled and drilled pieces. An outside mill makes them today.
- **It cannot turn shafts yet.** H-Turning only parts short spacers. A [lathe cell](../design/Lathe/README.md) that turns and grinds is part of the first line, but it exists only as files and in the simulation.
- **It cannot weld, lift or wire itself.** People do that.
- **It buys its electronics.** Drives, input boxes and converters come from a few makers. The added module [N21](../design/Modules/N21/README.md) and two [boards of our own](../electronics/README.md) are drawn to change that.
- **It buys what it measures with.** A sensor is cheap, a calibrated one is not. The added module [N22](../design/Modules/N22/README.md) calibrates four kinds of [our own sensors](../electronics/sensors.md). Its two reference cells and its glass scale stay bought.
- **People break the edges and measure.** That is about 350 hours for one line. A [gauge cell](../design/Gauge/README.md) that takes over about 33 of them exists as files and in the simulation.
- **People put the axes together.** That is about 430 hours for one line. An [axis cell](../design/Axis/README.md) exists as files and in the simulation, but it saves only about 37 of them. It would need three to twelve lines to pay for itself.
- **It buys its precision.** Rails, ball screws and bearings come from a few makers, most of them in one country. [Our own linear unit](../design/Linear/README.md) could take the place of 96 of 125 bought units and screws. Nobody has built one yet. Motors too, until the [motor cell](../design/Motors/README.md) has been built and tested. So far it exists as files and in the simulation.

## The way there

| Step | The factory makes | Needs |
|---|---|---|
| Factory 1 | Leads, printed holders, small brackets, simple circuit boards | B06, B09, B14, B16 |
| Factory 2 | Plates, shafts, covers, harnesses and, with N21 and N22, its own drives, rail boards and sensors. People assemble | B01, B02, B03, B05, B08, B10, B12, B15, B18 |
| Factory 3 | Heavy modules put together without hands. Its own motors and gauges | B04, B07, B11, B13 |

Each step has an issue with the label `type: self-build`. The list with today's state, the goal and the first small step is [planning/self_build.csv](../planning/self_build.csv).

## What will still come from outside

People, raw metal, chips, bearings, instruments and paint. That is fine. The aim is a workshop that a town can copy, and not a closed loop.
