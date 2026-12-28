"""Settings of both step drives without any hardware: a stand-in drive that knows only the objects of its own manual, and keeps what it is sent.
The faulty drives must be found: one that forgets a value, one that does not know an object, and the settings of the wrong maker.
"""

import sys
import ethercat as e

# objects for one motor, copied from the two manuals (Xin Lichuan CL57E-4A; Rtelligent EST60X2 V2.02)
KNOWS = {
    'CL57E-4A': {(i, 0) for i in (0x2301, 0x2302, 0x2303, 0x230D, 0x2403, 0x2510, 0x2511, 0x2512, 0x2513, 0x2520)},
    'EST60X2': {(i, 0) for i in (0x2000, 0x2001, 0x2011, 0x2022, 0x2057)} | {(0x2007, i) for i in (1, 2, 3, 4)},
}


class Device:
    def __init__(s, make, forgets=None, lacks=None):
        s.v, s.make, s.forgets, s.lacks = {}, make, forgets, lacks

    def sdo_write(s, a, b, z):
        k = (a - 0x2000) % 0x800 + 0x2000, b
        if 0x2000 <= a < 0x4000 and (k not in KNOWS[s.make] or a == s.lacks or a - 0x2000 >= 0x800 * e.PLACES[s.make]):
            raise RuntimeError(f'object {a:04X}h does not exist')
        s.v[a, b] = bytes(len(z)) if a == s.forgets else z

    def sdo_read(s, a, b):
        return s.v[a, b]


def start(make, device, told=None):
    """None if the drive takes and keeps everything, else what the program says."""
    names = [f'X.{k + 1}' for k in range(e.PLACES[make])]
    facts = {
        n: dict(motor=m, brake=b) for n, m, b in zip(names, ('CS-42', 'CS-57', 'CS-20H', 'CS-42S'), ('yes', 'no') * 2)
    }
    m = e.Soem.__new__(e.Soem)
    m.m = type('Master', (), dict(slaves=[device]))()
    m.units, m.facts, m.read_back, m.notes = [names], facts, True, []
    was, e.STEP_DRIVE = e.STEP_DRIVE, told or make
    try:
        m._setup(0)
        return '; '.join(m.notes) or None
    except Exception as x:
        return str(x)
    finally:
        e.STEP_DRIVE = was


def listing(unit, facts):
    """What a drive was told to exchange: (objects to it, objects from it, mode of each motor), each object with its length in bits."""
    v = {}
    put = lambda a, b, x, k: v.__setitem__((a, b), x)
    e.setup(put, put, unit, facts)
    out = []
    for sm in (0x1C12, 0x1C13):
        L = []
        for i in range(v[sm, 0]):
            p = v[sm, i + 1]
            if v[p, 0] > 12:
                return f'{v[p, 0]} entries in {p:X}h, 12 fit'
            L += [v[p, k + 1] for k in range(v[p, 0])]
        out.append(L)
    return *out, [v[0x6060 + 0x800 * k, 0] for k in range(len(unit))]


def cells_too(bad):
    """The drives of the cells: a pump that keeps a speed, and drives that send the torque of their motors."""
    import cellbus, struct

    n = 0
    for c in cellbus.cells.CELLS:
        F = cellbus.facts(c)
        for u in e.layout(list(F)):
            n += 1
            got = listing(u, F)
            pump, tells = u[0] and F[u[0]].get('task') == 'speed', any(x and F[x].get('torque') for x in u)
            to, back = [(0x6040, 16), (0x60FF if pump else 0x607A, 32)], [(0x6041, 16), (0x6064, 32), (0x603F, 16), (0x60FD, 32)] + [(0x6077, 16)] * tells  # fmt: skip
            want = tuple([(a + 0x800 * k << 16) + b for k in range(len(u)) for a, b in L] for L in (to, back))
            if got[:2] != want or got[2] != [9 if pump else 8] * len(u):
                bad.append(f'{c}, {u}: {got}')
            bits = sum(v & 0xFF for v in want[1]) // 8
            if bits != len(u) * (struct.calcsize(e.TX) + 2 * tells):
                bad.append(f'{c}, {u}: {bits} bytes on the wire')
    F = {'P-U7': dict(motor='A6', brake='no', task='speed')}
    if listing(['P-U7'], {'P-U7': F['P-U7'] | dict(task='place')}) == listing(['P-U7'], F):
        bad.append('a pump that gets places instead of a speed was not found')
    return n


def main():
    bad = []
    k = cells_too(bad)
    for make in e.STEP:
        said = start(make, Device(make))
        if said:
            bad.append(f'{make}: {said}')
        current = 0x2303 if make == 'CL57E-4A' else 0x2000
        other = next(k for k in e.STEP if k != make)
        for what, d, told in (
            ('forgets the current', Device(make, forgets=current), None),
            ('forgets the current of motor 2', Device(make, forgets=current + 0x800), None),
            ('does not know the current', Device(make, lacks=current), None),
            ('gets the settings of the other maker', Device(make), other),
        ):
            if not start(make, d, told):
                bad.append(f'{make} that {what} was not found')
    names = ['D1-03.1', 'D1-03.2', 'D1-03.3', 'D1-04.3', 'S1']
    for places, want in ((4, 3), (2, 4)):
        L = e.layout(names, places)
        if len(L) != want or [n for u in L for n in u if n] != names or any(len(u) not in (1, places) for u in L):
            bad.append(f'layout with {places} motors on a drive: {L}')
    print(
        f'settings of the step drives: {len(e.STEP)} makers, 9 faulty drives, {k} drives of the cells, wrong {len(bad)}'
    )
    [print('  ', x) for x in bad]
    return bad


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
