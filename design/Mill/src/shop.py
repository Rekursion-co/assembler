"""Who makes the parts that the mill cell leaves: data/elsewhere.csv, one line for each part with the machine by name and the hours, and data/shop.csv, the order list for a shop with a wire.

python design/Mill/src/shop.py. --check writes nothing and says what would change. --test plants mistakes, each has to be noticed.
data/leaves.csv of plan.py says which parts the cell leaves and why. Every outlined part has to be in one place: in parts_in_reach.csv of the cell, or in elsewhere.csv.
The hours at a used mill are the minutes of the programs of the line and FACE seconds for each clamping, the same rule as in design/src/schedule.py. PEOPLE is its share for a person.
"""

import csv, io, math, pathlib, re, sys

D = pathlib.Path(__file__).resolve().parents[2]
sys.path.append(str(D / 'src'))
import turnedends  # noqa: E402

F, G = 'Mill/data/shop.csv', 'Mill/data/elsewhere.csv'
LONG = 'LongMill/data/elsewhere.csv'
AWAY = 'a milling shop'  # makes these parts for a line without a used mill, as LongMill/src/saving.py counts them
FACE = 120.0  # s for a clamping, as in design/src/schedule.py
HOLE = 25.0  # s for a hole, there too
PEOPLE = 0.4  # share of the time of a used mill in which a person stands there, HAND['MILL'] of design/src/schedule.py
FIRST, SECOND = (1000.0, 500.0, 500.0), (
    600.0,
    400.0,
    450.0,
)  # mm of travel of the first and of the other used mills, design/inputs/buy_as.csv
BESIDE = 20.0  # mm of travel that a cutter needs beside a blank
MOST = 4  # clampings of one side: a long blank is moved along the table, a wide one turned by half a turn
SEAT = 10.0  # min to mill a round seat into soft jaws, for each side of a round blank. Assumption
MOVE = 10.0  # min to find the zero again after a move, with a dial in two holes. Assumption, and not in the plan of the line
OUTSIDE = 'a shop with a mill of more travel'
NEWER = 'newer than the plan of the mills'
SHAPE = 'no cutter reaches it', 'metal stays behind'  # only a wire or a spark makes these corners
HELD = (  # words of plan.py, how a used mill holds such a part
    ('too thin', 'on a flat plate with double sided tape or under fingers'),
    ('along two axes', 'in the vice, turned over twice'),
    ('only a vice', 'in the vice'),
    ('too slim', 'in the vice with soft jaws'),
    ('only the pit', 'on blocks on the table, clamped at its lower frame'),
    ('too high', 'in the vice'),
    ('too long over so high', 'in the vice, with a longer holder'),
    ('no place for the clamps', 'in the vice with soft jaws, or on tape'),
    ('below the bars', 'in the vice on parallels'),
    ('axis ends', 'in the vice'),
    ('mm below the blank', 'in the vice, free below the hole'),
    ('no flat face at its ends', 'under fingers on a flat plate, a person finds its edge'),
    (NEWER, 'in the vice'),
    ('no flat spot on top', 'in the vice, a person finds its height'),
    ('too big', 'with clamps on the table'),
    ('blank is round', 'in the vice, in soft jaws: a person mills the round seat into them first'),
    ('has room for it', 'with clamps on the table'),
    ('it is welded', 'in the vice on parallels, clamped on its foot'),
)
WHY = (  # words of the simulation, what the shop does about it
    ('no cutter is so slim', 'deep narrow hole or slot: start hole and wire'),
    ('no cutter reaches it', 'narrow slot: wire'),
    ('cutter too long', 'deep corner: wire, or a spark with an electrode where the floor is closed'),
    ('too slim to hold', 'thin part: wire it out of a thicker block, then no clamp has to hold it'),
    ('by hand', 'thread or hole at an awkward place: mill, then tap by hand'),
    ('too big', 'larger or taller than our beds take: a mill with 1,000 mm of travel'),
)


