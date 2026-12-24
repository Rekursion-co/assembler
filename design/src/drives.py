"""Size a motor for every driven axis from the recorded motion, the moved mass and the process force. Writes axes.csv.
Reads axes.txt (which item drives which motion), source.json, the study traces and the load inputs."""

import csv, json, math, re, sys, collections as C, pathlib

sys.dont_write_bytecode = True
import numpy as np, trace
from finalise import load_inputs

H = pathlib.Path(__file__).resolve().parents[1]
A = H.parents[1] / 'A75/Replication/Autonomy/Cell'
# Closed-loop step motors on 48 V, four to one EtherCAT drive (Lichuan CL57E-4A), 1000-line encoder. Build31 used 230 V servo kits at more than twice the price.
# CS-42: Leadshine 42CME06 (42CME08 with brake). Torque against speed read from the maker's curve of the open-loop twin at 36 V; we feed 48 V, which gives more at speed.
# CS-57: 57 mm, 2 Nm, 5 A (StepperOnline 23HS30-5004D-E1000 class). Its curve is an estimate for this class at 48 V: ask for the real curve before buying.
# Reserved room is that of the servo it replaces, so the shorter motor always fits. name, standstill Nm, rated Nm (same), highest rpm used, peak Nm (same), current A, current A, rotor kg cm2, flange mm, length mm, length with brake mm
MOTOR = [
    ('CS-42', 0.60, 0.60, 2400, 0.60, 2.5, 2.5, 0.077, 42.3, 97, 129),
    ('CS-57', 1.9, 1.9, 2400, 1.9, 5.0, 5.0, 0.48, 57, 118, 160),
    ('A6-100W', 0.32, 0.32, 4000, 1.12, 1.0, 1.0, 0.04, 40, 97, 129),
    ('A6-400W', 1.27, 1.27, 4000, 4.45, 1.0, 1.0, 0.27, 60, 118, 160),
]  # the 230 V servos stay where a step motor is too weak at speed: spindles, crane, crimp stroke
# Short motors for the rotary and feed drives of units.py, StepperOnline, magnetic encoder 1000 lines on the back. CS-42S 17HS19-2004-ME1K 51.5 mm long, CS-42P 17HS08-1004-ME1K 26 mm, CS-57S 23HS30-5004-ME1K 76 mm,
# CS-20H 8HY0001-7SK with hollow shaft 5/2.5 mm, 20 x 20 x 30 mm, no encoder. Torque against speed: the curves above scaled to the standstill torque, ask for the real ones. Rotor inertias: usual values for motors of this size.
MOTOR2 = {
    'CS-42S': ('CS-42S', 0.56, 0.56, 2400, 0.56, 2.0, 2.0, 0.082, 42.3, 52, 52),
    'CS-42P': ('CS-42P', 0.16, 0.16, 1500, 0.16, 1.0, 1.0, 0.015, 42.3, 24, 24),
    'CS-57S': ('CS-57S', 1.9, 1.9, 2400, 1.9, 5.0, 5.0, 0.48, 57, 76, 76),
    'CS-20H': ('CS-20H', 0.018, 0.018, 600, 0.018, 0.6, 0.6, 0.0016, 20, 30, 30),
}
# fixed drives: (machine, driven group or item): motor, gearing, turns of the motor per turn (or mm per turn of the motor), efficiency
OWNDRIVE = {
    ('A-Regrip-cradle', 'head'): ('CS-42S', '3:1 S3M belt', 3, 0.95),
    ('A-Service-holder', 'spin-1'): ('CS-42S', '10:1 gearbox and belt', 10, 0.88),
    ('C-Dry-pattern-bench', 'drive'): ('CS-42S', '3:1 S3M belt', 3, 0.95),
    ('E-Drive', 'spin'): ('CS-42S', '3:1 S3M belt', 3, 0.95),
    ('E-Metrology', 'spin'): ('CS-42P', 'direct', 1, 1.0),
    ('E-Rotary', 'shoe'): ('CS-42P', 'direct', 1, 1.0),
    ('E-Winder', 'spin'): ('CS-42S', '3:1 S3M belt', 3, 0.95),
    ('E-Winder', 'roller'): ('CS-42S', 'direct', 1, 1.0),
    ('H-Assembly-jig', 'feed-25'): ('CS-42S', '2:1 S3M belt', 2, 0.95),
    ('H-Form-press', 'fold'): ('CS-57S', '20:1 gearbox', 20, 0.90),
    ('N06', 'turn-1'): ('CS-42S', '2:1 S3M belt', 2, 0.95),
    ('N07', 'payoff'): ('CS-57S', '5:1 gearbox', 5, 0.92),
    ('N08', 'theta'): ('CS-20H', 'direct', 1, 1.0),
    ('N11', 'bit'): ('CS-42S', '10:1 gearbox and belt', 10, 0.88),
    ('N19', 'camkey'): ('CS-42S', '20:1 gearbox and belt', 20, 0.86),
    ('N19', 'outerkey'): ('CS-42S', '20:1 gearbox', 20, 0.90),
    ('N19', 'innerkey'): ('CS-42S', '20:1 gearbox', 20, 0.90),
    ('N07', 'ram-1'): ('CS-57S', 'ball screw 5 mm lead with 5:1 gearbox, 16 mm screw', 1.0, 0.81),
    ('N07', 'ram1'): ('CS-57S', 'ball screw 5 mm lead with 5:1 gearbox, 16 mm screw', 1.0, 0.81),
    ('E-Winder', 'Payoff brake'): ('CS-42S', '5:1 gearbox to the 100 mm reel', 62.8, 0.92),
    ('H-Polymer', 'dry feed encoder'): ('CS-42S', 'geared extruder, 7.5 mm lead', 7.5, 0.8),
    ('N01', 'transfer belt-1'): ('CS-42S', 'flat belt 60 mm/rev', 60, 0.9),
    ('N07', '-1strip indexer'): ('CS-42S', 'sprocket wheel, 40 mm lead', 40, 0.95),
    ('N07', 'drive base'): ('CS-57S', 'rubber roll, 94.25 mm lead', 94.25, 0.95),
    ('N17', 'Powered belt -86'): ('CS-42S', 'belt 60 mm/rev', 60, 0.9),
    ('N18', 'Powered track0-1'): ('CS-42S', 'belt 60 mm/rev', 60, 0.9),
    ('N18', 'Receiver belt-1'): ('CS-42S', 'belt 60 mm/rev', 60, 0.9),
    ('N11', 'tray'): ('CS-42S', 'belt 50 mm/rev', 50, 0.92),
    ('N20', 'belt-1'): ('CS-42S', 'belt 60 mm/rev', 60, 0.92),
}
BYBELT = {('N11', 'tray'), ('N20', 'belt-1')}  # linear axes that are conveyors of units
GENTLE = {
    ('N06', 'turn-1'): 6.0,
    ('E-Metrology', 'spin'): 4.0,
    ('E-Rotary', 'shoe'): 6.0,
}  # rad/s2: the measured rotor starts gently, one turn in 3 s
JFIX = {
    ('E-Metrology', 'spin'): 0.003
}  # kg m2, calculated: 1.27 kg rotor of 108 mm turning about its own centre. The trace gives it 205 mm away from the spindle, where it lies before it is brought in
NOSEAL = {
    'transfer belt-1',
    'Powered track0-1',
    'Receiver belt-1',
    'Powered belt -86',
    '-1strip indexer',
    'drive base',
    'Payoff brake',
    'Heater fan',
}  # ball bearings, no slide seals to drag
SLOWPRESS = {
    ('N07', 'ram-1'),
    ('N07', 'ram1'),
}  # 5 kN only over the last 3 mm at 5 mm/s, the way there and back at 20 mm/s
CURVE = {
    'CS-42': ([0, 600, 1000, 1500, 2000, 2400], [0.60, 0.45, 0.38, 0.33, 0.27, 0.24]),
    'CS-57': ([0, 600, 1000, 1500, 2000, 2400], [1.9, 1.4, 1.0, 0.65, 0.45, 0.35]),
}
RATED = 3000.0  # servo, rpm; above it the torque falls with constant power
CONT, PEAK = (
    1.8,
    1.5,
)  # margin of the curve over the lasting and over the highest load. A step motor loses its place without margin
CURVE.update(
    {
        k: (
            CURVE['CS-57' if '57' in k else 'CS-42'][0],
            [v * M2_[1] / (1.9 if '57' in k else 0.6) for v in CURVE['CS-57' if '57' in k else 'CS-42'][1]],
        )
        for k, M2_ in MOTOR2.items()
    }
)


