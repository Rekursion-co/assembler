# Safety and security

## Something could hurt somebody

Examples: a clamping that lets go, a stop that does not stop, a wire without a fuse, a program that moves where a hand can be.

1. Stop. Do not try it again to be sure.
2. Tell us at once with the issue form *Report a danger*. If it involves a real injury or private details, write to [contact@rekursion.co](mailto:contact@rekursion.co) instead.
3. A maintainer adds the label `severity: danger` and holds back the files until it is solved.

Known dangers in the present files are findings F04, F25, F28, F29, F30, F54, F56 and F63 in [planning/findings.csv](planning/findings.csv).

**These files are not a safety case.** The hazard list was made by design tools. No competent person has checked it. Laws for machines, electrical work and lifting apply where you live, and only you can follow them.

## Keys, personal data and software faults

- Do not open a public issue. Use *Report a vulnerability* on the [security page](https://github.com/rekursion-co/assembler/security) or write to [contact@rekursion.co](mailto:contact@rekursion.co).
- If you pushed a key by accident, make it invalid first. Deleting the commit is not enough.
- The control program has no access protection. Never connect it to an open network.
