# The first start

From an empty computer to the first job. Nobody has done this on real hardware yet. If a step is wrong or missing, open an issue with the form *Report a problem*.

**Before you begin:** the safety circuit is wired, tested without power on the motors, and signed by an electrician. The program is not a safety device. See [SECURITY.md](../../SECURITY.md) and the open findings with severity *danger*. You do this [at your own risk](../../DISCLAIMER.md).

## 1. Try it without hardware

```sh
python -m pip install -r ../../requirements.txt
python run.py --test
python test_realpath.py
```

Both must end with `wrong 0`, and say that the machines stop in less than 0.5 s when a bus adapter is pulled.

## 2. The control computer

### From an empty computer, command by command

**None of this has been tried on a real machine.** The names of the packages, the drivers and the tools were looked up in December 2026, and every Python package exists ready made for Python 3.13. No computer of the line has been bought. If a command answers something else than the text says, stop and find out why.

| | Control computer PC1 | Vision computer PC2 | Computer of the cells |
|---|---|---|---|
| Name | `control` | `vision` | `cells` |
| Address in the network of the line, proposed | 10.0.0.10 | 10.0.0.11, stands in `vision` of `site.json` | 10.0.0.12 |
| Steps | all | 1, 2, 4 to 7, 10, 13 | all, with `factory@` in step 13 |

Do the steps as your own user with `sudo`. In the commands `enp1s0` stands for the port LAN2, `enp2s0` for LAN1 and `enx00` for the adapter at the USB: put in the names that step 3 shows. The examples further down call LAN2 `eth1`.

**1. System.** Install Debian 13 "trixie" for amd64 from the network image, without a desktop, with *SSH server* and *standard system utilities*. In the BIOS: start again by itself after a power cut, sleep states off, clock right.

**2. Packages and, on PC1 and the computer of the cells, the real-time kernel:**

```sh
sudo apt update
sudo apt install git python3-venv build-essential cmake usbutils linux-cpupower can-utils
sudo apt install linux-image-rt-amd64 linux-headers-rt-amd64     # not on the vision computer
sudo reboot
uname -v                                                        # must say PREEMPT_RT
```

**3. Which port is which.** Plug one lead in at a time and look which name says `state UP`. Write the names on the housing.

```sh
ip -br link
```

**4. Network.** Put this into `/etc/network/interfaces`, with your names. The two ports of the drives get no address. Then `sudo systemctl restart networking`.

```text
auto enx00
iface enx00 inet static
    address 10.0.0.10/24

auto enp1s0
iface enp1s0 inet manual
    up ip link set dev enp1s0 up
    up sysctl -q -w net.ipv6.conf.enp1s0.disable_ipv6=1

auto enp2s0
iface enp2s0 inet manual
    up ip link set dev enp2s0 up
    up sysctl -q -w net.ipv6.conf.enp2s0.disable_ipv6=1
```

The computer needs the internet only for steps 1, 2 and 5 to 9. Give it none afterwards.

**5. User and files.** The user `factory` runs the program. The groups give it the serial lines and the cameras.

```sh
sudo adduser --disabled-password --gecos '' factory
sudo usermod -aG dialout,video factory
sudo install -d -o factory -g factory /opt/assembler
sudo -u factory git clone https://github.com/rekursion-co/assembler.git /opt/assembler
sudo -u factory git -C /opt/assembler checkout <the version that was agreed>
```

**6. Python with its own packages.** Debian does not let `pip` change the Python of the system. So the program gets a folder of its own, and `factory.service` uses it.

```sh
sudo -u factory python3 -m venv --copies /opt/assembler/venv
sudo -u factory /opt/assembler/venv/bin/python3 -m pip install -r /opt/assembler/requirements.txt pysoem==1.1.12 pyserial==3.5
```

**7. Right to use the network card**, only for the Python of this folder. Do it again after step 6 was done again.

```sh
for p in python python3; do sudo setcap cap_net_raw,cap_net_admin,cap_sys_nice=ep /opt/assembler/venv/bin/$p; done
```

**8. Serial lines.** `lsusb` must show the converter as `1a86:55d9`. If `ls /dev/ttyCH9344USB* /dev/ttyUSB*` shows nothing, the kernel has no driver for its chip CH348. Then build the one of its maker. Build it again after each new kernel.

```sh
git clone https://github.com/WCHSoftGroup/ch9344ser_linux && cd ch9344ser_linux/driver
make && sudo make install
sudo cp /opt/assembler/design/Control/99-assembler.rules /etc/udev/rules.d/
sudo udevadm control --reload && sudo udevadm trigger
ls -l /dev/assembler/                                           # line1 to line8
```

Then join a stick USB to RS485 with line 1 and send a word both ways, to see that line 1 is the pair of screws that you think.

**9. Tool that writes the numbers of the drives** (section 4). `pysoem` does not bring it.

```sh
git clone --branch v1.4.0 https://github.com/OpenEtherCATsociety/SOEM && cd SOEM
cmake -S . -B build && cmake --build build
sudo cp build/test/linux/eepromtool/eepromtool /usr/local/bin/
```

If a warning stops the build, take the word `-Werror` out of its `CMakeLists.txt`.

**10. Work as the user of the program.** All commands below start like this. `python` is then the one of step 6.

```sh
sudo -iu factory
source /opt/assembler/venv/bin/activate
cd /opt/assembler/design/Control
python run.py --test                                            # must end with: wrong 0
python run.py --templates                                       # writes site.json and cameras.csv
```

**11. Fill in `site.json`**: `ethercat_card` LAN2, `ethercat_back` LAN1, `lines` as `ls /dev/assembler` shows them. On the computer of the cells: for each cell its own network card, its lines and `can0`. CAN needs `sudo ip link set can0 up type can bitrate 1000000` after each start.

**12. First answer of the hardware, motors without 48 V:** `python run.py --drives` lists the drives that should be there. Sections 3 and 4 give modules and drives their numbers. Then measure the computer for an hour, see below.

**13. Start by itself.** Only after section 7, when the signatures are there:

```sh
cd /opt/assembler/design/Control
sudo cp factory.service /etc/systemd/system/                    # control computer
sudo cp vision.service /etc/systemd/system/                     # vision computer
sudo cp factory@.service /etc/systemd/system/                   # computer of the cells
sudo systemctl daemon-reload
sudo systemctl enable --now factory                             # or vision, or factory@Motors factory@Mill factory@Lathe factory@Gauge
journalctl -u factory -f                                        # what the program says
```

**14. The first motion** is section 5: one machine on the bench with `bench.py`, not on the line, with the stop button in reach and nothing under a hanging axis.

### What has to be true

