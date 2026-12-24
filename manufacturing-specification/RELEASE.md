# How a release is made

The present version is a release candidate, `0.1.0-rc.1`. The number `0.1.0` stays free until another workshop has gone through the exercise.

1. Build once from a clean checkout with `release.py`. Run `tests/recovery.py`.
2. Unpack the ZIP on a second computer without a network. Compare its SHA-256 with one that you got by another way. Run `verify.py`, the checker and all tests. Print the drawing, take the time and produce a return.
3. Attach the ZIP, its checksum, `files.txt` and `release.json` to a [GitHub release](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases). Download them again and compare.
4. For a stable version, put the same four files into an independent archive, for example [Zenodo](https://help.zenodo.org/docs/deposit/describe-records/reserve-doi/), and write the DOI into the catalogue.
5. Never change a published version. Correct it with a new one, say what it replaces and how to go back. A withdrawn version stays listed with the reason and the date.

Checksums inside the ZIP show damage. They do not show who made it.
