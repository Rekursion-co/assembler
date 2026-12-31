"""Which axes need a home sensor without contact, and why. Writes Electrical/home_sensors.csv. Used by homing.py and electrical.py.

The lever switch (Omron SS-5GL) may be worked 400 times a minute, and 60 times a minute under load. Its flag passes it once in each turn of the driven part, so a turning axis
above 60 turns a minute gets an inductive sensor. The input of the step drive CL57E-4A takes 12 to 24 V between nDI1 and DICOM (manual, 2.2.3). With DICOM on 0 V a PNP
sensor and a switch to 24 V look the same to it.
"""

import csv
import pathlib
import re
import sys

H = pathlib.Path(__file__).resolve().parents[1]
SWITCH_PER_MIN = 60  # Omron SS data sheet, electrical operating frequency
# Data sheet DRW171499AA: M8, PNP, normally open, 10 to 30 V, at most 2 V lost, set to 0 to 1.4 mm, target 8 x 8 x 1 mm of iron, 1 kHz, 8 mm behind the nose and a ring of 24 mm free of metal,
# 6 mm to metal behind the target, cable longer than its own 2 m at least AWG 22. https://autonics.se/wp-content/uploads/2018/02/pr_dc_en_drw171499aa_20180123_he_20180202.pdf
SENSOR, SENSOR_HZ = 'Autonics PR08-2DP', 1000
FLAG_DEG = 30.0  # width of the steel flag on the shaft
COLLAR_R, FLAG_R, GAP = 11.0, 22.0, 1.0  # mm: collar, rim of the flag, air between rim and sensor
DRIVE_S = 0.001  # shortest signal the input of the drive sees for sure. Assumption, the manual gives no filter time


def turns():
    """{axis: turns a minute of the part that carries the flag} for every turning axis with a step motor."""
    out = {}
    for x in csv.DictReader(open(H / 'data/axes.csv', encoding='utf-8-sig')):
        if x['dir'] == 'r' and x['motor'].startswith('CS-') and x['motor_rpm']:
            r = re.search(r'(\d+):1', x['gearing'])
            out[x['axis']] = float(x['motor_rpm']) / (int(r[1]) if r else 1)
    return out


_rows = [*csv.DictReader(open(H / 'Electrical/home_switches.csv', encoding='utf-8-sig'))]
with_switch = {r['axis'] for r in _rows}
LEVER, PLUNGER, SENSOR = 'SS-01GL micro switch', 'SS-01 micro switch', 'PR08-2DP'  # as they are named in the lists to buy
PIN = {r['axis'] for r in _rows if r.get('switch') == PLUNGER}  # less than 1 mm to the switch: a lever goes off too late there
FAST = {n: v for n, v in turns().items() if v > SWITCH_PER_MIN and n in with_switch}
NEAR = (
    'inductive sensor M8 (Autonics PR08-2DP), PNP, normally open, 2 mm, without contact: this axis turns too fast for a lever switch. Steel flag of 30 degrees on the output shaft, '
    'gap 1 mm, set with the thread of the sensor, see Electrical/home_sensors.pdf. The bench test measures the exact place'
)


