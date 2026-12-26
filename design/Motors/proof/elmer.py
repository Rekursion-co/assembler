"""Solves the magnetic field of the motors with magnets on the rotor with the program Elmer and writes elmer.csv.

This is the second opinion for verify/src/magnetics/servo.rs, which uses textbook formulas. Nothing is shared but the
table of the shapes. Needs ElmerSolver on the PATH. Run: python design/Motors/proof/elmer.py [M15 ...]
"""

import concurrent.futures as cf
import csv
import math
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np

H = pathlib.Path(__file__).resolve().parents[1]
MU0 = 4e-7 * math.pi
AIR, IRON, HUB, COIL, MAGNET = 1, 2, 3, 10, 40
# M270-35A, lowest values of EN 10106 above 2,500 A/m
CURVE = [(0, 0), (40, 0.30), (60, 0.60), (90, 0.88), (130, 1.06), (200, 1.18), (350, 1.27), (700, 1.36), (1400, 1.43), (2500, 1.49),
         (5000, 1.60), (10000, 1.70), (20000, 1.83), (40000, 1.96), (90000, 2.10), (300000, 2.10 + MU0 * 210000)]  # fmt: skip
TURN = 432  # elements round the motor


def shapes():
    """The lines of the table with magnets on the rotor, as numbers in mm."""
    out = []
    for r in csv.DictReader(open(H / 'inputs/magnet_motors.csv', encoding='utf8')):
        out.append({k: (float(v) if re.fullmatch(r'-?[\d.]+', v or '') else v) for k, v in r.items()})
    return out


def radii(m):
    """Rings of nodes: fine in the gap, coarser elsewhere."""
    corner = math.hypot(m['flat'], m['block'] / 2)
    marks = [
        (0.0, 0),
        (m['flat'] - m['magnet'], 8),
        (m['flat'], 8),
        (corner, 4),
        (m['bore'], 6),
        (m['bore'] + m['tip'], 4),
        (m['half'] - m['yoke'], 14),
        (m['half'], 6),
        (m['half'] * 1.3, 4),
    ]
    r = [0.25 * m['bore'] * 0.2]
    for (a, _), (b, n) in zip(marks, marks[1:]):
        a = max(a, r[-1])
        r += list(np.linspace(a, b, n + 1)[1:])
    return np.array(r)


def material(m, x, y, turned):
    """Body of the element with its middle at x, y (arrays, mm). turned: angle of the rotor."""
    r, a = np.hypot(x, y), np.arctan2(y, x)
    body = np.full(len(x), AIR)
    # rotor: a polygon hub with a flat block on every face
    p = int(m['poles'] * m['split'])
    b = a - turned + (m['split'] - 1) * math.pi / p
    k = np.round(b / (2 * math.pi / p)).astype(int)
    c = b - k * 2 * math.pi / p
    u, v = r * np.cos(c), r * np.sin(c)
    inner = m['flat'] - m['magnet']
    body[(u < inner)] = IRON
    body[(u >= inner) & (u < m['flat']) & (np.abs(v) < m['block'] / 2)] = 0
    mag = body == 0
    body[mag] = MAGNET + (k[mag] % p)
    body[r < m['hollow'] / 2] = AIR  # shaft of stainless steel, or the bore of a shaft of common steel
    body[r > m['bore']] = AIR
    # stator: straight teeth with a shoe, coils on both sides
    q = int(m['slots'])
    n = np.round(a / (2 * math.pi / q)).astype(int)
    d = a - n * 2 * math.pi / q
    s, t = r * np.cos(d), r * np.sin(d)
    out = r > m['bore']
    shoe = out & (r < m['bore'] + m['tip']) & (np.abs(d) < math.pi / q - m['mouth'] / 2 / m['bore'])
    slot = out & (r >= m['bore'] + m['tip']) & (r < m['half'] - m['yoke'])
    tooth = slot & (np.abs(t) < m['tooth'] / 2)
    ring = (r >= m['half'] - m['yoke']) & (r < m['half'])
    free = m['side_gap'] / 2
    coil = slot & ~tooth & (np.abs(t) > m['tooth'] / 2 + 0.25) & ((math.pi / q - np.abs(d)) * r > free)
    body[shoe | tooth | ring] = IRON
    body[coil] = COIL + 2 * (n[coil] % q) + (t[coil] > 0)
    return body


def winding(slots, poles):
    """Phase and direction of every coil: the one whose axis lies less than 30 degrees before it or up to 30 degrees behind."""
    out = []
    for k in range(slots):
        e = k * 2 * math.pi / slots * poles / 2
        for f, s in ((f, s) for f in range(3) for s in (1, -1)):
            d = (e - f * 2 * math.pi / 3 - (0 if s > 0 else math.pi) + math.pi) % (2 * math.pi) - math.pi
            if -math.pi / 6 - 1e-9 <= d < math.pi / 6 - 1e-9:
                out.append((f, s))
    assert len(out) == slots
    return out


