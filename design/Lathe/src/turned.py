"""Plans every turned part up to 30 mm for the lathe cell and says of all others why not. Writes data/turned.csv and data/turned.json.

python design/Lathe/src/turned.py [--check | --test | --what-if]. It takes the shapes of features.py, splits the work into two sides, chooses tools,
depth and feed from what verify/ found for the cell (inputs/turned.csv), and lets design/Control/turn.py make the moves, the same ones
that the program of the cell makes again. Then every list is played: the contour that the tools leave is computed from the moves and the
drawn tools and compared with the drawing, and the tools must not meet the work, the collet or the cell. --check: are the files old?
--test plants faults. --what-if counts what small changes would let in. Nothing has been cut yet: all of this is calculated.
"""

import csv
import json
import math
import pathlib
import random
import sys
from collections import Counter

import numpy as np

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
DESIGN = HOME.parent
for d in (DESIGN / 'src', DESIGN / 'Control', HOME / 'src'):
    sys.path.insert(0, str(d))
from program import BACK, OFF, WHEEL, cell, large  # noqa: E402, I001  first, because each cell has a file of this name
import cellclash  # noqa: E402
import features  # noqa: E402
import turn  # noqa: E402

P = {r['name']: float(r['value']) for n in ('process', 'turned') for r in features.rows(f'Lathe/inputs/{n}.csv')}
AXES = {r['axis']: r for r in features.rows('Lathe/data/axes.csv')}
YOUNG = dict(steel=206e3, alu=70e3, pom=2.8e3, brass=100e3, bronze=105e3, copper=120e3)
WORD = dict(alu='aluminium', pom='POM')
BARS = (3, 4, 5, 6, 8, 10, 12, 14, 15, 16, 18, 20, 22, 24, 25, 26, 28, 30)
BORING = (8, 5.0), (6, 3.75), (4, 2.5)  # bar, and the tip from its middle: half of the narrowest bore
TOP = 3000  # turns a minute of the work
SEEN = 0.02


class No(Exception):
    """Why the cell does not make a part."""


def geometry():
    """The places of the cell that turn.py needs, from the drawing of the cell."""
    c = cell
    place = lambda i: -60.0 * i if i <= 3 else 360.0 - 60.0 * i
    return dict(nut=c.XN + 3, z0=c.PX + c.TOOL_X, x0=c.YC - c.TOOL_Y - c.PY, reach=c.REACH, axial=c.DRILL, safe=0.0, back=BACK, fixed={'Lathe/Rest': OFF, 'Lathe/Tail': 0.0, 'Lathe/B': 0.0}, place={n: place(i) for i, n in enumerate(c.STATIONS)})  # fmt: skip


G = geometry()


# --- what the cell can hold ---
def press(m):
    return P['press_steel'] if m == 'steel' else P['press_alu'] if m == 'alu' else P['press_pom'] if m == 'pom' else P['press_soft']  # fmt: skip


def speed(m):
    return P['speed_steel'] if m == 'steel' else P['speed_alu'] if m == 'alu' else P['speed_pom'] if m == 'pom' else P['speed_soft']  # fmt: skip


