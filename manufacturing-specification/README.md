# Rekursion Manufacturing Specification

**Release candidate 0.1.0-rc.1** · December 2026

A common way for workshops to write down what they made, with what and how it was checked. It answers four questions for one job. Can this shop make, inspect and repair it? Which loss stops it first? Could it equip a second site and still fill its own orders? Can a change travel back, be checked by others and be undone?

Start with the [contract and glossary](docs/specification.md), the [schemas](schemas/) or the [workshop exercise](docs/exchange.md). The checker runs on your computer with Python 3.10 or newer and needs no packages.

```sh
python -I -B check.py examples/third-party
python -I -B check.py examples/wire --json
```

All records here are made-up exercises. In the wire example two sellers depend on the same mill, and losing it stops both. A record that passes the checker is readable. It does not prove that a part is good. Everything here is used [at your own risk](https://github.com/rekursion-co/assembler/blob/main/DISCLAIMER.md).

## Build the workshop kit

Run these commands in the folder `manufacturing-specification`. They need the folder [tooling](../tooling/) beside it, Python 3.10 or newer, ReportLab 5.0.0 and Markdown 3.10.2.

```sh
python -B release.py
python -B tests/recovery.py
```

Then open `out/kit/START.html`. The kit holds a two-page guide, the specification as PDF, a drawing, three STEP files, forms and all tests. `out/archive` has the same as a ZIP with its checksum. `out/site` has static web pages. An older `out` folder is moved aside.

The checker reads folders and never runs a file from them. It cannot certify a measurement. See [limits](docs/dependencies.md), [changes](docs/CHANGELOG.md) and the [licence](docs/LICENCES.md). For a failure or a better idea use the [return form](forms/return.md) or an issue. Keep every attempt, the failed ones too.

[How a release is made](RELEASE.md) · [What was checked](VERIFICATION.md)
