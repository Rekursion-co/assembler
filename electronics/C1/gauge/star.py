"""The star of the touch probe: three arms of thin spring steel carry the stem, and each has a strain gauge on top and one below.

Works out how much the gauges show when the ball is pushed, how hard the ball pushes back, and when the steel gives way.
The arms may bend far: the stretch of a pushed arm is in it, which a simple beam formula leaves out. All sizes stand in inputs.csv.

python star.py         prints the numbers, draws star.svg and writes parts/*.dxf for the shop that cuts the sheet
python star.py --test  compares it with formulas from books
"""

import csv
import math
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent


def inputs():
    with open(HERE / 'inputs.csv', encoding='utf-8') as f:
        return {r['name']: float(r['value']) for r in csv.DictReader(f)}


S, W = np.polynomial.legendre.leggauss(8)
S, W = (S + 1) / 2, W / 2


def shapes(s):
    """First and second derivative of the shapes that an arm can take: end lifted, end turned, and two that bend between the ends."""
    q, q1, q2 = s * s * (1 - s) ** 2, 2 * s * (1 - s) ** 2 - 2 * s * s * (1 - s), 2 - 12 * s + 12 * s * s
    d1 = np.stack([6 * s * s - 6 * s, 3 * s * s - 4 * s + 1, q1, q1 * (2 * s - 1) + 2 * q])
    d2 = np.stack([12 * s - 6, 6 * s - 4, q2, q2 * (2 * s - 1) + 4 * q1])
    return d1, d2


D1, D2 = shapes(S)
ENDS = shapes(np.array([0.0, 1.0]))[1]