| What | How |
|---|---|
| Operating system | Linux with a real-time kernel (PREEMPT_RT), step 2. Both network ports of the computer PC1 belong to the drives: LAN2 goes to the first one, LAN1 comes back from the last one. Everything else hangs on the network port N1 at its USB. `ip link` shows what Linux calls the ports: write LAN2 to `ethercat_card` and LAN1 to `ethercat_back` in `site.json` |
| Packages | `pysoem==1.1.12`, `pyserial==3.5` and the ones from `requirements.txt`, in the environment of step 6 |
| Right to use the network card | Step 7 for commands by hand. The service has the right by itself |
| Settings | `python run.py --templates`, then fill in `site.json` and `cameras.csv` |
| Which machines are there | `installed` in `site.json`. It starts with the 32 machines of the first line. 18 others wait for the second line, and 6 are [options](../../docs/options.md), see [first_line.csv](../../planning/first_line.csv). Add a name when its machine stands in the line |
| Code for the page | `site.json` holds a random `page_code`. The page asks for it before it takes an order. *Stop* works without it. If you empty it, the page answers only on this computer |
| Start by itself | Step 13. Another folder or user: change it in the three service files |

A program that starts by itself does not move anything. Every machine waits for *Reset* and *Start* from a person.

### How evenly the computer has to run

The program talks to all drives every 4 ms. This is what a longer gap does. The first three lines are calculated by `test_realpath.py`, with two machines at work on one line:

| Gap | What happens |
|---|---|
| Up to 8 ms | Nothing. The moves stay on time |
| 8 to 100 ms | No machine stops. All moves stand still for the gap and go on from there, so the job takes that much longer. A motor in a fast move gets a jolt. Whether a step motor keeps its steps then, only a real drive can show |
| More than 100 ms | Every drive lets go by its own watchdog and the brakes shut. **All machines of the line stop**, say "nothing came to the drives for ... ms", and need *Reset* |
| The program itself hangs for more than 0.3 s | All axes are braked, and every machine that was at work stops |
| The safety input has not answered for 0.3 s | Counts as an emergency stop for all machines |

The 100 ms are how the chips of this bus are delivered, not a value from the manual of the drives. Confirm them on the first drive: pull the cable of the computer while its motor holds an axis that cannot fall, and measure when it lets go.

**This computer does nothing else.** On an ordinary desk computer with Windows a test had a gap of 151 ms once in about eight minutes. So before you measure:

| What | How |
|---|---|
| No other work | No desktop, browser, office program or remote session on it. The page is for another computer or a tablet |
| No updates while it works | `sudo systemctl disable --now apt-daily.timer apt-daily-upgrade.timer unattended-upgrades` (these are the names of Debian and Ubuntu). Update by hand when the line stands, then measure again |
| No virus scan, no search index, no backup while it works | Let them run in a fixed hour in which nobody works. If you leave the scanner out, this computer gets no way into the internet |
| The program goes first | `factory.service` gives it a fixed priority (`CPUSchedulingPolicy=rr`). Start it that way and not from a terminal. The kernel has to be the real-time one: `uname -v` shows `PREEMPT_RT` |
| Full speed | Switch the sleep states and the energy saving of the processor off in the BIOS, and set `cpupower frequency-set -g performance` |

**Then measure it for an hour. Without that the program does not start.**

```sh
sudo systemctl stop factory
sudo systemd-run --pty --working-directory=/opt/assembler/design/Control -p User=factory -p AmbientCapabilities="CAP_NET_RAW CAP_NET_ADMIN CAP_SYS_NICE" -p LimitRTPRIO=80 -p CPUSchedulingPolicy=rr -p CPUSchedulingPriority=40 /opt/assembler/venv/bin/python3 -B run.py --pace
```

- For a cell put its name in between: `run.py Motors --pace`. Each computer is measured for itself.
- All drives, modules, cameras and the page run as at work, and a big file is copied all the time. No motor gets power, and no job starts.
- **The limit is 50 ms.** Two such gaps one after the other are as long for the drives as the 100 ms after which they let go. It should stay below 8 ms.
- The result stands in `pace.json`. After a change of the computer, its kernel or its Python the program asks for a new measurement.
- When a gap of 50 ms or more comes at work, what runs goes on, but the next start asks for a new measurement. The program writes down each new longest gap above 20 ms with its time (`journalctl -u factory`). Look what else the computer did then: `journalctl --since`.

### Two ways to the drives

The cable goes from the computer over all drives and back to its second port. The number of each network lead stands on both its ends and in [leads.csv](../FirstLine/Electrical/leads.csv) of the first line. All of this is simulated, nobody has pulled a real cable yet.

| What happens | What stands still | What the page says |
|---|---|---|
| One lead is open, whichever, or a port of the computer dies | Nothing. The data reach the drives from both sides, in the same round | Number and both ends of the open lead, in yellow above all machines |
| One drive loses its supply, or its network part dies | The machines of this drive | Its name |
| A breaker of the motors opens | The machines on it. No other one: [dark.csv](../FirstLine/Electrical/dark.csv) has a line for each breaker and each drive | The drives that do not answer |
| Two leads are open | All machines with a drive between the two | Both leads |
| The computer stands still for more than 100 ms | All machines | The gap |

A drive that only falls out of operation stops its own machine. The bought drives take the supply of their network from the 48 V, so they go dark with it. Our own drive D4 has 24 V that stay on.

**After the first break the line has only one way left.** What runs is finished: the product in work, and each job that has begun. A new product or a single job waits until the lead is in again, or until a person presses *Go on without the second way*. That holds for 12 hours and for this one place. If another lead opens, the page asks again. A lead that loses its contact again and again for a moment is named too, that stops nothing.

Drives that were cut off come back by themselves when the lead is in again. A drive that was without supply comes back when all machines are stopped.

**Test it with a person before the first job, and again when the drives on the line have changed:**

```sh
python ring.py            # about ten minutes, the motors stay off
python ring.py --test     # the same in the simulation, with planted faults
```

The program asks you to pull the last lead, the first one and any three between drives, to open a breaker, and to pull two leads at once. You type the number that stands on the lead, and the program compares it with the place that it has found. It passes when each place is named within 10 s, all other drives never miss the data for 100 ms, and all are back after the repair. The result stands in `ring.json`. Until then `run.py` says that nobody has tested the second way.

## 3. Give every module its address

All modules come with address 1 and 9600 baud. Connect one module alone, then:

```sh
python modbus.py --number /dev/ttyUSB0 N04 1        # rail and slot as in address.csv
python modbus.py --number /dev/ttyUSB0 safety 1     # the module of the safety input
```

Write rail and slot on the module. The load cell and temperature modules (LC3, TC1) need `python registers.py` instead.

Our own boards R1 have no address when they come. Connect one alone and tell it for which rail and place it stands. The board A4 in the power cabinet reads the thermometers of the three cabinets and of the room:

```sh
python ../../electronics/R1/setup.py /dev/ttyUSB0 N04 1
python ../../electronics/R1/setup.py /dev/ttyUSB0 "power cabinet" 1
```

## 4. Give every drive its place

Each drive carries a number in its memory. `python run.py --drives` lists the drives in the order of the cable, with place, name, number, kind and machines. The tool of step 9 in section 2 writes the number:

```sh
eepromtool eth1 1 -walias 1       # place on the cable, then the number from the list
eepromtool eth1 24 -walias 26     # the first line has no D1-24 and no D1-25, so its 24th drive is D1-26 with number 26
```

The number is the place on the full line of the study, `../Electrical/drives.csv`. The first line has 44 drives of 56, so numbers are left out. When a machine is added later, no other drive changes its number.