def rd(p):
    with open(D / p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def tables():
    """Everything that this script reads."""
    names = ('Mill/data/parts_in_reach.csv', 'LongMill/data/parts_in_reach.csv', 'Mill/data/leaves.csv', 'LongMill/data/leaves.csv', 'Mill/data/work.csv', 'LongMill/data/work.csv', 'Outlines/index.csv', 'Programs/index.csv', '../planning/first_line.csv', '../planning/machines.csv', 'FirstLine/Frame/loose.csv')  # fmt: skip
    X = {n: rd(n) for n in names}
    return without_old(X)


def without_old(X):
    """The plans of both mills without the parts that have other programs or another blank now, or are gone (finding F239)."""
    size = lambda *v: tuple(round(x, 1) for x in sorted(map(float, v)))  # noqa: E731
    plan, line = {}, {}
    for r in X['Mill/data/work.csv']:
        n = r['program'].removeprefix('Outlines/')
        if n != r['program'] and '_f_' not in n:  # those only take a layer off, the line has none like them
            z = float(r['z']) - float(r['face'] or 0) - float(r['extra'] or 0)
            plan.setdefault(r['part'], {})[n] = size(r['x'], r['y'], z)
    for r in X['Outlines/index.csv']:
        if r['programs']:
            line[r['key']] = dict.fromkeys(r['programs'].split(), size(*r['block'].split('x')))

    def same(a, b):
        return a.keys() == b.keys() and all(abs(x - y) < 0.15 for n in a for x, y in zip(a[n], b[n]))

    old = {k for k, n in plan.items() if not same(n, line.get(k, {}))}
    of = lambda r: r.get('source') or r['program'].split('/')[0]  # noqa: E731
    # a part without any program of its holes is no work for a mill: its only hole may have been a fault
    gone = {r['part'] for r in X['Mill/data/work.csv'] if r['program'].startswith('Programs/')} - {
        f"{r['machine']}_{r['part']}" for r in X['Programs/index.csv'] if r['program']
    }
    # a part that is now turned from round bar leaves both mills until they are planned again. The lathe drills its middle too
    turned = {f'{m}_{no}' for m, no in turnedends.rows_of_steps()} & old
    drop = {'Outlines': old, 'Programs': gone | turned}
    stays = lambda n, r: 'Mill/' not in n or r['part'] not in drop.get(of(r), ())  # noqa: E731
    return {n: [r for r in L if stays(n, r)] for n, L in X.items()}


def newer_shape(Y):
    """A planted fault: the blank of a part of the mill cell is 5 mm longer than in its plan. Does a used mill get it?"""
    wait = lambda: {q['part'] for q in made(without_old(Y))[0] if q['why'] == NEWER}
    before = wait()
    k = next(r['part'] for r in Y['Mill/data/parts_in_reach.csv'] if r['source'] == 'Outlines' and r['part'] not in before)
    r = next(r for r in Y['Outlines/index.csv'] if r['key'] == k)
    a, *b = r['block'].split('x')
    r['block'] = 'x'.join([f'{float(a) + 5:g}', *b])
    return wait() - before == {k}


def newer(X):
    """Outlined parts that the plan of the mill cell has never seen. A used mill makes them until the cell is planned again."""
    known = {r['part'] for r in X['Mill/data/work.csv'] if r['program'].startswith('Outlines/')}
    out = []
    for r in X['Outlines/index.csv']:
        if r['programs'] and r['key'] not in known:
            blank = sorted((float(v) for v in r['block'].split('x')), reverse=True)
            out.append(dict(source='Outlines', part=r['key'], pieces='1', blank=' x '.join(f'{v:g}' for v in blank), why=NEWER))
    return out


def used_mill(blank):
    """The used mill that is large enough, by name, and how often it clamps each side. blank: mm, the longest first. Its thinnest side stands upright."""
    a, b, c = blank
    if a + BESIDE <= SECOND[0] and b + BESIDE <= SECOND[1] and c <= SECOND[2]:
        return 'second used mill', 1
    n = math.ceil((a + BESIDE) / FIRST[0]) * math.ceil((b + BESIDE) / FIRST[1])
    return ('first used mill', n) if n <= MOST and c <= FIRST[2] and b + BESIDE <= 2 * FIRST[1] else (OUTSIDE, 1)


def minutes(X):
    """{part: (minutes at a used mill for one piece, clampings)}. The outline of a machine part comes from Outlines and its holes from Programs, and it is one piece of metal."""
    out = {}
    for r in X['Outlines/index.csv']:
        sides = len({q.rsplit('_', 1)[-1] for q in r['programs'].split()})
        out[r['key']] = float(r['minutes'] or 0) + sides * FACE / 60, sides
    for r in X['Programs/index.csv']:
        if r['program']:
            k = f"{r['machine']}_{r['part']}"
            a, n = out.get(k, (0.0, 0))
            out[k] = a + int(r['holes']) * HOLE / 60 + FACE / 60, n + 1
    return out


def made(X):
    """Both tables and what is wrong: (elsewhere, shop, faults)."""
    bad = []
    cell = {(r['source'], r['part']) for r in X['Mill/data/parts_in_reach.csv']}
    long = {r['part'] for r in X['LongMill/data/parts_in_reach.csv']}
    waits = {r['place'] for r in X['../planning/first_line.csv'] if r['state'] != 'works'}
    loose = {f"Frame_{r['no']}" for r in X['FirstLine/Frame/loose.csv'] if r['first_line'] != 'stays'}
    names = sorted({r['place'] for r in X['../planning/first_line.csv']} | {r['id'] for r in X['../planning/machines.csv']}, key=len, reverse=True)  # fmt: skip
    place = lambda k: next(
        (n for n in names if re.search(rf'(^|[_ ]){re.escape(n)}([_ ]|$)', k)), 'Frame or shared'
    )  # noqa: E731
    said = {}
    for r in X['Mill/data/work.csv']:
        if r['hand']:
            said.setdefault(r['part'], []).append(r['hand'])
    of = {r['part']: r for r in X['Mill/data/work.csv']}
    line = {r['key']: r for r in X['Outlines/index.csv']}
    time, out, shop, seen = minutes(X), [], [], set()
    for r in X['Mill/data/leaves.csv'] + newer(X):
        k, blank = (r['source'], r['part']), [float(v) for v in r['blank'].split(' x ')]
        first, times = 'no' if place(k[1]) in waits or k[1] in loose else 'yes', 1
        seen.add(k)
        if k in cell:
            bad.append(f'{k[1]}: the cell makes it, and it leaves the cell too')
        each, sides = time.get(k[1], (0.0, 0))
        if not each:
            bad.append(f'{k[1]}: nobody knows its hours')
        if r['why'] in SHAPE:
            text = ' | '.join(said.get(k[1], []))
            how = next((h for w, h in WHY if w in text and w != 'too big'), 'corner that no cutter fills: wire')
            who, later, held = 'a shop with a wire', 'a shop with a wire', how
            shop.append(dict(part=k[1], place=place(k[1]), first_line=first, pieces=r['pieces'], metal={'soft': 'aluminium or plastic: see the cut list'}.get(of[k[1]]['metal'], of[k[1]]['metal']), block_mm=line[k[1]]['block'] if k[1] in line else r['blank'].replace(' ', ''), solid=f'outline and solid {k[1]}', what_for_the_shop=how, left_mm3=round(float(line.get(k[1], {}).get('left') or 0))))  # fmt: skip
        else:
            who, times = used_mill(blank)
            later = 'long mill' if k[1] in long else who
            held = next((h for w, h in HELD if w in r['why']), '')
            if not held:
                bad.append(f'{k[1]}: nobody says how a used mill holds it ({r["why"]})')
            if who == OUTSIDE:
                held = 'its own table holds it'
            elif times > 1:
                held += f', each side in {times} clampings'
        more = 0.0 if who.startswith('a shop') else sides * (times - 1) * MOVE + sides * SEAT * ('round' in r['why'])
        hours = 0.0 if who.startswith('a shop') else each * int(r['pieces']) / 60
        out.append(dict(source=k[0], part=k[1], first_line=first, pieces=r['pieces'], blank=r['blank'], why=r['why'], who=who, second_line=later, held=held, clampings=sides * times * int(r['pieces']), moves_h=f"{more * int(r['pieces']) / 60:.2f}", mill_h=f'{hours:.2f}', people_h=f'{hours * PEOPLE:.2f}'))  # fmt: skip
    for k, r in line.items():
        if r['programs'] and ('Outlines', k) not in cell | seen:
            bad.append(f'{k}: nobody makes it')
    return out, shop, bad


def left_by_long(X):
    """The parts that the long mill leaves: who makes them beside it, and who if the line has no used mill at all. (rows, faults)"""
    long, time, out, bad = {r['part'] for r in X['LongMill/data/parts_in_reach.csv']}, minutes(X), [], []
    leaves = {r['part'] for r in X['LongMill/data/leaves.csv']}
    wire = {
        r['part'] for r in X['Mill/data/leaves.csv'] if r['why'] in SHAPE
    }  # the mill cell came as far as their corners
    for r in X['LongMill/data/work.csv']:
        if r['part'] not in long | leaves:
            bad.append(f"{r['part']}: the long mill neither makes it nor leaves it")
    for r in X['LongMill/data/leaves.csv'] + newer(X):
        k, blank = (r['source'], r['part']), [float(v) for v in r['blank'].split(' x ')]
        if k[1] in long:
            bad.append(f'{k[1]}: the long mill makes it, and it leaves the long mill too')
        each, sides = time.get(k[1], (0.0, 0))
        if not each:
            bad.append(f'{k[1]}: nobody knows its hours')
        shape = r['why'] in SHAPE or k[1] in wire
        who, times = ('a shop with a wire', 1) if shape else used_mill(blank)
        held = 'corner that no cutter fills' if shape else next((h for w, h in HELD if w in r['why']), '')
        if not held:
            bad.append(f'{k[1]}: nobody says how a used mill holds it ({r["why"]})')
        more = 0.0 if who.startswith('a shop') else sides * (times - 1) * MOVE + sides * SEAT * ('round' in r['why'])
        hours = each * int(r['pieces']) / 60
        out.append(dict(source=k[0], part=k[1], pieces=r['pieces'], blank=r['blank'], why=r['why'], who=who, without_used_mill=who if who.startswith('a shop') else AWAY, held=held, clampings=sides * times * int(r['pieces']), moves_h=f"{more * int(r['pieces']) / 60:.2f}", mill_h=f'{hours:.2f}', people_h=f'{hours * PEOPLE:.2f}'))  # fmt: skip
    return out, sorted(set(bad))


def text(rows):
    f = io.StringIO()
    w = csv.DictWriter(f, rows[0], lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()


def main(check):
    X = tables()
    out, shop, bad = made(X)
    left, more = left_by_long(X)
    bad += more
    for name, rows in ((F, shop), (G, out), (LONG, left)):
        if not check:
            (D / name).write_text(text(rows), encoding='utf-8', newline='\n')
        elif not (D / name).exists() or (D / name).read_text(encoding='utf-8') != text(rows):
            bad.append(f'{name} is old, run Mill/src/shop.py')
    first = [r for r in shop if r['first_line'] == 'yes']
    print(f"for a shop with a wire: {len(shop)} parts, {len(first)} of them in the first line, {sum(int(r['pieces']) for r in first)} pieces")  # fmt: skip
    for who in sorted({r['who'] for r in out}):
        L = [r for r in out if r['who'] == who]
        one = [r for r in L if r['first_line'] == 'yes']
        total = lambda k, L=one: sum(float(r[k]) for r in L)  # noqa: E731
        print(f"{who}: {len(L)} parts, in the first line {len(one)}, {total('pieces'):.0f} pieces, {total('mill_h'):.0f} h at the machine and {total('people_h'):.0f} h of people, {total('moves_h'):.0f} h more to move long blanks along and to mill round seats")  # fmt: skip
    for who in sorted({r['who'] for r in left}):
        L = [r for r in left if r['who'] == who]
        print(
            f"the long mill leaves to {who}: {len(L)} parts, {sum(int(r['pieces']) for r in L)} pieces, {sum(float(r['mill_h']) for r in L):.0f} h"
        )
    print('faults', len(bad), *bad[:12], sep='\n' if bad else ' ')
    return bad


def test():
    """Each of these mistakes has to be noticed."""
    X = tables()
    if there := made(X)[2] + left_by_long(X)[1]:
        print('there are faults without a planted one:', *there[:5], sep='\n')
        return ['faults']
    right = 0
    gone = next(i for i, r in enumerate(X['Mill/data/leaves.csv']) if r['source'] == 'Outlines')
    big = next(i for i, r in enumerate(X['Mill/data/leaves.csv']) if r['why'] == 'too big')
    plants = {
        'a part that the cell leaves is forgotten': lambda Y: Y['Mill/data/leaves.csv'].pop(gone),
        'the cell loses a part and says nothing': lambda Y: Y['Mill/data/parts_in_reach.csv'].pop(3),
        'a part stands in both lists': lambda Y: Y['Mill/data/parts_in_reach.csv'].append(
            dict(Y['Mill/data/leaves.csv'][gone])
        ),
        'a reason that nobody knows': lambda Y: Y['Mill/data/leaves.csv'][big].update(why='the moon is full'),
        'a part without hours': lambda Y: [Y[n].clear() for n in ('Programs/index.csv',)],
    }
    LEFT = 'LongMill/data/leaves.csv'

    def lose(L):  # with the lines of both sources of it
        L[:] = [r for r in L if r['part'] != L[3]['part']]

    long = {
        'a part that the long mill leaves is forgotten': lambda Y: Y[LEFT].pop(3),
        'the long mill loses a part and says nothing': lambda Y: lose(Y['LongMill/data/parts_in_reach.csv']),
        'a part stands in both lists of the long mill': lambda Y: Y['LongMill/data/parts_in_reach.csv'].append(
            dict(Y[LEFT][3])
        ),
        'the long mill gives a reason that nobody knows': lambda Y: next(
            r for r in Y[LEFT] if r['why'] == 'only a vice holds it'
        ).update(why='the moon is full'),
    }
    for name, plant in (plants | long).items():
        Y = {k: [dict(r) for r in v] for k, v in X.items()}
        plant(Y)
        got = left_by_long(Y)[1] if name in long else made(Y)[2]
        right += bool(got)
        print('noticed' if got else 'NOT NOTICED', name, '|', got[0] if got else '')
    who = made(X)[0]
    for name, ok in {
        'a blank of 1200 x 1100 mm goes to no used mill': used_mill([1200.0, 1100.0, 20.0])[0] == OUTSIDE,
        'a blank of 900 x 450 mm goes to the first used mill': used_mill([900.0, 450.0, 20.0])
        == ('first used mill', 1),
        'a beam of 1630 mm is moved along once': used_mill([1630.0, 100.0, 36.0]) == ('first used mill', 2),
        'a small one goes to the second': used_mill([80.0, 45.0, 2.0])[0] == 'second used mill',
        'a round blank counts the time for its seat': all(
            float(r['moves_h']) for r in who if 'round' in r['why'] and float(r['mill_h'])
        ),
        'a bar of the tunnel is not for the first line': all(r['first_line'] == 'no' for r in who if r['part'] == 'Frame_170'),
        'no part leaves without a machine': all(r['who'] and r['held'] for r in who),
        'a part with another blank than in the plan goes to a used mill': newer_shape(
            {k: [dict(r) for r in v] for k, v in X.items()}
        ),
    }.items():
        right += ok
        print('right' if ok else 'WRONG', name)
    total = len(plants) + len(long) + 8
    print(f'{right} of {total} right')
    return [] if right == total else ['not all']


if __name__ == '__main__':
    sys.exit(1 if (test() if '--test' in sys.argv else main('--check' in sys.argv)) else 0)