class Star:
    def __init__(s, q, lever):
        """`lever` is the way from the star to the middle of the ball in mm."""
        s.q, s.lever = q, lever
        s.long, b, t = q['arm_mm'], q['arm_wide_mm'], q['arm_thick_mm']
        E = q['steel_MPa']
        s.half, s.wide = t / 2, b / 2
        s.up, s.side = E * b * t**3 / 12, E * t * b**3 / 12
        s.pull, s.twist = E * b * t, E / 2.6 * b * t**3 / 3
        s.arms = []
        for k in range(3):
            a = math.radians(q['arm_first_deg'] + 120 * k)
            e = np.array([math.cos(a), math.sin(a), 0.0])
            c = np.array([-e[1], e[0], 0.0])
            s.arms.append((q['arm_beside_mm'] * c - q['arm_back_mm'] * e, e, c))
        s.left = {}  # way: how far it was pushed last, and where the hub was then
        g, w = np.polynomial.legendre.leggauss(3)
        s.grid, s.weight = shapes((q['grid_at_mm'] + q['grid_mm'] / 2 * g) / s.long)[1], w / 2

    def _turn(s, r):
        """Matrix of a turn by the vector r. As a series, so that it also takes complex numbers and no turn at all."""
        K, q = np.array([[0, -r[2], r[1]], [r[2], 0, -r[0]], [-r[1], r[0], 0]]), r @ r
        a = 1 - q / 6 * (1 - q / 20 * (1 - q / 42 * (1 - q / 72)))
        b = 1 - q / 12 * (1 - q / 30 * (1 - q / 56 * (1 - q / 90)))
        return np.eye(3) + a * K + b / 2 * K @ K

    def _arm(s, x, k):
        """How far arm k is bent up and sideways, its twist and its stretch. x: way and turn of the hub, then two bends of each arm."""
        P, e, c = s.arms[k]
        R = s._turn(x[3:6])
        u, e1 = x[:3] + R @ P - P, R @ e
        up = np.array([u[2], e1[2] * s.long, x[6 + 2 * k], x[7 + 2 * k]])
        side = np.array([u @ c, (e1 @ c) * s.long, 0.0, 0.0])
        slope = (up @ D1) ** 2 + (side @ D1) ** 2
        return up, side, (R @ c)[2], -(u @ e) / s.long + 0.5 * np.sum(W * slope) / s.long**2

    def _parts(s, x, way, a, hard):
        """The energy is half the sum of the squares of these numbers."""
        out = []
        for k in range(3):
            up, side, twist, stretch = s._arm(x, k)
            out += [np.sqrt(s.up * W / s.long**3) * (up @ D2), np.sqrt(s.side * W / s.long**3) * (side @ D2)]
            out.append(np.array([math.sqrt(s.twist / s.long) * twist, math.sqrt(s.pull * s.long) * stretch]))
        z = np.array([0.0, 0.0, s.lever])
        ball = x[:3] + s._turn(x[3:6]) @ z - z
        out.append(np.array([math.sqrt(hard) * (ball @ way - a)]))
        return np.concatenate(out)

    def push(s, way, a, hard=1e5):
        """The ball is moved by `a` mm along `way`, without friction. Gives V/V of the three arms, the force in N and the highest strain."""
        name = tuple(way)
        way = np.array(way, float) / np.linalg.norm(way)
        near, x = s.left.get(name, (0.0, np.zeros(12)))
        if not 0 <= near <= a:
            near, x = 0.0, np.zeros(12)
        for part in np.linspace(near, a, 2 + int(abs(a - near) / 0.2))[
            1:
        ]:  # a far push in steps, each from the rest of the last one
            x = s._rest(x, way, part, hard)
        s.left[name] = a, x
        v, peak = [], 0.0
        for k in range(3):
            up, side, _, stretch = s._arm(x, k)
            bent = s.half * float((up @ s.grid) @ s.weight) / s.long**2
            # two gauges between supply and 0 V: one gets longer, the other shorter, and the stretch of both only changes the scale
            v.append(s.q['gauge_factor'] * bent / 2 / (1 + s.q['gauge_factor'] * stretch))
            edge = s.half * np.abs(up @ ENDS) + s.wide * np.abs(side @ ENDS)
            peak = max(peak, abs(stretch) + float(edge.max()) / s.long**2)
        return np.array(v), abs(math.sqrt(hard) * s._parts(x, way, a, hard)[-1]), peak

    def _rest(s, x, way, a, hard):
        last = 1.0
        for _ in range(200):
            r = s._parts(x, way, a, hard)
            # slopes by a tiny imaginary step: exact to the last digits, so every computer finds the same place
            J = np.stack([s._parts(x + 1e-30j * e, way, a, hard).imag / 1e-30 for e in np.eye(12)], 1)
            step = np.linalg.lstsq(J, -r, rcond=1e-14)[0]
            x, now = x + step, float(np.max(np.abs(step)))
            if now < 1e-10 and now >= last / 2:  # as close as the digits of the computer allow
                return x
            last = now
        raise RuntimeError('the star finds no rest')

    def slope(s, a=0.01):
        """V/V for each mm of the ball along x, y and z, one column for each."""
        return np.stack([(s.push(w, a)[0] - s.push(w, -a)[0]) / (2 * a) for w in np.eye(3)], 1)

    def breaks_at(s, way, high=2.0):
        """Push in mm at which the steel reaches steel_most_MPa."""
        low = 0.05
        for _ in range(9):
            m = (low + high) / 2
            low, high = (m, high) if s.push(way, m)[2] * s.q['steel_MPa'] < s.q['steel_most_MPa'] else (low, m)
        return low


def dent(force, E, q):
    """How deep the ball goes into the part in mm (Hertz, ball on a plane, Poisson 0.3)."""
    e = 1 / (0.91 / E + 0.91 / q['ruby_MPa'])
    return (9 * force**2 / (16 * e * e * q['ball_mm'])) ** (1 / 3)


def outline(q):
    """Lugs of the hub, arms and gauges as polygons, for the drawing and for the check that nothing meets."""
    from shapely.geometry import box

    b, e, back, long = q['arm_wide_mm'] / 2, q['arm_beside_mm'], q['arm_back_mm'], q['arm_mm']
    at = q['grid_at_mm'] - back
    lugs = turned(q, box(-back - q['lug_mm'], 0, -back, e + b))
    arms = turned(q, box(-back, e - b, long - back, e + b))
    return lugs, arms, turned(q, box(at - 3.55, e - 2.25, at + 3.55, e + 2.25))


def turned(q, shape):
    """A shape beside an arm that points along x, put beside each of the three arms."""
    from shapely.affinity import rotate

    return [rotate(shape, q['arm_first_deg'] + 120 * k, origin=(0, 0)) for k in range(3)]


