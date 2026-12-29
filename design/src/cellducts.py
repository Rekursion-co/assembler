"""The way of the cables in a cell that has ducts behind its shelf, and the holes through which they go into the laser box.

Cables come up in the nearest riser, run along the back channel and leave it at its upper edge, as `laserbox.ducts` of verify counts them. Into the laser box they go through the cable gland and round
the lower edge of the light hood. To the parts in front of the box and on its roof they go over the roof. All places come from data/shapes.csv.
"""

import math

import celldevices

NEAR = 500  # mm between two devices of one station: their wires do not go back to the channel
USB = 5.0  # mm, usual cable of a camera
FEED = 'air hose of the cutting head'

apart = lambda a, b: sum(abs(p - q) for p, q in zip(a, b))
middle = lambda b: tuple((p + q) / 2 for p, q in zip(*b))


def thick(cores, mm2, screen):
    """Outside of a cable in mm. The same rule as in verify/src/models/laserbox.rs: cores with their skin in a bundle, round them a screen and a jacket."""
    if mm2 == 'cable':
        return USB
    core = math.sqrt(4 * mm2 / math.pi) * 1.13 + 0.9
    return core if cores < 2 else core * 1.2 * math.sqrt(cores) + 1.4 + (0.6 if screen else 0)


def read(cell):
    """The ducts of a cell, or None if it has none."""
    return Ducts(cell) if 'Back channel' in cell.box and 'Riser' in cell.box else None


class Chains:
    """The way of the cables in a machine that has its energy chains as parts, like the long mill: a motor on the bridge hangs on a cable that goes through the whole chain, wherever the bridge stands."""

    def __init__(s, cell):
        s.cell = cell
        s.group = {p['name']: p['group'] for p in cell.parts}
        s.on = {a['group']: a for a in cell.axes.values()}  # group -> the axis that carries it
        s.long = {p['name'].split()[0]: float(p['material'].split()[2]) * 1000 for p in cell.parts if p['material'].startswith('cable chain')}  # fmt: skip

    def carried(s, d, near):
        """Group of a device, or of the part beside it."""
        return next((s.group[n] for n in (d, near) if n in s.group), 'base')

    def way(s, p, q, group):
        """mm of cable from p, which stands still, to q on this group."""
        axes = []
        while group in s.on:
            axes.insert(0, s.on[group])
            group = s.on[group]['on']
        mm = 0
        for a in axes:
            i = max(range(3), key=lambda k: abs(float(a['way'].split()[k])))
            stroke = float(a['high']) - float(a['low'])
            if a['axis'] not in s.long:  # a loop beside the slide
                mm += stroke if a['kind'] == 'slide' else 0
                continue
            lo, hi = s.cell.box[a['axis'] + ' cable chain']
            fixed = [(b + c) / 2 for b, c in zip(lo, hi)]
            mm += apart(p, (*fixed[:2], lo[2])) + s.long[a['axis']]
            p = [*fixed[:2], hi[2]]
            p[i] = q[i]  # its other end moves with the slide
        return mm + apart(p, q)

    def bodies(s):
        """The first own part of each group that hangs on a chain. Rails and screws in grease are no earth."""
        return [next(p['name'] for p in s.cell.parts if p['group'] == s.on[g]['group'] and p['make'] in ('bar', 'mill') and float(p['kg']) > 10 and 'Foot' not in p['name']) for g in s.on if s.on[g]['axis'] in s.long]  # fmt: skip


def chains(cell):
    return Chains(cell) if any(p['material'].startswith('cable chain') for p in cell.parts) else None


