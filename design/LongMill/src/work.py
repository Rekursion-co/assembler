"""Times the work of the long mill: every program of the parts that do not fit into the mill cell. Writes data/work.csv.

python design/LongMill/src/work.py [--holes]. About two minutes, with --holes one: the milled shapes stay as they are. The programs of milled shapes go to proof/, where `verify mill proof long` plays all of them,
and those of holes to drilling/. They stay on this computer until a machinist has reviewed them (finding F04). Needs data/depths.csv (verify mill stiff long), design/Mill/data/parts_in_reach.csv and data/sides.csv
(python design/Mill/src/sides.py LongMill DESIGN): the order of the sides of a part, and what each takes off first. That one reads data/work.csv, so after new parts run this script, that one, and this one once more.

The generator is that of the mill cell (design/Mill/src/work.py) with the limits of this machine. New here:
1. A blank may be 2.4 m long. Bars that need holes in their ends stay on the bed: an angle head drills them from the side.
2. A tall welded base stands in the pit under the last plate of the table.
3. A blank that is too slim for the clamps of the pallets goes into a vice.
4. The tubes and shelf panels of the light frame have no programs. They are made here from Frame/holes.csv, on the real outside of each tube. Holes of a foot plate or lug are drilled
   before it is welded on, so they are not work of this mill, and a hole in the far wall of a tube is drilled from that side.
"""

import collections
import concurrent.futures as cf
import csv
import importlib.util
import math
import os
import pathlib
import re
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
sys.modules['work'] = mill  # sides.py asks for it by this name, and this script has the same one
sys.path.append(str(MILL / 'src'))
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


def end_steps(tools, metal):
    """What the angle heads do for the holes in the end of a bar: (steps as drill_program() of the mill cell takes them, number of holes, [(reason, x, y)] of those by hand)."""
    m = mill.METAL[metal]
    steps, count, hand, lost = [], 0, [], set()
    head = lambda kind, ok: next((h for h in HEADS if h['kind'] == kind and ok(h)), None)
    rpm = lambda v, d: max(mill.P['spindle_rpm_min'], min(OWN['head_rpm'], v * 1000 / math.pi / d))

    def drill(d, deep):
        """The nearest drill that is not larger, or two one after the other in steel above 6 mm."""
        fit = [h for h in HEADS if h['kind'] == 'drill' and d - 0.35 <= h['dia'] <= d + 0.02 and h['reach'] >= deep]
        return max(fit, key=lambda h: h['dia'], default=None)

    def bore(h, deep, core=0.0):
        d = h['dia']
        n = rpm(m['vc_drill'], d)
        turn = m['feed_drill'] * d
        # the feed goes down until torque and push are small enough. 1.4: the tip of a drill in full metal cuts badly
        press = lambda: m['kc'] * m['rake'] * (turn / 2) ** -m['mc']  # noqa: E731
        while (
            press() * turn * (d * d - core * core) / 8000 > OWN['head_Nm']
            or press() * turn / 2 * (d - core) / 2 * 0.88 * (1.0 if core else 1.4) * 2 > OWN['head_N']
        ):
            turn *= 0.95
        s = (deep + 2) / (turn * n / 60) + (deep / (2 * d) * 0.4 if deep > 3 * d else 0)
        return dict(cutter=h['id'], s=s, way='drill', dia=d, rpm=n, feed=turn * n, low=deep)

    for (kind, d), _, _, cycles in tools:
        for x, y, plane, z, *_ in cycles:
            low, got, why = -z, [], ''
            start = max(0.0, (5.0 if kind == 'tap' else 2.0) - (plane or 2.0))
            here = round(x, 2), round(y, 2)
            count += 1
            if here in lost and kind in ('tap', 'reamer'):
                why = f'{kind} {d:g} in a hole made by hand'
            elif kind == 'spot':  # its edge is 3 mm long, and in a deeper hole a drill finds its own middle
                got = [dict(cutter='HC', s=0.6, way='point', rpm=rpm(m['vc_drill'], 6.0), feed=0.05 * rpm(m['vc_drill'], 6.0), low=min(low, 2.9))] if start < 0.3 else []  # fmt: skip
            elif kind == 'countersink' and low <= 3.0:
                got = [dict(cutter='HC', s=0.6, way='point', rpm=rpm(m['vc_drill'], 6.0), feed=0.05 * rpm(m['vc_drill'], 6.0), low=low)]  # fmt: skip
            elif kind in ('drill', 'reamer') and (h := drill(d, low)):
                first = drill(4.2, low) if metal == 'steel' and h['dia'] > 6 else None
                got = [bore(first, low)] if first else []
                got.append(bore(h, low, first['dia'] if first else 0.0))
                if kind == 'reamer':
                    why = f'pin hole {d:g} mm: reamed by hand'
            elif kind == 'tap' and (h := head('thread', lambda h: d in {'HT3': (2.5, 3), 'HT4': (4,), 'HT6': (5, 6)}[h['id']] and h['reach'] >= low)):  # fmt: skip
                n = rpm(0.4 * m['vc_mill'], h['dia'])
                v = n / 60 * h['flutes'] * 0.012 * (d - h['dia']) / d
                got = [dict(cutter=h['id'], s=(low / mill.PITCH[d] + 1.5) * math.pi * (d - h['dia']) / v, way='thread', dia=h['dia'], rpm=n, feed=60 * v, low=low)]  # fmt: skip
            else:
                why = f'{kind} {d:g}, {low:.0f} mm deep: by hand'
            if why:
                hand.append((why, x, y))
                if not got:
                    lost.add(here)
            steps += [q | dict(x=x, y=y, start=start, kind=kind, d=d, r=d / 2, s=q['s'] + OWN['end_s']) for q in got]
    return steps, count, hand


