"""What flows into the capacitors of the boards M36 and A15 when a contact or a bridge gives them 24 V: python inrush.py [--check | --test]

Six capacitors of 10 uF are nearly a short circuit for a moment. An output of R1 is a bridge DRV8870: above 3.7 A it lets go within 1.5 us and tries again after 3 ms. In between the processor empties what came in,
so a board without a limit never starts there. The relays of the cells close on it with their contacts still bouncing. So the M36 has a transistor behind its diode that opens slowly, and one wire of the gear motor M20G has 10 Ohm.
Without a word it writes made/inrush.csv, --check compares, --test takes the cure away and puts wrong parts in: each time a result has to turn red.
"""

import csv
import io
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'tools_drive')]
HIGH, USUAL = 26.4, 24.0  # V
DIODE = 0.35
LOAD = 0.015  # A that processor, driver and Hall sensors take as soon as they have 4.5 V. Data sheets
DIVIDER = 21e3  # Ohm between VM and 0 V: it measures the voltage
LET_GO, WAIT, AGAIN = 3.7, 1.5e-6, 3e-3  # DRV8870: A at least, s, s. Data sheet SLVSCY8B
CHOP, BLANK, OFF = 1.65, 2e-6, 25e-6  # A at which it cuts the current (VREF 1.65 V, 0.1 Ohm), s before it looks, s without current
RELAY = 10.0  # A of the contacts of a usual relay on such a board, for a heater
WAY = {'relay': (0.35, 8e-6), 'bridge': (0.95, 3e-6)}  # Ohm and H from the supply to the board: 10 and 3 m of wire there and back with a fuse, in the bridge both transistors and the shunt. Low on purpose
# P transistor of JMTQ170C04D: V at which it begins, A/V2. Data sheet: 1.0 to 2.5 V, figure 2 gives 4.5 A/V2
CORNERS = ((1.0, 3.0), (1.0, 12.0), (1.6, 4.5), (2.5, 3.0), (2.5, 12.0))


def parts():
    """uF of the board M36 and of the strip, and the parts that open the transistor, as the circuits have them."""
    import core

    kit = core.kit

    out = {}
    for name, kind in (('M36', 'M36'), ('A15', 'M20G')):
        m = kit.module(HERE.parent / name / 'circuit.py', 'c_' + name)
        P = [p for p in m.unit().parts if p['ref'] not in m.STUFF[kind]]
        out[kind] = dict(farad=1e-5 * sum(p['kind'] == 'CBULK' and p['nets']['1'] == 'VM' for p in P))
        by = {p['ref']: p for p in P}
        if 'Q4' in by:
            ohm = {'R100K': 1e5, 'R10K': 1e4, 'R1K': 1e3}
            size = {'C1U': 1e-6, 'C100N': 1e-7}
            out[kind] |= dict(up=ohm[by['R30']['kind']], down=ohm[by['R31']['kind']], slow=size[by['C19']['kind']])
    out['M20G']['wire'] = 10.0  # Ohm, in the wire P24 between its two pieces: design/Motors/inputs/own_bought.csv
    return out


def charge(way, farad, q, V=HIGH, begin=0.0, gate=0.0, corner=(1.6, 4.5), most=0.4):
    """Highest A, seconds until the board has 20 V, W that the transistor takes at most, times that the bridge has let go."""
    R, L = WAY[way]
    R += q.get('wire', 0.0)
    slow = 'slow' in q
    i, v, g, t = 0.0, begin, gate, 0.0
    top, hot, gone, over, blind, dark = 0.0, 0.0, 0, 0.0, 0.0, 0.0
    vth, k = corner
    full = 20.0 if begin < 15 else 25.0
    while t < most and v < full:
        c = farad * (0.95 - 0.5 * min(v, 25) / 25)  # X5R of 50 V in 1206 keeps about 45 % at 25 V
        taken = (LOAD if v > 4.5 else 0.0) + v / DIVIDER
        if dark > 0:  # nothing comes in
            v = max(v - taken * dark / c, 0.0)
            t, dark, i, over, blind = t + dark, 0.0, 0.0, 0.0, 0.0
            continue
        if slow and i < 1e-3 and g < vth:
            dt = 2e-5
        else:
            dt = 2e-6 if slow and k * max(g - vth, 0.0) ** 2 < 6 else 5e-8
        if slow:
            s = V - DIODE - i * R  # the source of the transistor. Its gate hangs between both resistors, the capacitor holds it back
            g += (s * q['up'] / (q['up'] + q['down']) - g) * dt / (q['slow'] * q['up'] * q['down'] / (q['up'] + q['down']))
            can = k * max(g - vth, 0.0) ** 2
            i = min(can, max(s - v, 0.0) / R) if dt > 5e-8 else min(can, max(i + (s - v) / L * dt, 0.0))
            hot = max(hot, i * (s - v)) if begin < 1 else 0.0
        else:
            i = max(i + (V - DIODE - v - i * R) / L * dt, 0.0)
        v += (i - taken) * dt / c
        t += dt
        top = max(top, i)
        if way == 'bridge':
            blind += dt
            over = over + dt if i > LET_GO else 0.0
            if over > WAIT:
                gone, dark = gone + 1, AGAIN
            elif blind > BLANK and i > CHOP:
                dark = OFF
    return top, t if v >= full else None, hot, gone