ROUND = 48  # corners in a quarter of a circle: the outline leaves the circle by less than 0.003 mm
SIDE = 0.8  # mm free beside an arm in the ring, so that a wire of 0.15 mm passes
OPEN = 12.0  # mm, radius of the opening of the ring. The hub turns in it


def screws(q):
    """Middles of the six screws in the rim: three that only close the clamp, then the three that also hold the body."""
    out = []
    for beside in (q['screw_beside_deg'], 60):
        for k in range(3):
            a = math.radians(q['arm_first_deg'] + 120 * k + beside)
            out.append((q['screw_r_mm'] * math.cos(a), q['screw_r_mm'] * math.sin(a)))
    return out


def flats(q):
    """The parts that are cut out of sheet, seen from the ball, with x and y as in the cell: {name: (outline, [(x, y, radius of a hole)])}.

    The arms end under the edges of the ring and of the hub plates. The corners of the thin sheet lie a little further in, so that nothing tears there.
    """
    from shapely.geometry import Point, box
    from shapely.ops import unary_union

    lugs, arms, _ = outline(q)
    b, e, far = q['arm_wide_mm'] / 2, q['arm_beside_mm'], q['arm_mm'] - q['arm_back_mm']
    middle, rim = Point(0, 0).buffer(q['hub_mm'], ROUND), Point(0, 0).buffer(q['body_r_mm'], ROUND)
    soft = lambda p, r: p.buffer(-r, ROUND).buffer(2 * r, ROUND).buffer(-r, ROUND)  # noqa: E731
    gate = lambda more: turned(q, box(0, e - b - SIDE, far + more, e + b + SIDE))  # noqa: E731
    opening = lambda more: soft(unary_union([Point(0, 0).buffer(OPEN, ROUND), *gate(more)]), 0.5)  # noqa: E731
    six = [(*p, 1.7) for p in screws(q)]
    hub = unary_union([middle, *lugs])
    # 0.3 mm behind the edge of the plate, so its inner corner is clamped
    root = turned(q, box(-q['arm_back_mm'] - q['lug_mm'], 0, -q['arm_back_mm'] - 0.3, e + b))
    long = turned(q, box(-q['arm_back_mm'] - q['lug_mm'], e - b, far + 2, e + b))
    star = unary_union([rim.difference(opening(0.6)), middle, *root, *long]).intersection(rim)
    x = q['rest_x_mm']
    return {
        'star': (star, [*six, (0, 0, 1.6)]),
        'hub': (hub, [(0, 0, 1.6)]),
        'ring': (rim.difference(opening(0)), six),
        'strip': (box(x - b, q['rest_from_mm'], x + b, q['rest_to_mm']), [(x, q['rest_screw_mm'], 1.7)]),
    }


# The wires of the gauges and the cores of the cable meet on a small board of laminate, 1.6 mm thick, copper below. Seen from the ball as well
BOARD_R = 12.2
WINDOW = (3.6, -2.6, 9.8, 13.0)  # the free end of the strip and its upper gauge need air
WIRES = (9.0, 2.2)  # hole for the wires of an arm, along the arm and beside it
SECOND = (-2.5, 8.8)  # its other screw
PADS = {
    'E+': (-9.6, -7.0, -6.0, -2.2), 'arm 1': (-5.4, -7.0, -1.8, -2.2), 'arm 2': (-1.2, -7.0, 2.4, -2.2),
    'E-': (-9.6, -1.4, -6.0, 1.2), 'arm 3': (-5.4, -1.4, -1.8, 4.4), 'rest': (-1.2, -1.4, 2.4, 4.4),
}  # fmt: skip


def holes(q):
    """Middles of the three holes for the wires of the arms, in the floor of the body and in the board."""
    from shapely.geometry import Point

    return [p.coords[0] for p in turned(q, Point(*WIRES))]


def board(q):
    """Outline, holes and copper of the small board."""
    from shapely.geometry import Point, box

    edge = Point(0, 0).buffer(BOARD_R, ROUND).difference(box(*WINDOW))
    edge = max(getattr(edge, 'geoms', [edge]), key=lambda p: p.area)
    in_it = [(x, y, 0.8) for x, y in holes(q) if edge.contains(Point(x, y))]
    return edge, [*in_it, (q['rest_x_mm'], q['rest_screw_mm'], 1.7), (*SECOND, 1.7)], {n: box(*p) for n, p in PADS.items()}  # fmt: skip


