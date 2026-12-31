"""Makes everything for the panels of the drive boards A15 (with the piece for the M20) and M36 and checks it: python make.py A15|M36|E1 [place] [route] [rails], python make.py A15 bad

place: finds places for the small parts anew. route: lays the tracks anew. rails: only those of the panel. Without any: files, lists and checks only. bad: spoils the strip in five ways, each has to be noticed. Ends with an error if a check fails.
The work is done by ../tools_light. Here stand the panels, the copper that a motor current needs and the room in the actuator.
"""

import sys

import core  # noqa: F401  first: it says where tools_light is
import kit
import lists
import shapely.geometry as G
import way
from panel import Panel

HEAT = 10.0  # K: what a track may be warmer than the board
OUNCE = way.OUNCE


def a15(unit, stuff):
    """Eight strips on end. Their tabs stand on the lower rail, which carries their wires."""
    from circuit_of import A15 as c

    places = [(-66.3 + 16.0 * i + 14.0, -48.0, 90, v) for i, v in enumerate(c.PANEL)]
    rails = [G.box(-80, -60, -68.3, 60), G.box(-69, -60, 80, -50), G.box(63.7, -60, 80, 60), G.box(-80, 29.5, 80, 60)]
    return Panel(unit, places, rails, 2, c.MID, stuff, 'R750', (69.0, -56.0), (0.0, 45.0))


def m36(unit, stuff):
    """Ten boards on both sides of a rail in the middle that carries their wires."""
    from circuit_of import M36 as c

    w, d = c.W, c.D
    places = []
    for i, v in enumerate(c.PANEL):
        x = -66.3 + (d + 2.0) * (i % 5)
        places.append((x + d, 8.0, 90, v) if i < 5 else (x, -8.0, 270, v))
    e = 8.0 + w + 2.0
    rails = [G.box(-80, -60, -68.3, 60), G.box(-69, -6, 80, 6), G.box(-66.3 + 5 * (d + 2.0), -60, 80, 60), G.box(-80, e, 80, 60), G.box(-80, -60, 80, -e)]
    return Panel(unit, places, rails, 2, c.TAIL, stuff, 'R1K', (76.8, 0.0), (0.0, 54.0))


def e1(unit, stuff):
    """26 encoder boards in four rows, two rows on each of the two rails that carry their wires. The rows in the middle hold each other. Two corners stay full, for the round marks."""
    from circuit_of import E1 as c

    w, gap = c.W, c.W + 2.0
    m, half = 28.0, 7.0  # mm: middle and half width of a rail
    places = []
    for y in (-m, m):
        for i in range(7):
            up, down = (-66.3 + gap * i + w, y + half + 2.0, 90, 'E1'), (-66.3 + gap * i, y - half - 2.0, 270, 'E1')
            places += [q for q in (up, down) if i < 6 or abs(q[1]) < m]
    b = m + half + w + 4.0
    x = -66.3 + 7 * gap
    rails = [G.box(-80, -60, -68.3, 60), G.box(-69, m - half, 80, m + half), G.box(-69, -m - half, 80, half - m), G.box(x, -60, 80, 60), G.box(-80, b, 80, 60), G.box(-80, -60, 80, -b)]
    rails += [G.box(x - gap, m + half - 0.1, 80, 60), G.box(x - gap, -60, 80, 0.1 - m - half)]
    return Panel(unit, places, rails, 3, c.TAIL, stuff, 'R100', (76.4, m), (0.0, 0.0), ('V5', 'GND', 'SCK', 'MOSI', 'MISO'), 'CSN')


def amps(width, q, heat=HEAT):
    """IPC-2221B: what a track of this width may carry in A."""
    k = 0.048 if q in (0, 3) else 0.024
    area = width * OUNCE[q] / 0.0254**2  # square mils
    return k * heat**0.44 * area**0.725


def together(u, net, tracks, names):
    """Do these tracks alone, with the pads and holes of the net, join the pads with these names?"""
    pads = [(n, q, kit.r1.poly(sh)) for n, m, q, sh in u.pads() if m == net]
    seen, todo = set(), [(q, g) for n, q, g in pads if n == names[0]]
    rest = [*tracks, *((q, g) for _, q, g in pads), *((q, G.Point(x, y).buffer(kit.RING / 2)) for n, x, y in u.vias if n == net for q in range(4))]
    holes = [G.Point(x, y).buffer(kit.RING / 2) for n, x, y in u.vias if n == net]
    while todo:
        q, g = todo.pop()
        near = {i for i, (z, h) in enumerate(rest) if i not in seen and ((z == q and h.intersects(g)) or any(h.equals(o) and g.equals(o) for o in holes))}
        seen |= near
        todo += [rest[i] for i in near]
    got = [(q, g) for i, (q, g) in enumerate(rest) if i in seen]
    return all(any(z == q and g.equals(h) for n, q, g in pads if n == name for z, h in got) for name in names)