def avail(name, rpm):
    """Lasting and highest torque at a speed."""
    if name in CURVE:
        a = float(np.interp(rpm, *CURVE[name]))
        return a * PEAK / CONT, a
    m = next(m for m in MOTOR if m[0] == name)
    fall = min(1.0, RATED / max(rpm * 1.2, 1.0))
    return m[2] * fall, m[4] * fall


def slowest(name, rpm, T, Tp, least=0.45):
    """Highest speed up to rpm at which this motor turns the load with full margin; None if it would have to go slower than the given share."""
    if name not in CURVE:
        a, b = avail(name, rpm)
        return rpm if rpm * 1.2 <= 4000 and a >= 1.5 * T and b >= 1.5 * Tp else None
    top = min(rpm, 2400.0)
    w = top
    while w >= least * rpm:
        a = avail(name, w)
        if a[0] >= PEAK * T and a[1] >= PEAK * Tp:
            return w
        w -= 0.02 * rpm
    return None


TERM = {
    'CS-42': ('4-axis EtherCAT step drive', 1, 1),
    'CS-57': ('4-axis EtherCAT step drive', 1, 1),
    'A6-100W': ('A6-EC drive', 1, 1),
    'A6-400W': ('A6-EC drive', 1, 1),
    **{k: ('4-axis EtherCAT step drive', 1, 1) for k in MOTOR2},
}
# Purchased transmissions: kind, travel per motor turn mm, efficiency, usable on a vertical axis
GEAR = [
    ('ball screw 20 mm lead', 20, 0.90),
    ('ball screw 10 mm lead', 10, 0.90),
    ('ball screw 5 mm lead', 5, 0.88),
    ('ball screw 2 mm lead', 2, 0.75),
    ('ball screw 5 mm lead with 5:1 gearbox', 1, 0.81),
    ('ball screw 5 mm lead with 10:1 gearbox', 0.5, 0.79),
    ('belt 60 mm/rev with 5:1 gearbox', 12, 0.85),
    ('belt 60 mm/rev with 10:1 gearbox', 6, 0.85),
    ('belt 60 mm/rev with 3:1 gearbox', 20, 0.85),
    ('belt 60 mm/rev', 60, 0.90),
]
RACK = {
    ('N20', 'belt-1'): [('belt 60 mm/rev with 5:1 gearbox', 12, 0.85)],
    ('N01', 'cart'): [('rack module 2 with 25 tooth pinion and 20:1 gearbox', 7.854, 0.88)],
    ('N01', 'lift'): [('belt 100 mm/rev with 15:1 worm gearbox', 6.667, 0.80)],
    ('N11', 'tray'): [('belt 60 mm/rev', 60, 0.90), ('belt 60 mm/rev with 5:1 gearbox', 12, 0.85)],
    ('E-Conversion', 'scan'): [('belt 60 mm/rev', 60, 0.90)],
    ('N18', 'cart'): [('belt 60 mm/rev with 5:1 gearbox', 12, 0.85)],
    ('N20', 'travel'): [('belt 60 mm/rev', 60, 0.90)],
    ('N05', 'N05r5'): [('rack module 1 with 20 tooth pinion and 5:1 gearbox', 12.57, 0.88)],
}  # drive on the moving truck, rack on the floor plate
SCREW = (8, 10, 12, 16)  # ball screw diameters offered, mm


