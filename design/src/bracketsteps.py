"""The order of the build with every real screw, written for the person who assembles: Machines/<machine>/brackets.csv. undo.py takes each machine apart on paper, this is its order
backwards, so every screw can be reached when its turn comes. The column tool says where a screwdriver has no room and it takes the hand key.
What holds without a screw (a plug, a bearing, a drive with its carriage) goes in together, unless a row "put together now" or "put the drive together" comes later: until there its two halves are apart. First on the bench: what is glued or welded together. Exit code 1 if a joint of Stages/ is missing in the list.
"""

import csv, json, pathlib, re, sys, collections as C, concurrent.futures as cf

sys.dont_write_bytecode = True
import undo, slidein, bodies
from fixings import GRIP

H = pathlib.Path(__file__).resolve().parents[1]
rd = undo.rd
NM = {
    M: round(0.2 * F * M / 1000, 1) for M, F in GRIP.items()
}  # tightening torque for the clamping force that fixings.py counts on, friction 0.2
SHEAR = {'acetal': 35, 'g10': 40}  # N/mm2 in the thread, as in finalise.py. Two times safety
SRC = json.loads((H / 'data/source.json').read_text())
REP = bodies.replaced()
PART = {q: no for no, L in bodies.blocks().items() for q in L[1:]}  # brackets that are one part with another
UNITS = [
    dict(e, parts=e['holes']) for f_ in ('units', 'feeds') for e in json.loads((H / f'Units/{f_}.json').read_text())
]
WAY = {
    ('x', 1): 'from the left (towards +x)',
    ('x', -1): 'from the right (towards -x)',
    ('y', 1): 'from the front (towards +y)',
    ('y', -1): 'from the back (towards -y)',
    ('z', 1): 'from below',
    ('z', -1): 'from above',
}
# how far two rails of a pair may be out of parallel, mm: HIWIN catalogue of the MG series, table 2-4-6, preload Z0. Units with a built-in rail are taken as MGN9, the tightest of the rails used here
PARALLEL = {'MGN9': 0.004, 'MGN12': 0.009, 'MGN15': 0.010}
FOIL = '0.01, 0.02, 0.03, 0.05 and 0.1 mm'  # the shim foils in prices.csv
G_ = lambda r: 'epoxy' in r['how'] or r['how'].startswith('glue')


def nm(m, r):
    """Torque for one screw of a bracket. In plastic only what the thread can hold twice."""
    soft = [SHEAR[p['material']] for p in SRC[m]['parts'] if p['name'] == r['thread_part'] and p['material'] in SHEAR]
    if not soft:
        return NM.get(int(r['M']), '')
    M = int(r['M'])
    return float(f"{0.2 * min(GRIP[M], soft[0] * 3.1416 * M * float(r['thread_mm']) * 0.5 / 2) * M / 1000:.2g}")


def pairs(m):
    """Axes of a machine that run on two rails: (axis, first item, second item, allowed error)."""
    P = C.defaultdict(list)
    for r in rd('Stages/moments.csv'):
        if r['machine'] == m and r['rails_sharing'] == '2':
            P[r['axis'], r['item'].endswith(' second stage')].append((r['item'], r['rail'] or r['unit']))
    out = []
    for (axis, _), v in P.items():
        assert len(v) == 2, (axis, v)
        size = next((k for k in PARALLEL if v[0][1].startswith(k)), 'MGN9')
        out.append((axis, v[0][0], v[1][0], PARALLEL[size]))
    return out


def parallel(m, out):
    """Two rails are never screwed down one after the other: the holes let them stand 0.2 mm wrong, the rails take 0.01 mm. The first is fixed, the second follows the running carriage."""
    names = lambda r, i: any(r[k] == i or r[k].endswith(' of ' + i) for k in ('part', 'onto'))
    for axis, a, b, e in pairs(m):
        last = max((n for n, r in enumerate(out) if names(r, a) or names(r, b)), default=None)
        assert last is not None, (axis, 'no step for either rail')
        for r in out:
            if names(r, b) and r['do'] == 'screw on':
                r['note'] = '; '.join(
                    t
                    for t in (r['note'], f'finger tight only: torque comes with "tighten the second rail" of {axis}')
                    if t
                )
        say = lambda do, note: dict(dict.fromkeys(out[0], ''), do=do, part=b, onto=a, note=f'pair {axis}: {note}')
        out[last + 1 : last + 1] = [
            say(
                'fix the first rail',
                f'only {a}: all its screws to the torque in their steps. Set a dial gauge along it: straight within {e:.3f} mm in 100 mm',
            ),
            say(
                'run the travel',
                f'drives without power, a lift held from below. {b} is finger tight. Move the driven part five times from end to end by hand, both screws or belts by the same amount. {b} finds its own place',
            ),
            say(
                'tighten the second rail',
                f'stop the driven part at each screw place of {b} and tighten there, from the middle outwards, half the torque first, then all. The hand force must not rise. If it does, loosen and run again',
            ),
            say(
                'shim',
                f'dial gauge on the driven part: error over the travel at most {e:.3f} mm. Fill what is left under {b} with foil of {FOIL}, loosen no screw of {a}',
            ),
            say(
                'glue',
                f'last of all: a bead of toughened epoxy along the edges of {b} and its brackets, none on the rail or the carriage. Leave it overnight, then run the travel once more',
            ),
        ]
    for n, r in enumerate(out):
        r['step'] = n + 1


