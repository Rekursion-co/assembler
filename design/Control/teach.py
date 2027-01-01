"""Shows the cameras what a good part looks like. Each check that `python eyes.py` lists is taught once, and again after a lens or camera has been moved.

python teach.py MACHINE CAMERA CHECK                      asks for ten good parts, one after the other, and takes their pictures
python teach.py MACHINE CAMERA CHECK --pictures FOLDER    the same from pictures taken before, in the order of their names
python teach.py N16 "SPI camera" paste --shim 0.10        a printed board without paste, then the same board with a shim of this thickness on its left half
python teach.py --test                                    made-up pictures: good ones have to teach, wrong ones have to be refused

Let the job run to the step that looks, and press Stop. The part then stands where the camera sees it. A good part is one that a person has measured and written down.
The contact map of C-Passive-scanner and the places of the pads under the paste camera are calculated from the circuit (references.json) and need no teaching.
"""

import csv, json, math, pathlib, sys, tempfile

sys.dont_write_bytecode = True
import cv2, numpy as np
import eyes, vision

H = pathlib.Path(__file__).resolve().parent
NEED = 10  # good parts
ROOM = 3.0  # mm: so far may the camera hang beside its place


def phase(ims):
    """Phase of the stripes and their strength, from four pictures shifted by a quarter each."""
    I = [vision.gray(i).astype(np.float32) for i in ims]
    return np.arctan2(I[3] - I[1], I[0] - I[2]), np.hypot(I[3] - I[1], I[0] - I[2]) / 2, sum(I) / 4


def find(mean, want, px):
    """Where the pads lie in the picture, in pixels: (x, y, wide, high) of each. want: middle and size in mm from the middle of the picture. Bare pads are brighter than the board."""
    k = 4
    g = cv2.resize(mean, None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA)
    p = np.array(want, float) * px / k
    lo, hi = (p[:, :2] - p[:, 2:] / 2).min(0), (p[:, :2] + p[:, 2:] / 2).max(0)
    edge = px / k  # 1 mm round the pads
    best = None
    for turn in np.radians(np.arange(-3, 3.01, 0.5)):
        c, s = math.cos(turn), math.sin(turn)
        T = np.zeros([int(v) for v in np.ceil(hi - lo + 2 * edge)[::-1]], np.float32)
        q = [((x * c - y * s) - lo[0] + edge, (x * s + y * c) - lo[1] + edge, a, b) for x, y, a, b in p]
        for x, y, a, b in q:
            cv2.fillPoly(T, [np.int32(np.round(cv2.boxPoints(((x, y), (a, b), math.degrees(turn)))))], 1.0)
        R = cv2.matchTemplate(g, T, cv2.TM_CCOEFF_NORMED)
        v, at = cv2.minMaxLoc(R)[1::2]
        if best is None or v > best[0]:
            best = v, at, q, turn
    v, at, q, turn = best
    mid = np.array(at) + edge - lo - np.array(g.shape[::-1]) / 2
    if v < 0.6:
        raise ValueError(f'the pads are not in the picture (likeness {v:.2f}, 0.6 is needed): is this the board of the list, bare and clean?')  # fmt: skip
    if max(abs(mid)) * k / px > ROOM:
        raise ValueError(f'the camera looks {max(abs(mid)) * k / px:.1f} mm beside its place, {ROOM:g} are allowed')
    out = []
    for x, y, a, b in q:  # 0.1 mm less all round, so that the edge does not count
        a, b = (a - 0.2 * px / k) * k, (b - 0.2 * px / k) * k
        out.append(tuple(int(round(u)) for u in ((at[0] + x) * k - a / 2, (at[1] + y) * k - b / 2, a, b)))
    return out