def kept(m, d, inner, _known={}):
    """Error of a measured and corrected diameter, 999 of 1000, in mm. Two equal last cuts, a size typed by a person between them."""
    key = m, d, inner
    if key not in _known:
        dice = random.Random(7)
        flat = lambda a: dice.uniform(-a, a)
        push = 2 * press(m) * P['last_mm'] * P['last_feed_mm'] * 1.125 / (P['machine_give'] * 1000)
        warm = P['warm_part_K'] * dict(steel=11.7e-6, alu=23e-6, pom=110e-6).get(m, 18e-6) * d
        gauge = P['bore_gauge_mm' if inner else 'micrometer_mm']
        v = sorted(abs(flat(gauge) + 2 * flat(P['slide_mm']) + flat(P['force_part']) * push + flat(warm)) for _ in range(20000))  # fmt: skip
        _known[key] = v[len(v) * 999 // 1000]
    return _known[key]


def calm(m, steps, out):
    """Depth of cut for a bar that stands out, and how far the last cut bends it. steps: (length, radius outside, inside) from its end."""
    bend, z = 0.0, 0.0
    for long, r, ri in steps:
        a, b = z, min(z + long, out)
        if b > a:
            bend += (b**3 - a**3) / 3 / (YOUNG[m] * math.pi / 4 * (r**4 - ri**4))
        z += long
    give = 1 / (bend + 1 / (P['machine_give'] * 1000)) / 1000  # N/um
    most = P['calm_mm'] * give / P['calm_give'] * P['press_steel'] / press(m) / P['reserve']
    last = 2 * press(m) * P['last_mm'] * P['last_feed_mm'] * 1.125 / give
    if last > P['give_um'] or most < 0.1:
        raise No(f'too thin for its length: it gives way by {last:.0f} um under the last cut, and a centre hole for the tail is not on the drawing')  # fmt: skip
    return round(min(most, P['cut_steel_mm'] if m == 'steel' else P['cut_alu_mm']), 2)


def turns(m, r, v=None):
    return min(round((v or speed(m)) * 1000 / (2 * math.pi * max(r, 0.5)), -1), TOP)


# --- one part ---
def flip(p):
    L = p['long']
    f = lambda S: [q | dict(a=round(L - q['b'], 4), b=round(L - q['a'], 4)) | (dict(way=-q['way']) if 'way' in q else {}) for q in reversed(S)]  # fmt: skip
    return p | dict(outer=f(p['outer']), inner=f(p['inner']))


def middle(q):
    """The radius to aim at: the middle of the fit."""
    f = q['fit']
    return q['d'] / 2 + ((f['low'] + f['high']) / 4 if f and f['low'] is not None else 0.0)


def fits(q, m, inner):
    f = q['fit']
    if not f:
        return False
    if f['low'] is None:
        raise No(f"no limits are written for {f['fit']} on Ø{q['d']:g}")
    half, own = (f['high'] - f['low']) / 2, kept(m, q['d'], inner)
    if own > half + 1e-6:
        raise No(f"Ø{q['d']:g} {f['fit']} allows {half * 1000:.1f} um either way, the cell keeps {own * 1000:.1f} um")
    return True


def look(p):
    """Everything that rules a part out before anybody plans it."""
    if p['form'] in ('plate', 'sheet'):
        raise No('flat part, the laser of the mill cell or a shop cuts it')
    if p['d'] > P['slug_mm']:
        raise No(f"thicker than {P['slug_mm']:g} mm")
    if p['other']:
        raise No('; '.join(sorted(set(p['other']))))
    for q in p['outer'] + p['inner']:
        if q['note'] and q['note'] != 'cone':
            raise No(f"Ø{q['d']:g} {q['note']}")
    if p['metal'] not in YOUNG:
        raise No(f"{p['metal']} is not turned in the cell")
    if p['d'] < 3:
        raise No('thinner than the smallest collet, 3 mm')


def blank(p):
    """The bar, and whether its skin stays."""
    D = p['d']
    if p.get('tube') or any(q.get('stock') for q in p['inner']):
        return D, True
    turned = [q for q in p['outer'] if not q.get('stock')]
    thick = [q for q in p['outer'] if q['d'] >= D - 0.005]
    near = any(0 <= D - q['d'] < 0.1 and q not in thick for q in turned) or any(q in thick for q in turned)
    if not near:
        return D, True
    b = p.get('bar', 0)
    if thick[0]['fit'] is None and 0 <= b - D <= (0.1 if D <= 6 else 0.2) + 1e-9:
        return b, True  # a general tolerance: the skin of the bar is good enough
    b = b if b >= D + 0.6 else next((x for x in BARS if x >= D + 0.6), None)
    if b is None or b > P['slug_mm']:
        raise No(f"Ø{D:g} needs a thicker bar than the largest collet holds, {P['slug_mm']:g} mm")
    return b, False


def hill(S, D):
    """First and last section of the greatest diameter. The outside must rise to it and fall behind it."""
    at = [i for i, q in enumerate(S) if q['d'] >= D - 0.1]
    a, b = at[0], at[-1]
    d = [q['d'] for q in S]
    if len(at) != b - a + 1 or d[:a] != sorted(d[:a]) or d[b + 1 :] != sorted(d[b + 1 :], reverse=True):
        raise No('a groove between two shoulders, no tool of the turret gets in')
    return a, b


def line(S, skin, end, thin):
    """The outside from the end inwards: sections to turn, with their edges broken."""
    out, r = [], None
    for i, q in enumerate(S):
        new = middle(q)
        c = min(0.5 if i == 0 else 0.2, (q['b'] - q['a']) / 4, thin / 3)
        c = 0.0 if r is not None and new - r < 0.3 else round(c, 3)
        out += [(q['a'], new - c)] + ([(round(q['a'] + c, 4), new)] if c else [])
        r = new
        out.append((q['b'], new))
    if skin is not None:
        c = round(min(0.5 if r is None else 0.2, (end - 0.0) / 4 if r is None else 0.2, thin / 3), 3)
        z = S[-1]['b'] if S else 0.0
        out += [(z, skin - c), (z + c, skin)]
    out = [q for i, q in enumerate(out) if i == 0 or q != out[i - 1]]
    return [[round(z, 4), round(r, 4)] for z, r in out]


def holes(S, m, long, beyond, tools, other=None):
    """Drill, reamer, boring bar and countersink for the holes that open to this end. S: from the end inwards, each one narrower.
    other: width of the hole from the other end that this one meets."""
    ops, soft = [], m != 'steel'
    top = P['drill_soft'] if soft else P['drill_mm']
    last = S[-1]
    through = last['b'] > long - SEEN
    name = lambda t: tools.append(t) or t
    wide = [q for q in S if q['note'] != 'cone' and (q['d'] > top + 1e-6 or q['fit'] and q['d'] > 8)]
    feed = lambda d: round(min(P['feed_drill'] * d, P['feed_mm']), 4)
    v = lambda d: min(P['speed_drill'] if not soft else speed(m), 60 * P['drill_watts'] / (press(m) * d / 4 * feed(d)))  # no faster than its coolant allows

    def drill(d, z, flat, cone=True):
        if z / d > P['drill_deep']:
            raise No(f'a hole of {d:g} mm, {z:g} mm deep: too deep for a drill')
        ops.append(dict(do='drill', d=round(d, 3), z=round(z, 3), n=feed(d), rpm=turns(m, d / 2, v(d)), peck=round(P['peck'] * d, 2), tool=name(f"{'flat ' * flat}drill {d:g}")))  # fmt: skip

    have = None  # width of the hole that is already there, at the depth of the next one
    for i in range(len(S) - 1, -1, -1):
        q = S[i]
        if q in wide or q['note'] == 'cone':
            continue
        flat = i < len(S) - 1 and S[i + 1]['note'] != 'cone' or q is last and other is not None and q['d'] > other
        z = q['b'] + (0.0 if flat else 0.3 * q['d'] + (beyond if q is last and through else 0.5 * (other is not None)))
        if q['fit']:
            fits_ = q['fit']['fit']
            if fits_ != 'H7' or q['d'] != round(q['d']):
                raise No(f"no reamer for Ø{q['d']:g} {fits_}")
            if not (q is last and through):
                raise No(f"a reamer does not finish the bottom of Ø{q['d']:g} {fits_}")
            drill(q['d'] - P['ream_left'], z + P['ream_tip'], False)
            ops.append(dict(do='ream', d=round(2 * middle(q), 4), z=round(q['b'] + beyond + P['ream_tip'], 3), n=P['feed_ream'], rpm=turns(m, q['d'] / 2, P['speed_ream']), tool=name(f"reamer {q['d']:g} H7")))  # fmt: skip
        else:
            drill(q['d'], z, flat)
        have = q['d']
    if wide:
        w = wide[-1]
        deep = w['b'] + (beyond if w is last and through else 0.0)
        least_ = min(2 * middle(q) for q in wide)
        pilot = min(top, math.floor(2 * (least_ - 0.5)) / 2)
        choice = [(b, e) for b, e in BORING if 35 * (b / 8) ** (4 / 3) >= deep + 3]
        more = 10.0 if soft or least_ < 10.6 else 10.0
        fit_ = lambda hole: next(((b, e) for b, e in choice if 2 * e <= hole + 1e-6), None)
        if not choice:
            raise No(f"a bore of {w['d']:g} mm, {deep:g} mm deep: the boring bar would chatter")
        steps = [have] if have and fit_(have) else [pilot] if fit_(pilot) else [pilot, more] if least_ >= more + 0.5 else []  # fmt: skip
        if not steps or not fit_(steps[-1]):
            raise No(
                f"a bore of {w['d']:g} mm, {deep:g} mm deep: no boring bar goes into the drilled hole and stays calm"
            )
        flat = not (w is last and through)
        if steps != [have]:
            for d in steps:
                drill(d, deep - 0.1 if flat else deep + 0.3 * d, flat)
        bar, tip = fit_(steps[-1])
        L, r = [], None
        for q in wide:
            new = middle(q)
            if not L:
                L.append((0.0, new + 0.3))
                L.append((0.3, new))
            else:
                L.append((q['a'], new))
            L.append((q['b'] if q is not w else round(deep, 3), new))
        f = [q for q in wide if q['fit'] and fits(q, m, True)]
        stiff = P['bar_calm_mm'] * P['press_steel'] / press(m) / P['reserve']
        o = dict(do='bore', bar=bar, least=tip, line=[[round(a, 4), round(b, 4)] for a, b in L], r0=steps[-1] / 2, cut=round(min(stiff, P['bore_cut_mm'] if m == 'steel' else 0.4), 2), n=P['feed_mm'], n_last=P['last_feed_mm'], last=P['last_mm'], through=not flat, rpm=turns(m, max(middle(q) for q in wide)), tool=name(f'boring bar {bar}'), deep=round(deep, 3))  # fmt: skip
        if f:
            o |= dict(fit=True, sizes=[[q['d'], round(2 * middle(q), 4)] for q in f])
        ops.append(o)
    for q in S:
        if q['note'] == 'cone':
            if q is not S[0] and q['a'] > SEEN or q.get('way', 1) < 0:
                raise No('a countersink that opens into the part')
            ops.append(dict(do='sink', d=q['d1'], z=round(q['d1'] / 2, 3), n=0.05, rpm=turns(m, q['d1'] / 2, P['speed_drill'] / 2), tool=name('countersink of 90 degrees')))  # fmt: skip
    return ops


def runs(S, L):
    """The holes that open to the near end and get narrower, and those that open to the far end."""

    def first(S):
        out, at = [], 0.0
        for q in S:
            wide = q.get('d1', q['d'])
            if abs(q['a'] - at) > SEEN or out and wide > out[-1]['d'] + 1e-6:
                break
            out.append(q)
            at = q['b']
        return out

    near = first(S)
    back = [q | dict(a=round(L - q['b'], 4), b=round(L - q['a'], 4)) | (dict(way=-q['way']) if 'way' in q else {}) for q in reversed(S[len(near) :])]  # fmt: skip
    far = first(back)
    if len(near) + len(far) != len(S):
        raise No('a hole that is wider inside than at both ends')
    return near, far


def plan(p):
    """Both sides of a part in this position, or the reason why not."""
    m, L, S = p['metal'], p['long'], p['outer']
    D = p['d']
    bar, skin = blank(p)
    tube = 2 * min(q['d'] for q in p['inner']) / 4 if any(q.get('stock') for q in p['inner']) else 0.0
    a, b = hill(S, D)
    if not skin and any(q['fit'] and q['fit']['low'] is None for q in S if not q.get('stock')):
        raise No('a fit without limits')
    near, far = runs([q for q in p['inner'] if not q.get('stock')], L)
    meet = bool(near and far) and abs(near[-1]['b'] + far[-1]['b'] - L) < SEEN
    if near and far and not meet and near[-1]['b'] + far[-1]['b'] + 0.3 * (near[-1]['d'] + far[-1]['d']) > L - 0.5:
        raise No('the points of two drills would meet inside')
    wall = lambda q: min((q['d'] / 2 - h.get('d1', h['d']) / 2 for h in p['inner'] if h['a'] < q['b'] and h['b'] > q['a']), default=q['d'] / 2)  # fmt: skip
    if min(wall(q) for q in S) < P['wall_mm']:
        raise No(f'a wall of {min(wall(q) for q in S):.2f} mm is too thin for the collet')
    raw, sides, tools = P['raw_mm'], [], []
    # first side: everything up to the end of the thickest piece, or up to its skin
    turned = S[:a] if skin else S[: b + 1]
    full = b == len(S) - 1
    thin = wall(S[0])
    one = line(turned, bar / 2 if skin else None, S[a]['b'] - S[a]['a'], thin)
    if not skin and full:
        one[-1][0] = round(L + 0.5, 4)
    out = math.ceil(max(one[-1][0], 1.0) + 2)
    solid = [(q['b'] - q['a'], middle(q), 0.0) for q in turned] + [(9e9, bar / 2, 0.0)]
    r0 = bar / 2
    sizes = lambda T: [[q['d'], round(2 * middle(q), 4)] for q in T if q['fit'] and fits(q, m, False)]
    f = sizes(turned)
    base = dict(do='turn', raw=raw, r0=r0, last=P['last_mm'], n=P['feed_mm'], n_last=P['last_feed_mm'], rpm=turns(m, r0), tool='turning tool')  # fmt: skip
    o = base | dict(line=one, cut=calm(m, solid, out), hollow=tube)
    ops = [o | (dict(fit=True, sizes=f) if f else {})]
    short = L + raw - out < P['grip_mm']
    long_ = round(out + raw + P['grip_mm'] if short else L + 2 * raw, 1)
    if bar > P['bore_mm'] and long_ > P['slug_long_mm']:
        raise No(
            f"a bar of {bar:g} mm does not go through the spindle, and {long_:g} mm is too long to put in from the front"
        )
    kit = []
    if near:
        ops += holes(near, m, L, raw + 0.5 if near[-1]['b'] > L - SEEN else 0.0, kit, far[-1]['d'] if meet else None)
    sides.append(dict(out=float(out), raw=raw, ops=ops, tools=kit))
    # second side
    q = p | dict(outer=S)
    T = flip(q)['outer'][: len(S) - 1 - b]
    top = middle(S[b])
    deep = L - S[b]['b']
    end2 = far[0]['d'] if far else near[-1]['d'] if near and near[-1]['b'] > L - SEEN else 0.0
    two = line(T, top if not skin else bar / 2, S[b]['b'] - S[b]['a'], wall(S[-1]))
    kit = []
    ops = holes(far, m, L, raw, kit, near[-1]['d'] if meet else None) if far else []
    need = P['grip_round_mm'] if T or any(o['do'] == 'bore' for o in ops) else P['grip_face_mm']
    front = round(two[-1][0] + 0.5, 3)
    grips = [(S[b]['b'] - S[a]['a'] - (front - deep), front, S[b]['d'])]
    grips += [(S[j]['b'] - S[j]['a'], round(L - S[j]['b'], 3), S[j]['d']) for j in range(a - 1, -1, -1)]
    held = next((g for g in grips if g[0] >= need - 1e-6 and g[2] >= 3), None)
    if held is None:
        raise No(f'only {max(g[0] for g in grips):.1f} mm to hold it for the other side, {need:g} are needed')
    f = sizes(T)
    rest = [(q['b'] - q['a'], middle(q), min(q['d'], end2) / 2 if end2 < q['d'] else 0.0) for q in flip(p)['outer']]
    o = base | dict(line=two, cut=calm(m, rest, held[1]), hollow=max(tube, (near[-1]['d'] / 2 if near and near[-1]['b'] > L - SEEN else 0.0)))  # fmt: skip
    ops = [o | (dict(fit=True, sizes=f) if f else {})] + ops
    sides.append(dict(out=held[1], raw=raw, ops=ops, tools=kit))
    for s in sides:
        s['tools'] = list(dict.fromkeys(s['tools']))
        if len(s['tools']) > 2:
            raise No(
                f"{len(s['tools'])} tools for holes on one side ({', '.join(s['tools'])}), the turret has two sleeves"
            )
        for o in s['ops']:
            stations(o, s['tools'])
    words(p, sides, bar, long_, short, held)
    return dict(name=p['name'], bar=bar, blank=long_, sides=sides, check=checks(p, sides), ask='Take {work} out of the machine' + by_hand(p))  # fmt: skip


def checks(p, sides):
    """Every fit is measured once more at the end: [words, least, most, number of the last cut that made it, or -1 for a reamer]."""
    cuts = [o for s in sides for o in s['ops'] if o.get('fit')]
    out = []
    for side, do in (('outer', 'turn'), ('inner', 'bore')):
        for q in p[side]:
            f = q['fit']
            if f and f['low'] is not None and not q.get('stock'):
                me = [q['d'], round(2 * middle(q), 4)]
                cut = next((i for i, o in enumerate(cuts) if o['do'] == do and me in o['sizes']), -1)
                out.append([f"Ø{q['d']:g} {f['fit']}", round(q['d'] + f['low'], 4), round(q['d'] + f['high'], 4), cut])
    return out


def stations(o, tools):
    """Where a tool sits, how long it stands out, and its feed in mm/s."""
    o['feed'] = round(o.pop('n') * o['rpm'] / 60, 4)
    if 'n_last' in o:
        o['last_feed'] = round(o.pop('n_last') * o['rpm'] / 60, 4)
    if o['do'] == 'turn':
        o |= dict(at='turn', tip=-23.0)
        return
    o['at'] = 'bore' if o['do'] == 'bore' or tools.index(o['tool']) and 'boring' not in tools[1] else 'drill'
    if o['do'] != 'bore' and o['at'] == 'drill' and tools.index(o['tool']) and 'boring' in tools[1]:
        o['at'] = 'drill'
    free = max(o.get('deep', o.get('z')) + (3 if o['do'] == 'bore' else 5), 10.0)
    o['tip'] = -(cell.DRILL + round(free, 2))


def by_hand(p):
    """What stays for a person after both sides."""
    t = [q['thread'] for q in p['inner'] if q['thread']]
    u = [q['thread'] for q in p['outer'] if q['thread']]
    out = [f'cut {n} x {k}' for k, n in Counter(t).items()] and [', '.join(f'{k} ({n})' for k, n in Counter(t).items()) + ' with a tap']  # fmt: skip
    out += [', '.join(f'{k} ({n})' for k, n in Counter(u).items()) + ' with a die'] if u else []
    return ('. By hand: ' + ' and '.join(out) if out else '') + ', break the sharp edges and measure it'


def words(p, sides, bar, long_, short, held):
    """The sentences that a person reads at each visit."""
    m = WORD.get(p['metal'], p['metal'])
    L = p['long']
    kit = lambda s: ('. Tools: turning tool' + ''.join(f", {o['tool']} at {o['at']}, {-cell.DRILL - o['tip']:.0f} mm free" for o in {o['tool']: o for o in s['ops'] if o['do'] != 'turn'}.values()))  # fmt: skip
    a, b = sides
    a['ask'] = f"Put {'the tube' if any(q.get('stock') for q in p['inner']) else f'a bar of {m}'} Ø{bar:g}, {long_:g} mm long, into the collet so that {a['out'] + a['raw']:g} mm stand out of the nut by the gauge block" + kit(a)  # fmt: skip
    saw = f"Saw {'{work}'} off at {L + a['raw']:g} mm, turn it round" if short else "Turn {work} round"
    b['ask'] = f"{saw} and hold it on Ø{held[2]:g}, {held[0]:.1f} mm deep{' with the plug behind it' if held[0] < P['grip_mm'] else ''}, so that {b['out'] + b['raw']:g} mm stand out" + kit(b)  # fmt: skip
    for s in sides:
        for o in s['ops']:
            if o.get('fit'):
                extra = 2 * o['last'] * (1 if o['do'] == 'turn' else -1)
                d, size = max(o['sizes'])
                o['size'] = round(size + extra, 4)
                o['of'] = f"Ø{d:g} {'inside' if o['do'] == 'bore' else 'outside'}"
                o['ask'] = f"Measure {o['of']}: it should have {o['size']:.3f} mm now"


def seconds(rows_):
    """Time of the cell for a list: the ways, and the turret."""
    t = 0.0
    for r in rows_:
        if r[8]:
            t += turn.Turning(r[8]).seconds
        elif r[3]:
            t += 4.0
    return t


def people(p, q):
    n = sum(bool(o.get('fit')) for s in q['sides'] for o in s['ops'])
    kit = sum(len(s['tools']) for s in q['sides'])
    cut = sum(bool(h['thread']) for h in p['inner'] + p['outer'])
    saw = 'Saw' in q['sides'][1]['ask']
    return P['load_min'] + P['turn_over_min'] + saw * P['saw_min'] + n * P['measure_min'] + kit * P['tool_min'] + cut * P['hand_min']  # fmt: skip


def best(p):
    """The quicker of both positions. The reason counts of the one that the drawing puts first."""
    look(p)
    why, got = [], []
    for k in (0, 1) if p['first'] != 'high' else (1, 0):
        q = flip(p) if k else p
        try:
            got.append((q, plan(q)))
        except No as e:
            why.append(str(e))
    if not got:
        raise No(why[0])
    time = lambda g: seconds(turn.rows(G, g[1])) + 60 * people(*g)
    q, best_ = min(got, key=time)
    return q, best_


# --- the proof: what the tools really leave, from the moves and the drawn tools ---
GRID = 0.05
CELL = None


def drawn_cell(tools=()):
    """The cell with the tools of one side in its two sleeves."""
    global CELL
    CELL = CELL or cellclash.Cell('Lathe')
    c = CELL
    by = dict(c.by)
    for o in tools:
        if o['do'] == 'turn':
            continue
        old = c.by[f"Tool {o['at']}"]
        sleeve = max((q for q in old.add if q.rod), key=lambda q: q.r)
        x = max(
            old.hi[0] - 70.0 * 0 - 20.0, sleeve.lo[0] + 50.0
        )  # middle of the disc: the sleeve stands out 50 mm to the work
        y, z = sleeve.a[1:]
        r = o['bar'] / 2 if o['do'] == 'bore' else min(o['d'], 10.0) / 2
        by[old.name] = cellclash.Body(old.name, old.group, [sleeve, cellclash.Shape('rod', (x + o['tip'], y, z), (sleeve.lo[0], y, z), r)], [])  # fmt: skip
    return c, by


def tip_of(c, by, o):
    """The cutting point of a tool as drawn, at the places of all axes at home."""
    b = by[f"Tool {o['at']}"]
    a = c.axes[c.number['Turret']]
    if o['do'] == 'turn':  # the last piece of the holder that carries the insert: its left side at the full reach
        q = min(b.add, key=lambda q: q.r)
        far = max((q.a, q.b), key=lambda p: np.hypot(p[1] - a.at[1], p[2] - a.at[2]))
        return far - np.array([q.r, 0, 0])
    q = min(b.add, key=lambda q: q.lo[0])
    p = min((q.a, q.b), key=lambda p: p[0]).copy()
    if o['do'] == 'bore':  # its point looks to the middle of the disc
        way = np.array([0.0, a.at[1] - p[1], a.at[2] - p[2]])
        p += way / np.linalg.norm(way) * o['least']
    return p


def rings(on):
    """Neighbouring places that are true: from, to."""
    e = np.flatnonzero(np.diff(np.concatenate([[0], on.astype(int), [0]])))
    return list(zip(e[::2], e[1::2]))


class Work:
    """The part as rings: radius outside and inside in each place, z from the finished end of the side that is being worked on."""

    def __init__(s, bar, inner, long, raw):
        s.n = round(long / GRID)
        s.out, s.inn = np.full(s.n, bar / 2), np.full(s.n, inner)
        s.shift, s.bad = raw, []

    def at(s, z):
        return int(round((z + s.shift) / GRID))

    def say(s, text):
        if text not in s.bad and len(s.bad) < 6:
            s.bad.append(text)

    def turn_over(s, long, raw=None):
        """The person saws if there is more, and puts the other end to the tools. Without raw nothing is sawn off."""
        keep = s.n if raw is None else min(s.at(long + raw), s.n)
        s.out, s.inn = s.out[:keep][::-1].copy(), s.inn[:keep][::-1].copy()
        s.n, s.shift = keep, keep * GRID - s.shift - long

    def cut(s, o, a, b, fast, spins):
        """One straight piece of the way of a tool, from the place a to the place b, each as (z, r)."""
        if o['do'] not in ('turn', 'bore'):
            if min(abs(a[1]), abs(b[1])) > 0.01:
                return  # it goes past, beside the work
            if abs(a[1] - b[1]) > 0.01 and b[0] + s.shift > 0:
                s.say(f"{o['tool']} goes across the work")
            return s.sink(o, max(a[0], b[0]), fast, spins)
        way = (
            1 if o['do'] == 'turn' else -1
        )  # inside everything is the other way round: away from the middle is into the steel
        R = s.out if way == 1 else s.inn
        if abs(b[0] - a[0]) >= abs(b[1] - a[1]):  # along the work: as deep as the steel stands over the point
            i, k = sorted((s.at(a[0]), s.at(b[0])))
            i, k = max(i, 0), min(k, s.n)
            if k <= i:
                return
            z = (np.arange(i, k) + 0.5) * GRID - s.shift
            r = np.clip(a[1] + (b[1] - a[1]) * (z - a[0]) / (b[0] - a[0]), 0.0, None)
            on = (way * (R[i:k] - r) > 1e-6) & (s.out[i:k] > s.inn[i:k] + 1e-9)
            # the depth counts across the way of the tool: a chamfer of 0.45 mm in one go is a cut of 0.32 mm
            over = way * (R[i:k] - r) * on * abs(b[0] - a[0]) / math.dist(a, b)
            # a ring that is only as wide as the last cut leaves on a shoulder is a thin chip, however high it stands
            chip = max((min(over[u:v].max(), GRID * (v - u)) for u, v in rings(over > o['cut'] + 0.02)), default=min(float(over.max()), o['cut']) if on.any() else 0.0)  # fmt: skip
        else:  # across: as thick as the steel stands to the free end
            k = min(s.at(b[0]), s.n)
            i = max(k - round(6 / GRID), 0)
            if k <= i:
                return
            r = np.full(k - i, max(min(a[1], b[1]) if way == 1 else max(a[1], b[1]), 0.0))
            on = (way * (R[i:k] - r) > 1e-6) & (s.out[i:k] > s.inn[i:k] + 1e-9)
            off = np.flatnonzero(~on)
            thick = GRID * (len(on) - 1 - (off[-1] if len(off) else -1)) if on.any() and on[-1] else 0.0
            chip = min(thick * abs(b[1] - a[1]) / math.dist(a, b), float((way * (R[i:k] - r)).max()))
        if on.any():
            s.rules(chip, o, fast, spins)
            R[i:k] = np.where(on, r, R[i:k])
            s.out[i:k] = np.maximum(s.out[i:k], s.inn[i:k])

    def sink(s, o, z, fast, spins):
        """A tool in the middle: everything up to its point is as wide as it is."""
        i, kind = min(s.at(z), s.n), o['do']
        if i <= 0:
            return
        R = np.full(i, o['d'] / 2)
        depth = z - (np.arange(i) + 0.5) * GRID + s.shift
        if kind == 'drill' and not o['tool'].startswith('flat'):
            R = np.minimum(R, depth / 0.6)
        if kind == 'sink':
            R = np.minimum(R, depth)
        if kind == 'ream':
            R = np.minimum(R, o['d'] / 2 - 0.1 + depth * 0.1 / P['ream_tip'])
        on = (s.inn[:i] < R - 1e-6) & (s.out[:i] > s.inn[:i])
        if on.any():
            if fast:
                s.say(f"{o['tool']}: a fast move goes through the work")
            if not spins:
                s.say(f"{o['tool']} cuts and the work does not turn")
            if kind == 'ream' and (R[on] - s.inn[:i][on]).max() > P['ream_left'] / 2 + 0.01:
                s.say(f"{o['tool']}: more to cut than a reamer takes")
            s.inn[:i] = np.where(on, R, s.inn[:i])

    def rules(s, chip, o, fast, spins):
        if fast and chip > 0.011:
            s.say(f"{o['tool']}: a fast move goes through the work")
        if not spins:
            s.say(f"{o['tool']} cuts and the work does not turn")
        if chip > o['cut'] + GRID + 0.02:
            s.say(f"{o['tool']}: a chip of {chip:.2f} mm, {o['cut']} are calm")


def leaves(p, q, rows_, left=None):
    """Plays the ways of both sides and gives what is wrong with the part that comes out. left: gets the work after each way."""
    near = Work(q['bar'], q['sides'][0]['ops'][0]['hollow'], q['blank'], q['sides'][0]['raw'])
    side, k, w = -1, -1, near
    turret, typed = 0.0, False
    for nr, r in enumerate(rows_):
        if r[2] in ('bar in the collet', 'other end into the collet'):
            side += 1
            if side:
                w.turn_over(p['long'], q['sides'][1]['raw'])
            ops = {
                n: o for o in q['sides'][side]['ops'] for n in (turn.NAMES[o['do']], turn.NAMES[o['do']] + ' to size')
            }
            todo = iter(q['sides'][side]['ops'])
        turret = r[3].get(turn.TURRET, turret)
        if r[2].endswith('to the work'):
            o = next(todo)
            c, by = drawn_cell([o])
            tip, ax = tip_of(c, by, o), c.axes
        typed |= r[2] == 'measured by hand'
        if not r[8]:
            continue
        last = r[2].endswith('to size')
        if last and not typed:
            w.say(f"{o['tool']}: the last cut comes and nobody has measured")
        typed = typed and not last
        t = turn.Turning(r[8])
        # the point of the tool for the places of the axes: turned by the turret first, then moved
        a = ax[c.number['Turret']]
        m, v = cellclash.turned(a.way, a.at, turret)
        p0 = m @ tip + v
        X = [(z + p0[0], x + p0[1]) for z, x in r[8]['points']]
        if abs(p0[2] - cell.ZC) > 0.01:
            w.say(f"{o['tool']} does not stand at the height of the middle")
        end = cell.XN + 3 + q['sides'][side]['out']
        L = [(end - x, cell.YC - y) for x, y in X]
        rpm = r[8]['spin'][1] / 6
        for i, ((z0, r0), (z1, r1), f) in enumerate(zip(L, L[1:], r[8]['feeds'])):
            fast = f >= turn.RAPID - 1e-6
            if not fast and f * 60 / max(rpm, 1e-9) > P['feed_mm'] * 1.3 and o['do'] != 'ream':
                w.say(f"{o['tool']}: feed of {f * 60 / max(rpm, 1e-9):.2f} mm for each turn")
            turns_ = rpm > 0 and turn.Turning.UP < t.t[min(i, len(t.t) - 1)] < t.seconds - turn.Turning.UP
            w.cut(o, (z0, r0), (z1, r1), fast, turns_)
        if left is not None:
            left[nr] = bodies(w, end)
        if rpm > TOP + 1:
            w.say(f'{rpm:.0f} turns a minute')
    if side != 1:
        w.say('the part was not turned round')
    w.turn_over(p['long'])
    compare(p, w)
    return w.bad


def compare(p, w):
    """The contour that is there against the drawing: general tolerance, or the fit less what measuring leaves."""
    z = (np.arange(w.n) + 0.5) * GRID - w.shift
    solid = w.out > w.inn + 1e-6
    has = z[solid]
    if not len(has) or abs(has.min() - GRID / 2) > 0.11 or abs(has.max() + GRID / 2 - p['long']) > 0.11:
        w.say(f"length from {has.min() if len(has) else 0:.2f} to {has.max() if len(has) else 0:.2f}, the drawing has {p['long']:g}")  # fmt: skip
    ends = [0.0, p['long'], *(v for q in p['outer'] + p['inner'] for v in (q['a'], q['b']))]
    clear = np.min([abs(z - e) for e in ends], 0) > 0.56
    for side, R in (('outer', w.out), ('inner', w.inn)):
        seen = np.zeros(w.n, bool)
        for q in p[side]:
            on = (z > q['a']) & (z < q['b'])
            seen |= on
            if q['note'] == 'cone':
                far = z[on] - q['a'] if q.get('way', 1) > 0 else q['b'] - z[on]
                off = R[on] - (q['d1'] / 2 - far)
                if abs(off).max() > 0.15:
                    w.say(f"countersink Ø{q['d1']:g}: it comes out by {2 * off[abs(off).argmax()]:+.2f}")
                continue
            f = q['fit']
            tight = f and f['low'] is not None and not q.get('stock')
            lo, hi = (f['low'] / 2, f['high'] / 2) if tight else (-(0.05 if q['d'] <= 6 else 0.1), 0.05 if q['d'] <= 6 else 0.1)  # fmt: skip
            lo, hi = (lo - 0.16, hi) if side == 'outer' and q['d'] >= p['d'] - 0.01 and not tight else (lo, hi)
            v = R[on & clear] - q['d'] / 2 if (on & clear).any() else R[on] - q['d'] / 2
            wide = 0.0 if (on & clear).any() else 0.35
            if len(v) and (v.min() < lo - wide - 1e-6 or v.max() > hi + wide + 1e-6):
                w.say(f"Ø{q['d']:g} from {q['a']:g} to {q['b']:g} {'outside' if side == 'outer' else 'inside'}: it comes out from {2 * v.min():+.3f} to {2 * v.max():+.3f}")  # fmt: skip
        if side == 'inner' and (R[~seen & clear & solid] > 0.01).any():
            deep = [q for q in p['inner'] if not q['note']]
            far = z[~seen & clear & solid & (R > 0.01)]
            if min((abs(f_ - e) - 0.31 * q['d'] for f_ in (far.min(), far.max()) for q in deep for e in (q['a'], q['b'])), default=1) > 0.1:  # fmt: skip
                w.say(f'a hole where the drawing has none, from {far.min():.1f} to {far.max():.1f}')
    return w.bad


# --- the proof: nothing meets anything ---
def bodies(w, end):
    """The work as rods along the line of the spindle, from what is there now."""
    x = lambda z: end - z
    out, a = [], 0
    R = np.round(w.out * 5) / 5 - 0.05
    for i in range(1, w.n + 1):
        if i == w.n or R[i] != R[a]:
            if R[a] > 0.2 and w.out[a] > w.inn[a] + 1e-6:
                z0, z1 = a * GRID - w.shift, i * GRID - w.shift
                out.append(cellclash.Shape('rod', (x(z1), cell.YC, cell.ZC), (x(z0), cell.YC, cell.ZC), R[a], min(w.inn[(a + i) // 2], R[a] - 0.02) if w.inn[(a + i) // 2] else 0.0))  # fmt: skip
            a = i
    return out


FAR = ('X', 'Z', 'Turret', 'B', 'Rest')


def meets(p, q, rows_, left):
    """Tools, slide and carriage against the work, the spindle, the tail and the cell in the places of all ways."""
    bad, s = [], None
    c = drawn_cell()[0]
    at = list(c.home)
    for nr, r in enumerate(rows_):
        if r[2] in ('bar in the collet', 'other end into the collet'):
            s = q['sides'][0 if s is None else 1]
            c, by = drawn_cell(s['ops'])
            end = cell.XN + 3 + s['out']
            long = cell.ZC, max(q['bar'], p['d']) / 2
            bar = cellclash.Body('bar', 'C', [cellclash.Shape('rod', (cell.XN - 30, cell.YC, long[0]), (end + s['raw'], cell.YC, long[0]), long[1])], [])  # fmt: skip
            hung = [cellclash.Body(n, 'B', [cellclash.solid(v) for v in w], []) for n, w in zip(('large wheel', 'wheel cover'), large(WHEEL))]  # fmt: skip
            moving = Many([*(b for b in by.values() if b.group in FAR), *hung])  # nobody has to take the wheel off
            still = Many([*(b for b in by.values() if b.group in ('C', 'base', 'Tail')), bar])
            still.may = may(c, moving, still)
            todo = iter(s['ops'])
        now = list(at)
        for n, v in r[3].items():
            now[c.number[n.split('/')[1]]] = v
        if r[2].endswith('to the work'):
            o = next(todo)
        if r[8]:
            poses = along(c, at, r[8]['points'])
            body = cellclash.Body('bar', 'C', left[nr], []) if left.get(nr) else None
            bad += touch(c, moving, still, poses, r[2], o, body)
        elif s and r[3] and now != at:
            bad += touch(c, moving, still, [[a + (b - a) * j / 12 for a, b in zip(at, now)] for j in range(13)], r[2])
        at = now
    return list(dict.fromkeys(bad))[:6]


def along(c, at, pts):
    """Places of all axes on a way, at most 5 mm apart. A place that is less than 1 mm beside another one is left out."""
    out, seen = [], set()
    for a, b in zip(pts, pts[1:]):
        n = max(math.ceil(math.dist(a, b) / 5.0), 1)
        for j in range(n + 1):
            z, x = (u + (v - u) * j / n for u, v in zip(a, b))
            if (round(z), round(x)) not in seen or j in (0, n) and (z, x) not in seen:
                seen |= {(round(z), round(x)), (z, x)}
                pose = list(at)
                pose[c.number['Z']], pose[c.number['X']] = z, x
                out.append(pose)
    return out


def may(c, moving, still, _known={}):
    """Which pairs the cell allows to touch. The names are always the same, only the tools have other sizes."""
    key = tuple(b.name for b in moving), tuple(b.name for b in still)
    if key not in _known:
        _known[key] = np.array([[c.allowed(a.name, b.name) for b in still] for a in moving])
    return _known[key]


class Many(list):
    """Bodies with their boxes in one table, so that most pairs fall out at once."""

    def __init__(s, bodies_):
        super().__init__(bodies_)
        s.lo, s.hi = np.array([b.lo for b in s]), np.array([b.hi for b in s])
        s.of = []
        for g in dict.fromkeys(b.group for b in s):
            on = np.array([i for i, b in enumerate(s) if b.group == g])
            s.of.append((g, on, (s.lo[on], s.hi[on])))


def touch(c, moving, still, poses, what, o=None, body=None):
    """The tool at work may cut the bar: only its holder counts, against what is left of the work after its way."""
    out = []
    P = np.array(poses)
    for a, v in zip(c.axes, P.T):
        if v.min() < a.low - 0.01 or v.max() > a.high + 0.01:
            out.append(f'{what}: {a.name} would go from {v.min():.1f} to {v.max():.1f}, it ends at {a.low:g} and {a.high:g}')  # fmt: skip
    where = []
    lo, hi = np.empty((len(P), len(moving), 3)), np.empty((len(P), len(moving), 3))
    for n, pose in enumerate(poses):
        known = {}
        for g, on, raw in moving.of:
            lo[n, on], hi[n, on] = cellclash.bounds(c.pose(g, pose, known), raw[0], raw[1])
        where.append(known)
    base = cellclash.I3, np.zeros(3)
    tool = f"Tool {o['at']}" if o else ''
    for i, k in cellclash.pairs(lo.min(0), hi.max(0), still.lo, still.hi):  # what never comes near falls out here
        b, s = moving[i], still[k]
        if still.may[i, k] and s.name != 'bar':
            continue
        if s.name == 'bar' and b.name == tool:
            if body is None:
                continue
            b, s = cellclash.Body(b.name, b.group, [max(b.add, key=lambda q: q.r)], []), body
        near = ((lo[:, i] < s.hi - cellclash.TIGHT) & (s.lo < hi[:, i] - cellclash.TIGHT)).all(1)
        for n in np.flatnonzero(near):
            if cellclash.clash(b, where[n][b.group], s, base) is not None:
                name = f"the holder of {o['tool']}" if s is body else b.name
                out.append(f"{what}: {name} hits {'the work' if s.name == 'bar' else s.name}")
                break
    return out


# --- the files ---
def prove(p, q):
    rows_ = turn.rows(G, q)
    left = {}
    return [*leaves(p, q, rows_, left), *meets(p, q, rows_, left)]


def job(a):
    return a[0], prove(*a[1:])


REASONS = (  # words of a reason, the kind of it in the count
    ('thicker than', 'too thick'),
    ('needs a thicker bar', 'too thick'),
    ('flat part', 'flat, for the laser'),
    ('is not turned', 'rubber or laminate'),
    ('then at the mill|beside the middle|cross hole|at the side|a slit|drill for the pins|between centres|not known', 'holes, slots or flats beside the middle'),  # fmt: skip
    ('either way, the cell keeps|no reamer|reamer does not', 'a fit that the cell does not hold'),
    ('groove|wider inside', 'a groove'),
    ('to hold it|the collet|smallest collet', 'too short or thin to hold'),
    ('too thin for its length|chatter|calm|too deep|too long|points of two', 'too long or deep for its thickness'),
    ('two sleeves', 'needs a sixth tool'),
    ('two lines|its note names', 'two centre lines, or a thread that only a note names'),
)


def kind_of(why):
    import re

    return next(k for pat, k in REASONS if re.search(pat, why))


def everything():
    """All parts with their plans or reasons. Equal parts share one list."""
    parts, plans = [], {}
    for p in features.everything():
        r = dict(part=p['name'], source=p['source'], pieces=p['pieces'], first_line=p['now'], material=WORD.get(p['metal'], p['metal']), size=f"{p['d']:g} x {p['long']:g}", list='', bar='', tools='', measured='', by_hand='', cell_min='', people_min='', why_not='')  # fmt: skip
        try:
            p2, q = best(p)
        except No as e:
            parts.append(r | dict(why_not=str(e), kind=kind_of(str(e))))
            continue
        rows_ = turn.rows(G, q)
        s = turn.sign(rows_)
        name = f"turned {p['d']:g} x {p['long']:g} {s[:6]}"
        plans.setdefault(name, (p2, q | dict(name=name, sign=s)))
        ops = [o for k in q['sides'] for o in k['ops']]
        threads = Counter(h['thread'] for h in p['inner'] + p['outer'] if h['thread'])
        parts.append(r | dict(list=name, bar=q['bar'], tools=', '.join(dict.fromkeys(o['tool'] for o in ops)), measured=', '.join(f"Ø{d:g}" for o in ops for d, _ in o.get('sizes', ())), by_hand=', '.join(f'{n} x {k}' for k, n in threads.items()), cell_min=round(seconds(rows_) / 60, 2), people_min=round(people(p, q), 1), kind=''))  # fmt: skip
    return parts, plans


def text(parts, plans):
    """Both files as they have to be."""
    import io

    f = io.StringIO()
    w = csv.DictWriter(f, [k for k in parts[0] if k != 'kind'] + ['kind'], lineterminator='\n')
    w.writeheader()
    w.writerows(parts)
    lists = ',\n'.join(f'{json.dumps(n)}: {json.dumps(q, ensure_ascii=False, separators=(",", ":"))}' for n, (_, q) in plans.items())  # fmt: skip
    return {'turned.csv': f.getvalue(), 'turned.json': '{\n' + f'"place": {json.dumps(G)},\n"lists": {{\n{lists}\n}}\n' + '}\n'}  # fmt: skip


def told(parts):
    for name, k in (('the whole line and the four cells', 'pieces'), ('the first line', 'first_line')):
        yes = [r for r in parts if r['list']]
        n = sum(r[k] for r in yes)
        t, h = (sum(r[k] * r[v] for r in yes) / 60 for v in ('cell_min', 'people_min'))
        print(f'{name}: {n} of {sum(r[k] for r in parts)} pieces, {t:.1f} h of the cell, {h:.1f} h of people')
        why = Counter()
        for r in parts:
            why[r['kind']] += r[k]
        print('   not: ' + ', '.join(f'{n} {w}' for w, n in why.most_common() if w and n))


def main(check=False):
    parts, plans = everything()
    files = text(parts, plans)
    old = [n for n, v in files.items() if not (HOME / 'data' / n).exists() or (HOME / 'data' / n).read_text(encoding='utf-8') != v]  # fmt: skip
    from concurrent.futures import ProcessPoolExecutor

    bad = 0
    with ProcessPoolExecutor(1 if '--one' in sys.argv else 3) as pool:
        for name, wrong in pool.map(job, [(n, p, q) for n, (p, q) in plans.items()], chunksize=4):
            for w in wrong:
                bad += 1
                print(f'  {name}: {w}')
    told(parts)
    print(f'{len(plans)} different lists played, {bad} faults')
    if check:
        print('files of the turned parts that were old:', ', '.join(old) or 'none')
        return bool(old or bad)
    if bad:
        print('nothing was written')
        return True
    for n, v in files.items():
        (HOME / 'data' / n).write_text(v, encoding='utf-8', newline='\n')
    return False


# --- what would let more parts in? ---
def what_if():
    """Counts the parts that a small change would let in. Nothing is changed: these lists are not played."""
    import re

    beside = r'then at the mill|beside the middle|cross hole|at the side|a slit|drill for the pins'

    def later(p):
        q = p | dict(other=[o for o in p['other'] if not re.search(beside, o)])
        for side in ('outer', 'inner'):
            q[side] = [h | dict(note='') if h['note'] in ('open at the side', 'with a slit') else h for h in p[side]]
        return q

    def ground(p):
        """Whole shafts with h6 from ground rod, as the machines of the line have them."""
        q = p['outer']
        same = len(q) == 1 and q[0]['fit'] and q[0]['fit']['fit'] == 'h6'
        return p | dict(outer=[q[0] | dict(stock=True)]) if same else p

    cases = [
        ('as it is', {}, None),
        ('holes, slots and flats beside the middle are made afterwards at the mill cell', {}, later),
        ('parts of POM are measured at the temperature of the room, 1 K either way', dict(warm_part_K=1.0), None),
        ('the slide comes back within 0.0008 and the micrometer shows 0.001', dict(slide_mm=0.0008, micrometer_mm=0.001, bore_gauge_mm=0.0015), None),  # fmt: skip
        ('plain shafts of the cells are cut from ground rod h6', {}, ground),
        ('a collet with a stop holds 1 mm', dict(grip_face_mm=1.0), None),
        ('all of these together', dict(warm_part_K=1.0, slide_mm=0.0008, micrometer_mm=0.001, bore_gauge_mm=0.0015, grip_face_mm=1.0), lambda p: ground(later(p))),  # fmt: skip
    ]
    old, base = dict(P), None
    for name, change, f in cases:
        P.update(old | change)
        kept.__defaults__[0].clear()
        n = Counter()
        for p in features.everything():
            try:
                best(f(p) if f else p)
                n.update(line=p['pieces'], first=p['now'])
            except No:
                pass
        base = base or n
        print(f"{name}: {n['line']} pieces ({n['line'] - base['line']:+d}), first line {n['first']} ({n['first'] - base['first']:+d})")  # fmt: skip
    P.update(old)
    kept.__defaults__[0].clear()


# --- does the proof notice anything? ---
def test():
    """Plants faults into the moves, or into the tools that a person has put in, and into both."""
    import copy

    pick = {}
    for n in features.everything():  # one part for each kind of work, the first one with few tools and some length
        try:
            p, q = best(n)
        except No:
            continue
        ops = [o for s in q['sides'] for o in s['ops']]
        rank = len({o['tool'] for o in ops}), -min(p['long'], 20)
        for o in ops:
            key = o['do'] + ('+fit' if o.get('fit') else '')
            if key not in pick or rank < pick[key][0]:
                pick[key] = rank, p, q
    pick = {k: v[1:] for k, v in sorted(pick.items())}
    got = []
    op = lambda q, do: next(o for s in q['sides'] for o in s['ops'] if o['do'] == do)

    def plant(what, key, words, moves=None, tools=None, rows_=None):
        p, q = pick[key]
        asked, there = copy.deepcopy(q), copy.deepcopy(q)
        moves and moves(asked)
        tools and tools(there)
        R = turn.rows(G, asked)
        R = rows_(R) if rows_ else R
        left = {}
        bad = leaves(p, there, R, left) + meets(p, there, R, left)
        ok = any(w in b for b in bad for w in words)
        got.append(ok)
        print(f"  {'yes' if ok else 'NO '} {what}: {next((b for b in bad if any(w in b for w in words)), bad)}")

    def change(do, **by):
        return lambda q: op(q, do).update({k: op(q, do)[k] + v for k, v in by.items()})

    def shift(do, by):
        return lambda q: [v.__setitem__(1, v[1] + by) for v in op(q, do)['line']]

    def way(f, which=0):
        def g(R):
            f([r for r in R if r[8]][which][8])
            return R

        return g

    def points(k, by):
        return way(lambda w: [v.__setitem__(k, v[k] + by) for v in w['points']])

    for key, (p, q) in pick.items():
        bad = prove(p, q)
        got.append(not bad)
        print(f"  {'yes' if not bad else 'NO '} a sound list with {key} passes: {p['name']} {bad or ''}")
    drop = lambda name: lambda R: [r for r in R if r[2] != name]
    second = lambda R: R[: next(k for k, v in enumerate(R) if v[2] == 'other end into the collet')]
    stand = lambda w: w['spin'].__setitem__(1, 0.0)
    beside = lambda R: [[*r[:3], r[3] | {turn.X: 100.0, turn.Z: -100.0}, *r[4:]] if r[2] == 'drill to the work' else r for r in R]  # fmt: skip
    plant('a fit outside turned 0.03 too thick', 'turn+fit', ['outside'], shift('turn', 0.015))
    plant('a fit inside bored 0.03 too wide', 'bore+fit', ['inside'], shift('bore', 0.015))
    plant('a last cut without a measured size', 'turn+fit', ['nobody has measured'], rows_=drop('measured by hand'))
    plant('a drill 0.5 too thick in the sleeve', 'drill', ['inside'], tools=change('drill', d=0.5))
    plant('a drill 0.6 too thin before the reamer', 'ream', ['more to cut'], tools=change('drill', d=-0.6))
    plant('a drill that stands out 15 mm more', 'drill', ['inside', 'fast', 'hole'], tools=change('drill', tip=-15.0))
    plant('a sleeve too near to the tip', 'drill', ['holder'], change('drill', tip=30.0), change('drill', tip=30.0))
    plant('a hole 3 mm too shallow', 'drill', ['inside', 'chip'], change('drill', z=-3.0))
    plant('a reamer that stops half way', 'ream', ['inside'], change('ream', z=-op(pick['ream'][1], 'ream')['z'] / 2))
    plant('a countersink 0.6 too deep', 'sink', ['countersink', 'inside'], change('sink', z=0.6))
    plant('passes of 1.6 mm', 'turn', ['chip'], lambda q: op(q, 'turn').update(cut=1.6))
    plant('passes of 0.6 mm in a bore', 'bore', ['chip'], lambda q: op(q, 'bore').update(cut=0.6))
    plant('work that stands still', 'turn', ['does not turn'], rows_=way(stand))
    plant('work that stands still under the drill', 'drill', ['cuts and the work does not turn'], rows_=way(stand, -1))
    plant('work that turns too fast', 'turn', ['turns a minute'], lambda q: op(q, 'turn').update(rpm=5000.0))
    plant('a way with fast moves only', 'turn', ['fast move'], rows_=way(lambda w: w.update(feeds=[60.0] * len(w['feeds']))))  # fmt: skip
    plant('ten times the feed', 'turn', ['feed of'], rows_=way(lambda w: w.update(feeds=[f if f >= 60 else min(10 * f, 59) for f in w['feeds']])))  # fmt: skip
    plant('a part that was not turned round', 'turn', ['turned round'], rows_=second)
    plant('a bar 5 mm too far out', 'turn', ['length', 'chip', 'outside'], rows_=points(0, 5.0))
    plant('a tool 1 mm too far out', 'turn+fit', ['outside', 'chip'], rows_=points(1, 1.0))
    plant('a way into the collet', 'turn', ['Collet nut', 'hits'], rows_=points(0, -45.0))
    plant('a way past the end of the slide', 'turn', ['it ends at'], rows_=points(1, 60.0))
    plant('a turret that turns beside the work', 'drill', ['hits'], rows_=beside)
    print(f'planted faults noticed: {sum(got[len(pick):])} of {len(got) - len(pick)}, sound lists that pass: {sum(got[: len(pick)])} of {len(pick)}')  # fmt: skip
    return not all(got)


if __name__ == '__main__':
    sys.exit(test() if '--test' in sys.argv else what_if() if '--what-if' in sys.argv else main('--check' in sys.argv))
