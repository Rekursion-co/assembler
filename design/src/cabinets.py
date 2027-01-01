"""The three cabinets: where every device sits, every wire with two named ends, numbers of the terminals, earth connections, heat, and the drawings made from these lists.
Writes Electrical/Cabinets/layout.csv, ducts.csv, connections.csv, safety_clamps.csv, leads.csv, terminals.csv, earth.csv, heat.csv and cabinets.pdf.
python cabinets.py --check reads the drawings back and compares them with the lists.

Names: a name stands for one device in a cabinet, also together with Electrical/Safety/wiring.csv. A strip of terminals with mains has its voltage in its name, X400, X230 and
X230N. Every other strip carries 48 V or less: X24S, X24L, X24C, X24F and X24R a plus of 24 V, X12 a plus of 12 V, XH, XZ, XB and XK those of the drives.

Wires between a cabinet and a machine rail stand in feeds.csv and in cores.csv of the machine, those of the safety circuit in Electrical/Safety/wiring.csv.
Order: electrical.py, safety.py, safetycircuit.py, cabinets.py. The feed of the cells cabinet comes from Electrical/Cells/wires.csv: after a change there cabinets.py runs once more.
"""

import collections as C
import csv
import math
import pathlib
import re
import sys
import textwrap

import leads

H = pathlib.Path(__file__).resolve().parents[1]
E = H / 'Electrical'
OUT = E / 'Cabinets'
rd = lambda p: list(csv.DictReader(open(E / p, encoding='utf-8-sig', newline='')))

PLATE = (
    750,
    1150,
)  # mm, mounting plate of the cabinet 1200 x 800. Assumption: 25 mm margin all round. Measure it on delivery
DEEP = 250  # mm free in front of the plate, door fans taken off. Assumption
DUCT = (60, 80)  # height and depth of a duct beside the drives
SMALL = 40  # height of every other duct, 60 deep
SIDE = 40  # width of the ducts at the sides
FULL = 0.5  # share of a duct that may be filled
MOTOR_CABLE, FIELD_CABLE = 67.0, 38.0  # mm2 outside: motor and encoder cable 7 and 6 mm, any other cable 7 mm
ROOM_C, INSIDE_C, FAN_M3H = (
    30,
    45,
    55,
)  # hottest room, hottest air inside when no part says less, see limit() (supplies carry full load to 50 C), air of one fan with its filter: order it by this figure
WALLS = 5.5 * (
    1.2 * 0.8 + 2 * 1.2 * 0.3 + 0.8 * 0.3
)  # W/K through the painted walls of a cabinet of 1200 x 800 x 300, without its back
AIR = 0.34  # Wh/m3K
TOGETHER = 0.7  # as in supply.py
SMALLEST = 'C2'  # breaker of a circuit without a supply of its own, supply.py
DOOR, EDGE = (800, 1200), 25  # mm, door of the cabinet. Its lower left corner stands so far outside that of the plate
STRIPS = ('X0V', 'X24S', 'X24L', 'X24C')  # rows of terminals that the safety circuit uses too
# width, height, depth, free above, free below, W of loss for each, source of the size
SIZE = {
    'CL57E-4A': (39, 148, 94, 10, 10, None, 'manual 1.3'),
    'A6-EC servo drive': (55, 170, 180, 15, 15, 20, 'assumption'),
    'NDR-480': (85.5, 125.2, 128.5, 40, 20, None, 'Mean Well data sheet, free space from its installation manual'),
    'RSP-1000-48': (127, 295, 41, 10, 10, None, 'Mean Well data sheet, upright'),
    'relay board 16': (180, 90, 60, 5, 5, 8, 'assumption'),
    'braking clamp': (60, 100, 60, 15, 10, 5, 'assumption'),
    'braking resistor': (50, 70, 30, 40, 15, 8, 'usual size of a 100 W resistor in an aluminium housing'),
    'DC breaker': (36, 86, 78, 5, 5, 2, 'two poles, Chint data sheet of the NB1-63'),
    'breaker 1P+N': (
        18,
        85,
        70,
        5,
        5,
        2,
        'Clipsal MAX9 MX9MN, width from the page of the shop. Other makers need 36 mm',
    ),
    'breaker C2 1P+N': (36, 81, 78, 5, 5, 2, 'Chint data sheet of the NXB-63'),
    'breaker C32 3P+N': (72, 81, 78, 5, 5, 10, 'Chint data sheet of the NXB-63'),
    'breaker C25 3P+N': (72, 81, 78, 5, 5, 8, 'Chint data sheet of the NXB-63'),
    'main switch 63 A': (90, 102, 128, 5, 5, 6, 'Eaton P3-63/EA/SVB/N, built into the door'),
    'filter fan': (
        150,
        150,
        70,
        5,
        5,
        8,
        'our own fan M36C: 148 x 148, 57.5 deep behind the door, opening 124 x 124 and four holes, see fan_holes(). The bought Leipole FK5522.024 has the same opening, its depth is an assumption',
    ),
    'exhaust filter': (
        150,
        150,
        30,
        5,
        5,
        0,
        'our own exhaust filter V120: 148 x 148, 18 before the door and its nuts behind it, opening 125 x 125 and four holes as round the fan. The bought STEGO EF 118 has the same opening and is 16 deep',
    ),
    'residual current breaker': (36, 85, 70, 5, 5, 3, 'usual size of a rail breaker'),
    'LC1D25BD': (45, 85, 130, 10, 10, 6, 'Schneider data sheet'),
    'MOSAIC M1S': (22.5, 99, 115, 10, 10, 3, 'manual, module 22.5 mm'),
    'relay 4 changeover': (27, 80, 80, 5, 5, 1, 'assumption'),
    'DIO8 module': (71, 91, 60, 5, 5, 2, 'assumption'),
    'battery unit': (60, 125, 120, 20, 20, 10, 'assumption'),
    'RS485 port 8 lines': (100, 91, 40, 5, 5, 2, 'assumption'),
    'fuse block 12': (85, 165, 45, 5, 5, 3, 'assumption, measure the block'),
    'terminal': (5.2, 45, 45, 5, 5, 0, 'usual size 2.5 mm2'),
    'mains terminal': (10.2, 50, 50, 5, 5, 0, 'usual size 10 mm2'),
    'mains filter': (110, 250, 90, 10, 10, 10, 'assumption'),
    'bar with 24 screws': (233, 25, 30, 5, 5, 0, 'Tesla NB-24, length 233 mm, rest assumption'),
    'small computer': (130, 140, 45, 10, 10, 15, 'assumption'),
    'USB network adapter': (25, 70, 16, 10, 10, 1, 'assumption, held by a cable tie'),
    'DDR-60G-12': (52.5, 90, 54.5, 10, 10, 5, 'Mean Well data sheet'),
    'network switch 16 ports': (100, 180, 30, 10, 10, 12, 'assumption'),
    'rail board R1': (
        160,
        120,
        45,
        5,
        5,
        2,
        'our own board R1-M on spacers of 10 mm, electronics/R1. Height with its plugs is an assumption',
    ),
    'thermometer': (
        10,
        10,
        85,
        0,
        0,
        0,
        'our own: a bead of 3 mm at the end of its two wires, 20 mm in front of the cover, held by a cable tie on a glued base',
    ),
}


FAN_AT = (
    (1, 150),
    (2, 500),
)  # number and x of the left edge of each fan in a door that cabinet_air.csv does not have yet, see fans_of()
FAN_Y, OUT_Y = 60, 990  # their lower edges: fans at the bottom, filters at the top
FAN_SQUARE, FAN_HOLE = (
    132,
    4.5,
)  # mm: the four screws M4 x 12 of our own fan M36C and of our exhaust filter V120, Motors/made


