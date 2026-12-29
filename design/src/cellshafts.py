"""Bearings of the cells: is the inner ring held on its shaft and the outer ring in its housing, so that the axis takes a push both ways?

    python design/src/cellshafts.py [Set ...]    every bearing whose bore holds a shaft. Without a name: all cells and units
    python design/src/cellshafts.py --list Set   what each ring leans on
    python design/src/cellshafts.py --load Set   how hard the motor can push on the bearings of each screw
    python design/src/cellshafts.py --test       plants faults, and each has to be noticed

Read from the shapes alone, so words like "shoulder and nut" in held.csv prove nothing. For each bearing:
1. its bore is as large as the shaft in it
2. on both sides something touches the inner ring: a step of the shaft, a nut or ring on it, a part that is clamped or glued on the shaft, or spacers and other
   bearings up to one of these. The housing must not touch it there, it would rub
3. nothing that turns with the shaft touches the outer ring
And for each shaft: a push in either direction finds a way through a bearing into the housing, over steps, covers, rings or spacers.
A ring that held.csv glues with retaining compound is held both ways. Needles let their shaft slide, so inputs/cell_shafts.csv has to say what holds it.
For each screw of an axis: the largest push of its motor, standing still against a stop, leaves no dents in the bearing that takes it. Loads that a bearing carries stand in
inputs/cell_ratings.csv, with the share of a push along the shaft that counts in them (ISO 76 and ISO 281). Two bearings side by side count as one, one takes each direction.
A bearing that moves on purpose stands in the same table with the reason, and a row that nothing needs any more is a fault too.
"""

import math, re, sys

sys.dont_write_bytecode = True
import numpy as np

import cellparts as cp

SETS = ('Motors', 'Mill', 'Lathe', 'Gauge', 'Lift', 'Linear', 'Axis', 'LongMill')
AIR = 0.32  # mm. What is further away does not hold. The rolls of the motor cell have 0.3 mm of play on purpose
STOP = re.compile(r'\bnut\b|retaining ring|circlip|lock ring|disc springs')
FAST = re.compile(r'clamp|set screw|glue|solder|weld|one piece|shrunk|\bkey\b|pressed on|\bpinned\b|\bcone\b|thread')
GLUE = re.compile(r'retaining compound')
KIND = re.compile(r'(needle )?bearing (?!pad|plate|block)')
ANGLES = np.linspace(0, 2 * math.pi, 96, endpoint=False) + 0.01


class Bearing:
    def __init__(s, p):
        s.p, s.name = p, p.name
        q = max((q for q in p.add if q.rod and q.inner), key=lambda q: q.r)
        s.q, s.k, s.r, s.R = q, q.k, q.inner, q.r
        s.c, s.lo, s.hi = q.c, q.lo[q.k], q.hi[q.k]
        o = [i for i in range(3) if i != s.k]
        s.u, s.v = np.eye(3)[o[0]], np.eye(3)[o[1]]
        w = s.R - s.r
        s.inner, s.outer = (s.r + 0.12 * w, s.r + 0.26 * w), (s.R - 0.26 * w, s.R - 0.12 * w)

    def ring(s, r, z):
        """Points on circles round the axis, at the height z."""
        P = np.concatenate([np.outer(np.cos(ANGLES), s.u) + np.outer(np.sin(ANGLES), s.v)] * len(r)) * np.repeat(r, len(ANGLES))[:, None]  # fmt: skip
        P = P + s.c
        P[:, s.k] = z
        return P