def screw(st, lead, rpm):
    """Smallest screw that stays 20% below its first whip speed (fixed and supported ends) and below 100,000 mm rpm."""
    L = st + 80
    return next(
        (d for d in SCREW if d >= 0.5 * lead and 15.1e7 * 0.85 * d / L**2 * 0.8 >= rpm and d * rpm <= 1e5), None
    )


RATIO = [
    ('5:1 gearbox', 5, 0.92),
    ('10:1 gearbox', 10, 0.92),
    ('20:1 gearbox', 20, 0.90),
    ('50:1 strain wave gear', 50, 0.75),
    ('direct', 1, 1.0),
]
ACC, SF_T, SF_V, MU, JR = (
    500.0,
    1.5,
    1.2,
    0.02,
    20.0,
)  # mm/s2 (study law), torque and speed margin, guide friction, load to rotor inertia limit
# Process force on an axis, N, and where the study states it. Others carry their own weight, friction and 20 N of cable, seal and contact drag.
PROC = {
    ('A-Datum-press', 'ram'): (350, 'study: 290 N at seat plus 30 N to the limit'),
    ('H-Stock-saw', 'feed', 'x'): (10, 'slides a 1.3 kg bar 8 mm: 4 N at friction 0.3, doubled'),
    ('A-Regrip-cradle', 'hook-1', 'z'): (355, 'highest recorded handling force'),
    ('A-Regrip-cradle', 'hook-1', 'x'): (10, 'hook on a ball rail, holds by its lip and not by squeezing'),
    ('A-Regrip-cradle', 'hook1', 'x'): (10, 'hook on a ball rail, holds by its lip and not by squeezing'),
    ('A-Regrip-cradle', 'hook-1', 'y'): (30, 'carries the tray, no process force: rail seals and cable'),
    ('C-Receiver-adapter', 'ram'): (20, 'study: 11 N proof'),
    ('H-Assembly-jig', 'feed-25'): (60, 'study: 60 N through the holders'),
    ('H-Datum-fixture', 'lift'): (30, 'study: 29.5 N static'),
    ('H-Finger-jig', 'pull'): (12, 'study'),
    ('H-Finger-jig', 'hook-1'): (20, 'study'),
    ('H-Finger-jig', 'hook1'): (20, 'study'),
    ('H-Form-press', 'die'): (700, 'study bending moment 4.2 Nm over a 6 mm lip'),
    ('H-Form-press', 'pick'): (0, ''),
    ('H-Stock-saw', 'spin'): (355, 'highest recorded cutting or handling force'),
    ('H-Stock-saw', 'jaw'): (355, 'same'),
    ('H-Stock-saw', 'feed'): (355, 'same'),
    ('H-Mill-drill', 'table'): (355, 'same'),
    ('H-Mill-drill', 'saddle'): (355, 'same'),
    ('H-Mill-drill', 'bit'): (355, 'same'),
    ('H-Mill-drill', 'jaw'): (355, 'same'),
    ('H-Turning', 'tool'): (355, 'same'),
    ('H-Turning', 'lift'): (600, 'calculated: opens a spring chuck that holds the parting torque twice over'),
    ('H-Finishing', 'Z'): (100, 'calculated: presses the edge cutter in'),
    ('H-Finishing', 'Z', 'x'): (200, 'calculated: 0.3 mm edge break in steel, worn cutter'),
    ('H-Finishing', 'Z', 'y'): (200, 'calculated: 0.3 mm edge break in steel, worn cutter'),
    ('N07', 'cut'): (500, 'calculated 200 N for 0.5 mm2 stranded wire, 500 N fitted'),
    ('N16', 'pins'): (
        20,
        'calculated: presses the four pins against the board. The blade force of 90 N stands on the flat end of the wedge, not on the actuator',
    ),
    ('N16', 'lift'): (100, 'calculated 90 N: 180 mm blade at 0.5 N/mm'),
    ('C-Passive-scanner', 'key0'): (9, 'study: 8.5 N'),
    ('C-Passive-scanner', 'key1'): (9, 'study'),
    ('C-Passive-scanner', 'key2'): (9, 'study'),
    ('C-Passive-scanner', 'key3'): (9, 'study'),
    ('N01', 'jaw-1', 'x'): (
        100,
        'calculated 60 N: 12 kg stopped at 5 m/s2 between two rubber faces at friction 0.5, 100 N fitted',
    ),
    ('N01', 'jaw1', 'x'): (100, 'calculated 60 N, as the other jaw'),
    ('E-Winder', 'knife'): (40, 'calculated 39 N: 0.5 mm copper wire at 200 N/mm2'),
    ('N07', 'jaw1'): (20, 'light grip on one wire'),
    ('N07', 'strip-1', 'x'): (35, 'calculated 31 N: closes two blades over a 1:4 ramp and draws the insulation off'),
    ('N10', 'jaw-1', 'x'): (30, 'calculated 20 N: 1 kg nest at friction 0.5'),
    ('N10', 'ram'): (60, 'calculated 60 N: bends the 0.4 mm sheet and peels the part'),
    ('N04', 'long'): (50, 'calculated 21 N: slides 2.92 kg and passes the detent, 50 N fitted'),
    ('N12', 'L'): (2000, 'study'),
}
TORQ = {
    ('H-Mill-drill', 'bit'): 0.233,
    ('H-Turning', 'spin'): 1.25,
    ('H-Stock-saw', 'spin'): 2.3,
    ('H-Form-press', 'fold'): 8.4,
    ('N19', 'camkey'): 1.2,
    ('N19', 'outerkey'): 1.2,
    ('N19', 'innerkey'): 1.2,
    ('N08', 'theta'): 0.005,
    ('E-Metrology', 'spin'): 0.04,
    ('E-Rotary', 'shoe'): 0.04,
    ('N20', 'arm'): 1.0,
    ('N06', 'turn-1'): 0.5,
    ('A-Service-holder', 'spin-1'): 1.2,
    ('N11', 'bit'): 1.2,
    ('H-Assembly-jig', 'feed-25'): 0.3,
    ('N07', 'payoff'): 0.2,
    ('E-Winder', 'roller'): 0.1,
}  # Nm at the driven shaft
RPM = {
    ('H-Mill-drill', 'bit'): 3000,
    ('H-Turning', 'spin'): 900,
    ('H-Stock-saw', 'spin'): 600,
    ('A-Service-holder', 'spin-1'): 160,
    ('N11', 'bit'): 160,
    ('H-Assembly-jig', 'feed-25'): 500,
    ('N07', 'payoff'): 300,
    ('E-Winder', 'roller'): 600,
}
# Continuous feeds: force N, speed mm/s, load kg
FEED = {
    'transfer belt': (24, 100, 6),
    'drive base': (40, 500, 1),
    'indexer': (30, 100, 0.5),
    'applicator': (5000, 25, 1, 0.1),
    'index peel': (15, 50, 0.3),
    'Powered belt': (48, 150, 12),
    'Powered track': (24, 150, 6),
    'belt-1': (24, 150, 6),
    'Bucket': (40, 100, 5),
    'dry feed': (40, 60, 0.5),
    'Payoff brake': (4, 100, 0.5),
    'Heater fan': (2, 5000, 0.05),
}
DRUM = {
    'Payoff brake': [
        ('3:1 toothed belt to the 100 mm reel', 104.7, 0.95),
        ('5:1 toothed belt to the 100 mm reel', 62.8, 0.95),
    ],
    'Heater fan': [('direct', 100, 1.0)],
}  # wire pull 4 N at 50 mm radius; impeller 0.03 Nm at 3000 rpm
# Cutting spindles: ordinary servos. Torque is for a sharp tool, the 1.5 margin of size() carries it to the trip. ISCAR kc1 700, mc 0.25 for aluminium.
SPINDLE = {
    ('H-Mill-drill', 'bit'): [('direct', 1, 1.0)],
    ('H-Turning', 'spin'): [('3:1 toothed belt', 3, 0.95)],
    ('H-Stock-saw', 'spin'): [('5:1 gearbox', 5, 0.92), ('5:1 toothed belt', 5, 0.94)],
}
FRAME = {('N17', 'head', 'x'): 40}  # largest motor flange that fits, mm
CASCADE = {
    ('N19', 'down', 'z'): (
        2,
        4.5,
        'moves the first of two belt-coupled stages, so half the travel at twice the load. 4.5 kg with its three key motors',
    ),
    ('N19', 'seal', 'z'): (
        3,
        1.0,
        'moves the first of three belt-coupled stages, so a third of the travel at three times the load',
    ),
}
UNIT = {('N16', 'Pressure servo'): ('Actuonix L12-30-210-12-I', 2, 'two side by side give 160 N, 90 N is needed')}
BRIEF = {
    ('H-Turning', 'lift', 'z'): (
        100.0,
        0.35,
        'full force only while the chuck is held open, under a third of the cycle',
    ),
    ('N17', 'head', 'x'): (330.0, 1.0, 'limited to 330 mm/s so that a 40 mm motor does it, the 60 mm one has no room'),
}
SLOW = {
    ('N01', 'lift'): (
        275.0,
        60.0,
        'study: 60 kg. 0.275 m/s instead of 0.35, so that the 400 W motor does it: 2 s more per lift',
    )
}
OWN = {
    ('N16', 'pins'): 26.0,
    ('H-Stock-saw', 'jaw'): 4.0,
    ('H-Mill-drill', 'jaw'): 8.0,
    ('N07', 'jaw1'): 10.0,
    ('N01', 'jaw-1'): 122.0,
    ('N01', 'jaw1'): 122.0,
    ('A-Lead-comb', 'jaw1'): 3.0,
    ('E-Harness', 'jaw1'): 3.0,
}  # clamp rides on a moving table: its own stroke, not the table's travel


