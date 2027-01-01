"""Draws schematic.pdf of a cell from its tables, in the style of Electrical/Safety/circuit.pdf: a path of wires is a line of boxes."""

import re

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle

import cellcabinet

NOTE = 'Calculated, not built. Not released until a licensed electrician has checked it and a competent person for safety has signed.'
GROUPS = (  # title, what the use of a wire begins with
    ('mains', lambda w: w['volts'] == 230 or 'mains' in w['use']),
    ('safety circuit', lambda w: w['safety'] == 'yes'),
    ('48 V and 24 V', lambda w: w['use'].startswith(('48 V', '24 V', 'zero', 'supply', 'electronics', 'brakes and', 'relay board', 'converter', 'coil')) or 'heaters' in w['use']),  # fmt: skip
    ('motors and encoders', lambda w: w['use'].startswith(('motor', 'encoder', 'angle', 'brake', 'the drive', 'to the motor', 'the new', '12 V'))),  # fmt: skip
    ('earth', lambda w: 'earth' in w['use']),
    ('sensors, valves and modules', lambda w: True),
)
OPEN = ('X', 'PE', 'F1', 'F2', 'F3', 'F4')  # many wires meet there: a path ends


def page(title, n):
    f = plt.figure(figsize=(16.54, 11.69))
    a = f.add_axes([0, 0, 1, 1])
    a.set_xlim(0, 420)
    a.set_ylim(0, 297)
    a.axis('off')
    a.add_patch(Rectangle((5, 5), 410, 287, fill=False, lw=1))
    a.text(10, 283, title, fontsize=13, weight='bold')
    a.text(10, 8, f'Sheet {n}. Drawn from wires.csv. {NOTE}', fontsize=7)
    return f, a


def pole(a, b):
    """Both ends of one pole of a contactor, 3/L2 and 4/T2. Other devices have no such names."""
    if a[:1] == 'N' or b[:1] == 'N' or 'PE' in (a, b):
        return False
    p, q = (re.match(r'(\d)/[LT]\d$', x) for x in (a, b))
    return not (p and q) or int(q[1]) == int(p[1]) + 1


def paths(W):
    """Wires that follow each other end to end become one line. At a comb or a bar the line ends."""
    out, line = [], []
    for w in W:
        a, b = (w['from_device'], w['from_terminal']), (w['to_device'], w['to_terminal'])
        if line:
            z = line[-1]
            same = z['to_device'] == a[0] and z['use'] == w['use']
            if same and (z['to_terminal'] == a[1] or not a[0].startswith(OPEN) and pole(z['to_terminal'], a[1])):
                line.append(w)
                continue
            out.append(line)
        line = [w]
    return out + [line] if line else out


def rows(lines, wide=6):
    """Puts short lines side by side: [[(first column, line)]]"""
    out, col = [], 99
    for line in lines:
        if col + len(line) + 1 > wide:
            out.append([])
            col = 0
        out[-1].append((col, line))
        col += len(line) + 1
    return out


def row(a, y, line, col=0):
    left = 10 + 66 * col
    a.text(left, y + 4.6, line[0]['use'][: 55 * (len(line) + 1)], fontsize=6, color='tab:blue')
    ends = [(line[0]['from_device'], line[0]['from_terminal'])]
    for w in line:
        if ends[-1][1] != w['from_terminal']:
            ends[-1] = (ends[-1][0], f"{ends[-1][1]} | {w['from_terminal']}")
        ends.append((w['to_device'], w['to_terminal']))
    x = left
    for i, (d, t) in enumerate(ends):
        red = d[0] == 'K' and d[1:].isdigit() or d.startswith('Heater contactor')
        a.add_patch(Rectangle((x, y - 3), 34, 6.5, fill=False, lw=1.2 if d[0] in 'AK' else 0.6, ec='tab:red' if red else 'black'))  # fmt: skip
        a.text(x + 17, y + 1.0, d[:30], ha='center', va='center', fontsize=6, weight='bold')
        a.text(x + 17, y - 1.9, t[:34], ha='center', va='center', fontsize=5)
        if i < len(line):
            w = line[i]
            a.plot([x + 34, x + 66], [y, y], color='black', lw=0.7)
            q = f"{w['mm2']} mm2" if w['mm2'] != 'cable' else 'plug and cable'
            a.text(x + 50, y + 0.8, f"w{w['wire']}  {q}  {w['colour']}", fontsize=5, ha='center')
            if w['cable'] != 'cabinet':
                a.text(x + 50, y - 2.6, f"{w['cable']}, {w['length_m']} m", fontsize=5, ha='center', color='tab:green')
        x += 66


