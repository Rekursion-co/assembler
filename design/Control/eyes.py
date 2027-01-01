"""Asks cameras and meters for verdicts and hands them to runtime.py. A verdict is dict(ok, value, why): True good, False bad, None no clear answer. A check without something to compare with is never good.
Learned pictures and contact maps stand in Control/learned. Teach them with parts that a person has measured: python eyes.py lists what is still to be taught, teach.py does it. references.json holds what follows from the circuit of the board: python design/src/product.py writes it.
"""

import json, pathlib, sys, re, time, concurrent.futures as F, urllib.request

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
L = H / 'learned'
NEED = ('code', 'ring', 'wires', 'surface', 'paste', 'contact map')  # tools and checks that compare with something
SHOT = 24.0  # s: longest wait for a picture and its verdict. Cameras of one computer take turns, a turn is about 1.5 s
name = lambda *k: re.sub(r'[^A-Za-z0-9]+', '_', '_'.join(map(str, k)))


class Eyes:
    """grab(machine, camera, check, nr) gives the picture, or four of them for the paste height. want(...) gives what was learned."""

    def __init__(s, bus, grab, want=None, cal=None, table=None, threads=4):
        import vision, instruments

        s.v = vision
        s.i = instruments
        s.bus, s.grab, s.want = bus, grab, want or s.learned
        s.table = table or vision.table()
        s.meter = instruments.meters(bus, cal)
        s.pool = F.ThreadPoolExecutor(threads)
        s.on = []

    def learned(s, m, camera, check, nr):
        import numpy as np

        f = L / (name(m, camera, check) + '.npz')
        if f.exists():
            z = np.load(f, allow_pickle=False)
            return (
                (z['mean'], z['sd'])
                if 'mean' in z
                else dict(
                    ref=z['ref'],
                    pads=[tuple(map(int, p)) for p in z['pads']],
                    height=float(z['height']),
                    mm_2pi=float(z['mm_2pi']),
                )
            )
        g = L / 'zero.json'
        if camera and g.exists() and (z := json.loads(g.read_text()).get(f'{m}|{camera}|{check}')):
            return tuple(z)
        if camera:
            return None
        if m in references().get(check, {}):  # the same after every push of the rams
            return references()[check][m]
        g = L / 'maps.json'
        return json.loads(g.read_text()).get(f'{m}|{check}|{nr}') if g.exists() else None

    def _shot(s, m, q, want):
        # a machine that takes parts of many sizes names the size with each look
        r = {**s.table[m, q['camera'], q['check']], **q.get('size', {})}
        return s.v.judge(s.grab(m, q['camera'], q['check'], q['nr']), r, want)

    def ask(s, m, q, expect=None):
        want = expect if expect is not None else s.want(m, q['camera'], q['check'], q['nr'])
        tool = s.table[m, q['camera'], q['check']]['tool'] if q['by'] == 'camera' else q['check']
        k = dict(m=m, q=q, out=None, t=time.monotonic())
        if (tool in NEED or tool == 'mark' and not q.get('aim')) and want is None:
            k['out'] = dict(ok=None, value=None, why='nothing to compare with: not taught yet')
            return k
        if q['by'] == 'camera':
            k['job'] = s.pool.submit(s._shot, m, q, want)
        else:
            k['run'] = s.i.program(s.meter, m, q['check'], q.get('board', want))
            s.bus.quick |= s.meter[m].mods() if hasattr(s.bus, 'quick') else set()
            s.on.append(k)
        return k

    def tick(s):
        for k in list(s.on):
            try:
                next(k['run'])
            except StopIteration as e:
                k['out'] = e.value
                s._end(k)
            except Exception as e:
                k['out'] = dict(ok=None, value=None, why=f'{type(e).__name__}: {e}')
                s._end(k)

    def _end(s, k):
        if k in s.on:
            s.on.remove(k)
            s.meter[k['m']].off()
            s.bus.quick -= s.meter[k['m']].mods()

    def answer(s, k):
        if k['out'] is None and 'job' in k:
            if k['job'].done():
                e = k['job'].exception()
                k['out'] = (
                    k['job'].result() if e is None else dict(ok=None, value=None, why=f'camera: {type(e).__name__} {e}')
                )
            elif time.monotonic() - k['t'] > SHOT:
                k['out'] = dict(ok=None, value=None, why='camera does not answer')
        return k['out']

    def cancel(s, k):
        if 'job' in k:
            k['job'].cancel()
        else:
            s._end(k)