def axes():
    cur = None
    out = []
    for l in open(H / 'inputs/axes.txt', encoding='utf-8'):
        l = l.rstrip()
        if not l or l[0] == '#':
            continue
        if '|' not in l:
            cur = l
            continue
        f = [x.strip() for x in l.split('|')] + [''] * 3
        if l[0] == '+':
            out.append(dict(machine=f[0][1:], axis='', group='', type=f[1], items=f[2], brake=f[3], note=f[4]))
        else:
            a, g = f[0].split(':')
            out.append(dict(machine=cur, axis=a, group=g, type=f[1], items=f[2], brake=f[3], note=f[4]))
    return out


LEFT = []


def motion(m, q, X):
    """Stroke of every axis and the mass that rides on it, from the recorded poses."""
    P = C.defaultdict(float)
    for p in q['parts']:
        P[p['group']] += p['product_g'] / 1000
    seq = [s['move'] for t in trace.run(m)['traces'].values() for s in t if 'move' in s]
    res = {}
    for n, ax in enumerate('xyz'):

        def tr(h):
            v = np.array([float(s[h][n]) if h in s else 0.0 for s in seq]) if seq else np.zeros(1)
            return v - v[0]

        T = {h: tr(h) for h in P}
        base = [x for x in X if x['axis'] == ax]
        for x in sorted(base, key=lambda x: -np.ptp(T.get(x['group'], np.zeros(1)))):
            v = T.get(x['group'])
            if v is None:
                raise SystemExit(f"{m} {x['group']} is not a group")
            res[id(x)] = [float(np.ptp(v)), 0.0, 0.0]
        if not base:
            continue
        B = np.array([T[x['group']] for x in base]).T
        for h, v in T.items():
            if np.ptp(v) < 1e-6:
                continue
            c = np.zeros(B.shape[1])
            e = v.copy()  # best fit with every coefficient within +-1.05
            for _ in range(300):
                for i in range(B.shape[1]):
                    bb = B[:, i] @ B[:, i]
                    if bb > 1e-9:
                        n_ = min(1.05, max(-1.05, c[i] + (e @ B[:, i]) / bb))
                        e = e - (n_ - c[i]) * B[:, i]
                        c[i] = n_
            if np.max(np.abs(e)) > max(
                3.0, 0.15 * np.ptp(v)
            ):  # work that is handed over: charge it to every axis that ever carries it
                dv = np.diff(v)
                hit = False
                for i, x in enumerate(base):
                    db = np.diff(B[:, i])
                    c[i] = 1.0 if np.any((np.abs(dv) > 0.5) & (np.abs(dv - db) < 0.05)) else 0.0
                    hit |= c[i] > 0
                if not hit and h not in {p['group'] for p in q['parts'] if p['payload']}:
                    LEFT.append((m, ax, h, round(float(np.ptp(v)), 1)))
            for x, k in zip(base, c):
                if abs(k) > 0.05 and np.ptp(v) > 0.05:
                    res[id(x)][1] += P[h] * k * k
                    res[id(x)][2] += P[h] * abs(k)
    for x in X:
        if x['axis'] == 'r':
            a = []
            r = 0.0
            for s in seq:
                e = s.get(x['group'])
                a.append(float(e[4]) if e and len(e) > 4 else 0.0)
            J = 0.0
            c = q['spin'].get(x['group'])
            ride = {x['group']} | {
                h
                for h in P
                if h != x['group']
                and max(a) > min(a)
                and all((float(s[h][4]) if h in s and len(s[h]) > 4 else 0.0) == b for s, b in zip(seq, a))
            }
            for p in q['parts']:
                if p['group'] not in ride or not c:
                    continue
                k = c[0] if isinstance(c[0], int) else 'xyz'.index(c[0])
                o = [i for i in range(3) if i != k]
                d2 = sum((p['centre'][i] - c[1][i]) ** 2 + p['size'][i] ** 2 / 12 for i in o)
                J += p['product_g'] / 1000 * d2 * 1e-6
            res[id(x)] = [max(a) - min(a) if a else 0.0, J, P.get(x['group'], 0.0)]
    return res


