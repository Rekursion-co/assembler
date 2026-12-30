"""Shop drawings of the light frame parts, one sheet for every different part: Frame/light_drawings.pdf. The holes come from lightparts.py and are measured from the corner of the part
that is really made. Returns True if a hole of the list is on no sheet.
"""

import csv, pathlib, re, sys, textwrap, collections as C

sys.dont_write_bytecode = True
import finish

H = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(H / 'src')]
import lightframe  # noqa: E402

F = H / 'Frame'
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8')))
base = lambda n: re.sub(r'[-\d. ]+$', '', n)
WELD = {
    'Shelf panel': 'Lay the sheet face down, clamp the end bars and ribs flat. End bars: a3 fillets 30 long every 100 on both sides. Ribs: a2 stitches 20 long every 120, from the middle outwards, changing sides. Flat to 1 mm after welding, then drill and tap.',
    'Nest plate': 'No welding. Holes from the drawing; deburr.',
    'Bed sill': 'No welding. Two M10 rivet nuts in the lower wall for the levelling screws. The anchor nut sits on the lower wall, the spanner goes through the hole above it.',
    'Edge standard': 'Plate 30x30x8 welded into the top end, ground flush, then tapped. Rivet nuts are set after painting. The holes in the outer wall let the driver through. The screw heads sit on the inner wall. Parts 032, 033, 041 and 042: foot plate 120x30x8 on the lower end.',
    'Deck beam': 'Plates 100x100x6 on both ends, a4 all round. Tap M4 and M6 straight in the wall after painting. The holes in the top wall over the screws to the feet are for the driver, closed with plastic plugs.',
    'Roof tie': 'No welding.',
    'Deck foot': 'Plate 96x50x8 on the upper end, a4 all round, square to 0.5 mm. The lower plate is 180x50x8 and has two holes of 11 mm for M10 anchors, 15 mm from its ends.',
    'Sill': 'Angle 50x50x5, 90 long, on both ends beside the tube, towards the middle of the shelf, a4 on three sides, each with two holes of 9 mm for M8 on 50 mm.',
}


