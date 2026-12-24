# Step drive: acceptance test and second source

**No drive has been tested yet.** One drive of each maker is bought first (trials T1 and T4 of [trials.csv](trials.csv)). The other 50 are ordered when the first one has passed every line. Write the results into [step_drive_test.csv](step_drive_test.csv).

## The two drives

| | First source | Second source |
|---|---|---|
| Type | Xin Lichuan CL57E-4A | Rtelligent EST60X2 |
| Page | https://en.xlichuan.com/product-xq/202.html | https://www.rtelligentglobal.com/new-dual-axis-field-bus-type-closed-loop-stepper-drive-est60x2-product |
| Manual | https://ae-pic-a1.aliexpress-media.com/kf/S93022b27466c4dd4b17b5118aa8b00b7z.pdf | https://www.rtelligentglobal.com/uploads/Rtelligent-EST60X2-EtherCAT-Stepper-Drive-User-Manual-V2.02.pdf |
| Motors on one drive | 4 | 2: two drives take the place of one |
| Supply | 24 to 50 V | 20 to 80 V |
| Largest peak current | 5.6 A | 6 A |
| Inputs for each motor | 3, 12 to 24 V | 4, 24 V, switched to 0 V only |
| Brake | output 1, 100 mA at most | own terminal, 24 V |
| Price seen for four motors | 113 USD | 2 x 130 USD |

To change over, set `STEP_DRIVE` in `Control/ethercat.py` to `EST60X2`. The program then counts two motors on each drive and sends the other objects. Not done yet: the place in the cabinets and the wiring list for the second drive. Its size stands only in a picture of the manual, so measure the trial piece.

## Settings that the program sends to each motor

Motor n lies 0x800 x (n - 1) higher on both drives. The values are those of a 42 mm motor with brake, read from the program when this page was made.

| what | CL57E_4A | value | EST60X2 | value_there | remark |
|---|---|---|---|---|---|
| closed loop with encoder | 2301h:00 | 2 | 2011h:00 | 1 | the 20 mm motor has no encoder: 1 there, 0 there |
| pulses for one turn | 2302h:00 | 4000 | 2001h:00 | 4000 | four times the lines of the encoder |
| take the pulses from the line above | none |  | 2057h:00 | 1 | the second drive ignores them otherwise |
| peak current in mA | 2303h:00 | 2500 | 2000h:00 | 2500 | by motor, AMP in Control/ethercat.py |
| largest lag in pulses | 230Dh:00 | 2000 | 2022h:00 | 2000 | half a turn |
| input 1 has no limit function | 2510h:00 | 1 | 2007h:01 | 3 | home switch on both: it must show as bit 2 of 60FDh |
| input 2 has no use | 2511h:00 | 0 | 2007h:02 | 0 |  |
| input 3 has no use | 2512h:00 | 0 | 2007h:03 | 0 |  |
| input 4 has no use | 2513h:00 | 0 | 2007h:04 | 0 | from the factory the second drive stops on it |
| brake on | 2403h:00 | 1 | none |  | the second drive has a terminal for the brake |
| output 1 is the brake | 2520h:00 | 4 | none |  | code 4 stands only in the table of the PC program |

The manual of the second drive does not say how the process data of its second motor are numbered. Line 4 of the test settles that.

## The test

| no | step | how | passes_if |
|---|---|---|---|
| 1 | Papers | Compare type plate, manual and ESI file. Read 1018h:01 to :03 over the bus and write them down | All three belong to the same type and version |
| 2 | First power | Drive alone, no motor, supply set to 48 V and 1 A | No fault shown, bus state PRE-OP |
| 3 | Settings | Put read_back = true into site.json. Start Control/bench.py MACHINE CARD PORT with a machine whose motors all sit on one step drive. The program sends every object of the table and reads it back | It starts. A refused object, or one that reads back different, stops it and is named |
| 4 | Process data | All motors of the drive connected: 6040h and 607Ah out, 6041h, 6064h, 603Fh and 60FDh back | State OP for 10 min at 4 ms, 150,000 rounds, none lost, each motor answers in its own place |
| 5 | Direction and scale | 10 turns on each axis, mark on the shaft | 40,000 counts, mark back within 1 degree, same direction on every axis |
| 6 | Home switch | Press the lever switch on input 1 of each axis. Its common wire goes to 0 V | Bit 2 of 60FDh changes, of this axis only. No input stops the axis |
| 7 | Brake | Motor with brake holds 1.5 times the load of its axis. Switch the axis off, then take the 48 V away | Moves less than 0.1 mm both times |
| 8 | Load | Trial T1, then trial T4 with the 57 mm motor, from trials.csv | As in trials.csv |
| 9 | Lag | Current set to 500 mA, motor at 60 rpm, brake its shaft with a clamp, not by hand | Fault within half a turn, the other axes keep on running |
| 10 | Bus cut | Pull the network plug while all axes run at 300 rpm | All stop, brakes shut within 0.2 s, no move when the plug is back |
| 11 | Power cut | Take the 48 V away for 5 s while the program runs, ten times | State OP again each time, place kept within 0.5 mm, no move by itself |
| 12 | All together | All axes of the drive at the current of their motors for 2 h, 35 C around the drive | No fault, housing below 70 C |

A drive that fails one of the lines 1 to 7 goes back. If it fails line 8, try the next larger motor first. If the first source fails for good, the second one takes its place after it has passed the same lines.
