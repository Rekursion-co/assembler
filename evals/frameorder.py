"""Can somebody put up the frame of the first line in the order of its list? A second look at design/FirstLine/Assembly/frame.csv.
It reads the files and uses nothing of the programs that wrote them, because a check with the same sum as its program sees nothing (F363).

    parts      every part of the first line comes once, under its own number and name, and none that the first line does without
    way        every part and every group from the bench gets to its place on its path, past everything that stands there already
    hold       every part and every group touches something that stands there already
    joints     every joint with a screw, weld, clip, anchor or plate has its step, after both of its parts are there. No step for a joint that is not there
    plates     every plate of Frame/splices.csv names the parts that its joints join, and every joint that needs a plate has one

Parts are boxes, as in data/frame_source.json. Parts that are put together on the bench only meet each other there. Then the whole group moves.

python frameorder.py          exit code 0 if nothing is wrong
python frameorder.py --test   plants mistakes in copies of the lists, each has to be noticed
"""

import collections as C
import copy
import csv
import json
import pathlib
import re
import sys

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1] / 'design'
STEPS = 'FirstLine/Assembly/frame.csv'
TOUCH = 0.3  # mm: two boxes that overlap by less only touch
FAR = 1e5  # mm: a part comes from outside of everything
BARE = 'contact land'  # a joint that only lies on its face
PATH = r'moves ([+-][xyz])(?: then ([+-][xyz]) last ([\d.]+) mm)?'