def current(circuit, u):
    """The narrowest track of each net that carries current, against what flows there. Where copper areas alone join wire, transistors, shunt, fuse and diode, the tracks of the net only feel or feed the test."""
    bad, out = [], []
    for net, need in circuit.AMPS.items():
        mine = [dict(id=n, net=m, layers=[q], shape=sh) for n, m, q, sh in u.pads() if m == net and q == 0]
        strong = [p['id'] for p in mine if p['id'][0] in 'WQFD' or p['id'][:3] in ('R1.', 'R2.')]
        group, _ = u.held(mine)
        if len(strong) > 1 and len({group[n] for n in strong}) == 1:
            out.append([net, need, 'copper areas join ' + ' '.join(strong), '', 'yes'])
            continue
        tracks = [(2 * sh[5], q) for n, q, sh in u.lines if n == net]
        if not tracks:
            out.append([net, need, 'copper areas only', '', 'yes'])
            continue
        least = min(amps(w, q) for w, q in tracks)
        ok = least >= need
        if not ok and net in getattr(circuit, 'CARRY', {}):
            strong = [(q, kit.r1.poly(sh)) for n, q, sh in u.lines if n == net and amps(2 * sh[5], q) >= need]
            ok = all(together(u, net, strong, group) for group in circuit.CARRY[net])
            if ok:
                out.append([net, need, 'wide tracks join ' + ', '.join(' '.join(g) for g in circuit.CARRY[net]), '', 'yes'])
                continue
        out.append([net, need, round(min(w for w, _ in tracks), 2), round(least, 2), 'yes' if ok else 'no'])
        if not ok:
            bad.append(f'{net}: a track carries {least:.2f} A, needed {need} A')
    return bad, out


def heights(circuit, u, shop):
    """Does every part fit between the board and what lies below it in the actuator?"""
    bad, least = [], {}
    for kind in ('A15', 'A15L'):
        for p in u.parts:
            if p['ref'] in circuit.STUFF[kind]:
                continue
            bx, by = kit.LAND[p['shape']][1]
            if p['turn'] % 180:
                bx, by = by, bx
            high = float(shop[p['kind']]['height_mm']) + 0.05
            free = min(circuit.room(kind, p['x'] + a * bx / 2, p['y'] + b * by / 2) for a in (-1, 0, 1) for b in (-1, 0, 1)) - high
            least[kind] = min(least.get(kind, (9, '')), (free, p['ref']))
            if free < 0.1:
                bad.append(f'{kind}: {p["ref"]} is {high:.2f} mm high and has {free + high:.2f} mm')
    return bad, least


def shape(circuit, u, shop):
    """Every part as a block on the board, for the drawings of the motors: design/src/ownparts.py puts them into its motors and looks for clashes."""
    out = []
    for kind, left in circuit.STUFF.items():
        out.append([kind, 'board', u.cut if kind in u.short else 0.0, u.w, 0.0, u.d, -2.0, 0.0])
        if kind in u.short:
            out.append([kind, 'front board', 0.0, u.cut, 0.0, u.d, -2.0, 0.0])
        for p in u.parts:
            if p['ref'] in left:
                continue
            bx, by = kit.LAND[p['shape']][1]
            if p['turn'] % 180:
                bx, by = by, bx
            out.append([kind, p['ref'], *(round(v, 2) for v in (p['x'] - bx / 2, p['x'] + bx / 2, p['y'] - by / 2, p['y'] + by / 2)), 0.0, float(shop[p['kind']]['height_mm'])])
    return out


