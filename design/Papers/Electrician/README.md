# For the licensed electrician

**For the whole line of 56 machines, the second line. The first line has its own papers in [FirstLine/Papers](../../FirstLine/Papers/README.md): use those for the first build.**

Prepared from the design data. **Not checked by an electrician. Do not connect anything from this sheet alone.**

- What it is: a line of 56 machines in one closed guard, about 205 motors in cabinets D1 and D2, 59 small terminal rails at the machines.
- Running load, calculated: motors 4.8 kW, electronics on 24 V 2.6 kW, heaters 0.9 kW. Extraction, vacuum, workshop machines and the building are extra.
- Order of the main path: main switch, main breaker C32 (the electrician decides), filter, then two ways. Way 1, stays on in a stop: residual current device, breakers, the 24 V supplies of the electronics. Way 2: two contactors in series (safety controller), residual current devices, breakers, then the 48 V supplies of the motors, the servo drives, the heater supply and the 24 V supplies of brakes and switched loads.
- The contactors switch 230 V only. The brakes and switched loads could draw up to 75 A of direct current at 24 V, far more than such contactors may switch.
- Every circuit of 230 V stands in [circuits.csv](circuits.csv) with phase, breaker and residual current device, every cable of 24 and 48 V in [feeds.csv](../../Electrical/feeds.csv) with the fuse where it starts, and the limits of the heaters in [heaters.csv](../../Electrical/heaters.csv).
- Way 1 also feeds: safety controller, computer with emergency supply, vacuum pumps, lights.

What is needed from you: (1) check the load, fuses, cable sizes and earthing in [circuits.csv](circuits.csv) and the cabinet drawings, (2) say what the building supply allows, (3) connect everything at 230 V, (4) carry out and sign [tests.csv](tests.csv), (5) issue the certificate your state asks for.

Drawings of the cabinets: [cabinets.pdf](../../Electrical/Cabinets/cabinets.pdf) with every wire, [layout.csv](../../Electrical/Cabinets/layout.csv), [connections.csv](../../Electrical/Cabinets/connections.csv), numbers of the fuses in [terminals.csv](../../Electrical/Cabinets/terminals.csv), [earth.csv](../../Electrical/Cabinets/earth.csv). Safety circuit: [circuit.pdf](../../Electrical/Safety/circuit.pdf), [settings.md](../../Electrical/Safety/settings.md).

Colours: black 230 V and 48 V, light blue neutral, green-yellow earth, blue 24 V, white-blue zero of 24 V (IEC 60204-1). In field cables of 230 V: brown, blue, green-yellow.

Wiring of each machine: `Machines/<name>/schematic.pdf`, `wires.csv`, `cores.csv` (every core with colour and both ends), `terminals.csv`. Cabinets and rails: [rails.csv](../../Electrical/rails.csv), [drives.csv](../../Electrical/drives.csv).
