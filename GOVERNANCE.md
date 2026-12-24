# Governance

Small and simple while the project is small.

| Role | May do | How you get there |
|---|---|---|
| **Contributor** | Open issues and pull requests, report tests | Just start |
| **Machine keeper** | Review changes to one machine, keep its issue up to date | Two merged changes or one attempt report for this machine |
| **Field reviewer** | Review one field: mechanical, making, electrical, control, vision, process, safety, parts | Experience in the field, invited by a maintainer |
| **Maintainer** | Merge, release, manage access | Invited by the owner |
| **Owner** | Money, contracts, licences, going public | rekursion |

## How we decide

- Small things: whoever does the work decides, the reviewer agrees.
- Things that change a limit, a bus, a main part or a rule: open an issue with the title `Decision: ...`. Leave it open for seven days. The result goes into the [decision log](docs/decisions.md) with its reasons.
- No agreement: the maintainer decides and writes down why.
- Safety: one reasoned *no* from a safety reviewer stops a change until it is answered.

Money never buys a decision, a merge or access.

## Evidence

Closing an issue or merging a change proves nothing about a real machine. Only the [evidence ledger](evals/evidence.csv) says how far a machine is proven, and levels from E3 up need a link to an attempt report.

## Releases

A release is a tag such as `assembler-0.33` with a scorecard in [evals/scorecards](evals/scorecards), the results of `python tools/preflight.py --full` and a release pack with solids and drawings. Published versions are never changed.