def tight(q):
    """Smallest slit between parts of the star and what stands beside them, and the largest radius of an arm."""
    from shapely.geometry import Point

    lugs, arms, _ = outline(q)
    middle = Point(0, 0).buffer(q['hub_mm'])
    slit = min(a.distance(middle) for a in arms)
    for i, a in enumerate(arms):
        slit = min([slit] + [a.distance(o) for j in range(3) if j != i for o in (arms[j], lugs[j])])
    F = flats(q)
    slit = min(slit, F['hub'][0].distance(F['ring'][0]))
    return slit, max(math.hypot(*p) for a in arms for p in a.exterior.coords)


def faults(q):
    """What is wrong with the sheet parts: pieces that fall apart, too little metal beside a hole, a gauge that lies on a clamp."""
    from shapely.geometry import Point
    from shapely.ops import unary_union

    F, bad = flats(q), []
    F['board'] = board(q)[:2]
    for n, (p, H) in F.items():
        if p.geom_type != 'Polygon' or not p.is_valid:
            bad.append(f'{n}: falls apart')
        for x, y, r in H:
            if not p.covers(Point(x, y).buffer(r + 0.75)):
                bad.append(f'{n}: less than 0.75 mm beside the hole at {x:.1f} {y:.1f}')
    clamp = unary_union([F['hub'][0], F['ring'][0]])
    for k, g in enumerate(outline(q)[2]):
        if g.distance(clamp) < 0.2:
            bad.append(f'the gauge of arm {k + 1} lies on a clamp')
    edge, H, pads = board(q)
    L = [*pads.values(), *(Point(x, y).buffer(3.0 if r > 1 else r) for x, y, r in H)]
    if any(a.distance(b) < 0.3 for i, a in enumerate(L) for b in L[:i]) or not all(edge.covers(p) for p in pads.values()):  # fmt: skip
        bad.append('board: two of its pads, holes or heads of screws are too close, or a pad hangs over its edge')
    return bad


def dxf(layers):
    """A drawing that every cutting shop reads (DXF R12, mm): {layer: ([outline], [(x, y, radius)])}."""
    t = ['0', 'SECTION', '2', 'ENTITIES']
    n = lambda v: f'{v + 0.0:.4f}'  # noqa: E731
    for name, (shapes, circles) in layers.items():
        for p in shapes:
            for ring in [p.exterior, *p.interiors]:
                t += ['0', 'POLYLINE', '8', name, '66', '1', '70', '1', '10', '0.0', '20', '0.0', '30', '0.0']
                for x, y in list(ring.coords)[:-1]:
                    t += ['0', 'VERTEX', '8', name, '10', n(x), '20', n(y), '30', '0.0']
                t += ['0', 'SEQEND', '8', name]
        for x, y, r in circles:
            t += ['0', 'CIRCLE', '8', name, '10', n(x), '20', n(y), '30', '0.0', '40', n(r)]
    return '\n'.join([*t, '0', 'ENDSEC', '0', 'EOF']) + '\n'


def drawings(q):
    """{file: text} for the shop."""
    out = {}
    for n, (p, H) in flats(q).items():
        layers = {'CUT': ([p], H)}
        if n == 'star':
            layers['GAUGES_DO_NOT_CUT'] = (outline(q)[2], [])
        out[f'parts/{n}.dxf'] = dxf(layers)
    edge, H, pads = board(q)
    out['parts/board.dxf'] = dxf({'CUT': ([edge], H), 'COPPER_BELOW': (list(pads.values()), [])})
    return out


