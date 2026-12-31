# Options

Made by `python tools/options.py`. Change [first_line.csv](../planning/first_line.csv) and not this file.

The first line is built without these machines, because its first product needs none of them. Each one is fully drawn. You can add it when you order the line, or later: its place in the frame, its drawings and its wiring stay as they are.

**Everything here is calculated. Nothing has been built.** Prices are for parts with freight and 20 % reserve, on top of US$146,435 for the first line.

| Option | What it adds | Without it | Adds, US$ |
|---|---|---|---:|
| [Dry pattern bench](../design/Machines/C-Dry-pattern-bench/README.md) `C-Dry-pattern-bench` | Pulls film from a reel and cuts a pattern through the top layer only, without wet chemistry. | Film comes cut from outside | 894 |
| [Receiver test adapter](../design/Machines/C-Receiver-adapter/README.md) `C-Receiver-adapter` | Plugs a test connector into a cassette, checks both ways round and pulls it out again under a set load. | A person plugs it | 720 |
| [Power module check](../design/Machines/E-Conversion/README.md) `E-Conversion` | Reads a power converter module and checks its core gap, polarity and insulation capacitance. | No machine test for a product with a converter | 860 |
| [Distribution panel check](../design/Machines/E-Distribution/README.md) `E-Distribution` | Measures plug seats on a distribution panel and tests 120 pairs of connections. | A person tests such a panel with a meter | 1,027 |
| [Battery module check](../design/Machines/E-Storage/README.md) `E-Storage` | Lifts a sealed battery module, reads it by light and checks isolation, output and telemetry. | No machine test for a product with a battery module | 848 |
| [Recovery bench](../design/Machines/L-Recovery-bench/README.md) `L-Recovery-bench` | Weighs returned parts, reads their record and sorts them into use again or scrap. | A person sorts them with a scale | 948 |

## What comes with each one

| Option | Mass, kg | Parts made here | Motors | Drive boards | Power at most, W | Wires | Hours to build and wire | Dock for a tray |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `C-Dry-pattern-bench` | 19 | 23 | 2 | 1 | 32 | 9 | 7.4 | no |
| `C-Receiver-adapter` | 11 | 16 | 3 | 1 | 63 | 5 | 5.8 | yes |
| `E-Conversion` | 19 | 18 | 1 | 1 | 30 | 6 | 7.8 | yes |
| `E-Distribution` | 24 | 33 | 3 | 1 | 72 | 8 | 9.1 | yes |
| `E-Storage` | 30 | 25 | 2 | 1 | 78 | 8 | 6.1 | yes |
| `L-Recovery-bench` | 38 | 19 | 3 | 2 | 81 | 9 | 6.9 | yes |

A drive board moves four motors, and neighbours share one. So an option often needs only the free places of a board that is there.

## How to add one

1. `python tools/options.py --add E-Storage` puts it into the plan of the line. `--drop` takes it out again.
2. `cargo run --release -- price` in `verify/` writes the new price, and `python tools/options.py` this page.
3. If the line runs already: build and wire the machine as in its folder, then add its name to `installed` in `site.json`. [START.md](../design/Control/START.md) says how each machine is started for the first time.

The other machines that are missing in the first line are no options: a cell does their job, or nothing uses them. [first_line.csv](../planning/first_line.csv) gives the reason for each.
