"""The recorded motion of a machine, as this build uses it. Every other script reads motion from here.
N01: the study recorded two end positions 4,850 mm apart. In this room it has 520 mm, so the same cycle runs between -240 and +240 mm.
"""

import copy, json, pathlib

A = pathlib.Path(__file__).resolve().parents[1] / 'study/motion'
N01 = 240.0


def run(m):
    r = json.loads((A / f'{m}.json').read_text())
    if m == 'N01':
        for t in r['traces'].values():
            for s in t:
                for v in s.get('move', {}).values():
                    x = float(v[0])
                    assert min(abs(x), abs(x - 4850)) < 100, x
                    v[0] = x - N01 if abs(x) < 100 else x - 4850 + N01
        home = next(s for s in r['traces']['nominal'] if 'move' in s)['move']
        r['separate'] = True  # each recorded run starts from home with a fresh load
        for t in r['traces'].values():  # after any stop the forks come in before the lift or the truck may move
            e = next((s for s in reversed(t) if 'move' in s), None)
            out = float(e['move']['fork'][1]) if e else 0.0
            if abs(out) > 1:
                v = copy.deepcopy(e['move'])
                held = abs(float(v['load'][1]) - out - 575) < 300 and abs(float(v['load'][2]) - float(v['lift'][2])) < 5
                for g in ('fork',) + (('load',) if held else ()):
                    v[g][1] = float(v[g][1]) - out
                t.append(dict(e, event='recover', move=v))
            e = next((s for s in reversed(t) if 'move' in s), None)
            if e:
                v = {g: copy.deepcopy(home.get(g, w) if g != 'load' else w) for g, w in e['move'].items()}
                q = e['move']
                if (
                    abs(float(q['load'][1]) - 575) < 1 and abs(float(q['load'][2]) - float(q['lift'][2])) < 5
                ):  # the tray is on the truck and rides home with it
                    for i in (0, 2):
                        v['load'][i] = float(q['load'][i]) - float(q['lift'][i]) + float(v['lift'][i])
                t.append(dict(e, event='home', move=v))
        v = copy.deepcopy(home)  # the narrow 240 mm tray: both jaws reach 120 mm further in
        for g, s in (('jaw-1', 1), ('jaw1', -1)):
            v[g][0] = float(v['cart'][0]) + 120.0 * s
        r['traces']['narrow tray'] = [
            dict(event='open', move=copy.deepcopy(home)),
            dict(event='grip 240 mm', move=v),
            dict(event='open again', move=copy.deepcopy(home)),
        ]
    if (
        m == 'N08'
    ):  # the study only ever picked from the first of its eight feeders, so the travel was too short for the others: also visit the last one
        for t in r['traces'].values():
            i = next(
                (
                    i
                    for i, s in enumerate(t)
                    if 'move' in s
                    and 'head' in s['move']
                    and abs(float(s['move']['head'][0]) - 152) < 0.5
                    and abs(float(s['move']['z'][2])) < 0.5
                ),
                None,
            )
            if i is None:
                continue
            new = []
            for dz in (0.0, -36.0, 0.0):
                s = copy.deepcopy(t[i])
                s['event'] = 'last feeder'
                for g in ('head', 'z', 'theta'):
                    s['move'][g][0] = 320.0
                    s['move'][g][2] = dz if g != 'head' else 0.0
                new.append(s)
            t[i:i] = new
    return r
