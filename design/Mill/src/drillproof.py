"""Plays the drilling programs of the cell and compares every hole with the program of the line. Writes data/drilled.csv.

python design/Mill/src/drillproof.py [LongMill] [--check | --test]. work.py writes the programs to drilling/. This reader shares no code with it.
For each axis it notes which ring of metal every tool takes at every depth, in the program of the line and in that of the cell.
The new one must not take more, and it may leave only what work.csv names as work by hand. Threads: size, pitch, hand and depth.
Tools: how deep they reach, speed, torque and push of drills, no fast move through metal. --check: does the list fit work.csv?
LongMill: the same for the long mill, with its angle heads. There the set-ups of a long part are one program. The tubes and panels of the light frame have no program of the line: it is made here
from Frame/light_holes.csv, which counts from the corner of each part and not from that of the line as work.py does.
--test plants faults in small programs that it makes itself, so it works everywhere. The real programs stay on this computer (F04), and where they are it plants the same faults in some of them too.
"""

import collections
import concurrent.futures as cf
import csv
import functools
import io
import math
import pathlib
import re
import sys

MILL = pathlib.Path(__file__).resolve().parents[1]
DESIGN = MILL.parent
HOME = DESIGN / ('LongMill' if 'LongMill' in sys.argv else 'Mill')
NEAR = 0.03  # mm on the radius that the new program may take more
LESS = 0.08  # mm on the radius that may stay: the next smaller drill is up to 0.15 mm thinner
COARSE = {2: 0.4, 2.5: 0.45, 3: 0.5, 4: 0.7, 5: 0.8, 6: 1.0, 7: 1.0, 8: 1.25, 10: 1.5}  # ISO 261