class Look:
    def __init__(s, name, cell=None):
        s.name, s.cell = name, cell or cp.Cell(name)
        s.parts = s.cell.parts
        s.held = [(r['part'], r['by'], r['how']) for r in cp.rd(f'{name}/data/held.csv')]
        path = cp.H / 'inputs/cell_shafts.csv'
        s.free = {(r['bearing'], r['side']): r['why'] for r in (cp.rd('inputs/cell_shafts.csv') if path.exists() else []) if r['cell'] == name}  # fmt: skip
        s.used = set()

    def at(s, P, but=()):
        """Which parts have metal at these points, and at how many of them."""
        out = {}
        for p in s.near:
            if p.name in but or (p.lo > P.max(0)).any() or (p.hi < P.min(0)).any():
                continue
            n = int(p.has(P).sum())
            if n:
                out[p.name] = n
        return out

    def excuse(s, name, side):
        for k in (side, 'both'):
            if (name, k) in s.free:
                s.used.add((name, k))
                return s.free[name, k]

    def beside(s, b, side, band, z, but, air=AIR):
        """What touches a ring from the side at the height z."""
        P = b.ring(np.linspace(*band, 3), z + side * air)
        return {k: n for k, n in s.at(P, but).items() if n >= 0.15 * len(P)}

    def fast(s, part, shaft):
        """Does this part sit fast on the shaft, so that it can hold a ring?"""
        return any({a, b} == {part, shaft} and FAST.search(how) for a, b, how in s.held)

    def glued(s, b, turns, shaft):
        """What the inner ring (turns) or the outer one is glued to."""
        for x, y, how in s.held:
            if b.name in (x, y) and GLUE.search(how):
                other = y if x == b.name else x
                if (other == shaft) == turns:
                    return other

    def chain(s, b, side, turns, shaft):
        """Goes from ring to ring along the shaft. turns: the inner rings, else the outer ones. Gives (what holds, the way to it) or (None, why not)."""
        band, other = (b.inner, b.outer) if turns else (b.outer, b.inner)
        z, on, way = b.hi if side > 0 else b.lo, b.name, []
        if s.glued(b, turns, shaft):
            return f'glue on {s.glued(b, turns, shaft)}', way
        for _ in range(12):
            near = s.beside(b, side, band, z, {on})
            if not turns:
                near.pop(shaft, None)
            if not near:
                P, gap = b.ring(np.linspace(*band, 3), z), None
                for g in np.arange(0.4, 40, 0.2):
                    P[:, b.k] = z + side * g
                    n = {k: v for k, v in s.at(P, {on} | (set() if turns else {shaft})).items() if v >= 0.15 * len(P)}
                    if n:
                        gap = (g, max(n, key=n.get))
                        break
                return None, f'nothing touches {on}' + (f', {gap[1]} is {gap[0]:.1f} mm away' if gap else '')
            if turns and shaft in near:
                return 'step', way
            n = max(near, key=near.get)
            p = s.by[n]
            alone = all(q.rod and q.k == b.k and np.hypot(*np.delete(q.c - b.c, b.k)) < 0.3 for q in p.add)
            if not turns and not p.material.startswith('bearing') and not (alone and p.group_like_ring):
                return n, way
            if turns and STOP.search(p.material + ' ' + p.name):
                return n, way
            if turns and not p.material.startswith('bearing') and s.fast(n, shaft):
                return n, way
            if turns and not s.hugs(b, p):
                return None, f'{n} touches it and does not turn with the shaft'
            way.append(n)
            z, on = (p.hi if side > 0 else p.lo)[b.k], n
        return None, 'no end'

    def hugs(s, b, p):
        """Does it have a bore round the shaft?"""
        return p.material.startswith('bearing') or any(q.rod and q.k == b.k and (q.inner and q.inner < b.inner[0]) for q in p.add) or any(q.rod and q.k == b.k and q.r < b.inner[0] and np.hypot(*np.delete(q.c - b.c, b.k)) < 0.3 for q in p.cut)  # fmt: skip

    def run(s):
        """Gives the faults, and a line for each bearing."""
        s.by = {p.name: p for p in s.parts}
        for p in s.parts:  # a round thin part in a bore only passes the push on, unless it is held there
            p.group_like_ring = bool(re.search(r'spacer|distance|shim', p.name + p.material, re.I))
        faults, lines, shafts = [], [], {}
        for p in s.parts:
            if not p.bought or not KIND.match(p.material) or not any(q.rod and q.inner for q in p.add):
                continue
            b = Bearing(p)
            lo, hi = p.lo.copy() - 1, p.hi.copy() + 1
            lo[b.k], hi[b.k] = b.lo - 150, b.hi + 150
            s.near = [q for q in s.parts if (q.lo < hi).all() and (q.hi > lo).all()]
            mid = (b.lo + b.hi) / 2
            inside = s.at(b.ring([b.r - 0.15 if b.r > 1 else 0.7 * b.r], mid), {b.name})
            inside = {k: n for k, n in inside.items() if n > 80}
            if not inside:
                small = s.at(b.ring([0.6 * b.r], mid), {b.name})
                small = [k for k, n in small.items() if n > 80]
                faults.append((b.name, 'bore', f'bore {2 * b.r:g} mm and no shaft that fills it' + (f', only {small[0]}' if small else '')))  # fmt: skip
                if not small:
                    continue
                inside = {small[0]: 1}
            shaft = max(inside, key=inside.get)
            if s.at(b.ring([b.r + 0.3], mid), {b.name}).get(shaft):
                faults.append((b.name, 'bore', f'{shaft} is thicker than its bore of {2 * b.r:g} mm'))
            got = {}
            if p.material.startswith('needle'):
                if not s.excuse(b.name, 'push'):
                    faults.append((b.name, 'needles', f'{shaft} slides in it, and inputs/cell_shafts.csv does not say what holds it along its axis'))  # fmt: skip
                lines.append(f'{b.name} [{p.material}] on {shaft}: lets it slide')
                continue
            for side in (-1, 1):
                near = s.beside(b, side, b.outer, b.hi if side > 0 else b.lo, {b.name}, 0.1)
                for n in near:  # a step or ring of the shaft that is too large
                    if n == shaft or any(x == n and y == shaft and how.startswith('pushed on') for x, y, how in s.held):
                        faults.append(
                            (
                                b.name,
                                f"outer ring {'+' if side > 0 else '-'}{'xyz'[b.k]}",
                                f'{n} turns with the shaft and rubs on it',
                            )
                        )
                got[side, True] = s.chain(b, side, True, shaft)
                got[side, False] = s.chain(b, side, False, shaft)
            for side in (-1, 1):
                what, way = got[side, True]
                sign = '+' if side > 0 else '-'
                # held from this side as well when the housing stops the outer ring on it: the shaft cannot move away, its other bearing holds it
                if what is None and not (got[side, False][0] and got[-side, True][0] and 'touches it' not in way):
                    if not s.excuse(b.name, sign):
                        faults.append((b.name, f"inner ring {sign}{'xyz'[b.k]}", way))
            shafts.setdefault(shaft, []).append((b, got))
            words = [f"{'xyz'[b.k]}{'+' if side > 0 else '-'} {'inner' if t else 'outer'}: {' > '.join([*got[side, t][1], got[side, t][0]]) if got[side, t][0] else 'free (' + got[side, t][1] + ')'}" for t in (True, False) for side in (-1, 1)]  # fmt: skip
            lines.append(f'{b.name} [{p.material}] on {shaft}: ' + '; '.join(words))
        s.shafts = shafts
        for shaft, bs in shafts.items():
            for side in (-1, 1):
                # the shaft moves to this side: a step or nut behind the inner ring pushes it, and the outer ring needs something before it
                if not any(got[-side, True][0] and got[side, False][0] for b, got in bs):
                    names = ' and '.join(b.name for b, _ in bs)
                    if not [b for b, _ in bs if s.excuse(b.name, 'push')]:
                        faults.append((shaft, f"push {'+' if side > 0 else '-'}{'xyz'[bs[0][0].k]}", f'finds no way through {names} into the housing'))  # fmt: skip
        for q in s.loads(shafts):
            if q['reserve'] < 1:
                faults.append(
                    (
                        q['shaft'],
                        'load',
                        f"{q['bearing']} gets dents: {q['push']:.0f} N from {q['motor']}, reserve {q['reserve']:.2f}",
                    )
                )
        faults += [(b, side, 'inputs/cell_shafts.csv excuses it, and it needs no excuse') for b, side in s.free if (b, side) not in s.used]  # fmt: skip
        return faults, lines

    def loads(s, shafts):
        """For each bearing on the screw of an axis: push of the motor in N, reserve against dents, km of travel until one of ten fails under this push."""
        if not (cp.H / f'{s.name}/data/axes.csv').exists():
            return []
        hold = {r['motor']: float(r['hold_Nm']) for r in cp.rd('Motors/data/motors.csv')}
        rate = {r['bearing']: r for r in cp.rd('inputs/cell_ratings.csv')}
        out = []
        for a in cp.rd(f'{s.name}/data/axes.csv'):
            motor = a['motor'].removesuffix('B')  # B: the same motor with a brake
            for shaft, bs in shafts.items():
                if (
                    a['kind'] != 'slide'
                    or motor not in hold
                    or not re.match(rf"{re.escape(a['axis'])} (ball )?screw", shaft)
                ):
                    continue
                push = 2 * math.pi * hold[motor] * float(a['gear']) / (float(a['per_turn']) / 1000) * float(a['eff'])
                for b, got in bs:
                    if not any(got[-side, True][0] and got[side, False][0] for side in (-1, 1)):
                        continue  # it slides and takes no push
                    r = rate[re.match(r'bearing \w+', b.p.material)[0]]
                    km = (float(r['dynamic_N']) / float(r['turning']) / push) ** 3 * float(a['per_turn'])
                    out.append(dict(shaft=shaft, bearing=f'{b.name} [{b.p.material}]', motor=a['motor'], push=push, km=km,
                                    reserve=float(r['static_N']) / float(r['at_rest']) / push))  # fmt: skip
        return out