Switch the drives off and on again afterwards. `run.py` refuses to start when a drive is missing, too many or in the wrong place, and names it. It also refuses when our own drive D4 stands where the list has a bought one, or the other way round. The program cannot tell one bought drive from another: their numbers are not known yet.

`installed` in `site.json` names the machines that stand there, `empty_rails` the mounting rails that wait although their machine works (at first N02-D), and `empty_places` the modules that nobody has bought because no program reads them (at first three load cell modules, [empty_modules.csv](../FirstLine/Electrical/empty_modules.csv)). `python run.py --templates` fills in all three for the first line. Change them when you add a machine. A machine with an axis that can fall stays *not ready* when its drive is a D4 (finding F140).

## 5. One machine on the bench

```sh
python bench.py N04 eth1 /dev/ttyUSB0
```

The program asks for voltages, for the emergency stop and for a few measurements. Take your time, the drives wait. It writes `bench_N04.json`. The machine may only run on the line if this file says `passed`.

- **A motor turns the wrong way:** add the name of its drive to `turned` in `site.json` and start again.
- **A drive does not take an order:** the text names the object. Compare it with the manual that came with your drive. The set-up is in `ethercat.py`, function `setup`.

- **A machine with a heater** (N09, H-Polymer): the test warms each heater by 8 °C, alone and with full power. Both of its sensors have to follow, no other heater may get warm, and nothing may go on once it is off. Teach the thermocouple module first with `python registers.py TC1 /dev/ttyUSB0 1`. It asks for ice water, and for water of 40 °C and of 80 °C next to a good thermometer.

**Confirm on the very first step drive**, because its manual leaves it open: 4,000 pulses give one turn, the home switch on input 1 is seen, and the brake opens and shuts with the motor.

- **A machine with a row in `../inputs/watches.csv`:** the program treats a level between its limits like a switch that is on, and compares it with the taught picture at each standstill. The limits are calculated or assumed. Read each level once with the part and once without it, and put the limit in the middle. Set an eye EX-14A to 12 mm. An air switch is set once with the gate open as in `../Papers/Fumes.md`: pull the hose off, and the job has to stop.

## 6. Teach the cameras and the places

No camera looks exactly where the drawing says, and no tool stands exactly there. Do this for each machine after its bench test, with good light and the guard closed.

| What | How |
|---|---|
| Which camera is which | `python camera.py --find` on the vision computer. Write the names it shows into `cameras.csv`. They belong to the socket of the hub, so do not swap plugs afterwards |
| Focus | Screw the lens until the target is sharp at the distance in `../Parts/lenses.csv`. Lock it with the ring or a drop of varnish |
| Width of the picture | Lay a printed grid of dots where the target lies: `python vision.py --grid N08 "fiducial camera" picture.png 2.0`. Refused if the camera is tilted too far or the lens is wrong |
| Right place of a tool | Let the job run to the step and press *Stop*. *Hand mode*, *One step back* until the tool is above the place, then move it by 0.1 mm until it is right. *The tool stands right here: keep this place*. Every later job goes there. More than 2 mm: set the part straight instead |
| Offset of a camera (N08, N11, N14) | *Teach the camera with the test piece*, three times. The machine finds out which way round the camera is, works on the test piece without any correction and then looks where the piece lies. The three runs must agree. N08 needs a chip 0.1 mm thick with a round mark of 1 mm in its middle, N11 a coupon without a thread and a sticker that takes the print of the driver, N14 a good panel that you push against the stops of its seat when the page asks for it |
| Marks that are only checked, and surfaces | Ten good parts that somebody has measured: `python teach.py C-Board-production Camera "board mark"`. It asks for one part after the other and refuses parts that differ too much. Pictures taken before: add `--pictures FOLDER` |
| Paste camera of N16 | A clean board SB8 without paste and a shim of 0.10 mm, measured with a micrometer: `python teach.py N16 "SPI camera" paste --shim 0.10`. It finds the six pads beside the middle of the board, stores the stripes of the bare board as zero and measures with the shim how high one stripe is |
| Contacts of C-Passive-scanner | Nothing. The map of the joined contacts follows from the circuit of the board: `references.json`, written by `python src/product.py` |

`python eyes.py` lists which checks are still to be taught.

A place that is taught again deletes the offset of the camera on that machine, because the two belong together. N16 needs no offset: it sees the mark of the board and the window of the stencil in one picture. Set its turntable so that home is the middle of the way of its actuator.

`python run.py --check` lists what is still missing.

## 7. The line

**The line is locked until people have signed.** `python release.py` shows which of the 25 signatures are missing, and `python release.py --write` makes the form `release.csv` for them. There are two steps:

1. The hazard list, the settings of the safety controller, the tests of the electrician but E10, the guard (V6) and the instruction of the people (V8). Then `python run.py --validation` runs, only for the person who does the safety tests.
2. E10 and the other tests of V1 to V11. Then `python run.py` runs.

**Each cell is locked in the same way.** `python release.py Mill` shows what is missing for the mill cell: its hazards, the settings of the safety controller of the cells, the tests E1 to E9 at this cell, its own safety tests and the closed guard (V3 and V6). First `python run.py Mill --validation` and the bench test `python cellbench.py Mill` run, then `python run.py Mill`. The computer of the cells keeps a form of its own.

**No cell runs while a door or a panel of the guard is open or somebody is inside.** The motor cell has an open front, and the reach of a hand was checked at all four cells only with the guard closed. Whoever puts a machine into the line stops the cells before and locks their main switch.

A change of the hazard list or of the settings makes their signatures invalid, because the form keeps the checksum of what was signed.

```sh
python release.py                # which signatures are missing
python run.py --validation       # only for the safety tests, after step 1
python run.py --check            # what is still missing, machine by machine
python run.py N04                # one machine on the finished line
python run.py                    # all that are ready
```

The page is at `http://<control computer>:8080`. It offers *nominal* and the way home after it for each machine, and four machines also have a list for a real piece of work: *SB8* in N08, N11 and H-Polymer, *rail* in N13. The other lists in the design are faults that the computer plays through. A real machine refuses them. Put a fresh work piece where the job begins before each job. The way home does not undo the job, so the finished piece stays where the job left it. The bench test asks you for the piece too.

**One product through the whole line:** the first product is the sensor board SB8, see `../Product/SB8/README.md`. *New product* at the top of the page starts its list of jobs (`../inputs/line.csv`, 17 steps). The program starts each machine when the step before is finished and good. Between two machines the page says what to carry, and waits for *Done*. After a bad verdict, a dropped job or a new start of the program the step stops with *Do it again* or *A person has finished it*. Machines still need *Reset* and *Start* once. `python test_line.py` plays it through without hardware.

**The board goes by hand to N16, N08 and N09.** It lies on a carrier with a handle, and you carry it. The loader N18 was drawn for this, but it does not reach the three machines (finding F226), so the first line is built without it. Each of the three machines comes to the aisle, stands still and asks for the carrier. Set it down, take your hand out, then press the button. When the machine is finished it comes back to the same place and asks you to take the carrier out. N16 and N09 stand 600 and 1,070 mm above the floor, for N08 you kneel. How much room there is stands in `../data/aisle.csv`.

