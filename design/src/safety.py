"""Stopping, brakes, braking resistors, safety functions and vacuum supply. Writes Electrical/stopping.csv, safety.csv and vacuum.csv."""

import csv, json, math, pathlib, re, collections as C

H = pathlib.Path(__file__).resolve().parents[1]
F = H / 'study'
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
RATE = {
    '5:1 gearbox to the 100 mm reel': 62.83,
    'rack module 1 with 20 tooth pinion and 5:1': 12.57,
    'rack module 1 with 20 tooth pinion and 10:1': 6.28,
    'rack module 2 with 25 tooth pinion and 20:1': 7.854,
}
BUS = {
    'CS-42': 6.0,
    'CS-42S': 6.0,
    'CS-42P': 6.0,
    'CS-20H': 6.0,
    'CS-57': 6.0,
    'CS-57S': 6.0,
    'A6-100W': 6.0,
    'A6-400W': 16.0,
}  # J that can flow back before a resistor is needed. 48 V: one cabinet has about 34 mF (2 mF in each supply, 1 mF in each drive, assumed), 6.8 J from 48 to 52 V, and a clamp above 52 V takes the rest. Servos: 330 and 880 uF between 325 and 380 V. Measure on the first cabinet
BRAKE = {'CS-42': 0.4, 'CS-57': 2.0, 'A6-100W': 0.32, 'A6-400W': 1.5}
STILL = {
    'CS-42': 0.6,
    'CS-42S': 0.5,
    'CS-42P': 0.14,
    'CS-20H': 0.016,
    'CS-57': 1.9,
    'CS-57S': 1.8,
    'A6-100W': 0.32,
    'A6-400W': 1.27,
}  # holding torque of brake and motor, Nm. 42 mm: 0.4 Nm from the open-loop twin 42CM08-BZ, 57 mm: 2.0 to 2.8 Nm in this class: confirm


def lead(g):
    """Travel per motor turn, mm, from the gearing text of axes.csv."""
    for k, v in RATE.items():
        if k in g:
            return v
    r = re.search(r'(\d+):1', g)
    r = int(r[1]) if r else 1
    s = re.search(r'([\d.]+) mm lead', g)
    b = re.search(r'belt (\d+) mm/rev', g)
    return float(s[1]) / r if s else float(b[1]) / r if b else None


def turn(g):
    """Motor turns for one turn of the driven part."""
    r = re.search(r'(\d+):1', g)
    return int(r[1]) if r else 1


def top():
    """Highest speed of every motor axis, mm/s or degrees/s."""
    return {
        x['axis']: float(x['motor_rpm']) / 60 * (lead(x['gearing']) if x['dir'] != 'r' else 360.0 / turn(x['gearing']))
        for x in rd(H / 'data/axes.csv')
        if x['motor'].startswith(('CS-', 'A6-')) and lead(x['gearing'] if x['dir'] != 'r' else '1 mm lead')
    }


REACT, DECEL = 0.026, 600.0  # s and mm/s2, both from the study's control table (stop request 25.8 ms, brake 600 mm/s2)
from electrical import PUMPS
import watches


def save(n, r):
    with open(H / 'Electrical' / n, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, r[0], lineterminator='\n')
        w.writeheader()
        w.writerows(r)


