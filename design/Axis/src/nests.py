"""Nests and moves for every kind of axis, out of the model of the axis. Nobody draws a nest by hand.

python design/Axis/src/nests.py             writes data/kinds.csv, data/nests.csv, data/by_hand.csv, data/axis_trays.csv and build/nests.pdf
python design/Axis/src/nests.py --check     says which of these files is old
python design/Axis/src/nests.py --test      planted faults, and ten axes that nobody chose before
python design/Axis/src/nests.py --full 12   plays the trays of kind 12 with the whole cell (cellclash.py), slow
python design/Axis/src/nests.py --stl 12 folder    the nests of kind 12 for the printer

The sizes come from Stages/servo_stages.csv, stageparts.csv, adapters.csv, shapes.json and fixings.csv. A tray is built from stations: a rail on
its bar, a rack, a drive with a ball screw, a gear motor, a bought unit. Each station lays its parts down and names its steps. Every step is
played with the tools against all parts on the tray. A step that hits something or leaves the way of an axis goes to a person, with the reason.
The program tries several places for the stations and keeps the one that leaves the least to people.
"""

import concurrent.futures as cf
import copy
import csv
import itertools
import json
import math
import os
import pathlib
import random
import re
import struct
import sys
from collections import Counter, defaultdict

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parents[1]
DESIGN = HERE.parent
sys.path[:0] = [str(HERE / 'src'), str(DESIGN / 'src')]

from program import (
    FREE,
    Program,
    box,
    plate,
    rod,
)  # noqa: E402, I001  first, because cell.py puts the folder of the motor cell before its own
from cell import BIT, GRID, OPEN, PALLET, SHAFT, TIP, XL, XT  # noqa: E402
import cellclash as cc  # noqa: E402
import numpy as np  # noqa: E402

csv.field_size_limit(10**7)
WORKERS = int(os.environ.get('NEST_WORKERS', '4'))
P, Z = PALLET, SHAFT
WIDE, NEAR, FAR = 146.0, 82.0, 752.0  # the tray between its edges and the lugs of its bar
PRINT, LIP, PLAY, FOOT, THIN = (
    245.0,
    2.0,
    0.15,
    5.0,
    3.0,
)  # longest print, wall beside a part, its play, foot plate, thinnest one, mm
PITCH, FIRST_X, FIRST_Y = GRID  # holes in the tray: 6 mm H7 and M4 take turns
FILL, PETG = 0.45, 1.27e-3  # share of plastic in a print with three walls and a quarter filled (assumption), g/mm3
KG_MOST = 15.0
STANDS = (
    'screw plate',
    'rack screw plate',
    'screw comb',
    'stand of the lock nut',
)  # printed too, they need a hold in the tray
BLOCK = {  # rail: width, height; block: width, length, height over the bar; pitch of the holes, screw. Catalogue of the maker
    'MGN5C': (5, 3.6, 12, 16, 6, 15, 2),
    'MGN9C': (9, 6.5, 20, 28.9, 10, 20, 3),
    'MGN9H': (9, 6.5, 20, 39.9, 10, 20, 3),
    'MGN12C': (12, 8, 27, 34.7, 13, 25, 3),
    'MGN12H': (12, 8, 27, 45.4, 13, 25, 3),
    'MGN15C': (15, 10, 32, 42.1, 16, 40, 3),
    'MGN15H': (15, 10, 32, 58.8, 16, 40, 3),
}
UNIT = {
    'KK60': (23, 33, 60),
    'KK40': (13, 20, 40),
    'MISUMI LX26': (13.5, 26, 50),
}  # shaft over the base, height without carriage, width
OWN = {'8': dict(D=17.0, pair=12.0, j=6, af=10), '10': dict(D=22.0, pair=14.0, j=8, af=13)}  # as in src/motorend.py
MOTOR = {'100W': (40.0, 16.3, 4, 0.7), '400W': (60.0, 24.75, 5, 1.6)}  # flange, half the square of its holes, screw, kg


class Hand(Exception):
    """A person has to do this step, and why."""