def end_holes(tools, metal):
    """Seconds for each angle head, number of holes, and those that stay for a person with a hand drill."""
    steps, count, hand = end_steps(tools, metal)
    seconds = {}
    for q in steps:
        seconds[q['cutter']] = seconds.get(q['cutter'], 0.0) + q['s']
    return seconds, count, [q[0] for q in hand]


def end_program(tools, metal, block, title, path, turned):
    """The same holes as a program: X and Y in the end of the bar as in the program of the line, Z into the bar. design/Control/ends.py lays it on the bed and turns it into moves of the bridge.
    turned: the longer side of the end runs along the second axis of the drawing. Both ends of a bar only fit together if this is known.
    """
    steps, _, hand = end_steps(tools, metal)
    if not steps:
        return
    mine, mill.CUTTERS = mill.CUTTERS, HEADS
    try:
        text = mill.drill_program(steps, hand, block, title)
    finally:
        mill.CUTTERS = mine
    path.write_text(marked(text, turned), encoding='ascii', errors='replace')


def marked(text, turned):
    """In the words of the line, see is_turned() of the mill cell."""
    return text.replace('(HOLES, BLOCK ', '(HOLES TURNED, BLOCK ', 1) if turned else text


def holds(r, vice):
    """Do clamps or a vice hold this blank twice as hard as the cutters push? In a vice it stands on a step of the jaws."""
    a, b, z = max(float(r['x']), float(r['y'])), min(float(r['x']), float(r['y'])), float(r['z'])
    if vice:  # one, whatever the length
        have, face = OWN['vice_N'], OWN['vice_mm']
    else:
        have, face = OWN['clamp_N'] * max(1, (a + mill.P['gap']) // OWN['clamp_each']), OWN['clamp_mm']
    return have >= mill.need(r, b, z, face)


def one(job):
    name, part, pieces, metal, text, write, side, other = job
    for k in ('MILLS', 'FAST'):
        setattr(mill, k, [c for c in ALL[k] if metal != 'steel' or c['id'] not in LONG_NECKS])
    block, tools = mill.read(text or other)
    face, extra = float(side.get('face') or 0), float(side.get('extra') or 0)
    block = block[0], block[1], round(block[2] + face + extra, 3)  # as it lies on the bed
    kind = 'outline' if not text or '(OUTLINE' in text else 'holes'
    at = where(kind, block)
    row = dict(program=name, part=part, pieces=pieces, metal=metal, x=block[0], y=block[1], z=block[2], kind=kind, stands=at, holes=0, cut_mm3=0,
               seconds=0, cutters='', passes=0, left_mm3=0, over_mm3=0, hand='', face=f'{face:g}', extra=f'{extra:g}', held='')  # fmt: skip
    if not at:
        return row | dict(hand='too big')
    if at == 'end':
        sec, count, hand = end_holes(tools, metal)
        if write:
            end_program(tools, metal, block, part, pathlib.Path(write).parent / 'drilling' / name.split('/', 1)[1].replace('/', '_'), mill.is_turned(text))  # fmt: skip
        row |= dict(holes=count, seconds=round(sum(sec.values()), 1), cutters=' '.join(f'{k}:{v:.1f}' for k, v in sec.items()), held='clamps')  # fmt: skip
        return row | dict(hand=f'{len(hand)} of {count}, {hand[0]}' if hand else '')
    mill.place = lambda _: True
    row |= mill.one(job)
    return held(row)


def held(row):
    """Who holds the blank, if anything holds it, and whether the cutters pass over it."""
    if not float(row['seconds']):
        return row
    long, z = max(OUT[q.split(':')[0]] for q in row['cutters'].split()), float(row['z'])
    if row['kind'] == 'holes':
        row['held'] = 'clamps'
        if row['stands'] == 'bed' and z + long > OWN['tall'] + OWN['low_strip']:
            row['hand'], row['held'] = 'cutter too long over so high a blank', ''
        return row
    lim = OWN['tall'] - long
    row['held'] = 'clamps' if z <= lim and holds(row, False) else ''
    if not row['held'] and z <= lim + 25 - OWN['vice_high'] and min(row['x'], row['y']) <= 125 and holds(row, True):
        row['held'] = 'vice'
    if not row['held']:
        row['hand'] = 'too slim to hold' if z <= lim else 'cutter too long over so high a blank'
    return row


WALL = 0.6  # mm, as exact as the outside of a tube is written


def corners(design):
    """{light part: where its left front lower corner stands in the line}. Frame/holes.csv counts in the line and Frame/light_holes.csv from this corner, so each pair of rows votes."""
    at, votes = collections.defaultdict(list), collections.defaultdict(collections.Counter)
    for h in mill.table(design / 'Frame/light_holes.csv'):
        at[h['no'], h['joint'], float(h['drill_mm'])].append([float(h[c]) for c in 'xyz'])
    for h in mill.table(design / 'Frame/holes.csv'):
        for p in at.get((h['item'], h['joint'], float(h['dia'])), ()):
            votes[h['item']][tuple(round(float(h[c]) - v, 1) for c, v in zip('xyz', p))] += 1
    return {no: v.most_common(1)[0][0] for no, v in votes.items()}


def faces(hs, corner, size):
    """The holes of a light part by the side from which they are drilled: {(axis, way of the drill): [(hole, its place from the corner)]}, and those of plates that are welded on: {the same: number}."""
    out, plates = {}, collections.Counter()
    for h in hs:
        k, into, p = 'xyz'.index(h['axis']), int(float(h['into'])), [float(h[c]) - v for c, v in zip('xyz', corner)]
        if any(not 0 < p[i] < size[i] for i in range(3) if i != k):
            plates[h['axis'], into] += 1
            continue
        deep = size[k] - p[k] if into < 0 else p[k]  # mm below the side where the drill would come in
        if deep > WALL:
            if abs(deep + float(h['depth']) - size[k]) > WALL:
                raise ValueError(f"{h['item']}: a hole {deep:g} mm below its side goes neither through the near wall nor through the far one")  # fmt: skip
            into, p[k] = -into, size[k] - p[k]
        out.setdefault((h['axis'], into), []).append((h, p))
    return out, plates


def frame(write=None):
    """One row for each side of a tube or panel of the light frame: its holes, in steel. Its program goes to the folder write, as those of all other holes."""
    design = HOME.parent
    sys.path.append(str(design / 'src'))
    import programs

    size = {r['no']: [float(v) for v in r['size'].split('x')] for r in mill.table(design / 'Frame/parts.csv')}  # along x, y and z of the line  # fmt: skip
    own, corner, sides, plates = collections.defaultdict(list), corners(design), {}, 0
    for h in mill.table(design / 'Frame/holes.csv'):
        if h['item'] in corner:
            own[h['item']].append(h)
    for no, hs in own.items():
        found, more = faces(hs, corner[no], size[no])
        sides.update({(no, *key): q for key, q in found.items()})
        plates += more.total()
    out = []
    for (no, axis, into), hs in sorted(sides.items()):
        k, key = 'xyz'.index(axis), (axis, into)
        lo, hi = [0.0] * 3, size[no]
        a, b = sorted((hi[i] for i in range(3) if i != k), reverse=True)
        block = (round(a, 3), round(b, 3), round(hi[k] - lo[k], 3))
        tools = []
        for h, p in hs:
            x, y = programs.flat_xy(p, key, lo, hi)
            d, deep, thread = float(h['dia']), float(h['depth']), float(h['thread'] or 0)
            if (
                h['kind'] != 'tapped' or thread > 0.7 * deep
            ):  # a thread in a wall goes through, one in a block ends far before its hole
                deep += 0.3 * d + 0.2  # through its wall with the full width, so the point of the drill comes out below
            tools.append((('spot', 10.0), 0, [], [(x, y, 2.0, -1.0)]))
            tools.append((('drill', d), 0, [], [(x, y, 2.0, -deep)]))
            if h['kind'] == 'tapped':
                tools.append((('tap', float(h['M'])), 0, [], [(x, y, 5.0, -(thread or deep))]))
            if float(h['cbore'] or 0) > d:
                wide = float(h['cbore'])
                tools.append((('mill', 4.0), 0, [], [(x, y, None, -float(h['cbore_depth'] or 1), (wide - 4.0) / 2)]))
        name = f'Programs/Frame/{no}_{axis}{"n" if into < 0 else "p"}.holes'
        at = where('holes', block)
        if not at and block[2] > OWN['length_holes'] and max(block[:2]) <= OWN['bar_wide']:
            at = 'hand'  # a drill jig on the end of a thick bar
        row = dict(program=name, part=f'Frame_{no}', pieces=1, metal='steel', x=block[0], y=block[1], z=block[2], kind='holes', stands=at, holes=len(hs), cut_mm3=0,
                   seconds=0, cutters='', passes=0, left_mm3=0, over_mm3=0, hand='' if at else 'too big', face='0', extra='0', held='clamps' if at else '')  # fmt: skip
        if at == 'hand':
            row['hand'] = f'{len(hs)} of {len(hs)}, ends of a thick bar: by hand'
        elif at:
            sec, _, hand = end_holes(tools, 'steel') if at == 'end' else mill.holes(tools, 'steel', block)
            path = pathlib.Path(write or '.') / f"{name.split('/', 1)[1].replace('/', '_').removesuffix('.holes')}.nc"
            (i, _), (j, _) = programs.VIEW[key]
            turned = hi[j] - lo[j] > hi[i] - lo[i]
            if at == 'end' and write:
                end_program(tools, 'steel', block, f'Frame {no} {axis}', path, turned)
            elif write:
                steps, _, by_hand = mill.drilling(tools, 'steel', block)
                text = mill.drill_program(steps, by_hand, block, f'Frame {no} {axis}')
                path.write_text(marked(text, turned), encoding='ascii', errors='replace')
            row |= dict(seconds=round(sum(sec.values()), 1), cutters=' '.join(f'{k}:{v:.1f}' for k, v in sec.items()))
            if hand:
                row['hand'] = f'{len(hand)} of {len(hs)}, {hand[0]}'
        out.append(row)
    print(f'light frame: {len(out)} sides of {len(own)} parts, and {plates} holes in plates that are drilled before they are welded on')  # fmt: skip
    return out


def together(jobs):
    """The line moves a long part along the table of a used mill and finds a hole again for each set-up. This bed is long enough for one clamping, so these programs become one."""
    out, later = [], {}
    for j in jobs:
        if m := re.fullmatch(r'(.*_[xyz][pn])_\d+(\.nc)', j[0]):
            later.setdefault(m[1] + m[2], []).append(j)
        else:
            out.append(j)
    return [(*j[:4], mill.NEXT.join([j[4], *(q[4] for q in sorted(later.pop(j[0], []), key=lambda q: q[0]))]), *j[5:]) for j in out] + [q for L in later.values() for q in L]  # fmt: skip


def main():
    out, holes = HOME / 'proof', HOME / 'drilling'
    for d in (out, holes):
        d.mkdir(exist_ok=True)
    for old in holes.glob('*.nc'):
        old.unlink()
    kept = {r['program']: r for r in mill.table(HOME / 'data/work.csv') if r['kind'] == 'outline'} if '--holes' in sys.argv else {}  # fmt: skip
    if not kept:
        for old in out.glob('*.nc'):
            old.unlink()
    done = {(r['source'], r['part']) for r in mill.table(MILL / 'data/parts_in_reach.csv')}
    done |= {
        (r['source'], r['part']) for r in mill.table(MILL / 'data/leaves.csv') if 'round' in r['why']
    }  # no block and no clamp of the bed holds them either
    with cf.ProcessPoolExecutor(int(os.environ.get('WORKERS', 12))) as ex:
        J = [
            j
            for j in together(mill.jobs(str(out), ex.map, HOME))
            if (j[0].split('/')[0], j[1]) not in done and j[0] not in kept
        ]
        J.sort(key=lambda j: -len(j[4]))
        rows = [q for n in (1, 16) for q in ex.map(one, [j for j in J if ('(OUTLINE' in (j[4] or '(OUTLINE')) == (n == 1)], chunksize=n)]  # fmt: skip
    kept = [r for n, r in kept.items() if (n.split('/')[0], r['part']) not in done]
    rows = sorted([*rows, *frame(holes), *kept], key=lambda r: r['program'])
    with open(HOME / 'data/work.csv', 'w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    good = [r for r in rows if float(r['seconds'])]
    print(f'{len(rows)} programs, {len(good)} for the long mill, {sum(float(r["seconds"]) * int(r["pieces"]) for r in good) / 3600:.0f} h of cutting')  # fmt: skip


if __name__ == '__main__':
    main()
