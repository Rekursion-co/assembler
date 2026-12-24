"""Making: can the parts be held, drilled, threaded and finished as the programs and drawings say?"""

import glob
import itertools
import math
import pathlib
import re

from models.lib import DESIGN, data, judge, missing, num, rows

AREA = 'making'
CORE = {
    2: 1.6,
    2.5: 2.05,
    3: 2.5,
    4: 3.3,
    5: 4.2,
    6: 5.0,
    8: 6.8,
    10: 8.5,
    12: 10.2,
}  # ISO 2306 drill sizes for coarse threads


def grip():
    c = rows('Outlines/clamping.csv')
    low = [r for r in c if num(r['grip_mm']) < max(8.0, num(r['cut_deep_mm']) / 5) - 0.11]
    worst = max(low, key=lambda r: num(r['cut_deep_mm']), default={'program': ''})
    return judge(
        'making.grip',
        AREA,
        'Milling set-ups that hold the block on less than 8 mm',
        len(low),
        'set-ups',
        0,
        'lower',
        worst['program'],
        'shop rule: hold at least 8 mm and a fifth of the depth cut',
        f'{len(c)} set-ups. Do not run these programs.',
    )


def bores():
    n = [r['key'] for r in rows('Outlines/index.csv') if 'boring head' in r['note']]
    return judge(
        'making.bores',
        AREA,
        'Milled parts with a fit that no program finishes to size',
        len(n),
        'parts',
        0,
        'lower',
        ', '.join(n[:3]),
        'H6 and H7 need a reamer or boring head',
    )


def tapping():
    wrong, n = 0, 0
    for f in sorted(glob.glob(str(DESIGN / 'Machines/*/holes.csv'))) + [str(DESIGN / 'Frame/holes.csv')]:
        for h in rows(f):
            if h['kind'] == 'tapped' and num(h['M']) in CORE:
                n += 1
                wrong += abs(num(h['dia']) - CORE[num(h['M'])]) > 0.11
    odd = [
        t['dia_mm']
        for t in rows('Outlines/tools.csv')
        if t['kind'] == 'drill' and any(abs(num(t['dia_mm']) - 0.84 * m) < 0.001 for m in (2, 3, 4, 6, 8))
    ]
    return [
        judge(
            'making.thread_drills',
            AREA,
            'Tapped holes of the machines and frame drilled to an unsuitable size',
            wrong,
            'holes',
            0,
            'lower',
            '',
            'ISO 2306',
            f'{n} tapped holes',
        ),
        judge(
            'making.thread_size_drills',
            AREA,
            'Drills in the milling programs that are 0.84 times a thread size and are followed by no tap',
            len(odd),
            'drills',
            0,
            'lower',
            ', '.join(odd) + ' mm',
            'ISO 2306',
            'The brackets and drive parts model a thread as 0.84·M. Buyable drills are 2.5, 3.3 and 1.6 mm.',
        ),
    ]


def faults():
    d = [r for r in rows('data/drawcheck.csv') if r['result'] != 'agrees']
    return judge(
        'making.drawings_agree',
        AREA,
        'Drawing sheets that do not agree with the parts list',
        len(d),
        'sheets',
        0,
        'lower',
        ', '.join(f"{r['machine']} {r['sheet']}" for r in d[:4]),
        'data/drawcheck.csv',
    )


