# Contributing

Thank you for looking. You can help without tools, without GitHub knowledge and without asking first.

**You take part [at your own risk](DISCLAIMER.md).** You are a volunteer, you choose what you do, and nobody here has tested or approved it.

## Pick something

| Label on the board | You need |
|---|---|
| `good first issue` | An hour and curiosity |
| `type: finding` | Knowledge of the field named in `area:` |
| `type: trial` | A bench, the named parts and a way to measure |
| `type: machine` | Interest in one machine from drawing to test. You look after it |
| `type: self-build` | Patience. These are big questions |

Write a comment on the issue so that nobody does it twice. If you hear nothing for a week, go ahead.

## Three kinds of contribution

**A question or a doubt.** Open an issue with *Report a design problem*. Say where you looked and what you expected. A doubt with a number is worth more than a finished drawing.

**A test.** Follow the trial, record everything and open *Report a test or blocker*. Then add a folder in [attempts/](attempts/README.md). Failed tests are kept with the same care as good ones.

**A change.** Follow the steps below.

## How a change works

```mermaid
flowchart LR
  I[Issue] --> B[Branch] --> C[Change the source] --> R[Regenerate] --> P[Preflight] --> V[Review] --> M[Merge]
  P -- something got worse --> C
  M --> E[Bench trial] --> A[Attempt report] --> I
```

1. **Branch** from `main`: `n07-crimp-height` or `f30-heater-cutout`.
2. **Change the source**, never a generated file. [design/README.md](design/README.md) shows which is which.
3. **Regenerate** what depends on it.
4. **Run the preflight.** It also runs by itself before each push:

   ```sh
   git config core.hooksPath .githooks     # once
   python tools/preflight.py
   ```

5. **Open a pull request.** Say what changed, why, and how somebody else can check it. If a line in `evals/baseline.csv` changed, explain it.
6. **Review.** One person from the field reviews. Safety, high voltage and lifting need a second person who did not write the change.
7. **Merge.** A merge says that the files agree with each other. It never says that something works. Only an attempt report can do that.

## What the preflight checks

| Check | Why |
|---|---|
| Files: size, type, keys, personal data, broken tables | What is pushed cannot be taken back |
| Links, planning tables, evidence levels | Others must be able to follow you |
| Code format and syntax, `rustfmt` and `clippy` for Rust | Reviews about content and not about commas |
| [Engineering models](verify/README.md) | Motion, structure, heat, electrics, safety, tolerances, making, process, physics |
| [Design checks](evals/README.md) | Collisions, joints, screws, travel, control plan. Partly in Rust, see [how a check moves](verify/README.md#how-a-check-moves-to-rust) |
| Planted faults | A check that never fails proves nothing |
| Generated files are fresh | Source and result must belong together |

A failing model does not always stop you. Known faults are listed in [evals/baseline.csv](evals/baseline.csv), and your push fails only if something gets **worse**. If you fixed one, run `cargo run --release -- run --accept`.

Some computers, often those of a company, do not start a program that was just built. Do not try to go round that rule. The preflight then marks these steps `LATER`, runs all checks that need no Rust, and still stops your push if one of them fails. GitHub runs the rest for your pull request, and the job `tables` there has a fresh `verify/results.csv` to download. Such a pull request may only be merged when all checks on GitHub are green.

## Rules that protect people

- Read *Before you start* in the trial. If something is missing there, stop and tell us.
- Do not run milling programs from this repository. [Finding F04](planning/findings.csv) explains why.
- Do not connect anything to mains voltage unless you are licensed for it where you live.
- Test one part on a bench with a guard and a stop button. Never test alone.
- Say *simulated* when it is simulated. Mark made-up numbers as made up.

## Rules that protect you

- Only share what you are allowed to share. No supplier drawings, no customer data.
- Leave out names, addresses and employers. An alias is fine.
- Your contribution gets the [licence](LICENSING.md) of the folder it goes into. Sign each commit with `git commit -s`.

## Style

- Plain English with Australian spelling. Short sentences. Many readers have another first language.
- Millimetres, kilograms, newtons, minutes. Totals are in US dollars without tax. In the price list write what the shop asks, in its own currency, with date and source. The rates stand in its first lines.
- Name a thing the same way everywhere. The [glossary](docs/glossary.md) helps.
- Code: `black` with the settings in `pyproject.toml`. Start every script with one sentence that says what it is for.