def test():
    """Plants faults in the rows that are read, never in a file. Each has to give a new fault, and the cells have to be clean without them."""
    read, bad = cp.rd, 0

    def cell(name, change=None):
        def rd(path):
            rows = [dict(r) for r in read(path)]
            if change and path == f'{name}/data/{change[0]}.csv':
                old = [dict(r) for r in rows]
                for r in rows:
                    change[1](r)
                if rows == old:
                    raise SystemExit(f'{name}: a planted fault finds nothing to change')
            return rows

        cp.rd = rd
        try:
            return Look(name).run()[0]
        finally:
            cp.rd = read

    def shift(part, what='add', nr=0, at=None, **by):
        """Moves one face of a shape. nr: which shape of the part, at: only count those with this value in this column. by: column and mm."""
        seen = []

        def f(r):
            if r['name'] == part and r['what'] == what and (not at or r[at[0]] == at[1]):
                seen.append(r)
                if len(seen) == nr + 1:
                    for k, v in by.items():
                        r[k] = str(float(r[k]) + v)

        return 'shapes', f

    def words(part, by, how):
        return 'held', lambda r: r.update(how=how) if r['part'].startswith(part) and r['by'] == by else None

    planted = [
        ('Linear', 'wheels that are only pushed on their studs', words('Wheel bearing', 'Stud', 'pushed on'), 'Stud'),
        ('Linear', 'a ball bearing with a bore of 7 mm on a shaft of 8', shift('Screw bearing', inner=-0.5), 'Screw bearing'),
        ('Linear', 'a ball bearing with a bore of 9 mm on a shaft of 8', shift('Screw bearing', inner=0.5), 'Screw bearing'),
        ('Gauge', 'a ball screw without the step at its bearings', shift('X screw', nr=2, x0=6.0), 'X screw'),
        ('Gauge', 'a shaft nut 2 mm away from the bearing', shift('X nut ring', x0=-2.0, x1=-2.0), 'X screw'),
        ('Gauge', 'a cover that ends 1 mm before the bearing', shift('X bearing cover', nr=1, x0=1.0), 'X screw'),
        ('Gauge', 'a retaining ring that is left out', shift('X end ring', x0=2.0, x1=2.0), 'X bearing 2'),
        ('Gauge', 'a pad that nothing holds when it goes back', words('Pad bearing', 'Pad arm', 'pressed in'), 'Back pad'),
        ('Lathe', 'a distance tube that is 2 mm too short', shift('Work spindle tube', x1=-2.0), 'Work spindle bearing'),
        ('Lathe', 'a ring on the shaft that reaches over the outer ring', shift('Tilt sleeve', r=7.0), 'Tilt bearing'),
        ('Lathe', 'a step of the housing that rubs on the inner ring', shift('Tilt housing', 'cut', r=-4.5), 'Tilt bearing'),
        ('Lathe', 'a disc spring that rubs on the outer ring', shift('Turret springs', r=7.0), 'Turret bearing 2'),
        ('Mill', 'a housing whose ring for the bearing is forgotten', shift('Z bearing ring', z0=-3.0, z1=-3.0), 'Z screw'),
        ('Mill', 'a spindle shaft without the step for its rear bearings', shift('Spindle shaft', at=('z1', '589'), r=-1.5), 'Spindle rear bearing'),
        ('Gauge', 'a bearing 685 for the arm that a motor M42B lifts', ('parts', lambda r: r.update(material='bearing 685 pair') if r['name'] == 'Z bearing' else None), 'Z screw'),
        ('Mill', 'a table store that hangs on nothing', shift('Lift motor bracket', 'cut', nr=1, r=3.0), 'Lift screw'),
    ]  # fmt: skip
    clean = {n: cell(n) for n in dict.fromkeys(q[0] for q in planted)}
    for n, f in clean.items():
        print(f'{n} as it is: {len(f)} faults')
        bad += len(f)
    done = 0
    for name, what, change, where in planted:
        new = [f for f in cell(name, change) if f not in clean[name]]
        good = any(f[0].startswith(where) for f in new)
        done += good
        print('noticed' if good else 'MISSED ', f'{name}, {what}:', '; '.join(': '.join(f) for f in new[:2])[:150])
    rows = read('inputs/cell_shafts.csv')
    for what, left in (('needles, and nothing said about what holds the shaft', []), ('an excuse that nothing needs', [*rows, dict(cell='Mill', bearing='X bearing', side='push', why='planted')])):  # fmt: skip
        cp.rd = lambda path, left=left: left if path == 'inputs/cell_shafts.csv' else read(path)
        new = Look('Mill').run()[0]
        cp.rd = read
        done += bool(new)
        print('noticed' if new else 'MISSED ', f'Mill, {what}:', '; '.join(': '.join(f) for f in new[:2])[:150])
    print(f'{done} of {len(planted) + 2} planted faults noticed')
    return bad > 0 or done < len(planted) + 2


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    if '--test' in sys.argv:
        return test()
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    bad = 0
    for name in a or SETS:
        look = Look(name)
        faults, lines = look.run()
        print(f'{name}: {len(lines)} bearings on shafts, {len(faults)} faults')
        for q in look.loads(look.shafts) if '--load' in sys.argv else ():
            print(
                f"    {q['shaft']}, {q['bearing']}: {q['push']:.0f} N from {q['motor']}, reserve against dents {q['reserve']:.2f}, {q['km']:.0f} km at this push"
            )
        if '--list' in sys.argv:
            for t in lines:
                print('   ', t)
        for f in faults:
            print('    FAULT', ': '.join(f))
        bad += len(faults)
    return bad > 0


if __name__ == '__main__':
    sys.exit(main())