def main():
    hz = C.defaultdict(list)
    rows = []
    for x in rd(F / 'R51/power/hazards.csv'):
        hz[x['module']].append(x['chain'])
    for x in rd(H / 'data/axes.csv'):
        if not x['motor'].startswith(('CS-', 'A6-')) or x['dir'] not in ('x', 'y', 'z'):
            continue
        if 'reel' in x['gearing'] or x['axis'] == 'N09/F4':
            continue  # a wire reel and a fan carry no load that could fall or run on
        st, kg, rpm = float(x['stroke']), float(x['moved_kg']), float(x['motor_rpm'])
        ld = lead(x['gearing'])
        v = rpm * ld / 60
        n = int(x['motors']) if 'ganged' in x['note'] else 1
        ke = 0.5 * kg * (v / 1000) ** 2
        low = kg * 9.81 * st / 1000 * 0.75 if x['dir'] == 'z' else 0.0
        t = max(st, 1) / max(v / 1.875, 1)
        room = BUS[x['motor']] * n
        hold = kg * 9.81 * ld / 2 / math.pi / 1000 / n if x['dir'] == 'z' else 0.0
        stop = REACT + v / DECEL
        rows.append(
            dict(
                axis=x['axis'],
                speed_mm_s=round(v),
                moved_kg=kg,
                stop_s=round(stop, 3),
                stop_mm=round(v * REACT + v * v / 2 / DECEL, 1),
                kinetic_J=round(ke, 2),
                lowering_J=round(low, 1),
                bus_can_take_J=round(room, 1),
                braking_resistor_W=0 if ke + low < 0.8 * room else math.ceil(1.5 * (ke + low) / t / 10) * 10,
                brake='yes' if x['brake'] == 'brake' else 'no',
                brake_torque_needed_Nm=round(2 * hold, 3) if x['brake'] == 'brake' else '',
                motor_brake_Nm=BRAKE[x['motor']] if x['brake'] == 'brake' else '',
                motor_standstill_Nm=STILL[x['motor']],
            )
        )
        assert not (x['dir'] == 'z' and x['brake'] == 'none' and kg > 0.05), x[
            'axis'
        ]  # nothing vertical without a brake
    save('stopping.csv', rows)
    weak = [
        (r['axis'], r['brake_torque_needed_Nm'], r['motor_brake_Nm'])
        for r in rows
        if r['brake'] == 'yes' and float(r['brake_torque_needed_Nm'] or 0) > r['motor_brake_Nm']
    ]
    assert not weak, weak  # twice the load, held by the brake alone. Brake torque from an old manual copy, confirm it
    print(
        'brakes',
        sum(r['brake'] == 'yes' for r in rows),
        'closest',
        max(
            (float(r['brake_torque_needed_Nm'] or 0) / r['motor_brake_Nm'], r['axis'])
            for r in rows
            if r['brake'] == 'yes'
        ),
    )
    # One safety zone for the whole factory. Dangerous failures per hour, ISO 13849-1 table K.1 for 100 years per channel: category 3 with low coverage 1.01e-7 (contacts in series),
    # category 3 with medium coverage 4.29e-8, category 4 2.47e-8. Safety controller ReeR MOSAIC M1S: 1.44e-8 (data sheet, 20 years).
    CAT3L, CAT3M, CAT4, LOGIC = 1.01e-7, 4.29e-8, 2.47e-8, 1.44e-8
    DOORS, STOPS, OPEN_H = 3, 6, 20  # doors opened at most this often an hour in total
    year = lambda b10, per_h: b10 / (0.1 * per_h * 8760)
    life = dict(contactor=year(1.3e6, OPEN_H), door=year(2e6, OPEN_H / DOORS), stop=year(1e5, 0.05))
    assert min(life.values()) > 60, life  # B10d from table C.1: contactor at rated load, coded switch, emergency stop
    slow = max(rows, key=lambda r: r['stop_s'])
    wait = math.ceil(slow['stop_s'] + 0.5) + 15
    S = []

    def f(n, i, e, o, why, k=2):
        tot = e + LOGIC + k * CAT4
        assert tot < 1e-6
        S.append(
            dict(
                function=n,
                applies_to='whole factory',
                inputs=i,
                logic='ReeR MOSAIC M1S safety controller in the power cabinet',
                outputs=o,
                needed='PL d, below 1.0e-06',
                failures_per_hour=f'{tot:.1e}',
                result='meets PL d by calculation, not certified. Needs the listed parts, their published figures and a test of every contact each year',
                reason=why,
            )
        )

    cut = 'controlled stop of every axis, 1.5 s later two contactors in series take the mains from the 48 V supplies of all step drives, from the few servo drives, from the heater supply and from the 24 V supplies of brakes, solenoids, magnets and small drives; vacuum pumps, valves that hold and the controller stay on'
    f(
        'Emergency stop',
        f'{STOPS} buttons with two contacts each, in two chains',
        CAT3L,
        cut,
        'serious injury, rare exposure, hard to avoid',
    )
    f(
        'No start while a door is open',
        f'{DOORS} coded switches with guard locking, each on its own two inputs',
        CAT3M,
        cut,
        'nobody can be inside while a drive has power',
    )
    f(
        'Door stays locked until nothing can move',
        f'timer in the safety controller, {wait} s after the contactors have opened, and a contact of the first main contactor in the supply of the locks',
        CAT3L,  # the lock relay is a plain relay
        'guard lock released while the open button is held',
        f"longest stop {slow['stop_s']:.2f} s ({slow['axis']}), then 15 s for the few mains servo drives to run down their stored charge (the 48 V side is empty in about a second and is safe to touch). Measure that time on the first cabinet",
    )
    f(
        'Restart only from outside',
        'reset button outside each door that must be pressed after closing it, and an own padlock in the hasp of the door switch for everybody who goes in',
        CAT3M,
        'contactors may close again',
        'somebody could still be inside',
    )
    S.append(
        dict(
            function='Heater cannot overheat',
            applies_to='N09 H-Polymer',
            inputs='two limits with their own sensors: the temperature controller and a limit relay that opens on a broken thermocouple and stays open until a person resets it, see heaters.csv',
            logic='none: each limit opens the coil of its own contactor',
            outputs='two contactors in series in the heater line, mirror contacts read back',
            needed='PL c, below 3.0e-06',
            failures_per_hour='',
            result='two independent channels, planned for PL c. Not calculated: the makers of controller and limit relay have to give their failure figures',
            reason='burn or fire; the hot parts are behind the locked doors',
        )
    )
    save('safety.csv', S)
    want = {
        (m, c) for m, v in hz.items() for c in v if c not in ('coast', 'pinch')
    }  # these two protect people: safety.csv
    got = [(r['machine'], r['duty']) for r in watches.rows()]
    assert sorted(got) == sorted(want), f'inputs/watches.csv and the list of duties differ: {sorted(set(got) ^ want)}'
    Q = [
        dict(
            machine=r['machine'],
            watches=r['duty'],
            by=r['decision'],
            signal=r['signal'],
            proves=r['proves'],
            limit=f"{r['limit']} {r['unit']}".strip(),
            place=r['place'],
            effect='orderly stop of the job. '
            + (
                'It also keeps the air of the room clean for people'
                if 'clean for people' in r['note']
                else 'It protects parts and machine, not people: nobody can be inside'
            ),
        )
        for r in sorted(watches.rows(), key=lambda r: (r['machine'], r['duty']))
    ]
    save('process_watch.csv', Q)
    most = f"emergency stop {S[0]['failures_per_hour']}"
    total = float(S[0]['failures_per_hour'])
    g = json.loads((H / 'data/source.json').read_text())
    V = []
    for m, q in g.items():
        cups = [p for p in q['parts'] if p.get('family') == 'vacuum cup']
        if not (H / 'Machines' / m / 'wires.csv').exists() or not any(
            x['device'] == 'Vacuum pump' for x in rd(H / 'Machines' / m / 'wires.csv')
        ):
            continue
        A = sum(math.pi / 4 * min(sorted(p['size'])[1:]) ** 2 for p in cups)
        n = max(len(cups), 1)
        V.append(
            dict(
                machine=m,
                cups=len(cups),
                cup_area_mm2=round(A),
                hold_at_50kPa_half_area_N=round(A * 0.05 * 0.5, 1),
                pump=f'{math.ceil(max(6, 2 * n) / 6)} x Electro A.D. ZR BL 24 V, 6 L/min each, 86.7 kPa below atmosphere; {max(6, 2 * n)} L/min wanted',
                reserve=f'0.3 L tank made here with SMC AKH06-00 check valve, {max(.1, .05 * n):.2g} L wanted. It holds the part for some 5 s when a pump fails. In a power cut the valve closes and the part falls',
                status='chosen, leak rate to be measured',
            )
        )
    save('vacuum.csv', V)
    r = [x for x in rows if x['braking_resistor_W']]
    print(
        'axes',
        len(rows),
        'longest stop',
        max((x['stop_s'], x['axis'], x['stop_mm']) for x in rows),
        'resistors',
        [(x['axis'], x['braking_resistor_W']) for x in r],
    )
    print(
        'largest brake need against motor torque',
        max(((x['brake_torque_needed_Nm'] or 0) / x['motor_standstill_Nm'], x['axis']) for x in rows),
        'failures per hour',
        f'{total:.1e}',
        most,
        'vacuum machines',
        len(V),
        [(v['machine'], v['cups'], v['hold_at_50kPa_half_area_N']) for v in V],
    )


if __name__ == '__main__':
    main()
