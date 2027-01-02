# For the licensed electrician: first line and four cells

Made by `python design/src/first_papers.py`. Do not edit. **Not checked by an electrician. Do not connect anything from this sheet alone.** The sheets in [design/Papers/Electrician](../../../Papers/Electrician/README.md) are for the whole line of 56 machines: do not use them for this build.

## Mains

| What | Value | Unit | Who confirms |
|---|---|---|---|
| Supply | 3 phases + N + earth |  | electrician |
| Voltage between phase and N / two phases | 230 / 400 | V AC | measure |
| Frequency | 50 | Hz | electrician |
| Breaker of the building that the plan assumes | 32 | A, 3 phases | electrician |
| Current on L1, line + cells | 15.3 + 14.4 = 29.6 | A, calculated | measure, CC-4 |
| Current on L2, line + cells | 10.7 + 17.4 = 28.1 | A, calculated | measure, CC-4 |
| Current on L3, line + cells | 13.9 + 16.2 = 30.1 | A, calculated | measure, CC-4 |
| Left on the fullest phase, L3 | 1.9 | A | electrician |
| Power that the three phases carry together | 20.2 | kVA, calculated | electrician |
| In the power cabinet: FB0 | breaker C32 3P+N |  | electrician |
| In the power cabinet: FC | breaker C25 3P+N |  | electrician |
| In the power cabinet: Q0 | main switch 63 A |  | electrician |
| In the power cabinet: Z1 | mains filter |  | electrician |
| Rated current of the mains filter | Schaffner FN3280H-36-33, 36 A |  | electrician |
| Feed to the cabinet of the cells | breaker C25 3P+N | stays live when the line stops | electrician |
| Leakage to earth in normal work, all circuits | 64 | mA, calculated | measure |
| Most leakage behind one residual device of 30 mA | 10, R2 of the line | mA, calculated. It may trip from 15 mA | measure |
| Breakers of our cabinets can switch off a short of | 6 | kA | electrician |
| Prospective fault current at the main switch | to be measured | kA, has to be lower than the line above | measure |
| Loop impedance at the main switch | to be measured | ohm | measure |
| Kind of earthing (in Australia usually MEN) and main earth bar | to be confirmed |  | electrician |
| Direction of the three phases | to be measured |  | measure |
| Residual device in the building before this feed | to be confirmed | must not trip before ours | electrician |

To fill in: [mains.csv](mains.csv). All currents are calculated for the state "with all cells" at the load that we expect.

**Not in these numbers:** the two shop extractors, compressor and tools of the workshop, the used mills, welder, hall lights, sockets, heating and cooling of the hall. They need circuits of their own. An insulated hall of 350 m2 needs about 20 kW of cooling, which takes about a third of that from the mains.

## Say yes or no to these

1. L3 carries 30.1 A of the 32 A that we assume. Is that enough for cables, filter and breaker in lasting use, or do you want a larger supply?
2. The main breaker in our power cabinet is a C32. It protects our filter, our contactors and wires of 6 mm2. With a fuse or breaker of 32 A in the building both can open at a short circuit. Do you agree with C32, or do you want another size or a larger feed?
3. The feed of the cells (breaker C25 3P+N) and the breaker of the building can both open at a short in the cells. Do you want a smaller one here?
4. Our breakers can switch off 6 kA. Nobody has calculated a short circuit. Is the measured fault current lower?
5. Each residual device carries several supplies with filters, the worst one 10 mA. Is that low enough?

## Colours: danger of mixing up

| Colour | In our lists (IEC 60204-1) | In Australian buildings it can be |
|---|---|---|
| Black | 230 V and 48 V in our cabinets | **the neutral** of fixed wiring |
| Light blue | neutral | neutral of a flexible cable. Easy to take for the dark blue phase |
| Blue | 24 V | **a phase** of fixed wiring |
| Brown | 230 V in field cables | the active wire of a flexible cable |
| Green-yellow | protective earth | protective earth |

This table comes from general knowledge. The electrician corrects it. Until then: measure each wire, never trust its colour.

## The rest

- 20 circuits in cabinets D1, D2 and power, 9 of them for motors, and 18 in the cabinet of the cells: [circuits.csv](circuits.csv).
- What stays live when the stop is pressed: way 1 of the power cabinet (electronics, safety controller, computers, controller of the oven), the whole feed of the cells, and in the motor cell the two temperature controllers and fuse F4. All get the label "live with the stop pressed".
- Warmth inside by calculation, at 30 °C in the hall: power 35.9 °C with new filter mats and 36.9 with full ones, limit 40 for Chint NL1, 40 A 2P type A 30 mA; D1 35.1 °C with new filter mats and 35.9 with full ones, limit 45 for our own step drive D4; D2 34.4 °C with new filter mats and 35.1 with full ones, limit 40 for Nanotec BC72-50; cells cabinet 35.8 °C with new filter mats and 36.9 with full ones, limit 40 for Chint NL1, 40 A 2P type A 30 mA. The program reads a thermometer in each of them, warns at 38 °C and lets nothing new begin from 39 °C on.
- The hall may have at most 28 °C in the mean of a day (the residual current breakers take 35 °C in the mean, and the air in their cabinet is warmer than the hall) and at most 32 °C in its hottest hour (above it the program lets the line stand still), calculated at full work with full filter mats in the cells cabinet and the cabinet of the mill cell, the closest to their limits; with new mats 29 and 33 °C.
- Cables of 24 and 48 V: [feeds.csv](../../../FirstLine/Electrical/feeds.csv). Earth: [earth.csv](../../../FirstLine/Electrical/earth.csv). Places in the cabinets: [layout.csv](../../../FirstLine/Electrical/layout.csv), every wire: [connections.csv](../../../FirstLine/Electrical/connections.csv), empty places: [empty.csv](../../../FirstLine/Electrical/empty.csv). Cells: [Electrical/Cells](../../../Electrical/Cells/README.md). Safety: [settings.md](../../../Electrical/Safety/settings.md).
- Tests to do and sign: [tests.csv](tests.csv).

**Rules to be confirmed by the electrician.** We think of the wiring rules AS/NZS 3000, testing AS/NZS 3017, electrical equipment of machines AS/NZS 4024.1204 or IEC 60204-1, switchgear assemblies AS/NZS 61439. We have not checked which edition or part applies, nor what your state asks for.
