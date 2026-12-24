# Insulation test by hand

Every lead and every finished wiring gets this test, not a sample. The machines E-Harness and E-Distribution measure with 5 V. That finds a wire that touches another one. It does not find a sleeve that is damaged but does not touch yet.
A machine that tests with 250 V by itself is not built: it would need a closed cover with a lock and a discharge that is proven. A person with a bought tester needs neither.

## Decision

| | |
| --- | --- |
| Tester | insulation tester with 250 V d.c. by IEC 61557-2. Its current stays at a few mA |
| Which parts | every lead from N07, every wiring from E-Distribution. No board with parts on it: 250 V destroys lamps and inputs |
| Limit for a lead | at least 20 Mohm after 5 seconds. Our own limit. A good sleeve of this length reads "over range" |
| Limit for finished wiring of 24 V circuits | at least 0.5 Mohm. This is the value for SELV and PELV circuits in table 6A of IEC 60364-6. The electrician checks it against AS/NZS 3000 before it is used for fixed wiring |
| Who | a person who has been shown this step and has signed for it |

## Work step HV1, a lead

1. The mat is dry. Nobody else touches the work piece. The tester shows no fault on its own check and reads 0 with its tips together.
2. Wrap damp foil round the sleeve over the whole length. Leave 10 mm free at each terminal.
3. One clip on a terminal, the other on the foil. Hands off.
4. Press the button for 5 seconds. Write the value on the form.
5. Let go. Wait until the tester shows that the voltage is gone. Then take the clips off.
6. Below the limit: red tag, red box. Do not test it again until it passes.

## Work step HV2, finished wiring

1. The supply is unplugged. Every module, sensor and supply is unplugged from the wiring. They do not stand 250 V.
2. Join all wires of one circuit, plus and minus too. Test each circuit against earth and against every other circuit.
3. Steps 4 to 6 as above. Then plug everything in again, by the wire list.

Form: [insulation_form.csv](insulation_form.csv). One line for each part. A part without a line is not tested.
Trial T17 in [trials.csv](trials.csv) shows whether a person finds ten spoiled samples in this way. Until it has passed, the step is written but not proven.
