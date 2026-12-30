"""Network leads of the cabinets: which way each one goes, how long it has to be, which length to buy, and the number on both its ends.
The first line reads its own lists with it. Places come from Electrical/Cabinets/layout.csv, so after a change of the cabinets electrical.py has to run once more: cabinets.py --check says so.
"""

import collections as C, csv, pathlib

E = pathlib.Path(__file__).resolve().parents[1] / 'Electrical'
SIZES = (0.5, 1.5, 5, 10, 15)  # m, leads that shops sell and that we buy
MIDDLE = {'D1': 1420, 'D2': 2900, 'power': 4300}  # mm along the aisle, the same places as in electrical.py
PLATE = 750  # mm, width of the plate
WIDE = 800  # mm, width of a cabinet
UNDER = 150  # mm from the plate down to the brush entry. Assumption
OUT = 100  # mm from a plug into the duct
SPARE = 1.1
RING = 'EtherCAT from drive to drive'
PC = 'power PC1'


def places(rows=None):
    """(cabinet, device) -> its row of the layout."""
    if rows is None:
        f = E / 'Cabinets/layout.csv'
        rows = list(csv.DictReader(open(f, encoding='utf-8-sig', newline=''))) if f.exists() else []
    return {(r['cabinet'], r['device']): r for r in rows}


def spot(L, dev, cab=None):
    """(cabinet, mm along the aisle, mm above the edge of the plate)."""
    c, _, d = dev.rpartition(' ')
    c = c or (dev[:2] if dev[:2] in MIDDLE else cab or 'power')
    r = L[c, d]
    if r['on'] != 'plate':  # on the left side wall
        return c, MIDDLE[c] - WIDE / 2, float(r['y']) + float(r['height']) / 2
    return c, MIDDLE[c] - PLATE / 2 + float(r['x']) + float(r['width']) / 2, float(r['y']) + float(r['height']) / 2


def way(L, a, b, cab=None):
    """(m, how it goes) from device a to device b."""
    (ca, xa, ya), (cb, xb, yb) = spot(L, a, cab), spot(L, b, cab)
    mm = abs(xa - xb) + 2 * OUT
    if ca == cb:
        return SPARE * (mm + abs(ya - yb)) / 1000, 'in the ducts of the cabinet'
    mm += ya + yb + 2 * UNDER + 500  # from the plate to the entry, 250 mm at each end
    return (
        SPARE * mm / 1000,
        f'down in {ca}, out through its brush entry, in the tray under the cabinets, in through the brush entry of {cb} and up',
    )


def size(m):
    return next((s for s in SIZES if s >= m), None)


def chain(units):
    """The way of the data: computer, all drives one after the other, computer."""
    line = [PC, *units, PC]
    return list(zip(line, line[1:]))


def buy(units):
    """Length of a lead -> pieces, for the drives and the computers beside the switch."""
    L = places()
    if not L or any(k not in L for k in ((u[:2], u) for u in units)):
        return C.Counter({0.5: len(units), 10: 1})  # the cabinets have not been drawn yet
    n = C.Counter(size(way(L, a, b)[0]) for a, b in chain(units))
    return n + C.Counter(size(way(L, f'power {d}', 'power SW1')[0]) for d in ('N1', 'PC2', 'PC3') if ('power', d) in L)


def table(wires, layout):
    """leads.csv: every network lead of these wires. The number stands on a sleeve at both ends."""
    L, out = places(layout), []
    for w in wires:
        if w['mm2'] != 'Cat 6':
            continue
        m, how = way(L, w['from_device'], w['to_device'], w['cabinet'])
        out.append(dict(label_at_both_ends=w['wire'], from_device=w['from_device'], from_terminal=w['from_terminal'], to_device=w['to_device'], to_terminal=w['to_terminal'], way_m=f'{m:.1f}', lead_m=size(m) or 'NONE', route=how, use=w['use']))  # fmt: skip
    return out


def short(rows, have):
    """What is wrong: no lead is long enough, or fewer are bought than the list needs. have: length -> pieces."""
    bad = [f"the lead {r['label_at_both_ends']} has to be {r['way_m']} m long, nothing on the list is" for r in rows if r['lead_m'] == 'NONE']  # fmt: skip
    need = C.Counter(float(r['lead_m']) for r in rows if r['lead_m'] != 'NONE')
    return bad + [f'{n} network leads of {m:g} m are needed, {have.get(m, 0):g} are bought' for m, n in need.items() if have.get(m, 0) < n]  # fmt: skip
