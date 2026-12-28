"""Times the work of the long mill: every program of the parts that do not fit into the mill cell. Writes data/work.csv.

python design/LongMill/src/work.py [--holes]. About two minutes, with --holes one: the milled shapes stay as they are. The programs of milled shapes go to proof/, where `verify mill proof long` plays all of them. They stay on this
computer until a machinist has reviewed them (finding F04). Needs data/depths.csv (verify mill stiff long) and design/Mill/data/parts_in_reach.csv.

The generator is that of the mill cell (design/Mill/src/work.py) with the limits of this machine. New here:
1. A blank may be 2.4 m long. Bars that need holes in their ends stay on the bed: an angle head drills them from the side.
2. A tall welded base stands in the pit under the last plate of the table.
3. A blank that is too slim for the clamps of the pallets goes into a vice.
4. The tubes and shelf panels of the light frame have no programs. Their holes come from Frame/holes.csv.
"""

import concurrent.futures as cf
import csv
import importlib.util
import math
import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
MILL = HOME.parent / 'Mill'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


mill = load('mill_work', MILL / 'src/work.py')
OWN = {r['name']: float(r['value']) for r in mill.table(HOME / 'inputs/process.csv')}
HEADS = [{k: v if k in ('id', 'kind', 'what') else float(v) for k, v in r.items()} for r in mill.table(HOME / 'inputs/heads.csv')]  # fmt: skip
mill.P.update({k: OWN[k] for k in ('fast', 'feed_max', 'accel')})
# the cutters of the mill cell, and a few longer ones that only this mill has. A short drill comes before a long one of its size
mill.CUTTERS = sorted([*mill.CUTTERS, *({k: v if k in ('id', 'kind', 'what') else float(v) for k, v in r.items()} for r in mill.table(HOME / 'inputs/cutters.csv'))], key=lambda c: (c['kind'], c['dia'], c['reach']))  # fmt: skip
mill.MILLS = [c for c in mill.CUTTERS if c['kind'] == 'mill']
mill.FAST = [c for c in mill.CUTTERS if c['kind'] == 'feed']
if (HOME / 'data/depths.csv').exists():
    mill.DEPTHS = {(r['cutter'], r['metal']): {k: float(v) for k, v in r.items() if k not in ('cutter', 'metal')} for r in mill.table(HOME / 'data/depths.csv')}  # fmt: skip
OUT = {c['id']: c['out'] for c in mill.CUTTERS}
LONG_NECKS = ('E10U', 'H10U', 'E6L', 'E4L')  # in steel they may only take 0.01 mm: that is rubbing, not cutting
ALL = dict(mill.__dict__)


mill.AWAY = lambda first: 60.0 + math.dist((-20.0, -20.0), first)  # noqa: E731. Blanks are long here


def where(kind, block):
    """How a blank stands in the long mill for this side: bed, end, pit, or nothing."""
    a, b = sorted(block[:2], reverse=True)
    z = block[2]
    if kind == 'outline':
        return 'bed' if a <= OWN['length'] and b <= OWN['width'] and z <= OWN['high'] else ''
    if a <= OWN['length_holes'] and b <= OWN['width_holes'] and z <= OWN['high']:
        return 'bed'
    if a <= OWN['bar_length'] and max(b, z) <= OWN['bar_wide']:
        return 'bed'  # in two clampings
    if z > OWN['high'] and b <= OWN['end_high'] and a <= OWN['end_wide'] and z <= OWN['bar_length']:
        return 'end'
    if a <= OWN['pit_length'] and b <= OWN['pit_width'] and z <= OWN['pit_high']:
        return 'pit'
    return ''