def draw():
    """Flag, sensor, bracket and wires on one sheet, for all axes in the table."""
    import matplotlib

    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Circle, Rectangle, Wedge

    f = plt.figure(figsize=(16.54, 11.69))
    a = f.add_axes([0.02, 0.02, 0.96, 0.96])
    a.set_xlim(0, 420), a.set_ylim(0, 297), a.axis('off')
    a.add_patch(Rectangle((2, 2), 416, 293, fill=False, lw=1))
    a.text(8, 284, 'Home sensor without contact for fast turning axes', fontsize=15, weight='bold')
    a.text(
        8,
        6,
        'Not to scale. Calculated design, not tested. Bore and place of the collar: measure the shaft of the machine first.',
        fontsize=8,
    )

    def size(x0, y0, x1, y1, t, dx=0.0, dy=0.0):
        a.annotate('', (x0, y0), (x1, y1), arrowprops=dict(arrowstyle='<->', lw=0.8, shrinkA=0, shrinkB=0))
        a.text((x0 + x1) / 2 + dx, (y0 + y1) / 2 + dy, t, fontsize=9, ha='center')

    k, x, y = 3.0, 95, 170  # front: looking along the shaft
    a.text(20, 270, 'Front, along the shaft', fontsize=11, weight='bold')
    a.add_patch(
        Wedge((x, y), FLAG_R * k, -FLAG_DEG / 2, FLAG_DEG / 2, width=(FLAG_R - COLLAR_R) * k, fc='0.8', ec='black')
    )
    a.add_patch(Circle((x, y), COLLAR_R * k, fc='0.92', ec='black'))
    a.add_patch(Circle((x, y), 4 * k, fc='white', ec='black'))
    a.add_patch(Circle((x, y), FLAG_R * k, fill=False, ls=':', lw=0.7))
    s = x + (FLAG_R + GAP) * k
    a.add_patch(Rectangle((s, y - 4 * k), 30 * k, 8 * k, fc='#dfe9f5', ec='black'))
    a.add_patch(Rectangle((s + 12.5 * k, y - 15 * k), 3 * k, 30 * k, fc='0.85', ec='black'))
    for q in (8.5, 15.5):
        a.add_patch(Rectangle((s + q * k, y - 6.5 * k), 4 * k, 13 * k, fc='0.7', ec='black'))
    a.text(s + 20.5 * k, y - 1, SENSOR.split()[1], fontsize=8)
    a.text(s + 14 * k, y + 17 * k, 'bracket, steel 3 mm, hole 8.2 mm, two nuts M8 x 1', fontsize=9, ha='center')
    size(x, y - 62, x + FLAG_R * k, y - 62, f'R {FLAG_R:g}', dy=2)
    size(x, y - 74, x + COLLAR_R * k, y - 74, f'R {COLLAR_R:g}', dy=2)
    a.annotate(
        f'gap {GAP:g} mm, set with the nuts',
        (x + (FLAG_R + GAP / 2) * k, y - 1),
        (x + 60, y - 45),
        fontsize=9,
        arrowprops=dict(arrowstyle='->', lw=0.8),
    )
    a.annotate(
        f'flag {FLAG_DEG:g} degrees, {FLAG_R * FLAG_DEG / 57.3:.1f} mm wide at its rim',
        (x + 22 * k, y + 5 * k),
        (x - 60, y + 72),
        fontsize=9,
        arrowprops=dict(arrowstyle='->', lw=0.8),
    )
    a.text(
        20,
        78,
        'Collar and flag: one piece of steel S275, 8 mm thick, clamped with one screw M4 across a slot. The rim of the flag faces the nose of the sensor.',
        fontsize=9,
    )
    a.text(
        20,
        71,
        'The flag is steel because the distance of the sensor holds for iron only. If the shaft shakes, balance the flag with a screw in the collar opposite.',
        fontsize=9,
    )
    a.text(
        20,
        64,
        f'Rim 8 mm x {FLAG_R * FLAG_DEG / 57.3:.1f} mm covers the target of 8 x 8 mm in the data sheet. The nut starts 8 mm behind the nose. No metal in a ring of 24 mm round the nose, 6 mm between nose and collar are enough, 12 mm are there.',
        fontsize=9,
    )
    a.text(290, 270, 'Wires', fontsize=11, weight='bold')
    for i, (c, t, u) in enumerate(
        (
            ('brown', '+24 V', 'red core of the cable'),
            ('blue', '0 V', 'black core'),
            ('black', 'input DI1 of this motor', 'blue core'),
        )
    ):
        a.plot([290, 330], [255 - 12 * i] * 2, color=c, lw=2)
        a.text(290, 257 - 12 * i, c, fontsize=9)
        a.text(334, 254 - 12 * i, f'{t}  ({u})', fontsize=9)
    a.text(290, 217, 'DICOM of the drive on 0 V. Input 12 to 24 V, sensor gives 22 V.', fontsize=9)
    a.text(290, 210, 'Cable 4 x 0.44 mm2: the sensor needs AWG 22 or thicker.', fontsize=9)
    a.text(290, 200, 'Axis', fontsize=9, weight='bold'), a.text(
        335, 200, 'turns/min', fontsize=9, weight='bold'
    ), a.text(362, 200, 'Hz needed', fontsize=9, weight='bold'), a.text(
        388, 200, 'signal ms', fontsize=9, weight='bold'
    )
    for i, (n, v) in enumerate(sorted(FAST.items())):
        for dx, t in (
            (0, n),
            (45, f'{v:.0f}'),
            (72, f'{v / 60 * 360 / FLAG_DEG:.0f}'),
            (98, f'{1000 * FLAG_DEG / 6 / v:.1f}'),
        ):
            a.text(290 + dx, 193 - 7 * i, t, fontsize=9)
    a.text(290, 150, f'The sensor switches {SENSOR_HZ} times a second.', fontsize=9)
    with PdfPages(
        H / 'Electrical/home_sensors.pdf', metadata={'CreationDate': None, 'Title': 'Home sensor without contact'}
    ) as pdf:
        pdf.savefig(f)
    f.savefig(H / 'Electrical/home_sensors.tmp.png', dpi=60) if '--png' in sys.argv else None
    plt.close(f)


def main():
    with open(H / 'Electrical/home_sensors.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(
            'axis,sensor,turns_per_min,lever_switch_may,sensor_Hz_needed,sensor_Hz,signal_ms,drive_needs_ms,wires'.split(
                ','
            )
        )
        for n, v in sorted(FAST.items()):
            hz, ms = v / 60 * 360 / FLAG_DEG, 1000 * FLAG_DEG / 360 / (v / 60)
            assert hz < SENSOR_HZ and ms > 1000 * DRIVE_S, n
            w.writerow(
                [
                    n,
                    SENSOR,
                    round(v),
                    SWITCH_PER_MIN,
                    round(hz),
                    SENSOR_HZ,
                    round(ms, 1),
                    1000 * DRIVE_S,
                    'brown +24 V, blue 0 V, black to input DI1 of this motor. DICOM of the drive on 0 V',
                ]
            )
    draw()
    print('home sensors without contact:', {n: round(v) for n, v in FAST.items()})


if __name__ == '__main__':
    main()
