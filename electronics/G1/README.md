# G1 light gate

A small board that looks for light it sends itself. A sender and a receiver make a beam that a part breaks. A third version looks at a surface up to 25 mm in front of it. One board serves all three: only a few parts are left out. In one line they take the place of 40 bought gates.

> **Nobody has built or measured this gate.** Everything here is drawn, calculated or simulated. It must not guard a person. Light curtains and door switches stay bought and approved. The bought gates stay the way back. [Use it at your own risk](../../DISCLAIMER.md).

![Panel with 28 gates, drawn from the files for the board maker](made/panel.png)

| | |
|---|---|
| Needed for one line | 74 boards: 34 senders, 34 receivers, 6 that look at a surface. Made as 3 panels with 84 |
| Price of what they replace | US$1,006 |
| Price of one board | US$5.10 from a board house, US$3.67 made here. A pair needs two |
| Saving in one line | US$578 with boards from a board house, US$698 made here |
| Share of the price that is a guess | 13 %. Another 30 % is the price of a similar thing |

N21, N22, freight, tax and the hours of people are not in it. The lines are in [savings.csv](savings.csv) and [parts.csv](parts.csv).

## Three versions

| | Sender S | Receiver R | Surface X |
|---|---|---|---|
| Takes the place of | EX-19B-PN, one half | EX-19B-PN, other half | EX-14A-PN |
| Output, 24 V PNP | none | on when the beam is broken (dark-ON), as bought | on when a surface is there (light-ON), as bought |
| Reaches | 320 mm with 5 times the light it needs | | white paper from 2 to 25 mm |

- **How it tells its own light from other light.** The lamp (940 nm) flashes for 5 µs every 120 µs. The program takes the light 10 µs before and after the flash off, wants to see the flash at the same place twice, and refuses light that has more than one top in a period.
- **Why a processor of US$1.19 and not a plain circuit.** A plain circuit needs a trimmer turned by hand on 40 gates and cannot tell sunlight, lamps and a neighbour apart. Here N22 sets the limits over the wire CAL in half a second.
- **A gate that was never set never switches on.** So a receiver without its table says "beam there". The test on N22 finds that, the line does not.
- Output: 50 mA, 0.6 V lost at 10 mA and 1.1 V at 50 mA. A short takes it off for 20 ms, then it tries again. A wrong polarity does no harm.
- It switches 0.42 ms after a change at the latest. The bought gate promises 0.5 ms.

## Can it do the work at each place?

A gate is 32 x 10 x 4.8 mm with its wires, the bought one 14.5 mm long. Each place was checked for this: [use.csv](use.csv).

| Place | Pieces | G1? | Why |
|---|---:|---|---|
| N02, beams over 288 mm | 32 pairs | yes | 6 times the light that switches it. The next pair, 230 mm beside it, adds 0.3 % of what counts |
| N13, gap eyes over 300 mm | 1 pair | yes | 5.7 times the light that switches it |
| S-Service-cassette, DatumEye | 1 pair | yes, if it is at most 320 mm | the design names no distance |
| N17, beam over 226 mm | 1 pair | **no** | 9.5 mm too long |
| N18, beam over 600 mm | 1 pair | **no** | only 1.4 times the light it needs |
| E-Drive, N01, N09, N10, S-Dry-exchange (2) | 6 X | yes | see dark surfaces below |
| C-Board-production (2), C-Offline-controls, N05 | 4 X | **no** | the body fits, but 2.5 mm are missing for the wires at its end |
| E-Storage, H-Mill-drill, N03 | 3 X | **no** | 5 to 16 mm too long |

So **34 of 36 pairs and 6 of 13 surface gates.** The other nine keep the bought one.

**The first line uses the pairs of the storage N02, 24 of the 32 because its docks wait, the pair of N13 and four gates that look at a surface: E-Drive, N01, N09 and N10.** All heads and a hood for the receivers of N02 are drawn: [holders](holders/holders.csv), made by `python src/gateholder.py` in `design/`. A head stands on the same screws as the one of the bought gate. The board lies in a pocket that is open towards the beam, on tape, and two cable ties hold it. The boards for the six other pieces are on the panels of N02 already. [first_sensors.csv](../../planning/first_sensors.csv) says which sensors the first line makes and which it buys.

