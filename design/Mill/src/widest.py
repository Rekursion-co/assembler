"""Does the spindle pass the widest tool in the next place of the disc? Plays the change and the measuring of every cutter with a probe in all the other places.

python design/Mill/src/widest.py [LongMill] [--test]. It writes nothing. LongMill: the same for its bridge, and its angle heads are taken out of their rack with a disc full of probes beside them.
moves.csv plays two or three fillings of the disc, and the probe is next to two cutters there. A filling may be another one tomorrow, and the probe has a body of 50 mm.
So once a disc that was turned a little for one reason stood in the way of the spindle for another one. Here no filling can hide that.
--test plants faults, and each has to be noticed.
"""

import math
import pathlib
import sys

sys.dont_write_bytecode = True
DESIGN = pathlib.Path(__file__).resolve().parents[2]
CELL = 'LongMill' if 'LongMill' in sys.argv else 'Mill'
sys.path[:0] = [str(DESIGN / CELL / 'src'), str(DESIGN / 'src')]
if CELL == 'Mill':
    import cell as own

    sys.path.insert(0, str(DESIGN / 'Mill/src'))  # the kit of the cells puts another folder before it
else:
    import machine

    own = machine.head
    sys.path.insert(0, str(DESIGN / 'LongMill/src'))
import program  # noqa: E402

import cellclash as cc  # noqa: E402

NAME, TOP = 'widest', {'Z': program.ZUP - own.NOSE}


def play(change=None, wider=0.0):
    """What meets while every cutter is taken, measured and brought back. change: a function on the moves, wider: mm by which the probe is thicker."""
    P = {r['piece']: r for r in cc.rows(CELL, 'data/pieces.csv')}
    probe, sizes = P['tool P'] | dict(shank=float(P['tool P']['shank']) + wider), {}
    p, tools = program.Program(NAME), program.cutters()

    def stand(piece, degrees):
        """A tool in the ring of the disc, in this direction from its middle."""
        x, y = (at + own.RING * f(math.radians(degrees)) for at, f in zip(own.DISC, (math.cos, math.sin)))
        if CELL == 'LongMill':  # the bridge has moved, and the disc with it
            y += float(next((r['to'].split('Y=')[1].split(';')[0] for r in reversed(p.rows) if 'Y=' in r['to']), 0.0))
            return p.stand(piece, x, y, own.CHANGE, 'Disc')
        p.do('stands ready', 'store', piece=piece, act='make', by=f'{x:.3f} {y:.3f} {own.CHANGE:g}')
        p.do('stands ready', 'store', piece=piece, act='put', by='Disc')

    for i in range(1, own.POCKETS):
        sizes[f'tool P {i + 1}'] = probe | dict(piece=f'tool P {i + 1}')
        stand(f'tool P {i + 1}', 360.0 * i / own.POCKETS)
    p.do('up', 'store', TOP)
    for t, long, *_ in tools:
        sizes |= {n: P[n] for n in (f'tool {t}', f'tool in the spindle {t}')}
        p.do('disc turns', 'store', p.x(own.TAKE + 150) | {'Disc': own.PICK})
        stand(f'tool {t}', own.PICK)
        p.tool(0, t)
        p.measure(long)
        p.tool(0, t, back=True)
        p.do('put away', 'store', piece=f'tool {t}', act='gone')
    heads = [r['id'] for r in program.table('inputs/heads.csv') if r['place'] != '0'] if CELL == 'LongMill' else []
    for k, h in enumerate(heads):
        sizes |= {n: P[n] for n in (f'head {h}', f'head in the spindle {h}')}
        p.stand(f'head {h}', machine.HEADS[k], program.RACK_Y, program.RACK_Z)
    for k, h in enumerate(heads):
        for i in range(0, own.POCKETS, 5):  # the disc may stand at any of its places
            p.do('disc turns', 'store', {'Disc': (own.PICK - 360.0 * i / own.POCKETS) % 360})
            p.head(k, h)
            p.head(k, h, back=True)
    rows = [{k: str(v) for k, v in r.items()} for r in p.rows]
    q = cc.Play(cc.Cell(CELL), NAME, False, change(rows) if change else rows, [r | dict(motor=NAME) for r in sizes.values()])  # fmt: skip
    return [f'{k} ({v})' for k, v in q.hits.items()] + sorted(q.beyond), q.poses, len(tools), len(heads)


def test():
    def turned(by):
        """The disc turns on while the spindle goes to the setter."""

        def f(rows):
            for r in rows:
                if r['station'] == 'measure' and 'X=' in r['to']:
                    r['to'] += f';Disc={(own.PICK + by) % 360:.3f}'
            return rows

        return f

    F = [
        ('the disc turns to 1 degree behind its place, as it did', 'tool P', dict(change=turned(1.0))),
        # from 18 degrees back the probe on the other side comes too near
        ('the disc turns to 22 degrees before its place', 'tool P', dict(change=turned(-22.0))),
        ('a probe with a body of 66 mm', 'tool P', dict(wider=8.0)),
    ]
    good = 0
    for name, word, more in F:
        found = [t for t in play(**more)[0] if word in t]
        good += bool(found)
        print('noticed' if found else 'MISSED ', name, found[:1], flush=True)
    print(f'planted faults noticed: {good} of {len(F)}')
    return good < len(F)


def main():
    bad, poses, tools, heads = play()
    for t in bad:
        print('   ', t)
    print(f'{CELL}: {tools} cutters' + f' and {heads} angle heads' * bool(heads) + f' with a probe in every other place of the disc, {poses} positions, {len(bad)} faults')  # fmt: skip
    return bool(bad)


if __name__ == '__main__':
    sys.exit(test() if '--test' in sys.argv else main())
