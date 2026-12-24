"""Shared helpers of the engineering models.

A model reads the design tables, calculates something with a published formula and returns results.
Models never import code from design/src. If they did, they would repeat its mistakes.
"""

import csv
import json
import pathlib
from dataclasses import asdict, dataclass

ROOT = pathlib.Path(__file__).resolve().parents[1]
DESIGN = ROOT / 'design'

PASS, FAIL, NODATA = 'PASS', 'FAIL', 'NO DATA'


@dataclass
class Result:
    id: str  # stable, used by evals/known_failures.csv and by issues
    area: str  # motion, structure, heat, electrical, safety, tolerance, make, process
    question: str  # what a builder wants to know
    value: float | None
    unit: str
    limit: float | None
    better: str  # 'lower' or 'higher'
    status: str
    worst: str  # where it is worst
    basis: str  # formula, standard or data sheet
    note: str = ''

    def row(self):
        return asdict(self)


def rows(path):
    """A table of the design, as a list of dictionaries."""
    with open(DESIGN / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def data(path):
    return json.loads((DESIGN / path).read_text(encoding='utf-8'))


def num(text, default=0.0):
    try:
        return float(text)
    except (TypeError, ValueError):
        return default


def judge(id, area, question, value, unit, limit, better, worst, basis, note=''):
    """Compare a value with its limit. Without a value the answer is NO DATA, never PASS."""
    if value is None:
        status = NODATA
    elif better == 'lower':
        status = PASS if value <= limit else FAIL
    else:
        status = PASS if value >= limit else FAIL
    shown = None if value is None else round(value, 4)
    return Result(id, area, question, shown, unit, limit, better, status, str(worst), basis, note)


def missing(id, area, question, basis, note):
    """A model that is needed but cannot be calculated yet. It stays visible until somebody closes the gap."""
    return Result(id, area, question, None, '', None, '', NODATA, '', basis, note)


def bill():
    """Everything that will be bought, as one lower-case text per line."""
    return [f"{r['name']} {r['what']} {r['note']}".lower() for r in rows('data/cost_lines.csv')]