def size(
    x,
    st,
    m1,
    mg,
    force,
    vert,
    tq=0.3,
    rpm=0,
    vmax=0,
    jr_max=JR,
    sfv=SF_V,
    duty=1.0,
    gears=None,
    frame=99,
    drag=20,
    motors=None,
    ar=20.0,
):
    """Smallest motor and transmission that meets speed, continuous and peak torque and the inertia ratio."""
    best = None
    for n, M in enumerate(motors or MOTOR):
        name, T0, Tn, rpm_n, Tp, I0, Ip, Jm, *_ = M
        if M[8] > frame + 2.3:
            continue
        term, It, Itp = TERM[name]
        jm = Jm * 1e-4
        for g in (
            gears or RATIO
            if x['axis'] == 'r'
            else gears or [q for q in GEAR if x['axis'] or force > 1000 or 'belt' in q[0]]
        ):
            if x['axis'] == 'r':
                gn, i, eta = g
                if 'strain' in gn and tq < 5:
                    continue  # 55 mm across: only where the torque needs it
                t = max(0.4, math.sqrt(5.7735 * math.radians(max(st, 1)) / ar))
                w = (rpm or 1.875 * math.radians(st) / t * 60 / 2 / math.pi) * i
                al = ar
                jr = m1 / i / i / jm
                Tpeak = (m1 * al + tq) / i / eta + jm * al * i
                T = max(tq / i / eta, Tpeak * 0.5)
            else:
                gn, lead, eta = g
                if vert and gn == 'belt 60 mm/rev':
                    continue
                t = math.sqrt(5.7735 * max(st, 0.5) / ACC)
                v = vmax or 1.875 * st / t
                w = v / lead * 60
                k = lead / 2 / math.pi / 1000
                F0 = force + drag + MU * m1 * 9.81 + (mg * 9.81 if vert else 0)
                Fa = m1 * ACC / 1000
                jr = m1 * k * k / jm
                al = ACC / lead * 2 * math.pi
                ds = None
                Js = 0.0
                if 'screw' in gn:
                    s_ = lead * (5 if '5:1' in gn else 10 if '10:1' in gn else 1)
                    ds = screw(st, s_, w * lead / s_)
                    if ds is None:
                        continue
                    Js = math.pi / 32 * 7850 * (st + 80) * 1e-3 * (ds * 1e-3) ** 4 / (s_ / lead) ** 2
                    jr += Js / jm
                T = F0 * k / eta
                Tpeak = (F0 + Fa) * k / eta + (1.3 * jm + Js) * al
                T = math.sqrt((T * T + 0.3 * (Tpeak - T) ** 2) * duty)
            w0 = w
            w = slowest(name, w, T, Tpeak, 0.98 if rpm or vmax else 0.45)
            if w is None or jr > jr_max:
                continue
            Tc, Tpk = avail(name, w)
            c = (
                n,
                0.3 * (w0 / max(w, 1) - 1)
                + Tpeak / Tpk
                + 0.02 * (gears or RATIO if x['axis'] == 'r' else gears or GEAR).index(g),
            )
            if best is None or c < best[0]:
                best = (
                    c,
                    dict(
                        motor=name,
                        gearing=gn + (f', {ds} mm screw' if x['axis'] != 'r' and ds else ''),
                        terminal=term,
                        motor_rpm=round(w),
                        torque_Nm=round(T, 3),
                        peak_Nm=round(Tpeak, 3),
                        torque_SF=round(Tc / T, 1),
                        peak_SF=round(Tpk / Tpeak, 1),
                        speed_SF=round(rpm_n / max(w, 1), 1),
                        inertia_ratio=round(jr, 1),
                        run_A=round(I0 * T / T0, 2),
                        peak_A=round(Ip * Tpeak / Tp, 1),
                        watts=round(T * w * 2 * math.pi / 60 / 0.8 + 3 * (I0 * T / T0) ** 2 * 0.3, 1),
                    ),
                )
        if best:
            break
    return best[1] if best else None


