# Prerequisites and known limits

Read START.html locally in a browser and open PDFs with a PDF reader. A text editor suffices for JSON, CSV and Markdown. The checker, return draft, integrity check and tests require CPython 3.10 or later with the standard library and a writable temporary directory for tests. No network or installer. Use the trusted distribution only. Nothing in an incoming manifest is executable.

Unpack into a new directory after checking the ZIP SHA-256 with the sender through an independently authenticated route. Do not extract unknown archives on top of an installation. Run `python -I -B verify.py`, then `python -I -B tests/test_kit.py`. A locally replaced checksum and checker cannot authenticate themselves.

For CAD edits and geometric checks use FreeCAD 26.3 bundled Python with Part. See design/T1/README.md. A neutral STEP editor can edit the exported geometry. Keep parameters, drawing and manifest consistent when revising. No external CAD files, fonts, sign-in or submodules are needed.

To rebuild the kit use release.py in the Assembler repository with Python 3.10 or newer, ReportLab 5.0.0 and Markdown 3.10.2. The archive contains the source of the checker and fixture. The scripts that build the kit stay in the repository. No installer or third-party interpreter is bundled.

The checker implements the keywords used by the supplied schemas, plus linked decisions. Use static local input, reasonable sizes and a separate work area. It is not a general-purpose schema processor or a sandbox. It does not parse raw instrument evidence or decide guardrails, enforce labour schedules, verify supplier statements, assess legal rights or operate hardware. The stock model represents one order with explicit prior reservations and reusable prerequisite gates. Compare scenarios separately. Decimal arithmetic uses Python's default 28 significant digits. Machine JSON numbers are rendered with ordinary floating display precision. Treat unusually large or precise inputs as outside the tested range.
