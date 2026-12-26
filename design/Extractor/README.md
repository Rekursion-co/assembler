# The extractor

An extractor for fumes and chips with a motor from our own [motor cell](../Motors/README.md). The line needs two. **It has only been simulated. Nothing has been built, and no wheel has turned yet.** Do not order parts from these files.

![Section through the extractor: drum, filter, fan wheel and motor](../../docs/media/extractor.jpg)

It stands on the floor, 0.4 m wide and 0.7 m high, and weighs 23 kg.

## How it works

1. Air and chips enter the drum at a slant and turn round. Heavy chips fall to the ground.
2. The air goes through the filter from outside to inside.
3. A milled wheel of 152 mm throws it outward. The motor plate above lies in this air, which cools motor, drive and supply.
4. A switch tells the line that the fan really runs.

The one for fumes is the same without the filter. Its pipe goes outside.

## What the simulation shows

| Question | For fumes | For chips |
|---|---|---|
| Air | 475 m³/h | 566 m³/h |
| Speed | 7,000 rpm | 9,000 rpm |
| Pressure over the need of hoses and filter | at least 1.17 times | 1.17 times |
| Winding on a day with 40 °C | cooler than the other one | 120 °C of 130 °C |

- The wheel is 3.4 times as strong as needed at 1.2 times its speed.
- Every part is held, every screw fits, and the wheel turns freely.

**We did not calculate the fan from its blades.** We took a [measured fan](../Motors/proof/fan.csv) with the same proportions and scaled it with the laws of fans. Its points at other speeds fit within 4 %. Our blades have a shape of their own, so the first wheel must be measured.

## It costs more than a bought one

Two of them take about US$1,060 of parts and material. Two bought ones cost about US$390. Most of the difference is in the drives and supplies. Build them for independence and buy them if money matters more.

## Before anybody builds it

- **A wheel can burst.** Nobody has calculated whether the housing would hold the pieces ([F119](../../planning/findings.csv)). Trial P19 turns each wheel too fast in a closed steel box first.
- **Dust can burn.** Fine aluminium dust still goes through a water bath and never into this filter ([Fumes.md](../Papers/Fumes.md)).
- It has no place on the floor plan, no wiring and no drawings (F120). The lengths of the pipes are assumptions.

## Files

| Path | What |
|---|---|
| [inputs/](inputs) | Prices, and which parts may touch |
| [../Motors/inputs/air.csv](../Motors/inputs/air.csv), [fans.csv](../Motors/inputs/fans.csv) | Pipes, and size and speed of each fan |
| `src/cell.py` | Parts and screws |
| `src/draw.py` | The picture above and the one of the spindle |
| [data/](data) | Generated, do not change |

```sh
python design/Extractor/src/cell.py
cd verify
cargo run --release -- models extractor fast
```
