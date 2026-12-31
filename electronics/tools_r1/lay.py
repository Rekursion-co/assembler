"""Prepares the board R1 for the router and keeps the tracks: python lay.py [seconds] [new]

A second run starts from the ways of the first, new: starts from nothing.
"""

import hashlib, json, pathlib, subprocess, sys, tempfile

import shapely
import shapely.geometry as G

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'R1'))
import circuit as c

STEP, GAP = (
    0.25,
    0.21,
)  # mm: grid, copper to copper at the grid points. Beside a corner a slanting track comes 0.05 nearer, the rule asks for 0.15
RING, DRILL = float(c.RULE['via.ring']), float(c.RULE['via.hole'])
MARK = float(c.RULE['mark.x']), float(c.RULE['mark.y'])
MARKS = ((-MARK[0], -MARK[1]), (MARK[0], -MARK[1]), (MARK[0], MARK[1]))
HEAVY = {'PTC', 'PTC2', 'PFET', 'TVS', 'C10U', 'IND', 'SCH', 'BUCK', 'DRV', 'R0R1'}
MANY = {
    ('PTC', '1'): 2,
    ('PTC2', '1'): 2,
    ('DRV', '5'): 2,
    ('R0R1', '2'): 2,
    ('TVS', '1'): 3,
    ('TVS', '2'): 3,
    ('J2x2', '3'): 3,
    ('J2x2', '4'): 3,
    ('SCH', '2'): 3,
    ('PFET', '1'): 2,
    ('PFET', '2'): 2,
    ('PFET', '3'): 2,
    ('BUCK', '2'): 2,
}
FLAT = {'L24IN', 'S24IN', 'SW12', 'SW5'}  # these stay on the top
THERMAL = {('DRV', '9'), ('BUCK', '9')}


def key():
    """Changes when a place, a net or a rule changes, and stays when only the value of a small part does."""
    matters = lambda k: k in HEAVY or (k, '9') in THERMAL or k[0] == 'J'  # noqa: E731
    parts = [p if matters(p['kind']) else p | {'kind': ''} for p in c.board().parts]
    text = repr((parts, c.ZONES, c.WIDE, c.HOLES, c.FIELD, c.LAND, STEP, GAP, sorted(HEAVY), sorted(FLAT), MANY)) + (
        HERE / 'route.mjs'
    ).read_text(encoding='utf-8')
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def heat_holes(parts):
    """Six holes in the pad under each chip that gets warm. They carry its heat and its current to the plane."""
    out = []
    for p in parts:
        if (p['kind'], '9') in THERMAL:
            for u in (-0.75, 0.75):
                for v in (-1.1, 0.0, 1.1):
                    a, b = c.turned(u, v, p['turn'])
                    out.append((round(p['x'] + a, 3), round(p['y'] + b, 3)))
    return out


def problem():
    b = c.board()
    kind = {p['ref']: p['kind'] for p in b.parts}
    pads = []
    for ref, pin, net, x, y, w, h in c.pads(b.parts):
        pads.append(
            dict(
                id=f'{ref}.{pin}',
                net=net,
                layers=[0],
                shape=['r', x, y, w, h],
                heavy=kind[ref] in HEAVY or kind[ref][0] == 'J',
            )
        )
    for n in range(1, 65):
        x, y = c.field(n)
        pads.append(
            dict(
                id=f'P{n}.1',
                net=c.FIELD.get(n, ''),
                layers=[0],
                shape=['s', x, y, x, y, float(c.RULE['field.pad']) / 2],
                heavy=False,
            )
        )
    fixed = [dict(net='GND', layers=[0, 1, 2], shape=['s', x, y, x, y, RING / 2]) for x, y in heat_holes(b.parts)]
    fixed += [dict(net='#', layers=[0, 1, 2], shape=['s', x, y, x, y, c.HOLE[1] / 2]) for x, y in c.HOLES]
    fixed += [dict(net='#', layers=[0], shape=['s', x, y, x, y, 1.5]) for x, y in MARKS]
    planes = {'GND': [(-79.4, -59.4), (79.4, -59.4), (79.4, 59.4), (-79.4, 59.4)], **c.ZONES}
    items, nets = [], {}
    for p in pads:
        if p['net']:
            nets.setdefault(p['net'], []).append(p)
    size = {p['id']: 2 * min(p['shape'][3:5]) if p['shape'][0] == 'r' else 1.7 for p in pads}
    for net, ps in nets.items():
        if net in planes:
            for p in ps:
                ref, pin = p['id'].split('.')
                k = kind.get(ref, 'P')
                if (k, pin) in THERMAL:
                    continue
                n = MANY.get((k, pin), 1)
                w = min(0.8 if p['heavy'] else 0.4, size[p['id']])
                items += [
                    dict(
                        id=f'{net}#{p["id"]}#{i}',
                        net=net,
                        kind='drop',
                        pad=p['id'],
                        widths=sorted(
                            {w, min(w, 0.6), min(w, 0.4)} | (set() if p['heavy'] and net != 'GND' else {0.2}),
                            reverse=True,
                        ),
                    )
                    for i in range(n)
                ]
        elif len(ps) > 1:
            w = c.WIDE.get(net, 0.2)
            ps = sorted(ps, key=lambda p: not p['heavy'])
            items.append(
                dict(
                    id=net,
                    net=net,
                    kind='tree',
                    pads=[p['id'] for p in ps],
                    widths=sorted({w, max(0.2, 0.75 * w), max(0.2, 0.5 * w)}, reverse=True),
                    thin=[0.6, 0.4] if net in ('L24IN', 'S24IN') else [0.2],
                    flat=net in FLAT,
                )
            )
    big = lambda i: -max(i['widths']) if i['kind'] == 'tree' and max(i['widths']) > 0.3 else 0  # noqa: E731
    items.sort(key=lambda i: (big(i), i['kind'] != 'drop', len(i.get('pads', []))))
    return dict(
        W=c.W,
        D=c.D,
        STEP=STEP,
        GAP=GAP,
        EDGE=float(c.RULE['edge.copper']) + 0.02,
        VIA=RING,
        pads=pads,
        fixed=fixed,
        zones=planes,
        inner=c.ZONES['V33'],
        items=items,
    )


