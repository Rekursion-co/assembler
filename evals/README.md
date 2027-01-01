# How we know what we know

An evaluation answers one question: **what would a builder find out the hard way?** Green lights are only useful if they could have been red.

## Four layers

| Layer | Asks | Where | Shares code with the design? |
|---|---|---|---|
| **Design checks** | Do the files agree with each other? Does anything collide, miss or fall off? | [registry.csv](registry.csv), run by [verify](../verify/README.md) | Partly. That is their weakness |
| **Engineering models** | Is it strong, cool, fast and safe enough, by a formula from a textbook, standard or data sheet? | [verify/](../verify/README.md#the-engineering-models) | Never |
| **Simulated factory** | Does the control program still work when motors lag, voltage sags, the oven is slow and something breaks? | [physics/](../physics/README.md) | It runs the real control program. The physics share nothing |
| **People and benches** | Does it work? | [attempts/](../attempts/README.md), reviews, [trials](../planning/README.md#trials) | No |

The last layer always wins.

```sh
cargo run --release -- run                    # quick checks, all models, planted faults
cargo run --release -- run --tier standard    # adds whole runs of the simulated factory. CI runs this
cargo run --release -- run --tier full        # before a release, needs FreeCAD and the release pack
cargo run --release -- broken                 # breaks parts of the simulated factory and shows who notices
python evals/selfbuild.py                     # how much of itself the factory could make
```

## Nothing may get worse

[baseline.csv](baseline.csv) holds the accepted state of every check and model. Many models fail today, and hiding that would help nobody. So the rule is:

- A push stops when a result is **worse** than its line in the baseline, or when a new check fails.
- When you fix something, run `cargo run --release -- run --accept`. From then on it must stay fixed. A result that is worse than before is never accepted this way. If you really mean it, use `--accept-worse ID` and give the reason in the pull request.
- Every changed line of the baseline is explained in the pull request. Reviewers look at this file first.
- `NO DATA` is a result too. It means that we do not know. It never counts as a pass.

## Evidence

[evidence.csv](evidence.csv) holds one level for each machine.

| Level | Word | Means | Who can give it |
|---|---|---|---|
| E0 | Proposed | An idea or a sketch | Anybody |
| E1 | Simulated | Drawn, and the checks ran on it | The tools |
| E2 | Reviewed | A person from the field has read it and all serious findings are closed | Field reviewer |
| E3 | Tried | One physical attempt is recorded, whatever its result | Attempt report |
| E4 | Measured | The proof named in [machines.csv](../planning/machines.csv) was reached and measured | Attempt report with instrument and uncertainty |
| E5 | Independently repeated | Somebody else reached it with their own parts | A second report from another workshop |

There is no single score for the whole factory. An average would hide the one machine that stops the line.

## What we learned from three versions

| | Build30 | Build31 | Build32 |
|---|---|---|---|
| Aim | Under 30 days | A quarter of the price | Parts under US$162,075 |
| Price of the parts, middle estimate | not split out | US$256,657 | US$146,449 |
| Price of everything, middle estimate | US$2,489,168 | US$619,160 | US$534,851 |
| Build time with faults, median | 22.7 days | 24.3 days, probably too low | 26.6 days |
| Own checks | 12 of 12 passed | 16 of 16 passed | 39 of 39 passed |
| What reviews then found | Crane could not turn, no motors on the order list, no software | Parts held by nothing, drives that did not exist | [68 findings](../planning/findings.csv), 8 of them dangerous |
| Scorecard | [build30.md](scorecards/build30.md) | [build31.md](scorecards/build31.md) | [build32.md](scorecards/build32.md) |

What has changed since Build32 stands in the [working scorecard](scorecards/working.md). What a build partner gets with v1, the first line, and what is still open stands in the [scorecard of v1](scorecards/v1.md).

Every version passed all of its own checks, and every version would have failed. More checks alone did not help, because the same author wrote the design, the check and the simulated machine. All three shared the same wrong assumption.

That is why this repository works differently:

1. **Models never import design code.** They read tables and use published formulas.
2. **Every check names its blind spot** in the registry.
3. **Every missed fault is recorded** in [escapes.csv](escapes.csv): which check should have seen it, why it did not, and what sees it now.
4. **Faults are planted on purpose.** A check that never fails proves nothing.
5. **Reviewers start cold.** They get the files and the question, and never our conclusion.
6. **Reality outranks everything.** Levels from E3 need an attempt report.

## Add a check

1. Write down the question a builder would ask, and the fault you want to catch.
2. If a formula can answer it, add it to the right file in `verify/src/models/`. If it compares files, write it there too, or add a script and a line in `registry.csv`.
3. Plant the fault in `verify/src/faults.rs` and see your check fail. Then see it pass on the sound design.
4. Write its blind spot. If you cannot think of one, ask somebody.
5. If it finds something, add a line to [findings.csv](../planning/findings.csv).