def end_holes(tools, metal):
    """Seconds for each angle head, number of holes, and those that stay for a person with a hand drill."""
    m = mill.METAL[metal]
    seconds, count, hand = {}, 0, []

    def add(h, s):
        seconds[h['id']] = seconds.get(h['id'], 0.0) + s + OWN['end_s']

    def drill(d, deep):
        """The nearest drill that is not larger, or two one after the other in steel above 6 mm."""
        fit = [h for h in HEADS if h['kind'] == 'drill' and d - 0.35 <= h['dia'] <= d + 0.02 and h['reach'] >= deep]
        return max(fit, key=lambda h: h['dia'], default=None)

    def bore(h, deep, core=0.0):
        d = h['dia']
        rpm = min(OWN['head_rpm'], m['vc_drill'] * 1000 / math.pi / d)
        turn = m['feed_drill'] * d
        # the feed goes down until torque and push are small enough. 1.4: the tip of a drill in full metal cuts badly
        press = lambda: m['kc'] * m['rake'] * (turn / 2) ** -m['mc']  # noqa: E731
        while (
            press() * turn * (d * d - core * core) / 8000 > OWN['head_Nm']
            or press() * turn / 2 * (d - core) / 2 * 0.88 * (1.0 if core else 1.4) * 2 > OWN['head_N']
        ):
            turn *= 0.95
        return (deep + 2) / (turn * rpm / 60) + (deep / (2 * d) * 0.4 if deep > 3 * d else 0)

    for (kind, d), _, _, cycles in tools:
        for c in cycles:
            deep = -c[3]
            count += 1
            if kind in ('spot', 'countersink'):
                add(HEADS[0], 0.6)
            elif kind in ('drill', 'flat drill', 'reamer') and (h := drill(d, deep)):
                first = drill(4.2, deep) if metal == 'steel' and h['dia'] > 6 else None
                if first:
                    add(first, bore(first, deep))
                add(h, bore(h, deep, first['dia'] if first else 0.0))
                if kind == 'reamer':
                    hand.append(f'pin hole {d:g} mm: reamed by hand')
            elif kind == 'tap' and (h := next((h for h in HEADS if h['kind'] == 'thread' and d in {'HT3': (2.5, 3), 'HT4': (4,), 'HT6': (5, 6)}[h['id']] and h['reach'] >= deep), None)):  # fmt: skip
                rpm = min(OWN['head_rpm'], 0.4 * m['vc_mill'] * 1000 / math.pi / h['dia'])
                v = rpm / 60 * h['flutes'] * 0.012 * (d - h['dia']) / d
                add(h, (deep / mill.PITCH[d] + 1.5) * math.pi * (d - h['dia']) / v)
            else:
                hand.append(f'{kind} {d:g}, {deep:.0f} mm deep: by hand')
    return seconds, count, hand


