"""Collects everything the control program needs into plant.json: which drive turns which axis, how many counts per mm, limits, moves, inputs, outputs, interlocks."""

import csv, json, pathlib, re, sys, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
B = H.parent
sys.path.insert(0, str(B / 'src'))
from safety import lead, turn
import watches

rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
COUNTS = {'A': 131072, 'C': 4000}  # one turn: servo with a 17 bit absolute encoder, step motor with 1000 lines
EDGE = 1.5  # mm or degrees from home, on the side to which the axis travels: there the home switch changes. homing.py checks that every axis can go there alone
SIDE = json.loads((H / 'home_side.json').read_text()) if (H / 'home_side.json').exists() else {}
# Actuonix L12 by its data sheet (12 V, read 23 Dec 2026): speed under its rated force mm/s, repeats within mm for each stroke, 20 % of the time moving at most, slack 0.2 mm
SPEED = {'50': 17.0, '100': 9.0, '210': 4.3}
AGAIN = {10: 0.1, 30: 0.2, 50: 0.3, 100: 0.5}
TURNS = {r['axis']: r['angle'] for r in rd(B / 'inputs/turning.csv')}
RATE = {
    r['axis']: float(r['mm_s']) for r in rd(B / 'inputs/drive_times.csv')
}  # shutters and grippers: mm/s. control.py has put it into the times of the lists already
OWN = {e['axis']: e['ratio'] for e in json.loads((B / 'Slides/own.json').read_text())}


def small_(x):
    """What the program must know of a small actuator: its stroke, speed and accuracy, all in units of the axis. ratio: way of the axis for 1 mm of the rod."""
    q = re.search(r'Actuonix L12-(\d+)-(\d+)-', x['motor'])
    if not q:
        return {}
    S, r = float(q[1]), OWN.get(x['axis'], 1.0)  # levers, cranks and wedges: Slides/own.json
    return dict(stroke=round(S * r, 4), speed=round(SPEED[q[2]] * r, 4), inpos=round((AGAIN[int(S)] + 0.15) * r, 4))


def watch_(m, T):
    """The levels that show that a part is held or that air flows, from inputs/watches.csv: which channels, and between which limits."""
    at = {t['use']: [t['slot'], int(t['channel'])] for t in T if t['terminal'] == 'AI8'}
    out = []
    for w in watches.levels(m):
        lost = [n for n in w['signals'] if n not in at]
        assert not lost, f'{m}: no analog input is called {lost}, see inputs/watches.csv'
        out.append(
            dict(use=f"{w['use']}: {' + '.join(w['signals'])}", at=[at[n] for n in w['signals']])
            | {k: w[k] for k in ('low', 'high', 'outside', 'mean')}
        )
    return out


