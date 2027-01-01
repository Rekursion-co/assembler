"""The way of the filament of H-Polymer: from the cartridge on the shelf through extruder, tube and barrel to the nozzle. feeds.py draws with the numbers of this file.
python src/filamentway.py            can a person change the cartridge from the aisle, does the tube reach the head everywhere without a sharp bend and without meeting anything,
                                     is the push strong enough, and does the barrel stay cool. Tries the planted faults too
Coordinates of the machine. In the hall: x = 3500 - y, y = x + 1451, z = z + 465. All bodies are upright boxes, the tube is a bendy rod that lies flat.
"""

import csv, functools, json, math, pathlib, sys

sys.dont_write_bytecode = True
import numpy as np

H = pathlib.Path(__file__).resolve().parents[1]
SHELF = 919.0  # upper side of the shelf behind the aisle
AXIS = 1821.5, 960.0  # y and z of the filament from the spool to the extruder
OUT = 1031.0  # x where the tube leaves the extruder
HOLE, SLOPE, TURN = (
    (1139.0, 1988.0),
    30.0,
    116.0,
)  # hole of the tube in the shelf, how steep it goes down, its direction from above in degrees
GUIDE = 8.0  # mm, outside of the guide where it goes through the shelf
R = 50.0  # mm, bend of the tube above the head
TOP = 833.0  # z where the tube comes out of the bracket above the barrel
UNDER = 892.0  # highest place of the middle of the tube below the ribs of the shelf
HEAD = (1000.0, 2240.0)  # the barrel in the drawing
MOVE = (-49.0, 77.0), (-39.0, 39.0), 71.8  # way of the head in x and y, and its stroke in z
WINDOW = (945.0, 2181.0), (1092.0, 2287.0)  # opening in the lid of the machine
HOOD = (930.0, 2095.0, 864.0), (1127.0, 2297.0, 892.0)  # the hood over it, outside
SLIT = 1040.0, 1118.0  # x of the slit in its front for the tube
LEAST = 40.0  # mm, sharpest bend. Assumed for PTFE 2 x 4 mm. Trial P36 tests it
FRICTION = 0.10, 0.15  # filament in a PTFE tube, assumed: usual and bad
NOZZLE_N = 30.0  # N, push at the nozzle. Assumed, measured in trial P36
GRIP_N = 100.0  # N, what the extruder may be asked for. Its maker prints no figure
CARTRIDGE = (714.0, 1772.5, 923.0), (934.0, 1870.5, 1143.0)  # box of the spool in its place
HANDLE = 28.0  # mm, how far its handle stands out


def rod(A, a, B, b, L, n=60, starts=(0, 0.8, -0.8, 1.6, -1.6)):
    """A bendy tube of length L from A in direction a to B in direction b (rad), lying flat: the shape with the least bending, by Newton's method. Least radius, sum of all bends in degrees, points. None if there is none."""
    h = L / n
    s = (np.arange(n) + 0.5) / n
    D = np.array(B, float) - np.array(A, float)
    K = 2 * np.eye(n) - np.eye(n, k=1) - np.eye(n, k=-1)
    K[0, 0] = K[-1, -1] = 3  # half a piece to each guide
    g = np.zeros(n)
    g[0], g[-1] = 2 * a, 2 * b
    best = None
    for w in starts:
        t = a + (b - a) * s + w * np.sin(2 * np.pi * s) + abs(w) * np.sin(np.pi * s) * 0.5
        m = np.zeros(2)
        for _ in range(60):
            c, z = np.cos(t), np.sin(t)
            J = np.array([-h * z, h * c])
            C = np.array([h * c.sum(), h * z.sum()]) - D
            M = np.block([[K + np.diag(-h * c * m[0] - h * z * m[1]), J.T], [J, np.zeros((2, 2))]])
            d = np.linalg.lstsq(M, -np.concatenate([K @ t - g + J.T @ m, C]), rcond=None)[0]
            f = min(1.0, 0.3 / max(1e-9, np.abs(d[:n]).max()))
            t, m = t + f * d[:n], m + f * d[n:]
            if np.abs(d[:n]).max() < 1e-9:
                break
        else:
            continue
        if np.hypot(*(np.array([h * np.cos(t).sum(), h * np.sin(t).sum()]) - D)) > 0.01:
            continue
        q = np.concatenate([[a], t, [b]])
        k, e = np.abs(np.diff(q)), (np.diff(q) ** 2).sum()
        if best is None or e < best[0]:
            r = k.copy()
            r[0] *= 2
            r[-1] *= 2
            p = np.vstack([[0, 0], np.cumsum(np.column_stack([h * np.cos(t), h * np.sin(t)]), 0)])
            best = e, h / r.max(), math.degrees(k.sum()), np.array(A, float) + p
    return best and best[1:]