def main():
    L = {r['no']: r for r in rd(F / 'light.csv')}
    P = {r['no']: r for r in rd(F / 'parts.csv')}
    size = {no: [float(v) for v in P[no]['size'].split('x')] for no in L}
    out = [r | {k: float(r[k]) for k in ('x', 'y', 'z', 'drill_mm')} for r in rd(F / 'light_holes.csv')]
    by = C.defaultdict(list)
    [by[r['no']].append(r) for r in out]
    T = C.defaultdict(list)
    for no, r in L.items():
        T[
            base(r['name']),
            r['now'],
            tuple(sorted((q['face'], round(q['x']), round(q['y']), round(q['z']), q['how']) for q in by[no])),
        ].append(no)
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A3, landscape

    PW, PH = landscape(A3)
    c = canvas.Canvas(str(F / 'light_drawings.pdf'), pagesize=(PW, PH))
    c.setTitle('Light frame parts')
    for nr, ((n, now, _), nos) in enumerate(sorted(T.items(), key=lambda t: (t[0][0], -len(t[1]))), 1):
        no = nos[0]
        s = size[no]
        Q = by[no]
        c.setFont('Helvetica-Bold', 15)
        c.drawString(30, PH - 36, f'L{nr:03d}  {n}: {len(nos)} off')
        c.setFont('Helvetica', 10)
        c.drawString(30, PH - 54, now + f"    {L[no]['kg']} kg each")
        long = max(range(3), key=lambda i: s[i])
        o = [i for i in range(3) if i != long]
        o.sort(key=lambda i: -s[i])
        k = min((PW - 420) / s[long], 1.2, 420 / (s[o[0]] + s[o[1]] + 60))
        y0 = PH - 95
        for v, (a, flat) in enumerate(((o[0], o[1]), (o[1], o[0]))):
            h_ = s[a] * k
            y1 = y0 - h_
            c.setLineWidth(1.1)
            c.rect(40, y1, s[long] * k, h_)
            c.setFont('Helvetica', 8)
            c.drawString(
                40, y0 + 5, f"seen along {'xyz'[flat]}: {'xyz'[long]} to the right {s[long]:g}, {'xyz'[a]} up {s[a]:g}"
            )
            c.setLineWidth(0.4)
            if n == 'Shelf panel':
                c.setDash(3, 2)
                m_ = re.search(r'(\d) ribs', now)
                ribs = int(m_[1])
                E = 40 * k
                if a != 2:
                    [c.line(40 + x, y1, 40 + x, y1 + h_) for x in (E, s[long] * k - E)]
                    [
                        c.line(
                            40 + E, y1 + h_ * (i + 1) / (ribs + 1), 40 + s[long] * k - E, y1 + h_ * (i + 1) / (ribs + 1)
                        )
                        for i in range(ribs)
                    ]
                else:
                    c.line(40, y1 + h_ - 2 * k, 40 + s[long] * k, y1 + h_ - 2 * k)
                c.setDash()
            for q in Q:
                P_ = (q['x'], q['y'], q['z'])
                if 'xyz'.index(q['face'][1]) != flat:
                    continue
                X, Y = 40 + P_[long] * k, y1 + P_[a] * k
                c.circle(X, Y, max(q['drill_mm'] / 2 * k, 1.3))
                c.line(X - 4, Y, X + 4, Y)
                c.line(X, Y - 4, X, Y + 4)
            y0 = y1 - 40
        c.setFont('Helvetica', 7.5)
        X, Y = PW - 350, PH - 60
        c.drawString(X, Y, 'face      x       y       z      drill   what')
        G = C.OrderedDict()
        for q in sorted(Q, key=lambda q: (q['how'], q['face'], q['y'], q['x'], q['z'])):
            G.setdefault((q['how'], q['face'], q['drill_mm']), []).append(q)
        for (how, face, d), R in G.items():
            Y -= 13
            c.setFont('Helvetica-Bold', 7.5)
            c.drawString(X, Y, f'{len(R)} x {how}, drill {d:g}, face {face}')
            c.setFont('Helvetica', 7)
            line = ''
            for q in [*R, None]:
                t = f"({q['x']:g}, {q['y']:g}, {q['z']:g})" if q else ''
                if not q or len(line + t) > 88:
                    Y -= 9
                    c.drawString(X + 6, Y, line)
                    line = ''
                line += t + '  '
                if Y < 95:
                    break
            if Y < 95:
                c.drawString(X + 6, Y - 9, 'more in light_holes.csv')
                break
        c.setFont('Helvetica', 8.5)
        t = f'{WELD[n]}  {lightframe.SAID[0].upper() + lightframe.SAID[1:]}. Welds TIG or MAG. Sizes without tolerance to 1 mm, holes to 0.5 mm, measured from the lower left rear corner (x, y, z = 0). Finish: {finish.PAINTED}. General notes: last page. {L[no]["note"][:1].upper() + L[no]["note"][1:]}'
        Y = 78
        while t:
            i = len(t) if len(t) < 210 else t.rfind(' ', 0, 210)
            c.drawString(30, Y, t[:i])
            t = t[i:].strip()
            Y -= 11
        c.setFont('Helvetica', 7)
        W = textwrap.wrap('Part numbers: ' + ' '.join(nos), 290)
        for i, w in enumerate(W):
            c.drawString(30, 18 + 9 * (len(W) - 1 - i), w)
        c.drawRightString(PW - 30, 18, 'Build32, light frame. Not signed.')
        c.showPage()
    c.setFont('Helvetica-Bold', 15)
    c.drawString(30, PH - 36, finish.TITLE)
    Y = PH - 62
    for t, bold in finish.lines(150):
        c.setFont('Helvetica-Bold' if bold else 'Helvetica', 10)
        c.drawString(30, Y, t)
        Y -= 14.5 if t else 7
    c.showPage()
    c.save()
    lost = {r['no'] for r in out} - {no for nos in T.values() for no in nos}
    print(
        f'light frame: {len(L)} parts, {len(T)} different sheets | {len(out)} holes | parts without a sheet {len(lost)}'
    )
    return bool(lost)


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
