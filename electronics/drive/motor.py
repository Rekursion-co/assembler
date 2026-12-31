"""Numbers of the motors and fields of the magnets for the simulation. motor.mjs moves the machine with them.

Data of the motors: design/Motors/data/motors.csv. Nothing here is measured.
"""

import csv
import math
import pathlib

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
VOLT = 3.3 / 4096
Br_ROD, Br_DISC = 1.29, 1.19  # T: N42SH and N35


def rows(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def motors():
    """R of a phase, L, flux of the magnets, pairs of poles, inertia."""
    poles = {'M36': 8, 'M20': 8, 'M15': 4, 'M15L': 4}
    # hold_Nm belongs to peak_A of this table and not to amps_rms, which is the current that the winding stands for ever (verify/src/magnetics/made.rs)
    peak = {r['motor']: float(r['peak_A']) for r in rows(ROOT / 'design/Motors/inputs/magnet_motors.csv') if r['motor'] in poles}
    out = {}
    for r in rows(ROOT / 'design/Motors/data/motors.csv'):
        if r['motor'] in poles:
            pp, amp = poles[r['motor']] // 2, peak[r['motor']]
            out[r['motor']] = dict(R=float(r['ohm']), L=float(r['mH']) * 1e-3, psi=float(r['hold_Nm']) / (1.5 * pp * amp), pp=pp, J=float(r['rotor_kgcm2']) * 1e-4, copper=float(r['copper_g']))  # fmt: skip
    return out


# --------------------------------------------------------------------------- magnets
def block(x, y, z, a, b, c, br):
    """Field along z of a block a x b x c, magnetised along z, its middle at the origin. mm, T. Sheets of charge on its two faces."""
    f = 0.0
    for i in (-1, 1):
        for j in (-1, 1):
            for k in (-1, 1):
                u, v, w = x - i * a / 2, y - j * b / 2, z - k * c / 2
                f = f + i * j * k * np.arctan2(u * v, w * np.sqrt(u * u + v * v + w * w))
    return br / (4 * np.pi) * f


def rod_field(s, high=2.2):
    """T at a Hall sensor of the rod, s mm along the rod from the middle of the two magnets, whose middles stand 4.8 apart. Each 6.35 across, 3.18 along, 1.59 high, one with N up, one with S up."""
    return block(0, s - 2.4, high + 0.794, 6.35, 3.175, 1.588, Br_ROD) - block(0, s + 2.4, high + 0.794, 6.35, 3.175, 1.588, Br_ROD)


def side(volume, x, h):
    """T for cos and sin of the shaft at a sensor beside a magnet that is magnetised across its diameter: x beside and h above its axis, mm. A dipole."""
    m = Br_DISC / (4e-7 * math.pi) * volume * 1e-9
    r = math.hypot(x, h) * 1e-3
    return 1e-7 * m * 3 * x * h * 1e-6 / r**5, 1e-7 * m * (2 * h * h - x * x) * 1e-6 / r**5


def front(volume, r, z):
    """The same for a sensor behind the end of the shaft, r from its axis and z behind the middle of the magnet."""
    m = Br_DISC / (4e-7 * math.pi) * volume * 1e-9
    d = math.hypot(r, z) * 1e-3
    return 1e-7 * m * 3 * r * z * 1e-6 / d**5


def halls(kind):
    """Counts of the converter for cos and sin at the two sensors (a1, a2, b1, b2), and the counts for 1 mT."""
    if kind == 'M36':
        q, k = front(math.pi / 4 * 36 * 1.5, 3.8, 3.8), 10.0  # MT9101: 10 mV/mT at 3.3 V
        v = (q, 0.0, 0.0, q)
    else:
        volume, h = (math.pi / 4 * 16 * 2, 7.85) if kind != 'M20' else (math.pi / 4 * 75 * 4, 12.85)
        c, d = side(volume, 3.2, h)
        v, k = (-c, d, c, d), 60.0  # DRV5055A1
    k = k * 1e-3 / VOLT
    return [q * 1e3 * k for q in v], k