def fans_of(name, what='fan'):
    """FAN_AT for the door of this cabinet, from the one table of all fans and exhaust filters. what: fan or filter."""
    r = next(
        (
            r
            for r in csv.DictReader(open(H / 'Motors/inputs/cabinet_air.csv', encoding='utf-8-sig', newline=''))
            if r['cabinet'] == name
        ),
        None,
    )
    return (
        tuple((i, int(x) - SIZE['filter fan'][0] // 2) for i, x in enumerate(r[f'{what}_x'].split(), 1))
        if r
        else FAN_AT
    )


def limit(kinds):
    """°C that the weakest part in a cabinet takes, from the data sheets in Motors/inputs/cabinet_limits.csv. At most INSIDE_C, because some parts have no figure."""
    L = csv.DictReader(open(H / 'Motors/inputs/cabinet_limits.csv', encoding='utf-8-sig', newline=''))
    return min(
        [
            INSIDE_C,
            *(int(r['high_C']) for r in L if r['counts'] == 'limit' and any(re.fullmatch(r['kind'], k) for k in kinds)),
        ]
    )


def fan_holes(x, y):
    """Middles of the four holes round the opening of a fan with its middle at x, y. The frame of a bought fan is 150 wide and covers them."""
    a = FAN_SQUARE / 2
    return [(x + i, y + j) for j in (-a, a) for i in (-a, a)]


class Cabinet:
    """Fills rows from the top. A row is a rail between two ducts."""

    def __init__(s, name):
        s.name, s.y, s.items, s.ducts = name, PLATE[1], [], []

    def duct(s, high):
        s.y -= high
        s.ducts.append((0, s.y, PLATE[0], high))

    def row(s, things, gap=5, duct=DUCT[0], start=5):
        """things: [(name, kind)]. duct: height of the duct under the row. start: mm from the duct at the left."""
        up = max(SIZE[k][3] for _, k in things)
        down = max(SIZE[k][4] for _, k in things)
        high = max(SIZE[k][1] for _, k in things)
        x, mid = SIDE + start, s.y - up - high / 2
        for n, k in things:
            w, h, d = SIZE[k][:3]
            s.items.append(
                dict(
                    cabinet=s.name,
                    device=n,
                    kind=k,
                    on='plate',
                    x=round(x, 1),
                    y=round(mid - h / 2, 1),
                    width=w,
                    height=h,
                    depth=d,
                )
            )
            x += w + (
                gap
                if k not in ('terminal', 'mains terminal', 'breaker 1P+N', 'residual current breaker', 'DC breaker')
                else 0
            )
        s.y -= up + high + down
        if duct:
            s.duct(duct)

    def wall(s, things):
        """Devices on the left side wall, 300 mm deep, one above the other."""
        y = PLATE[1] - 10
        for n, k in things:
            w, h, d = SIZE[k][:3]
            y -= h + 15
            s.items.append(
                dict(cabinet=s.name, device=n, kind=k, on='side wall', x=60, y=y, width=w, height=h, depth=d)
            )

    def door(s, things):
        """Devices in the door: (name, kind, x and y of the lower left corner of the part, from the lower left corner of the door seen from the front)."""
        for n, k, x, y in things:
            w, h, d = SIZE[k][:3]
            s.items.append(dict(cabinet=s.name, device=n, kind=k, on='door', x=x, y=y, width=w, height=h, depth=d))

    def air(s):
        """Fans blow in at the bottom, filters let out at the top."""
        s.door([(f'{s.name} fan {i}', 'filter fan', x, FAN_Y) for i, x in fans_of(s.name)])
        s.door([(f'{s.name} outlet {i}', 'exhaust filter', x, OUT_Y) for i, x in fans_of(s.name, 'filter')])


class Strip:
    """Terminals joined by a comb. Both clamping points of each are used, so two wires for a terminal."""

    def __init__(s, cab, name):
        s.cab, s.name, s.n = cab, name, 0

    def next(s):
        s.n += 1
        return s.name, f'{(s.n + 1) // 2}.{2 - s.n % 2}'


def layout(W, fuse, strips, bars):
    circuits, drives, feeds = rd('circuits.csv'), rd('drives.csv'), rd('feeds.csv')
    units = C.OrderedDict()
    for r in drives:
        units.setdefault(r['drive'].split('.')[0], 'CL57E-4A' if '.' in r['drive'] else 'A6-EC servo drive')
    back = {r['axis'] for r in rd('stopping.csv') if float(r['braking_resistor_W']) > 0}
    ends = {(w[0], d, t.split('.')[0]) for w in W for d, t in ((w[1], w[2]), (w[3], w[4]))}
    own = lambda c, name: [
        (f'{name}:{i}', 'terminal') for i in sorted(int(t) for k, d, t in ends if k == c and d == name)
    ]
    lone = ('X12', 'X12Z', 'X230N')  # these stand apart from the others
    teeth = lambda c, which='': [
        (f'{s.name}:{i + 1}', 'terminal')
        for s in strips
        if s.cab == c
        and (
            s.name in lone and s.name.startswith(which)
            if which in lone
            else s.name not in lone and (s.name[-1] in '+-') == bool(which)
        )
        for i in range((s.n + 1) // 2)
    ]
    cabs = []
    for c in ('D1', 'D2'):
        k = Cabinet(c)
        g = [r['circuit'] for r in circuits if r['cabinet'] == c and r['supply'].startswith('48 V')]
        clamp = sorted(
            {r['breaker'] for r in drives if r['axis'] in back and r['drive'].startswith(c) and r['breaker'] in g}
        )
        k.row([(f'G:{x}', 'NDR-480') for x in g] + [(f'Q:{x}', 'DC breaker') for x in g])
        step = [u for u, t in units.items() if u.startswith(c) and t == 'CL57E-4A']
        half = math.ceil(len(step) / 2)
        for part in (step[:half], step[half:]):
            k.row([(u, 'CL57E-4A') for u in part])
        servo = [(u, 'A6-EC servo drive') for u, t in units.items() if u.startswith(c) and t != 'CL57E-4A']
        heat = [
            (f'V:{u}', 'braking resistor')
            for u, _ in servo
            if any(r['drive'] == u and r['axis'] in back for r in drives)
        ]
        k.row(
            servo
            + heat
            + [(f'V:{x}', 'braking clamp') for x in clamp]
            + own(c, 'X230')
            + own(c, 'X24R')
            + teeth(c, '+-'),
            duct=SMALL,
        )
        k.row(teeth(c), duct=SMALL)
        k.row([(b, 'bar with 24 screws') for b in bars[c]], duct=0)
        boards = sorted({d for w in W if w[0] == c for d in (w[1], w[3]) if d.startswith('KB')})
        k.wall([(b, 'relay board 16') for b in boards])
        k.air()
        cabs.append(k)
    p = Cabinet('power')
    rcd = sorted({r['residual_device'] for r in circuits})
    p.row(
        [('FB0', 'breaker C32 3P+N')]
        + [(r, 'residual current breaker') for r in rcd]
        + [(f"FB:{r['circuit']}", 'breaker 1P+N') for r in circuits if r['breaker'] != SMALLEST],
        0,
        SMALL,
        0,
    )
    p.row([(f"G:{r['circuit']}", 'NDR-480') for r in circuits if r['supply'] == '24 V 480 W'], duct=SMALL)
    warm = [f['feed'] for f in feeds if f['protection'].startswith('breaker')]
    p.row(
        [
            *(('FC', 'breaker C25 3P+N') for _ in cells_feed()[:1]),
            ('K1', 'LC1D25BD'),
            ('K2', 'LC1D25BD'),
            ('A1', 'MOSAIC M1S'),
            *((k, 'relay 4 changeover') for k in ('K3', 'K5', 'K6')),
            ('G9', 'battery unit'),
            ('A2', 'DIO8 module'),
            ('A3', 'RS485 port 8 lines'),
            *((f'Q:{n}', 'DC breaker') for n in warm),
        ],
        duct=SMALL,
    )
    blocks = sorted(
        {
            (d, t)
            for w in W
            if w[0] == 'power'
            for d, t in ((w[1], w[2]), (w[3], w[4]))
            if re.fullmatch(r'F\d+', d) and t == '+'
        },
        key=lambda b: int(b[0][1:]),
    )
    half = math.ceil(len(blocks) / 2)
    small = [(f"FB:{r['circuit']}", 'breaker C2 1P+N') for r in circuits if r['breaker'] == SMALLEST]
    p.row([(b, 'fuse block 12') for b, _ in blocks[:half]], duct=SMALL)
    p.row(
        [(b, 'fuse block 12') for b, _ in blocks[half:]] + small + [('G12', 'DDR-60G-12')] + teeth('power', 'X12'),
        duct=SMALL,
    )
    xs = {r[e + '_terminal'] for r in rd('Safety/wiring.csv') for e in ('from', 'to') if r[e + '_device'] == 'XS'}
    p.row(
        [(f'X400:{t}', 'mains terminal') for t in ('L1', 'L2', 'L3', 'N', 'PE')]
        + [(n, 'mains terminal') for n, _ in teeth('power', 'X230N')]
        + [(f'XS:{i + 1}', 'terminal') for i in range(len(xs))]
        + teeth('power'),
        duct=SMALL,
    )
    p.row([(b, 'bar with 24 screws') for b in bars['power'][:2]], duct=0)
    p.air()
    p.door([('Q0', 'main switch 63 A', 355, 700)])
    p.wall(
        [
            ('PC1', 'small computer'),
            ('PC2', 'small computer'),
            ('PC3', 'small computer'),
            ('SW1', 'network switch 16 ports'),
            ('G:P-H1', 'RSP-1000-48'),
        ]
    )
    f = SIZE['mains filter']
    pc, a = next(i for i in p.items if i['device'] == 'PC1'), SIZE['USB network adapter']
    p.items.append(dict(cabinet='power', device='N1', kind='USB network adapter', on='side wall', x=pc['x'] + pc['width'] + 20, y=pc['y'] + 30, width=a[0], height=a[1], depth=a[2]))  # fmt: skip
    p.items.append(
        dict(
            cabinet='power',
            device='Z1',
            kind='mains filter',
            on='right wall',
            x=60,
            y=PLATE[1] - 300,
            width=f[0],
            height=f[1],
            depth=f[2],
        )
    )
    a = SIZE['bar with 24 screws']
    for i, b in enumerate(bars['power'][2:]):  # the row at the bottom has room for two
        p.items.append(dict(cabinet='power', device=b, kind='bar with 24 screws', on='right wall', x=5, y=PLATE[1] - 360 - 60 * i, width=a[0], height=a[1], depth=a[2]))  # fmt: skip
    a = SIZE['rail board R1']  # reads the thermometers, Control/air.csv
    p.items.append(dict(cabinet='power', device='A4', kind='rail board R1', on='right wall', x=60, y=PLATE[1] - 560, width=a[0], height=a[1], depth=a[2]))  # fmt: skip
    cabs.append(p)
    a = SIZE['thermometer']
    for (
        k
    ) in (
        cabs
    ):  # in front of the first duct: under the residual current breakers, or under the filters where the air leaves
        x = next((i['x'] + i['width'] / 2 for i in k.items if i['device'] == rcd[-1]), PLATE[0] / 2)
        _, y, _, h = k.ducts[0]
        k.items.append(dict(cabinet=k.name, device=f'{k.name} thermometer', kind='thermometer', on='duct cover', x=round(x - a[0] / 2, 1), y=round(y + h / 2 - a[1] / 2, 1), width=a[0], height=a[1], depth=a[2]))  # fmt: skip
    return cabs


def thermometers(w, comb, zero):
    """The rail board A4 and the thermistors that tell how warm the cabinets are. Channel, plug and pin as in Electrical/cabinet_board.csv, limits in Control/air.csv."""
    P, WH, BN = 'power', 'white', 'brown'
    w(P, *comb(P, 'X24C'), 'A4', 'J1: 1', 0.5, 'blue', 'supply of the board that reads the thermometers')
    w(P, 'A4', 'J1: 3', *zero(), 0.5, 'white-blue', 'supply of the board that reads the thermometers')
    for pin, t, col in ((1, 'A', WH), (2, 'B', BN)):
        w(P, 'A2', t, 'A4', f'J2: {pin}', 0.25, col, 'RS485 line 8, on to the board that reads the thermometers')
    for name, plug, pin in (('power', 'J10', 1), ('D1', 'J10', 6), ('D2', 'J11', 1), ('room', 'J11', 6)):
        use = 'cable 2 x 0.25 mm2, ' * (name != P) + (
            'thermometer of the room' if name == 'room' else f'thermometer in {name}'
        )
        w(
            P,
            'A4',
            f'{plug}: {pin + 2}',
            f'{name} thermometer',
            1,
            0.25,
            WH,
            use + f'. In the same crimp: 10 kohm from {plug}: {pin + 3}, 5 V',
        )
        w(P, 'A4', f'{plug}: {pin + 1}', f'{name} thermometer', 2, 0.25, BN, use)
    w(P, 'A4', 'J10: 4', 'A4', 'J7: 3', 0.25, 'white', 'the board measures the 5 V of its thermometers')


LOOP = 'loop from breaker to breaker'


def cells_feed():
    """What the cells cabinet takes from the power cabinet: rows of Electrical/Cells/wires.csv, none if there are no cells."""
    p = E / 'Cells/wires.csv'
    R = rd('Cells/wires.csv') if p.exists() else []
    return [r for r in R if r['from_device'].startswith('power ') or r['to_device'].startswith('power ')]


def taps(R):
    """Where each residual current device gets its phase. R: [(device, phase, a stop switches it off)]. A clamp takes two wires at most, so the third goes on from the first."""
    seen, out = C.defaultdict(list), {}
    for r, phase, off in R:
        n = int(phase[1])
        a = (
            ('K2', f'{2 * n}/T{n}') if off else ('K1', f'{2 * n - 1}/{phase}')
        )  # the line side of K1 stays live in a stop
        room = 2 if off else 1
        L = seen[a]
        out[r] = a if len(L) < room else (L[len(L) - room], '1')
        L.append(r)
    return out


def connections(fuse):
    """[(cabinet, device, terminal, device, terminal, mm2, colour, use)], places of the fuses, strips, bars, clamps of the safety circuit"""
    circuits, drives, feeds, homes = rd('circuits.csv'), rd('drives.csv'), rd('feeds.csv'), rd('home_sensors.csv')
    W = []
    w = lambda c, a, i, b, j, q, col, use: W.append((c, a, str(i), b, str(j), q, col, use))
    BK, BL, PE, DC, DZ = 'black', 'light blue', 'green-yellow', 'blue', 'white-blue'
    P = 'power'
    wide = lambda q: f'{max(float(q), 1):g}'  # wires inside a cabinet have at least 1 mm2
    for n, x in enumerate(('L1', 'L2', 'L3', 'N')):
        col = BL if x == 'N' else BK
        a, b = 2 * n + 1, 2 * n + 2
        w(P, 'X400', x, 'Q0', a, 6, col, 'mains in')
        w(P, 'Q0', b, 'FB0', a, 6, col, 'mains in')
        w(P, 'FB0', b, 'Z1', x, 6, col, 'mains in')
    w(P, 'X400', 'PE', 'PE1', 1, 10, PE, 'earth of the building')
    w(P, 'Z1', 'PE', 'PE1', 2, 10, PE, 'earth of the filter')
    for n, x in enumerate(('L1', 'L2', 'L3')):
        a, b = f'{2 * n + 1}/{x}', f'{2 * n + 2}/T{n + 1}'
        w(P, 'Z1', x + "'", 'K1', a, 6, BK, 'to everything that a stop switches off')
        w(P, 'K1', b, 'K2', a, 6, BK, 'both contactors in series')
    pe = C.Counter(power=2)
    strips, bars = {}, C.defaultdict(list)

    def comb(cab, name):
        return strips.setdefault((cab, name), Strip(cab, name)).next()

    def earth(cab, dev, term, q=2.5):
        w(cab, dev, term, *bar(cab), q, PE, 'earth')

    def bar(cab):
        pe[cab] += 1
        return f'PE{(pe[cab] - 1) // 24 + 1}', (pe[cab] - 1) % 24 + 1

    first = {c['residual_device']: c for c in reversed(circuits)}
    tap = taps([(r, first[r]['phase'], not first[r]['contactors'].startswith('none')) for r in sorted(first)])
    for r in sorted({c['residual_device'] for c in circuits}):
        c = next(c for c in circuits if c['residual_device'] == r)
        w(P, *tap[r], r, '1', 6, BK, 'stays on in a stop' if c['contactors'].startswith('none') else 'behind both contactors')  # fmt: skip
        w(P, *comb(P, 'X230N'), r, 'N', 6, BL, 'neutral')
        same = [c['circuit'] for c in circuits if c['residual_device'] == r]
        assert len({c['phase'] for c in circuits if c['residual_device'] == r}) == 1, r
        last = (r, '2', "N'")
        for x in same:  # loops from breaker to breaker. They stand behind the main breaker only, so they have its size
            if next(c['breaker'] for c in circuits if c['circuit'] == x) == SMALLEST:
                for t, n, col in (('2', '1', BK), ("N'", 'N', BL)):
                    w(P, r, t, f'FB:{x}', n, 6, col, 'to the breaker beside the fuse blocks')
                continue
            w(P, last[0], last[1], f'FB:{x}', '1', 6, BK, LOOP)
            w(P, last[0], last[2], f'FB:{x}', 'N', 6, BL, LOOP)
            last = (f'FB:{x}', '1', 'N')
    xm, xr = C.Counter(), C.Counter()
    for c in circuits:
        k, x = c['cabinet'], c['circuit']
        if k == P:
            if c['supply'] == '230 V sockets':
                use, a = 'cable 3 x 1.5 mm2 to the sockets of the USB hubs, live with the stop pressed', f'FB:{x}'
                for i in range(1, int(c['feeds'].split()[0]) + 1):
                    s = f'socket {i}'
                    w(P, a, '2' if i == 1 else 'L', s, 'L', 1.5, 'brown', use)
                    w(P, a, "N'" if i == 1 else 'N', s, 'N', 1.5, BL, use)
                    w(P, *(bar(P) if i == 1 else (a, 'PE')), s, 'PE', 1.5, PE, use)
                    a = s
                continue
            if c['supply'].startswith('230 V'):
                on = c['contactors'] != 'behind both'
                use = 'cable 3 x 1.5 mm2 to the ' + (
                    'controller of the oven, live with the stop pressed' if on else 'oven fan'
                )
                w(P, f'FB:{x}', '2', 'rail N09', f'{x}:L', 1.5, 'brown', use)
                w(P, f'FB:{x}', "N'", 'rail N09', 'P-C1:N' if on else 'X:N', 1.5, BL, use)
                earth(P, 'rail N09', 'X:PE', 1.5)
                continue
            w(P, f'FB:{x}', '2', f'G:{x}', 'L', 2.5, BK, 'supply 230 V')
            w(P, f'FB:{x}', "N'", f'G:{x}', 'N', 2.5, BL, 'supply 230 V')
            earth(P, f'G:{x}', 'PE')
            continue
        a = xm[k] + 1
        xm[k] += 3
        cable = f'cable 3 x 1.5 mm2 from the power cabinet, {x}'
        w(k, f'power FB:{x}', '2', 'X230', a, 1.5, 'brown', cable)
        w(k, f'power FB:{x}', "N'", 'X230', a + 1, 1.5, BL, cable)
        b, screw = bar(P)
        w(k, f'power {b}', screw, 'X230', a + 2, 1.5, PE, cable)
        w(k, 'X230', a + 2, *bar(k), 2.5, PE, 'earth of the cable')
        if c['supply'].startswith('48'):
            w(k, 'X230', a, f'G:{x}', 'L', 2.5, BK, 'supply 230 V')
            w(k, 'X230', a + 1, f'G:{x}', 'N', 2.5, BL, 'supply 230 V')
        else:
            mine = [d['drive'] for d in drives if d['breaker'] == x]
            for b, d in zip(['', *mine], mine):
                w(
                    k,
                    b or 'X230',
                    'L1' if b else a,
                    d,
                    'L1',
                    2.5,
                    BK,
                    'supply of the servo drives, loops from drive to drive',
                )
                w(
                    k,
                    b or 'X230',
                    'L3' if b else a + 1,
                    d,
                    'L3',
                    2.5,
                    BL,
                    'supply of the servo drives, loops from drive to drive',
                )
    # 24 V: every supply feeds fuse blocks of its own. Plus and zero of a cable stand on the same number of the same block
    no, zero = {}, 0
    Z = lambda: comb(P, 'X0V')
    for s in C.OrderedDict((f['starts_at'], 1) for f in fuse):
        g = 'G9' if s == 'battery unit' else 'G:' + s
        zero += 1
        w(P, g, 'out -' if g == 'G9' else '-V', 'X0B', zero, 6, DZ, 'zero of 24 V')
        for n, f in enumerate(f for f in fuse if f['starts_at'] == s):
            if n % 12 == 0:
                b = f'F{len({k[0] for k in no.values()}) + 1}'
                zero += 1
                if n < 24:  # a supply has two clamps for its plus. The third block hangs on the first one
                    w(P, g, 'out +' if g == 'G9' else '+V', b, '+', 6, DC, f'24 V of {g}')
                else:
                    w(P, f'F{int(b[1:]) - 2}', '+', b, '+', 6, DC, f'24 V of {g}')
                w(P, b, '-', 'X0B', zero, 6, DZ, 'zero bar of the block')
            no[f['feed']] = (b, n % 12 + 1)
    zero += 1
    w(P, 'X0B', zero, *bar(P), 6, PE, 'zero of 24 V on earth, here and nowhere else')
    inside = {
        'Battery unit': ('G9', 'in +', 'in -'),
        'Safety circuit': ('X24S', None, None),
        'Door locks and lamps': ('X24L', None, None),
    }
    for f in fuse:
        (b_, i), q, to = no[f['feed']], f['cable_mm2'], f['goes_to']
        zz = b_, f'zero {i}'
        if f['feed'] in inside:
            d, a, b = inside[f['feed']]
            q = wide(q)
            w(P, b_, i, *((d, a) if a else comb(P, d)), q, DC, f['carries'])
            if b:
                w(P, d, b, *zz, q, DZ, f['carries'])
            continue
        if f['feed'] == 'Computers and network':
            w(P, b_, i, *comb(P, 'X24C'), wide(q), DC, f['carries'])
            for d in ('PC1', 'PC2', 'SW1', 'A3'):
                if d != 'A3':  # such boxes take 12 V: TL-SG116 by its data sheet 12 V 1 A
                    w(P, *comb(P, 'X12'), d, '+', 1, DC, '12 V, over the plug of its own supply')
                    w(P, d, '-', *comb(P, 'X12Z'), 1, DZ, '12 V, over the plug of its own supply')
                    continue
                w(P, *comb(P, 'X24C'), d, '+', 1, DC, 'supply')
                w(P, d, '-', *Z(), 1, DZ, 'supply')
            continue
        if f['feed'] == 'Cabinet fans':
            w(P, b_, i, *comb(P, 'X24F'), wide(q), DC, f['carries'])
            for n, _ in fans_of(P):
                w(P, *comb(P, 'X24F'), f'power fan {n}', '+', 1, DC, 'fan in the door')
                w(P, f'power fan {n}', '-', *Z(), 1, DZ, 'fan in the door')
            for c in ('D1', 'D2'):
                cable = f'cable 2 x 0.75 mm2, fans of {c}'
                w(P, *comb(P, 'X24F'), f'{c} fan 1', '+', 0.75, DC, cable)
                w(P, f'{c} fan 1', '-', *Z(), 0.75, DZ, cable)
                for n, _ in fans_of(c)[1:]:
                    w(c, f'{c} fan {n - 1}', '+', f'{c} fan {n}', '+', 1, DC, 'fan in the door')
                    w(c, f'{c} fan {n - 1}', '-', f'{c} fan {n}', '-', 1, DZ, 'fan in the door')
            continue
        if to.startswith('relay board'):
            b, c = re.match(r'relay board (\d+) in (D\d)', to).groups()
            a = xr[c] + 1
            xr[c] += 2
            cable = f'cable 2 x {q} mm2, {f["feed"]}'
            w(P, b_, i, f'{c} X24R', a, q, DC, cable)
            w(P, f'{c} X24R', a + 1, *zz, q, DZ, cable)
            q = wide(q)
            w(c, 'X24R', a, f'KB{b}', '24V', q, DC, 'relay board and its common contacts, switched by a stop')
            w(c, 'X24R', a + 1, f'KB{b}', '0V', q, DZ, 'relay board')
            w(c, f'KB{b}', '24V', *comb(c, 'XH'), 1, DC, 'plus of the home switches') if b == '1' else None
            w(c, f'KB{b}', '0V', *comb(c, 'XZ'), q, DZ, 'zero of brakes and inputs')
            continue
        k = {'electronics': (1, 2)}.get(f['carries'], (3, 4))
        w(P, b_, i, to, f'X1:{k[0]}', q, DC, f['feed'])
        w(P, to, f'X1:{k[1]}', *zz, q, DZ, f['feed'])
    # each wire of the safety circuit that ends at one of these strips gets a clamp of its own there
    safe = [
        dict(wire=r['wire'], end=e, device=r[e + '_device'], clamp=comb(P, r[e + '_device'])[1])
        for r in rd('Safety/wiring.csv')
        for e in ('from', 'to')
        if r[e + '_device'] in STRIPS
    ]
    for i in range(math.ceil(strips[P, 'X0V'].n / 16)):
        zero += 1
        w(P, 'X0B', zero, *Z(), 2.5, DZ, 'bar to the comb, one link for eight terminals')
    assert zero <= 24, 'more wires than screws on the bar X0B'
    bars[P].append('X0B')
    for f in feeds:
        if f['protection'].startswith('breaker'):
            r = f['goes_to']
            w(P, 'G:P-H1', '+V', f"Q:{f['feed']}", '1', 6, BK, '48 V for the heaters')
            w(P, f"Q:{f['feed']}", '2', r, 'X48:+', f['cable_mm2'], BK, f['feed'])
            w(P, r, 'X48:0V', 'G:P-H1', '-V', f['cable_mm2'], BK, f['feed'] + ', return')
    # EtherCAT from drive to drive, RS485 and network
    units = list(C.OrderedDict((d['drive'].split('.')[0], 1) for d in sorted(drives, key=lambda d: d['drive'])))
    last = ('power PC1', 'LAN2')
    for u in units:
        w(u[:2], *last, u, 'IN', 'Cat 6', 'cable', 'EtherCAT from drive to drive')
        last = (u, 'OUT')
    for a, b in (('PC1', 'A3'),):
        w(P, a, 'USB1', b, 'USB', 'USB', 'cable', 'RS485 ports')
    for i, n in enumerate(('PC1', 'PC2', 'PC3')):
        w(
            P, 'N1' if n == 'PC1' else n, 'LAN' if n == 'PC1' else 'LAN1', 'SW1', i + 1, 'Cat 6', 'cable', 'network'
        )  # both ports of PC1 belong to the drives
    for t in 'AB':
        w(
            P,
            'A3',
            f'8{t}',
            'A2',
            t,
            0.25,
            'white' if t == 'A' else 'brown',
            'RS485 line 8, first the module that reads the safety state',
        )
        for n in range(1, 8):
            w(
                P,
                'A3',
                f'{n}{t}',
                f'line {n}',
                f'X:{t}',
                0.25,
                'white' if t == 'A' else 'brown',
                f'RS485 line {n}, first rail of Control/address.csv',
            )
    # drives
    fast = {r['axis'] for r in homes}
    back = {r['axis'] for r in rd('stopping.csv') if float(r['braking_resistor_W']) > 0}
    clamps = {d['breaker'] for d in drives if d['axis'] in back and '.' in d['drive']}
    group = {}
    kb = C.Counter()
    PIN = {1: (1, 7), 2: (2, 8), 3: (15, 21), 4: (16, 22)}
    for d in sorted(drives, key=lambda d: d['drive']):
        c, u = d['drive'][:2], d['drive'].split('.')[0]
        m = f"{d['motor_label']}"
        if '.' not in d['drive']:
            earth(c, u, 'PE')
            if d['axis'] in back:
                w(c, u, 'P', f'V:{u}', '1', 2.5, BK, 'braking resistor of the servo drive, up to 410 V')
                w(c, f'V:{u}', '2', u, 'C', 2.5, BK, 'braking resistor of the servo drive, up to 410 V')
                earth(c, f'V:{u}', 'housing')
            w(c, u, 'U V W PE', 'motor ' + m, 'plug', 'cable', 'cable', f"motor cable {d['cable_m']} m")
            w(
                c,
                u,
                'CN2',
                'motor ' + m,
                'encoder plug',
                'cable',
                'cable',
                'encoder cable, brake wires in the motor cable',
            )
            continue
        g = d['breaker']
        if g not in group:
            group[g] = 0
            w(c, f'G:{g}', '+V', f'Q:{g}', '1', 2.5, BK, '48 V')
            w(c, f'Q:{g}', '2', *comb(c, f'{g}+'), 2.5, BK, '48 V')
            w(c, f'G:{g}', '-V', *comb(c, f'{g}-'), 2.5, BK, 'zero of 48 V')
            earth(c, f'G:{g}', 'PE')
            if g in clamps:
                w(c, *comb(c, f'{g}+'), f'V:{g}', '+UB', 2.5, BK, 'braking clamp, set to 52 V')
                w(c, f'V:{g}', 'GND', *comb(c, f'{g}-'), 2.5, BK, 'braking clamp, zero')
        if u not in group:
            group[u] = 1
            w(c, *comb(c, f'{g}+'), u, 'VDC', 2.5, BK, '48 V, one wire for each drive')
            w(c, u, 'GND', *comb(c, f'{g}-'), 2.5, BK, 'zero of 48 V')
            w(c, u, '13 DICOM', *comb(c, 'XZ'), 1, DZ, 'inputs see 24 V as on')
            w(c, u, '11 DOCOM', *comb(c, 'XZ'), 1, DZ, 'zero of the brake outputs')
            earth(c, u, 'housing')
        a = int(d['drive'].split('.')[1])
        w(c, u, f'motor plug {a}', 'motor ' + m, 'A+ A- B+ B-', 'cable', 'cable', f"motor cable {d['cable_m']} m")
        w(c, u, f'encoder plug {a}', 'motor ' + m, 'encoder plug', 'cable', 'cable', f"encoder cable {d['cable_m']} m")
        s, near = 'home switch ' + d['axis'], d['axis'] in fast  # brake wires run in the motor cable
        q = 0.44 if near else 0.22  # the maker of the sensor asks for at least AWG 22 behind its own 2 m
        n = f"cable 4 x {q} mm2, {d['drive']}"
        w(c, *comb(c, 'XH'), s, '+' if near else 'C', q, 'red', n)
        w(c, s, 'out' if near else 'NO', u, f'{PIN[a][0]} {a}DI1', q, 'blue', n)
        if near:
            w(c, s, '-', *comb(c, 'XZ'), q, 'black', n)
        if d['brake'] == 'yes':
            kb[c] += 1
            b, k = (kb[c] - 1) // 16 + 1, (kb[c] - 1) % 16 + 1
            w(c, u, f'{PIN[a][1]} {a}DO1', f'KB{b}', f'IN{k}', 0.5, DC, 'the drive opens its brake itself')
            w(c, f'KB{b}', f'NO{k}', 'motor ' + m, 'brake +', 'cable', 'brake wire', 'in the motor cable')
            w(c, 'motor ' + m, 'brake -', *comb(c, 'XZ'), 'cable', 'brake wire', 'in the motor cable')
    # at the end, so that the numbers of all other wires stay
    w(last[0][:2], *last, leads.PC, 'LAN1', 'Cat 6', 'cable', leads.RING)
    w(P, 'PC1', 'USB2', 'N1', 'USB', 'USB', 'cable', 'network of the house')
    w(P, *comb(P, 'X24C'), 'G12', '+Vin', 1, DC, 'supply of the 12 V converter')
    w(P, 'G12', '-Vin', *Z(), 1, DZ, 'supply of the 12 V converter')
    w(P, 'G12', '+Vo', *comb(P, 'X12'), 1, DC, '12 V')
    w(P, *comb(P, 'X12Z'), 'G12', '-Vo', 1, DZ, 'zero of 12 V')
    w(P, 'Z1', "N'", *comb(P, 'X230N'), 6, BL, 'neutral')
    for t in 'AB':  # the last line goes over the module and the board in this cabinet and then to the rails
        w(P, 'A4', f'J2: {4 if t == "A" else 5}', 'line 8', f'X:{t}', 0.25, 'white' if t == 'A' else 'brown', 'RS485 line 8, first rail of Control/address.csv')  # fmt: skip
    # feed and signals of the cells cabinet, from its own list. The other end of each cable stands there
    for r in cells_feed():
        far = r['cable'] != 'cabinet'
        ends = []
        for d, t in ((r['from_device'], r['from_terminal']), (r['to_device'], r['to_terminal'])):
            d, here = d.removeprefix('power '), d.startswith('power ')
            ends += comb(P, d) if d in ('X230N', 'X0V') else bar(P) if d == 'PE' else (d if here else f'cells cabinet {d}', t)  # fmt: skip
        q = r['mm2'] if r['mm2'] == 'cable' else float(r['mm2'])
        w(P, *ends, q if q == 'cable' else f'{q:g}', q if q == 'cable' else r['colour'], f"{'cable ' + r['cable'] + ', ' if far else ''}{r['use']}. Cells wire {r['wire']}")  # fmt: skip
    thermometers(w, comb, Z)
    for c in pe:
        bars[c] += [f'PE{i + 1}' for i in range(math.ceil(pe[c] / 24))]
    order = sorted(strips.values(), key=lambda s: (s.cab, s.name))
    return W, no, order, bars, safe


def earths(W):
    """Every metal part with its own wire to a bar. The first bars stand on the frame: 23 wires and the main bond on 24 screws."""
    R = []
    for c in ('power', 'D1', 'D2'):
        for x, q in (('mounting plate', 6), ('door', 6), ('housing', 6)):
            R.append((x + ' of cabinet ' + c, 'bar in ' + c, q, 'toothed washer on bare metal'))
    R += [('bar in D1', 'bar in power', 10, ''), ('bar in D2', 'bar in power', 10, '')]
    parts = [u for r in rd('rails.csv') for u in r['serves'].split()]
    wire = [(f'machine {p}', 6, 'ring lug M6, toothed washer, paint taken off') for p in parts]
    wire += [
        (f'mat and wrist strap, {s}', 1, '1 Mohm in the cord, plug that fits nothing else')
        for s in ('solder bench', 'board test bench')
    ]
    wire += [(f'door frame {s}', 6, 'the door itself over a flat strap') for s in ('front', 'back', 'left end')]
    n = math.ceil(len(wire) / 23)
    for i in range(n):
        R.append((f'frame bar {i + 1}', 'bar in power', 10, 'main bond of the frame of the line'))
    R += [(p, f'frame bar {i // 23 + 1}', q, how) for i, (p, q, how) in enumerate(wire)]
    for r in rd('rails.csv'):
        R.append((f"mounting rail {r['rail']}", f"machine {r['serves'].split()[0]}", 2.5, 'end clamp with earth foot'))
    return R, n


def misfits(cabs):
    """Devices that hang over the plate, stand on each other or are too deep."""
    bad = []
    for c in cabs:
        bad += [f'{c.name}: rows are {-c.y:.0f} mm too high'] if c.y < 0 else []
        P = [i for i in c.items if i['on'] == 'plate']
        for n, i in enumerate(P):
            if i['x'] < SIDE or i['x'] + i['width'] > PLATE[0] - SIDE or i['y'] < 0 or i['depth'] > DEEP:
                bad.append(f"{c.name} {i['device']} does not fit, right edge {i['x'] + i['width']:.0f}")
            bad += [
                f"{c.name} {i['device']} on {j['device']}"
                for j in P[n + 1 :]
                if i['x'] < j['x'] + j['width'] - 0.1
                and j['x'] < i['x'] + i['width'] - 0.1
                and i['y'] < j['y'] + j['height']
                and j['y'] < i['y'] + i['height']
            ]
        for d in (i for i in c.items if i['on'] == 'door'):  # what stands in the door reaches over the plate
            x, y = d['x'] - EDGE, d['y'] - EDGE
            over = [i for i in P if i['x'] < x + d['width'] and x < i['x'] + i['width'] and i['y'] < y + d['height'] and y < i['y'] + i['height']]  # fmt: skip
            bad += [
                f"{c.name} {d['device']} in the door touches {i['device']}"
                for i in over
                if d['depth'] + i['depth'] > DEEP
            ]
            if min(d['x'], d['y']) < 40 or d['x'] + d['width'] > DOOR[0] - 40 or d['y'] + d['height'] > DOOR[1] - 40:
                bad.append(f"{c.name} {d['device']} is too near to the edge of the door")
        for on in ('side wall', 'right wall'):
            bad += [f"{c.name} {i['device']} is below the wall" for i in c.items if i['on'] == on and i['y'] < 0]
    return bad


def heat(cabs):
    drives, circuits, rails = rd('drives.csv'), rd('circuits.csv'), rd('rails.csv')
    H_ = []
    for c in cabs:
        own = sum(SIZE[i['kind']][5] or 0 for i in c.items)
        if c.name == 'power':
            hot = sum(float(h['watts']) for h in rd('heaters.csv') if float(h['volts']) == 48)
            p24 = sum(float(r['W_24V']) for r in rails) + 6 * sum(d['brake'] == 'yes' for d in drives)
            big = p24 * TOGETHER * (1 / 0.94 - 1) + hot * (1 / 0.9 - 1)
            say = f'24 V supplies {p24:.0f} W x {TOGETHER} at 94 %, heater supply {hot:.0f} W at 90 %'
        else:
            step = (
                sum(float(d['watts']) for d in drives if d['drive'].startswith(c.name) and '.' in d['drive']) * TOGETHER
            )
            big = step * (1 / 0.92 - 1) + 0.05 * step + 3 * sum(k['kind'] == 'CL57E-4A' for k in c.items)
            say = f'motors {step:.0f} W together, supplies at 92 %, drives lose 5 % and 3 W each (assumption, measure in test T1)'
        W = own + big
        n, most = len(fans_of(c.name)), limit({i['kind'] for i in c.items})
        need = max(0.0, (W / (most - ROOM_C) - WALLS) / AIR)
        H_.append(
            dict(
                cabinet=c.name,
                loss_W=round(W),
                walls_W_K=round(WALLS, 1),
                air_needed_m3_h=round(need),
                fans=n,
                air_of_the_fans_m3_h=n * FAN_M3H,
                room_C=ROOM_C,
                inside_C_with_fans=round(ROOM_C + W / (WALLS + n * FAN_M3H * AIR), 1),
                limit_C=most,
                basis=say,
            )
        )
    return H_


def ducts(cabs, W):
    """Fullest duct of each cabinet. Cables of a row share the ducts above and below it and come from both ends."""
    out = []
    for c in cabs:
        room = (SMALL * 60 if c.name == 'power' else DUCT[0] * DUCT[1]) * FULL
        if c.name == 'power':
            n = (
                sum(k[7].endswith((' logic', ' switched')) or k[7].startswith('cable') for k in W if k[0] == 'power')
                / 2
            )
            most, say = (
                n * FIELD_CABLE / 6,
                f'{n:.0f} cables over the three ducts beside the fuse blocks, from both ends',
            )
        else:
            row = C.Counter(i['y'] for i in c.items if i['kind'] == 'CL57E-4A')
            most, say = (
                max(row.values()) * 4 * (MOTOR_CABLE + 0.5 * FIELD_CABLE) / 4,
                'motor cables of one row, halves above and below, from both ends',
            )
        out.append((c.name, round(most), room, say))
        assert most <= room, (c.name, most, room)
    return out


def draw(cabs, W, no, heats, R):
    import matplotlib

    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Rectangle

    n = 0

    def page(title):
        nonlocal n
        n += 1
        f = plt.figure(figsize=(16.54, 11.69))
        a = f.add_axes([0, 0, 1, 1])
        a.set_xlim(0, 420)
        a.set_ylim(0, 297)
        a.axis('off')
        a.add_patch(Rectangle((5, 5), 410, 287, fill=False, lw=1))
        a.text(10, 283, title, fontsize=13, weight='bold')
        a.text(
            10,
            8,
            f'Sheet {n}. Drawn from Electrical/Cabinets. Not checked by an electrician, not released.',
            fontsize=7,
        )
        return f, a

    with PdfPages(OUT / 'cabinets.pdf', metadata={'CreationDate': None, 'Title': 'Cabinets'}) as pdf:

        def done(f):
            pdf.savefig(f)
            plt.close(f)

        for c in cabs:
            f, a = page(f'Cabinet {c.name}: layout, mm, seen from the front')
            s = 0.225
            X, Y = 20, 15
            a.add_patch(Rectangle((X, Y), PLATE[0] * s, PLATE[1] * s, fill=False, lw=1.2))
            for x, y, w, h in c.ducts + [(0, 0, SIDE, PLATE[1]), (PLATE[0] - SIDE, 0, SIDE, PLATE[1])]:
                a.add_patch(Rectangle((X + x * s, Y + y * s), w * s, h * s, fc='0.93', ec='0.6', lw=0.4))
            for i in c.items:
                if i['on'] != 'plate':
                    continue
                a.add_patch(
                    Rectangle((X + i['x'] * s, Y + i['y'] * s), i['width'] * s, i['height'] * s, fill=False, lw=0.6)
                )
                tall = i['width'] * s < 12
                a.text(
                    X + (i['x'] + i['width'] / 2) * s,
                    Y + (i['y'] + i['height'] / 2) * s,
                    i['device'],
                    fontsize=3.2 if i['width'] < 6 else 4 if i['width'] < 20 else 5.5,
                    rotation=90 if tall else 0,
                    ha='center',
                    va='center',
                )
            x0 = 215
            t = [
                f"{i['device']}: on the {i['on']}, {i['height']} mm high, its lower edge {i['y']:.0f} mm above the plate"
                for i in c.items
                if i['on'] != 'plate'
            ]
            q = next(h for h in heats if h['cabinet'] == c.name)
            t += [
                '',
                f"Loss {q['loss_W']} W. {q['fans']} fans of {FAN_M3H} m3/h with their filters: {q['inside_C_with_fans']} C inside at {ROOM_C} C in the room, limit {q['limit_C']} C, from its weakest part.",
                'Fans blow in at the bottom of the door, filter mats let out at the top.',
                f'Ducts beside the drives {DUCT[0]} x {DUCT[1]} mm, all others {SMALL} x 60 mm. Mains in the left duct, 24 and 48 V and signals in the right one.',
                '',
                'Kinds:',
            ]
            for k, v in C.Counter(i['kind'] for i in c.items).items():
                t.append(f'{v} x {k}, {SIZE[k][0]} x {SIZE[k][1]} x {SIZE[k][2]} mm ({SIZE[k][6]})')
            t = [x for line in t for x in textwrap.wrap(line, 135, subsequent_indent='      ') or ['']]
            step = min(6, 255 / len(t))  # so that the last line stays above the foot of the sheet
            for r, line in enumerate(t):
                a.text(x0, 270 - step * r, line, fontsize=min(6.5, 1.3 * step))
            done(f)
        # circuit diagrams: every wire is a line between two boxes, in the order of the list
        names = C.OrderedDict()
        for i, w in enumerate(W, 1):
            k = (
                w[7].split(',')[0]
                if w[0] == 'power'
                else (
                    'mains and supplies'
                    if not re.match(r'D\d-\d', w[1] + w[3]) and 'motor' not in w[1] + w[3] and 'home' not in w[1] + w[3]
                    else 'drives and motors'
                )
            )
            g = (
                'main path and 230 V'
                if w[0] == 'power' and w[6] in ('black', 'light blue', 'brown', 'green-yellow')
                else '24 V, network and RS485' if w[0] == 'power' else k
            )
            names.setdefault((w[0], g), []).append((i, w))
        for (cab, g), L in names.items():
            for s in range(0, len(L), 120):
                f, a = page(f'Cabinet {cab}: {g}' + (f', part {s // 120 + 1}' if len(L) > 120 else ''))
                for r, (i, w) in enumerate(L[s : s + 120]):
                    x, y = 8 + 136 * (r // 40), 274 - 6.5 * (r % 40)
                    col = {
                        'green-yellow': 'tab:green',
                        'light blue': 'tab:cyan',
                        'blue': 'tab:blue',
                        'white-blue': 'tab:blue',
                    }.get(w[6], 'black')
                    a.add_patch(Rectangle((x, y - 1.8), 46, 5, fill=False, lw=0.4))
                    a.add_patch(Rectangle((x + 82, y - 1.8), 50, 5, fill=False, lw=0.4))
                    a.plot(
                        [x + 46, x + 82],
                        [y + 0.6, y + 0.6],
                        color=col,
                        lw=0.9,
                        ls='--' if w[6] == 'white-blue' else '-',
                    )
                    a.text(x + 0.8, y, f'{w[1][:38]} | {w[2]}', fontsize=4.6)
                    a.text(x + 82.8, y, f'{w[3][:38]} | {w[4]}', fontsize=4.6)
                    a.text(x + 64, y + 1.1, f'w{i}', fontsize=4.6, ha='center')
                    a.text(x + 64, y - 1.7, f'{w[5]} {w[6]}', fontsize=3.8, ha='center')
                done(f)
        for s in range(0, len(R), 80):
            f, a = page('Earth connections')
            for r, (p, b, q, how) in enumerate(R[s : s + 80]):
                x, y = 10 + 205 * (r // 40), 274 - 6.5 * (r % 40)
                a.text(x, y, p, fontsize=6)
                a.plot([x + 75, x + 100], [y + 1, y + 1], color='tab:green', lw=1)
                a.text(x + 87, y + 1.6, f'{q} mm2', fontsize=4.5, ha='center')
                a.text(x + 102, y, f'{b}. {how}', fontsize=6)
            done(f)
    return n


def save(n, rows):
    with open(OUT / n, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, rows[0], lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def check():
    """The drawings, read back: every wire with both ends, every device with a place, every earth. Returns the number of faults."""
    import pymupdf

    bad = []
    pdf = pymupdf.open(OUT / 'cabinets.pdf')
    pages = [p.get_text() for p in pdf]
    lay = {}
    for t in pages:
        m = re.match(r'Cabinet (\w+): layout', t.strip())
        if m:
            lay[m[1]] = set(t.splitlines())
    L = rd('Cabinets/layout.csv')
    for i in L:
        if i['device'] not in lay[i['cabinet']] and not any(x.startswith(i['device'] + ':') for x in lay[i['cabinet']]):
            bad.append(f"{i['device']} is not on the layout of {i['cabinet']}")
    seen = {}
    for t in pages:
        lines = t.splitlines()
        for k, x in enumerate(lines):
            if re.fullmatch(r'w\d+', x):
                seen[int(x[1:])] = lines[max(0, k - 2) : k]
    W = rd('Cabinets/connections.csv')
    for w in W:
        got = seen.get(int(w['wire']), [])
        for d, t in ((w['from_device'], w['from_terminal']), (w['to_device'], w['to_terminal'])):
            if not d or not t or f'{d[:38]} | {t}' not in got:
                bad.append(f"wire {w['wire']}: end {d} {t} is not in the drawing")
    text = '\n'.join(pages)
    bad += [f"earth of {r['part']} is not in the drawing" for r in rd('Cabinets/earth.csv') if r['part'] not in text]
    safe = '\n'.join(p.get_text() for p in pymupdf.open(E / 'Safety/circuit.pdf'))
    marks = set(re.findall(r'^w(\d+)$', safe, re.M))
    bad += [
        f"wire {r['wire']} of the safety circuit is not in its drawing"
        for r in rd('Safety/wiring.csv')
        if r['wire'] not in marks
    ]
    way = leads.table(W, L)
    if [{k: str(v) for k, v in r.items()} for r in way] != rd('Cabinets/leads.csv'):
        bad.append('leads.csv does not belong to these lists')
    have = {float(r['item'].split()[2]): float(r['quantity']) for r in rd('terminals_to_buy.csv') if r['item'].startswith('Network lead ')}  # fmt: skip
    bad += leads.short(way, have)
    for b in bad[:20]:
        print('  ', b)
    print(
        f'read back: {len(L)} devices, {len(W)} wires, {len(marks)} wires of the safety circuit, {len(pages)} sheets, faults {len(bad)}'
    )
    return len(bad)


def main():
    if '--check' in sys.argv:
        return bool(check())
    OUT.mkdir(exist_ok=True)
    fuse = [f for f in rd('feeds.csv') if f['protection'] == 'blade fuse']
    fuse.sort(
        key=lambda f: ('~' if f['starts_at'] == 'battery unit' else '') + f['starts_at']
    )  # all feeds of a supply side by side
    W, no, strips, bars, clamps = connections(fuse)
    cabs = layout(W, fuse, strips, bars)
    faults = misfits(cabs)
    R, frame = earths(W)
    heats = heat(cabs)
    save('layout.csv', [dict(i, depth_free=DEEP) for c in cabs for i in c.items])
    save(
        'connections.csv',
        [
            dict(
                wire=i,
                cabinet=w[0],
                from_device=w[1],
                from_terminal=w[2],
                to_device=w[3],
                to_terminal=w[4],
                mm2=w[5],
                colour=w[6],
                use=w[7],
            )
            for i, w in enumerate(W, 1)
        ],
    )
    save(
        'terminals.csv',
        [
            dict(
                block=no[f['feed']][0],
                number=no[f['feed']][1],
                feed=f['feed'],
                fuse_A=f['protection_A'],
                in_from=f['starts_at'],
                out_to=f['goes_to'],
                cable_mm2=f['cable_mm2'],
            )
            for f in fuse
        ],
    )
    save('safety_clamps.csv', clamps)
    sides = lambda c: [
        *((SIDE, y, PLATE[0] - 2 * SIDE, h) for _, y, _, h in c.ducts),
        (0, 0, SIDE, PLATE[1]),
        (PLATE[0] - SIDE, 0, SIDE, PLATE[1]),
    ]
    save(
        'ducts.csv',
        [dict(cabinet=c.name, x=x, y=round(y, 1), width=w, height=h) for c in cabs for x, y, w, h in sides(c)],
    )
    save('leads.csv', leads.table(rd('Cabinets/connections.csv'), rd('Cabinets/layout.csv')))
    save('earth.csv', [dict(part=p, to=b, mm2=q, how=h) for p, b, q, h in R])
    save('heat.csv', heats)
    fill = ducts(cabs, W)
    n = draw(cabs, W, no, heats, R)
    print(
        'cabinets:',
        {c.name: (len(c.items), f'{c.y:.0f} mm left') for c in cabs},
        'wires',
        len(W),
        'earths',
        len(R),
        'frame bars',
        frame,
        'sheets',
        n,
    )
    points = [i for c in cabs for i in c.items if i['kind'] == 'terminal']
    long = C.Counter({d: 2 * len(cabs) * PLATE[1] / 1000 for d in (SMALL,)})
    for c in cabs:
        for q in c.ducts:
            long[q[3]] += q[2] / 1000
    import first_cabinet  # it reads the lists of this script, so it comes late

    rail = (
        sum(r[2] for c in first_cabinet.CABS for r in first_cabinet.rails(dict(layout=rd('Cabinets/layout.csv')), c))
        / 1000
    )
    print(
        'to buy:',
        len(points),
        'terminals,',
        {k: round(v, 1) for k, v in long.items()},
        f'm of duct, {rail:.1f} m of rail',
    )
    print('misfits', faults)
    print('heat', [(h['cabinet'], h['loss_W'], h['inside_C_with_fans']) for h in heats], 'fullest ducts', fill)
    return bool(check() or faults)


if __name__ == '__main__':
    sys.exit(main())