def drawn():
    """Every made part outside the machine folders needs a sheet that was read back against its solid."""
    need = [r['name'] for r in rows('Stages/stageparts.csv')]
    need += [r['no'] for r in rows('Stages/adapters.csv') if r['no'] and r['size']]
    units = [r for t in ('Units/units', 'Units/feeds', 'Slides/slides', 'Slides/own') for r in rows(t + '.csv')]
    need += [r['name'] for r in units]
    for r in rows('Holders/holders.csv'):
        plate = [
            u['name'] for u in units if u['machine'] == r['machine'] and u['item'] == r['item']
        ]  # the flange plate of the lift brake is a unit
        need += [] if 'printed' in r['material'] else plate if r['solid'].startswith('no file') and plate else [r['no']]
    read = rows('data/sheetcheck.csv') if (DESIGN / 'data/sheetcheck.csv').exists() else []
    good = {r['part'] for r in read if r['result'] == 'agrees' and (DESIGN / r['file']).exists()}
    good |= {g.split('_')[0] for g in good if re.match(r'[HJ]\d+_', g)}  # brackets and holders go by their number
    gone = sorted({n for n in need if n not in good})
    return judge(
        'making.undrawn_parts',
        AREA,
        'Brackets, drive parts, holders, slides, units and feeds without a sheet that agrees with the solid',
        len(gone),
        'parts',
        0,
        'lower',
        ', '.join(gone[:3]),
        'data/sheetcheck.csv, read back from the PDF by src/sheetcheck.py',
        f'{len(set(need))} parts. A STEP file carries no fits, threads or finish.',
    )


def lathe_steps():
    """Turned parts whose sheet has no steps for the lathe."""
    S = rows('data/sheets.csv') if (DESIGN / 'data/sheets.csv').exists() else []
    turned = [r for r in S if re.search(r'turned|ground rod|h6 pin', r['material']) and 'printed' not in r['material']]
    gone = [r['part'] for r in turned if not num(r['lathe_steps'])]
    return judge(
        'making.lathe_steps',
        AREA,
        'Turned parts without steps for the lathe',
        len(gone) if S else None,
        'parts',
        0,
        'lower',
        ', '.join(gone[:3]),
        'data/sheets.csv',
        f'{len(turned)} parts are named as turned',
    )


def inspection():
    """Every fit needs a line in the plan: limits, a tool that uses up a third of them at most, how many, and what happens with a wrong part."""
    question = 'Fits without a line in the inspection plan, or with a tool that is too coarse for them'
    basis = 'a tool may be off by a third of the limits at most, usual shop rule'
    fits = rows('data/fits.csv') if (DESIGN / 'data/fits.csv').exists() else []
    plan = rows('Parts/inspection.csv') if (DESIGN / 'Parts/inspection.csv').exists() else []
    off = {r['tool'].split(',')[0]: num(r['can_be_off_mm']) for r in rows('Parts/gauges.csv')} if plan else {}
    on, bad = {}, []
    for r in plan:
        on.setdefault((r['part'], r['sheet'].split('line ')[-1]), []).append(r)
        wide = num(r['upper_mm']) - num(r['lower_mm'])
        if off.get(r['tool'].split(',')[0], 9.0) > wide / 3 + 1e-9 or not r['if_wrong'] or not r['how_many']:
            bad.append(f"{r['part']} {r['what']}")
    for r in fits:
        if not any(
            num(p['size']) == num(r['size'])
            and abs(num(p['upper_mm']) - num(r['upper_mm'])) < 1e-6
            and abs(num(p['lower_mm']) - num(r['lower_mm'])) < 1e-6
            for p in on.get((r['part'], r['line']), [])
        ):
            bad.append(f"{r['part']} Ø{r['size']} {r['fit']}")
    first = plan[0]['what'] if plan else 'no plan'
    return judge(
        'making.inspection',
        AREA,
        question,
        len(bad) if fits and plan else None,
        'sizes',
        0,
        'lower',
        ', '.join(bad[:3]),
        basis,
        f'{len(plan)} lines for {len(fits)} fits on the sheets, first line: {first}. A machinist has not reviewed it.',
    )