These figures are for the weakest lamp in its data sheet, 3 mm beside the line. [A maker of light gates](https://bannerengineering.com/ca/en/company/expert-insights/what-is-excess-gain-how-to-use.html) advises 5 times for a slightly dirty place and 10 times for a dirty one.

**Dark surfaces:** X is set on a white card at 15 mm. At 15 mm it sees surfaces that send back 40 % of what white paper does, at 12 mm 31 %, at 10 mm 27 %. White, natural aluminium and bare boards should do. Black plastic, black anodised parts and polished metal at an angle may not. N22 can set a lower limit for one place. Nobody has measured the surfaces of the design.

## Other light

| | G1 | Bought one |
|---|---|---|
| Sun into the eye | 8,600 lx | 10,000 lx |
| Filament lamp into the eye | **1,375 lx, fails** | 3,000 lx |
| Filament lamp on the mains, 100 and 200 Hz | no wrong answer | not in its sheet |
| White LED lamp with a supply that swings at 1 to 59 kHz | from 403 lx on wrong at the worst frequency, **fails** our limit of 1,000 lx | not in its sheet |

Too much light makes the receiver say "beam broken". The machine stops, and nothing is hurt. Turn the receiver away from lamps, or put a hood over it.

## Fitting

| | |
|---|---|
| Size | 29.5 x 10 x 4.8 mm, with wires 32 mm |
| Fixing | the board has no holes. The bought gates sit in printed holders, and **these need a longer pocket** of 32 x 10 x 4.8 mm. For N02 it is drawn. A film insulates the lower side |
| Light | leaves and comes in at the top side, away from the wires. Sender and receiver stand face to face, one of them turned round |
| Wires | three spring terminals for stripped wire of 0.13 to 0.33 mm² (AWG 26 to 22): 24 V, 0 V, OUT |
| Water and dust | only the cap. Not sealed like the bought one |

## How it is made

1. Panel through N16, N08 and N09. N08 has to place size 0402, which is new for it. N21 places lamps, eyes and terminals of [big.csv](big.csv) before the oven, then loads and tests all at once: [tests.csv](tests.csv), made from [steps.csv](steps.csv), [loader.json](loader.json), [programs.csv](programs.csv), [the load card for panels](../panel_card.csv). Pads of the test field: [field.csv](field.csv).
2. Break the panel. Print the cap in black PETG (`python ../tools_light/shell.py` with the Python of FreeCAD) and press its two pins into the board.
3. Set it on N22, then stick on the film.

## Setting on N22

Places are in [nest.csv](nest.csv). **All three look or send upwards, +z.** The light passes at x -10.4 mm and less, and the lever comes from +x, so that nothing stands in it. Lamp, eye and card hang below the crosshead of the press, which brings them to the right height.

| Version | Opposite of it | What the control program does |
|---|---|---|
| R | the chosen sender, 100 mm above. A usual lamp gives 4,080 nW/mm² there | `raw` 7 dark and with light. Points: 0 with the first number, 40,800 with the second, 200,000 on the same straight line. `store`, `limit` on 370 and off 270, then `value` and output with light and without |
| X | the white card, 15.0 mm above | the same with 1,000 for the card, `limit` on 470 and off 400, then output with the card at 25 mm (on) and with nothing above it (off) |
| S | the chosen receiver, 100 mm above. It switches at half of the usual light | `store` any table: a sender without one stays dark on purpose. The receiver has to say dark before and light after it |

1,000 are 100 nW/mm². A gate that sees less than the weakest eye and the weakest lamp of their data sheets give is refused. In the simulation with the real programs S and X take 36 s and R 33 s, most of it for the ways. How the two gates above are chosen: trial S9 in [trials.csv](../../design/Modules/N22/trials.csv).

## What fails or is not known

From [verify/src/models/light_gate.rs](../../verify/src/models/light_gate.rs), which shares no code with the programs that made these files.

| Fails | What to do |
|---|---|
| `light_gate.full`: a filament lamp blinds it at half the light that the bought one bears | At N02 a printed hood keeps lamps under the ceiling out of the eye ([holders](holders/holders.csv)). Elsewhere turn it away from such lamps |
| `light_gate.supplies`: white lamps with a bad electronic supply hide a weak beam from 403 lx on | The same. How much light such lamps send at 940 nm is assumed |

**No data:** a measured piece of any kind, six kinds of parts without a figure for the oven, the tape of the terminal, lamp and eye, surge from drives on the same rail, water, the matt share of real surfaces.

**Biggest risks:** no arrester at the 24 V input, because 10 mm of width had no room for one. Dust on the open window of the cap.

## Files

| | |
|---|---|
| [circuit.py](circuit.py), [places.csv](places.csv), `tracks.json`, [made/](made) | circuit, tracks, Gerber X2, holes, paste, placing list, list of nets |
| [core/](core), [chip/](chip) | program: all logic with its tests, and the thin part for the chip. It has never run on a chip |
| [use.csv](use.csv), [bought.csv](bought.csv) | every place in the design with its need, and the sheet of the bought gate |
| [light_beam.rs](../../verify/src/physics/light_beam.rs) | the simulation with light, noise, lamps and the real program |

After a change: `python ../tools_light/make.py G1` (with `route` if a net or a place changed), `cargo test`.