def references():
    """What follows from the circuit and the drawing of the board."""
    return json.loads((H / 'references.json').read_text(encoding='utf-8'))


def http(where):
    """Pictures from camera.py on the vision computers. where: (machine, camera) -> 'http://host:8090'."""
    import cv2, numpy as np, vision

    def grab(m, camera, check, nr):
        P = []
        for i in range(4 if check == 'paste' else 1):
            with urllib.request.urlopen(
                f'{where[m, camera]}/shot?name={name(m, camera)}&stripe={i}', timeout=SHOT / 2
            ) as r:
                im = cv2.imdecode(np.frombuffer(r.read(), np.uint8), cv2.IMREAD_COLOR)
            if im is None:
                raise OSError('no picture')
            P.append(vision.fitted(im))
        return P if check == 'paste' else P[0]

    return grab


def store(m, camera, check, pics):
    """Ten or more pictures of good parts become the learned picture."""
    import numpy as np, vision

    if len(pics) < 10:
        raise ValueError('at least ten good parts, please')
    a, b = vision.learn(pics)
    L.mkdir(exist_ok=True)
    np.savez_compressed(L / (name(m, camera, check) + '.npz'), mean=a, sd=b)


def store_mark(m, camera, check, pics):
    """Where this camera shows the mark on ten parts that a person has measured. From then on a part is compared with that place, so the camera need not look exactly at the mark."""
    import vision

    r = vision.table()[m, camera, check]
    V = [vision.mark(vision.fitted(p), r)['value'] for p in pics]
    if len(V) < 10 or None in V:
        raise ValueError(f'the mark was found in {sum(v is not None for v in V)} pictures, ten are needed')
    z = [sum(v[i] for v in V) / len(V) for i in (0, 1)]
    if max(((v[0] - z[0]) ** 2 + (v[1] - z[1]) ** 2) ** 0.5 for v in V) > r['tol']:
        raise ValueError('the ten parts do not lie at the same place')
    L.mkdir(exist_ok=True)
    g = L / 'zero.json'
    D = json.loads(g.read_text()) if g.exists() else {}
    D[f'{m}|{camera}|{check}'] = z
    g.write_text(json.dumps(D, indent=1))


def missing():
    """What a person still has to teach before the first run."""
    import csv

    T = __import__('vision').table()
    AIM = __import__('aims').AIM
    g = L / 'zero.json'
    Z = json.loads(g.read_text()) if g.exists() else {}
    g = L / 'maps.json'
    M = json.loads(g.read_text()) if g.exists() else {}
    out = []
    for r in csv.DictReader(open(H / 'looks.csv', encoding='utf-8')):
        if r['sequence'] != 'nominal':
            continue
        k = (r['machine'], r['camera'], r['check'])
        if r['by'] == 'camera' and T[k]['tool'] in ('surface', 'paste') and not (L / (name(*k) + '.npz')).exists():
            out.append(k)
        if r['by'] == 'camera' and T[k]['tool'] == 'mark' and f'{k[0]}|{k[2]}' not in AIM and '|'.join(k) not in Z:
            out.append(k)
        if (
            r['check'] == 'contact map'
            and r['machine'] not in references()['contact map']
            and f"{k[0]}|{k[2]}|{r['nr']}" not in M
        ):
            out.append((k[0], k[2], r['nr']))
    return sorted(set(map(tuple, out)))


if __name__ == '__main__':
    q = missing()
    [print(*k, sep=' | ') for k in q]
    print(len(q), 'things to teach with measured good parts')