def screw_ends():
    """Each ball screw needs a line in the drawing, and an end that the nut of the bearing can pass over."""
    n = sum(1 for r in rows('Stages/stageparts.csv') if r['role'] == 'nut')
    T = rows('Stages/ball_screws.csv') if (DESIGN / 'Stages/ball_screws.csv').exists() else []
    good = 0
    for r in T:
        d, p = (float(v) for v in re.match(r'M([\d.]+)x([\d.]+)', r['thread']).groups())
        core = d - 1.0825 * p  # inside of the nut, ISO 724
        whole = sum(float(r[k]) for k in ('B_end', 'C_fine_thread', 'D_journal', 'E_screw_thread', 'F_free_journal'))
        if (
            float(r['end_h6']) < core
            and abs(whole - float(r['A_whole'])) < 0.05
            and float(r['D_journal']) >= 2 * float(r['journal_h6']) - 2
        ):
            good += int(r['pieces'])
    missing_ = n - good if glob.glob(str(DESIGN / 'Stages/ball_screws.pdf')) else n
    return judge(
        'making.screw_ends',
        AREA,
        'Ball screws without a drawing, or with an end that cannot be fitted',
        missing_,
        'screws',
        0,
        'lower',
        'Stages/',
        'the nut of the bearing must pass over the end for the pulley',
    )


def plate_screws():
    """The plate under a guide rail is thinner than the drive with its rail. Every bracket screw of a drive made here must meet that plate, away from its edges."""
    plates = {}
    for r in rows('Stages/stageparts.csv'):
        if r['role'] == 'rail' and r['at']:
            lo = [float(v) for v in r['at'].split()]
            size = [float(v) for v in r['size'].split('x')]
            plates.setdefault((r['axis'], r['item']), []).append((lo, size))
    bad, n = [], 0
    for r in rows('Stages/fixings.csv'):
        k = 'xyz'.index(r['along'])
        for side in ('clear_part', 'thread_part'):
            name = r[side].split(' with ')[0]
            boxes = plates.get((r['axis'], name[8:])) if name.startswith('rail of ') else None
            if not boxes:
                continue
            n += 1
            edge = num(r['M']) / 2 + 0.95  # half the screw and a wall
            c = [num(r[q]) for q in 'xyz']
            if not any(
                all(lo[i] + edge - 0.06 <= c[i] <= lo[i] + size[i] - edge + 0.06 for i in range(3) if i != k)
                for lo, size in boxes
            ):
                bad.append(f"{r['axis']} {r['joint']}")
    return judge(
        'making.plate_screws',
        AREA,
        'Bracket screws that miss the plate under the guide rail or cut its edge',
        len(bad) if n else None,
        'screws',
        0,
        'lower',
        ', '.join(sorted(set(bad))[:4]),
        'Stages/fixings.csv against Stages/stageparts.csv, half the screw and 0.95 mm of wall from every edge',
        f'{n} screw ends in {len(plates)} drives',
    )


def idlers():
    """The idler of a belt loop fills its room. It needs a pin in a bracket, and no screw may stand where it turns. One bracket has its screws along the belt, so that shims can set the tension."""
    pins = [h for s in data('Stages/shapes.json').values() for h in s['holes'] if h[0] == 'pin']
    mine = {}
    for a in rows('Stages/adapters.csv'):
        if a['role'] == 'pulley block':
            mine.setdefault((a['axis'], a['item']), set()).add(a['no'])
    F = rows('Stages/fixings.csv')
    bad, n = [], 0
    for r in data('data/stages.json'):
        own = mine.get((r['axis'], r['item']), set())
        if own and not any('xyz'.index(f['along']) == r['_k'] and own & {f['clear_part'], f['thread_part']} for f in F):
            bad.append(f"{r['axis']} {r['item']}: no place for shims to set the tension")
        for s in r['_solids']:
            if s['role'] != 'pulley block':
                continue
            n += 1
            lo, hi = s['lo'], s['hi']
            k = min(range(3), key=lambda i: hi[i] - lo[i])
            mid = [(a + b) / 2 for a, b in zip(lo, hi)]
            on = [
                h
                for h in pins
                if h[4] == k
                and min(abs(h[1 + k] - lo[k]), abs(h[1 + k] - hi[k])) < 0.1
                and all(abs(h[1 + i] - mid[i]) < 0.1 for i in range(3) if i != k)
            ]
            if not on or on[0][7] < 7.5:
                bad.append(f"{r['axis']} {r['item']}: no pin")
            for f in F:
                j, p = 'xyz'.index(f['along']), [num(f[c]) for c in 'xyz']
                a, b = sorted(
                    p[j] + num(f['into']) * v for v in (-num(f['clear_mm']) - num(f['sunk_mm']), num(f['thread_mm']))
                )
                if f['machine'] == r['machine'] and all(
                    (a < hi[i] - 0.5 and b > lo[i] + 0.5) if i == j else lo[i] < p[i] < hi[i] for i in range(3)
                ):
                    bad.append(f"{r['axis']} {r['item']}: a screw in the pulley")
    return judge(
        'making.idlers',
        AREA,
        'Belt idlers without a pin, with a screw where they turn or without a way to set the tension',
        len(bad),
        'idlers',
        0,
        'lower',
        '; '.join(dict.fromkeys(bad))[:90],
        'Stages/shapes.json and Stages/fixings.csv against the idlers in data/stages.json',
        f'{n} idlers',
    )