def layout_page(pdf, shelf, n, name):
    f, a = page(f'{name}: {shelf.name}, places in mm on the plate', n)
    k = min(380 / shelf.width, 250 / shelf.height)
    a.add_patch(Rectangle((20, 20), shelf.width * k, shelf.height * k, fill=False, lw=1.5))
    strip = {}
    for i in shelf.items:
        if 'terminal' in i['kind'] and i['width'] < 10:
            strip.setdefault((i['device'].split(':')[0], i['y']), []).append(i)
            continue
        a.add_patch(Rectangle((20 + i['x'] * k, 20 + i['y'] * k), i['width'] * k, i['height'] * k, fill=False, lw=0.6))
        a.text(20 + (i['x'] + i['width'] / 2) * k, 20 + (i['y'] + i['height'] / 2) * k, i['device'].replace(' ', '\n'), ha='center', va='center', fontsize=5)  # fmt: skip
    for (s, y), ii in strip.items():
        x0, x1 = min(i['x'] for i in ii), max(i['x'] + i['width'] for i in ii)
        a.add_patch(Rectangle((20 + x0 * k, 20 + y * k), (x1 - x0) * k, ii[0]['height'] * k, fill=False, lw=0.6, ec='tab:green'))  # fmt: skip
        a.text(20 + (x0 + x1) / 2 * k, 20 + (y + 22) * k, s, ha='center', va='center', fontsize=4, rotation=90)
    for own, x, y, w, h in cellcabinet.openings(shelf.name):
        if own == 'M36D':  # in the narrow end, not before the plate
            continue
        x, y = x - cellcabinet.MARGIN, y - cellcabinet.MARGIN  # from the corner of the door to the corner of the plate
        a.add_patch(
            Rectangle(
                (20 + (x - w / 2) * k, 20 + (y - h / 2) * k), w * k, h * k, fill=False, lw=0.9, ls='--', ec='tab:red'
            )
        )
        a.text(
            20 + x * k,
            20 + (y - h / 2) * k + 2,
            f'{own}: opening {w:g} x {h:g} in the door',
            ha='center',
            va='bottom',
            fontsize=5,
            color='tab:red',
        )
    pdf.savefig(f)
    plt.close(f)


def draw(path, name, W, logic, shelves):
    W = [dict(w, wire=i) for i, w in enumerate(W, 1)]
    left = list(W)
    with PdfPages(path, metadata={'CreationDate': None, 'Title': f'Schematic of {name}'}) as pdf:
        no = 0
        for title, mine in GROUPS:
            part = [w for w in left if mine(w)]
            left = [w for w in left if not mine(w)]
            flat = rows([ln[s : s + 5] for ln in paths(part) for s in range(0, len(ln), 5)])
            for s in range(0, len(flat), 24):
                no += 1
                f, a = page(f'{name}: {title}', no)
                for r, lines in enumerate(flat[s : s + 24]):
                    for col, line in lines:
                        row(a, 270 - r * 10.8, line, col)
                pdf.savefig(f)
                plt.close(f)
        for s in range(0, len(logic), 23):
            no += 1
            f, a = page(f'{name}: logic in the safety controller', no)
            for r, (n, b, i, v, u, m) in enumerate(logic[s : s + 23]):
                y = 268 - r * 11.5
                a.add_patch(Rectangle((92, y - 4), 62, 8.5, fill=False, lw=1))
                a.text(123, y, f'{b}' + (f'\n{v} {u}' if v != '' else ''), ha='center', va='center', fontsize=6.5)
                a.text(89, y, i, ha='right', va='center', fontsize=6)
                a.text(157, y, n, va='center', fontsize=8, weight='bold')
                a.text(205, y, m, va='center', fontsize=6.5)
            pdf.savefig(f)
            plt.close(f)
        for sh in shelves:
            no += 1
            layout_page(pdf, sh, no, name)
    return no
