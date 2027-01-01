# SB8, sensor board for eight sensors

The first product of the line. It joins up to eight 24 V sensors with three wires to one input module DIO8 and shows each of them with a green lamp.
It was chosen because every machine rail of the next Assembler can use one, because it is one board with two kinds of small parts, one kind of lead, one printed part and one kind of screw, and because it carries only 24 V.

![Board from above](SB8.svg)

| File | What |
| --- | --- |
| `SB8.*.gbr`, `SB8.drill.drl` | Copper, solder mask, paste, outline and holes for the board house |
| [place.csv](place.csv) | Where N08 puts each part |
| [netlist.csv](netlist.csv) | The circuit |
| [parts.csv](parts.csv) | Everything that goes into one product, and who does it |
| [leads.csv](leads.csv) | Leads for N07 |
| [foot.csv](foot.csv) | Shape of the printed foot |

All files come from `python src/product.py`. The jobs of the machines stand in [line.csv](../../inputs/line.csv), their move lists in `Control/products.json`.

## Pads that belong to no circuit

Six pads beside the middle, and six more for a board that lies the other way round, lie in the picture of the paste camera of N16. It measures the height of the paste on them after each print. They are as large as the pads of a lamp, and they get no part.

## Test of each board

Both tests have to pass, in this order. Condition A3 of [Finished.md](../../FirstLine/Papers/Finished.md) means these two.

1. **C-Passive-scanner, without power.** Ten contacts stand on ten test pads, five on each side: S1, 24 V, 0 V, S4 and S8. Contact 1 on the left has to be joined with contact 1 on the right, 2 with 2 and so on, below 10 ohm. All 20 other pairs have to be apart. The program knows this map from the circuit (`Control/references.json`), nobody has to teach it. So a board with a short between its supply lines never gets power.
2. **A person, with 24 V and at most 100 mA.** This one proves every joint. Put 24 V on pin 1 and 0 V on pin 10 of J9. Put a plug with a wire bridge from pin 1 to pin 2 into J1, then into J2, up to J8.

| Look at | Right |
| --- | --- |
| Lamp D9 | lights as soon as there are 24 V |
| No plug in | no other lamp lights, the board takes 1 to 4 mA |
| Plug in J1 | only D1 lights as well, pin 2 of J9 has 23 to 25 V against pin 10, all pins of the other sensors less than 1 V |
| Plug in J2 to J8 | the same with its lamp and the next pin of J9 |
| All eight bridged | nine lamps, 15 to 30 mA |

The currents follow from the circuit: 24 V less 2 V of the lamp through 10 kOhm is 2.2 mA for each lamp. Write the number of the board and the result into the journal.

## Limits of the lead

Wire UL1007 AWG 20 (0.5 mm2) in terminal Molex 43030-0001. Values of the maker, sheet ATS-639004500:

| What | Limit |
| --- | --- |
| Stripped length | 2.54 to 2.92 mm |
| Crimp height over the strands | 0.91 to 0.99 mm |
| Height over the insulation | at most 2.30 mm |
| Pull | at least 57.9 N |
| Bell mouth | 0.05 to 0.40 mm |
| Strands in front of the crimp | 0.20 to 0.80 mm |
| Bent up or down, twisted, rolled | 3, 4 and 8 degrees |

The same sheet names the tools: punch 63444-1421 and anvil 63445-1436 for the strands, punch 63446-1902 and anvil 63445-1905 for the insulation.

## Not proven yet

- No board has been made. The board house has to accept the files.
- The places of the headers J1 to J9 have holes for the pins only: 1.02 mm, 3 mm apart. Hold the drawing of the header that you really buy against them before you order boards. The types on the list lie flat (right angle) and open towards the edge. They have a plastic peg: cut it off, or add its hole.
- The lamps have to lie in the tape with the cathode on the side of the round holes. Pin 1 is the plus side. Test one before the reel goes in.
- The strip of terminals has to have the pitch of the wheel in N07, 4 mm. The sheet that was at hand does not say it. Measure it on the first strip.