**The first hot run of the oven:** no board, a person beside it, a fire blanket at hand. Then one bare board with a thermocouple on it. Compare the curve with the data sheet of your paste and change `../inputs/recipes.csv`. The curve in the file is the usual window for SAC305 paste and has been tried in the simulation only.

## 8. The four cells beside the line, the axis cell, its tray lift and the long mill

The motor, mill, lathe and gauge cell, the axis cell, its tray lift and the long mill run with the same program, from a list of work. It has only run on simulated hardware: `python run.py Gauge` says what is still missing before a cell can get power from it, and starts the cell when nothing is missing. One program runs one cell, because each cell has its own contactors. Only the axis cell and its lift run together, `python run.py Axis,Lift`, because they hand each other the trays.

```sh
python simcell.py Gauge          # the page of the cell with simulated hardware, ten times faster than real
python simcell.py Mill --once    # the same without the page, prints what happens
python test_cells.py             # jobs, stops, a power cut at any time, and 1,123 planted faults. 45 minutes for all cells on a busy computer, or name some: test_cells.py Mill LongMill
python cellbus.py --test         # every wire of the lists through made-up modules
python simwire.py --test         # a short job of each cell with the real frames of drives, CAN line and modules, and faults of all of them
python simwire.py --live         # the lathe cell in real time, started as on real hardware
python simwire.py --live Axis    # the axis cell and its lift in one program, in real time: four minutes
python simcell.py Axis Lift      # both with simulated hardware and their pages
python holes.py --test           # what finds the holes in the pictures of the axis cell
python simaxis.py --minutes      # how long each kind of tray takes, after a change of the axis cell
python care.py --test            # the questions that come every day, week or month
python air.py --test             # dead fans, full mats and broken thermometers in the cabinets
python disc.py                   # how often a person changes cutters at the mill cell, and which cutters the line needs
python pull.py --check           # how hard each wire is pulled while a stator is wound
python torque.py --check         # what voltage a good motor gives at its test, and how far the reading may be wrong
python pace.py --test            # what measures whether the computer keeps time
python bridge.py --check         # what the bridge of the long mill does when one of its two motors fails
python cellbench.py --test       # the bench test below on simulated cells: sound ones pass, planted faults are found
```

**The list of work** is written before the program of the cell starts, and again when the work of one line is done:

```sh
python run.py Mill --list        # the work of one line. Also Motors, Lathe, Gauge, Axis and LongMill
```

It looks at every job first, as the cell does later. With the real programs of the mill cell that took 18 minutes on a busy computer, at the other cells about a minute. When one job cannot run it says why and writes nothing. With `--some` it writes the others too. It also writes nothing while the program of the cell runs, or while jobs still stand on the old list. The tray lift needs no list, because the axis cell orders its trips.

| On the page | What it does |
|---|---|
| *Go*, *Pause the list* | The next job starts by itself, or not |
| *Done here* | You have done what the page asked for. Needed again after each visit |
| *Go on*, *Drop this job* | After a stop. A dropped job is scrap: the page says what to take out, then the axes go home over ways that were played before |
| *A new coil is in* | Only the motor cell. Asks again how thick the sheet is before the next one is cut |
| *It is good*, *Scrap*, *Make it again* | For a piece that the program cannot judge, for example after a power cut in its last second |
| *Yes*, *No* | Under a question that comes at fixed intervals, see below |

**When the page asks you to open a hatch:** press *Open* at the cell, wait until the lock may open, press it again, hold it and pull. At the gauge cell one bar holds all four hatches: push it 30 mm back. Afterwards shut everything, slide the bar home, press the blue button at the cell and *Done here* on the page.

**The tray lift** (`python run.py Lift`) stands beside the axis cell and runs on the computer of that cabinet, not on the one of the four cells. It has three jobs: one tray up and a finished one down, a tray up, a finished tray down. A way takes about three minutes. The page says when to open the door and what to do there. While the lift stands at the axis cell the page says *waiting for its neighbour*: the axis cell opens its shutter, and that takes the power of the lift away. When the shutter is shut the power comes back, and the lift goes on by itself. After any other stop it waits for a person, also when that stop came while the shutter was open. If the shutter stays open for more than three minutes, or the tray is not where it should be afterwards, the page says so.

**The axis cell** puts one axis on one tray together. Its list has a job for each tray that it can do in a line: 137 trays of 77 kinds, 27.6 hours for the cell and 31.5 hours for a person, calculated with `simaxis.py`. With each job it orders the trip of the lift by itself: a new tray comes, and the finished one from the other place goes out. What it does with a tray, step by step:

- *Look.* The camera finds every hole before a driver goes there. A hole that is not there, is not round or lies more than 0.6 mm beside its place stops the job. Most trays for rails carry the rails of two or three axes, each in its own lane: when two of them lie in each other's lane, the camera sees it before a screw is turned.
- *Screws.* The bit looks for the head, turns slowly at first, then faster, and stops at the torque that a ring measures behind the bit. The current of its motor is a second look: when both do not agree the job stops. For the housing round a coupling and for the coupling itself the bit takes up a key, a long one and a short one, that stand on the tray. A key that is not there stops the job. A screw that is crossed, stripped, missing or stands too high is written down, and a person puts it right. After three bad ones in a row the cell stops.
- *Push on.* Carriages, bearings and plates go on with a force that the motor feels. Too much or none at all stops the job.
- *Run-in.* The motor of the axis is plugged into the tray. The cell looks for the home mark of the axis, runs it to and fro twenty times, reads its friction, and measures its play and the bow of its rail with the probe. **Look at the first axis of each kind yourself:** the page says how far its home mark stands from the place at which the probe has met the carriage. *It is good* makes that the rule for all others of this kind. A home mark more than 3 mm beside its drawing is refused.

**What a person sets on a tray before it goes into the lift.** The page says it once more when the lift asks for the tray:

- *Three rails.* Which rail lies in which lane. All begin at the same stop, and lane 3 is the one beside the brackets. A lane may stay empty.
- *A drive with a long screw.* The loose rest goes under the end of the screw, as many millimetres from the bearing block as the page says. Measure it with a ruler. Closer, the nut pushes it along or gets stuck on it when the axis runs in. The cell only sees that the axis is too stiff. No sensor sees a rest that was forgotten: the end of the screw then hangs down.
- *A bought unit.* Its home switch sits so that the carriage still has 2.5 mm to its end when the switch comes (assumption, look at the first one).
- *Bits, sockets and keys.* The two sockets, one for each size of lock nut, and the two keys stand in the nests of the trays that need them. Put them back there. The cell stops when one is missing.

What a person has to do is written with each tray in `../Axis/data/trays.csv` and `axes_on_trays.csv`: which parts lie on it, and what the cell leaves over. After a stop while a screw turns, a rail is measured or an axis runs in, that axis is a case for a person: the rest of the tray goes on.

If the power goes away while the hook holds a tray, the table does not look for its home mark until the hook is back, because it would pull at the tray. When the lift says that the safety controller holds it, look at the shutter first: *Reset* and *Start* at the axis cell shut it.