class Ducts:
    def __init__(s, cell):
        b = s.box = cell.box
        s.name = cell.name
        s.risers = [b[n] for n in b if n == 'Riser' or n.startswith('Riser ')]
        s.channel = b['Back channel']
        s.level = sum(s.risers[0][i][2] for i in (0, 1)) / 2  # between the things below the shelf and those on it
        x = lambda n, i: b[n][i][0]
        y = lambda n, i: b[n][i][1]
        s.roof = b['Roof'][0][2]
        s.rooms = [  # the laser box and its corner in front of the door: x0, x1, y0, y1
            (x('West wall', 1), x('East wall', 0), y('Back wall', 1), y('Front wall', 0)),
            (x('Feed side wall', 1), x('Press side wall', 0), y('Front wall', 0), y('Door frame', 0)),
        ]
        s.gland = middle(b['Cable gland'])
        lo, hi = b['Light hood']
        s.mouth = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2])

    def inside(s, p):
        return s.level < p[2] < s.roof and any(a < p[0] < b and c < p[1] < d for a, b, c, d in s.rooms)

    def from_channel(s, p):
        """(x in the channel, mm from there to a device on the shelf)."""
        lo, hi = s.channel
        x, y, up = min(max(p[0], lo[0]), hi[0]), (lo[1] + hi[1]) / 2, hi[2]
        if s.inside(p):
            return x, apart((x, y, s.gland[2]), s.gland) + apart(s.gland, s.mouth) + apart(s.mouth, p)
        if p[0] < lo[0]:  # over the roof
            return x, apart((x, y, up), (p[0], p[1], s.roof)) + abs(s.roof - p[2])
        return x, apart((x, y, up), p)

    def way(s, p, q, below=False):
        """mm of cable between two points. below: p stands outside the cell, its cables come in under the shelf."""
        low = [below or p[2] < s.level, q[2] < s.level]
        if all(low) or not any(low) and apart(p, q) < NEAR:
            return apart(p, q)
        if not any(low):
            (a, m), (b, n) = s.from_channel(p), s.from_channel(q)
            return m + n + abs(a - b)
        if low[1]:
            p, q = q, p
        x, there = s.from_channel(q)
        lo, hi = min(s.risers, key=lambda r: abs(middle(r)[0] - x))
        foot = (middle((lo, hi))[0], middle((lo, hi))[1], lo[2])
        run = sum(s.channel[i][2] for i in (0, 1)) / 2
        return apart(p, foot) + run - lo[2] + abs(foot[0] - x) + there

    def holes(s):
        """(y, z, diameter) of every hole in the gland. A hole in its seam stands in both halves."""
        out = []
        for r in celldevices.rd(f'{s.name}/data/shapes.csv'):
            if r['what'] == 'cut' and r['name'].startswith('Cable gland'):
                h = (float(r['y0']), float(r['z0']), 2 * float(r['r']))
                out += [h] if h not in out else []
        return sorted(out, key=lambda h: (h[1], h[0]))

    def through(s, cables, point, hose):
        """Which cable takes which hole. cables: rows of cables.csv, point: place of a device. The thickest first, each into the smallest free hole that it fits."""
        want = [(hose, FEED, 'black, from the valve for the cutting air')]
        for r in cables:
            if s.inside(point(r['from'])) != s.inside(point(r['to'])):
                want.append((thick(r['cores'], r['mm2'], r['screen']), r['cable'], f'{r["cores"]} x {r["mm2"]} mm2' if r['mm2'] != 'cable' else 'USB'))  # fmt: skip
        free, out = s.holes(), []
        seam = s.box['Cable gland'][1][1]
        for d, name, what in sorted(want, key=lambda t: (-t[0], t[1])):
            fits = [h for h in free if h[2] >= d and (what != 'USB' or abs(h[0] - seam) < 0.1)]
            h = min(fits, key=lambda h: (h[2], h[1]), default=None)
            if h:
                free.remove(h)
            out.append(dict(cable=name, what=what, outside_mm=round(d, 1), hole_mm=round(h[2], 1) if h else 'none', y=h[0] if h else '', z=h[1] if h else '', half='seam' if h and abs(h[0] - seam) < 0.1 else 'first' if h else ''))  # fmt: skip
        out.sort(key=lambda r: (r['z'] == '', r['half'] == 'first', r['z'] or 0))
        return out, len(free)
