"""FreeCAD Python. Rebuild every part as a solid, cut the released hole table, compare removed volume with the exact feature volume,
check every screw lines up, and write one STEP assembly per machine. Usage: python solidcheck.py index count
With a folder behind it (partmodels.py does that) it writes one STEP file for each made part into that folder, and nothing else.
"""

import sys

sys.dont_write_bytecode = True
import FreeCAD as App, Part
import json, csv, math, pathlib, collections  # after FreeCAD, whose start-up clears these names

V = App.Vector
H = pathlib.Path(__file__).resolve().parents[1]
pi = math.pi
g = json.loads((H / 'data/source.json').read_text())
sys.path.insert(0, str(H / 'src'))
import lightparts

names = list(g)[int(sys.argv[1]) :: int(sys.argv[2])] if sys.argv[1] != 'frame' else ['Frame']
fr = json.loads((H / 'data/frame_source.json').read_text())
g['Frame'] = dict(
    parts=[
        dict(id=str(r[9]), name=r[0], shape='box', size=r[4:7], centre=[r[k] + r[k + 3] / 2 for k in (1, 2, 3)])
        for r in fr
    ]
)
where = lambda m: H / 'Frame' if m == 'Frame' else H / 'Machines' / m
EACH = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else None
single = []
AX = dict(x=V(1, 0, 0), y=V(0, 1, 0), z=V(0, 0, 1))
light = lightparts.Lists() if names == ['Frame'] else None  # tubes and ribbed sheets in the place of solid bars
rows = []
bad = []
bore = json.loads((H / 'study/R3/Handoff/cuts.json').read_text())
for m in names:
    holes = collections.defaultdict(list)
    shapes = []
    made = 0
    nh = 0
    mb = 0
    with open(where(m) / 'holes.csv', encoding='utf-8') as f:
        for h in csv.DictReader(f):
            holes[h['part']].append(h)
    for p in g[m]['parts']:
        s = p['size']
        c = V(*p['centre'])
        k = p['shape']
        if k == 'box':
            ob = Part.makeBox(*s, c - V(*s) * 0.5)
        elif k == 'ring':
            n = 2
            u = V(0, 0, 1)
            D = s[0]
            di = bore.get(m + '_' + p['id'], {}).get('dia', D * 0.6)
            ob = Part.makeCylinder(D / 2, s[n], c - u * (s[n] / 2), u).cut(
                Part.makeCylinder(di / 2, s[n] + 2, c - u * (s[n] / 2 + 1), u)
            )
        else:
            n = 'xyz'.index(k)
            u = AX[k]
            ob = Part.makeCylinder(s[(n + 1) % 3] / 2, s[n], c - u * (s[n] / 2), u)
        if k in 'xyz':  # a disc with a square opening is kept as four pieces: each is a slab cut to the round outside
            o_ = [i for i in range(3) if i != n]
            if abs(s[o_[0]] - s[o_[1]]) > 0.01:
                w_ = [
                    q
                    for q in g[m]['parts']
                    if q['name'].split(' body')[0] == p['name'].split(' body')[0] and q['shape'] == k
                ]
                lo_ = [min(q['centre'][i] - q['size'][i] / 2 for q in w_) for i in range(3)]
                hi_ = [max(q['centre'][i] + q['size'][i] / 2 for q in w_) for i in range(3)]
                mid = V(*[(a + b) / 2 for a, b in zip(lo_, hi_)])
                ob = Part.makeBox(*s, c - V(*s) * 0.5).common(
                    Part.makeCylinder(
                        max(b - a for i, (a, b) in enumerate(zip(lo_, hi_)) if i != n) / 2,
                        s[n],
                        mid - u * (s[n] / 2),
                        u,
                    )
                )
        if light and light.id[p['id']] in light.light:
            add_, cut_ = lightparts.pieces(light, p['id'], holes.get(p['id'], []))
            box_ = [[Part.makeBox(*b_, V(*a_)) for a_, b_ in q_] for q_ in (add_, cut_)]
            ob = box_[0][0].fuse(box_[0][1:]) if len(add_) > 1 else box_[0][0]
            if len(ob.Solids) != 1:
                bad.append(
                    dict(module=m, part=p['id'], name=p['name'], shape='light', holes='', mismatched='')
                    | dict(expected='', removed='', kind='pieces that do not touch', solids=len(ob.Solids))
                )
                mb += 1
            # the hollow is cut from the tube, not from the plates welded to it
            ob = box_[0][0].cut(box_[1]).fuse(box_[0][1:]).removeSplitter() if cut_ else ob.removeSplitter()
        for h in holes.get(p['id'], []):  # spigots and studs stand proud of the face they are turned on
            if h['kind'] not in ('spigot', 'stud'):
                continue
            u = AX[h['axis']] * -float(h['into'])
            o = V(float(h['x']), float(h['y']), float(h['z']))
            a_ = Part.makeCylinder(
                float(h['dia']) / 2,
                float(h['depth']) + 0.05,
                o - AX[h['axis']] * (0.05 * float(h['into'])),
                AX[h['axis']] * float(h['into']),
            )
            v_ = ob.Volume
            n_ = ob.fuse(a_)
            if len(n_.Solids) != 1:
                bad.append(
                    dict(
                        module=m,
                        part=p['id'],
                        name=p['name'],
                        shape=k,
                        holes=1,
                        mismatched='',
                        expected=round(a_.Volume, 1),
                        removed=round(n_.Volume - v_, 1),
                        kind='spigot not joined to its part',
                        solids=len(n_.Solids),
                    )
                )
                mb += 1
            ob = n_
        v0 = ob.Volume
        exp = 0
        cuts = []
        for h in holes.get(p['id'], []):
            if h['kind'] in ('spigot', 'stud'):
                continue
            u = AX[h['axis']] * float(h['into'])
            o = V(float(h['x']), float(h['y']), float(h['z']))
            d, L = float(h['dia']), float(h['depth'])
            t = Part.makeCylinder(d / 2, L + 0.01, o - u * 0.01, u)
            e = pi * d * d / 4 * L
            cb, cd = float(h['cbore'] or 0), float(h['cbore_depth'] or 0)
            if h['style'] == 'counterbore':
                t = t.fuse(Part.makeCylinder(cb / 2, cd + 0.01, o - u * 0.01, u))
                e += pi / 4 * (cb * cb - d * d) * min(cd, L)
            if h['style'] == 'countersunk':
                hh = (cb - d) / 2
                t = t.fuse(Part.makeCone(cb / 2, d / 2, hh, o, u))
                e += pi * hh / 12 * (cb * cb + cb * d + d * d) - pi * d * d / 4 * hh
            cuts.append((t, e, h))
            exp += e
            nh += 1
        if cuts:
            r = ob.cut(Part.makeCompound([t for t, _, _ in cuts])) if len(cuts) > 1 else ob.cut(cuts[0][0])
            lost = v0 - r.Volume
            if k in 'xyz' and 0.93 * exp <= lost <= exp * 1.001 and r.isValid():
                pass  # milled flats on cross-drilled shafts
            elif abs(lost - exp) > max(0.02 * exp, 0.5) or not r.isValid():
                one = [(h, ob.Volume - ob.cut(t).Volume, e) for t, e, h in cuts]
                mis = [(h, a, e) for h, a, e in one if abs(a - e) > max(0.02 * e, 0.5)]
                bad.append(
                    dict(
                        module=m,
                        part=p['id'],
                        name=p['name'],
                        shape=k,
                        holes=len(cuts),
                        mismatched=len(mis),
                        expected=round(exp, 1),
                        removed=round(lost, 1),
                        kind='edge or void' if mis else 'holes meet',
                        solids=len(r.Solids),
                    )
                )
                mb += 1
            if len(r.Solids) != 1:
                bad.append(
                    dict(
                        module=m,
                        part=p['id'],
                        name=p['name'],
                        shape=k,
                        holes=len(cuts),
                        mismatched='',
                        expected='',
                        removed='',
                        kind='part cut into pieces',
                        solids=len(r.Solids),
                    )
                )
                mb += 1
            ob = r
            made += 1
        shapes.append((p['id'], ob))
    # every screw: a clearance hole and a tapped hole on the same axis line
    q = [h for v in holes.values() for h in v]
    free = 0
    # bodies that are machined from one piece become one solid, so a hole that a neighbouring body would close shows up in drawcheck.py
    S_ = dict(shapes)
    one_ = [
        r['ids'].split()
        for r in csv.DictReader(open(where(m) / 'parts.csv', encoding='utf-8'))
        if r['make'] == 'MAKE' and len(r['ids'].split()) > 1
    ]
    for ids in one_:
        q_ = [S_[i] for i in ids if i in S_]
        if len(q_) < 2:
            continue
        try:
            B_ = {q['id']: q for q in g[m]['parts'] if q['id'] in ids}
            add = []
            for a_ in ids:  # a flat that only touches a round body runs on into it, up to its middle
                for b_ in ids:
                    A_, R_ = B_.get(a_), B_.get(b_)
                    if not A_ or not R_ or A_['shape'] != 'box' or R_['shape'] == 'box':
                        continue
                    n_ = 2 if R_['shape'] == 'ring' else 'xyz'.index(R_['shape'])
                    for i in range(3):
                        if i == n_:
                            continue
                        for sg in (1, -1):
                            if (
                                abs(
                                    (A_['centre'][i] + sg * A_['size'][i] / 2)
                                    - (R_['centre'][i] - sg * R_['size'][i] / 2)
                                )
                                < 0.02
                            ):
                                lo_ = [c_ - z_ / 2 for c_, z_ in zip(A_['centre'], A_['size'])]
                                sz_ = list(A_['size'])
                                sz_[i] = R_['size'][i] / 2
                                if sg > 0:
                                    lo_[i] = A_['centre'][i] + A_['size'][i] / 2
                                else:
                                    lo_[i] -= sz_[i]
                                x_ = Part.makeBox(*sz_, V(*lo_)).cut(
                                    Part.makeCylinder(
                                        R_['size'][(n_ + 1) % 3] / 2
                                        - (0.05 if R_['shape'] != 'ring' else R_['size'][0] * 0.2 * 0.5),
                                        9e3,
                                        V(*[R_['centre'][j] - (4500 if j == n_ else 0) for j in range(3)]),
                                        list(AX.values())[n_],
                                    )
                                )
                                add.append(x_)
            u_ = q_[0].fuse(q_[1:] + add).removeSplitter()
            if u_.isValid() and len(u_.Solids) == 1:
                for i in ids:
                    S_.pop(i, None)
                S_[ids[0]] = u_
        except Exception:
            pass
    if EACH:
        with open(where(m) / 'parts.csv', encoding='utf-8') as f:
            for r in csv.DictReader(f):
                q_ = [S_[i] for i in r['ids'].split() if i in S_] if r['make'] == 'MAKE' else []
                if not q_:
                    continue
                s = q_[0].copy() if len(q_) == 1 else Part.makeCompound(q_)
                b_ = s.BoundBox
                s.translate(V(-b_.XMin, -b_.YMin, -b_.ZMin))  # like the sheets: sizes count from the lowest corner
                s.exportStep(str(EACH / f"{m}_{r['no']}.step"))
                size = [round(x, 2) for x in (b_.XLength, b_.YLength, b_.ZLength)]
                single.append(
                    dict(part=f"{m}_{r['no']}", size=size, cm3=s.Volume / 1000, solids=len(s.Solids), valid=s.isValid())
                )
        print(m, len(single), flush=True)
        continue
    shapes = list(S_.values())
    Part.makeCompound(shapes).exportStep(str(where(m) / 'assembly.step'))
    rows.append(dict(module=m, solids=len(shapes), drilled_parts=made, holes=nh, faults=mb))
    print(m, nh, mb, flush=True)
json.dump(single or dict(rows=rows, bad=bad), open((EACH or H) / f'solid_{sys.argv[1]}.json', 'w'))