def rows(name):
    with open(DESIGN / name, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


num = lambda s: float(s or 0)  # noqa: E731


# --- the model of an axis


class Models:
    def __init__(s):
        s.stage = {(r['axis'], r['item']): r for r in rows('Stages/servo_stages.csv')}
        s.shape = json.loads((DESIGN / 'Stages/shapes.json').read_text())
        s.parts, s.bracket, s.screws = defaultdict(list), {}, defaultdict(list)
        for r in rows('Stages/stageparts.csv'):
            s.parts[r['axis'], r['item']].append(r)
        for r in rows('Stages/adapters.csv'):
            if r['role'] == 'carriage' and r['no'] and r['no'] in s.shape:
                s.bracket.setdefault((r['axis'], r['item']), r['no'])
        for r in rows('Stages/fixings.csv'):
            if r['thread_part'].startswith('carriage of'):
                s.screws[r['clear_part']].append(r)
        s.whole = [(r['axis'], r['item']) for r in rows('Axis/data/line_axes.csv') if r['whole'] == 'yes']

    def kind(s, key):
        r = s.stage[key]
        return r['unit'], r['maker'], r['lead'], round(num(r['rail_mm'])), r['motor'], r['arrangement'][:14]

    def axis(s, key):
        """Everything the stations need, in the frame of the tray: along the axis is y, from the screw to its motor is x."""
        r = s.stage[key]
        pieces = defaultdict(list)
        for q in r['pieces'].split(' | '):
            m = re.match(r'(\w+): (\w[\w ]*): ([\d.x]+) @ ([-\d. ]+)', q)
            if m:
                pieces[m[1]].append(([float(v) for v in m[3].split('x')], [float(v) for v in m[4].split()]))
        at = lambda k: (np.array([num(v) for v in r[k + 'box'].split('x')]), np.array([num(v) for v in r[k + 'centre'].split()])) if r[k + 'box'] else None  # noqa: E731, E501  # fmt: skip
        motor, unit = at('motor_'), at('')
        rail = pieces['rail'][0][0] if pieces['rail'] and max(pieces['rail'][0][0]) > 1 else None
        long = motor[0] if motor else rail
        a = dict(key=key, unit=r['unit'], line=r['line'], brake='brake' in r['motor'].lower())
        i = a['along'] = int(np.argmax(unit[0] if unit else long))
        size = next((k for k in BLOCK if k == r['rail']), 'MGN9C')
        notes = {q['role']: q for q in s.parts[key]}
        if rail:
            m = re.search(
                r'(\d+) threads M(\d) every (\d+) mm.*first at ([\d.]+)', notes.get('rail', {}).get('note', '')
            )
            pitch = float(m[3]) if m else BLOCK[size][5]
            first = float(m[4]) if m else 5.0
            n = int(m[1]) if m else int((rail[i] - 2 * first) // pitch) + 1
            a['rail'] = dict(size=size, long=rail[i], n=n, pitch=pitch, first=first, count=2 if ' pair' in r['unit'] else 1, blocks=1)  # fmt: skip
        if pieces['rack']:
            k = pieces['rack'][0][0][i]
            a['rack'] = dict(long=k, n=max(2, round((k - 24) / 72.5) + 1))
        if motor:
            a['motor'] = MOTOR['400W' if '400W' in r['motor'] else '100W']
            a['motor_long'] = motor[0][i]
        geared = 'gear' in r['arrangement']
        middle = unit or (pieces['screw'][0] if pieces['screw'] else None)
        if middle and motor and not geared:
            way = np.delete(np.array(motor[1]) - np.array(middle[1]), i)
            c, side = float(np.abs(way).max()), int(np.argmax(np.abs(way)))
            folded = r['arrangement'].startswith('motor folded')
            faces = r['carriage_faces']
            up = 'xyz'.index(faces[1]) if faces else (i + 1) % 3
            rest = [k for k in range(3) if k != i]
            a['spacing'] = c if folded else 0.0
            a['folded'] = folded
            a['lies'] = unit is not None and folded and rest[side] == up  # the unit lies on its side beside its motor
        if unit:
            f = next(k for k in UNIT if r['unit'].startswith(k))
            a['bought'] = dict(family=f, long=float(unit[0][i]), shaft=UNIT[f][0], high=UNIT[f][1], wide=UNIT[f][2])
        elif pieces['screw'] and not geared:
            q = OWN['10' if r['line'].startswith('10') else '8']
            block = sorted(num(v) for v in notes['fixed block']['size'].split('x')) if 'fixed block' in notes else [20, 28, 28]  # fmt: skip
            m = re.search(
                r'M3 on a ([\d.]+) mm circle, turned (-?[\d.]+)', notes.get('fixed block', {}).get('note', '')
            )
            a['screw'] = dict(q, wide=block[-1], long=max(pieces['screw'][0][0][i], 52.0), circle=float(m[1]) / 2 if m else q['D'] / 2 + 2.7, turn=float(m[2]) if m else 0.0, free='free block' in notes, r=float(r['line'].split(' ')[0] or 8) / 2 - 0.2)  # fmt: skip
        if geared:
            a['gear'] = True
        no = s.bracket.get(key)
        if no and rail:
            a['bracket'] = s.held(no, i)
        return a

    def held(s, no, i):
        """The bracket of the carriage with its real boxes: y along the axis, z up from the face that lies on the block."""
        q = s.shape[no]
        if 'body' not in q:  # it holds something else too, and the model does not say where the block lies
            return dict(no=no, boxes=[(np.array([-10.0, -10, 0]), np.array([10.0, 10, 5]))], holes=[])
        b = np.array(q['body']).reshape(2, 3)
        adds = np.array(q['add']).reshape(-1, 2, 3)
        lo, hi = adds[:, 0].min(0), adds[:, 1].max(0)
        gap = {(k, d): abs((lo[k] - b[1][k]) if d > 0 else (b[0][k] - hi[k])) for k in range(3) if k != i for d in (1, -1)}  # fmt: skip
        screws = s.screws[no]
        up, d = min(gap, key=gap.get)
        if screws and screws[0]['into'].strip() in '-11':
            up, d = 'xyz'.index(screws[0]['along']), -1 if num(screws[0]['into']) > 0 else 1
        side = next(k for k in range(3) if k not in (i, up))
        face = b[1][up] if d > 0 else b[0][up]
        mid = b.mean(0)
        turn = lambda v: np.array([v[side] - mid[side], v[i] - mid[i], d * (v[up] - face)])  # noqa: E731
        out = []
        for u, v in adds:
            p, r = turn(u), turn(v)
            out.append((np.minimum(p, r), np.maximum(p, r)))
        holes = [(*turn([num(r[k]) for k in 'xyz'])[:2], num(r['clear_mm']), int(num(r['M']))) for r in screws]
        return dict(no=no, boxes=out, holes=holes)


# --- the quick check: tools, jaws and carried parts against everything on the tray


class Quick:
    """Follows the moves in the frame of the table. Boxes that sweep along one axis are exact, round parts are looked at again every millimetre."""

    TOOL = {'Y': None, 'Gripper': 'Gripper', 'Jaw A': 'Gripper', 'Jaw B': 'Gripper', 'Upright': 'Upright', 'Bit U': 'Upright', 'Side': 'Side', 'Bit S': 'Side', 'Probe': 'Probe'}  # fmt: skip

    def __init__(s):
        s.c = c = cc.Cell('Axis')
        s.ends = {a.name: (a.low, a.high) for a in c.axes}
        # what stands higher never meets a part on the tray
        tools = [(b, q) for b in c.parts if b.group in s.TOOL and not b.name.startswith('Spare') for q in b.add if q.lo[2] < TIP + 62]  # fmt: skip
        s.tools = [b for b, _ in tools]
        s.lo, s.hi = (np.array([getattr(q, k) for _, q in tools]) for k in ('lo', 'hi'))
        s.form = [q for _, q in tools]
        s.groups = list(s.TOOL)
        s.group = np.array([s.groups.index(b.group) for b, _ in tools])
        s.jaws = [(b.group, q) for b, q in tools if b.name in ('Jaw', 'Jaw 2') and q.lo[2] < TIP + 1]
        # what stands still while the table brings the tray along, above all the car that has pulled it in
        x0, x1 = XL - WIDE + s.ends['X'][0], XL + WIDE + s.ends['X'][1]
        near = (
            lambda q: q.lo[2] < TIP and q.hi[2] > P and q.lo[1] < 770 and q.hi[1] > 80 and q.lo[0] < x1 and q.hi[0] > x0
        )  # noqa: E731
        still = [(b, q) for b in c.parts if b.group != 'X' and b.group not in s.TOOL for q in b.add if near(q)]
        s.still = [(b.name, q) for b, q in still]
        s.slo, s.shi = (np.array([getattr(q, k) for _, q in still]) for k in ('lo', 'hi'))
        s.may, s.what = {}, ''
        s.clear()

    def clear(s):
        s.at = dict.fromkeys(s.ends, 0.0)
        s.piece = {}

    def save(s):
        return dict(s.at), {k: list(v) for k, v in s.piece.items()}

    def load(s, old):
        s.at, s.piece = dict(old[0]), {k: list(v) for k, v in old[1].items()}

    def place(s, group, at):
        v = np.array([-at['X'], at['Y'], 0.0])
        t = s.TOOL.get(group)
        if t:
            v[2] = at[t]
        if group == 'Jaw A':
            v[0] -= at['Grip']
        elif group == 'Jaw B':
            v[0] += at['Grip B']
        return v

    def fine(s, a, b):
        if b.startswith(('screw comb', 'screw plate')):  # the list of the cell would take them for a ball screw
            return a.startswith(('Side bit', 'Upright bit')) and s.what in ('bit into the screw', 'back', 'up')
        if (a, b) not in s.may:
            s.may[a, b] = s.c.allowed(a, b)
        return s.may[a, b]

    def meet(s, a, u0, u1, b, v0, v1):
        """Two shapes on their way from u0 to u1 and from v0 to v1. At least one is round, all lie along the axes of the room."""
        far = np.abs((u1 - u0) - (v1 - v0))
        n = max(1, math.ceil(far.max()))
        if a.rod and not b.rod and far.sum() - far[int(np.argmax(np.abs(a.way)))] < 1e-9:
            n = 1  # a round part that moves along its own middle is only longer
        for k in range(n + 1):
            u, v = u0 + (u1 - u0) * k / n, v0 + (v1 - v0) * k / n
            w = np.maximum(a.lo + u, b.lo + v), np.minimum(a.hi + u, b.hi + v)
            if n == 1:
                w = np.maximum(a.lo + np.minimum(u0, u1), b.lo + np.minimum(v0, v1)), np.minimum(a.hi + np.maximum(u0, u1), b.hi + np.maximum(v0, v1))  # fmt: skip
            if (w[1] - w[0] < cc.TIGHT).any():
                continue
            if a.rod and b.rod:
                i, j = int(np.argmax(np.abs(a.way))), int(np.argmax(np.abs(b.way)))
                if i != j or np.linalg.norm(np.delete(a.a + u - b.a - v, i)) < a.r + b.r - cc.TIGHT:
                    return True
                continue
            r, q, d = (a, b, v - u) if a.rod else (b, a, u - v)
            i = int(np.argmax(np.abs(r.way)))
            c = r.a
            near = np.delete(np.clip(c, q.lo + d, q.hi + d) - c, i)
            if near @ near < (r.r - cc.TIGHT) ** 2:
                return True
        return False

    def along(s, x):
        """Does a part on the tray meet anything that stands still on its way along X?"""
        lies = [(n, q, b) for n, q in s.piece.items() if q[1] == 'X' and n != 'tray' for b in q[0].add]
        if not lies:
            return None
        u, w = np.array([s.at['X'], 0.0, 0.0]), np.array([x, 0.0, 0.0])
        lo, hi = (np.array([getattr(b, k) + q[2] for _, q, b in lies]) for k in ('lo', 'hi'))
        for i, j in cc.pairs(lo + np.minimum(u, w), hi + np.maximum(u, w), s.slo, s.shi):
            (name, q, b), (other, f) = lies[i], s.still[j]
            if not s.fine(name, other) and (not (b.rod or f.rod) or s.meet(b, q[2] + u, q[2] + w, f, np.zeros(3), np.zeros(3))):  # fmt: skip
                return f'the {name} hits the {other}'
        return None

    def move(s, to):
        """None, or what is wrong with this move."""
        for k, v in to.items():
            lo, hi = s.ends[k]
            if v < lo - 0.01 or v > hi + 0.01:
                return f'{k} would have to go to {v:.0f}, its way ends at {lo:g} and {hi:g}'
        new = s.at | to
        held = [(n, q) for n, q in s.piece.items() if q[1] != 'X']
        moved = [k for k in to if abs(new[k] - s.at[k]) > 1e-9]
        if 'X' in moved:
            why = s.along(new['X'])
            if why:
                return why
        if not moved or not held and not any(s.at[k] or new[k] for k in ('Gripper', 'Upright', 'Side', 'Probe')):
            s.at = new  # all tools are up: nothing on the tray is as high as their tips
            return None
        lies = [(n, q, x) for n, q in s.piece.items() if q[1] == 'X' for x in q[0].add]
        plo, phi = (np.array([getattr(x, k) + q[2] for _, q, x in lies]) for k in ('lo', 'hi'))
        far = max(abs(new[k] - s.at[k]) for k in moved)
        parts = max(1, math.ceil(far / 4)) if len({k[:4] for k in moved}) > 1 else 1
        for n in range(parts):
            was = {k: s.at[k] + (new[k] - s.at[k]) * n / parts for k in s.at}
            now = {k: s.at[k] + (new[k] - s.at[k]) * (n + 1) / parts for k in s.at}
            u, w = (np.array([s.place(g, t) for g in s.groups])[s.group] for t in (was, now))
            tlo, thi = s.lo + np.minimum(u, w), s.hi + np.maximum(u, w)
            for i, j in cc.pairs(tlo, thi, plo, phi):
                a, (name, q, x) = s.tools[i], lies[j]
                f = s.form[i]
                if not s.fine(a.name, name) and (not (f.rod or x.rod) or s.meet(f, u[i], w[i], x, q[2], q[2])):
                    return f'{a.name} hits the {name}'
            for name, q in held:
                v0, v1 = q[2] + s.place(q[1], was), q[2] + s.place(q[1], now)
                lo, hi = (np.array([getattr(x, k) for x in q[0].add]) for k in ('lo', 'hi'))
                lo, hi = lo + np.minimum(v0, v1), hi + np.maximum(v0, v1)
                for k, j in cc.pairs(lo, hi, plo, phi):
                    other, r, x = lies[j]
                    f = q[0].add[k]
                    if not s.fine(name, other) and (not (f.rod or x.rod) or s.meet(f, v0, v1, x, r[2], r[2])):
                        return f'the {name} hits the {other}'
                # what rides on the same slide moves with the part: only the way between the two counts
                raw = np.array([x.lo for x in q[0].add]), np.array([x.hi for x in q[0].add])
                for i, k in cc.pairs(s.lo + np.minimum(u - v0, w - v1), s.hi + np.maximum(u - v0, w - v1), *raw):
                    a, f, x = s.tools[i], s.form[i], q[0].add[k]
                    if a.group != q[1] and not s.fine(a.name, name) and (not (f.rod or x.rod) or s.meet(f, u[i], w[i], x, v0, v1)):  # fmt: skip
                        return f'{a.name} hits the {name} in the jaws'
        s.at = new
        return None

    def play(s, new, sizes):
        for r in new:
            s.what = r['what']
            if r['to']:
                why = s.move({k: float(v) for k, v in (q.split('=') for q in r['to'].split(';'))})
                if why:
                    return f'{r["what"]}: {why}'
            name = r['piece']
            if r['act'] == 'make':
                s.piece[name] = [cc.piece(name, sizes[name], np.zeros(3)), 'X', np.zeros(3)]
            elif r['act'] == 'gone':
                s.piece.pop(name, None)
            elif r['act'] == 'put' and name in s.piece:
                q = s.piece[name]
                world = q[2] + (0 if q[1] == 'X' else s.place(q[1], s.at))
                if r['by'] == 'Gripper':
                    why = s.grip(name, q, world, r['what'])
                    if why:
                        return why
                q[1] = r['by']
                q[2] = world - (0 if r['by'] == 'X' else s.place(r['by'], s.at))
        return None

    def grip(s, name, q, world, what):
        """The jaws touch the part on both sides and hold it at least 4 mm deep. Closed jaws may push from behind."""
        if 'push' in what:
            return None
        deep = {}
        for group, f in s.jaws:
            at = s.place(group, s.at)
            lo, hi = f.lo + at, f.hi + at
            for x in q[0].add:
                l, h = x.lo + world, x.hi + world
                gap = lo[0] - h[0] if group == 'Jaw A' else l[0] - hi[0]
                if abs(gap) < 0.6 and min(h[1], hi[1]) - max(l[1], lo[1]) > 3:
                    deep[group] = max(deep.get(group, 0), min(h[2], hi[2]) - max(l[2], lo[2]))
        if len(deep) < 2 or min(deep.values()) < 4:
            return f'the jaws do not hold the {name} on both sides'
        return None


# --- a tray and its stations


class Tray(Program):
    def __init__(s, name, quick, skip=()):
        super().__init__(name)
        s.quick, s.skip, s.hand, s.done, s.nests, s.size, s.tail = quick, dict(skip), [], [], [], {}, ''
        quick.clear()
        s.seen, s.laying = 0, True
        s.do('home', 'load', {'X': 0.0, 'Y': 0.0, 'Pull': 0.0, 'Shutter': 0.0})
        s.put('tray', s.tray(), 5.0)

    def laid(s):
        """A person fills the whole tray before the lift takes it: from here on every part of every station is in the way."""
        s.rows = [r | {'step': n + 1} for n, r in enumerate(r for r in s.rows if r['station'] == 'load')]
        s.laying, s.z = False, dict.fromkeys(s.z, 0.0)

    def put(s, piece, bodies, kg, need=''):
        """Lays a part down, but not when the step that needs it is done by a person anyway."""
        if not s.laying or need and (s.tail, need) in s.skip:
            return
        s.lay(piece + s.tail, bodies, kg)
        s.size[piece + s.tail] = s.sizes[-1]
        if piece in STANDS:
            s.nests.append(dict(holds=piece + s.tail, boxes=[tuple(float(q.split(' ')[k]) for k in (1, 4, 2, 5, 3, 6)) for q in bodies]))  # fmt: skip

    def seat(s, holds, x0, x1, y0, y1, z, left=True, right=True, back=False, high=8.0, need=''):
        """A nest under a part: a block up to z with a wall on each side, and one behind it where the part is pushed."""
        if not s.laying or need and (s.tail, need) in s.skip:
            return
        top = min(z + high, FREE - 2.5)
        a, b = x0 - (PLAY + LIP if left else 0), x1 + (PLAY + LIP if right else 0)
        d = y1 + (PLAY + LIP if back else 0)
        out = [(a, b, y0, d, P, z)]
        if left:
            out.append((a, x0 - PLAY, y0, d, z, top))
        if right:
            out.append((x1 + PLAY, b, y0, d, z, top))
        if back:
            out.append((x0 - PLAY, x1 + PLAY, y1 + PLAY, d, z, top))
        s.nests.append(dict(holds=holds + s.tail, boxes=out))
        name, more = f'nest of the {holds}{s.tail}', [box(*q) for q in out]
        if name in s.size:  # the second of several blocks under one part
            s.size[name]['bodies'] += '|' + '|'.join(more)
            for q in s.rows:
                if q['piece'] == name and q['act'] == 'make':
                    return
        s.lay(name, more, 0.05)
        s.size[name] = s.sizes[-1]

    def chain(s, name, steps):
        """Steps that build on each other. After the first one that a person has to do, the rest of the chain is theirs too."""
        if s.laying:
            return
        s.quick.play(s.rows[s.seen :], s.size)
        s.seen = len(s.rows)
        stop = ''
        for label, kind, fn, last in steps:
            why = f'follows: {stop}' if stop else s.skip.get((s.tail, label), '')
            old, z, n = s.quick.save(), dict(s.z), len(s.rows)
            if not why:
                try:
                    fn()
                    why = s.quick.play(s.rows[n:], s.size)
                except Hand as e:
                    why = str(e)
            if why:
                del s.rows[n:]
                s.quick.load(old)
                s.z = z
                s.hand.append((s.tail, name, label, why))
                if last:
                    stop = stop or label
            else:
                s.done.append((s.tail, name, label, kind))
            s.seen = len(s.rows)

    def grab(s, piece, *a, **k):
        s.take(piece + s.tail, *a, **k)

    def drop(s, piece, *a, **k):
        s.leave(piece + s.tail, *a, **k)

    def hang(s, what, station, piece, by):
        s.do(what, station, piece=piece + s.tail, act='put', by=by)


def screws(M):
    if M >= 5:
        raise Hand('M5 needs 5.5 Nm, the driver turns up to 2.8 Nm')


def magazine(p, x, y, n, need=''):
    high = 9 * math.ceil(n / 5) + 6
    p.put('screw plate', [box(XL + x - 10, XL + x + 46, y - 10, y + high, P, 2456)], 0.15, need)


def rail_station(p, a, x, mag, second=False):
    q, h = a['rail'], 'rail'
    w, up, bw, bl, bh, _, M = BLOCK[q['size']]
    bar, top, L = 2460.5, 2460.5 + up, q['long']
    room = bl + 14
    y0 = max(min(200.0, FAR - 8 - L), 116.0)
    y1, X = y0 + L, XL + x
    side = bw / 2
    for y in np.linspace(y0 + 12, max(y1 - 32, y0 + 12), max(2 if L > 60 else 1, math.ceil(L / 220))):
        p.seat('rail', X - side, X + side, y, y + 20, bar - 8, left=False, right=False)
        p.seat('straight edge', X - side - 16, X - side - 4.2, y, y + 20, P + FOOT, right=False)
    p.put('straight edge', [box(X - side - 16, X - side - 4.2, y0, y1, P + FOOT, bar), box(X - side - 16, X - w / 2, y0, y1, bar + 0.05, bar + 1.55)], 0.35)  # fmt: skip
    p.put('spring clips', [box(X + w / 2, X + side + 16, v, v + 8, bar + 0.05, bar + 1.6) for v in (y0, y1 - 8)], 0.02)
    p.put('bar', [box(X - side, X + side, y0, y1, bar - 8, bar)], 7.85e-6 * bw * 8 * L)
    p.put('rail', [box(X - w / 2, X + w / 2, y0, y1, bar, top)], 7.85e-6 * w * up * L)
    b0 = y0 - 10 - bl
    has = b0 >= NEAR + 2 and not second
    if has:
        p.seat('block', X - 7, X + 7, b0 - 2, b0 + bl + 6, bar, left=False, right=False)
        p.put('stub of a rail', [box(X - w / 2, X + w / 2, b0, y0 - 0.6, bar, top)], 0.01)
        t = bar + bh
        p.put('block', [box(X - bw / 2, X - w / 2 - 0.3, b0 + 2, b0 + 2 + bl, bar + 2.2, t), box(X + w / 2 + 0.3, X + bw / 2, b0 + 2, b0 + 2 + bl, bar + 2.2, t), box(X - bw / 2, X + bw / 2, b0 + 2, b0 + 2 + bl, top + 0.3, t)], 0.03)  # fmt: skip
    m = (mag[0], mag[1])
    br = a.get('bracket') if not second else None
    n = q['n'] + (len(br['holes']) if br else 0)
    magazine(p, *m, n)
    ys = [y0 + q['first'] + q['pitch'] * i for i in range(q['n'])]
    held = [y for y in ys if y - 48 >= y0 + 9]

    def one(n, y):
        def fn():
            p.pick(n, h, magazine=m)
            p.go('over the hole', h, 'Upright', x, y, **{'Grip': OPEN - w / 2 - 4, 'Grip B': OPEN - w / 2 - 4})
            if y in held:
                p.down('jaws beside the rail', h, 'Gripper', bar + 1.8)
                p.jaws('press the rail against its edge', h, w / 2)
            p.down('screw to its hole', h, 'Upright', top + 8)
            p.down('follows the screw', h, 'Upright', top - up / 2)
            p.turn('Upright', h, 10)
            p.up('Upright', h)
            if y in held:
                p.jaws('jaws open', h, w / 2 + 4)
                p.up('Gripper', h)

        return fn

    p.chain('rail', [('screw of the rail', 'rail screw', one(n, y), False) for n, y in enumerate(reversed(ys))])

    def line():
        p.go('probe beside the rail', h, 'Probe', x + w / 2 + 3.5, y0 + 6)
        p.down('probe down', h, 'Probe', bar + 3.5)
        p.do('touches the rail', h, {'X': XT - XL - x - w / 2 - 1})
        p.along('along the rail', h, 'Probe', y1 - 6)
        p.do('back', h, {'X': XT - XL - x - w / 2 - 3.5})
        p.up('Probe', h)

    p.chain('rail', [('line of the rail measured', 'map', line, False)])
    rest = min(300.0, y0 + L / 2)

    def push():
        if not has:
            raise Hand(f'no room for the block before a rail of {L:.0f} mm' if not second else 'the block of the second rail goes on by hand')  # fmt: skip
        p.grab('block', x, b0 + 2 + bl / 2, bw / 2, h, max(top - 4, FREE))
        p.along('pushes it onto the rail', h, 'Gripper', rest)
        p.drop('block', h)

    todo = [('block onto the rail', 'push', push, True)]
    if br:
        todo += bracket(p, a, br, x, rest, bar + bh, m, q['n'])
    p.chain('carriage', todo)
    return room


def bracket(p, a, br, x, y, face, m, first):
    """The bracket of the carriage lies upright beside it, its face down. Its real boxes, with room for its screws."""
    h, low = 'bracket', 2458.0
    lo, hi = (np.array([q[k] for q in br['boxes']]) for k in (0, 1))
    size = hi.max(0) - lo.min(0)
    why = ''
    if lo[:, 2].min() < -0.5:
        why = 'it reaches below the top of the block'
    elif face + size[2] > TIP - 0.3:
        why = f'it is {size[2]:.0f} mm high, {TIP - 0.3 - face:.0f} fit under the tools'
    elif not br['holes']:
        why = 'its screws are not in the list of holes'
    elif size[0] > 2 * (OPEN - 3):
        why = f'it is {size[0]:.0f} mm wide, the jaws open 86'
    label = 'bracket onto the block', 'screw of the bracket'
    if why or 'bracket at' not in a:

        def no():
            raise Hand(why or 'no room for it on this tray')

        return [(label[0], 'push', no, True)] + [(label[1], 'screw', no, True)] * len(br['holes'])
    bx, by = a['bracket at']
    shift = np.array([XL + bx - (lo.min(0)[0] + hi.max(0)[0]) / 2, by - (lo.min(0)[1] + hi.max(0)[1]) / 2, low])
    bodies = []
    for u, v in br['boxes']:
        xs = sorted({u[0], v[0], *(min(max(hx + d * 3.4, u[0]), v[0]) for hx, _, _, _ in br['holes'] for d in (-1, 1))})
        ys = sorted({u[1], v[1], *(min(max(hy + d * 3.4, u[1]), v[1]) for _, hy, _, _ in br['holes'] for d in (-1, 1))})
        for (s0, s1), (t0, t1) in itertools.product(zip(xs, xs[1:]), zip(ys, ys[1:])):
            c = [q[2] for q in br['holes'] if abs((s0 + s1) / 2 - q[0]) < 3.4 and abs((t0 + t1) / 2 - q[1]) < 3.4]
            z1 = min([v[2], *(k for k in c)])
            if z1 > u[2] and s1 - s0 > 1e-6 and t1 - t0 > 1e-6:
                bodies.append(box(shift[0] + s0, shift[0] + s1, shift[1] + t0, shift[1] + t1, low + u[2], low + z1))
    foot = [q for q in br['boxes'] if q[0][2] < 1]
    fx0, fx1 = min(q[0][0] for q in foot), max(q[1][0] for q in foot)
    fy0, fy1 = min(q[0][1] for q in foot), max(q[1][1] for q in foot)
    p.seat('bracket', shift[0] + fx0, shift[0] + fx1, shift[1] + fy0, shift[1] + fy1, low, back=True, high=3.0, need=label[0])  # fmt: skip
    p.put('bracket', bodies, 2.7e-6 * sum(float(np.prod(v - u)) for u, v in br['boxes']), label[0])
    # where both jaws find a face: heights and places along the bracket are tried from the middle
    grip = None
    for tip, off in itertools.product((6.0, 3.5, 9.0, 13.0, 18.0), (0, 8, -8, 16, -16, 24, -24)):
        mid = (lo.min(0)[1] + hi.max(0)[1]) / 2 + off
        near = [q for q in br['boxes'] if q[0][1] <= mid + 6 and q[1][1] >= mid - 6 and q[1][2] > tip and q[0][2] < tip + 40]  # fmt: skip
        if not near:
            continue
        x0, x1 = min(q[0][0] for q in near), max(q[1][0] for q in near)
        deep = lambda k, e: max((min(q[1][2], tip + 40) - max(q[0][2], tip) for q in near if abs(q[k][0] - e) < 0.05 and min(q[1][1], mid + 6) - max(q[0][1], mid - 6) > 4), default=0)  # noqa: E731, B023, E501  # fmt: skip
        if min(deep(0, x0), deep(1, x1)) >= 4.5:
            grip = tip, mid, (x0 + x1) / 2, (x1 - x0) / 2
            break

    def carry():
        if grip is None:
            raise Hand('the jaws find no two faces')
        tip, mid, cx, half = grip
        p.grab('bracket', shift[0] - XL + cx, shift[1] + mid, half, h, low + tip, wide=min(4.0, OPEN - half))
        p.up('Gripper', h)
        p.go('over the block', h, 'Gripper', x + cx, y + mid)
        p.down('down', h, 'Gripper', face + tip)
        p.drop('bracket', h, min(4.0, OPEN - half))

    def screw(n, q):
        def fn():
            screws(q[3])
            p.pick(first + n, h, magazine=m)
            p.screw_down(x + q[0], y + q[1], face + q[2] + 1.5, h, 8)

        return fn

    return [(label[0], 'push', carry, True)] + [(label[1], 'screw', screw(n, q), False) for n, q in enumerate(br['holes'])]  # fmt: skip


def rack_station(p, a, x, mag):
    q, h, low = a['rack'], 'rack', 2456.0
    L = q['long']
    y0 = max(min(190.0, FAR - 8 - L), 116.0)
    X = XL + x
    for y in np.linspace(y0 + 8, max(y0 + L - 28, y0 + 8), max(1, math.ceil(L / 220))):
        p.seat('bar of the rack', X - 10, X + 10, y, y + 20, low - 8, high=6.0)
    p.put('bar of the rack', [box(X - 10, X + 10, y0, y0 + L, low - 8, low)], 7.85e-6 * 160 * L)
    p.put('rack', [box(X - 5, X + 5, y0, y0 + L, low, low + 12)], 7.85e-6 * 110 * L)
    p.put('rack screw plate', [box(XL + mag[0] - 10, XL + mag[0] + 46, mag[1] - 10, mag[1] + 9 * math.ceil(q['n'] / 5) + 6, P, 2456)], 0.1)  # fmt: skip
    ys = [y0 + 12 + (L - 24) / (q['n'] - 1) * i for i in range(q['n'])]
    held = [y for y in ys if y - 48 >= y0 + 9]

    def one(n, y):
        def fn():
            p.pick(n, h, magazine=mag)
            p.go('over the hole', h, 'Upright', x, y, **{'Grip': OPEN - 9, 'Grip B': OPEN - 9})
            if y in held:
                p.down('jaws beside the rack', h, 'Gripper', FREE)
                p.jaws('press the rack against its edge', h, 5)
            p.down('screw to its hole', h, 'Upright', low + 20)
            p.down('follows the screw', h, 'Upright', low + 8)
            p.turn('Upright', h, 10)
            p.up('Upright', h)
            if y in held:
                p.jaws('jaws open', h, 9)
                p.up('Gripper', h)

        return fn

    p.chain('rack', [('screw of the rack', 'rail screw', one(n, y), False) for n, y in enumerate(reversed(ys))])


def comb(p, x, need=''):
    p.put('screw comb', [box(XL + x - 10, XL + x + 65, 262, 280, P, 2481)], 0.1, need)


def gear_station(p, a, x, cx):
    """A gear motor on its plate. Its shaft looks to the lift side, the pinion is pushed on."""
    h, f, X = 'gear motor', 300.0, XL + x
    wide, half, M, kg = a['motor']
    e, long = wide / 2, a['motor_long']
    label = 'screw of the gear motor'
    p.seat('gear motor', X - e, X + e, f + 20, f + min(long, 200), Z - e, high=6.0)
    p.put(
        'gear motor', [box(X - e, X + e, f + 8, f + 8 + long, Z - e, Z + e), rod('y', X, Z, 4, f - 20, f + 8)], kg + 0.5
    )
    p.put(
        'plate of the motor',
        plate(X - e - 9, X + e + 9, f, f + 8, max(Z - e - 4, P + 0.2), Z + e, [(X, Z, 11.2)]),
        0.06,
    )
    p.seat('pinion', X - 6, X + 6, 150, 162, Z - 11, left=False, right=False)
    p.put('pinion', plate(X - 11, X + 11, 150, 162, Z - 11, Z + 11, [(X, Z, 4.1)]), 0.03)
    comb(p, cx, label)

    def one(n, u, v):
        def fn():
            screws(M)
            p.pick(n, h, False, (cx, 262.0))
            p.screw_in(x + u * half, f, Z + v * half, h)

        return fn

    p.chain('gear motor', [(label, 'screw', one(n, u, v), False) for n, (u, v) in enumerate(itertools.product((-1, 1), (1, -1)))])  # fmt: skip

    def pinion():
        p.grab('pinion', x, 156, 11, h)
        p.up('Gripper', h)
        p.go('before the shaft', h, 'Gripper', x, f - 35)
        p.down('down', h, 'Gripper', FREE)
        p.along('onto the shaft', h, 'Gripper', f - 10)
        p.drop('pinion', h)

    def clamp():
        p.go('over the clamp screw', h, 'Upright', x, f - 10)
        p.down('bit into the clamp screw', h, 'Upright', Z + 9)
        p.turn('Upright', h, 1)
        p.up('Upright', h)

    p.chain('gear motor', [('pinion onto the shaft', 'push', pinion, True), ('clamp screw of the pinion', 'clamp', clamp, True)])  # fmt: skip


def motor_side(p, a, xs, xm, f, cx, plate_x, holes, h):
    """Motor plate, pulleys with their belt and cover: the same at our drive and at a bought unit. Gives the steps."""
    wide, half, M, _ = a['motor']
    s, m, e = XL + xs, XL + xm, wide / 2
    x0, x1 = plate_x
    mid, hw = (x0 + x1) / 2 - XL, (x1 - x0) / 2
    low = Z - max(e, 20)
    names = 'pulleys with their belt', 'clamp screw of a pulley', 'cover of the belt', 'screw of the cover'
    if (p.tail, names[0]) not in p.skip:
        lo, hi = min(s, m), max(s, m)
        p.seat('pulleys', lo - 6, hi + 6, 114, 126, Z - 10.6, left=False, right=False)
        gap = (4.1, 2.6) if s < m else (2.6, 4.1)
        p.put('pulleys with belt', [box(lo - 10.5, lo - gap[0], 114, 126, Z - 10.5, Z + 10.5), box(lo + gap[0], hi - gap[1], 114, 126, Z - 10.5, Z + 10.5), box(hi + gap[1], hi + 10.5, 114, 126, Z - 10.5, Z + 10.5)], 0.06)  # fmt: skip
    if (p.tail, names[2]) not in p.skip:
        z1 = Z + max(e, 20)
        p.seat('cover', x0, x1, 86, 106, low, left=False, right=False, high=4)
        p.put('cover', [box(x0, x1, 82, 84, low, z1), box(x0, x0 + 2, 84, 110, low, z1), box(x1 - 2, x1, 84, 110, low, z1), box(x0 + 2, x1 - 2, 84, 110, z1 - 2, z1)], 0.03)  # fmt: skip

    def pulleys():
        c, hw2 = (xs + xm) / 2, abs(xs - xm) / 2 + 10.5
        p.grab('pulleys with belt', c, 120, hw2, h)
        p.up('Gripper', h)
        p.go('before the shafts', h, 'Gripper', c, f - 46)
        p.down('down', h, 'Gripper', FREE)
        p.along('onto both shafts', h, 'Gripper', f - 16)
        p.drop('pulleys with belt', h)

    def clamp(x):
        def fn():
            p.go('over the clamp screw', h, 'Upright', x, f - 15)
            p.down('bit into the clamp screw', h, 'Upright', Z + 8.5)
            p.turn('Upright', h, 1)
            p.up('Upright', h)

        return fn

    def cover():
        p.grab('cover', mid, 98, hw, h, wide=min(3, OPEN - hw))
        p.up('Gripper', h)
        p.go('before the pulleys', h, 'Gripper', mid, f - 64)
        p.down('down', h, 'Gripper', FREE)
        p.along('over the pulleys', h, 'Gripper', f - 20)
        p.drop('cover', h, min(3, OPEN - hw))

    def last():
        p.pick(holes, h, False, (cx, 262.0))
        p.screw_in((xs + xm) / 2, f - 36, Z, h, 20)

    return [
        (names[0], 'push', pulleys, True),
        (names[1], 'clamp', clamp(xm), True),
        (names[1], 'clamp', clamp(xs), True),
        (names[2], 'push', cover, True),
        (names[3], 'screw', last, True),
    ]


def motor_plate(p, a, xs, xm, f, plate_x, cx, points, h, hole):
    """The plate goes against block and motor, then its screws. Points of the screw side: x, z."""
    wide, half, M, _ = a['motor']
    s, m, e = XL + xs, XL + xm, max(wide / 2, 20)
    x0, x1 = plate_x
    mid, hw = (x0 + x1) / 2 - XL, (x1 - x0) / 2
    label = 'motor plate against block and motor', 'screw of the motor plate', 'screw of the motor'
    p.seat('motor plate', x0 + 4, x1 - 4, 134, 142, Z - e, left=False, right=False, back=True, high=6, need=label[0])
    p.put('motor plate', plate(x0, x1, 134, 142, Z - e, Z + e, [(m, Z, 11), (s, Z, hole)]), 0.07, label[0])
    comb(p, cx, label[0])

    def push():
        p.grab('motor plate', mid, 138, hw, h, wide=min(3, OPEN - hw))
        p.up('Gripper', h)
        p.go('before the shafts', h, 'Gripper', mid, f - 41)
        p.down('down', h, 'Gripper', FREE)
        p.along('against block and motor', h, 'Gripper', f - 4)
        p.drop('motor plate', h, min(3, OPEN - hw))

    def one(n, x, z, size):
        def fn():
            screws(size)
            p.pick(n, h, False, (cx, 262.0))
            p.screw_in(x, f - 8, z, h)

        return fn

    out = [(label[0], 'push', push, True)]
    out += [(label[1], 'screw', one(n, x, z, 3), False) for n, (x, z) in enumerate(points)]
    out += [(label[2], 'screw', one(n + len(points), xm + u * half, Z + v * half, M), False) for n, (u, v) in enumerate(itertools.product((-1, 1), (1, -1)))]  # fmt: skip
    return out, len(points) + 4


def drive_station(p, a, xs, side, cx, nut):
    """Ball screw with its two bearings. side: 1 when the motor lies to the left of the screw."""
    q, h = a['screw'], 'drive'
    b, L, R = q['wide'] / 2, q['long'], q['D'] / 2
    f = min(310.0, FAR - 12 - L)
    s = XL + xs
    p.seat('fixed block', s - b, s + b, f, f + 20, Z - b, back=True, high=min(8.0, 34 - b))
    p.put('fixed block', plate(s - b, s + b, f, f + 20, Z - b, Z + b, [(s, Z, R + 0.2)]), 2.7e-6 * 60 * b * b)
    p.put('screw', [rod('y', s, Z, q['r'], f + 14, f + L), rod('y', s, Z, q['j'] / 2 - 0.05 if q['j'] < 8 else 4, f - 22, f + 14)], 7.85e-6 * 60 * L)  # fmt: skip
    if L > 60:
        p.put(
            'nut holder', plate(s - b, s + b, f + 24, f + 40, Z - b, Z + b, [(s, Z, q['r'] + 0.5)]), 2.7e-6 * 50 * b * b
        )
        p.seat('nut holder', s - b, s + b, f + 24, f + 40, Z - b, high=4)
    if q['free']:
        p.put('free block', plate(s - b, s + b, f + L - 10, f + L, Z - b, Z + b, [(s, Z, q['r'] + 0.5)]), 0.03)
        p.seat('free block', s - b, s + b, f + L - 10, f + L, Z - b, high=4)
    elif L > 60:
        p.seat('screw', s - q['r'], s + q['r'], f + L - 10, f + L - 2, Z - q['r'], left=False, right=False)
    w, y = q['pair'], 176.0
    p.seat('bearing pair', s - 6, s + 6, y - w / 2 + 1, y + w / 2 - 1, Z - R, left=False, right=False, need='bearings into the block')  # fmt: skip
    p.put('bearing pair', plate(s - R, s + R, y - w / 2, y + w / 2, Z - R, Z + R, [(s, Z, q['j'] / 2 + 0.1)]), 0.02, 'bearings into the block')  # fmt: skip
    nx, nr = nut, q['af'] / 2 * 1.155
    p.put('stand of the lock nut', [box(XL + nx - 6, XL + nx + 6, 262.2, 280, P, 2481)], 0.02, 'lock nut')
    p.put('lock nut', [rod('y', XL + nx, Z, nr, 256, 262)], 0.01, 'lock nut')

    def bearings():
        p.grab('bearing pair', xs, y, R, h)
        p.up('Gripper', h)
        p.go('before the shaft', h, 'Gripper', xs, f - 34)
        p.down('down', h, 'Gripper', FREE)
        p.along('onto the shaft', h, 'Gripper', f - w / 2 - 1.5)
        p.drop('bearing pair', h)
        p.go('behind the bearings', h, 'Gripper', xs, f - w / 2 - 19, **{'Grip': 40.5, 'Grip B': 40.5})
        p.down('down', h, 'Gripper', FREE)
        p.hang('pushes with the closed jaws', h, 'bearing pair', 'Gripper')
        p.along('presses them into the block', h, 'Gripper', f - 18 + w / 2 + 0.5)
        p.hang('bearings sit in the block', h, 'bearing pair', 'X')
        p.along('back', h, 'Gripper', f - 26)
        p.up('Gripper', h)

    def lock():
        p.bit('Upright', h)
        p.go('before the lock nut', h, 'Side', nx, 256 - BIT - 12)
        p.down('down', h, 'Side', Z)
        p.along('socket over the nut', h, 'Side', 256 - BIT)
        p.hang('nut sticks to the magnet', h, 'lock nut', 'Side')
        p.along('back', h, 'Side', 256 - BIT - 14)
        p.up('Side', h)
        p.go('before the shaft', h, 'Side', xs, f - 50 - BIT)
        p.down('down', h, 'Side', Z)
        p.along('nut onto the thread', h, 'Side', f - 20 - BIT)
        p.turn('Side', h, 14)
        p.along('follows the nut', h, 'Side', f - 10 - BIT)
        p.do('nut is tight', h, piece='lock nut' + p.tail, act='gone')
        p.along('back', h, 'Side', f - 50 - BIT)
        p.up('Side', h)

    steps = [('bearings into the block', 'push', bearings, True), ('lock nut', 'nut', lock, True)]
    corner = [math.radians(45 + q['turn'] + 90 * k) for k in range(4)]
    points = [(xs + q['circle'] * math.cos(t), Z + q['circle'] * math.sin(t)) for t in corner]
    if a['folded']:
        c, e, kg = a['spacing'], a['motor'][0] / 2, a['motor'][3]
        xm = xs - side * c
        m, long = XL + xm, a['motor_long']
        p.seat('motor', m - e, m + e, f + 6, f + min(long - 6, 120), Z - e, left=side > 0, right=side < 0, high=6)
        p.put('motor', [box(m - e, m + e, f, f + long, Z - e, Z + e), rod('y', m, Z, 2.5, f - 30, f)], kg)
        ends = sorted((s + side * max(b, 13), m - side * e))
        more, n = motor_plate(p, a, xs, xm, f, ends, cx, points, h, q['D'] / 2 - 1.8)
        steps += more + motor_side(p, a, xs, xm, f, cx, ends, n, h)

        def run():
            if L <= 60:
                raise Hand('the nut has less than 10 mm to run on this tray')
            p.go('probe before the nut', h, 'Probe', xs, f + 21)
            p.down('probe down', h, 'Probe', Z + 9)
            p.along('touches the nut', h, 'Probe', f + 23)
            p.along('back', h, 'Probe', f + 21)
            p.up('Probe', h)

        steps.append(('run-in and play', 'run', run, True))
    else:

        def inline():
            raise Hand('its screws lie inside the housing, 35 mm deep, the holder of the bit is too thick for it')

        def later():
            raise Hand('the driver cannot reach past the motor')

        steps += [('coupling housing against the block', 'screw', inline, True)] * 4
        steps += [('motor and coupling', 'screw', later, True)] * 5
    p.chain('drive', steps)


def unit_station(p, a, xs, side, cx):
    """A bought unit. Its motor lies beside it, or a person has screwed it to its end."""
    q, h = a['bought'], 'unit'
    f = 300.0 if a['folded'] else 250.0
    f = min(f, FAR - 4 - q['long'])  # clear of the car that pulls the tray, it ends at y 750
    L, s = q['long'], XL + xs
    if a['lies']:  # on its side: its base looks away from the motor
        x0, x1, z0, z1 = -q['shaft'], q['high'] - q['shaft'], Z - q['wide'] / 2, Z + q['wide'] / 2
        if side < 0:
            x0, x1 = -x1, -x0
    else:
        x0, x1, z0, z1 = -q['wide'] / 2, q['wide'] / 2, Z - q['shaft'], Z - q['shaft'] + q['high']
    for y in (f + 20, f + L - 50):
        p.seat('unit', s + x0, s + x1, y, y + 20, z0, left=side < 0 or not a['folded'], right=side > 0 or not a['folded'], back=False, high=8)  # fmt: skip
    r = 9.0 if q['family'] == 'KK60' else 7.0
    walls = [box(s + x0, s - r, f, f + L, z0, z1), box(s + r, s + x1, f, f + L, z0, z1), box(s - r, s + r, f + 40, f + L, z0, z1), box(s - r, s + r, f, f + 40, z0, max(z0 + 2, Z - r - 2))]  # fmt: skip
    p.put('unit', walls, 1.9 * L / 370 * (1 if q['family'] == 'KK60' else 0.45))
    if not a['lies']:
        p.put('carriage of the unit', [box(s - q['wide'] / 2 + 5, s + q['wide'] / 2 - 5, f + 80, f + 140, z1 + 0.5, z1 + 4)], 0.3)  # fmt: skip
    p.put('coupling', [rod('y', s, Z, r - 0.6, f + 6, f + 34)], 0.03)

    def clamp(y):
        def fn():
            if a['lies']:
                raise Hand('the unit lies on its side, the window for this screw does not look up')
            p.go('over the clamp screw of the coupling', h, 'Upright', xs, y)
            p.down('bit through the window', h, 'Upright', Z + r - 1.5)
            p.turn('Upright', h, 1)
            p.up('Upright', h)

        return fn

    steps = [('clamp screw of the coupling', 'clamp', clamp(y), False) for y in (f + 11, f + 29)]
    if a['folded']:
        c, e, kg = a['spacing'], a['motor'][0] / 2, a['motor'][3]
        xm = xs - side * c
        m, long = XL + xm, a['motor_long']
        p.seat('motor', m - e, m + e, f + 6, f + min(long - 6, 120), Z - e, left=side > 0, right=side < 0, high=6)
        p.put('motor', [box(m - e, m + e, f, f + long, Z - e, Z + e), rod('y', m, Z, 2.5, f - 30, f)], kg)
        p.put('pulley shaft', [rod('y', s, Z, 4, f - 32, f - 8.2)], 0.02)
        outer = xs + (x1 if side > 0 else x0)
        ends = sorted((XL + outer, m - side * (e + 1)))

        def lay():
            raise Hand('its glued sleeve goes into the unit, and it is wider than the jaws open' if ends[1] - ends[0] > 86 else 'its glued sleeve goes into the unit')  # fmt: skip

        p.put('motor plate', plate(ends[0], ends[1], f - 8, f, Z - max(e, 22), Z + max(e, 22), [(m, Z, 11), (s, Z, 4.1)]), 0.13)  # fmt: skip
        comb(p, cx)
        t = 14.14 if q['family'] == 'KK60' else 10.25
        half, M = a['motor'][1:3]

        def one(n, x, z, size):
            def fn():
                screws(size)
                p.pick(n, h, False, (cx, 262.0))
                p.screw_in(x, f - 8, z, h)

            return fn

        steps.append(('motor plate with its sleeve', 'push', lay, False))
        corners = list(itertools.product((-1, 1), (1, -1)))
        steps += [('screw of the motor plate', 'screw', one(n, xs + u * t, Z + v * t, 4), False) for n, (u, v) in enumerate(corners)]  # fmt: skip
        steps += [('screw of the motor', 'screw', one(n + 4, xm + u * half, Z + v * half, M), False) for n, (u, v) in enumerate(corners)]  # fmt: skip
        steps += motor_side(p, a, xs, xm, f, cx, ends, 8, h)
    else:
        e, kg = a['motor'][0] / 2, a['motor'][3]
        long = a['motor_long']
        p.seat('motor', s - e, s + e, max(f - long + 8, NEAR), f - 40, Z - e, high=6)
        p.put('motor', [box(s - e, s + e, max(f - long, NEAR), f, Z - e, Z + e)], kg)

        def before():
            raise Hand('its screws lie behind the motor, the driver cannot reach past it. A person does it before')

        steps = [('motor onto its flange', 'screw', before, False)] * 4 + steps

    def run():
        if a['lies']:
            raise Hand('the probe finds no face, the unit lies on its side')
        p.go('probe before the carriage', h, 'Probe', xs, f + 66)
        p.down('probe down', h, 'Probe', z1 + 2)
        p.along('touches the carriage', h, 'Probe', f + 79)
        p.along('back', h, 'Probe', f + 66)
        p.up('Probe', h)

    steps.append(('run-in and play', 'run', run, True))
    p.chain('unit', steps)


# --- the best places for the stations of one axis


def stations(a):
    out = []
    if 'rail' in a:
        out.append('rail')
        if a['rail']['count'] == 2:
            out.append('second rail')
    if 'rack' in a:
        out.append('rack')
    if 'gear' in a:
        out.append('gear')
    if 'screw' in a:
        out.append('drive')
    if 'bought' in a:
        out.append('unit')
    return out


# Places worth a try. For each station: x, and for the tools beside it the place of its screws. The first ones leave room for a neighbour.
TRY = {
    'rail': [dict(x=-112, mag=(20, 150)), dict(x=-70, mag=(90, 150)), dict(x=-104, mag=(20, 120)), dict(x=-100, mag=(90, 150))],
    'second rail': [dict(x=-10, mag=(90, 150)), dict(x=40, mag=(90, 350)), dict(x=-70, mag=(90, 150))],
    'rack': [dict(x=-20, mag=(90, 150)), dict(x=-90, mag=(90, 150)), dict(x=-40, mag=(20, 100)), dict(x=20, mag=(90, 350))],
    'gear': [dict(x=100, cx=-10), dict(x=105, cx=0), dict(x=20, cx=68), dict(x=60, cx=-60), dict(x=20, cx=-90)],
    'drive': [
        dict(xs=60, side=1, cx=78, nut=-20), dict(xs=100, side=1, cx=-60, nut=30), dict(xs=20, side=-1, cx=-60, nut=-75),
        dict(xs=35, side=1, cx=-125, nut=-52), dict(xs=35, side=1, cx=76, nut=-52), dict(xs=60, side=1, cx=-125, nut=-40),
        dict(xs=-20, side=-1, cx=66, nut=-60),
    ],  # fmt: skip
    'unit': [dict(xs=55, side=1, cx=-125), dict(xs=-70, side=1, cx=50), dict(xs=60, side=1, cx=-135), dict(xs=-55, side=-1, cx=60)],
}  # fmt: skip
BRACKET = [(100, 430), (100, 560), (100, 660), (60, 430), (20, 560), (90, 330), (30, 330)]


def build(a, name, places, quick, tails=('',)):
    """Plays one tray twice: the second time without the parts whose steps a person does."""
    skip = {}
    for _ in range(4):
        p = Tray(name, quick, skip)
        for again in range(2):  # first every station lays its parts down, then every station works
            if again:
                p.laid()
            for (station, w), tail in zip(places, tails if len(tails) == len(places) else [''] * len(places)):
                p.tail = tail
                if station == 'rail':
                    rail_station(p, a if 'at' not in w else a | {'bracket at': w['at']}, w['x'], w['mag'])
                elif station == 'second rail':
                    p.tail = tail + ' 2'
                    rail_station(p, a, w['x'], w['mag'], True)
                elif station == 'rack':
                    rack_station(p, a, w['x'], w['mag'])
                elif station == 'gear':
                    gear_station(p, a, w['x'], w['cx'])
                elif station == 'drive':
                    drive_station(p, a, w['xs'], w['side'], w['cx'], w['nut'])
                else:
                    unit_station(p, a, w['xs'], w['side'], w['cx'])
        p.tail = ''
        done = {(t, label) for t, _, label, _ in p.done}
        new = {(t, label): why for t, _, label, why in p.hand[::-1] if (t, label) not in done}
        if new.keys() <= skip.keys():
            break
        skip = new | skip
    return p


def overlap(p):
    """Parts that would lie in each other. Then this place is no good at all."""
    names = [n for n in p.size]
    body = {n: cc.piece(n, p.size[n], np.zeros(3)) for n in names}
    lo, hi = (np.array([getattr(body[n], k) for n in names]) for k in ('lo', 'hi'))
    edge = np.array([[XL - WIDE, 80, P - 9], [XL + WIDE, 770, TIP - 0.2]])
    for n, u, v in zip(names, lo, hi):
        if n != 'tray' and ((u < edge[0] - 0.05).any() or (v > edge[1] + 0.05).any()):
            return f'{n} does not lie on the tray'
    for i, j in cc.pairs(lo, hi, lo, hi):
        if i < j and not cell_may(names[i], names[j]):
            q = cc.clash(body[names[i]], (cc.I3, np.zeros(3)), body[names[j]], (cc.I3, np.zeros(3)))
            if q is not None:
                return f'{names[i]} lies in {names[j]}'
    return ''


def cell_may(a, b):
    own = ('screw', 'motor', 'pulley shaft', 'coupling', 'unit', 'block', 'stub of a rail')
    root = lambda n: re.sub(r'( [A-Z])?( 2)?$', '', n)  # noqa: E731
    a, b = root(a), root(b)
    if a.startswith('nest') and b.startswith('nest'):
        return a == b or {a, b} == {'nest of the motor', 'nest of the fixed block'}
    return {a, b} <= {*own, 'motor plate'} and 'screw' not in (a, b) or 'pulley shaft' in (a, b) or QUICK.fine(a, b)


SECONDS = dict(line.split('=') for line in ())
QUICK = MODEL = None


def init():
    global QUICK, MODEL
    QUICK, MODEL = Quick(), Models()
    SECONDS.update({r['name']: float(r['value']) for r in rows('Axis/inputs/process.csv') if r['name'].endswith('_s')})


def seconds(p):
    t = {'rail screw': 'rail_screw_s', 'screw': 'screw_s', 'push': 'push_s', 'clamp': 'clamp_s', 'map': 'map_s', 'run': 'runin_s', 'nut': 'screw_s'}  # fmt: skip
    n = Counter(k for _, _, _, k in p.done)
    return SECONDS['tray_s'] + SECONDS['look_s'] + sum(v * SECONDS[t[k]] for k, v in n.items()) + 2 * SECONDS['bit_s'] * (n['nut'] > 0)  # fmt: skip


def cost(trays):
    """Steps for people weigh most, then trays."""
    return sum(len(p.hand) for p in trays) * 10 + len(trays) * 15


def search(a, quick, only=None):
    """All stations on one tray if that costs no more work by hand, otherwise two or more trays."""
    todo = stations(a)
    known = {}

    def best(group):
        if group in known:
            return known[group]
        found = None
        lists = []
        for s in group:
            t = TRY[s]
            if s == 'rail' and 'bracket' in a:
                t = [w | {'at': at} for w in t[:3] for at in BRACKET]
            lists.append(t)
        tries = 0
        for w in sorted(itertools.product(*[range(len(t)) for t in lists]), key=sum):
            places = [(s, t[i]) for s, t, i in zip(group, lists, w)]
            tries += 1
            if tries > 60:
                break
            p = first(a, places)
            if p is None:
                continue
            score = cost([p])
            if found is None or score < found[0]:
                found = score, p, places
                if score <= 15 + 10 * least(a, group):
                    break
        known[group] = found
        return found

    def first(a, places):
        p = build(a, 'tray', places, quick)
        return None if overlap(p) else p

    options = []
    for split in partitions(todo):
        got = [best(tuple(g)) for g in split]
        if all(got):
            options.append((sum(g[0] for g in got), len(split), got))
            if len(split) == 1 and options[0][0] <= 15 + 10 * least(a, todo):
                break
    if not options:
        raise RuntimeError(f'no place for {a["key"]}')
    return min(options, key=lambda q: q[:2])[2]


def least(a, group):
    """Steps that stay with people wherever the parts lie: no other place has to be tried for them."""
    n = 0
    if 'drive' in group and not a['folded']:
        n += 9
    if 'unit' in group:
        n += (1 if a['folded'] else 4) + (3 if a['lies'] else 0)
    if 'motor' in a and a['motor'][2] >= 5 and ({'drive', 'unit', 'gear'} & {*group}) and a.get('folded', True):
        n += 4
    if 'second rail' in group:
        n += 1
    return n


def partitions(todo):
    yield [todo]
    if len(todo) == 2:
        yield [[todo[0]], [todo[1]]]
    elif len(todo) == 3:
        yield [todo[:2], todo[2:]]
        yield [todo[:1], todo[1:]]
        yield [[t] for t in todo]
    elif len(todo) == 4:
        yield [todo[:2], todo[2:]]
        yield [[t] for t in todo]


# --- prints: neighbouring nests become one body with a foot plate, two dowels and two screws


def low_parts(lies):
    """What hangs lower than a foot plate: x0, x1, y0, y1."""
    out = []
    for _, bodies in lies:
        for q in bodies.split('|'):
            v = [float(k) for k in q.split(' ')[1:7]]
            if q.startswith('box') and v[2] < P + FOOT - 0.01:
                out.append([v[0] - XL, v[3] - XL, v[1], v[4], v[2]])
    return out


def prints(p):
    bodies, low_ = [], low_parts(lies(p))
    for q in p.nests:
        b = np.array(q['boxes'])
        x0, x1, y0, y1 = b[:, 0].min(), b[:, 1].max(), b[:, 2].min(), b[:, 3].max()
        bodies.append([[q['holds']], [x0 - XL, x1 - XL, y0, y1], [*q['boxes']]])

    def join(bodies, i, j):
        """The bodies with these two as one, or nothing: the printer is too small, or a part hangs in the way of the foot."""
        group = {i, j}
        while True:  # whatever lies between the two comes along
            u = [f(bodies[k][1][n] for k in group) for n, f in enumerate((min, max, min, max))]
            more = {k for k, q in enumerate(bodies) if u[0] < q[1][1] and q[1][0] < u[1] and u[2] < q[1][3] and q[1][2] < u[3]}  # fmt: skip
            if more <= group:
                break
            group |= more
        low = [
            q for q in low_ if q[4] < P + THIN - 0.01 and u[0] < q[1] and q[0] < u[1] and u[2] < q[3] and q[2] < u[3]
        ]
        if u[1] - u[0] > PRINT or u[3] - u[2] > PRINT or low:
            return None
        one = [sum((bodies[k][0] for k in sorted(group)), []), u, sum((bodies[k][2] for k in sorted(group)), [])]
        return [q for k, q in enumerate(bodies) if k not in group] + [one]

    apart = lambda a, b: (max(a[0], b[0]) - min(a[1], b[1]), max(a[2], b[2]) - min(a[3], b[3]))  # noqa: E731
    near = lambda a, b: (lambda d: d[0] <= 7 and d[1] <= 60)(apart(a, b))  # noqa: E731
    while True:
        pairs = itertools.combinations(range(len(bodies)), 2)
        got = next((g for i, j in pairs if near(bodies[i][1], bodies[j][1]) and (g := join(bodies, i, j))), None)
        if got is None:  # a nest too crowded for its dowels goes with the next one
            feet, thin = settle(bodies, low_)
            weak = [i for i, u in enumerate(feet) if not holds(u)]
            far = lambda i, j: sum(max(0, v) for v in apart(bodies[i][1], bodies[j][1]))  # noqa: E731
            tries = sorted((far(i, j), i, j) for i in weak for j in range(len(bodies)) if j != i)
            got = next((g for _, i, j in tries if (g := join(bodies, i, j))), None)
        if got is None:
            break
        bodies = got
    out = []
    for (names, _, boxes), u, thick in zip(bodies, feet, thin):
        all_ = [*boxes, *((XL + v[0], XL + v[1], v[2], v[3], P, P + thick) for v in u)]
        pins, bolts = grid(u)
        out.append(dict(holds=[*dict.fromkeys(names)], area=u[0], feet=u, boxes=all_, thick=thick, pins=pins[:1] + pins[-1:] if len(pins) > 1 else pins, bolts=bolts[:1] + bolts[-1:] if len(bolts) > 1 else bolts, grams=volume(all_) * FILL * PETG))  # fmt: skip
    return out


def holds(areas):
    pins, bolts = grid(areas)
    return len(pins) >= 2 and len(bolts) >= 1


def settle(bodies, low):
    """The foot plate of each nest, as rectangles, and its thickness. What lies close over the tray leaves room for a thin plate only."""
    feet, thin = [[b[1]] for b in bodies], []
    for i, (_, area, boxes) in enumerate(bodies):
        most = min([FOOT] + [b[5] - P for b in boxes if b[4] <= P + 0.01])
        for thick in dict.fromkeys((most, min(most, THIN))):
            others = [u for j, q in enumerate(feet) if j != i for u in q] + [q[:4] for q in low if q[4] < P + thick - 0.01]  # fmt: skip
            feet[i] = [foot(area, others, PRINT)]
            if not holds(feet[i]):
                feet[i] = [area, *tongues(area, others, PRINT)]
            if holds(feet[i]):
                break
        thin.append(thick)
    return feet, thin


def grid(areas):
    pins, bolts = [], []
    for i, j in itertools.product(range(6), range(15)):
        x, y = FIRST_X + PITCH * i, FIRST_Y + PITCH * j
        if any(u[0] + 6 <= x <= u[1] - 6 and u[2] + 6 <= y <= u[3] - 6 for u in areas):
            (bolts if (i + j) % 2 else pins).append((x, y))
    return pins, bolts


def foot(area, others, most):
    """The foot plate grows until two dowels and one screw stand in it, away from the nests beside it."""
    best = area
    for step in range(1, 40):
        if len(grid([best])[0]) >= 2 and len(grid([best])[1]) >= 1:
            return best
        for k, d in ((0, -1), (1, 1), (2, -1), (3, 1)):
            u = list(best)
            u[k] += d * 3
            if (
                u[0] < -WIDE
                or u[1] > WIDE
                or u[2] < NEAR
                or u[3] > FAR + 10
                or u[1] - u[0] > most
                or u[3] - u[2] > most
            ):
                continue
            if not any(u[0] < o[1] + 1 and o[0] < u[1] + 1 and u[2] < o[3] + 1 and o[2] < u[3] + 1 for o in others):
                best = u
    return best


def tongues(area, others, most):
    """Strips of 14 mm from a crowded nest to the next free holes of the tray, straight or round one corner."""
    free = lambda u: -WIDE <= u[0] and u[1] <= WIDE and NEAR <= u[2] and u[3] <= FAR + 10 and not any(u[0] < o[1] + 1 and o[0] < u[1] + 1 and u[2] < o[3] + 1 and o[2] < u[3] + 1 for o in others)  # fmt: skip
    w, ways = 7.0, []
    for i, j in itertools.product(range(6), range(15)):
        x, y = FIRST_X + PITCH * i, FIRST_Y + PITCH * j
        ax, ay = (min(max(v, area[k] + w), area[k + 1] - w) if area[k + 1] - area[k] >= 2 * w else (area[k] + area[k + 1]) / 2 for v, k in ((x, 0), (y, 2)))  # fmt: skip
        leg = lambda x0, x1, y0, y1: [min(x0, x1) - w, max(x0, x1) + w, min(y0, y1) - w, max(y0, y1) + w]  # noqa: E731
        for path in ([leg(ax, x, ay, ay), leg(x, x, ay, y)], [leg(ax, ax, ay, y), leg(ax, x, y, y)]):
            path = [u for u in path if max(u[1] - u[0], u[3] - u[2]) > 2 * w + 0.1] or path[:1]
            if all(free(u) for u in path):
                ways.append((sum(u[1] - u[0] + u[3] - u[2] for u in path), (i + j) % 2, path))
    out = []
    for _, odd, path in sorted(ways, key=lambda q: q[0]):
        got = grid([area, *out])
        whole = [f(u[k] for u in (area, *out, *path)) for k, f in enumerate((min, max, min, max))]
        if whole[1] - whole[0] > most or whole[3] - whole[2] > most:
            continue
        if odd and not got[1] or not odd and len(got[0]) < 2:
            if len(grid([area, *out, *path])[odd]) > len(got[odd]):
                out += path
        if len(got[0]) >= 2 and got[1]:
            break
    return out


def volume(boxes):
    b = np.array(boxes)
    xs, ys, zs = (np.unique(b[:, k : k + 2]) for k in (0, 2, 4))
    mid = lambda v: (v[1:] + v[:-1]) / 2  # noqa: E731
    X, Y, Q = np.meshgrid(mid(xs), mid(ys), mid(zs), indexing='ij')
    inside = np.zeros(X.shape, bool)
    for q in b:
        inside |= (q[0] < X) & (X < q[1]) & (q[2] < Y) & (Y < q[3]) & (q[4] < Q) & (Q < q[5])
    size = np.diff(xs)[:, None, None] * np.diff(ys)[None, :, None] * np.diff(zs)[None, None, :]
    return float((inside * size).sum())


# --- all kinds


def double(a, quick):
    """Two units with their motor on the end lie side by side on one tray."""
    if stations(a) != ['unit'] or a['folded']:
        return None
    for x, y in ((-95, 45), (-90, 50), (-85, 60)):
        p = build(
            a, 'tray', [('unit', dict(xs=x, side=1, cx=0)), ('unit', dict(xs=y, side=1, cx=0))], quick, (' A', ' B')
        )
        if not overlap(p) and len(p.hand) == 2 * least(a, ['unit']):
            return p
    return None


def one_kind(job):
    """The best trays of a kind, then every axis of this kind on them with its own bracket."""
    n, keys, known = job
    models = [MODEL.axis(k) for k in keys]
    first = max(models, key=lambda a: ('bracket' in a, -keys.index(a['key'])))
    if known:
        got = [(0, build(first, 'tray', w, QUICK), w) for w in known]
    else:
        got = search(first, QUICK)
    two = double(first, QUICK)
    out = dict(kind=n, keys=keys, trays=[pack(p, places) for _, p, places in got], pair=two is not None, axes=[])
    for a in models:
        trays = []
        for _, p, places in got:
            trays.append(whole(a, places))
        out['axes'].append(dict(key=a['key'], bracket=a.get('bracket', {}).get('no', ''), done=[q for p in trays for q in p.done], hand=[q for p in trays for q in p.hand], s=round(sum(seconds(p) for p in trays))))  # fmt: skip
    return out


def whole(a, places):
    q = build(a, 'tray', places, QUICK)
    if overlap(q):  # its bracket does not fit where that of the first axis lay
        q = build({k: v for k, v in a.items() if k != 'bracket'}, 'tray', places, QUICK)
    return q


def lies(p):
    return [(n, r['bodies']) for n, r in p.size.items() if not n.startswith('nest of') and n != 'tray' and not n.startswith(STANDS)]  # fmt: skip


def pack(p, places):
    kg = sum(float(r['kg']) for n, r in p.size.items() if not n.startswith('nest of'))
    made = prints(p)
    return dict(kg=kg + sum(q['grams'] for q in made) / 1000, prints=made, lies=lies(p), done=p.done, hand=p.hand, s=seconds(p), places=places)  # fmt: skip


def kinds():
    """The kinds in a fixed order, each with its axes in the order of the line."""
    by = defaultdict(list)
    for key in MODEL.whole:
        by[MODEL.kind(key)].append(key)
    return [(n + 1, by[k]) for n, k in enumerate(sorted(by))]


def tables(all_):
    """What is written: kinds, nests, steps for people, axes."""
    K, N, H, A, forms = [], [], defaultdict(int), [], {}
    for r in all_:
        unit, _, lead, rail, motor, how = MODEL.kind(r['keys'][0])
        made = [q for t in r['trays'] for q in t['prints']]
        K.append(dict(kind=r['kind'], axes=len(r['keys']), first=r['keys'][0][0], unit=unit, lead=lead, rail_mm=rail, motor=motor, arrangement=MODEL.stage[r['keys'][0]]['arrangement'], trays=len(r['trays']), two_on_a_tray='yes' if r['pair'] else 'no', nests=len(made), grams=round(sum(q['grams'] for q in made)), steps_cell=sum(len(t['done']) for t in r['trays']), steps_people=sum(len(t['hand']) for t in r['trays']), seconds=round(sum(t['s'] for t in r['trays'])), heaviest_kg=round(max(t['kg'] for t in r['trays']), 1)))  # fmt: skip
        for i, t in enumerate(r['trays'], 1):
            for j, q in enumerate(t['prints']):
                a = q['area']
                same = forms.setdefault(form(q), f'{r["kind"]}-{i}{chr(65 + j)}')
                top = max(b[5] for b in q['boxes'])
                N.append(dict(kind=r['kind'], tray=i, nest=f'{r["kind"]}-{i}{chr(65 + j)}', same_as=same, holds=' + '.join(q['holds']), x0=round(a[0], 2), x1=round(a[1], 2), y0=round(a[2], 2), y1=round(a[3], 2), high=round(top - P, 2), foot=round(q['thick'], 2), grams=round(q['grams'], 1), dowels=' | '.join(f'{x:g} {y:g}' for x, y in q['pins']), screws=' | '.join(f'{x:g} {y:g}' for x, y in q['bolts'])))  # fmt: skip
        for a in r['axes']:
            n = Counter((s, label, why) for _, s, label, why in a['hand'])
            for k, v in n.items():
                H[(r['kind'], *k)] += v
            q = Counter(label for _, _, label, _ in a['done'])
            got = 'cell' if q['bracket onto the block'] else 'people' if a['bracket'] else 'none'
            A.append(dict(axis=a['key'][0], item=a['key'][1], kind=r['kind'], bracket=a['bracket'], bracket_by=got, steps_cell=len(a['done']), steps_people=len(a['hand']), seconds=a['s']))  # fmt: skip
    return K, N, [dict(kind=k, station=s, step=label, times=v, why=w) for (k, s, label, w), v in sorted(H.items())], sorted(A, key=lambda q: (q['axis'], q['item']))  # fmt: skip


def form(q):
    """Two nests with the same form need one print: its boxes, counted from its first dowel."""
    x, y = (q['pins'] or [(q['area'][0], q['area'][2])])[0]
    return tuple(sorted(tuple(np.round(np.array(b) - [XL + x, XL + x, y, y, P, P], 1)) for b in q['boxes']))


PLACES = HERE / 'data/places.json'
FILES = {
    'kinds': 'data/kinds.csv',
    'nests': 'data/nests.csv',
    'by_hand': 'data/by_hand.csv',
    'axes': 'data/axis_trays.csv',
}


def text(out):
    q = [','.join(out[0])]
    for r in out:
        q.append(','.join(f'"{v}"' if any(c in str(v) for c in ',"') else str(v) for v in r.values()))
    return '\n'.join(q) + '\n'


def draw(all_, stamp):
    """One page for each tray: plan, nests with their numbers, and what a person does."""
    import matplotlib

    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Rectangle

    ways = {'x': (1, 2, 0), 'y': (0, 2, 1), 'z': (0, 1, 2)}
    with PdfPages(HERE / 'build/nests.pdf', metadata={'CreationDate': None, 'Keywords': stamp, 'Title': 'Nests of the axis cell'}) as pdf:  # fmt: skip
        for r in all_:
            unit, _, lead, rail, motor, _ = MODEL.kind(r['keys'][0])
            how = MODEL.stage[r['keys'][0]]['arrangement']
            for i, t in enumerate(r['trays'], 1):
                f = plt.figure(figsize=(16.54, 11.69))
                a = f.add_axes([0.02, 0.36, 0.96, 0.57])
                a.set_xlim(70, 780)
                a.set_ylim(-155, 155)
                a.set_aspect('equal')
                a.axis('off')
                a.add_patch(Rectangle((80, -150), 690, 300, fill=False, lw=1))
                for m, n in itertools.product(range(6), range(15)):
                    x, y = FIRST_X + PITCH * m, FIRST_Y + PITCH * n
                    a.plot([y], [-x], marker='x' if (m + n) % 2 else 'o', ms=2.5, color='0.75', mfc='none', lw=0)
                for j, q in enumerate(t['prints']):
                    for u in q['feet'][::-1]:
                        a.add_patch(Rectangle((u[2], -u[1]), u[3] - u[2], u[1] - u[0], fc='#dce9f7', ec='#2b5d8c', lw=0.8))  # fmt: skip
                    for b in q['boxes'][: -len(q['feet'])]:
                        a.add_patch(Rectangle((b[2], XL - b[1]), b[3] - b[2], b[1] - b[0], fc='#a9c8e8' if b[4] < P + 1 else '#5f93c4', ec='#2b5d8c', lw=0.4))  # fmt: skip
                    a.text((u[2] + u[3]) / 2, -u[1] - 1, f'{r["kind"]}-{i}{chr(65 + j)}', fontsize=7, color='#17406a', ha='center', va='top')  # fmt: skip
                    a.plot([y for _, y in q['pins']], [-x for x, _ in q['pins']], 'o', ms=5, color='#17406a')
                    a.plot([y for _, y in q['bolts']], [-x for x, _ in q['bolts']], 'x', ms=5, color='#b02020')
                for name, bodies in t['lies']:
                    b = np.array([outline(s, ways) for s in bodies.split('|')])
                    for c in b:
                        a.add_patch(
                            Rectangle((c[1], XL - c[2]), c[3] - c[1], c[2] - c[0], fill=False, ec='0.25', lw=0.5)
                        )
                    a.text((b[:, 1].min() + b[:, 3].max()) / 2, XL - (b[:, 0].min() + b[:, 2].max()) / 2, name, fontsize=5, ha='center', va='center', rotation=0 if b[:, 3].max() - b[:, 1].min() > 30 else 90)  # fmt: skip
                a.annotate('', (72, 60), (72, -60), arrowprops=dict(arrowstyle='-'))
                f.text(0.03, 0.955, f'Kind {r["kind"]}, tray {i} of {len(r["trays"])}: {unit}, lead {lead or "none"}, rail {rail} mm, {motor or "no motor"}, {how}', fontsize=13, weight='bold')  # fmt: skip
                f.text(0.03, 0.937, f'For {len(r["keys"])} axes: ' + ', '.join(k[0] for k in r['keys'][:9]) + (' and others' if len(r['keys']) > 9 else '') + '. Seen from above, the lift is on the left. Heights over the tray.', fontsize=8)  # fmt: skip
                lines = ['nest      holds                                               x from  to       y from  to      high  grams  seats at height']  # fmt: skip
                for j, q in enumerate(t['prints']):
                    u, z = q['area'], sorted(
                        {round(b[5] - P, 2) for b in q['boxes'][: -len(q['feet'])] if b[4] < P + 1}
                    )
                    lines.append(f'{r["kind"]}-{i}{chr(65 + j):8}{" + ".join(q["holds"])[:50]:51}{u[0]:8.1f}{u[1]:7.1f}{u[2]:9.1f}{u[3]:7.1f}{max(b[5] for b in q["boxes"]) - P:8.1f}{q["grams"]:7.0f}  {" ".join(f"{v:g}" for v in z)}')  # fmt: skip
                f.text(0.03, 0.345, '\n'.join(lines), fontsize=7, family='monospace', va='top')
                why = Counter((label, w) for _, _, label, w in t['hand'])
                f.text(0.62, 0.345, '\n'.join([f'The cell: {len(t["done"])} steps in {t["s"] / 60:.0f} min. A person: {len(t["hand"])} steps', *[f'{v} x {label}: {w}'[:118] for (label, w), v in why.items()][:22]]), fontsize=6.5, va='top')  # fmt: skip
                f.text(0.03, 0.02, 'Printed in PETG, three walls, a quarter filled. Dot: hole 6 mm for a dowel 6 x 10 pressed into the nest, 5 mm deep in the tray. Cross: screw M4x10 from above. The walls stand 0.15 mm beside the part. Written by src/nests.py. Calculated, not built.', fontsize=7)  # fmt: skip
                pdf.savefig(f)
                plt.close(f)


def outline(s, ways):
    """x0, y0, x1, y1 of a solid that is written as text."""
    q = s.split(' ')
    v = [float(x) for x in q[1:7]]
    if q[0] == 'box':
        return v[0], v[1], v[3], v[4]
    r = float(q[7])
    flat = [abs(v[k + 3] - v[k]) > 1e-6 for k in range(3)]
    return tuple(min(v[k], v[k + 3]) - (0 if flat[k] else r) for k in (0, 1)) + tuple(max(v[k], v[k + 3]) + (0 if flat[k] else r) for k in (0, 1))  # fmt: skip


def run(again=False):
    """again: the stations stay where the last search put them, that takes a minute and not ten."""
    init()
    old = json.loads(PLACES.read_text()) if again and PLACES.exists() else {}
    jobs = [(n, k, [[tuple(w) for w in t] for t in old.get(name(k[0]), [])]) for n, k in kinds()]
    with cf.ProcessPoolExecutor(WORKERS, initializer=init) as ex:
        return sorted(ex.map(one_kind, sorted(jobs, key=lambda q: -len(q[1]))), key=lambda r: r['kind'])


def name(key):
    return ' '.join(str(v) for v in MODEL.kind(key))


def stamp(texts):
    import hashlib

    return hashlib.sha256(''.join(texts.values()).encode()).hexdigest()[:16]


def summary(K, N, A):
    n = sum(r['axes'] for r in K)
    trays = sum(r['axes'] * (0.5 if r['two_on_a_tray'] == 'yes' else r['trays']) for r in K)
    cell_, man = (sum(r[k] for r in A) for k in ('steps_cell', 'steps_people'))
    own = [r for r in N if r['nest'] == r['same_as']]
    print(f'{len(K)} kinds, {n} axes, {len(N)} nests, {len(own)} different ones, {sum(r["grams"] for r in own) / 1000:.1f} kg of PETG')  # fmt: skip
    print(f'{trays:.0f} trays for a line, {n / trays:.2f} axes on a tray. Steps: cell {cell_}, people {man}. Cell {sum(r["seconds"] for r in A) / 3600:.0f} h')  # fmt: skip
    print('brackets of the carriage:', dict(Counter(r['bracket_by'] for r in A)), 'heaviest tray', max(r['heaviest_kg'] for r in K), 'kg')  # fmt: skip


def main():
    all_ = run()
    out = dict(zip(FILES, tables(all_)))
    texts = {k: text(v) for k, v in out.items()}
    (HERE / 'build').mkdir(exist_ok=True)
    for k, file in FILES.items():
        (HERE / file).write_text(texts[k], encoding='utf-8', newline='\n')
    PLACES.write_text(json.dumps({name(r['keys'][0]): [t['places'] for t in r['trays']] for r in all_}, indent=0), encoding='utf-8', newline='\n')  # fmt: skip
    draw(all_, stamp(texts))
    summary(out['kinds'], out['nests'], out['axes'])
    return bool(faults(all_))


def faults(all_):
    """What a nest may not have: too large for the printer, no hold in the tray, a tray that is too heavy."""
    out = []
    for r in all_:
        for i, t in enumerate(r['trays'], 1):
            if t['kg'] > KG_MOST:
                out.append(f'kind {r["kind"]} tray {i}: {t["kg"]:.1f} kg')
            for q in t['prints']:
                u = [f(v[k] for v in q['feet']) for k, f in enumerate((min, max, min, max))]
                if u[1] - u[0] > PRINT + 0.1 or u[3] - u[2] > PRINT + 0.1:
                    out.append(f'kind {r["kind"]} tray {i}: {q["holds"]} is larger than the printer')
                if len(q['pins']) < 2 or not q['bolts']:
                    out.append(f'kind {r["kind"]} tray {i}: {q["holds"]} has {len(q["pins"])} dowels and {len(q["bolts"])} screws')  # fmt: skip
                for u, v in itertools.product(q['feet'], low_parts(t['lies'])):
                    if min(u[1], v[1]) - max(u[0], v[0]) > 0.1 and min(u[3], v[3]) - max(u[2], v[2]) > 0.1 and v[4] < P + q['thick'] - 0.01:  # fmt: skip
                        out.append(f'kind {r["kind"]} tray {i}: the foot of {q["holds"]} lies in a part')
            for (m, U), (n, V) in itertools.combinations(enumerate(q['feet'] for q in t['prints']), 2):
                if any(min(a[1], b[1]) - max(a[0], b[0]) > 0.1 and min(a[3], b[3]) - max(a[2], b[2]) > 0.1 for a, b in itertools.product(U, V)):  # fmt: skip
                    out.append(f'kind {r["kind"]} tray {i}: nests {chr(65 + m)} and {chr(65 + n)} lie in each other')
    for f in out:
        print(f)
    print(len(out), 'faults of nests')
    return out


def check():
    all_ = run(True)
    texts = {k: text(v) for k, v in zip(FILES, tables(all_))}
    old = [f for k, f in FILES.items() if not (HERE / f).exists() or (HERE / f).read_text(encoding='utf-8') != texts[k]]  # fmt: skip
    pdf = HERE / 'build/nests.pdf'
    if not pdf.exists() or stamp(texts).encode() not in pdf.read_bytes():
        old.append('build/nests.pdf')
    print('files of the nests that are old:', ', '.join(old) or 'none')
    return bool(faults(all_)) or bool(old)


# --- planted faults, and axes that nobody chose before


def strange(rng):
    """An axis out of the hat, within what the parts allow."""
    size = rng.choice(['MGN9C', 'MGN9H', 'MGN12C', 'MGN12H', 'MGN15C'])
    L = round(rng.uniform(80, 560), 1)
    ten = rng.random() < 0.4
    q = OWN['10' if ten else '8']
    kw = rng.random() < 0.2
    folded = rng.random() < 0.6
    wide = 40 if ten else rng.choice([28, 31])
    motor = MOTOR['400W' if kw else '100W']
    pitch = BLOCK[size][5]
    a = dict(key=('strange', ''), unit='rail and screw', along=1, brake=False, motor=motor, motor_long=rng.choice([97.0, 129.0]) + 60 * kw)  # fmt: skip
    a['rail'] = dict(size=size, long=L, n=int((L - 10) // pitch) + 1, pitch=pitch, first=5.0, count=1, blocks=1)
    a['spacing'] = float(math.ceil(motor[0] / 2 + wide / 2 + rng.uniform(3, 14)))
    a['folded'], a['lies'] = folded, False
    a['screw'] = dict(q, wide=wide, long=min(L + rng.uniform(10, 40), 470.0), circle=q['D'] / 2 + 2.7, turn=0.0, free=L > 150, r=(5 if ten else 4) - 0.2)  # fmt: skip
    w, l, h = rng.uniform(22, 70), rng.uniform(30, 80), rng.uniform(8, 30)  # noqa: E741
    u, v, M = {'MGN9C': (10, 15, 3), 'MGN9H': (16, 15, 3), 'MGN12C': (15, 20, 3), 'MGN12H': (20, 20, 3), 'MGN15C': (20, 25, 3)}[size]  # fmt: skip
    w = max(w, v + 7)
    a['bracket'] = dict(no='', boxes=[(np.array([-w / 2, -l / 2, 0.0]), np.array([w / 2, l / 2, h]))], holes=[(x * v / 2, y * u / 2, min(8.0, h), M) for x in (-1, 1) for y in (-1, 1)])  # fmt: skip
    return a


def test():
    init()
    got = []

    def plant(name, seen):
        got.append(bool(seen))
        print('noticed' if seen else 'NOT NOTICED', name)

    good = MODEL.axis(('A-Datum-press/Y2', 'Linear motor'))
    rail = [('rail', TRY['rail'][0] | {'at': BRACKET[0]})]
    base = build(good, 'tray', rail, QUICK)
    assert not base.hand and not overlap(base), base.hand
    a = copy.deepcopy(good)
    a['bracket']['boxes'] = [(u * [4.6, 1, 1], v * [4.6, 1, 1]) for u, v in a['bracket']['boxes']]
    plant('a bracket wider than the jaws', build(a, 'tray', rail, QUICK).hand)
    a = copy.deepcopy(good)
    a['bracket']['boxes'][0][1][2] += 30
    plant('a bracket higher than the tools', build(a, 'tray', rail, QUICK).hand)
    a = copy.deepcopy(good)
    p = build(a, 'tray', [('rail', TRY['rail'][0] | {'at': (-91, 430)})], QUICK)
    plant('a bracket in the way of the jaws at the rail', p.hand or overlap(p))
    a = copy.deepcopy(good)
    a['rail'].update(long=655.0, n=33)
    plant(
        'a rail that is longer than the tray allows',
        build(a, 'tray', rail, QUICK).hand or overlap(build(a, 'tray', rail, QUICK)),
    )
    short = MODEL.axis(next(k for k in MODEL.whole if MODEL.kind(k)[0] == 'rail and screw' and 'folded' in MODEL.kind(k)[5] and 80 < MODEL.kind(k)[3] < 180 and '100W' in MODEL.kind(k)[4]))  # fmt: skip
    place = [('drive', TRY['drive'][3])]
    p = build(short, 'tray', place, QUICK)
    assert not overlap(p) and len(p.done) > 12, p.hand
    a = copy.deepcopy(short)
    a['spacing'] -= 9
    plant('a motor that lies in the block', overlap(build(a, 'tray', place, QUICK)))
    a = copy.deepcopy(short)
    a['motor'] = (*a['motor'][:2], 5, a['motor'][3])
    plant('screws M5 at the motor', any('M5' in h[3] for h in build(a, 'tray', place, QUICK).hand))
    a = copy.deepcopy(short)
    a['screw']['pair'] += 14
    plant('bearings that are longer than the way to the block', build(a, 'tray', place, QUICK).hand)
    plant('a comb in the way of the lying driver', len(build(short, 'tray', [('drive', TRY['drive'][3] | {'cx': 0})], QUICK).hand) > len(p.hand))  # fmt: skip
    high = Tray.seat

    def wall(s, holds, *q, **k):
        high(s, holds, *q, **k)
        if holds == 'fixed block' and s.laying:
            b = s.nests[-1]['boxes'][1]
            s.put('wall', [box(b[0], b[1], b[2] - 30, b[2] - 10, P, 2475)], 0.01)

    Tray.seat = wall
    plant('a wall of a nest where the motor plate goes', len(build(short, 'tray', place, QUICK).hand) > len(p.hand))
    Tray.seat = high
    q = pack(p, place)
    big = copy.deepcopy(q)
    big['prints'][0]['area'][3] = big['prints'][0]['area'][2] + 260
    loose = copy.deepcopy(q)
    loose['prints'][0]['pins'] = loose['prints'][0]['pins'][:1]
    heavy = q | dict(kg=15.4)
    same = copy.deepcopy(q)
    same['prints'].append(copy.deepcopy(same['prints'][0]))
    for name, t in (('a nest that is larger than the printer', big), ('a nest with one dowel', loose), ('a tray that is too heavy', heavy), ('two nests in the same place', same)):  # fmt: skip
        plant(name, faults([dict(kind=0, trays=[t])]))
    assert not faults([dict(kind=0, trays=[q])])
    print(f'{sum(got)} of {len(got)} planted faults noticed')
    if '--faults' in sys.argv:
        return not all(got)
    rng, fine = random.Random(20261229), 0
    for n in range(10):
        a = strange(rng)
        trays = search(a, QUICK)
        bad = faults([dict(kind=f'strange {n + 1}', trays=[pack(p, w) for _, p, w in trays])]) + [f for _, p, _ in trays if (f := overlap(p))]  # fmt: skip
        fine += not bad
        print(f'axis {n + 1}: {a["rail"]["size"]} {a["rail"]["long"]:.0f} mm, motor {a["motor"][0]:.0f} mm {"beside it" if a["folded"] else "on the end"}: {len(trays)} trays, cell {sum(len(p.done) for _, p, _ in trays)}, people {sum(len(p.hand) for _, p, _ in trays)}')  # fmt: skip
    print(f'{fine} of 10 axes that nobody chose before got nests and moves')
    return not all(got) or fine < 10


def full(which):
    """The trays in the whole cell with all its parts: of one kind, of a strange axis (s1 to s10), or of every axis of the line (all)."""
    init()
    if which.startswith('s'):
        rng = random.Random(20261229)
        a = [strange(rng) for _ in range(10)][int(which[1:]) - 1]
        jobs = [(which, i, p.rows, p.sizes) for i, (_, p, _) in enumerate(search(a, QUICK), 1)]
    else:
        old, jobs, seen = json.loads(PLACES.read_text()), [], set()
        for n, keys in kinds():
            for key in keys if which in ('all', str(n)) else []:
                for i, w in enumerate(old[name(keys[0])], 1):
                    p = whole(MODEL.axis(key), [tuple(q) for q in w])
                    if (
                        n,
                        i,
                        text(p.rows),
                        text(p.sizes),
                    ) not in seen:  # brackets make the difference between two axes of a kind
                        seen.add((n, i, text(p.rows), text(p.sizes)))
                        jobs.append((f'kind {n} {key[0]}', i, p.rows, p.sizes))
    with cf.ProcessPoolExecutor(min(3, WORKERS)) as ex:
        bad = sum(ex.map(one_full, jobs))
    print(f'{len(jobs)} trays in the whole cell, {bad} with a fault')
    return bool(bad)


def one_full(job):
    which, i, moves, sizes = job
    read = cc.rows
    mine = {'data/moves.csv': [{k: str(v) for k, v in r.items()} for r in moves], 'data/pieces.csv': sizes, 'data/busy.csv': []}  # fmt: skip
    cc.rows = lambda name, file: mine[file] if name == 'Axis' and file in mine else read(name, file)
    r = cc.Play(cc.Cell('Axis'), 'tray', False)
    cc.rows = read
    bad = len(r.hits) + len(r.beyond) + len(r.empty)
    print(f'{which} tray {i}: {len(moves)} moves, {r.poses} places, {len(r.hits)} hits, {len(r.beyond)} beyond the end, {len(r.empty)} empty grips', *[*(f'{k} {v}' for k, v in r.hits.items()), *r.beyond, *r.empty][:8], sep='\n   ', flush=True)  # fmt: skip
    return bad > 0


def stl(which, folder):
    init()
    keys, old = dict(kinds())[int(which)], json.loads(PLACES.read_text())
    r = one_kind(
        (int(which), keys, [[tuple(w) for w in t] for t in old[name(keys[0])]])
    )  # the same places as on the drawing
    to = pathlib.Path(folder)
    to.mkdir(parents=True, exist_ok=True)
    for i, t in enumerate(r['trays'], 1):
        for j, q in enumerate(t['prints']):
            f = to / f'{which}-{i}{chr(65 + j)}.stl'
            f.write_bytes(solid(q))
            print(f)


def solid(q):
    """The outside of all boxes together, as triangles. Holes for dowels (6 mm) and screws (4.4 mm, head 8 mm) are drilled after printing."""
    b = np.array(q['boxes']) - [XL, XL, 0, 0, P, P]
    xs, ys, zs = (np.unique(np.round(b[:, k : k + 2], 3)) for k in (0, 2, 4))
    full_ = np.zeros((len(xs) + 1, len(ys) + 1, len(zs) + 1), bool)
    for v in np.round(b, 3):
        i, j, k = ((np.searchsorted(g, v[2 * n]) + 1, np.searchsorted(g, v[2 * n + 1]) + 1) for n, g in enumerate((xs, ys, zs)))  # fmt: skip
        full_[i[0] : i[1], j[0] : j[1], k[0] : k[1]] = True
    grid_, tri = (xs, ys, zs), []
    for d in range(3):
        u, v = (d + 1) % 3, (d + 2) % 3
        step = np.diff(full_.astype(int), axis=d)
        for at in np.argwhere(step):
            c = np.zeros((4, 3))
            c[:, d] = grid_[d][at[d]]
            c[:, u] = grid_[u][[at[u] - 1, at[u], at[u], at[u] - 1]]
            c[:, v] = grid_[v][[at[v] - 1, at[v] - 1, at[v], at[v]]]
            if step[tuple(at)] > 0:
                c = c[::-1]
            tri += [(c[0], c[1], c[2]), (c[0], c[2], c[3])]
    out = [b'nest'.ljust(80), struct.pack('<I', len(tri))]
    for t in tri:
        out.append(struct.pack('<12fH', 0, 0, 0, *np.concatenate(t), 0))
    return b''.join(out)


if __name__ == '__main__':
    if '--full' in sys.argv:
        sys.exit(full(sys.argv[sys.argv.index('--full') + 1]))
    if '--stl' in sys.argv:
        sys.exit(stl(*sys.argv[sys.argv.index('--stl') + 1 :][:2]))
    sys.exit(test() if '--test' in sys.argv else check() if '--check' in sys.argv else main())
