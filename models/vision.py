"""Cameras: lens, distance, sharpness and fineness. Calculated from the tables only, with the lens equation, not with the program that made the tables."""

import re

from models.lib import NODATA, Result, judge, num, rows

AREA = 'vision'
CHIP = {'IMX335-USB': 5.18, 'IMX708-M12': 6.45}  # width of the sensor, mm: 2592 pixels of 2.0 um, 4608 of 1.4 um
FRONT = 7.0  # front of the lens to its main plane, mm. Assumed for M12 lenses
WITH_CAMERA = 'lens of the camera'


def cameras():
    return rows('Parts/lenses.csv')


def picture():
    """Width of the picture from focal length and distance: 1/f = 1/a + 1/b."""
    want = {}
    for r in rows('Control/vision.csv'):
        want.setdefault((r['machine'], r['camera']), []).append(num(r['sees_mm']))
    worst, where = 0.0, ''
    for c in cameras():
        f, a = num(c['focal_mm']), num(c['distance_mm']) + FRONT
        width = CHIP[c['body']] * (a - f) / f
        for w in want.pop((c['machine'], c['camera']), [0.001]):
            e = 100 * abs(width - w) / w
            if e > worst:
                worst, where = e, f"{c['machine']} {c['camera']}: {width:.1f} mm, wanted {w:g} mm"
    if want:
        worst, where = 999.0, f'{len(want)} cameras have no lens, first {next(iter(want))}'
    return judge('vision.lens_picture', AREA, 'Does each camera see as much as its check needs?', round(worst, 1), '% off', 12.0, 'lower', where, 'lens equation, Parts/lenses.csv against Control/vision.csv')  # fmt: skip


def ordered():
    """Every lens of the table is on the buying list, and no camera gets a lens nobody chose."""
    need = {}
    for c in cameras():
        if c['lens'] != WITH_CAMERA:
            need[c['lens']] = need.get(c['lens'], 0) + 1
    have = {}
    for r in rows('Parts/order.csv'):
        have[r['part_number']] = have.get(r['part_number'], 0) + int(num(r['quantity']))
    short = {k: n - have.get(k, 0) for k, n in need.items() if have.get(k, 0) < n}
    return judge('vision.lens_ordered', AREA, 'Is every chosen lens on the buying list?', sum(short.values()), 'lenses missing', 0, 'lower', str(short or ''), 'Parts/lenses.csv against Parts/order.csv')  # fmt: skip


def targets():
    """Every camera check has a target that src/sight.py found in the picture."""
    seen = {
        (r['machine'], r['camera'], r['check']): r['result'] for r in rows('Control/sight.csv') if r['list'] == 'work'
    }
    bad = [
        k
        for k in ((r['machine'], r['camera'], r['check']) for r in rows('Control/vision.csv'))
        if seen.get(k) != 'in the picture'
    ]
    return judge('vision.targets', AREA, 'How many camera checks do not see their target?', len(bad), 'checks', 0, 'lower', ' '.join(bad[0]) if bad else '', 'Control/sight.csv against Control/vision.csv')  # fmt: skip


def sharp():
    """Distance of the target at every step against the depth of field."""
    worst, where = 0.0, ''
    for r in rows('Control/sight.csv'):
        a = [num(v) for v in re.findall(r'[\d.]+', r['found_mm'])]
        e = max(abs(v - num(r['distance_mm'])) for v in a) - num(r['sharp_mm'])
        if not where or e > worst:
            worst, where = e, f"{r['machine']} {r['camera']} {r['check']}"
    return judge('vision.sharp', AREA, 'How far outside the sharp range does a target come?', round(worst, 2), 'mm', 0.06, 'lower', where, 'depth of field for a blur of three pixels. One camera at one distance only')  # fmt: skip


def fine():
    """A round mark or an edge can be found to a tenth of a pixel. The limit of the check must be well above that."""
    see = {(r['machine'], r['camera'], r['check']): num(r['sees_mm']) for r in rows('Control/sight.csv')}
    worst, where = 1e9, ''
    for r in rows('Control/vision.csv'):
        if r['tool'] in ('mark', 'window', 'width', 'gauge'):
            px = num(r['tol']) / (see[r['machine'], r['camera'], r['check']] / 2592)
            if px < worst:
                worst, where = px, f"{r['machine']} {r['camera']} {r['check']}"
    return judge('vision.fine', AREA, 'How many pixels wide is the smallest limit of a measuring camera?', round(worst, 2), 'pixels', 0.5, 'higher', where, 'edges are found to 0.1 pixel, five times safety')  # fmt: skip


def run():
    if not cameras():
        return [Result('vision.lens_picture', AREA, 'Table of lenses', None, '', None, '', NODATA, '', '', '')]
    return [picture(), ordered(), targets(), sharp(), fine()]
