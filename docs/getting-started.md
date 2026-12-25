# Getting started

Reading and computing can hurt nobody. For everything with tools: you take part [at your own risk](../DISCLAIMER.md).

## With no equipment, one hour

1. Read the [vision](../VISION.md).
2. Open one machine, for example [N11, the screwdriver](../design/Machines/N11/README.md), and its [drawings](../design/Machines/N11/drawings.pdf).
3. Try to imagine that you must build it. Stop at the first step that you cannot do.
4. Tell us about that step with the form *Report a design problem*.

That is a real contribution. Drawings are written by people who already know the answer.

Other small tasks: [check the roller instructions](https://github.com/rekursion-co/assembler/issues/1), or confirm one [finding](../planning/README.md#findings) marked *reported*.

## With a computer, half an hour

```sh
git clone https://github.com/rekursion-co/assembler.git
cd assembler
rustup toolchain install stable                   # Rust, from https://rustup.rs
python -m venv .venv && . .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
git config core.hooksPath .githooks
python tools/preflight.py
```

All lines should say `ok`. Now change something and watch it notice. In `design/Stages/adapters.csv`, set one `bend_mm` to 0.4 and run `cargo run --release -- models structure`. Undo it with `git checkout design/Stages/adapters.csv`.

## With a printer, one evening

Make the [wire guide roller](../roller/README.md) and measure how it fits a 4 mm pin. Two independent prints decide what we do next.

## With a workshop, a day or more

Choose a [trial](../planning/README.md#trials). Good first ones are T15 (glued joint), T16 (welded seam) and P08 (printed parts). They need little and answer real doubts. Read *Before you start* first, and do not work alone.

## Where to ask

Write a comment on the issue, or open a new one. There are no stupid questions here. If you cannot find something, the documentation is wrong.
