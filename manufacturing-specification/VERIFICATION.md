# What was checked | 24 December 2026

This is about the kit `0.1.0-rc.1` as `release.py` builds it. The ZIP has 80 files and 148,083 bytes. Its SHA-256 is `1a0866e7df65e1a0136b6a5708be9dbee7df66b461e7378dc395d261f256936a`. Two builds on the same computer gave the same bytes. Another version of Python or ReportLab may give others.

| Test | Result |
|---|---|
| Fresh copy | 24 tests passed with Python 3.14 from an unpacked ZIP, without extra packages and with the network shut off. All checksums fit. A blank return that points to its parent was made |
| Fixture T1 | FreeCAD checked 10 solids and 45 pairs, nominal size. No contact, 2 mm of room for the lead |
| Lost wire mill | 14 m a day for 90 days, 42 m in stock: 3 full days, stop on day 4, 1,218 m missing. Both sellers stop. The local substitute does not count, it was never tested |
| Lost download place | Each of two local copies replaced the other. No upload was tried |

Checked on 21 December and not again since. The schemas have not changed: the package jsonschema 4.26.0 accepted both of them and all example records. The variants with 16 and 20 mm washers left 3 and 1 mm of room for the lead.

## Still open

Everything ran on one computer. No other workshop has used the kit, nothing was made or measured, and no goods went from one site to another. The checker cannot say whether a limit makes sense or whether a statement is true. A person decides at the points H1 to H6.