def rest(q, farad, seconds):
    """V of the board and V at the gate after a pause of the supply."""
    v, g, t, dt = USUAL, USUAL * q['up'] / (q['up'] + q['down']), 0.0, 1e-3
    while t < seconds:
        c = farad * (0.95 - 0.5 * v / 25)
        v = max(v - ((LOAD if v > 4.5 else 0.0) + v / DIVIDER) * dt / c, 0.0)
        g += (v * q['up'] / (q['up'] + q['down']) - g) * dt / (q['slow'] * q['up'] * q['down'] / (q['up'] + q['down']))
        t += dt
    return v, max(g, 0.0)


def table(P):
    out = []

    def say(what, value, unit, low=None, high=None):
        ok = (low is None or value >= low) and (high is None or value <= high)
        limit = 'only told' if low is None and high is None else f'at least {low:g}' if high is None else f'at most {high:g}'
        out.append([what, f'{value:.3g}', unit, limit, 'yes' if ok else 'no'])

    for name, q in P.items():
        C = q['farad']
        bare = dict(farad=C)
        for way in ('relay', 'bridge'):
            top, t, _, gone = charge(way, C, bare)
            say(f'{name} without a limit at a {way}: highest current', top, 'A')
            if way == 'bridge':
                say(f'{name} without a limit at a bridge of R1: times that the bridge lets go within 0.4 s, {"it starts" if t else "it never starts"}', gone, 'times')
        runs = [(w, corner, charge(w, f * C, q, corner=corner)) for w in ('relay', 'bridge') for corner in (CORNERS if 'slow' in q else CORNERS[:1]) for f in (0.8, 1.1)]
        say(f'{name}: highest current at a contact of a relay', max(r[2][0] for r in runs if r[0] == 'relay'), 'A', high=RELAY / 3)
        say(f'{name}: highest current at a bridge of R1', max(r[2][0] for r in runs if r[0] == 'bridge'), 'A', high=LET_GO / 1.2)
        say(f'{name}: times that the bridge lets go', max(r[2][3] for r in runs), 'times', high=0)
        say(f'{name}: longest time until it has 20 V', max(r[2][1] or 9 for r in runs), 's', high=0.1)
        if 'slow' in q:
            say(f'{name}: most that its transistor takes for about a millisecond', max(r[2][2] for r in runs), 'W', high=50)
            for pause in (0.005, 0.05, 0.5, 2.0):  # a contact that bounces, a switch at once, and with a rest
                v, g = rest(q, C, pause)
                top = max(charge('relay', C, q, begin=v, gate=g, corner=c)[0] for c in CORNERS)
                say(f'{name}: highest current when 24 V come back after {pause:g} s', top, 'A', high=None if pause == 0.05 else RELAY)
    return out


FAULTS = [
    ('no transistor on the M36', lambda P: [P['M36'].pop(k) for k in ('up', 'down', 'slow')]),
    ('100 nF instead of 1 uF at its gate', lambda P: P['M36'].update(slow=1e-7)),
    ('10 kOhm instead of 100 kOhm at its gate', lambda P: P['M36'].update(up=1e4, down=1e4)),
    ('no resistor in the wire of the M20G', lambda P: P['M20G'].pop('wire')),
    ('1 Ohm in the wire of the M20G', lambda P: P['M20G'].update(wire=1.0)),
]


def main():
    if '--test' in sys.argv:
        missed = 0
        for name, change in FAULTS:
            P = parts()
            change(P)
            red = [r[0] for r in table(P) if r[-1] == 'no']
            missed += not red
            print('found ' if red else 'MISSED', name + ':', red[0] if red else '')
        sys.exit(bool(missed))
    rows = table(parts())
    text = io.StringIO()
    csv.writer(text, lineterminator='\n').writerows([['what', 'value', 'unit', 'limit', 'ok'], *rows])
    path = HERE / 'made/inrush.csv'
    bad = [r for r in rows if r[-1] == 'no']
    if '--check' in sys.argv:
        if not path.exists() or path.read_text(encoding='utf-8') != text.getvalue():
            bad.append(['made/inrush.csv is not what this program gives', '', '', '', 'no'])
    else:
        path.write_text(text.getvalue(), encoding='utf-8', newline='\n')
    print(f'{len(rows)} results, {len(bad)} outside their limits')
    print(*(f'{r[0]}: {r[1]} {r[2]}, {r[3]}' for r in bad), sep='\n')
    sys.exit(bool(bad))


if __name__ == '__main__':
    main()
