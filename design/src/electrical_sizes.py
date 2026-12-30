"""Ampacity and resistance from electrical.py, read without running it: it loads the whole design of the line. Fuses and leakage from supply.py."""

import ast
import pathlib

from supply import FUSES, RCD_MA, RCD_SHARE  # noqa: F401 used by cellcircuit.py and cellwires.py

SOURCE = ast.parse((pathlib.Path(__file__).resolve().parent / 'electrical.py').read_text(encoding='utf-8'))
VALUE = {t.id: n.value for n in SOURCE.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
RHO = ast.literal_eval(VALUE['RHO'])  # ohm mm2/m, copper at 50 C
AMP = {0.14: 1, 0.22: 1.5} | ast.literal_eval(VALUE['AMP'])  # A in a cable. The two thinnest: encoder, thermocouple
