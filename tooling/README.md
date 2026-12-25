# Tooling

Small passive parts to try the drawings and the [manufacturing specification](../manufacturing-specification/README.md) with. Start with [the unpowered fixture](fixture/README.md). The design is called trial-bobbin, revision T1. Nobody has made or measured it yet, so you make and try it [at your own risk](../DISCLAIMER.md).

The STEP files in `fixture` come from our own winding bench. The two washers in this folder, 16 and 20 mm, are made-up variants for the exercise. To make them again, run `fixture/model.py --variants` with the Python of FreeCAD. [SHA256SUMS.txt](SHA256SUMS.txt) holds the checksums of revision T1, and the kit builder compares them.

If you propose a change, say what it is for, which size changes, how the fit was checked, what it is not for and how to go back. Keep measured values apart from calculated ones. The drawings are under [CERN-OHL-S-2.0](../LICENSING.md).