def planted(circuit, u, shop):
    """Spoils the strip in ways that only the checks for current and room can see. Each has to be noticed."""
    amp, lines, vias, fill = circuit.AMPS['VF'], u.lines, u.vias, dict(u.fill)
    cut = [t for t in lines if t[0] != 'P24' or max(t[2][1], t[2][3]) < 61 or min(t[2][1], t[2][3]) > 63]
    u5 = next(p for p in u.parts if p['ref'] == 'U5')
    slot = lambda x: [(n, g.difference(G.box(x, 0.0, x + 0.3, u.d))) for n, g in fill[2]]  # noqa: E731
    first = next(p for p in u.parts if p['ref'] == 'D1')['x']
    middle = (first + 62.0) / 2
    whole = max((g for _, g in fill[2]), key=lambda g: g.area)
    free = [(x / 10, y / 10) for x in range(int(first * 10) + 10, 520) for y in range(10, 130) if whole.contains(G.box(x / 10, y / 10, x / 10 + 8.0, y / 10 + 0.1))]
    x, y = free[len(free) // 2]  # here a strip of copper is whole over 8 mm
    neck = [(n, g.difference(G.box(x, 0.0, x + 8.0, y).union(G.box(x, y + 0.1, x + 8.0, u.d)))) for n, g in fill[2]]
    outer = [t for t in lines if t[0] != 'VM']
    beside = [t for t in lines if t[0] != 'VM' or max(t[2][1], t[2][3]) < x + 0.3 or min(t[2][1], t[2][3]) > x + 7.7]

    def height():
        old = u5['x'], u5['y']
        u5['x'], u5['y'] = 60.0, 7.0
        bad = heights(circuit, u, shop)[0]
        u5['x'], u5['y'] = old
        return bad

    def spoilt(look, **what):
        for k, v in what.items():
            setattr(u, k, v)
        bad = look()
        u.lines, u.vias, u.fill = lines, vias, fill
        return bad

    way_of = lambda: way.check(u, amp)[0]  # noqa: E731
    tries = [
        ('nothing spoilt', False, current(circuit, u)[0] + way_of() + heights(circuit, u, shop)[0]),
        ('the supply track from the wire to the fuse is cut', True, spoilt(lambda: current(circuit, u)[0], lines=cut)),
        ('all supply tracks are 0.1 wide', True, spoilt(lambda: current(circuit, u)[0], lines=[(n, q, (*sh[:5], 0.05)) if n in ('P24', 'VF') else (n, q, sh) for n, q, sh in lines])),
        ('a slot goes across the area of the bridges', True, spoilt(way_of, lines=outer, fill=fill | {2: slot(middle)})),
        ('the area of the bridges hangs on 0.1 mm over 8 mm', True, spoilt(way_of, lines=beside, fill=fill | {2: neck})),
        ('a chip sits over the highest line of the stator', True, height()),
    ]
    for text, want, bad in tries:
        print('ok    ' if bool(bad) == want else 'MISSED', text, '->', bad[0] if bad else 'no fault')
    return sum(bool(bad) != want for _, want, bad in tries)


def main():
    name, *todo = sys.argv[1:]
    here = kit.ELEC / name
    circuit = kit.module(here / 'circuit.py', 'unit_circuit')
    sys.modules['circuit_of'] = type(sys)('circuit_of')
    setattr(sys.modules['circuit_of'], name, circuit)
    if 'place' in todo:
        place = kit.module(kit.HERE / 'place.py', 'place')
        steps = int(next((t[6:] for t in todo if t.startswith('steps=')), 700_000))
        seeds = [int(t[5:]) for t in todo if t.startswith('seed=')] or [1, 2]
        got = [place.run(circuit.unit(), circuit.NEAR, steps, seed) for seed in seeds]
        print([(round(g[1], 2), round(g[2], 1)) for g in got], flush=True)
        place.write(here / 'places.csv', min(got, key=lambda r: (r[1] > 0.3, r[2]))[0])
    u = circuit.unit(here / 'places.csv') if name != 'E1' else circuit.unit()  # there every part has its fixed place
    if 'route' in todo or 'place' in todo:
        u.route(here / 'tracks.json', 420)
    u.load(here / 'tracks.json')
    if 'unit' in todo:
        bad, least = kit.check(name, u.shapes(), None, [])
        print(f'{least:.3f}', *bad[:30], sep='\n')
        return
    if 'bad' in todo:
        sys.exit(planted(circuit, u, {r['kind']: r for r in lists.rows(circuit.SHOP)}))
    p = {'A15': a15, 'M36': m36, 'E1': e1}[name](u, circuit.STUFF)
    p.field = {n: 'GND' for n in (3, 4, 5, 6)} | ({12: 'V5', 16: 'SCK', 17: 'MOSI', 18: 'MISO'} if name == 'E1' else {7: 'P24', 8: 'P24', 16: 'SWCLK'}) | {19: 'TYPE'}
    pad = lambda k: circuit.PADS[k]  # noqa: E731
    p.field |= {pad(k): f'{p.own}{k + 1}' for k, q in enumerate(p.places) if q[3]}
    if {'route', 'rails', 'place'} & set(todo):
        p.route(here / 'rails.json')
    p.load(here / 'rails.json')
    bad, least = p.check()
    more, table = current(circuit, u)
    bad += more
    if name != 'E1':
        more, ways = way.check(u, circuit.AMPS['VF'], getattr(circuit, 'WAY', ('D1.1',)))
        bad += more
        table += ways
    shop = {r['kind']: r for r in lists.rows(circuit.SHOP)}
    bad += [f'{q["ref"]}: shop.csv says {shop[q["kind"]]["package"]}, the circuit {q["shape"]}' for q in u.parts if shop[q['kind']]['package'] != q['shape']]
    if name == 'A15':
        more, free = heights(circuit, u, shop)
        bad += more
        table += [[f'least room below a part in the {k}', '', f'{v[1]}', round(v[0], 2), 'yes' if v[0] >= 0.1 else 'no'] for k, v in free.items()]
    if name != 'E1':
        kit.table(here / 'shape.csv', ['kind', 'part', 'x0_mm', 'x1_mm', 'y0_mm', 'y1_mm', 'z0_mm', 'z1_mm'], shape(circuit, u, shop))
    drill, n = p.files(here / 'made')
    bad += lists.write(name, here, circuit, p, least, drill, pad)
    kit.table(here / 'made/current.csv', ['net', 'needed_A', 'narrowest_mm', 'may_carry_A', 'ok'], table)
    p.picture(here / 'made/panel.png')
    print(f'{name}: {len(p.places)} boards, {sum(drill.values())} holes, smallest gap {least:.3f} mm, {len(bad)} faults')
    print('\n'.join(bad[:40]))
    sys.exit(bool(bad))


if __name__ == '__main__':
    main()
