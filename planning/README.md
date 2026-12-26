# Planning

The [project board](https://github.com/orgs/rekursion-co/projects/1) is made from the tables in this folder. The tables are the source for the text. The board shows who works on what.

| Table | Lines | On the board as |
|---|---|---|
| [machines.csv](machines.csv) | 56 machines and the first proof for each | `type: machine` |
| [systems.csv](systems.csv) | 9 things that all machines share | `type: system` |
| [findings.csv](findings.csv) | Faults that reviews found | `type: finding` |
| [trials.csv](trials.csv) and [design/Papers/trials.csv](../design/Papers/trials.csv) | 18 process trials and 21 part trials | `type: trial` |
| [self_build.csv](self_build.csv) | The long list until the factory can make itself | `type: self-build` |

## Findings

| Severity | Means |
|---|---|
| danger | Somebody could get hurt. Files are held back |
| stops build | A stranger could not buy, make, wire or assemble it |
| stops work | It can be built but it will not do its job |
| degrades | It works worse, later or dearer than planned |

`confirmed` says how sure we are. **files**: the maintainer has seen it in the files. **reported**: a reviewer found it and somebody still has to confirm it. That is a good first task for an engineer.

A finding is closed when the sentence in `done_when` is true. If `check` names a model, the model must pass. Set `state` in the same pull request:

| `state` | Means |
|---|---|
| open | Nobody has solved it yet |
| proof | Solved in the files. A test with real parts has to confirm it. The issue stays open and moves to *Waiting for proof* |
| fixed | Solved and shown by a check. The pull request closes the issue |

## Trials

A trial answers one doubt with a few parts on a bench. T01 to T21 test bought parts and joints, P01 to P18 test the work itself. Each one begins with what can hurt, who should do it and what comes first. You take part [at your own risk](../DISCLAIMER.md). Write your result into [attempts/](../attempts/README.md).

## Machines

One issue follows each machine through six steps. The level comes from the [evidence ledger](../evals/README.md#evidence).

1. Files read by a person from the field, serious findings closed
2. Parts ordered or made from the files alone, without asking the author
3. Built from the assembly list, every deviation written down
4. Wired and safe: stop, brakes and limits tested first
5. First proof reached and measured
6. Repeated by somebody else

## Change the board

```sh
python tools/board.py --dry-run     # shows what would change
python tools/board.py               # creates missing labels, milestones, issues, board items and views
```

The tool never deletes, closes or overwrites an issue. Text that people wrote stays theirs.