def solve(m, turned, amps):
    """Flux linkage of the three phases for one metre and one turn, and torque for one metre. amps: turns times ampere in each phase."""
    r = radii(m)
    nr, q, p = len(r), int(m['slots']), int(m['poles'])
    phi = np.arange(TURN) * 2 * math.pi / TURN
    x = np.concatenate([[0], np.outer(r, np.cos(phi)).ravel()])
    y = np.concatenate([[0], np.outer(r, np.sin(phi)).ravel()])
    at = lambda i, j: 1 + i * TURN + j % TURN
    j = np.arange(TURN)
    tri = [np.stack([np.zeros(TURN, int), at(0, j), at(0, j + 1)], 1)]
    for i in range(nr - 1):
        a, b, c, d = at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)
        tri += [np.stack([a, b, c], 1), np.stack([a, c, d], 1)]
    tri = np.concatenate(tri)
    cx, cy = x[tri].mean(1), y[tri].mean(1)
    body = material(m, cx, cy, turned)
    area = (
        0.5
        * np.abs(
            (x[tri[:, 1]] - x[tri[:, 0]]) * (y[tri[:, 2]] - y[tri[:, 0]])
            - (x[tri[:, 2]] - x[tri[:, 0]]) * (y[tri[:, 1]] - y[tri[:, 0]])
        )
        * 1e-6
    )
    phase = winding(q, p)
    bodies = sorted(set(body.tolist()))
    number = {b: i + 1 for i, b in enumerate(bodies)}
    text = [HEAD]
    for b in bodies:
        lines = [
            f'Body {number[b]}',
            '  Target Bodies(1) = %d' % number[b],
            '  Equation = 1',
            '  Material = %d' % number[b],
        ]
        if COIL <= b < COIL + 2 * q:
            f, s = phase[(b - COIL) // 2]
            density = amps[f] * s * (1 if (b - COIL) % 2 else -1) / area[body == b].sum()
            lines += ['  Body Force = %d' % number[b]]
            text.append(f'Body Force {number[b]}\n  Current Density = {density:.8g}\nEnd\n')
        text.append('\n'.join(lines) + '\nEnd\n')
        mat = [f'Material {number[b]}']
        if b == IRON:
            pairs = '\n'.join(f'    {t * 1.0:.6g} {h:.6g}' for h, t in CURVE)
            mat += ['  H-B Curve = Variable coupled iter', '    Real Monotone Cubic', pairs, '    End']
        elif b >= MAGNET:
            k, s = b - MAGNET, int(m['split'])
            way = turned + (k - (s - 1) / 2) * 2 * math.pi / p / s + (math.pi if k // s % 2 else 0)
            size = m['br'] / MU0 / 1.05
            mat += [
                '  Relative Permeability = 1.05',
                f'  Magnetization 1 = {size * math.cos(way):.8g}',
                f'  Magnetization 2 = {size * math.sin(way):.8g}',
            ]
        else:
            mat += ['  Relative Permeability = 1']
        text.append('\n'.join(mat) + '\nEnd\n')
    tmp = pathlib.Path(tempfile.mkdtemp(prefix='elmer'))
    try:
        (tmp / 'm').mkdir()
        n, e = len(x), len(tri)
        (tmp / 'm/mesh.header').write_text(f'{n} {e} {TURN}\n2\n303 {e}\n202 {TURN}\n')
        np.savetxt(
            tmp / 'm/mesh.nodes',
            np.stack([np.arange(1, n + 1), -np.ones(n), x * 1e-3, y * 1e-3, 0 * x], 1),
            fmt='%d %d %.9g %.9g %g',
        )
        ids = np.array([number[b] for b in body])
        np.savetxt(
            tmp / 'm/mesh.elements', np.stack([np.arange(1, e + 1), ids, np.full(e, 303), *(tri.T + 1)], 1), fmt='%d'
        )
        edge = np.stack(
            [
                np.arange(1, TURN + 1),
                np.ones(TURN, int),
                e - 2 * TURN + j + 1,
                0 * j,
                np.full(TURN, 202),
                at(nr - 1, j) + 1,
                at(nr - 1, j + 1) + 1,
            ],
            1,
        )
        np.savetxt(tmp / 'm/mesh.boundary', edge, fmt='%d')
        (tmp / 'case.sif').write_text('\n'.join(text))
        run = subprocess.run(['ElmerSolver', 'case.sif'], cwd=tmp, capture_output=True, text=True, timeout=300)
        out = tmp / 'm/out.result'
        if not out.exists():
            raise RuntimeError(run.stdout[-1500:])
        pot = read(out, n)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    mean = pot[tri].mean(1)
    link = np.zeros(3)
    for k, (f, s) in enumerate(phase):
        side = [np.average(mean[body == COIL + 2 * k + z], weights=area[body == COIL + 2 * k + z]) for z in (0, 1)]
        link[f] += s * (side[1] - side[0])
    # torque from the stress in the rings of air between magnets and stator (Arkkio)
    corner = math.hypot(m['flat'], m['block'] / 2)
    rc = np.hypot(cx, cy)
    ring = np.flatnonzero((rc > corner + 1e-6) & (rc < m['bore']))
    tx, ty, tp = x[tri[ring]] * 1e-3, y[tri[ring]] * 1e-3, pot[tri[ring]]
    det = (tx[:, 1] - tx[:, 0]) * (ty[:, 2] - ty[:, 0]) - (tx[:, 2] - tx[:, 0]) * (ty[:, 1] - ty[:, 0])
    gx = (tp[:, 0] * (ty[:, 1] - ty[:, 2]) + tp[:, 1] * (ty[:, 2] - ty[:, 0]) + tp[:, 2] * (ty[:, 0] - ty[:, 1])) / det
    gy = (tp[:, 0] * (tx[:, 2] - tx[:, 1]) + tp[:, 1] * (tx[:, 0] - tx[:, 2]) + tp[:, 2] * (tx[:, 1] - tx[:, 0])) / det
    bx, by = gy, -gx
    ex, ey = cx[ring] / rc[ring], cy[ring] / rc[ring]
    br, bt = bx * ex + by * ey, -bx * ey + by * ex
    torque = (rc[ring] * 1e-3 * br * bt * area[ring]).sum() / MU0 / ((m['bore'] - corner) * 1e-3)
    return link, torque


HEAD = '''Header
  Mesh DB "." "m"
End
Simulation
  Max Output Level = 3
  Coordinate System = Cartesian 2D
  Simulation Type = Steady
  Steady State Max Iterations = 1
  Output File = "out.result"
  Binary Output = False
End
Constants
  Permeability of Vacuum = 1.2566370614e-6
End
Equation 1
  Active Solvers(1) = 1
End
Solver 1
  Equation = MgDyn2D
  Procedure = "MagnetoDynamics2D" "MagnetoDynamics2D"
  Variable = A
  Nonlinear System Max Iterations = 60
  Nonlinear System Convergence Tolerance = 1e-6
  Nonlinear System Newton After Iterations = 8
  Nonlinear System Newton After Tolerance = 1e-3
  Nonlinear System Relaxation Factor = 0.9
  Linear System Solver = Direct
  Linear System Direct Method = Umfpack
End
Boundary Condition 1
  Target Boundaries(1) = 1
  A = Real 0
End
'''


def read(path, n):
    """Potential at each node from Elmer's result file."""
    lines = path.read_text().splitlines()
    i = max(k for k, s in enumerate(lines) if s.strip().lower() == 'a')
    head = lines[i + 1].split()
    if 'previous' in lines[i + 1]:
        raise RuntimeError('two steps in one file')
    count = int(head[1]) if len(head) > 1 else n
    pairs = np.array([list(map(int, s.split())) for s in lines[i + 2 : i + 2 + count]])
    values = np.array([float(s) for s in lines[i + 2 + count : i + 2 + 2 * count]])
    out = np.zeros(n)
    out[pairs[:, 0] - 1] = values[pairs[:, 1] - 1]
    return out


def one(m, each=map):
    """Flux linkage of the magnets, and the average torque over a sixth of an electrical turn at the listed current."""
    p, n, long = m['poles'] / 2, m['turns'] / m['parallel'], m['stack'] * 1e-3 * 0.96
    link, cog = solve(m, 0.0, (0, 0, 0))
    size = math.sqrt(2 / 3 * (link**2).sum()) * n * long
    e0 = math.atan2((link[1] - link[2]) / math.sqrt(3), link[0])  # where the flux of the magnets points
    places = [k * math.pi / 3 / 6 / p for k in range(6)]
    push = lambda t, f: n * m['peak_A'] * math.cos(e0 + p * t + math.pi / 2 - f * 2 * math.pi / 3)
    jobs = [(t, tuple(push(t, f) for f in range(3))) for t in places] + [(t, (0, 0, 0)) for t in places]
    found = [v[1] * long for v in each(lambda job: solve(m, *job), jobs)]
    torque, still = found[:6], found[6:]
    return {
        'motor': m['motor'],
        'link_mWb': round(size * 1e3, 3),
        'amps_peak': m['peak_A'],
        'torque_Nm': round(abs(float(sum(torque))) / 6, 5),
        'ripple_Nm': round(float(max(torque) - min(torque)), 5),
        'cogging_Nm': round(float(max(still) - min(still)), 5),
    }


def main():
    """Without names every motor is solved, with names only these, and the other lines stay."""
    path, only = H / 'proof/elmer.csv', sys.argv[1:]
    kept = {r['motor']: r for r in csv.DictReader(open(path, encoding='utf8'))} if only and path.exists() else {}
    with cf.ThreadPoolExecutor(4 if only else 8) as pool:
        for m in shapes():
            if not only or m['motor'] in only:
                kept[m['motor']] = one(m, pool.map)
                print(kept[m['motor']], flush=True)
    out = [kept[m['motor']] for m in shapes() if m['motor'] in kept]
    with open(path, 'w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, out[0], lineterminator='\n')
        w.writeheader(), w.writerows(out)


if __name__ == '__main__':
    sys.exit(main())