def zone(net, tracks, ties=()):
    """The area of a supply on the inner layer, cut by the holes and tracks of all others. Pieces without a hole of their own stay bare."""
    r = RING / 2 + 0.2
    away = [G.Point(p).buffer(c.HOLE[1] / 2 + 0.2, 32) for p in c.HOLES] + [G.Point(p).buffer(r, 4) for p in ties]
    mine = []
    for n, ts in tracks.items():
        for t in ts:
            if t[0] == 'via' and n == net:
                mine.append(G.Point(t[1], t[2]))
            elif t[0] == 'via':
                away.append(G.Point(t[1], t[2]).buffer(r, 4))
            elif t[0] == 'supply' and n != net:
                away.append(G.LineString([t[1:3], t[3:5]]).buffer(t[5] + 0.25, 4))
    away += [G.Point(p).buffer(r, 4) for p in heat_holes(c.board().parts)]
    for n, z in c.ZONES.items():
        if n == net:
            break
        away.append(G.Polygon(z).buffer(0.3))
    a = G.Polygon(c.ZONES[net]).difference(shapely.union_all(away)).buffer(-0.06, 2).buffer(0.06, 2)
    return [(g, m) for g in getattr(a, 'geoms', [a]) if (m := [p for p in mine if g.intersects(p)])]


def bridges(tracks, pads):
    """Tracks through the area can cut a piece off. Each such piece gets a track to the largest one."""
    out = []
    for net in c.ZONES:
        found = sorted(zone(net, tracks), key=lambda q: -q[0].area)
        spots = [(p['id'], G.Point(p['shape'][1:3])) for p in pads if p['net'] == net]
        near = lambda p: min(spots, key=lambda q: q[1].distance(p))[0]  # noqa: E731
        for _, mine in found[1:]:
            a, b = min(((a, b) for a in mine for b in found[0][1]), key=lambda q: q[0].distance(q[1]))
            if near(a) != near(b):
                out.append(
                    dict(
                        id=f'{net}+{near(a)}',
                        net=net,
                        kind='tree',
                        pads=[near(b), near(a)],
                        widths=[0.4, 0.2],
                        thin=[0.4, 0.2],
                        flat=False,
                    )
                )
    return out


if __name__ == '__main__':
    tmp = HERE / 'board.tmp.json'
    out = HERE / 'tracks.tmp.json'
    ways = pathlib.Path(tempfile.gettempdir()) / 'r1_ways.json'
    if 'new' in sys.argv:
        ways.unlink(missing_ok=True)
    more, p, tidy, tidied = [], problem(), [], False
    for _ in range(12):
        tmp.write_text(json.dumps(p | dict(items=p['items'] + more)), encoding='utf-8')
        r = subprocess.run(
            [
                'node',
                str(HERE / 'route.mjs'),
                str(tmp),
                str(out),
                sys.argv[1] if len(sys.argv) > 1 else '900',
                str(ways),
                *tidy,
            ]
        )
        tracks = json.loads(out.read_text(encoding='utf-8'))
        extra = [b for b in bridges(tracks, p['pads']) if b['id'] not in {m['id'] for m in more}]
        print('pieces of the supply areas that need a bridge:', [b['id'] for b in extra], flush=True)
        if r.returncode or not extra and tidied:
            break
        more += extra
        tidy = [] if extra or tidied else ['tidy']  # once, when nothing is missing any more
        tidied = tidied or bool(tidy)
    text = (
        json.dumps({'key': key(), 'tracks': tracks}, separators=(',', ':'))
        .replace('"tracks":{', '"tracks":{\n')
        .replace(']],', ']],\n')
    )
    (HERE.parent / 'R1/tracks.json').write_text(text + '\n', encoding='utf-8', newline='\n')
    tmp.unlink()
    out.unlink()
    sys.exit(r.returncode or bool(extra))