def twist():
    """The moment on a drive goes through the screws of its own brackets. Friction under them, two pins or glue must carry it. Screws of other brackets on the same part do not help."""
    grip = {3: 1700, 4: 3000, 5: 4800, 6: 6800}  # N, 8.8 in aluminium
    role = {r['no']: r['role'] for r in rows('Stages/adapters.csv') if r['no']}
    held = {(r['axis'], r['item'], r['side']) for r in rows('Stages/glued.csv')}
    F = rows('Stages/fixings.csv')
    planned = {}  # screws of the study that hold a bracket: they are holes of the bracket, not lines of the table
    shapes = data('Stages/shapes.json')
    for a in rows('Stages/adapters.csv'):
        for h in shapes.get(a['no'], {}).get('holes', ()):
            if h[0] in ('head', 'sunk', 'thread'):
                p = dict(zip('xyz', h[1:4]), M=h[6], along='xyz'[int(h[4])])
                planned.setdefault((a['axis'], a['item'], a['role']), []).append(p)
    way = {}  # axis across, axis of the face, axis of travel: pitch, yaw and roll turn about them
    for r in data('data/stages.json'):
        for s in r['_solids']:
            if s['role'] == 'carriage' and s['faces']:
                face = s['faces'][0][0]
                way[r['axis'], r['item']] = 3 - face - r['_k'], face, r['_k']
    worst, bad, n = 99.0, [], 0
    for q in rows('Stages/moments.csv'):
        turn = [0.0] * 3
        for i, c in zip(way[q['axis'], q['item']], ('pitch_Nm', 'yaw_Nm', 'roll_Nm')):
            turn[i] = num(q[c]) * 1000
        mine = [r for r in F if (r['axis'], r['item']) == (q['axis'], q['item'])]
        for what in ('carriage', 'unit', 'rail'):
            me = f"{what} of {q['item']}"
            sides = {'body': [], 'machine': planned.get((q['axis'], q['item'], what), [])[:]}
            for r in mine:
                names = set(re.split(r' with |\+', r['clear_part'] + '+' + r['thread_part']))
                if me in names:
                    sides['body'].append(r)
                other = any(role.get(v, what) != what for v in names)  # a bracket of the motor hangs on this one
                if (me in names or any(role.get(v) == what for v in names)) and r['joint'] != 'body' and not other:
                    sides['machine'].append(r)
            for side, S in sides.items():
                near = {side, 'direct', 'piece'} if side == 'machine' else {side, 'direct'}
                if not S or any((q['axis'], q['item'], v) in held for v in near):
                    continue
                n += 1
                g = [grip.get(int(num(r['M'])), 700) for r in S]
                P = [[num(r[c]) for c in 'xyz'] for r in S]
                k = 'xyz'.index(max('xyz', key=[r['along'] for r in S].count))  # the screws pull along this axis
                c = [sum(w * p[i] for w, p in zip(g, P)) / sum(g) for i in range(3)]
                flat = [[v if i != k else 0 for i, v in enumerate(a - b for a, b in zip(p, c))] for p in P]
                carry = 0.15 * sum(w * math.hypot(*p) for w, p in zip(g, flat))  # friction against the twist
                use = turn[k] / max(carry, 1.0)
                for i in range(3):  # the pull of the screws against the tilt, 5 mm of metal beyond them
                    if i != k:
                        o = 3 - i - k
                        use += turn[i] / sum(w * (abs(p[o]) + 5) for w, p in zip(g, flat))
                v = 1 / max(use, 1e-3)
                worst = min(worst, v)
                if v < 1.4:
                    bad.append((v, f"{q['axis']} {me} ({side})"))
    return judge(
        'making.twist',
        AREA,
        'Drives whose own bracket screws cannot carry their moment',
        len(bad),
        'joints',
        0,
        'lower',
        '; '.join(b for _, b in sorted(bad))[:90],
        'Stages/moments.csv against the places in Stages/fixings.csv, friction 0.15 against twist, the pull of the screws against tilt, factor 1.4, without joints that have pins or glue',
        f'{n} joints, lowest factor {worst:.1f}',
    )