def main():
    DR = C.defaultdict(list)
    [DR[x['machine'], x['axis']].append(x['drive']) for x in rd(B / 'Electrical/drives.csv')]
    ax = C.defaultdict(list)
    [ax[x['machine']].append(x) for x in rd(B / 'data/axes.csv')]
    out = dict(machines={}, interlocks=[[x['machine_a'], x['machine_b']] for x in rd(B / 'Electrical/interlocks.csv')])
    empty = []
    for f in sorted((B / 'Machines').glob('*/moves.csv')):
        m = f.parent.name
        units = [m]
        M = C.OrderedDict()
        axes = {}
        for r in rd(f):
            s = M.setdefault(r['sequence'], C.OrderedDict()).setdefault(int(r['step']), dict(to={}, seconds=0.0))
            s['to'][r['axis']] = float(r['target'])
            s['seconds'] = max(s['seconds'], float(r['seconds']))
        use = {a for q in M.values() for s in q.values() for a in s['to']}
        for x in ax[m]:
            if x['type'] == 'passive' or x['axis'] not in use:
                continue
            v = [z for q in M.values() for s in q.values() for a, z in s['to'].items() if a == x['axis']]
            mt = x['motor'].startswith(('A6', 'CS'))
            ld = (
                None if not mt else lead(x['gearing']) if x['dir'] != 'r' else 360.0 / turn(x['gearing'])
            )  # mm or degrees for one turn of the motor
            d = (
                sorted(set(DR.get((m, x['axis']), [])))
                if mt and m != 'N02'
                else [f"{m}/{x['axis']}/{i}" for i in range(int(x['motors'] or 1))]
            )
            if x['type'] == 'hand':
                d = [f"hand/{x['axis']}"]  # a person turns it: the program shows what to do and waits for the button
            if not d:
                empty.append(x['axis'])
                continue
            mt = mt and m != 'N02'
            hi = round(max(0.0, *v) + 0.02, 3)
            feed = x['dir'] == 'feed'  # belts, rolls and reels: no ends, no home switch, each move starts at zero
            axes[x['axis']] = dict(
                drives=d,
                kind='servo' if mt else 'small' if x['type'] != 'hand' else 'hand',
                per_mm=round(COUNTS[x['motor'][0]] / ld, 3) if ld else 100.0,
                limits=[round(min(0.0, *v) - 0.02, 3), hi],
                **(
                    dict(edge=EDGE * SIDE.get(x['axis'], 1 if hi > 1 else -1))
                    if mt and x['motor'][0] == 'C' and not feed and TURNS.get(x['axis']) != 'free'
                    else {}
                ),
                **(dict(feed=True) if feed else {}),
                **(dict(turns=TURNS[x['axis']]) if x['axis'] in TURNS else {}),
                unit='degree' if x['dir'] == 'r' else 'mm',
                # its switch sits behind home, outside of the travel: there a slide has 3 mm to its end, see ethercat.swing
                **(dict(room=2.7) if SIDE.get(x['axis']) == 1 and hi < 1 else {}),
                **({} if mt else small_(x)),
                **(dict(rate=RATE[x['axis']]) if x['axis'] in RATE else {}),
            )
        for (
            k,
            v,
        ) in (
            M.items()
        ):  # no move faster than its small actuator can go. The way back starts where the way there has ended
            at = C.Counter()
            [
                at.update({a: z - at[a]})
                for _, s in sorted(M.get(k.replace(' (way back)', ''), {}).items() if k.endswith(' (way back)') else ())
                for a, z in s['to'].items()
            ]
            for _, s in sorted(v.items()):
                for a, z in s['to'].items():
                    if axes.get(a, {}).get('speed'):
                        s['seconds'] = round(max(s['seconds'], abs(z - at[a]) / axes[a]['speed'] + 0.4), 3)
                    at[a] = z
        sfx = '_A' if m == 'N02' else ''
        T = [{k: t[k] for k in ('slot', 'terminal', 'channel', 'use')} for t in rd(f.parent / f'terminals{sfx}.csv')]
        one = lambda t: t['terminal'] in ('DIO8', 'RL8') and (
            int(t['channel']) <= 8 if t['terminal'] == 'DIO8' else int(t['channel']) > 8
        )
        out['machines'][m] = dict(
            axes=axes,
            moves={
                q: [dict(to=s['to'], seconds=s['seconds']) for _, s in sorted(M.get(q, {}).items())]
                for k in M
                if not k.endswith(' (way back)')
                for q in (k, k + ' (way back)')  # empty when the machine ends where it began
            },
            inputs=[t for t in T if one(t)],
            outputs=[t for t in T if t['terminal'] in ('DIO8', 'RL8') and not one(t)],
            watches=watch_(m, T),
        )
    (H / 'plant.json').write_text(json.dumps(out, indent=0), encoding='utf-8')
    n = lambda k: sum(len(v[k]) for v in out['machines'].values())
    print(
        'machines',
        len(out['machines']),
        'axes',
        n('axes'),
        'move lists',
        n('moves'),
        'steps',
        sum(len(q) for v in out['machines'].values() for q in v['moves'].values()),
        'inputs',
        n('inputs'),
        'outputs',
        n('outputs'),
        'levels watched',
        n('watches'),
        'interlocks',
        len(out['interlocks']),
        '| axes without a drive',
        empty,
    )
    sys.path.insert(0, str(H))
    import bus

    bus.addresses()
    import actions

    actions.main()
    import looks

    e_ = looks.main()
    import aims

    aims.main()
    import recipes

    recipes.main()
    import products

    return empty + e_ + products.main()


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