def draw(q):
    F = flats(q)
    path = lambda p: ' '.join('M' + ' L'.join(f'{10 * x:.1f} {-10 * y:.1f}' for x, y in r.coords) + ' Z' for r in [p.exterior, *p.interiors])  # noqa: E731  # fmt: skip
    t = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="-200 -200 400 400" width="640" height="640" font-family="sans-serif">']  # fmt: skip
    t.append('<rect x="-200" y="-200" width="400" height="400" fill="#ffffff"/>')
    for n, fill in (('star', '#5f7d95'), ('ring', '#c9ced6'), ('hub', '#a9b2bd')):
        t.append(f'<path d="{path(F[n][0])}" fill="{fill}" fill-rule="evenodd"/>')
    gauges = outline(q)[2]
    t += [f'<path d="{path(p)}" fill="#e0a030"/>' for p in gauges]
    t.append(f'<path d="{path(F["strip"][0])}" fill="none" stroke="#444444" stroke-width="1.5" stroke-dasharray="6 4"/>')  # fmt: skip
    for x, y, r in F['star'][1]:
        t.append(f'<circle cx="{10 * x:.1f}" cy="{-10 * y:.1f}" r="{10 * r:.0f}" fill="#ffffff" stroke="#444444" stroke-width="2"/>')  # fmt: skip
    for k, p in enumerate(gauges):
        x, y = p.centroid.coords[0]
        t.append(f'<text x="{10 * x:.0f}" y="{-10 * y + 7:.0f}" font-size="20" text-anchor="middle" fill="#222222">{k + 1}</text>')  # fmt: skip
    t.append('</svg>')
    return '\n'.join(t) + '\n'


def test():
    """Small pushes against the beam formulas of the books, and a pushed arm between two walls against its known stretch."""
    q = inputs()
    q |= dict(arm_beside_mm=0.0, arm_back_mm=-3.0, arm_thick_mm=0.3, arm_mm=10.0)
    s = Star(q, 39.0)
    E, I, L = q['steel_MPa'], q['arm_wide_mm'] * 0.3**3 / 12, 10.0
    _, force, _ = s.push((0, 0, 1), 0.001)
    book = 3 * 12 * E * I / L**3 * 0.001
    bad = []
    if abs(force / book - 1) > 0.01:
        bad.append(f'push down {force:.5f} N, book {book:.5f} N')
    v, _, _ = s.push((0, 0, 1), 0.001)
    here = 3 * 0.3 * 0.001 / L**2 * (1 - 2 * q['grid_at_mm'] / L) * q['gauge_factor'] / 2
    if abs(abs(v[0]) / here - 1) > 0.01:
        bad.append(f'strain {v[0]:.3e}, book {here:.3e}')
    # tilt: M = E I (4 a / L + 12 r a / L2 + 12 r2 a / L3) of each arm, with the twist of the arms across
    tilt = 0.001 / 39.0
    arm = E * I * (4 / L + 12 * 3 / L**2 + 12 * 9 / L**3) * tilt
    cross = E / 2.6 * q['arm_wide_mm'] * 0.3**3 / 3 / L * tilt
    _, force, _ = s.push((1, 0, 0), 0.001)
    if abs(force * 39.0 / (1.5 * arm + 1.5 * cross) - 1) > 0.02:
        bad.append(f'tilt {force * 39:.5f} Nmm, book {1.5 * arm + 1.5 * cross:.5f} Nmm')
    # far push: the load of a clamped strip grows with 1 + 0.72 (w / t)^2 when its shape stays the same, a little less in truth
    _, far, _ = s.push((0, 0, 1), 0.15)
    more = far / (book * 150)
    if not 1.10 < more < 1.18 + 0.01:
        bad.append(f'a push of half the thickness needs {more:.3f} times the force of a simple beam')
    for b in bad:
        print('WRONG:', b)
    print('star.py: 4 comparisons with books,', len(bad), 'wrong')
    return not bad


if __name__ == '__main__':
    if '--test' in sys.argv:
        sys.exit(not test())
    q = inputs()
    s = Star(q, 1498.0 - q['star_z_mm'])
    slit, far = tight(q)
    print(f'smallest slit {slit:.2f} mm, arms reach to {far:.1f} mm from the middle')
    print('V/V for 1 um along x, y, z, times a million:')
    print(np.round(s.slope() * 1e3, 3))
    for way in ((1, 0, 0), (0, 1, 0), (0, 0, -1)):
        for a in (0.4, 0.9, 1.2):
            v, f, p = s.push(way, a)
            print(way, f'{a} mm: {f:.2f} N, {p * q["steel_MPa"]:.0f} N/mm2')
    print(f'straight down the steel reaches its limit at {s.breaks_at((0, 0, -1)):.2f} mm')
    for b in faults(q):
        print('WRONG:', b)
    (HERE / 'parts').mkdir(exist_ok=True)
    for n, t in {'star.svg': draw(q), **drawings(q)}.items():
        (HERE / n).write_text(t, encoding='utf-8', newline='\n')
