# Build and load the programs of our own boards

For the first line: R1, D4, G1, T1, I1, F1, two C1 and the drive boards A15 and M36. **The programs are built by the compiler at every change, but nobody has ever loaded one into a chip.** The commands for loading below come from the texts of the tools and from [loader.py](../design/Modules/N21/src/loader.py), and nobody has tried them. The finished files (`.bin`) are not in the repository.

## What to buy

| Part | Pieces | Why |
|---|---:|---|
| ST STLINK-V3MINIE, adapter between USB and the pins SWDIO, SWCLK and NRST of the chip | 2, one is a spare | on the order list, group *workshop-buy* |
| Leads with spring tips or clips, pitch 2.54 mm | 1 set | the pads of the boards are round, 2.54 mm apart, without a plug. On the order list |
| Raspberry Pi Pico and a header with six spring tips, 2 x 3 | 1 each | only for the encoder boards: [E1](E1/README.md) has no processor, but its chip needs four numbers. On the order list with the glue of the motors |
| Bench supply of 0 to 30 V with a limit of the current that can be set | 1 | on the order list, group *workshop-buy*. D4 loads without its 48 V |
| Stick USB to RS485 | 1 | to give R1 its place and to talk with C1. On the order list, group *bench N22* |

## 1. Get the programs

**Short way.** Every run of *checks* on GitHub keeps them: open the newest green run of the version that you build, section *Artifacts*: `rail-board-programs`, `step-drive-programs`, `light-gate-programs`, `distance-sensor-programs`, `calibrator-programs`, `drive-board-programs`. Put the files into `bin/` of the folder of their board.

**Long way**, on the control computer or any other Linux, the same recipe as in [checks.yml](../.github/workflows/checks.yml). Rust comes from [rustup.rs](https://rustup.rs).

```sh
rustup toolchain install stable --profile minimal --component llvm-tools --target thumbv6m-none-eabi --target thumbv7em-none-eabihf
rustup default stable
tools=$(rustc --print sysroot)/lib/rustlib/x86_64-unknown-linux-gnu/bin

build() {                       # board, kind of chip, programs
  ( cd "electronics/$1/chip" && cargo build --release --locked --target "$2" && mkdir -p ../bin
    shift; t=$1; shift
    for p in "$@"; do "$tools/llvm-objcopy" -O binary "target/$t/release/$p" "../bin/$p.bin"; done )
}
build R1 thumbv6m-none-eabi     r1 r1test
build D4 thumbv7em-none-eabihf  d4 d4test
build G1 thumbv6m-none-eabi     g1_s g1_r g1_x g1test
build T1 thumbv6m-none-eabi     t1_30 t1_25 t1_60 t1_100 t1test
build C1 thumbv6m-none-eabi     c1 c1gauge c1test
build drive thumbv6m-none-eabi  a15 a15l a15g m20g m20f m36 drivetest   # then copy drive/bin to A15/bin and M36/bin
```

Write the version (`git log -1 --format=%h`) on the bag of each board that gets a program.

## 2. Join the adapter

Look at `made/legend_top.gbr` or the picture of the board: the pads stand in two rows at the left edge. The list is `field.csv` of each board, for R1 `made/field.csv`.

| Pad | R1, D4, C1 | Panels G1, T1, A15 and M36 |
|---|---|---|
| 3 to 6 | 0 V, join two of them | the same |
| 7, 8 | 24 V in, supply with a limit of 0.2 A, for D4 0.3 A | 24 V of all small boards, limit 0.6 A |
| 13 | 3.3 V of the board, to the pin T_VCC of the adapter. It only measures and gives nothing | not there: take 3.3 V from a supply of its own with the same 0 V |
| 14 | reset, to NRST | not there |
| 15 | data, to SWDIO | each small board has a pad of its own: `swdio_pad` in `programs.csv` of [G1](G1/programs.csv), [T1](T1/programs.csv), [A15](A15/programs.csv) and [M36](M36/programs.csv) |
| 16 | clock, to SWCLK | the same for all |

Order: 0 V first, then the adapter, then switch the supply on. Wrist strap on. Never the 48 V of D4 while the adapter is joined.

## 3. Load

OpenOCD 0.12 comes with Debian 13: `sudo apt install openocd`. The table says which chip and which programs. The test program goes first, see the section *Bring-up* or *Test* in the read-me of the board.

| Board | `TARGET` | Test | Then |
|---|---|---|---|
| R1 | `stm32g0x` | `r1test` | `r1` |
| D4 | `stm32g4x` | `d4test` | `d4` |
| G1 | `stm32g0x` | `g1test` | `g1_s` sender, `g1_r` receiver, `g1_x` for a surface, as [G1/programs.csv](G1/programs.csv) says |
| T1 | `stm32g0x` | `t1test` | `t1_30`, `t1_25`, `t1_60` or `t1_100`, as [T1/programs.csv](T1/programs.csv) says |
| A15 | `stm32g0x` | `drivetest` | `a15`, `a15l`, `a15g`, `m20g` or `m20f`, as [A15/programs.csv](A15/programs.csv) says |
| M36 | `stm32g0x` | `drivetest` | `m36`, the same for all: solder bridges say what it drives |
| C1 for N22 | `stm32g0x` | `c1test` | `c1` |
| C1 for the probe of the gauge cell | `stm32g0x` | `c1test` | `c1gauge` |

```sh
cd electronics/R1
openocd -f interface/stlink.cfg -f target/stm32g0x.cfg -c "program {bin/r1test.bin} 0x08000000 verify reset exit"
```

It has to say `Verified OK`. Then:

1. **Switch the supply off and on once after the first program.** A new chip remembers that it was empty and does not start the program before that.
2. Compare the values of the test program with `tests.csv` of the board, for T1 with its read-me. By hand that takes long. The voltages at pads 11 to 13 and the lamps are the least.
3. Load the second program the same way and switch off and on again.
4. R1: tell it its place, alone on the line: `python electronics/R1/setup.py /dev/ttyUSB0 N08 1`, words from [setup.csv](R1/setup.csv).
5. G1 and T1 are calibrated in [N22](../design/Modules/N22/README.md), C1 as its [read-me](C1/README.md) says.
6. A15 and M36 learn their motor once, when both are joined: [drive](drive/README.md).

If OpenOCD does not find the chip: 24 V on? 0 V joined? SWDIO and SWCLK changed over? Then hold NRST at 0 V, start the command and let go.

## How many of each

[order.csv](../design/FirstLine/order.csv), group *own boards*. With the adapter by hand one board takes a few minutes. N21, which does it alone, belongs to the second line.
