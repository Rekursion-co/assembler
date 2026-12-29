"""Plays the drilling programs of the cell and compares every hole with the program of the line. Writes data/drilled.csv.

python design/Mill/src/drillproof.py [--check | --test]. work.py writes the programs to drilling/. This reader shares no code with it.
For each axis it notes which ring of metal every tool takes at every depth, in the program of the line and in that of the cell.
The new one must not take more, and it may leave only what work.csv names as work by hand. Threads: size, pitch, hand and depth.
Tools: how deep they reach, speed, torque and push of drills, no fast move through metal. --check: does the list fit work.csv?
--test plants faults in the programs. The programs stay on this computer (F04), so without them only --check works.
"""

import collections
import concurrent.futures as cf
import csv
import io
import math
import pathlib
import re
import sys

HOME = pathlib.Path(__file__).resolve().parents[1]
DESIGN = HOME.parent
NEAR = 0.03  # mm on the radius that the new program may take more
LESS = 0.08  # mm on the radius that may stay: the next smaller drill is up to 0.15 mm thinner
COARSE = {2: 0.4, 2.5: 0.45, 3: 0.5, 4: 0.7, 5: 0.8, 6: 1.0, 8: 1.25, 10: 1.5}  # ISO 261


def rows(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


TOOLS = {r['id']: r for r in rows(HOME / 'inputs/cutters.csv')}
METALS = {r['metal']: r for r in rows(HOME / 'inputs/metals.csv')}
PROCESS = {r['name']: float(r['value']) for r in rows(HOME / 'inputs/process.csv')}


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
    old, _, _ = play(old_text)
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
            c = TOOLS.get(ident)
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
            if not PROCESS['spindle_rpm_min'] - 1 <= speed <= PROCESS['spindle_rpm_max'] + 1 or not 0 < feed <= PROCESS['feed_max'] * 60 + 1:  # fmt: skip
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
                if force * (dia**2 - core**2) / 8000 > 1.01 * PROCESS['use'] * PROCESS['spindle_Nm']:
                    bad.append(f'{ident}: {force * (dia**2 - core**2) / 8000:.2f} Nm')
                if force * (dia - core) / 2 * 0.88 * (1.0 if core else 1.4) > 1.01 * PROCESS['drill_N']:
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
    if abs(B.size[2] - high) > 0.06:
        bad.append(f'the blank is {B.size[2]:g} mm high, and work.csv has {high:g}')
    if B.deep.min() < n - 0.02 or B.deep.max() > n + 0.02:
        bad.append(f'the face is {B.deep.min():.2f} to {B.deep.max():.2f} mm lower and not {n:g}')
    up = lambda q: f'{q[1]}{float(q[2]) + n:.4f}'  # noqa: E731
    return parts[0] + re.sub(r'([ZR])(-?[\d.]+)', up, ''.join(parts[k:])), bad, B.seconds


def name_of(program):
    return program.split('/', 1)[1].replace('/', '_')


def wanted():
    return [r for r in rows(HOME / 'data/work.csv') if r['kind'] == 'holes' and float(r['seconds'])]


def one(r, change=None):
    old = (DESIGN / r['program']).read_text(encoding='ascii', errors='replace')
    new = (HOME / 'drilling' / name_of(r['program'])).read_text(encoding='ascii')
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
    'a fast move just over the blank': swap(r'^G0 Z10\.$(?=\nG80\nG0 X)', 'G0 Z0.5', 0),
    'a hole by hand that nobody named': swap(r'^\(BY HAND .*\n', ''),
    'a spindle that stands': swap(r'^S\d+ M3', 'S0 M3'),
    'a face that is not cut down': swap(r'^(\(FACE )(\d+)', lambda m: m[1] + str(int(m[2]) + 1)),
    'a drill that is too short': swap(r'DRILL (\S+) (D\S+)', 'DRILL 2.05 D2'),
}  # fmt: skip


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
        missed = []
        for name, change in PLANTED.items():
            tried = seen = 0
            for r in W[:: max(1, len(W) // 400)]:
                text = (HOME / 'drilling' / name_of(r['program'])).read_text(encoding='ascii')
                if tried == 12:
                    break
                if change(text) is None:
                    continue
                tried += 1
                seen += bool(one(r, change)['faults'])
            print(f'  {name}: noticed in {seen} of {tried} programs')
            if not tried or seen < 0.75 * tried:
                missed.append(name)
        print(f'planted faults noticed: {len(PLANTED) - len(missed)} of {len(PLANTED)}')
        return bool(missed)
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