def rows(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


TOOLS = {r['id']: r for h in dict.fromkeys((MILL, HOME)) for r in rows(h / 'inputs/cutters.csv')}
METALS = {r['metal']: r for r in rows(MILL / 'inputs/metals.csv')}
PROCESS = {r['name']: float(r['value']) for h in dict.fromkeys((MILL, HOME)) for r in rows(h / 'inputs/process.csv')}
HEADS = (
    {r['id']: r for r in rows(HOME / 'inputs/heads.csv')} if HOME != MILL else {}
)  # drills that lie: for the ends of bars


def played(texts):
    """The set-ups of one side together, all counted from the lower left corner of the block as each head says it."""
    axes, bad, seconds = {}, [], 0.0
    for text in texts:
        A, b, s = play(text)
        if m := re.search(r'HOLE AT X([\d.-]+) Y([\d.-]+) FROM THE LOWER LEFT(.*)', text):
            way = -1 if '180' in m[3] else 1
            A = {(round(float(m[1]) + way * x, 3), round(float(m[2]) + way * y, 3)): v for (x, y), v in A.items()}
        for k, v in A.items():
            axes.setdefault(next((q for q in axes if math.dist(k, q) < 0.02), k), []).extend(v)
        bad, seconds = bad + b, seconds + s
    return axes, bad, seconds


def play(text):
    """Steps of a program by axis: {(x, y): [(kind, size, id, rapid plane, depth, radius of the orbit, rise for a turn, speed, feed, time)]} and its faults."""
    size, bad, out, s = {}, [], collections.defaultdict(list), 0.0
    at, plane, kind, dia, ident, speed, feed, seconds = [-20.0, -20.0, 50.0], 10.0, '', 0.0, '', 0.0, 0.0, 0.0
    for line in text.splitlines():
        if m := re.match(r'\(T(\d+) ([A-Z ]+?) ([\d.]+) ?([\w.]*)', line):
            size[int(m[1])] = m[2].lower(), float(m[3]), m[4]
        line = re.sub(r'\(.*?\)', '', line)
        word = re.findall(r'([A-Z])(-?[\d.]+)', line)
        w, g = {a: float(b) for a, b in word if a != 'G'}, {int(float(b)) for a, b in word if a == 'G'}
        if 91 in g:
            break
        if w.get('M') == 6:
            kind, dia, ident = size[int(w['T'])]
            plane, at[2] = 10.0, 50.0
            continue
        speed, feed = w.get('S', speed), w.get('F', feed)
        to = [w.get(a, v) for a, v in zip('XYZ', at)]
        if g & {81, 82, 83, 85}:
            if 'Z' not in w or 'R' not in w:
                bad.append('a cycle without a depth')
                continue
            deep = w['R'] - w['Z']
            out[to[0], to[1]].append((kind, dia, ident, w['R'], -w['Z'], 0.0, 0.0, speed, feed, None))
            seconds += deep / feed * 60 * (2 if 85 in g else 1) + (math.dist(at[:2], to[:2]) + 2 * (at[2] - w['R'])) / PROCESS['fast']  # fmt: skip
            at = [to[0], to[1], at[2]]
        elif 84 in g:
            out[to[0], to[1]].append(('tap', dia, ident, w['R'], -w['Z'], 0.0, 0.0, speed, feed, None))
            at = [to[0], to[1], at[2]]
        elif g & {2, 3}:
            r = math.hypot(w.get('I', 0.0), w.get('J', 0.0))
            mid = round(at[0] + w.get('I', 0.0), 3), round(at[1] + w.get('J', 0.0), 3)
            if math.dist(to[:2], at[:2]) > 0.002:
                bad.append('an arc that is no full turn')
            if 2 in g:
                bad.append('a turn with the clock')  # up milling and left-hand threads
            out[mid].append(
                (kind, dia, ident, plane, -to[2], r, (to[2] - at[2]) * (1 if 3 in g else -1), speed, feed, -at[2])
            )
            seconds += math.hypot(2 * math.pi * r, to[2] - at[2]) / feed * 60
            at = to
        elif {'X', 'Y', 'Z'} & set(w):
            fast, side = 0 in g or 43 in g, math.dist(to[:2], at[:2])
            if fast and side > 0.001 and min(at[2], to[2]) < 1.9:
                # between two rings of one hole the cutter stands over its middle again
                bad.append(f'fast across at Z {min(at[2], to[2]):.1f}')
            if fast and to[2] < at[2]:
                plane = to[2]
            seconds += math.dist(at, to) / (PROCESS['fast'] if fast else max(feed, 1) / 60)
            at = to
    axes = {}
    for (x, y), steps in out.items():  # the line writes some axes a thousandth of a mm apart
        axes.setdefault(next((k for k in axes if math.dist(k, (x, y)) < 0.02), (x, y)), []).extend(steps)
    return axes, bad, seconds


def ring(step, z, wide):
    """What a tool takes at this depth: (inside, outside) as radii, or nothing. wide: count the point of a drill as well."""
    kind, dia, _, _, deep, orbit, *_ = step
    if z > deep:
        return None
    if kind in ('spot', 'chamfer', 'countersink'):
        return 0.0, min(deep - z, 45.0)
    if kind == 'drill':
        full = deep - 0.3 * dia
        return (0.0, dia / 2) if z <= full else (0.0, (deep - z) / 0.3 / 2) if wide else None
    if kind in ('thread', 'tap'):
        return None
    if orbit:
        return max(0.0, orbit - dia / 2), orbit + dia / 2
    return 0.0, dia / 2


def union(parts):
    out = []
    for a, b in sorted(p for p in parts if p):
        if out and a <= out[-1][1] + 0.005:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def beyond(A, B):
    """Widest ring of A that B does not have, mm."""
    most = 0.0
    for a, b in A:
        for c, d in [*B, (1e9, 1e9)]:
            if c > a:
                most = max(most, min(b, c) - a)
            a = max(a, d)
            if a >= b:
                break
    return most


def compare(old_text, new_text, metal, high, hand):
    """Numbers and faults of one program."""
    old, _, _ = played([old_text] if isinstance(old_text, str) else old_text)
    new, bad, seconds = play(new_text)
    new = {next((k for k in old if math.dist(k, q) < 0.02), q): v for q, v in new.items()}
    over = left = 0.0
    open_ = set()  # axes where something stays
    for (x, y), was in old.items():
        now = new.get((x, y), [])
        cuts = sorted({0.0, high, *(v for s in was + now for v in (s[4], s[4] - 0.3 * s[1])), *(float(k) for k in range(0, int(high), 5))})  # fmt: skip
        for a, b in zip(cuts, cuts[1:]):
            if b - a < 0.11 or a < 0 or b > high:
                continue
            for z in (a + 0.055, (a + b) / 2, b - 0.055):
                may = union(ring(s, z, True) for s in was)
                must = union(ring(s, z, False) for s in was if s[0] != 'spot')  # a spot is only a start for the drill
                got = union(ring(s, z, True) for s in now)
                over = max(over, beyond(got, may))
                rest = beyond(must, got)
                points = any(s[0] == 'countersink' and z <= s[4] for s in was)
                if rest > (LESS if not points else 0.12):
                    left = max(left, rest)
                    open_.add((x, y))
        for s in [s for s in was if s[0] == 'tap']:
            mine = [q for q in now if q[0] == 'thread']
            pitch = COARSE[s[1]]
            want = min(s[4], high)
            if not mine:
                open_.add((x, y))
                continue
            r, low = mine[0][5], max(max(q[4], q[9]) for q in mine)
            if abs(2 * r + mine[0][1] - s[1]) > 0.011:
                bad.append(f'thread M{s[1]:g} becomes {2 * r + mine[0][1]:.2f} mm wide')
            if any(abs(q[6] - pitch) > 0.002 for q in mine):
                bad.append(f'thread M{s[1]:g}: {mine[0][6]:.2f} mm for a turn')
            if low < want - 2.5 * pitch or low > s[4] + 0.02:
                bad.append(f'thread M{s[1]:g} goes to {low:.1f} and not to {want:.1f} mm')
            top = min(min(q[4], q[9]) for q in mine)
            if top > max(0.0, 5.0 - s[3]):
                bad.append(f'thread M{s[1]:g} begins {top:.1f} mm deep')
    for (x, y), now in new.items():
        was = old.get((x, y))
        if not was:
            bad.append(f'hole at {x:g}, {y:g} that nobody asked for')
            continue
        done, deepest = [], max(s[4] for s in was)
        first = max(0.0, max(2.0 - s[3] for s in was))  # upper end of the lowest step of the line
        for s in now:
            kind, dia, ident, plane, deep, orbit, _, speed, feed, _ = s
            c, lying = HEADS.get(ident) or TOOLS.get(ident), ident in HEADS
            if not c or c['kind'] != kind or kind not in ('ream', 'bore') and abs(float(c['dia']) - dia) > 0.001:
                bad.append(f'tool {ident} {kind} {dia:g} is not in the list')
                continue
            if kind == 'chamfer':
                if deep + plane - 2 > float(c['reach']) + 0.01 and plane > -0.01:
                    bad.append(f'{ident} sinks {deep:.1f} mm deep')
                up = 2.0 - plane
                q = union(ring(q, up - 0.05, False) for q in done)
                if up > 0.3 and (not q or q[0][1] < dia / 2):
                    bad.append(f'{ident} is wider than the pocket above')
            elif deep > float(c['reach']) + 0.21:
                bad.append(f'{ident} reaches {c["reach"]} and not {deep:.1f} mm')
            if deep > deepest + 0.22 and deep > high + 0.55:
                bad.append(f'{ident} goes {deep:.1f} mm deep, the line {deepest:.1f}')
            if not PROCESS['spindle_rpm_min'] - 1 <= speed <= PROCESS['head_rpm' if lying else 'spindle_rpm_max'] + 1 or not 0 < feed <= PROCESS['feed_max'] * 60 + 1:  # fmt: skip
                bad.append(f'{ident} with S{speed:.0f} F{feed:.0f}')
            if kind in ('thread', 'ream', 'bore'):  # these need a hole that is wide enough before
                need = (orbit + dia / 2 if kind != 'thread' else dia) - (0.8 if kind == 'bore' else 1.0 if kind == 'ream' else 0)  # fmt: skip
                need = need / (1 if kind == 'thread' else 0.5)
                have = 2 * max((b for a, b in union(ring(q, min(deep, high) - 0.4 * dia - 0.05 if kind != 'thread' else min(deep, high) - 0.06, False) for q in done) if a < 0.01), default=0.0)  # fmt: skip
                if have < need - 0.16:
                    bad.append(f'{ident} needs a hole of {need:.1f} and finds {have:.1f} mm')
            if -plane > first + 0.01 and kind != 'thread':
                q = union(ring(q, -plane - 0.05, False) for q in done)
                if not q or q[0][0] > 0 or q[0][1] < orbit + dia / 2 - 0.01:
                    bad.append(f'{ident} moves fast to Z {plane:.1f} into metal')
            if kind == 'drill':  # torque and push, from the thickness of the chip
                m = {k: float(v) for k, v in METALS[metal].items() if k not in ('metal', 'what')}
                turn = feed / max(speed, 1.0)
                core = 2 * max((b for a, b in union(ring(q, max(0.1, min(deep, high) - 0.3 * dia - 0.1), False) for q in done) if a < 0.01), default=0.0)  # fmt: skip
                core, dia = min(core, dia), min(
                    dia, (deep + plane - 2.0) / 0.3
                )  # a shallow hole takes only a piece of the point
                force = m['kc'] * m['rake'] * (turn / 2) ** -m['mc'] * turn
                if force * (dia**2 - core**2) / 8000 > 1.01 * (PROCESS['head_Nm'] if lying else PROCESS['use'] * PROCESS['spindle_Nm']):  # fmt: skip
                    bad.append(f'{ident}: {force * (dia**2 - core**2) / 8000:.2f} Nm')
                if (
                    force * (dia - core) / 2 * 0.88 * (1.0 if core else 1.4)
                    > 1.01 * PROCESS['head_N' if lying else 'drill_N']
                ):
                    bad.append(f'{ident}: push {force * (dia - core) / 2 * 0.88:.0f} N')
            done.append(s)
    if over > NEAR:
        bad.append(f'takes {over:.2f} mm too much')
    named = [tuple(map(float, q)) for q in re.findall(r'\(BY HAND X(-?[\d.]+) Y(-?[\d.]+) ', new_text)]
    if len(named) != hand:
        bad.append(f'{len(named)} holes are named as work by hand, work.csv says {hand}')
    if lost := [q for q in open_ if not any(math.dist(q, k) < 0.02 for k in named)]:
        bad.append(f'{len(lost)} holes are not finished, the first at {lost[0][0]:g}, {lost[0][1]:g}')
    return dict(over_mm=round(over, 3), left_mm=round(left, 3), open=len(open_), played_s=round(seconds), faults='; '.join(dict.fromkeys(bad))[:200])  # fmt: skip


def faced(text, metal, high):
    """A program that takes metal off the whole face first: (the holes, counted from the new face, faults, seconds of the first part). high: of the raw blank."""
    m = re.search(r'FACE ([\d.]+)', text)
    if not m:
        return text, [], 0.0
    import outlineproof

    n, parts = float(m[1]), re.split(r'^(?=\(T\d+ )', text, flags=re.M)
    k = next((i for i, q in enumerate(parts[1:], 1) if re.search(r'^G98|^G3 ', q, re.M)), len(parts))
    B = outlineproof.Block(''.join(parts[:k]), 0.25, metal)
    bad = list(B.faults)
    turns = [float(v) for v in re.findall(r'^S(\d+)', ''.join(parts[:k]), re.M)]
    if not turns or not PROCESS['spindle_rpm_min'] - 1 <= min(turns) <= max(turns) <= PROCESS['spindle_rpm_max'] + 1:
        bad.append(f'the face is cut with the speeds {turns}')
    if abs(B.size[2] - high) > 0.06:
        bad.append(f'the blank is {B.size[2]:g} mm high, and work.csv has {high:g}')
    if B.deep.min() < n - 0.02 or B.deep.max() > n + 0.02:
        bad.append(f'the face is {B.deep.min():.2f} to {B.deep.max():.2f} mm lower and not {n:g}')
    up = lambda q: f'{q[1]}{float(q[2]) + n:.4f}'  # noqa: E731
    return parts[0] + re.sub(r'([ZR])(-?[\d.]+)', up, ''.join(parts[k:])), bad, B.seconds


def name_of(program):
    return program.split('/', 1)[1].replace('/', '_').replace('.holes', '.nc')


def wanted():
    return [r for r in rows(HOME / 'data/work.csv') if r['kind'] == 'holes' and float(r['seconds'])]


def of_line(program):
    """The programs of the line for this side: one for each set-up, but in the mill cell a part needs only one."""
    if program.endswith('.holes'):
        return [light()[program]]
    first = DESIGN / program
    more = sorted(first.parent.glob(f'{first.stem}_[2-9].nc')) if HOME != MILL else []
    return [p.read_text(encoding='ascii', errors='replace') for p in (first, *more)]


@functools.cache
def light():
    """{side of a tube or panel of the light frame: its holes, written as the line writes a program}. A hole in a wall is drilled from outside, and one in a plate beside the tube before that is welded on."""
    sys.path.append(str(DESIGN / 'src'))
    import programs

    size = {r['no']: [float(v) for v in r['size'].split('x')] for r in rows(DESIGN / 'Frame/parts.csv')}
    deep = {(h['item'], h['joint'], float(h['dia'])): h for h in rows(DESIGN / 'Frame/holes.csv')}
    out = collections.defaultdict(list)
    for h in rows(DESIGN / 'Frame/light_holes.csv'):
        k, at, L = 'xyz'.index(h['face'][1]), [float(h[a]) for a in 'xyz'], size[h['no']]
        if any(at[i] <= 0 or at[i] >= L[i] for i in range(3) if i != k):
            continue
        d, more = float(h['drill_mm']), deep[h['no'], h['joint'], float(h['drill_mm'])]
        up = at[k] > L[k] / 2  # in the upper wall, whichever side the list names
        x, y = programs.flat_xy(at, (h['face'][1], -1 if up else 1), [0.0] * 3, L)
        low = float(more['depth']) + (0.0 if ' x ' in h['how'].partition(',')[0] else 0.3 * d + 0.2)
        L = [('SPOT', 10.0, 'G82', 1.0), ('DRILL', d, 'G81', low)]
        if m := re.match(r'thread M([\d.]+)', h['how']):
            L.append(('TAP', float(m[1]), 'G84', float(more['thread'] or more['depth'])))
        if m := re.search(r'counterbore ([\d.]+) x ([\d.]+)', h['how']):
            L.append(('MILL', 4.0, float(m[1]) / 2 - 2.0, float(m[2])))
        out[f"Programs/Frame/{h['no']}_{h['face'][1]}{'n' if up else 'p'}.holes"].append((x, y, L))
    text = {}
    for n, holes in out.items():
        tools, t = collections.defaultdict(list), []
        for x, y, L in holes:
            for kind, d, cycle, low in L:
                tools[kind, d].append(f'{cycle} X{x:g} Y{y:g} Z-{low:g} R2. F119' if isinstance(cycle, str) else f'G0 X{x:g} Y{y:g}\nG0 Z2.\nG1 X{x + cycle:g} F398\nG1 Z-{low:g} F199\nG3 X{x + cycle:g} Y{y:g} I-{cycle:g} J0. F398\nG1 X{x:g}\nG0 Z10.')  # fmt: skip
        for i, ((kind, d), L) in enumerate(tools.items(), 1):
            t += [f'(T{i} {kind} {d:g})', f'T{i} M6', 'S2400 M3', 'G43 H1 Z10.', *L, 'G80', 'G0 Z50. M5']
        text[n] = '\n'.join(t)
    return text


def one(r, change=None, texts=None):
    """texts: the program of the line and that of the cell, if they are not in a file."""
    old, new = texts or (
        of_line(r['program']),
        (HOME / 'drilling' / name_of(r['program'])).read_text(encoding='ascii'),
    )
    hand = int(r['hand'].split(' ')[0]) if r['hand'][:1].isdigit() else 0
    new, bad, first = faced(change(new) if change else new, r['metal'], float(r['z']))
    got = compare(old, new, r['metal'], float(r['z']) - float(r['face']), hand)
    got |= dict(faults='; '.join(q for q in (*bad, got['faults']) if q)[:200], played_s=round(got['played_s'] + first))
    return dict(program=r['program'], holes=r['holes'], by_hand=hand, plan_s=r['seconds']) | got


KEYS = 'program holes by_hand open over_mm left_mm played_s plan_s faults'.split()


def table(R):
    f = io.StringIO()
    w = csv.DictWriter(f, KEYS, lineterminator='\n')
    w.writeheader()
    w.writerows(R)
    return f.getvalue()


def swap(pattern, by, count=1):
    def change(text):
        new = re.sub(pattern, by, text, count=count, flags=re.M)
        return None if new == text else new

    return change


PLANTED = {
    'a hole is missing': swap(r'^G98 G8[13] .*\n', ''),
    'a hole 1 mm too deep': swap(r'^(G98 G8[13] .* Z-)(\d+)', lambda m: m[1] + str(int(m[2]) + 1)),
    'a hole 1 mm too shallow': swap(r'^(G98 G8[13] .* Z-)(\d+)', lambda m: m[1] + str(int(m[2]) - 1)),
    'a hole in the wrong place': swap(r'^(G98 G8[13] X)([\d.]+)', lambda m: m[1] + f'{float(m[2]) + 0.1:.3f}'),
    'the wrong drill': swap(r'DRILL 3.3 D3.3', 'DRILL 4.2 D4.2'),
    'a feed ten times too fast': swap(r'^(G98 G8[13] .* F)(\d+)$', r'\g<1>\g<2>0'),
    'a left-hand thread': swap(r'^G3( .*J0\. Z-?[\d.]+ F\d+)$', r'G2\1', 0),
    'a thread with the wrong pitch': swap(r'THREAD (\S+) T(\d)', lambda m: {'3': 'THREAD 3.1 T4', '4': 'THREAD 2.4 T3'}.get(m[2], 'THREAD 1.9 T2')),
    'no drill before the thread': swap(r'^\(T\d+ DRILL[\s\S]*?M5\n(?=\(T\d+ THREAD)', ''),
    'a counterbore without its last ring': swap(r'^(G3 X[\d.]+ Y[\d.]+ I-)([\d.]+)( J0\. F)', lambda m: m[1] + f'{float(m[2]) + 0.2:.3f}' + m[3]),
    'a fast move just over the blank': swap(r'^G0 Z10\.$(?=\nG80\nG0 X)', 'G0 Z-1.5', 0),
    'a hole by hand that nobody named': swap(r'^\(BY HAND .*\n', ''),
    'a spindle that stands': swap(r'^S\d+ M3', 'S0 M3'),
    'a face that is not cut down': swap(r'^(\(FACE )(\d+)', lambda m: m[1] + str(int(m[2]) + 1)),
    'a drill that is too short': swap(r'DRILL (\S+) (D\S+)', 'DRILL 2.05 D2'),
}  # fmt: skip


def small():
    """Made-up plates with holes, as the line writes them and as work.py makes a program of them: [(row of work.csv, (text of the line, text of the cell))]."""
    import work

    spots = [(12, 10), (30, 10), (48, 10), (12, 30), (30, 30), (48, 30)]

    def line(metal, high, *tools):
        t = [f'%\n(TEST)\n(SIDE z-, BLOCK 60 X 40 X {high})\nG21 G17 G40 G49 G80 G90 G94']
        for n, (kind, dia, at, *z) in enumerate(tools, 1):
            t.append(f'(T{n} {kind} {dia})\nT{n} M6\nS2400 M3\nG0 G54 X{at[0][0]} Y{at[0][1]}\nG43 H{n} Z10. M8')
            for x, y in at:
                if kind == 'MILL':  # one ring for each depth, and then one flat
                    r = z[1]
                    t.append(f'G0 X{x} Y{y}\nG0 Z2\nG1 X{x + r} F398\nG1 Z0 F200')
                    t += [f'G3 X{x + r} Y{y} I-{r} J0 Z-{z[0] * k / 3:.3f} F199' for k in (1, 2, 3)]
                    t.append(f'G3 X{x + r} Y{y} I-{r} J0 F398\nG1 X{x}\nG0 Z10.')
                else:
                    t.append(
                        f"G98 {dict(SPOT='G82', DRILL='G81', TAP='G84')[kind]} X{x} Y{y} Z-{z[0]} R2{' P200' if kind == 'SPOT' else ''} F119"
                    )
            t.append('G80\nM9\nG0 Z50. M5')
        return metal, high, '\n'.join([*t, 'G91 G28 Z0\nG90\nM30\n%\n'])

    a, b = spots[:4], spots[4:]
    kinds = [
        line('soft', 12, ('SPOT', 6, a, 1.75), ('DRILL', 3.3, a, 13.0), ('DRILL', 4.5, b, 13.4), ('MILL', 6, b, 4.3, 1), ('TAP', 4, a, 9.0)),
        line('soft', 16, ('SPOT', 6, a, 1.35), ('DRILL', 2.5, a, 9.0), ('DRILL', 5.5, b, 17.7), ('MILL', 6, b, 5.4, 2), ('TAP', 3, a, 5.5)),
        line('steel', 14, ('SPOT', 6, a, 2.2), ('DRILL', 4.2, a, 15.3), ('DRILL', 3.3, b, 15.0), ('TAP', 5, a, 10.0)),
        line('soft', 16, ('SPOT', 6, a, 1.35), ('DRILL', 2.5, a, 13.5), ('TAP', 3, a, 12.0)),  # threads that only a hand can cut so deep
    ]  # fmt: skip
    out = []
    for i, (metal, high, old) in enumerate(kinds):
        for face in (0.0, 2.0):
            block, tools = work.read(old)
            steps, count, hand = work.drilling(tools, metal, block)
            raw = *block[:2], block[2] + face
            first = work.cuts(work.facing(raw, face, metal), metal) if face else ()
            new = work.drill_program(steps, hand, raw, 'test', first, face)
            row = dict(program=f'test {i + 1}', metal=metal, z=raw[2], face=face, holes=count, seconds=0, hand=f'{len(hand)} of {count}' if hand else '')  # fmt: skip
            out.append((row, (old, new)))
    return out


def main():
    path = HOME / 'data/drilled.csv'
    W = wanted()
    if '--check' in sys.argv:
        have = {r['program']: r for r in rows(path)} if path.exists() else {}
        bad = [
            r['program']
            for r in W
            if (q := have.get(r['program'])) is None or (q['holes'], q['plan_s']) != (r['holes'], r['seconds'])
        ]
        bad += sorted(set(have) - {r['program'] for r in W}) + [k for k, r in have.items() if r['faults']]
        print(f'drillproof: {len(have)} programs on the list, {len(bad)} old or with a fault', *bad[:5], sep='\n  ')
        return bool(bad)
    if '--test' in sys.argv:
        own, missed = small(), []
        real = [r for r in W[:: max(1, len(W) // 400)] if (HOME / 'drilling' / name_of(r['program'])).exists() and (r['program'].endswith('.holes') or (DESIGN / r['program']).exists())]  # fmt: skip
        good = [f"{r['program']}: {q['faults']}" for r, T in own if (q := one(r, None, T))['faults']]
        print(f'  {len(own)} small programs without a planted fault, {len(good)} with a fault', *good, sep='\n  ')
        for name, change in PLANTED.items():
            # a hole that is named as work by hand may be drilled in any way or not at all: nobody notices, and the hand finishes it
            L = [bool(one(r, change, T)['faults']) for r, T in own if change(T[1]) and (not r['hand'] or 'by hand' in name)]  # fmt: skip
            some = [r for r in real if change((HOME / 'drilling' / name_of(r['program'])).read_text(encoding='ascii'))][:12]  # fmt: skip
            R = [bool(one(r, change)['faults']) for r in some]
            print(f'  {name}: noticed in {sum(L)} of {len(L)} small programs and in {sum(R)} of {len(R)} of the line')
            if not L or not all(L) or sum(R) < 0.75 * len(R):
                missed.append(name)
        print(f'planted faults noticed: {len(PLANTED) - len(missed)} of {len(PLANTED)}')
        return bool(missed or good)
    with cf.ProcessPoolExecutor(4) as ex:
        R = list(ex.map(one, W, chunksize=40))
    path.write_text(table(R), encoding='utf-8', newline='')
    bad = [r for r in R if r['faults']]
    print(f'{len(R)} drilling programs, {sum(int(r["holes"]) for r in R)} holes, {sum(r["by_hand"] for r in R)} by hand | with faults {len(bad)} | played {sum(r["played_s"] for r in R) / 3600:.1f} h, planned {sum(float(r["plan_s"]) for r in R) / 3600:.1f} h')  # fmt: skip
    for r in bad[:12]:
        print('  ', r['program'], r['faults'])
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