def rd(path):
    with open(H / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def lists():
    return dict(
        parts=rd('Frame/parts.csv'),
        joints=rd('Frame/joints.csv'),
        plates=rd('Frame/splices.csv'),
        out={r['no'] for r in rd('FirstLine/Frame/loose.csv') if r['first_line'] != 'stays'},
        boxes={
            str(r[9]): tuple((r[1 + i], r[1 + i] + r[4 + i]) for i in range(3))
            for r in json.loads((H / 'data/frame_source.json').read_text(encoding='utf-8'))
        },
        steps=rd(STEPS),
    )


def meet(a, b):
    return all(a[i][1] - b[i][0] > TOUCH and b[i][1] - a[i][0] > TOUCH for i in range(3))


def drawn(b, way, mm):
    """The box and everything that it runs through on its last mm in the direction way."""
    k, s = 'xyz'.index(way[1]), [list(x) for x in b]
    s[k][0 if way[0] == '+' else 1] += -mm if way[0] == '+' else mm
    return tuple(map(tuple, s))


def moved(b, way, mm):
    """The box before its last mm in the direction way."""
    k, q = 'xyz'.index(way[1]), -mm if way[0] == '+' else mm
    return tuple((x[0] + q, x[1] + q) if i == k else x for i, x in enumerate(b))


def sweeps(b, path):
    m = re.fullmatch(PATH, path)
    if not m:
        return None
    one, two, mm = m.groups()
    return [drawn(b, two, float(mm)), drawn(moved(b, two, float(mm)), one, FAR)] if two else [drawn(b, one, FAR)]


def errors(L):
    bad = []
    say = lambda what, text: bad.append((what, text))
    name = {r['no']: r['name'] for r in L['parts']}
    box = {r['no']: [L['boxes'][i] for i in r['ids'].split() if i in L['boxes']] for r in L['parts']}
    slab = {no for no in name if name[no] == 'Floor slab'}
    alone = {n: no for no, n in name.items() if list(name.values()).count(n) == 1}
    touch = C.defaultdict(set)
    for j in L['joints']:
        touch[j['a']].add(j['b'])
        touch[j['b']].add(j['a'])
    joint = {j['key']: j for j in L['joints']}
    here = {k: j for k, j in joint.items() if not L['out'] & {j['a'], j['b']}}
    stands, bench, base, seen, done = set(slab), set(), None, set(slab), C.Counter()

    def comes(nos, path, step, among):
        who = f"step {step}, {' '.join(sorted(nos)[:3])} {name[min(nos)]}"
        for no in nos:
            for b in box[no]:
                way = sweeps(b, path)
                if way is None:
                    return say('way', f'{who}: nobody can read the path "{path}"')
                for o in among - nos:
                    if any(meet(s, c) for s in way for c in box[o]):
                        return say('way', f'{who} {path}: runs into {o} {name[o]}')
        if not any(touch[no] & among for no in nos):
            say('hold', f'{who}: touches nothing that is there already')

    for r in L['steps']:
        if r['do'] == 'put in place':
            m = re.fullmatch(r'Frame_(\d{3})', r['item'])
            no = m[1] if m else alone.get(r['part'])
            if no not in name or not box[no]:
                say('parts', f"step {r['step']}: no such part, {r['item']} {r['part']}")
                continue
            if name[no] != r['part']:
                say('parts', f"step {r['step']}: {no} is a {name[no]} and not a {r['part']}")
            if no in seen:
                say('parts', f"step {r['step']}: {no} {name[no]} comes twice")
            if no in L['out']:
                say('parts', f"step {r['step']}: the first line does without {no} {name[no]}")
            if r['comes_from'].startswith('place in bench'):
                if bench:
                    say('way', f"step {r['step']}: the group of {base} {name[base]} still lies on the bench")
                    stands |= bench
                bench, base = {no}, no
            else:
                comes({no}, r['comes_from'], r['step'], bench or stands)
                (bench or stands).add(no)
            seen.add(no)
        elif r['do'] == 'mount the group':
            if not bench or r['part'] != name[base]:
                say('way', f"step {r['step']}: no group of a {r['part']} lies on the bench")
                continue
            comes(set(bench), r['comes_from'], r['step'], stands)
            stands |= bench
            bench, base = set(), None
        for key in re.findall(r'joint (\S+?)(?:[,;]|$)', r['screw_rows']):
            if key not in here:
                say('joints', f"step {r['step']}: {key} is not a joint of the first line")
                continue
            done[key] += 1
            two = {here[key]['a'], here[key]['b']}
            if not two <= stands and not two <= bench:
                say('joints', f"step {r['step']}: {key} {r['do']}, but its two parts are not together yet")
            if {r['part'], r['onto']} != {name[x] for x in two}:
                say('joints', f"step {r['step']}: {key} joins {' and '.join(sorted(name[x] for x in two))}")
    if bench:
        say('way', f'the group of {base} {name[base]} never leaves the bench')
    for no in sorted(set(name) - L['out'] - seen):
        say('parts', f'{no} {name[no]} has no step')
    for k, j in here.items():
        if j['type'] != BARE and not done[k]:
            say('joints', f"{k} ({j['type']}, {j['name_a']} and {j['name_b']}) has no step")
    plated = C.Counter()
    for p in L['plates']:
        keys = p['joints'].split()
        plated.update(keys)
        if [k for k in keys if k not in here]:
            say('plates', f"{p['no']} belongs to a joint that the first line does not have")
            continue
        joined, named = {x for k in keys for x in (here[k]['a'], here[k]['b'])}, set(p['parts'].split())
        if joined - named:
            say('plates', f"{p['no']} names {p['parts']}, its joints join {' '.join(sorted(joined))}")
        for x in sorted(named - joined):  # the upright or sill behind a joint that needs no plate of its own
            if p['size'] or not touch[x] & joined:
                say('plates', f"{p['no']} names {x} {name.get(x, '')}, which has nothing to do with its joints")
    for k, j in here.items():
        if (j['type'] == 'splice plate') != (plated[k] == 1):
            say('plates', f"{k} ({j['type']}) has {plated[k]} plates")
    return bad


def test(L):
    """Plants one mistake each. Notes which question has to notice it."""
    S = L['steps']
    put = [i for i, r in enumerate(S) if r['do'] == 'put in place']
    free = [i for i in put if S[i]['comes_from'].startswith('moves') and S[i]['item'].startswith('Frame_')]
    group = [i for i, r in enumerate(S) if r['do'] == 'mount the group']
    screw = [i for i, r in enumerate(S) if r['do'] == 'screw on']
    one_up = lambda t: re.sub(r'\d{3}', lambda m: f'{int(m[0]) + 1:03d}', t)
    turn = str.maketrans('+-', '-+')

    def steps(change):
        def f(G):
            G['steps'] = change(G['steps'])

        return f

    def cell(i, col, value):
        def f(G):
            G['steps'][i][col] = value(G['steps'][i][col])

        return f

    def each(rows, col, value):
        def f(G):
            for i, r in enumerate(G['steps']):
                if i in rows:
                    r[col] = value(r[col])

        return f

    def plate(i, col, value):
        def f(G):
            G['plates'][i][col] = value(G['plates'][i][col])

        return f

    def body(G):
        """A post that stands where a group has to go through."""
        b = next(r for r in G['parts'] if r['no'] == S[free[0]]['item'][6:])['ids'].split()[0]
        G['boxes'][b] = ((-5000.0, 9000.0), (-5000.0, 9000.0), (1500.0, 1510.0))

    last = max(free)
    stays = next(r['no'] for r in L['parts'] if r['no'] in L['out'])
    faults = [
        ('a part is left out', 'parts', steps(lambda s: [r for i, r in enumerate(s) if i != free[200]])),
        ('a part comes twice', 'parts', steps(lambda s: s + [dict(s[free[50]])])),
        ('the number of a part is one too high', 'parts', cell(free[10], 'item', one_up)),
        ('all numbers are one too high', 'parts', each(set(free), 'item', one_up)),
        ('a part that the first line does without', 'parts', cell(free[20], 'item', lambda _: f'Frame_{stays}')),
        ('a name that is not in the frame', 'parts', cell(free[30], 'part', lambda _: 'Shelf of oak')),
        ('the last part comes first', 'way', steps(lambda s: [s[last]] + s[:last] + s[last + 1 :])),
        ('the order is turned round', 'way', steps(lambda s: s[::-1])),
        ('all parts come from the other side', 'way', each(set(free), 'comes_from', lambda t: t.translate(turn))),
        ('the groups come from the other side', 'way', each(set(group), 'comes_from', lambda t: t.translate(turn))),
        ('a group stays on the bench', 'way', steps(lambda s: [r for i, r in enumerate(s) if i != group[5]])),
        ('a path that nobody can read', 'way', cell(free[40], 'comes_from', lambda _: 'somehow')),
        ('something stands in the way of everything', 'way', body),
        ('the first part comes last', 'hold', steps(lambda s: [r for i, r in enumerate(s) if i != put[0]] + [s[put[0]]])),
        ('a joint has no step', 'joints', steps(lambda s: [r for r in s if r['screw_rows'] != s[screw[100]]['screw_rows']])),
        ('screws before the second part is there', 'joints', steps(lambda s: [s[screw[300]]] + s[:screw[300]] + s[screw[300] + 1 :])),
        ('a step for a joint that is not there', 'joints', cell(screw[7], 'screw_rows', lambda _: 'joint FRAME-1-999')),
        ('a step names the wrong part', 'joints', cell(screw[9], 'onto', lambda _: 'Shelf of oak')),
        ('a plate is missing', 'plates', lambda G: G['plates'].pop(20)),
        ('a plate names the wrong parts', 'plates', plate(30, 'parts', one_up)),
        ('a plate belongs to another joint', 'plates', plate(40, 'joints', lambda _: L['plates'][41]['joints'])),
    ]  # fmt: skip
    missed = 0
    for text, what, plant in faults:
        G = copy.deepcopy(L)
        plant(G)
        n = C.Counter(w for w, _ in errors(G))
        missed += not n[what]
        print(f"{'noticed' if n[what] else 'MISSED '}  {what:7} {text} ({dict(n)})")
    print(f'{len(faults)} planted mistakes, {missed} missed')
    return missed


def main(a):
    L = lists()
    bad = errors(L)
    do = C.Counter(r['do'] for r in L['steps'])
    for what, text in bad[:30]:
        print(f'{what}: {text}')
    print(
        f"{do['put in place']} parts and {do['mount the group']} groups put in place in {len(L['steps'])} steps, {len(L['plates'])} plates: {len(bad)} faults"
    )
    return 1 if bad or '--test' in a and test(L) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