def open_joints():
    """The planner writes every joint for which it found no screws into a list, and goes on. Nobody may forget that list."""
    f = DESIGN / 'data/open_joints.txt'
    bad = [l for l in f.read_text(encoding='utf-8').splitlines() if l.strip() and l[0] != '#'] if f.exists() else []
    return judge(
        'making.open_joints',
        AREA,
        'Joints of brackets without a way to screw, clamp or glue them',
        len(bad),
        'joints',
        0,
        'lower',
        '; '.join(' '.join(l.split(' | ')[:3]) for l in bad)[:90],
        'data/open_joints.txt, written by src/fixings.py',
    )


def way_in():
    """A screw goes in head last. From the top of its head outwards there may be no metal of its own part for the length of the screw and a short key."""
    shape = {no: [(b[:3], b[3:]) for b in s['add']] for no, s in data('Stages/shapes.json').items()}
    own = {}
    for r in rows('Stages/stageparts.csv'):
        if r['at'] and r['role'] in ('rail', 'nut', 'fixed block', 'free block', 'pulley block'):
            lo = [num(v) for v in r['at'].split()]
            box = lo, [a + num(s) for a, s in zip(lo, r['size'].split('x'))]
            own.setdefault((r['axis'], f"{r['role']} of {r['item']}"), []).append(box)
    parts = {}
    for m, q in data('data/source.json').items():
        for p in q['parts']:
            lo = [c - s / 2 for c, s in zip(p['centre'], p['size'])]
            box = lo, [a + s for a, s in zip(lo, p['size'])]
            parts.setdefault((m, 'id ' + p['id']), []).append(box)
        block = {p['id']: {p['id']} for p in q['parts']}  # parts that are milled from one block
        one = [r['ids'].split() for r in rows(f'Machines/{m}/parts.csv') if r['make'] == 'MAKE']
        for r in rows(f'Machines/{m}/joints.csv'):
            if r['type'] == 'one piece':
                one.append([p['id'] for p in q['parts'] if p['name'] in (r['name_a'], r['name_b'])])
        for ids in one:
            ids = [i for i in ids if i in block]
            whole = set().union(*(block[i] for i in ids))
            block.update({i: whole for i in whole})
        for p in q['parts']:
            for i in sorted(block[p['id']]):
                parts.setdefault((m, p['name']), []).extend(parts[m, 'id ' + i])

    def shut(boxes, p, k, s, need):
        for lo, hi in boxes:
            if all(lo[i] < p[i] < hi[i] for i in range(3) if i != k):
                a, b = (lo[k] - p[k], hi[k] - p[k]) if s > 0 else (p[k] - hi[k], p[k] - lo[k])
                if b > 0.6 and a < need:
                    return True
        return False

    bad, n = [], 0
    for r in rows('Stages/fixings.csv'):
        k, d = 'xyz'.index(r['along']), num(r['into'])
        boxes = []
        for name in r['clear_part'].split(' with '):
            for no in name.split('+'):
                boxes += shape.get(no) or own.get((r['axis'], no)) or parts.get((r['machine'], no)) or []
        if not boxes:
            continue
        n += 1
        p = [num(r[c]) for c in 'xyz']
        p[k] -= d * (num(r['clear_mm']) + num(r['sunk_mm']))
        if shut(boxes, p, k, -d, num(r['length']) + 20):
            bad.append(f"{r['axis']} {r['clear_part']}")
    for f in sorted(glob.glob(str(DESIGN / 'Machines/*/screws.csv'))):
        m = pathlib.Path(f).parent.name
        ids = {r['no']: r['ids'].split() for r in rows(f'Machines/{m}/parts.csv')}
        for r in rows(f'Machines/{m}/screws.csv'):
            if r['style'] == 'vendor flange':  # a bought part brings its own holes
                continue
            n += 1
            boxes = [b for i in ids.get(r['head_item'], ()) for b in parts.get((m, 'id ' + i), ())]
            p = [num(r[c]) for c in 'xyz']
            if shut(boxes, p, 'xyz'.index(r['axis']), num(r['driver_side']), num(r['L']) + 20):
                bad.append(f"{m} {r['joint']}")
    return judge(
        'making.way_in',
        AREA,
        'Screws whose head lies under metal of its own part, so nobody can put them in',
        len(bad) if n else None,
        'screws',
        0,
        'lower',
        ', '.join(dict.fromkeys(bad))[:90],
        'Stages/fixings.csv and Machines/*/screws.csv against the boxes of each part, length of the screw and 20 mm for the key',
        f'{n} screws',
    )