def holds(r, vice):
    """Do clamps or a vice hold this blank twice as hard as the cutters push? In a vice it stands on a step of the jaws."""
    a, b, z = max(float(r['x']), float(r['y'])), min(float(r['x']), float(r['y'])), float(r['z'])
    if vice:  # one, whatever the length
        have, face = OWN['vice_N'], OWN['vice_mm']
    else:
        have, face = OWN['clamp_N'] * max(1, (a + mill.P['gap']) // OWN['clamp_each']), OWN['clamp_mm']
    return have >= mill.need(r, b, z, face)


def one(job):
    name, part, pieces, metal, text, write = job
    for k in ('MILLS', 'FAST'):
        setattr(mill, k, [c for c in ALL[k] if metal != 'steel' or c['id'] not in LONG_NECKS])
    block, tools = mill.read(text)
    kind = 'outline' if '(OUTLINE' in text else 'holes'
    at = where(kind, block)
    row = dict(program=name, part=part, pieces=pieces, metal=metal, x=block[0], y=block[1], z=block[2], kind=kind, stands=at, holes=0, cut_mm3=0,
               seconds=0, cutters='', passes=0, left_mm3=0, over_mm3=0, hand='', held='')  # fmt: skip
    if not at:
        return row | dict(hand='too big')
    if at == 'end':
        sec, count, hand = end_holes(tools, metal)
    elif kind == 'holes':
        sec, count, hand = mill.holes(tools, metal, block)
    else:
        mill.place = lambda _: True
        got = mill.one((name, part, pieces, metal, text, write))
        got.pop('hand') if not got['hand'] else None
        row |= got
        if row['seconds']:
            lim = OWN['tall'] - max(OUT[q.split(':')[0]] for q in row['cutters'].split())
            free = block[2] <= lim
            row['held'] = 'clamps' if free and holds(row, False) else ''
            if (
                not row['held']
                and block[2] <= lim + 25 - OWN['vice_high']
                and min(block[:2]) <= 125
                and holds(row, True)
            ):
                row['held'] = 'vice'
            if not row['held']:
                row['hand'] = 'too slim to hold' if free else 'cutter too long over so high a blank'
        return row
    row |= dict(
        holes=count,
        seconds=round(sum(sec.values()), 1),
        cutters=' '.join(f'{k}:{v:.1f}' for k, v in sec.items()),
        held='clamps',
    )
    if hand:
        row['hand'] = f'{len(hand)} of {count}, {hand[0]}'
    if at == 'bed' and sec and block[2] + max(OUT[k] for k in sec) > OWN['tall'] + OWN['low_strip']:
        row['hand'], row['held'] = 'cutter too long over so high a blank', ''
    return row


def frame():
    """One row for each side of a tube or panel of the light frame: its holes one by one, in steel."""
    design = HOME.parent
    size = {r['no']: [float(v) for v in r['size'].split('x')] for r in mill.table(design / 'Frame/parts.csv')}
    light = {r['no'] for r in mill.table(design / 'Frame/light.csv')}
    sides = {}
    for h in mill.table(design / 'Frame/holes.csv'):
        if h['item'] in light:
            sides.setdefault((h['item'], h['axis'], h['into']), []).append(h)
    out = []
    for (no, axis, into), hs in sorted(sides.items()):
        k = 'xyz'.index(axis)
        block = (*(v for i, v in enumerate(size[no]) if i != k), size[no][k])
        tools = []
        for x, h in enumerate(hs):  # side by side, so that no hole counts as the start of the next one
            d, deep, thread = float(h['dia']), float(h['depth']), float(h['thread'] or 0)
            tools.append((('spot', 10.0), 0, [], [(100 * x, 0, 2.0, -1.0)]))
            tools.append((('drill', d), 0, [], [(100 * x, 0, 2.0, -deep)]))
            if h['kind'] == 'tapped':
                tools.append((('tap', float(h['M'])), 0, [], [(100 * x, 0, 5.0, -min(deep, thread or deep))]))
            if float(h['cbore'] or 0) > d:
                wide = float(h['cbore'])
                tools.append(
                    (('mill', 4.0), 0, [], [(100 * x, 0, None, -float(h['cbore_depth'] or 1), (wide - 4.0) / 2)])
                )
        name = f'Programs/Frame/{no}_{axis}{"n" if float(into) < 0 else "p"}.holes'
        at = where('holes', block)
        if not at and block[2] > OWN['length_holes'] and max(block[:2]) <= OWN['bar_wide']:
            at = 'hand'  # a drill jig on the end of a thick bar
        row = dict(program=name, part=f'Frame_{no}', pieces=1, metal='steel', x=block[0], y=block[1], z=block[2], kind='holes', stands=at, holes=len(hs), cut_mm3=0,
                   seconds=0, cutters='', passes=0, left_mm3=0, over_mm3=0, hand='' if at else 'too big', held='clamps' if at else '')  # fmt: skip
        if at == 'hand':
            row['hand'] = f'{len(hs)} of {len(hs)}, ends of a thick bar: by hand'
        elif at:
            sec, _, hand = end_holes(tools, 'steel') if at == 'end' else mill.holes(tools, 'steel')
            row |= dict(seconds=round(sum(sec.values()), 1), cutters=' '.join(f'{k}:{v:.1f}' for k, v in sec.items()))
            if hand:
                row['hand'] = f'{len(hand)} of {len(hs)}, {hand[0]}'
        out.append(row)
    return out


def main():
    out = HOME / 'proof'
    out.mkdir(exist_ok=True)
    kept = {r['program']: r for r in mill.table(HOME / 'data/work.csv') if r['kind'] == 'outline'} if '--holes' in sys.argv else {}  # fmt: skip
    if not kept:
        for old in out.glob('*.nc'):
            old.unlink()
    done = {(r['source'], r['part']) for r in mill.table(MILL / 'data/parts_in_reach.csv')}
    with cf.ProcessPoolExecutor(14) as ex:
        J = [j for j in mill.jobs(str(out), ex.map) if (j[0].split('/')[0], j[1]) not in done and j[0] not in kept]
        J.sort(key=lambda j: -len(j[4]))
        rows = [q for n in (1, 16) for q in ex.map(one, [j for j in J if ('(OUTLINE' in j[4]) == (n == 1)], chunksize=n)]  # fmt: skip
    rows = sorted([*rows, *frame(), *kept.values()], key=lambda r: r['program'])
    with open(HOME / 'data/work.csv', 'w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    good = [r for r in rows if float(r['seconds'])]
    print(f'{len(rows)} programs, {len(good)} for the long mill, {sum(float(r["seconds"]) * int(r["pieces"]) for r in good) / 3600:.0f} h of cutting')  # fmt: skip


if __name__ == '__main__':
    main()