def paste(bare, shim, mm, r, want):
    """Zero, pads and height scale of the paste camera."""
    ref, amp, mean = phase(bare)
    b, amp2, _ = phase(shim)
    if min(np.median(amp), np.median(amp2)) < 8:
        raise ValueError('the stripes are too weak: lamp, film or exposure')
    pads = find(mean, want, 1 / r['mm_px'])
    d = np.angle(np.exp(1j * (b - ref)))
    w = d.shape[1]
    left, right = (np.angle(np.mean(np.exp(1j * d[:, a:b]))) for a, b in ((w // 12, w // 3), (w - w // 3, w - w // 12)))
    step = float(np.angle(np.exp(1j * (left - right))))
    if abs(step) < 0.15:
        raise ValueError('no step between the halves of the picture: the shim has to cover the left half, flat on the board')  # fmt: skip
    return dict(ref=ref.astype(np.float32), pads=np.array(pads), height=r['nominal'], mm_2pi=mm * 2 * math.pi / step)


def keep(m, camera, check, pics, shim=None, mm=None):
    """Stores what the pictures teach. For the paste: pics and shim are four pictures each."""
    r = vision.table()[m, camera, check]
    if r['tool'] == 'paste':
        D = paste([vision.fitted(p) for p in pics], [vision.fitted(p) for p in shim], mm, r, eyes.references()['paste'][m])  # fmt: skip
        eyes.L.mkdir(exist_ok=True)
        np.savez_compressed(eyes.L / (eyes.name(m, camera, check) + '.npz'), **D)
        return f"{len(D['pads'])} pads found, one stripe is {abs(D['mm_2pi']):.3f} mm high"
    if r['tool'] == 'surface':
        bad = [why for p in pics if (why := vision.usable(vision.fitted(p), 0.3))]
        if bad:
            raise ValueError(f'{len(bad)} pictures are not good enough: {bad[0]}')
        eyes.store(m, camera, check, [vision.fitted(p) for p in pics])
        # the good parts have to pass their own test, each one
        want = eyes.Eyes.learned(None, m, camera, check, 1)
        no = [i + 1 for i, p in enumerate(pics) if not vision.judge(vision.fitted(p), r, want)['ok']]
        if no:
            (eyes.L / (eyes.name(m, camera, check) + '.npz')).unlink()
            raise ValueError(f'parts {no} differ too much from the others. Look at them, or at the light, and begin again')  # fmt: skip
        return f'learned from {len(pics)} parts, all of them pass'
    if r['tool'] == 'mark':
        eyes.store_mark(m, camera, check, pics)
        return f'place learned from {len(pics)} parts'
    raise ValueError(f'nothing to teach: {check} measures with {r["tool"]}')


def camera_of(m, camera):
    """Takes pictures from the vision computer that has this camera."""
    site = json.loads((H / 'site.json').read_text(encoding='utf-8'))
    with open(H / 'cameras.csv', encoding='utf-8-sig', newline='') as f:
        where = {(r['machine'], r['camera']): site['vision'][r['computer']] for r in csv.DictReader(f)}
    return eyes.http(where)


def main(a):
    if a == ['--test']:
        return test()
    opt = {k: a[a.index(k) + 1] for k in ('--pictures', '--shim') if k in a[:-1]}
    a = [v for i, v in enumerate(a) if v not in opt and (i == 0 or a[i - 1] not in opt)]
    if len(a) != 3 or tuple(a) not in vision.table():
        print(__doc__)
        return 1
    key = tuple(a)
    thick = vision.table()[key]['tool'] == 'paste'
    if thick and not opt.get('--shim'):
        print('the paste camera needs --shim with the thickness of a shim in mm, measured with a micrometer')
        return 1
    if '--pictures' in opt:
        L = [cv2.imread(str(f)) for f in sorted(pathlib.Path(opt['--pictures']).iterdir()) if f.suffix.lower() in ('.png', '.jpg', '.bmp')]  # fmt: skip
        pics, shim = (L[:4], L[4:8]) if thick else (L, None)
    else:
        grab = camera_of(*key[:2])
        if thick:
            input('The bare board stands under the camera: Enter. ')
            pics = grab(*key, 1)
            input(f"Lay the shim of {opt['--shim']} mm flat on the left half of the picture: Enter. ")
            shim = grab(*key, 1)
        else:
            pics, shim = [], None
            for i in range(NEED):
                input(f'Good part {i + 1} of {NEED} stands in front of the camera: Enter. ')
                pics.append(grab(*key, 1))
    if any(p is None for p in pics) or thick and len(shim) < 4 or not thick and len(pics) < NEED:
        print(f'too few pictures: {"two times four" if thick else NEED} are needed')
        return 1
    try:
        print(*key, keep(*key, pics, shim, float(opt['--shim']) if thick else None), sep=' | ')
    except ValueError as e:
        print('NOT TAUGHT:', e)
        return 1
    return 0


def made(r, want, rng, *, off=(0.0, 0.0), turn=0.0, shim=0.0, paste=(), bright=45, strong=0.8):
    """Four made-up pictures of the paste camera: board with bare pads, a shim on the left half, paste on the pads in parts of the wanted height."""
    W, Hh, px = vision.W_, vision.H_, 1 / r['mm_px']
    yy, xx = np.mgrid[0:Hh, 0:W].astype(np.float32)
    al, h = np.full((Hh, W), 90, np.float32), (xx * 1e-5 + yy * 5e-6)
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    for i, (x, y, a, b) in enumerate(want):
        u, v = (x * c - y * s + off[0]) * px + W / 2, (x * s + y * c + off[1]) * px + Hh / 2
        P = [np.int32(np.round(cv2.boxPoints(((u, v), (a * px, b * px), turn))))]
        cv2.fillPoly(al, P, 90.0 + bright)
        if len(paste):
            cv2.fillPoly(al, P, 60.0)
            M = np.zeros((Hh, W), np.uint8)
            cv2.fillPoly(M, P, 1)
            h += M * paste[i] * r['nominal']
    if shim:
        h[:, : W // 2] += shim
    ph = 2 * math.pi * (xx / 90 + h / 0.55)
    return [np.clip(al * (1.0 + strong * np.cos(ph + i * math.pi / 2)) + rng.normal(0, 2, al.shape), 0, 255).astype(np.uint8) for i in range(4)]  # fmt: skip


def test():
    """The paste camera is taught with made-up pictures and then has to tell good paste from bad. Surfaces and marks: the pictures of test_vision.py."""
    import test_vision

    rng = np.random.default_rng(3)
    key = ('N16', 'SPI camera', 'paste')
    r = vision.table()[key]
    want = eyes.references()['paste']['N16']
    wrong, n = [], 0
    with tempfile.TemporaryDirectory() as t:
        eyes.L = pathlib.Path(t)

        def expect(name, good, do):
            nonlocal n
            n += 1
            try:
                do()
                ok = True
            except ValueError as e:
                ok = False
                print(f'   {name}: {e}')
            if ok != good:
                wrong.append(name)

        for off, turn in (((0, 0), 0), ((1.8, -1.2), 1.5), ((-2.5, 2.0), -2)):
            k = dict(off=off, turn=turn)
            expect(f'camera {off} mm beside', True, lambda: keep(*key, made(r, want, rng, **k), made(r, want, rng, shim=0.1, **k), 0.1))  # fmt: skip
            w = eyes.Eyes.learned(None, *key, 1)
            if abs(abs(w['mm_2pi']) / 0.55 - 1) > 0.05:
                wrong.append(f"height scale {w['mm_2pi']:.3f} instead of 0.55")
            for v, good in (([1.0] * 6, True), ([1.25, 0.8, 1, 1, 0.75, 1.2], True), ([1, 1, 0.2, 1, 1, 1], False), ([1, 1, 1, 1, 1.9, 1], False), ([0.0] * 6, False)):  # fmt: skip
                n += 1
                q = vision.judge(made(r, want, rng, paste=v, **k), r, w)
                if q['ok'] is not good:
                    wrong.append(f'paste {v}: {q}')
        bare, shim = made(r, want, rng), made(r, want, rng, shim=0.1)
        expect('no shim', False, lambda: keep(*key, bare, made(r, want, rng), 0.1))
        expect('a board without pads', False, lambda: keep(*key, made(r, want, rng, bright=0), shim, 0.1))
        expect('a camera 5 mm beside', False, lambda: keep(*key, made(r, want, rng, off=(5.0, 0)), shim, 0.1))
        expect('no stripes', False, lambda: keep(*key, made(r, want, rng, strong=0.02), shim, 0.1))
        # a surface and a mark
        T = vision.table()
        key2 = ('N09', 'Inspection objectiveL', 'solder fillet')
        r2, _ = test_vision.prepare(T[key2])
        g = np.random.default_rng(5)
        good = lambda: test_vision.spoil(test_vision.scene(r2, True, g)[0], g)  # noqa: E731
        bad = lambda: test_vision.spoil(test_vision.scene(r2, False, g)[0], g)  # noqa: E731
        P = [good() for _ in range(10)]
        expect('ten good surfaces', True, lambda: keep(*key2, P))
        expect('nine are too few', False, lambda: keep(*key2, P[:9]))
        expect('a dark picture', False, lambda: keep(*key2, [*P[:9], (P[9] // 12)]))
        expect('a tool that needs nothing', False, lambda: keep('N17', 'Seal reader', 'code', P))
        keep(*key2, P)
        if eyes.Eyes.learned(None, *key2, 1) is None or key2 in eyes.missing():
            wrong.append('a taught surface still counts as missing')
        if vision.judge(bad(), T[key2], eyes.Eyes.learned(None, *key2, 1))['ok']:
            wrong.append('a bad surface passes')
    if eyes.Eyes.learned(None, 'C-Passive-scanner', '', 'contact map', '1') != [[i, i] for i in range(5)]:
        wrong.append('no contact map for the board test')
    print(f'teach.py: {n} cases, wrong: {wrong or "none"}')
    return bool(wrong)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
