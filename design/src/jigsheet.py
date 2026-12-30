"""A sheet for each drill jig of Programs/jigs.csv, for a workshop that does not use our programs: Programs/jigs.pdf. finishcheck.py reads it back.

python src/jigsheet.py"""

import collections as C, csv, pathlib, sys

sys.dont_write_bytecode = True
import finish, sheets

H = pathlib.Path(__file__).resolve().parents[1]
MATERIAL = 'EN AW-6082-T6'
N = sheets.N


def jigs():
    G = C.OrderedDict()
    for r in sheets.rd('Programs/jigs.csv'):
        g = G.setdefault(r['jig'], dict(fits=r['fits'], size=[float(v) for v in r['block'].split('x')], holes=[]))
        g['holes'].append((int(r['hole']), float(r['x_mm']), float(r['y_mm']), float(r['drill_mm'])))
    return G


def draw(doc, no, g):
    import fitz

    page = doc.new_page(width=1190.6, height=841.9)
    sh = page.new_shape()
    a, b, t = g['size']
    k = min(600 / a, 520 / b, 4 * sheets.PT)
    x0, y0 = 90, 660
    at = lambda x, y: fitz.Point(x0 + x * k, y0 - y * k)
    grey, red = (0.45, 0.45, 0.45), (0.72, 0, 0)
    sh.draw_rect(fitz.Rect(at(0, b), at(a, 0)))
    sh.finish(width=0.9)
    for n, x, y, d in g['holes']:
        c = at(x, y)
        sh.draw_circle(c, d / 2 * k)
        sh.finish(width=0.8, color=red)
        sh.draw_line(c - (d * k, 0), c + (d * k, 0))
        sh.draw_line(c - (0, d * k), c + (0, d * k))
        sh.finish(width=0.3, color=red)
        sh.insert_text(c + (d / 2 * k + 2, -d / 2 * k - 2), str(n), fontsize=8, color=red)
    for i, long in ((0, a), (1, b)):  # every hole measured from the corner
        lev = sorted({0.0, long, *(h[1 + i] for h in g['holes'])})
        pos = [x0 + v * k if not i else y0 - v * k for v in lev]
        if i:
            pos, lev = pos[::-1], lev[::-1]
        new = sheets.spread(pos, 9, min(pos) - 20, max(pos) + 20) or pos
        for v, p, q in zip(lev, pos, new):
            if i:
                sh.draw_polyline([(x0 - 2, p), (x0 - 8, p), (x0 - 16, q)])
                sh.insert_text((x0 - 19 - fitz.get_text_length(N(v), 'helv', 8), q + 3), N(v), fontsize=8)
            else:
                sh.draw_polyline([(p, y0 + 2), (p, y0 + 8), (q, y0 + 16)])
                sh.insert_text((q + 3, y0 + 19 + fitz.get_text_length(N(v), 'helv', 8)), N(v), fontsize=8, rotate=90)
        sh.finish(width=0.25, color=grey, closePath=False)
    T = [
        (f'{no} drill jig', 14, 'hebo'),
        (f'For {g["fits"]}. 1 off.', 9, 'helv'),
        (f'{MATERIAL}, plate {N(t)} mm. Finish: {finish.of(MATERIAL)}', 9, 'helv'),
        (f'Size {N(a)} x {N(b)} x {N(t)}. All holes through, square to the plate within 0.05.', 9, 'helv'),
        ('Its edges lie flush with the end of the part, corner on corner. The line above names the corner, if it is not x 0, y 0. Clamp it, then drill through.', 9, 'helv'),  # fmt: skip
        ('Places within 0.1 of the corner x 0, y 0. Mark the number and this corner on the plate.', 9, 'helv'),
        ('', 4, 'helv'),
        (f"{'No':>3} {'x':>8} {'y':>8}  drill", 9, 'cobo'),
        *((f'{n:>3} {N(x):>8} {N(y):>8}  {N(d)}', 9, 'cour') for n, x, y, d in g['holes']),
    ]
    y = 44
    for t_, fs, font in T:
        for w in sheets.wrap(t_, 88) if font == 'helv' else [t_]:
            sh.insert_text((720, y), w, fontsize=fs, fontname=font)
            y += fs * 1.45
    sheets.foot(sh, None)
    sh.commit()


def main():
    import fitz

    doc, G = fitz.open(), jigs()
    for no, g in G.items():
        draw(doc, no, g)
    finish.page(doc)
    doc.set_metadata(dict(title='Drill jigs', creationDate='', modDate=''))
    doc.save(H / 'Programs/jigs.pdf', garbage=3, deflate=True, no_new_id=True)
    print(f'drill jigs: {len(G)} sheets, {sum(len(g["holes"]) for g in G.values())} holes')
    return False


if __name__ == '__main__':
    sys.exit(main())