def finish():
    r = [
        f"{p['name']}"
        for f in glob.glob(str(DESIGN / 'Machines/*/parts.csv'))
        for p in rows(f)
        if p['make'] == 'MAKE' and not p['finish'].strip()
    ]
    return judge(
        'making.finish_named',
        AREA,
        'Made parts without a surface finish',
        len(r),
        'parts',
        0,
        'lower',
        ', '.join(r[:3]),
        'parts.csv',
    )


def cut_list():
    """Every made part of a machine and of the frame must be on the list of pieces to order."""
    L = rows('Parts/cut_list.csv') if (DESIGN / 'Parts/cut_list.csv').exists() else []
    on = {w.strip().split('/')[0] for r in L for w in r['for'].split(';')}
    light = {r['no'] for r in rows('Frame/light.csv')}
    need = []
    for p in sorted(glob.glob(str(DESIGN / 'Machines/*/parts.csv'))):
        m = pathlib.Path(p).parent.name
        need += [
            f"{m} {r['no']}" for r in rows(f'Machines/{m}/parts.csv') if r['make'] == 'MAKE' and float(r['kg'] or 0)
        ]
    need += [
        f"Frame {r['no']}"
        for r in rows('Frame/parts.csv')
        if r['make'] == 'MAKE' and float(r['kg'] or 0) and r['no'] not in light
    ]
    gone = [n for n in need if n not in on]
    return judge(
        'making.cut_list',
        AREA,
        'Made parts that are not on the cut list',
        len(gone) if L else len(need),
        'parts',
        0,
        'lower',
        ', '.join(gone[:4]),
        'Parts/cut_list.csv',
        f'{len(L)} lines, {sum(int(r["pieces"]) for r in L)} pieces' if L else 'metal cannot be ordered by weight',
    )