**The cutters of the mill cell** stand in a disc with 16 places, and the work of one line needs 31 kinds. The pallets are sorted into ten fillings of the disc. In one line somebody comes 80 times to the disc: 19 times for another filling, and otherwise for a worn cutter or another size of reamer or boring head. The list stands in [changes.csv](../Mill/data/changes.csv), all of it calculated.

**Pieces with several sides.** One line needs 428 pallets, and most pieces come back two to seven times, each time with another side up. [sheet.csv](../Mill/data/sheet.csv) has one line for each place of each pallet. [clamps.csv](../Mill/data/clamps.csv) has one line for each bar: where its stop face stands, its screws, and which clamps press on which place. A bar without clamps says so in the column `note`: screw it on all the same, because the row behind it leans on it. The plan of today has none.

- Write the number of the column `piece` on a blank the first time that you hold it, on a face that is not cut next. Two pieces of the same part have two numbers, because one may be further than the other.
- `up` is the side that looks to the spindle, `blank` its size as you see it from above and its height. `next` is the pallet on which this piece comes back, at least two jobs later. Empty: it is finished here.
- Up to 421 pieces lie beside the cell at the same time, begun and not finished. Sort them by `next`, not by part.
- `takes_off` over 0: this side takes off the metal that the first clamping needed below the part. Then the blank is so much higher than the part, and that is right.

**The probe looks for each blank first** (finding F216). Place 16 of the disc holds an infrared probe with a ball of 3 mm. At the start of each pallet it touches every blank from above, at both ends and once across, at least from above and at one end. The spindle stands still for that. The milling program then goes along with the blank.

- Push each blank against its bar and to its mark. The probe takes what is left: 0.9 mm along and across, 0.4 mm in height, 0.7 mm in length. More than that and the page says what is wrong: *lies 1.3 mm too far right*, *stands 8.0 mm higher than the list says*. Then open the pallet hatch, put the blank right and press *Go on*.
- Before the first blank the probe touches the tool setter. The setter has measured it just before, and both have to agree within 0.3 mm. So a silent probe, a loose stylus, or a chip on its ball stops the cell while nothing turns.
- The probe may sit 0.6 mm longer or shorter in its holder than its table says. Set it once, with the setter.
- A long blank is touched at its left end only: the X axis does not come to the other one. Then nobody sees whether it is too long.
- **What it does not see:** a blank that stands askew by less than its limits, because it is touched once across. And one that was turned round by half a turn, if both ends look the same: look at the mark on the blank.
- The program refuses every pallet without the probe. If the bought one disappoints, a round pin in a holder could take its place, and the drives would notice the touch by their own following error. That is an idea for a trial, the program cannot do it yet.

**Changing cutters.**

- Before a pallet the page says which cutter goes into which place, which one comes out, and which one has to be a new one. Press *Open*, open the chip hatch, turn the disc by hand and change only what the page names. Read the number on each holder twice.
- The program counts how long each cutter has worked: 20 hours in aluminium or 3 hours in steel are its whole life. These two numbers are assumptions, `wear_h_soft` and `wear_h_steel` in `../Mill/inputs/process.csv`. Correct them when you know your cutters.
- Then it measures each new cutter, before the table goes under the spindle. Stay until that is done. A cutter that sits more than 1 mm too long or 1.5 mm too short stops the mill, and the page names it.
- It measures again before each use. When the length is another one than the last time, the page asks whether it is the right cutter. When a new cutter is exactly as long as the old one, it asks whether it is really new.
- A holder leaves its clip while the disc turns with it. When the disc or the axis hangs just then, the mill stops with the holder at most 0.65 mm beside its clip (simulated), and the page names this clip. Look at both of its arms before the next tool goes in.
- **What nothing can see:** two new cutters of the same length in each other's place, at their first use.
- **The water of the spindle** is watched by one flow switch. The pump stands during each change of the cutter, and the switch has to fall and come back each time, so one that sticks stops the mill at the next change. One gap stays: the switch sticks, and the water fails within the same cutter. There is no thermometer in the spindle, and by our estimate its winding goes from 97 to 130 °C in 6 to 8 minutes in the hardest cut.
- A pallet with a blank higher than 95 mm, or higher than 72 mm in the front row, goes onto the top shelf. The list of work puts it first in its job, and the program refuses another order.

**The long mill** (`python run.py LongMill`) runs on the computer of the axis cabinet. One job is one load of the bed, for one metal, with the blanks at the places of `../LongMill/data/bed_clamps.csv`. The bridge goes to the back, you load the front half at door 1, then it goes to the front and you load the back half at door 2 or through the hatch in the back wall.

- **Between aluminium and steel you have to clean the bed.** The page first sends you to both halves with the right vacuum cleaner, and to the four chip trays and the bin. Then it asks once more, with the lids shut, and only *Done* after that counts. Switches show which trays and which bin are in: with one of the wrong metal nothing starts, and when somebody pulls one out while the mill works it stops. What lay on the bed last stands in the records, also after a dropped job, a power cut or a new start. When the records are lost, the mill asks for the cleaning. **No switch sees chips on the bed.** That is why a person looks twice.
- **The two motors of the bridge** have to stay within 0.2 mm of each other. When one screw jams the mill stops 2 ms later (calculated by `bridge.py`). A motor without current that does not say so, or a coupling that slips, does not show there: the rails keep the bridge square to 0.03 mm, and one motor pulls both sides. The drive looks for its motor each time it gets power, and a coupling that has slipped by 1 mm or more shows when the mill looks for its home marks.
- **Its cutters** stand in the same kind of disc as those of the mill cell, and what is written there counts here too. You reach the disc through the hatch in the back wall while the bridge stands at the back. Each new cutter is measured at its first use, before it comes over a blank.
- **The probe finds the blanks first**, as in the mill cell. It touches one or both ends in front and behind, the right long side and the top, and nothing cuts before each blank has been found.
- **Holes in the ends of bars** are drilled by angle heads. They hang in the rack at the front of the bed, eight forks for the eight heads that are needed most. The page asks before each such load whether each head hangs in its fork, and which one has to be exchanged. **No sensor sees which head hangs where**, only whether the spindle holds one. Look at the letters on it. A head has a drill at each end, and one of the two turns backwards: the program knows that.
- **Second strips** lie under low blanks and under all bars whose ends are drilled. The page says when to put them on and when to take them off. The probe notices when they are missing, because the blank lies too low.
- **A bar that is longer than the bed comes twice.** The second time you turn it end for end, and the probe finds its new end. Holes in different halves are as far apart as the bar is long: when it was sawn 0.3 mm too long, that shows in the middle.
- **Each load of the plan has gone through this program on the computer** with its real milling programs, from the probe to the last hole in the end of a bar (`python bedways.py FOLDER`): 213 loads, 1,460 blanks, 767 pieces. That run reads every move and asks whether the machine would allow it. Nine of these loads and four jobs of the mill cell were also played with every drive and sensor, all simulated. When the plan or a program changes, run it again: `python bedways.py --check` says which loads are missing.
- What it does not do: tall bases and blanks that need a vice. They go to a used mill ([finding F155](../../planning/findings.csv)), and `../LongMill/data/leaves.csv` names them.

