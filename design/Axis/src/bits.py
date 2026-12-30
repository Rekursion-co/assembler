"""Plays the change of a bit at the rack on the table, for each of its five places, with a full tray beside it.

python design/Axis/src/bits.py [--check | --test]. It writes nothing.
In the lists of moves the bit stays in its driver, so bit and latch may touch there. That hid a latch in which no bit could have come up.
Here nothing may touch: a bit has to come in and out of its keyhole freely, and the latch has to hold it back when the driver goes up. --test plants faults.
"""

import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HOME / 'src'), str(HOME.parent / 'src')]
import lists  # noqa: E402  first, because cell.py puts the folder of the motor cell before its own
import cellclash as cc  # noqa: E402
import program as pr  # noqa: E402
from cell import BIT_LOW, BIT_OUT, BITS, XL  # noqa: E402

H = 'bits'  # name of the program and of its station
STEP = 1.0  # mm between two positions: the keyhole is only 13 mm long
PLACES = 5


def standing(n, bits, change=None):
    """The cell with this place of the rack empty. No touch is allowed between a bit in the driver and the rack."""
    c = lists.bare()
    c.may = [q for q in c.may if not any(t.startswith('=Upright bit') for t in q)]
    y = BITS[1] + n * BITS[2]
    here = lambda b: b.name.startswith(('Spare bit', 'Bit collar')) and abs((b.lo + b.hi)[1] / 2 - y) < 1  # noqa: E731
    gone = () if bits else ('Upright bit', 'Upright bit collar')
    c.parts = [b for b in c.parts if not here(b) and b.name not in gone]
    if change:
        change(c)
    return c


def play(n, rows, bits=True, change=None):
    """What meets while the driver does this. rows(p, x, y) adds the moves to the program p."""
    p = lists.Listed(H)
    p.do('home', H, {'X': 0.0, 'Y': 0.0})
    lists.beside(p, 0)  # a full tray in the first place, that is the one beside the rack
    rows(p, BITS[0] - XL, BITS[1] + n * BITS[2])
    old, cc.STEP = cc.STEP, STEP
    try:
        q = cc.Play(standing(n, bits, change), H, False, lists.moves(p), [{k: str(v) for k, v in r.items()} for r in p.sizes])  # fmt: skip
    finally:
        cc.STEP = old
    return [f'{k} ({v})' for k, v in q.hits.items()] + sorted(q.beyond), q.poses


def way(p, x, y, aside=0.0, out=BIT_OUT, low=0.0):
    """Down beside the narrow end and into it, as Program.bit() does. The way out is the same one backwards."""
    p.go(pr.AT_RACK[0], H, 'Upright', x + aside, y - out)
    p.down('bit down beside its latch', H, 'Upright', BIT_LOW + low)
    p.go(pr.AT_RACK[1], H, 'Upright', x, y)


def leaves(p, x, y):
    way(p, x, y)
    p.up('Upright', H)


def takes(p, x, y):
    p.go(pr.AT_RACK[2], H, 'Upright', x, y)
    p.down('takes the bit', H, 'Upright', BIT_LOW)


def same():
    """Program.bit() has to go the way that is played here."""
    a, b = lists.Listed(H), lists.Listed(H)
    a.bit('Upright', H, leave=1, take=3)
    x, y = BITS[0] - XL, [BITS[1] + n * BITS[2] for n in (1, 3)]
    leaves(b, x, y[0])
    takes(b, x, y[1])
    b.go(pr.AT_RACK[3], H, 'Upright', x, y[1] - BIT_OUT)
    b.up('Upright', H)
    return [f'the program goes {q["what"]} {q["to"]}, played is {r["what"]} {r["to"]}' for q, r in zip(a.rows, b.rows, strict=True) if (q['what'], q['to']) != (r['what'], r['to'])]  # fmt: skip


def faults(places=range(PLACES), rows=way, change=None):
    bad, poses = [], 0
    for n in places:
        for name, moves, bits in (('bit goes in', rows, True), ('empty driver goes up', takes, False)):
            hits, k = play(n, moves, bits, change)
            bad += [f'place {n + 1}, {name}: {t}' for t in hits]
            poses += k
        held, k = play(n, leaves, True, change)
        poses += k
        if not any('Bit latch' in t and 'Upright bit' in t for t in held):
            bad.append(f'place {n + 1}: the latch does not hold the bit back')
    return bad, poses


def test():
    def move(name, by):
        def f(c):
            b = next((b for b in c.parts if b.name == name), None)
            if not b:  # the empty driver has no bit
                return
            for q in (*b.add, *b.cut):
                q.a, q.b, q.lo, q.hi = q.a + by, q.b + by, q.lo + by, q.hi + by
            b.__init__(b.name, b.group, b.add, b.cut)  # it also keeps the ends of each of its shapes

        return f

    def wide(c):  # the whole slot is as wide as the pocket below the fingers
        b = next(b for b in c.parts if b.name == 'Bit latch')
        for q in b.cut:
            if q.rod:
                q.r = max(q.r, 6.5)
            else:
                q.a[0], q.b[0] = q.a[0] - 2.6, q.b[0] + 2.6

    F = [
        ('the driver comes out 12 mm to the right, beside a full tray', 'tray beside', dict(rows=lambda p, x, y: way(p, x, y, aside=12.0, out=0.0))),
        ('the way out is 3 mm too short', 'Bit latch', dict(rows=lambda p, x, y: way(p, x, y, out=BIT_OUT - 3))),
        ('the bit goes 5 mm too low', 'Bit rack', dict(rows=lambda p, x, y: way(p, x, y, low=-5.0))),
        ('a collar that sits 1 mm too high on its bit', 'Bit latch', dict(change=move('Upright bit collar', (0, 0, 1.0)))),
        ('a bit that stands 8 mm too near to the empty place', 'Spare bit', dict(change=move('Spare bit', (0, 8.0, 0)))),
        ('a latch without fingers', 'does not hold', dict(change=wide)),
    ]  # fmt: skip
    seen = []
    for name, word, more in F:
        bad, _ = faults([3], **more)
        found = [t for t in bad if word in t]
        seen.append(bool(found))
        print('noticed' if found else 'MISSED ', name, found[:1])
    print(f'planted faults noticed: {sum(seen)} of {len(seen)}')
    return not all(seen)


def main():
    bad, poses = faults()
    bad += same()
    for t in bad:
        print('   ', t)
    print(f'{PLACES} places for bits, {poses} positions, {len(bad)} faults')
    return bool(bad)


if __name__ == '__main__':
    sys.exit(test() if '--test' in sys.argv else main())