def frame_lists():
    """The lists of the shared frame against its model: every line is a body, every screw meets a hole on both sides, every program belongs to a part that is still made."""
    source = {str(r[9]) for r in data('data/frame_source.json')} | {'B001'}
    light = {r['no']: r for r in rows('Frame/light.csv')}
    parts = {r['no']: r for r in rows('Frame/parts.csv')}
    bad = []
    for no, r in parts.items():
        if set(r['ids'].split()) - source:
            bad.append(f'Frame {no} is not in the model')
        if no in light and abs(num(r['kg']) - num(light[no]['kg'])) > 0.02:
            bad.append(f'Frame {no} is still listed as the solid part')
    bad += [f'Frame {i} has no line' for i in source - {i for r in parts.values() for i in r['ids'].split()} - {'B001'}]
    line = lambda r: tuple(round(num(r[c]), 1) for c in 'xyz' if c != r['axis'])
    holes = {}
    for h in rows('Frame/holes.csv'):
        holes.setdefault((h['part'], h['joint'], h['axis']), []).append(line(h))
    for q in rows('Frame/screws.csv'):
        for end in ('head_part', 'thread_part'):
            at = holes.get((q[end], q['joint'], q['axis']), [])
            if not any(abs(a - b) < 0.21 and abs(c - d) < 0.21 for (a, c), (b, d) in ((p, line(q)) for p in at)):
                bad.append(f"{q['joint']}: no hole for a screw in part {q[end]}")
    size, n = {}, 0
    for p in glob.glob(str(DESIGN / 'Machines/*/parts.csv')) + [str(DESIGN / 'Frame/parts.csv')]:
        m = pathlib.Path(p).parent.name
        size |= {
            (m, r['no']): r['size'] for r in rows(p) if r['make'] == 'MAKE' and not (m == 'Frame' and r['no'] in light)
        }
    jigs = {('Jigs', r['jig']) for r in rows('Programs/by_hand.csv')}
    for r in rows('Programs/index.csv'):
        n += 1
        key = (r['machine'], r['part'].split('-')[0])  # 001-2 is piece 2 of the welded part 001
        if (r['machine'], r['part']) in jigs:
            continue
        if key not in size or '-' not in r['part'] and size[key] != r['block']:
            bad.append(f"program {r['program']} belongs to no part of that size")
    return judge(
        'making.frame_lists',
        AREA,
        'Frame parts, screws and programs that do not fit the model',
        len(bad),
        'faults',
        0,
        'lower',
        '; '.join(bad[:3]),
        'data/frame_source.json against Frame/*.csv and Programs/index.csv',
        f'{len(parts)} parts, {len(light)} of them tubes and ribbed sheets, {n} programs',
    )


def travel():
    """Drilling programs against the travel of the mill. The numbers are measured in the programs by their reader."""
    index = rows('Programs/index.csv')
    question = 'Drilling programs that leave the travel of the mill or drill a bar that stands too high'
    basis = 'table travel 1000 x 500 mm of the mill in inputs/prices.csv; 400 mm of height is an assumption, to be measured on the mill'
    if 'travel_mm' not in index[0]:
        return missing(
            'making.travel', AREA, question, basis, 'Programs/index.csv is older than the check. Run src/programs.py'
        )
    bad = []
    for r in index:
        x, _, y = r['travel_mm'].partition('x')
        if (
            num(x) > 1000
            or num(y) > 500
            or num(r['height_mm']) > 400
            or 'NO REACH' in r['note']
            or 'too deep' in r['note']
        ):
            bad.append(f"{r['program']} {r['travel_mm']} mm, {r['height_mm']} mm high")
    hand = rows('Programs/by_hand.csv')
    return judge(
        'making.travel',
        AREA,
        question,
        len(bad),
        'programs',
        0,
        'lower',
        ', '.join(bad[:3]),
        basis,
        f"{len(index)} programs, {sum(r['set_up'] not in ('', '1 of 1') for r in index)} of them share a side with others. {len(hand)} holes are drilled by hand, {sum(r['how'] == 'jig' for r in hand)} of them with a jig",
    )


