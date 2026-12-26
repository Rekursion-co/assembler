# Making itself

Can an Assembler build an Assembler? **Not today.** These are the numbers from `python evals/selfbuild.py`:

| Question | Today | Kind of number |
|---|---|---|
| Made parts that fit into one of its own machines | <!-- fit -->40 %<!-- /fit --> | Size only. An upper limit |
| Screws of a size that N11 can drive (up to M3) | <!-- screws -->10 %<!-- /screws --> | Size only. An upper limit |
| Price of the parts that is raw material | <!-- raw -->22 %<!-- /raw --> | Estimate |
| Parts of itself that it has really made | 0 | Nothing has been built |

## What stands in the way

- **Its mill is small.** H-Mill-drill travels 84 x 70 x 35 mm. Three of five made parts are bigger. An outside mill makes them today.
- **It cannot turn shafts.** H-Turning only parts short spacers.
- **It cannot weld, lift or wire itself.** People do that.
- **It buys its precision.** Rails, ball screws and bearings come from a few makers, most of them in one country. Motors too, until the [motor cell](../design/Motors/README.md) has been built and tested. So far it exists as files and in the simulation.

## The way there

| Step | The factory makes | Needs |
|---|---|---|
| Factory 1 | Leads, printed holders, small brackets, simple circuit boards | B06, B09, B14, B16 |
| Factory 2 | Plates, shafts, covers and harnesses for the next one. People assemble | B01, B02, B03, B05, B08, B10, B12, B15, B18 |
| Factory 3 | Heavy modules put together without hands. Its own motors and gauges | B04, B07, B11, B13 |

Each step has an issue with the label `type: self-build`. The list with today's state, the goal and the first small step is [planning/self_build.csv](../planning/self_build.csv).

## What will still come from outside

People, raw metal, chips, bearings, instruments and paint. That is fine. The aim is a workshop that a town can copy, and not a closed loop.