**The air comes from the motor cell.** Neither mill has a pump. When the pressure is too low they wait three minutes, then they stop and say so. The laser starts no cut below 7 bar.

**When the whole computer goes out in the middle of a move,** nobody knows where that axis stands. The page then does not take a *Yes*. Press *Drop this job*, take the pieces out, switch on hand mode of the unit that the page names, bring the axis to its home mark with the buttons, press *It stands on its home mark*, bring the other axes home and end hand mode. After a power cut at the drives alone the program still sees where they stop, and the job goes on.

**A job is refused** when its moves have not gone through the collision check. The list on the page says how many, and why. After a change of the tables of a cell: `python build_cells.py`.

**Turned parts:** the page asks for the bar and its length, and says when to turn it round. Before the last cut of a fit it asks for a size. Measure with the micrometer, type the number into the field and press *Done here*. The last cut takes the rest off. A size that cannot be right is not taken.

**The wire of the motor cell:** a powder brake holds the wire back while the needle pulls it, a leaf spring with a small pulley keeps it tight when the needle turns back, and a load cell under the arm measures the pull. No two such brakes are alike, and each gets weaker with the years. So the program looks at the load cell while the wire runs and tells the brake more or less, up to 30 % and 0.6 N. It stops when more is needed, when the wire is torn, or when the pull is wrong for 4 s. The stator on the table is then scrap. Thread the wire so: the eye over the spool, the eye in the cheek, between the felts, three turns in the grooves of the wheel, over the pulley at the leaf, under the second pulley, through the eye beside it, through the eye in front of the head, over its pulley, needle. Eyes and needle rub, so the tooth gets about half as much again as the load cell shows. `pull.py` counts with that. The bench test takes the zero of the load cell first, with nothing on it, and then a weight of 1 kg. The powder of a new brake lies on one side: while the bench test asks how hard it pulls, turn its wheel twenty times by hand, wait 10 s, and do that ten times. Keep oil and water away from it.

**The test of the motor cell:** a person turns the shaft by hand first, puts the plate of this size on the two pins of the nest, the motor into it, the plug into the test lead and the two clips on two screws. The cell looks for a leak between winding and stack. Then the load turns the motor at two speeds, and the program compares the voltage of its windings with `cells/torque.csv`: 12 % more or less is allowed. The drive of the motor under test stays plugged and off, because its diodes tie the lowest wire to zero. After a stop the load goes back and makes the whole turn again. M36 and M20 come from the bench, each as a job of its own. **The voltages in the table are calculated.** Measure the first three motors of each kind with a lever and weights, take the mean of their voltages, type it into `../Motors/inputs/torque_seen.csv` and run `python torque.py` and `python build_cells.py`. The voltages stand in the file of the cell that ends in `.results`, in the lines `Leak test volts, fast less slow`. The force button behind the load only shows how hard a motor turns. Once a month the page asks for a push on its arm.

**The sheet of the motor cell:** when a coil is threaded the page asks for its thickness, 0.32 to 0.38 mm for a sheet of 0.35. Measure with a micrometer at three places, type the middle value and write it on the coil. The program takes as many sheets as make the height of the stack, and the press looks for the stack there. 0.01 mm too much or too little is enough to stop the press at a high stack. If you change the coil and the page did not ask for it, press *A new coil is in*.

**The first piece of the gauge cell:** ball and cutter never stand exactly where the drawing has them. Do this after the bench test, and again after every work on the probe or on the cutter:

1. Give the job *master rings*, then *first piece*: a plate of aluminium of the size that the page names. Write an R on its right long side, near the end that looks to you.
2. The cell stops before the first cut and says that nobody has measured a first piece. Press *Go on*.
3. When it is done, note what the page says: length, and ball beside its place. Measure the length of the plate and four chamfers. Measure with a dial gauge on the tool plate how much higher than the ball the ring round the cone stands while nothing presses on it. Drawn are 3 mm, and the stop of its slide has to let it stand 0.1 to 0.5 mm higher: 0.3 is right.
4. `python cellbench.py Gauge first` asks for these eight numbers and writes them down.
5. Cut a second plate. All chamfers have to be 0.2 to 0.4 mm wide. The program now aims at 0.28 and not at the drawn 0.30, because the ring under the cone wears, and that only ever makes a chamfer wider.

From then on the cutter follows the edges that the ball has found. A part that lies more than 0.6 mm or 0.3 degrees beside its place stops the job, and so does a ball that no longer stands where the first piece has found it. *Ways along edges that nobody has touched* in the results means that these chamfers went by the drawing: look at them.

**What the gauge cell measures itself with:** the master plate with its three bores (the job calls them master rings) and a slot, and a ground bar. The program has to know what these two are really like. Do this once, and again when a paper is new:

1. Lay the plate and an outside micrometer side by side for an hour. Measure how thick the plate is on both sides of its slot and in the slot. The difference is the master for depths, drawn 13 mm.
2. `python cellbench.py Gauge masters` asks for these three numbers, for the sizes of the three bores in the certificate of the plate, and for the papers of the micrometer and of the bar. Without them every bore, depth and face is *measure by hand*.
3. Give the job *ground bar*. The arm goes along it twice in two directions, and what the ball finds is how far the arm runs from straight. Do it again every month. After five weeks the program no longer counts on it.

**The air in the cabinets:** a thermometer hangs in each cabinet, where the warm air goes out, and one in the room. `air.csv` holds the numbers, `air.py` compares them. No part of the safety circuit listens to it.

- *Warning:* the cabinet is too much warmer than the room, or close to its limit. The work goes on. A person cleans the mats, looks whether each fan blows, and presses *The mats are clean*.
- *Stop:* at 39 °C in the cabinets of the line and in the cells cabinet, at 44 °C in those of the motor cell, the mill, the lathe and the long mill. The step on the way comes to its end, no new one begins. *Go on* works when the air is one degree below the warning, not before.
- *A broken wire or a stuck thermometer* is a warning. After a day nothing new begins, or a person looks at the fans each day and presses *I looked*.
- The mats need cleaning every 30 days at the latest. The page asks for it, and for new mats every third time.
- If the page warns again right after new mats while all fans blow, hang the thermometers of the room and of that cabinet side by side for an hour. If they agree, the cabinet makes more heat than we calculated: raise its `rise_K` in `air.csv` by half a degree at a time, but not its stop.
- `python run.py Gauge` has to run whenever another cell works: it reads the cells cabinet and the temperature of the hall for all of them.

Try it once with new mats, after two hours of work: cover the grille of one fan of each cabinet with a card. The page has to warn within an hour. A quiet week after each cleaning tells the program how warm the cabinet gets with clean mats, so a dead fan shows also when the line makes less heat than we calculated.

**Every day, at the gauge cell:** the job *master rings* before the first part. Only the difference to the rings and to the slot counts, and for a depth the slot must have been measured within a day. What the probe shows drifts, so the list also puts this job before every part with a bore of the inspection plan. How to lay, wipe and keep this plate, and when it goes back to the laboratory, says [its own page](../Gauge/masterplate/README.md).