# small actuators by the maker's data sheet: side load 40 N at 30 mm stroke, 30 N at 50, 15 N at 100; repeats within 0.2, 0.3, 0.5 mm; at most 20 % of the time moving. These carry too much off centre, must repeat better, or were the L16 without a controller of its own
STEPPED = {
    ('N04', 'head', 'z'),
    ('N15', 'feed', 'z'),
    ('N19', 'seal', 'z'),
    ('N19', 'down', 'z'),
    ('S-Reference-witness', 'index', 'x'),
    ('H-Finishing', 'Z', 'z'),
}
MICRO = [
    ('Actuonix L12-30-50-12-I', 22, 28),
    ('Actuonix L12-30-100-12-I', 42, 28),
    ('Actuonix L12-30-210-12-I', 80, 28),
    ('Actuonix L12-50-50-12-I', 22, 47),
    ('Actuonix L12-50-100-12-I', 42, 47),
    ('Actuonix L12-50-210-12-I', 80, 47),
    ('Actuonix L12-100-50-12-I', 22, 95),
    ('Actuonix L12-100-100-12-I', 42, 95),
    ('Actuonix L12-10-210-12-P', 80, 8),  # not made with the controller inside: the maker's board LAC goes with it
]  # rated N, usable stroke mm
SHORT_ = {('N16', 'pins'), ('N07', 'jaw1')}  # levers and cranks in slideown.py: 10 mm of stroke are enough
WEDGE = {
    ('N10', 'ram'): (1.0, 1.0, 'two actuators side by side under the crown ram', 2),
    ('N16', 'pins'): (
        1.0,
        1.0,
        'one actuator turns two shafts whose 28 mm arms stand upright at the top, so the blade force does not reach it',
        1,
    ),
    ('N17', 'head'): (
        0.5 / 0.95,
        0.5,
        'two actuators, the head hangs on moving rollers in two toothed belts, 2 to 1. Two 8 mm pins in bronze bushes guide it',
        2,
    ),
}  # force share, rise per travel
TANGENT = {('N16', 'turn'): (200.0, 2.0)}  # fine turn made by a screw pushing at this radius mm, over this many degrees