def down():
    """Direction of the tube in its guide through the shelf."""
    s, t = math.radians(SLOPE), math.radians(TURN)
    return np.array([math.cos(s) * math.cos(t), math.cos(s) * math.sin(t), -math.sin(s)])


def ends():
    """Where the tube enters its guide on the shelf, 40 mm before the hole, and where it leaves it below."""
    p, d = np.array([*HOLE, SHELF - 1]), down()
    return p - 40 * d, p + 42 * d


def lower(dx, dy, r=R):
    """The tube from below the shelf to the bracket above the barrel, with the head at this place: points every few mm, and the sum of its bends in degrees."""
    e, d = ends()[1], down()
    top = np.array([HEAD[0] + dx, HEAD[1] + dy])
    v = top - e[:2]
    far = float(np.hypot(*v))
    u = v / far
    z = TOP + r
    arc = [[*(top - u * r * (1 - math.cos(a))), TOP + r * math.sin(a)] for a in np.linspace(0, math.pi / 2, 14)]
    way = [
        [*(e[:2] + u * s), z + (e[2] - z) * max(0.0, 1 - s / 40) ** 2] for s in np.linspace(0, far - r, 40)
    ]  # it comes down at a slope and lies level after 40 mm
    side = math.degrees(math.acos(min(1.0, float(u @ (d[:2] / np.hypot(*d[:2]))))))
    return np.array(way + arc[::-1]), 90 + side + SLOPE


def length(P):
    return float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum())


def places(n=3):
    return [(x, y) for x in np.linspace(*MOVE[0], n) for y in np.linspace(*MOVE[1], n)]


@functools.cache
def loop(L):
    """The loop on the shelf, seen from above, with this length of tube between extruder and guide."""
    return rod((OUT, AXIS[0]), 0.0, ends()[0][:2], math.radians(TURN), L)


@functools.cache
def tube():
    """Length of the tube, and the shortest and the longest loop. The loop is shortest when the head is far away and low."""
    need = [length(lower(x, y)[0]) for x, y in places()]
    a = max(need) + MOVE[2]
    first = next(
        (
            L
            for L in range(int(math.dist((OUT, AXIS[0]), ends()[0][:2])) + 6, 700, 4)
            if (q := loop(L)) and q[0] > LEAST
        ),
        None,
    )
    assert first, 'no loop of the tube is soft enough'
    last = first + a - min(need)
    return dict(first=first, last=last, slack=last - first, whole=first + 82 + a + (TOP - 692), far=a, near=min(need))


def bodies():
    """What stands round the printer and moves in it: name, group, low and high corner at the place of the drawing, in machine coordinates. Frame, neighbours and the printer itself."""
    import openings, rails

    g = json.loads((H / 'data/source.json').read_text(encoding='utf-8'))
    EX, GONE = openings.real_bodies(g)
    back = lambda lo, hi: (
        np.array([lo[1] - 1451, 3500 - hi[0], lo[2] - 465]),
        np.array([hi[1] - 1451, 3500 - lo[0], hi[2] - 465]),
    )
    out = []
    for r in openings.frame_rows():
        a = np.array(r[1:4], float)
        out += [(str(r[0]), 'frame', *back(p, q)) for p, q in panel(r[0], a, a + np.array(r[4:7], float))]
    for n in rails.world():
        m = 'N02' if n.startswith('N02') else n
        f = openings.transform(n)
        for p in [p for p in g[m]['parts'] if p['id'] not in GONE.get(m, ())] + EX.get(m, []):
            if p.get('payload'):
                continue
            c, s = np.array(p['centre'], float), np.array(p['size'], float) / 2
            own = n == 'H-Polymer'
            out.append((p['name'], p['group'] if own else n, *(back(*f(c - s, c + s)) if not own else (c - s, c + s))))
    return out


def panel(name, lo, hi):
    """A shelf is a sheet of 2 mm with bars at both ends and ribs between them, not a block (src/lightparts.py)."""
    if 'helf panel' not in name:
        return [(lo, hi)]
    L = [(np.array([*lo[:2], hi[2] - 2]), hi)]
    L += [(lo, np.array([hi[0], lo[1] + 40, hi[2]])), (np.array([lo[0], hi[1] - 40, lo[2]]), hi)]
    x = [lo[0] + (hi[0] - lo[0]) * (i + 1) / 4 for i in range(3)]
    return L + [(np.array([v - 2.5, lo[1] + 40, lo[2]]), np.array([v + 2.5, hi[1] - 40, hi[2]])) for v in x]


