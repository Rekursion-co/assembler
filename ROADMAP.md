# Roadmap

Each stage ends with a proof and not with a date. We go on when the proof is there.

| Stage | Question | Proof | Board milestone |
|---|---|---|---|
| **1 Sound on paper** | Can a stranger order, make and wire it from the files? | All findings marked *danger* and *stops build* are closed. Preflight has no failing model without a reason | `1 Sound on paper` |
| **2 Proven on the bench** | Do the parts we doubt do their job? | Trials T01 to T21 and P01 to P09 are passed or have led to a change | `2 Bench trials` |
| **3 First three machines** | Do drawings, wiring, program and safety work together? | N07 lead maker, N11 screwdriver and H-Polymer printer each run 100 cycles, reported by two people | `3 First three machines` |
| **4 First line** | Does the whole line run? | One real product goes through the line, 48 h without a safety stop | `4 First line` |
| **5 Factory 2** | How much can the first line make for the second? | The self-build numbers are measured and not calculated | `5 Factory 2` |

## Why these three machines first

- **N07** makes leads. The factory needs hundreds of them, and a bad crimp is easy to measure.
- **N11** drives small screws. It tests vision, vacuum and torque on one table.
- **H-Polymer** prints. It makes sensor holders for all other machines and it is the least dangerous.

They are also bench-sized, cheap and useful even if the big line is never built.

## Rules for the build

These limits stay unless the [decision log](docs/decisions.md) says otherwise.

- Parts for one line cost at most US$150,000, without machine tools, workshop and work. That is the first line, where [some places wait](planning/first_line.csv).
- One line is built in under 30 days once all parts are on the floor.
- Nobody is inside the guard while a drive has power.

## Making itself

The long list is [planning/self_build.csv](planning/self_build.csv), explained in [self-build](docs/self-build.md).