def build():
    g, force, proc = load_inputs()
    X = axes()
    rows = []
    by = C.defaultdict(list)
    for x in X:
        by[x['machine']].append(x)
    for m, xs in by.items():
        R = motion(m, g[m], xs)
        for n, x in enumerate(xs, 1):
            it = [i.strip() for i in x['items'].split(', ')] if x['items'] else []
            st, m1, mg = R.get(id(x), (0.0, 0.5, 0.5))
            vert = x['axis'] == 'z'
            st = OWN.get((m, x['group']), st)
            row = dict(
                machine=m,
                axis=f"{m}/{(x['axis'] or 'f').upper()}{n}",
                dir=x['axis'] or 'feed',
                group=x['group'],
                type=x['type'],
                items=x['items'],
                motors=0,
                stroke=round(st, 1),
                unit='deg' if x['axis'] == 'r' else 'mm',
                moved_kg=round(mg, 2),
                force_N=0,
                brake=x['brake'],
                note=x['note'],
            )
            if x['type'] in ('servo', 'micro'):
                ganged = 'ganged' in x['note']
                k = 1 if (m, x['group']) in {('N18', 'cart')} else len(it)
                row['motors'] = k
                share = 1 / k if ganged else 1
                F, src = (
                    (PROC.get((m, x['group'], x['axis'])) or PROC.get((m, x['group']), (0.0, '')))
                    if x['axis'] != 'r'
                    else (0.0, '')
                )
                sl = SLOW.get((m, x['group']))
                kw = {}
                if x['axis'] == 'r':
                    kw = dict(
                        tq=TORQ.get((m, x['group']), 0.1),
                        rpm=RPM.get((m, x['group']), 0),
                        ar=GENTLE.get((m, x['group']), 20.0),
                    )
                    m1 = JFIX.get((m, x['group']), m1)
                    row['force_N'] = kw['tq']
                    row['force_source'] = 'Nm at the driven shaft'
                if not x['axis']:
                    fd = next(v for k_, v in FEED.items() if any(k_ in i_ for i_ in it))
                    F, vm, m1 = fd[:3]
                    mg = 0
                    kw = dict(vmax=vm, duty=(fd + (1,))[3])
                    src = 'calculated, see forces.csv' if fd[0] < 5000 else 'study: 5 kN over 3 mm'
                if not x['axis'] and it[0] in DRUM:
                    kw.update(gears=DRUM[it[0]])
                if not x['axis'] and it[0] in NOSEAL:
                    kw['drag'] = 2
                if sl and x['axis'] == 'z':
                    kw['vmax'], m1, src = sl
                    mg = m1
                    row['moved_kg'] = mg
                if (m, x['group']) in RACK:
                    kw.update(
                        gears=RACK[m, x['group']], **({'vmax': 200.0} if (m, x['group']) == ('N01', 'cart') else {})
                    )
                    row['note'] = (
                        'limited to 200 mm/s, so the 5 mm bumpers stop it from full speed at 2.2 kN'
                        if (m, x['group']) == ('N01', 'cart')
                        else x['note']
                    )
                if (m, x['group'], x['axis']) in BRIEF:
                    kw['vmax'], kw['duty'], row['note'] = BRIEF[m, x['group'], x['axis']]
                if (m, x['group'], x['axis']) in FRAME:
                    kw['frame'] = FRAME[m, x['group'], x['axis']]
                if (m, x['group']) in SPINDLE and x['axis'] == 'r':
                    kw['gears'] = SPINDLE[m, x['group']]
                if x['axis'] != 'r':
                    row['force_source'] = src
                if x['axis'] != 'r':
                    row['force_N'] = round(F)
                if (m, x['group']) in TANGENT:
                    rad, deg = TANGENT[m, x['group']]
                    st = rad * math.radians(deg)
                    m1 = m1 / (rad / 1000) ** 2
                    mg = 0
                    x = dict(x, axis='t')
                    row.update(
                        force_N=27,
                        force_source='calculated 13 N: friction of the 9 kg table, doubled',
                        note=f'pushes the table {rad:.0f} mm from its centre over {deg} degrees; the camera closes the loop and a spring takes up the play',
                    )
                    F = 27
                    vert = False
                if (m, x['group']) in WEDGE and vert and (m, x['group'], 'z') not in STEPPED:
                    k = (*WEDGE[m, x['group']], 2)[3]
                    row['motors'] = k
                    share = WEDGE[m, x['group']][0] / k
                    st = st / WEDGE[m, x['group']][1]
                    row['note'] = WEDGE[m, x['group']][2]
                if (m, x['group'], x['axis']) in STEPPED:
                    row['type'] = 'servo'
                    row['note'] = 'step motor and rail: too much weight off centre, or too exact, for a small actuator'
                    row['brake'] = 'brake' if vert else ''
                    kw.pop('gears', None)
                elif x['type'] == 'micro' and x['axis'] != 'r' and x['axis']:
                    need = (F + 10 + 0.05 * m1 * 9.81 + (mg * 9.81 if vert else 0)) * share
                    if (m, x['group'], x['axis']) in CASCADE:
                        n_, kg, why = CASCADE[m, x['group'], x['axis']]
                        need = (F + 10 + kg * 9.81) * n_
                        st = st / n_
                        row['moved_kg'] = kg
                        row['note'] = why
                    c = next((c for c in MICRO if c[1] >= 1.5 * need and st <= c[2]), None)
                    if c:
                        row.update(
                            motor=(
                                c[0]
                                if (m, x['group']) not in SHORT_
                                else c[0].replace('L12-30', 'L12-10').replace('-10-210-12-I', '-10-210-12-P')
                            ),
                            gearing='built-in screw',
                            terminal='24 V output with position feedback',
                            torque_SF=round(c[1] / need, 1),
                            run_A=0.25,
                            watts=3,
                        )
                        rows.append(row)
                        continue
                    row['type'] = 'servo'
                    row['note'] = (
                        row['note'] + '; ' if row['note'] else ''
                    ) + 'force or stroke too large for a small actuator'
                    if x['brake'] == 'self-locking':
                        row['brake'] = 'brake'
                own_ = OWNDRIVE.get((m, x['group'])) or (OWNDRIVE.get((m, it[0])) if not x['axis'] else None)
                if own_ and (x['axis'] in ('', 'r') or (m, x['group']) in SLOWPRESS | BYBELT):
                    kw.update(motors=[MOTOR2[own_[0]]], gears=[own_[1:]], jr_max=1e9)
                    kw.pop(
                        'frame', None
                    )  # a step motor pulls a heavier wheel as long as the ramp stays below its torque; size() counts that
                if (m, x['group']) in SLOWPRESS:
                    T_ = 5000 * own_[2] / 2000 / math.pi / own_[3]
                    a_ = avail(own_[0], 300.0)
                    row.update(
                        force_N=5000,
                        force_source='study: 5 kN over 3 mm',
                        note='5 kN at 5 mm/s over the last 3 mm, 20 mm/s on the way',
                        motor=own_[0],
                        gearing=own_[1],
                        terminal='4-axis EtherCAT step drive',
                        motor_rpm=1200,
                        torque_Nm=round(T_, 3),
                        peak_Nm=round(T_, 3),
                        torque_SF=round(a_[0] / T_, 1),
                        peak_SF=round(a_[1] / T_, 1),
                        speed_SF=2.0,
                        inertia_ratio=0.1,
                        run_A=2.5,
                        peak_A=3.0,
                        watts=40.0,
                    )
                    rows.append(row)
                    continue
                s = size(x, st, m1 * share, mg * share, F * share, vert, **kw)
                if not s:
                    row.update(motor='NONE FITS')
                    rows.append(row)
                    continue
                row.update(s)
            elif x['type'] == 'oven fan':
                row.update(
                    motors=1,
                    motor='230 V oven fan',
                    gearing='direct',
                    terminal='24 V relay module, switched group',
                    run_A=0.2,
                    watts=30,
                )
            elif x['type'] == 'gear':
                row.update(
                    motors=1,
                    motor='24 V worm gearmotor',
                    gearing='built in',
                    terminal='24 V relay module, switched group',
                    run_A=1.0,
                    watts=24,
                )
            elif x['type'] == 'solenoid':
                row.update(
                    motors=len(it),
                    motor='24 V spring-return solenoid',
                    terminal='24 V relay module, switched group',
                    run_A=0.8,
                    watts=19,
                )
            elif x['type'] == 'vendor' and (m, it[0]) in UNIT:
                u = UNIT[m, it[0]]
                row.update(
                    motors=u[1],
                    motor=u[0],
                    gearing='built-in screw',
                    terminal='24 V output with position feedback',
                    run_A=0.25,
                    watts=3,
                    note=x['note'] + ': ' + u[2],
                )
            elif x['type'] == 'vendor':
                row.update(
                    motors=len(it), motor='inside the purchased unit', terminal='24 V and data', run_A=0.5, watts=12
                )
            rows.append(row)
    F = [
        'machine',
        'axis',
        'dir',
        'group',
        'type',
        'items',
        'motors',
        'stroke',
        'unit',
        'moved_kg',
        'force_N',
        'force_source',
        'motor',
        'gearing',
        'terminal',
        'motor_rpm',
        'torque_Nm',
        'peak_Nm',
        'torque_SF',
        'peak_SF',
        'speed_SF',
        'inertia_ratio',
        'run_A',
        'peak_A',
        'watts',
        'brake',
        'note',
    ]
    for p_ in (
        'data/axes.csv',
        'Stages/plain.csv',
    ):  # the second stays as it is for stages.py; adopt.py puts the real drives into the first
        with open(H / p_, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, F, lineterminator='\n')
            w.writeheader()
            w.writerows(rows)
    return rows


if __name__ == '__main__':
    r = build()
    c = C.Counter()
    for x in r:
        c[x['type'], x.get('motor', '-')] += x['motors']
    for k, v in sorted(c.items()):
        print(k, v)
    print('machine groups whose motion no axis explains', LEFT)
    for x in r:
        if (
            x.get('motor') == 'NONE FITS'
            or x.get('motor') == 'CS-57'
            or (x['type'] == 'servo' and x['stroke'] < 0.5 and x['dir'] != 'feed')
        ):
            print(
                x['axis'],
                x['group'],
                x['stroke'],
                x['unit'],
                x['moved_kg'],
                'kg',
                x['force_N'],
                'N',
                x.get('motor'),
                x.get('torque_Nm'),
                x['note'],
            )