def meets(P, r, B, dx=0.0, dy=0.0, dz=0.0, skip=()):
    """Names of the bodies that these points come nearer to than r mm, with the head of the printer at this place."""
    by = {'x': (dx, dy, 0), 'y': (0, dy, 0), 'head': (dx, dy, dz)}
    out = set()
    for n, g, lo, hi in B:
        if any(w in n for w in skip):
            continue
        v = np.array(by.get(g, (0, 0, 0)), float)
        gap = np.maximum(np.maximum(lo + v - P, P - hi - v), 0)
        if (np.hypot(np.hypot(gap[:, 0], gap[:, 1]), gap[:, 2]) < r - 1e-6).any():
            out.add(n)
    return out


def good(h):
    """Is this a hole that holds the tube upright above the barrel?"""
    return (
        h[0] == 'tube'
        and math.dist(h[1:3], HEAD) < 0.1
        and TOP - 3 <= h[3] <= TOP
        and 4.5 <= h[6] <= 5.5
        and h[7] >= 15
    )


def guides():
    """The brackets of the X stage with holes for the tube, as (number, item, role, holes). The numbers change when a joint is added anywhere before them."""
    S = json.loads((H / 'Stages/shapes.json').read_text(encoding='utf-8'))
    A = csv.DictReader(open(H / 'Stages/adapters.csv', encoding='utf-8'))
    L = [
        (r, [h for h in S[r['no']]['holes'] if h[0] == 'tube'])
        for r in A
        if r['axis'] == 'H-Polymer/X1' and r['no'] in S
    ]
    return [(r['no'], r['item'], r['role'], q) for r, q in L if q]


def upright(guide=None):
    """The bracket above the barrel holds the tube upright up to TOP. Without this hole the tube leans over much lower down, and all that follows is wrong."""
    if guide is None:
        guide = [h for *_, q in guides() for h in q]
    return [] if any(good(h) for h in guide) else ['no bracket guides the tube above the barrel']


def through_the_shelf(B, hole=None):
    """Does the slanted guide of the tube fit through its hole, and does it miss the ribs? The hole is the one that the lists of the frame have."""
    bad = []
    if hole is None:
        rows = [r for r in csv.DictReader(open(H / 'Frame/holes.csv', encoding='utf-8')) if r['joint'] == 'UNIT-H-Polymer_F7' and r['kind'] == 'opening']  # fmt: skip
        if len(rows) != 1:
            return ['the shelf has no hole for the tube']
        r = rows[0]
        hole = float(r['y']) - 1451, 3500 - float(r['x']), float(r['dia'])
    d, r = down(), GUIDE / 2
    level = r / math.sin(math.radians(SLOPE)) + 1.0 / math.tan(
        math.radians(SLOPE)
    )  # half the length of the cut, and 1 mm above and below the middle of the sheet
    off = math.dist(hole[:2], HOLE)
    if level + off + 0.5 > hole[2] / 2:
        bad.append(f'the guide needs a hole of {2 * (level + off + 0.5):.1f} mm, there are {hole[2]:g}')
    P = np.array([*HOLE, SHELF - 1]) + np.linspace(3, 42, 20)[:, None] * d
    ribs = [b for b in B if b[0].startswith('Shelf panel') and b[3][2] - b[2][2] > 3]  # bars and ribs, not the sheet
    hit = meets(P, r + 1, ribs)
    return bad + [f'the guide meets a rib of {n}' for n in hit]


def heat(q):
    """Temperature of the barrel in balance: what comes up from the block against what the air takes. The brackets help too, they are not counted."""
    neck = q['k_ti'] * math.pi / 4 * (q['neck_mm'] ** 2 - 2.0**2) / 2.0 / 1000  # W/K over 2 mm of titanium
    gap = 0.035 * (18 * 18 - 38) / 2.0 / 1000  # still air between block and barrel
    out = q['h'] * (4 * 18 * 123.6 - 18 * 69 + q['plate_mm2']) * 1e-6
    return ((neck + gap) * q['block'] + out * q['air']) / (neck + gap + out), (neck + gap) * (q['block'] - q['air'])


