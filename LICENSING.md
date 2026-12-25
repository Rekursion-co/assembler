# Licensing

Copyright 2026 rekursion and contributors. Source location: https://github.com/rekursion-co/assembler

| Part | Licence | What it means in short |
|---|---|---|
| **Machines**: `roller/`, `tooling/` and everything in `design/` except the two folders below | [CERN-OHL-S-2.0](LICENSES/CERN-OHL-S-2.0.txt) | Build it, change it, sell it. Whoever passes on a changed machine or its files shares the changes under the same licence. *Improvements come back* |
| **Programs**: `design/src/`, `design/Control/`, `verify/`, `physics/`, `evals/`, `tools/`, `simulation/`, `.github/`, `.githooks/`, and the checker, schemas and scripts in `manufacturing-specification/` | [Apache-2.0](LICENSES/Apache-2.0.txt) | Use it in your own work, keep the notices |
| **Text, pictures and tables of tests**: all Markdown pages, `docs/`, `planning/`, `attempts/`, `sessions/`, and the text and example records of the manufacturing specification | [CC BY 4.0](LICENSES/CC-BY-4.0.txt) | Use it and name the source |
| **Name and logo of rekursion** | Not licensed | A changed machine must not look as if it came from us |

The short version is for orientation. The licence text counts.

**No warranty, and not a safety case.** Nothing here has been built or tested. You are responsible for what you make from it. See [at your own risk](DISCLAIMER.md) and [safety and security](SECURITY.md).

## Your contributions

You keep your rights. You give your contribution under the licence of the folder it goes into. Add a line `Signed-off-by: name or alias <address>` to each commit with `git commit -s`. With it you confirm the [Developer Certificate of Origin](https://developercertificate.org/): you made it, or you may pass it on.

## Parts by others

| What | Where | Terms |
|---|---|---|
| Maker's data, prices and part numbers | `design/Parts`, `design/inputs` | Facts with their source. Data sheets are linked and not copied |
| Fonts Inter Tight and Newsreader | `simulation/fonts` | [SIL Open Font License 1.1](simulation/fonts/inter-tight-OFL.txt), with the names of their authors in the same folder |
| Python packages | `requirements.txt` | Installed by you, each under its own licence |
| Rust packages csv, regex and serde_json, with what they need | `Cargo.lock` | Fetched by cargo, under MIT, Apache-2.0 or the Unlicense |