**Real parts in the gauge cell** need their own lists of moves. They are too many for the repository. Once on the control computer, and again after every change of the cell:

1. `python design/Gauge/src/jobs.py --lists` writes them into `design/Gauge/lists`.
2. `python design/Control/partlists.py` looks at all of them, says how many jobs may run and why the others may not. Then start the program anew. Tried on one computer: all 876 jobs of the plan may run then.

A list only runs if `design/Gauge/data/proved.csv` knows its sum and the tables of the cell are still those of the proof. The page says how the part has to lie and which jaws have to be on the arm: a few small parts need the narrow ones, and no sensor sees which ones are on.

**Sizes of the inspection plan:** the ball goes along a line, and beside the middle of a round bore that line is shorter: 0.013 mm at a bore of 16 mm and 0.3 mm. So the program takes from the touched sides how far beside it was, and adds that. It counts with a bore that sits within 0.02 mm (one sigma) where the sides of its part say. That is an assumption. A bore, a depth or a flat face passes, or is scrap, only when it is farther from its limit than the cell can be wrong. For all others the list says *measure by hand* and what the cell has found. A face under a rail is touched at both sides of the part, because the list does not say which of them carries the rail: it passes when both are flat, and is scrap when neither is. The bar is touched every 24 to 31 mm. A slide that waves in shorter steps than about 100 mm shows only in part, so measure the first ten faces by hand as well.

**With trial P24, once the cell stands:** measure one bore of a real part three times with its own list, once as always, and twice 0.2 mm beside its place. The tray cannot do that, because the jaws put every part into the middle: stick a strip of 0.4 mm to one jaw, then to the other. The three results have to agree within 0.0015 mm. If they do not, the program counts wrongly how far beside the middle the ball went, and no bore may pass until that is found.

**What no sensor shows all the time, the cells ask for at fixed intervals.** The table is `cells/care.csv`. From three quarters of the time on the question stands on the page. When the time is over, or after a *No*, the job on the way is finished and no new one begins. The answers are kept with their dates in the list of the cell.

| Cell | How often | What |
|---|---|---|
| Motors | 30 days, and before the first motor | The hand puts the force block under the press and under the pin, by itself, in about ten minutes. Its springs are as strong as those of the cell: when one of both has lost a third of its force, the switch does not come at the right place |
| Motors | every day | Is there glue all round both caps of the last motor? *Yes* or *No* |
| Motors | once a year, and after every change of springs | `python cellbench.py Motors give`: a force gauge says the true numbers, about 2,600 N under the press and 510 N under the joining head |
| Mill, LongMill | every week | Did the oil in the glass of the mist unit go down, and is there enough? *Yes* or *No* |
| Mill | every two weeks | Charge the probe of place 16 in the disc, about a month before it is empty. *Yes* when its light says that it is full |
| Lathe | 30 days | Push the float in the coolant tank down for two seconds. The program sees it by itself |
| Axis | 30 days, and before the first tray | `python cellbench.py Axis rings`: the levers with their weights, at both drivers. A ring that shows too little gives every screw too much |
| Axis | every week | Look at both bits and at the socket. Wipe the glass of the camera without moving it |
| Axis | 90 days | Are the pins under both places clean, and do they all spring back? |
| Lift | once a year | Does a rod of 3 mm still go between the bronze nut and the steel nut? *Yes* or *No* |

**Before the first power,** what `run.py` names:

1. EtherCAT drives: each cell has a line of its own, from the network port of the computer that carries its number: 1 motor cell, 2 mill, 3 lathe, 4 gauge cell. The tray lift has the first port of the computer in the cabinet of the axis cell, the axis cell the second one, the long mill the third one. `ip link` shows what Linux calls these ports, pull a cable to see which is which, and write the names into `site.json`, for the axis cell also the camera. Nothing else may hang on them: the network of the house comes over the small USB adapter N4. Then give each drive its number in the order of `../<Cell>/electrical/devices.csv`, as in the line. A D4 with four motors has one number.
2. ODrive (spindle and suction of both mills, work and wheel spindle of the lathe): a USB cable and the program of the maker. Node number from `cells/can.csv`, 1 Mbit/s, heartbeat 100 ms, encoder estimates 4 ms, currents 20 ms, `input_vel_scale` 100, watchdog 0.25 s, data of motor, encoder and brake resistor. Set `<axis>.config.I_bus_soft_max` to `supply_A` of the same list: this is what the supply of 48 V has left for the motor. In the lathe the work and the wheel motor share one supply of 1,000 W with the axes. Without the watchdog a motor runs on when the cable breaks, and the program cannot see whether it is set: pull the CAN plug once at low speed and look.
3. Temperature controllers TC1 of the motor cell: at their keys the address of `channels.csv`, 38.4 kbit/s, no parity, one stop bit, sensor K, one digit behind the point. Their 230 V stays on when somebody presses stop. They know nothing faster, so all other modules on that line run at 38.4 kbit/s too: `python modbus.py --number` sets that by itself.
4. Press and joining place of the motor cell: their step motors cannot tell a force. Springs under load give it, and a switch says that they have given way. The bench test measures how far the press goes on until the switch comes. The program subtracts that way and never looks further than 0.4 mm and 1 % of the stack beside the height that it expects.
5. Input board of the gauge probe: the card C1 with the program c1gauge. `../../electronics/C1/gauge/README.md` says how to set it up. It is simulated, nobody has built it. The glass scales of the gauge cell and of the lathe hang on a counter (ENC2, see `../<Cell>/electrical/devices.csv`) whose registers are not published: ask the maker before you order it. If you have it already, find them with `python registers.py`. Without them the gauge cell does not start.
6. The bench test of the cell. It asks one question after the other, and writes what it finds into `bench_<Cell>.json`:

```sh
python cellbench.py Lathe               # everything: 110 to 170 questions, so plan a day for each cell. The tray lift asks about 20, the axis cell about 280
python cellbench.py Lathe axes force    # only these parts again, for example after a repair
```

You need a multimeter, a calliper, a thermometer, force gauges for the forces in `cells/signals.csv` (a quarter of the value is enough, but all of it for the two springs of the motor cell), a torque gauge for 1 Nm, a small voltage source, a battery of 1.5 V, a weight of 100 g, a resistor of 470 kohm, and blocks to lay under the press. The cell has to be empty: no parts, no tools, no bar.

The axis cell needs three things more, and nobody has made them yet: a lever for the bits with weights for about 1 and 2.5 Nm and a rest for it, with a roll for the upright driver; a small lever for 0.2 Nm at the shaft of a motor; and a felt pen of the size of a bit with a white card. The card has a step, `python design/Axis/src/lists.py --stl FOLDER` writes it for the printer.

**When you reach into the cell.** Many questions need a hand inside: bring an axis to its mark, measure how far it went, lay a gauge under the press. An open hatch takes the power of every motor at once, and that is right. Then:

1. *The axis that you measured.* An axis with a brake stays where it is: a spring shuts the brake as soon as the current is gone. The program tries each brake with the cell shut before it lets you reach in for the first time. An axis without a brake can be pushed by hand. Do that only when the program asks for it. Nothing that hangs may be held by you alone: if one sinks, stop the test, its brake is not right.
2. *What a gauge shows* while a motor presses you read through the window, never with the hatch open.
3. *Shut every hatch* with hands and tools outside, let go of the stop button and press the blue button at the cell. The program does not go on before that: it orders no motor, no valve and no heater while the power is away.
4. *You do not have to bring the axes home again.* The program switches the same motors on and takes the place that it remembers, because a drive forgets its count without power. In the parts after `axes` the axis then goes slowly over its home switch, up to 3 mm, or 14 degrees where it turns. A switch goes off a little later than it comes on, that is right. If the switch does not come where it came before, somebody has pushed the axis or its brake slips: the program says which axis it is, and asks for its home mark again.

| Part | What you do |
|---|---|
| `modules`, `supplies` | Press the blue button, measure each supply, look whether the fan of the cabinet runs |
| `safety` | Press the stop button, then open one hatch after the other. After each one the power has to stay away until the blue button is pressed. Only the shutter switch of the tray lift gives it back by itself. Then type your name. This is the test of the program and does not replace the one that a safety specialist signs |
| `axes` | Bring each axis to its home mark by hand and say how far it stands from there. The program moves it 2 mm, then 20 mm, and asks where it stands. It only goes where the drawing has nothing in the way with all other axes at home |
| `small`, `inputs`, `readings`, `outputs`, `spindles` | Look, measure, hold a target in front of a sensor, answer |
| `heaters` | Nothing. Stay there |
| `force`, `give` | Put the gauge where the page of the program says and read it |
| `odrives` | Pull the CAN plug of each while it turns slowly |
| `scales` | Nothing. The gauge cell turns its wrist through all its places: keep your hands out |
| `rings` | Only the axis cell. Hang the weights on the lever at each bit. The motor lifts them off their rest, and the program compares the ring and the current of the motor with what you have typed |
| `camera` | Only the axis cell. Put pen and card in. The driver makes eight dots at two heights, then the camera looks at them, and the program knows where it stands. It may stand up to about 1 mm and half a degree beside its place, and the program says when it is more |
| `trays` | Only the axis cell. A finished axis in its tray at each place: which way it turns, its home switch, the torque of its motor |
| `board`, `laser` | Push the ball of the probe by 0.5 mm, never by more than 0.9: its star breaks. Type who of the maker of the laser has confirmed its inputs |

The first four parts have to be right before the others start. The beam of the laser is never switched on: that belongs to the first cut, with the instructions of its maker.

**After the bench test, and before the first job:** measure for an hour whether the computer of the cell keeps time, `python run.py Lathe --pace`. [Section 2](#how-evenly-the-computer-has-to-run) says how. The limit is 50 ms, and the cell does not start without it.

**Then stop the cell while its axes look for their home switches** (finding F222). In the simulation such a stop once left an axis up to 2 mm beside its mark. The bench test looks at the switches in its own way, so do this with the program that runs the cell, at the first cell that is built:

1. Bring all axes home. Set a dial gauge against one of them so that you can read it through the window, and turn it to 0.
2. Switch the mains of the cabinet off and on, press the blue button and press *Go*. The first job has to stand on the list for that, see [section 8](#8-the-four-cells-beside-the-line-the-axis-cell-its-tray-lift-and-the-long-mill). The page says *homing*, and one axis after the other goes a few millimetres or degrees to and fro.
3. Stop the cell while the axis with the gauge moves: the first time with the stop button, the second time open the hatch, the third time use the mains switch. Bring the cell back and press *Go on*.
4. As soon as the page no longer says *homing*, press the stop button again and read the gauge. It has to show 0, at most 0.05 mm beside.

Do that at each axis with a home switch, and write what the gauge showed into the finding. With more than 0.05 mm the cell gets no job.

**Milling programs** are not in the repository (finding F04). Name their folder in `site.json`, as `nc` of this cell, before you write its list.

## After a stop

| What you see | What you do |
|---|---|
| *The power was cut in the middle of this job* | Look at the part and the machine. *Go on*, or *Drop this job* |
| *Does it stand at 120.5 mm?* | Measure. *Yes*, or put the axis on its home mark and press *It stands on its home mark* |
| The machine is jammed | *Drop this job*, *Hand mode*, *Reset*, *Start*. Then *One step back* until everything is home, or move one axis by 0.1, 1 or 10 mm. *End hand mode* |
| *cabinet power was too warm* | Do what it says: clean the mats, look at the fans, cool the room. When all fans stand, look at their fuse first: way 9 of F6 in the power cabinet. Then *Go on* |
| The machine holds a piece | Put a hand or a support under it. *Hand mode*, *Let go of the piece* |

## Change the filament of the printer

The spool of H-Polymer stands in a cartridge on the shelf behind the aisle, a little above knee height. Change it only when it is empty or when another plastic is needed.

1. End the job and let the nozzle cool below 170 °C. Then stop the line, open the door of the aisle and hang your own padlock in the door switch.
2. If the spool is not empty, turn the thumb screw of the extruder loose and pull the filament back until it is out of the extruder.
3. Take the cartridge by its handle and pull it straight out, 25 cm. It weighs about 2 kg. Hold it with both hands. In a line with the board loader N18 there are only 45 cm between the shelf and its tunnel.
4. On the bench put a new spool and a dry bag of drying agent in and close the lid with its four screws. Lead the filament out at the back, cut it at a slant and let 5 cm stand out.
5. Push the cartridge in with its narrow side first, handle towards you, until it clicks.
6. Close the door, start the line and let the extruder feed slowly until plastic comes out of the nozzle. The new filament pushes the old rest out.

Nobody has tried this yet. Trial P36 does it twenty times on a bench.

## Backup

Some files belong to this line alone, and nobody can make them again: the settings `site.json` and `cameras.csv`, the signatures in `release.csv`, the bench tests `bench_*.json`, the measurement `pace.json`, `ring.json`, `registers.json`, and the folders `learned/` and `records/`.

- **Copy them after every bench test, after every signature and once a day:** `python run.py --backup FOLDER`. Each copy gets a folder with its date and time. FOLDER is on a stick or on another computer, not on this one.
- **Bring them back,** for example on a new computer or after a wrong change:

```sh
git -C /opt/assembler log -1     # the same version as on the day of the copy: write it on the box of the disk
sudo systemctl stop factory
cd /opt/assembler/design/Control
python3 -B run.py --restore FOLDER/2027-05-14_180000
python3 -B run.py --check
python3 -B release.py            # has to show the signatures. Says it that a list has changed, the version is another one
```

- What stands there now is copied first, into `FOLDER/before_restore`. Files that are younger than the copy stay, and the program names them.
- On another computer look at the names in `site.json` first: it may call its network ports differently. Then `python ring.py`, and start each machine alone before a real job.
- On another computer measure once more for an hour with `--pace`: the old measurement counts only for the computer that made it.
- Try it once before the line works: copy, bring back into a second checkout, compare. `python test_backup.py` does the same with files that it makes up.