HEAT = dict(block=240.0, air=45.0, h=10.0, k_ti=8.5, neck_mm=3.0, plate_mm2=2 * 118 * 69 - 18 * 69)
SOFT = 65.0  # °C, limit at the top of the heat break: PETG gets soft at about 80
FLOOR, EDGE = 923.0, 2120.0  # hall: floor of the aisle, and the side of the aisle towards the shelves
SLIM = 450.0  # mm, room beside the tunnel of N18 in which a person can stand sideways. The first line has no tunnel: inputs/frame_users.csv
AISLE = 1240.0  # mm, its width without the tunnel


def reach(B, box=CARTRIDGE, handle=HANDLE):
    """The way of the cartridge from the aisle to its place, and what a person has there. Returns faults and figures."""
    import openings

    bad = []
    lo, hi = np.array(box[0]), np.array(box[1])
    start = EDGE - 1451 - 250 - (hi[0] - lo[0])  # it is held in front of the shelf, over the aisle
    way = np.array([start, lo[1], lo[2] + 1]), np.array([lo[0] - handle, hi[1], hi[2] + 4])
    whole = np.array([start, lo[1] - 1.5, lo[2] + 1]), np.array([hi[0] - 1, hi[1] + 1.5, hi[2] + 1])
    hit = {n for n, g, a, b in B if (a < whole[1] - 0.01).all() and (b > whole[0] + 0.01).all() and 'F7' not in n}
    if hit:
        bad.append(f'the cartridge meets {sorted(hit)[:3]} on its way in')
    web = sorted(
        (3500 - b[1], 3500 - a[1])
        for n, g, a, b in B
        if 'Nose web' in n and a[2] < hi[2] and b[2] > lo[2] + 20 and abs(3500 - (a[1] + b[1]) / 2 - 1678) < 200
    )
    x0, x1 = 3500 - hi[1], 3500 - lo[1]
    left, right = max((w[1] for w in web if w[1] <= x0 + 1), default=0), min((w[0] for w in web if w[0] >= x1 - 1), default=9e9)  # fmt: skip
    opening = right - left
    if opening - (x1 - x0) < 60:
        bad.append(f'only {opening - (x1 - x0):.0f} mm of room beside the cartridge between the uprights')
    out = lo[0] - handle + 1451 - EDGE
    if not 0 <= out <= 100:
        bad.append(f'the handle stands {out:.0f} mm behind the edge of the aisle')
    high = [lo[2] + 465 - FLOOR, hi[2] + 465 - FLOOR]
    if high[0] < 300 or high[1] > 1600:
        bad.append(f'the cartridge stands {high[0]:.0f} to {high[1]:.0f} mm above the floor of the aisle')
    tun = [r for r in openings.frame_rows() if 'unnel' in str(r[0]) and r[3] > FLOOR]
    side = EDGE - max(
        (r[2] + r[5] for r in tun if r[2] < 1700 and r[1] < x1 and r[1] + r[4] > x0), default=EDGE - AISLE
    )
    if side < SLIM:
        bad.append(f'only {side:.0f} mm beside the tunnel for a person')
    end = max((r[1] + r[4] for r in tun), default=0)
    return bad, dict(
        opening=opening, wide=x1 - x0, high=high, behind=out, beside=side, from_the_end=end - (x0 + x1) / 2
    )


def first_line(beside):
    """The same room in the first line, where the tunnel stands only if N18 or the axis cell does."""
    from first_places import Places

    return AISLE if 'Tunnel divider' in Places().frame_out() else beside