def one(m):
    FX = C.defaultdict(list)
    [FX[r['clear_part'], r['thread_part']].append(r) for r in rd('Stages/fixings.csv') if r['machine'] == m]
    GL = [r for r in rd('Stages/glued.csv') if r['machine'] == m]
    order = undo.machine((m))
    rounds, reach, bench = order[5:8]
    up = lambda j: f'; on the bench, {bench[j]} goes up in one piece later' if j in bench else ''
    MP = C.defaultdict(list)  # the screws between the parts of the machine itself
    at_ = C.defaultdict(list)
    [at_[r['joint']].append(r) for r in rd(f'Machines/{m}/screws.csv')]
    JT = {j['key']: j for j in rd(f'Machines/{m}/joints.csv')}
    work = {p['id'] for p in SRC[m]['parts'] if p['payload'] and p['group'] != 'fixed'}
    carrier = {(j['name_a'], j['name_b']) for j in JT.values() if {j['part_a'], j['part_b']} <= work}
    for j in JT.values():
        if j['type'] == 'screw':
            MP[undo.ends(m, j)[2:]] += [
                dict(r, torque=j['torque_Nm'], dowels=j['dowels']) for r in at_[j['key']] if r['replaced'] != 'yes'
            ]
    tool = lambda j: (
        'screwdriver'
        if all(reach[j])
        else (
            f'hand key for {reach[j].count(False)} of {len(reach[j])}, screwdriver for the rest'
            if any(reach[j])
            else 'hand key'
        )
    )
    out = []
    seen = set()
    done = []

    def add(**k):
        out.append(
            dict(
                dict(
                    step=len(out) + 1,
                    do='',
                    part='',
                    onto='',
                    screws='',
                    torque_Nm='',
                    driver='',
                    tool='',
                    at='',
                    note='',
                ),
                **k,
            )
        )

    # parts that hang on a bracket only: sequence.csv does not have them, so they are fitted to each other on the bench first
    q = SRC[m]
    P = {p['id']: p for p in q['parts']}
    seq = set(' '.join(r['members'] for r in rd(f'Machines/{m}/sequence.csv')).split())
    listed = {n for r in rd('Stages/fixings.csv') if r['machine'] == m for n in (r['clear_part'], r['thread_part'])}
    gone = slidein.replaced(m)
    HO = {r['item']: r['no'] for r in rd('Holders/holders.csv') if r['machine'] == m}
    left = [
        i
        for i, p in P.items()
        if i not in seq
        and not p['payload']
        and i not in REP.get(m, ())
        and p['name'] not in gone
        and slidein.bare(p['name']) not in gone
    ]
    UN = [e for e in UNITS if e['machine'] == m]
    for i in sorted(left, key=lambda i: (P[i]['name'] not in listed, i)):
        for l in q['links']:
            if i not in l['parts'] or l['kind'].startswith(('slide', 'spin')):
                continue
            k = next(v for v in l['parts'] if v != i)
            a, b = (P[i]['name'], P[k]['name']) if P[i]['name'] not in listed else (P[k]['name'], P[i]['name'])
            if b in HO and a not in HO:
                a, b = b, a
            if {a, b} in done or k in REP.get(m, ()) or P[k]['group'] != P[i]['group'] or b in gone or a in gone:
                continue
            done.append({a, b})
            h = HO.get(a, '')
            u = next(
                (e for e in UN if a in e['parts'] and b in e['parts'] or 'magnet' in a.lower() and b in e['parts']),
                None,
            )
            add(
                do='screw on the bench' if u else 'glue on the bench',
                part=a,
                onto=b,
                note='; '.join(
                    t for t in (f"see Units/{u['name']}" if u else '', f'in its holder {h}' if h else '') if t
                ),
            )
    for i in left:
        if any(P[i]['name'] in d for d in done) or P[i]['name'] in listed:
            continue
        near = {P[v]['name'] for l in q['links'] if i in l['parts'] for v in l['parts'] if v != i}
        u = next((e['name'] for e in UN if near & set(e['replaces'])), '')
        add(
            do='clamp on the bench' if P[i]['material'] == 'bought' else 'glue on the bench',
            part=P[i]['name'],
            onto=u,
            note='with the unit drawn in Units/',
        )
    late = {j[1:] for x in rounds for j in x if j[0] == 'later' and len(j) == 3}

    def bond(r, where):
        add(
            do=('glue ' if G_(r) else 'join ') + where,
            part=r['part_a'],
            onto=r['part_b'],
            note=r['how'] + (f". Face {r['face_mm']} mm. Leave it overnight" if G_(r) else ''),
        )

    for r in GL:
        if (r['part_a'], r['part_b']) not in late:
            bond(r, 'on the bench')
    for i, rnd in enumerate(reversed(rounds)):
        for j in rnd:
            if j[0] == 'later' and len(j) == 4:
                if j[1] != 'drive':  # a plug, a bearing, a guide or a glued joint between parts of the machine
                    r = JT[j[2]]
                    add(
                        do='glue in the machine' if j[1] == 'glued' else 'put together now',
                        part=r['name_a'],
                        onto=r['name_b'],
                        note=f"{r['type']}, joint {j[2]}" + ('. Leave it overnight' if r['type'] == 'bond' else ''),
                    )
                    continue
                u = next((e['name'] for e in UN if e['item'] == j[2]), '')
                add(
                    do='put the drive together',
                    part=j[2],
                    note=(
                        f'see Units/{u}'
                        if u
                        else 'until here its two halves were apart: the carriage goes onto the end of the rail, then the screw or the belt goes in'
                    ),
                )
                continue
            if j[0] == 'later' and len(j) == 3:
                [bond(r, 'in the machine') for r in GL if (r['part_a'], r['part_b']) == j[1:]]
                continue
            if j in seen:
                continue
            seen.add(j)
            if MP[j]:
                add(
                    do='screw on',
                    part=j[0],
                    onto=j[1],
                    screws=', '.join(f'{k} x {s}' for s, k in C.Counter(f"M{r['M']}x{r['L']}" for r in MP[j]).items()),
                    torque_Nm=' / '.join(dict.fromkeys(r['torque'] for r in MP[j])),
                    driver=', '.join(dict.fromkeys(WAY[r['axis'], -int(r['driver_side'])] for r in MP[j])),
                    tool=tool(j),
                    at=' '.join(f"({r['x']}, {r['y']}, {r['z']})" for r in MP[j]),
                    note=(
                        'a carrier or a piece of the work, on a bench of its own'
                        if j in carrier
                        else 'parts of the machine: joints.csv, screws.csv'
                    )
                    + ''.join(
                        f'. Then two dowels {d[2:]} mm, drilled and reamed through both'
                        for d in dict.fromkeys(r['dowels'] for r in MP[j])
                        if d
                    )
                    + up(j),
                )
            S = FX.get(j)
            assert S or MP[j], (m, 'no screws in the lists for', j)
            if not S:
                continue
            n = C.Counter(
                (
                    f"M{r['M']}x{r['length']}",
                    float(r['washer'] or 0),
                    WAY[r['along'], int(r['into'])],
                    nm(m, r),
                )
                for r in S
            )
            add(
                do='screw on',
                part=j[0],
                onto=j[1],
                screws=', '.join(
                    f'{k} x {s}' + (f' with washers {w:g} mm' if w else '') for (s, w, _, _), k in n.items()
                ),
                torque_Nm=' / '.join(str(t) for t in dict.fromkeys(t for *_, t in n)),
                driver=', '.join(dict.fromkeys(w for _, _, w, _ in n)),
                tool=tool(j),
                at=' '.join(f"({r['x']}, {r['y']}, {r['z']})" for r in S),
                note=("threads of the bought part" if S[0]['kind'][:5] == 'maker' else '') + up(j),
            )
    lost = [j for j in FX if j not in seen]
    # every screw of the machine once: those of the brackets, and those between its parts
    real = sum(map(len, FX.values())) + sum(map(len, MP.values()))
    listed = sum(int(s.split(' x ')[0]) for r in out for s in r['screws'].split(', ') if s)
    assert listed == real == order[2], (
        m,
        listed,
        'screws in the list,',
        real,
        'in the machine,',
        order[2],
        'taken apart',
    )
    [add(do='CANNOT BE REACHED', part=j[0], onto=j[1]) for j in lost]
    parallel(m, out)
    for r in out:
        for q in dict.fromkeys(re.findall(r'\bJ\d+\b', f"{r['part']} {r['onto']}")):
            if q in PART:
                r['note'] = '; '.join(t for t in (r['note'], f'{q} is one part with {PART[q]}') if t)
    with open(H / f'Machines/{m}/brackets.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(out[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    p = H / f'Machines/{m}/README.md'
    t = p.read_text(encoding='utf-8')
    a = '[Assembly sequence](sequence.csv)'
    if '(brackets.csv)' not in t:
        assert t.count(a) == 1, m
        p.write_text(
            t.replace(a, a + ' · [Order of the build with every screw](brackets.csv)'), encoding='utf-8', newline='\n'
        )
    return len(out), len(lost)


if __name__ == '__main__':
    ms = list(json.loads((H / 'data/source.json').read_text()))
    with cf.ProcessPoolExecutor(12) as ex:
        R = list(ex.map(one, ms))
    print(
        'machines',
        sum(r[0] > 0 for r in R),
        '| steps',
        sum(r[0] for r in R),
        '| joints missing in the list',
        sum(r[1] for r in R),
    )
    sys.exit(1 if sum(r[1] for r in R) else 0)