def double_threads():
    """A screw that turns in two threads at once locks before it clamps. Each thread of a bracket screw must lie in one body."""
    shape = {no: s['add'] for no, s in data('Stages/shapes.json').items()}
    home = {}
    for r in rows('Stages/adapters.csv'):
        if r['no'] in shape:
            home.setdefault(r['machine'], []).append(r['no'])
    bad, n = [], 0
    for r in rows('Stages/fixings.csv'):
        n += 1
        k = 'xyz'.index(r['along'])
        p = [num(r[c]) for c in 'xyz']
        a, b = sorted((p[k], p[k] + num(r['into']) * num(r['thread_mm'])))
        named = set() if ' with J' in r['thread_part'] else set(re.findall(r'J\d+', r['thread_part']))
        for no in home.get(r['machine'], ()):
            through = max(
                (
                    min(b, q[k + 3]) - max(a, q[k])
                    for q in shape[no]
                    if all(q[i] < p[i] < q[i + 3] for i in range(3) if i != k)
                ),
                default=0,
            )
            if no not in named and through > 0.5:
                bad.append(f"{r['axis']} {r['item']}: {no} and {r['thread_part'].partition(' with J')[0]}")
    return judge(
        'making.double_threads',
        AREA,
        'Bracket screws whose thread runs through two parts',
        len(bad),
        'screws',
        0,
        'lower',
        '; '.join(dict.fromkeys(bad)).split(';')[0],
        'Stages/fixings.csv against the bodies in Stages/shapes.json',
        f'{n} screws',
    )


def pieces_apart():
    """Two made pieces never fill the same space. Pieces of the same drive count as one for the search of collisions, so it does not see this."""
    where = {r['no']: r['machine'] for r in rows('Stages/adapters.csv')}
    by = {}
    for no, s in data('Stages/shapes.json').items():
        box = lambda b: ([min(b[i], b[i + 3]) for i in range(3)], [max(b[i], b[i + 3]) for i in range(3)])
        by.setdefault(where[no], []).append((no, [box(b) for b in s['add']], [box(b) for b in s['cut']]))
    bad, n = [], 0
    for m, L in by.items():
        for (a, A, x), (b, B, y) in itertools.combinations(L, 2):
            n += 1
            for (p, q), (r, s) in itertools.product(A, B):
                lo, hi = [max(u, v) for u, v in zip(p, r)], [min(u, v) for u, v in zip(q, s)]
                size = [v - u for u, v in zip(lo, hi)]
                if min(size) < 0.1 or math.prod(size) < 1.0:
                    continue
                if any(all(c[i] <= lo[i] + 0.1 and d[i] >= hi[i] - 0.1 for i in range(3)) for c, d in x + y):
                    continue  # one of them is cut out there
                bad.append(f'{m}: {a} and {b}')
                break
    return judge(
        'making.pieces_apart',
        AREA,
        'Pairs of brackets that fill the same space',
        len(bad),
        'pairs',
        0,
        'lower',
        '; '.join(bad)[:90],
        'Stages/shapes.json',
        f'{n} pairs compared, each on its own machine and in the place where it is screwed on',
    )


def held_parts():
    """A screw through a part and the spacer plate under it must have its head on the part. A head that is sunk into the plate holds the plate and nothing else."""
    shape = {no: s['add'] for no, s in data('Stages/shapes.json').items()}
    bad, n = [], 0
    for r in rows('Stages/fixings.csv'):
        no = r['thread_part'].partition(' with ')[2]
        if no not in shape:
            continue
        n += 1
        k = 'xyz'.index(r['along'])
        p = [num(r[c]) for c in 'xyz']
        plate = max(
            (q[k + 3] - q[k] for q in shape[no] if all(q[i] < p[i] < q[i + 3] for i in range(3) if i != k)), default=0
        )
        if num(r['clear_mm']) - plate < 2.5:
            bad.append(f"{r['axis']} {r['clear_part']}: {no} is {plate:.1f} mm, head at {num(r['clear_mm']):.1f} mm")
    return judge(
        'making.held_parts',
        AREA,
        'Screws whose head sits in the spacer plate and not on the part',
        len(bad),
        'screws',
        0,
        'lower',
        bad[0] if bad else '',
        'Stages/fixings.csv against the bodies in Stages/shapes.json, 2.5 mm of the part under each head',
        f'{n} screws go through a spacer plate',
    )


def run():
    return [
        grip(),
        bores(),
        *tapping(),
        faults(),
        drawn(),
        screw_ends(),
        finish(),
        cut_list(),
        lathe_steps(),
        inspection(),
        frame_lists(),
        travel(),
        double_threads(),
        held_parts(),
        plate_screws(),
        way_in(),
        open_joints(),
        idlers(),
        twist(),
        pieces_apart(),
    ]