def look(B, heat_=None, box=CARTRIDGE, friction=FRICTION[1], r=R, skip=(), window=WINDOW, hole=None, guide=None):
    """All questions at once: faults and figures."""
    bad, out = reach(B, box)
    B = [b for b in B if (b[2] < (1350, 2400, 1000)).all() and (b[3] > (850, 1650, 780)).all()]  # what is near the tube
    bad += through_the_shelf(B, hole) + upright(guide)
    T = tube()
    out |= T
    # 1 the loop on the shelf
    turn, tight = [], 999.0
    for L in np.linspace(T['first'], T['last'], 5):
        q = loop(L)
        if not q:
            bad.append(f'no shape for the loop with {L:.0f} mm')
            continue
        tight = min(tight, q[0])
        turn.append(q[1])
        P = np.column_stack([q[2], np.linspace(AXIS[1], ends()[0][2], len(q[2]))])
        hit = meets(P[3:-3], 2.5, B, skip=('F7', *skip))
        if hit:
            bad.append(f'the loop of {L:.0f} mm meets {sorted(hit)[:3]}')
    if min(tight, r) < LEAST:
        bad.append(f'the tube bends to a radius of {min(tight, r):.0f} mm')
    # 2 from the shelf to the head
    most = 0.0
    for x, y in places():
        P, deg = lower(x, y, r)
        most = max(most, deg)
        if P[:, 2].max() > UNDER + 0.6 and P[P[:, 1] > HOOD[0][1]][:, 2].max() > UNDER - 3:
            bad.append('the tube is higher than the hood')
        for z in (0.0, -MOVE[2]):
            hit = meets(P[6:-2], 2.5, B, x, y, z, ('F7', *skip))
            if hit:
                bad.append(f'with the head at {x:.0f}, {y:.0f} the tube meets {sorted(hit)[:3]}')
        q = P[(P[:, 2] > 856) & (P[:, 2] < 866)]
        if len(q) and ((q[:, :2] - 2 < window[0]) | (q[:, :2] + 2 > window[1])).any():
            bad.append(f'with the head at {x:.0f}, {y:.0f} the tube rubs on the window of the lid')
        i = int(np.argmin(np.abs(P[:, 1] - HOOD[0][1])))
        if not SLIT[0] + 3 < P[i, 0] < SLIT[1] - 3:
            bad.append(f'with the head at {x:.0f}, {y:.0f} the tube misses the slit of the hood: x {P[i, 0]:.0f}')
    # 3 the push
    deg = max(turn, default=0) + SLOPE + most
    push = [NOZZLE_N * math.exp(f * math.radians(deg)) for f in (FRICTION[0], friction)]
    if push[1] > GRIP_N:
        bad.append(f'the extruder has to push {push[1]:.0f} N')
    hot, watt = heat(HEAT | (heat_ or {}))
    if hot > SOFT:
        bad.append(f'the barrel gets {hot:.0f} degrees')
    return sorted(set(bad)), out | dict(tight=min(tight, r), bends=deg, push=push, hot=hot, watt=watt)


def planted(B):
    """Mistakes that the check has to notice."""
    lid = ('lid', 'fixed', np.array([820, 1950, 858.0]), np.array([1180, 2530, 864.0]))
    bar = ('bracket in the way', 'x', np.array([1005, 2150, 860.0]), np.array([1040, 2190, 900.0]))
    turned = (714.0, 1712.0, 923.0), (812.0, 1932.0, 1143.0)
    C = (
        ('the lid is closed', B + [lid], {}, 'meets'),
        ('a bracket of the head stands in the way of the tube', B + [bar], {}, 'meets'),
        ('the cartridge goes in with its wide side first', B, dict(box=turned), 'meets'),
        ('the cartridge stands on the lowest shelf', B, dict(box=[(a, b, c - 260) for a, b, c in CARTRIDGE]), 'above the floor'),
        ('the head bends the tube over 25 mm', B, dict(r=25.0), 'radius of 25'),
        ('dirty tube', B, dict(friction=0.35), 'push'),
        ('no cooling plate', B, dict(heat_=dict(plate_mm2=0.0)), 'degrees'),
        ('steel neck of the old kind between block and barrel', B, dict(heat_=dict(k_ti=50.0)), 'degrees'),
        ('the bracket has lost its hole for the tube', B, dict(guide=[]), 'guides the tube'),
        ('the hole in the shelf is 16 mm wide', B, dict(hole=(*HOLE, 16.0)), 'needs a hole'),
        ('the window is as small as the hole in the bracket', B, dict(window=((990.0, 2230.0), (1010.0, 2250.0))), 'window'),
    )  # fmt: skip
    return [(n, any(w in t for t in look(b, **k)[0])) for n, b, k, w in C]


def main():
    B = bodies()
    bad, f = look(B)
    P = planted(B)
    bad += [f'planted and not noticed: {n}' for n, ok in P if not ok]
    print(
        f"filament of H-Polymer: cartridge {f['wide']:.0f} mm wide through {f['opening']:.0f} mm, {f['high'][0]:.0f} to {f['high'][1]:.0f} mm above the floor of the aisle, {f['behind']:.0f} mm behind its edge, "
        f"{f['beside']:.0f} mm for a person beside the tunnel, {f['from_the_end']:.0f} mm from its end, {first_line(f['beside']):.0f} mm in the first line | tube {f['whole']:.0f} mm, loop {f['first']:.0f} to {f['last']:.0f} mm, sharpest bend {f['tight']:.0f} mm, {f['bends']:.0f} degrees in all | "
        f"push {f['push'][0]:.0f} N, {f['push'][1]:.0f} N in a bad tube | barrel {f['hot']:.0f} degrees with {f['watt']:.1f} W | planted {len(P)} | wrong {len(bad)}"
    )
    [print('  ', b) for b in bad[:30]]
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
