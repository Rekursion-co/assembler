"""What the bridge of the long mill does when one of its two motors fails (finding F156).

python bridge.py           writes cells/bridge.csv
python bridge.py --check   says whether the saved file is old and whether anything gets bent
python bridge.py --test    plants faults, each has to be noticed

The bridge hangs on two ball screws, one on each side, and each has a motor with an encoder. The control stops when the two encoders differ by more than 0.2 mm (cells/axes.csv),
or when one of them hangs 1.5 mm and 15 ms of travel behind its order (runtime.py). The drives are off one round later and the bridge runs out against its friction.
The sum has four places: both motors, the middle of the bridge and its angle. Springs lie between motor and bridge (coupling, screw, nut, bearings), and the four rail
blocks keep the bridge square. The spindle head stands at the end that is worse.

Sources: places and masses from design/LongMill/data, motor from design/Motors/data/motors.csv, springs of a block, a nut and a pair of bearings as in
verify/src/models/chatter.rs. How much softer the bridge itself makes the angle, the coupling and all friction are assumptions, so each case runs with a soft and with a stiff bridge.
Nobody has stopped a real motor: trial P27 is the place for it.
"""

import csv, io, math, pathlib, sys

H = pathlib.Path(__file__).resolve().parent
L = H.parent / 'LongMill'
SAVED = H / 'cells/bridge.csv'
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))

BLOCK, NUT, PAIR = 187e6, 120e6, 60e6  # N/m: a rail block sideways, a ball nut, two bearings along
STEEL = 206e9, 80e9  # N/m2 along and in shear
CORE = 21.5  # mm of the screw, as in verify/src/models/longmill.rs
COUPLING = 300.0  # Nm for one radian of a coupling 8 to 15. Assumption
BRIDGE = dict(
    soft=0.5, stiff=1.0
)  # so much of the stiffness of the blocks is left at the screws, because the bridge bends too. Assumption
HEAD = 60.0  # kg of the 203 stand at one end: spindle head with its slides. Assumption
DRAG = 60.0  # N at each rail with its two blocks and wipers. Assumption
TURN = 0.08  # Nm that a screw with its motor needs without current. Assumption
WAVE = 1.8  # degrees by which a step motor gives way under all its torque, a quarter of a wave of 50 teeth
ROUND, SEE = 0.004, 0.012  # s: a round of the drives, and until the order to let go has reached them
RATED = 27_000.0  # N that a block HGH20CA carries
CUT = 300.0  # N at the cutter, as in long_milling.axes of the same file
MOST = RATED / 3  # as in verify/src/models/longmill.rs
FOLLOW, BEHIND = 1.5, 0.015  # mm and s of travel, runtime.py
PACE = 1.0  # times the speed of data/axes.csv
LIMIT = next(
    float(r['apart']) for r in rd(H / 'cells/axes.csv') if r['cell'] == 'LongMill' and r['axis'] == 'Y'
)  # mm between the two encoders
STEP = 2e-5  # s
FAR = 0.3  # m from the bearing to the nut when the bridge stands nearest to its motors, from its shape
CASES = {
    'sound': 'both motors work',
    'dark': 'the right motor gets no current any more, and its drive says nothing',
    'slips': 'the coupling on the right slips, its motor turns on',
    'jams': 'the right screw jams at once',
    'jams, drive on': 'the same, and the program does nothing',
}


def facts():
    S = {}
    for r in rd(L / 'data/shapes.csv'):
        if r['what'] == 'add':
            S.setdefault(r['name'], []).append([float(r[k]) for k in ('x0', 'y0', 'x1', 'y1')])
    x = lambda n: S[n][0][0]
    mid = lambda n: (S[n][0][1] + S[n][0][3]) / 2
    a = next(r for r in rd(L / 'data/axes.csv') if r['axis'] == 'Y')
    m = next(r for r in rd(H.parent / 'Motors/data/motors.csv') if r['motor'] == a['motor'])
    return dict(
        wide=abs(x('Y nut right') - x('Y nut left')) / 1000,
        long=abs(mid('Y block 2') - mid('Y block')) / 1000,
        kg=float(a['moved_kg']),
        speed=PACE * float(a['speed']) / 1000,
        accel=float(a['accel']) / 1000,
        lead=float(a['per_turn']) / 1000 / 2 / math.pi,  # m for each radian
        way=(float(a['high']) - float(a['low'])) / 1000,
        hold=float(m['hold_Nm']),
        rotor=float(m['rotor_kgcm2']) * 1e-4,
        eff=float(a['eff']),
        apart=LIMIT / 1000,
    )


def drive_spring(F, out):
    """N/m between a motor and the bridge, when the nut stands so far out on the screw. In mm of the bridge."""
    d = CORE / 1000
    along = STEEL[0] * math.pi / 4 * d**2 / out
    twist = STEEL[1] * math.pi / 32 * d**4 / out / F['lead'] ** 2
    return 1 / (1 / along + 1 / twist + 1 / NUT + 1 / PAIR + F['lead'] ** 2 / COUPLING)


def play(F, case, share, side=1, near=False, cut_N=0.0, sec=0.36):
    """Runs at full speed, at 0.2 s the fault comes. side: 1 with the head on the side of the fault, -1 on the other. Gives what happens in m, N and s."""
    a, m, v = F['wide'] / 2, F['kg'], F['speed']
    rail = F['long'] / 2
    turn = 4 * BLOCK * rail**2 * share  # Nm for one radian of the bridge on its four blocks
    off = HEAD / m * a * 0.8 * side  # its middle of mass stands towards the head
    J = m * F['wide'] ** 2 / 12 + HEAD * (0.8 * a) ** 2
    k = drive_spring(F, FAR if near else FAR + F['way'])
    rotor = (F['rotor'] + math.pi / 32 * 7850 * (CORE / 1000) ** 4 * 3.0 * 0.5) / F[
        'lead'
    ] ** 2  # kg at the bridge, half of the screw with it
    top = F['hold'] / F['lead'] * F['eff']
    hard = top / (math.radians(WAVE) * F['lead'])  # N/m of the motor in its wave
    stick = TURN / F['lead']
    damp = lambda k_, m_: 2 * 0.05 * math.sqrt(k_ * m_)
    q, w = [0.0, 0.0], [0.0, 0.0]  # motors
    y = th = vy = vt = t = 0.0
    fault, noticed, by, on = 0.2 if case != 'sound' else 9e9, None, '', [True, True]
    out = dict(encoder=0.0, skew=0.0, block=0.0, screw=0.0)
    sign = lambda s: max(-1.0, min(1.0, s / 1e-4))
    ramp = v / F['accel']
    while t < sec:
        cmd = 0.5 * F['accel'] * t * t if t < ramp else v * (t - ramp / 2)
        cv = F['accel'] * t if t < ramp else v
        broken = t >= fault
        x = [y - a * th, y + a * th]  # left, right
        xv = [vy - a * vt, vy + a * vt]
        N = []
        for i in (0, 1):
            s = k * (q[i] - x[i]) + damp(k, m / 2) * (w[i] - xv[i])
            if broken and i == 1 and case == 'slips':
                s = max(-stick, min(stick, s))
            N.append(s)
        for i in (0, 1):
            f = 0.0
            if on[i] and not (broken and i == 1 and case == 'dark'):
                f = max(-top, min(top, hard * (cmd - q[i]) + damp(hard, rotor) * 6 * (cv - w[i])))
            if broken and i == 1 and case.startswith('jams'):
                w[i] = 0.0
                continue
            w[i] += (f - N[i] - stick * sign(w[i])) / rotor * STEP
            q[i] += w[i] * STEP
        push = [N[i] - DRAG * sign(xv[i]) for i in (0, 1)]
        cut = cut_N if t > ramp else 0.0  # at the cutter, on the side of the head
        vy += (sum(push) - cut) / m * STEP
        vt += (
            (
                a * (push[1] - push[0])
                - (0.8 * a * side) * cut
                - off * m * (sum(push) - cut) / m
                - turn * th
                - damp(turn, J) * vt
            )
            / J
            * STEP
        )
        y += vy * STEP
        th += vt * STEP
        t += STEP
        out['encoder'] = max(out['encoder'], abs(q[0] - q[1]))
        out['skew'] = max(out['skew'], abs(th) * F['wide'])
        out['block'] = max(out['block'], abs(turn * th) / 4 / rail)
        out['screw'] = max(out['screw'], abs(N[0]), abs(N[1]))
        if noticed is None and case != 'jams, drive on':
            if abs(q[0] - q[1]) > F['apart']:
                noticed, by = t, 'the two encoders'
            elif max(abs(cmd - z) for z in q) > FOLLOW / 1000 + BEHIND * cv:
                noticed, by = t, 'one motor hangs behind'
        if noticed is not None and t > noticed + ROUND + SEE:
            on = [False, False]
    out.update(after=None if noticed is None else noticed - fault, by=by)
    return out


def table():
    F, out = facts(), []
    for case, text in CASES.items():
        for share in BRIDGE:
            Q = [
                play(F, case, BRIDGE[share], side, near, CUT if case == 'sound' else 0.0)
                for side in (1, -1)
                for near in (False, True)
            ]
            q = {n: max(q[n] for q in Q) for n in ('encoder', 'skew', 'block', 'screw')}
            q['after'] = None if any(z['after'] is None for z in Q) else max(z['after'] for z in Q)
            q['by'] = ' or '.join(sorted({z['by'] for z in Q if z['by']}))
            out.append(
                dict(
                    case=case,
                    bridge=share,
                    encoders_mm=round(1000 * q['encoder'], 3),
                    skew_mm=round(1000 * q['skew'], 3),
                    block_N=round(q['block'], -1),
                    screw_N=round(q['screw'], -1),
                    noticed_ms='' if q['after'] is None else round(1000 * q['after'], 1),
                    by=q['by'],
                    what=text,
                )
            )
    return out


def text(T):
    b = io.StringIO()
    w = csv.DictWriter(b, T[0], lineterminator='\n')
    w.writeheader()
    w.writerows(T)
    return b.getvalue()


def wrong(T):
    """What a row must not show."""
    out = []
    for r in T:
        say = lambda what: out.append(f"{r['what']}, {r['bridge']} bridge: {what}")
        r['block_N'] <= MOST or say(f"a rail block gets {r['block_N']:.0f} N, more than a third of what it carries")
        if r['case'] == 'sound':
            r['noticed_ms'] == '' and r['encoders_mm'] <= LIMIT / 2 or say(
                f"the encoders differ by {r['encoders_mm']} mm, so the program would stop without need"
            )
        elif r['noticed_ms'] == '' and r['case'] != 'jams, drive on':
            r['skew_mm'] <= 0.05 or say(f"nobody notices it, and the bridge runs {r['skew_mm']} mm out of square")
        elif r['case'] == 'jams':
            r['noticed_ms'] <= 5.0 and r['by'] == 'the two encoders' or say(
                f"noticed after {r['noticed_ms']} ms by {r['by']}"
            )
    return out


def test():
    """(what is wrong, value that is changed, words of the sentence)."""
    g, miss = globals(), []
    P = [
        ('the control only stops at 2 mm', 'LIMIT', 2.0, 'noticed after'),
        ('the control stops at 0.02 mm', 'LIMIT', 0.02, 'without need'),
        ('rail blocks as soft as rubber feet', 'BLOCK', 1.5e7, 'out of square'),
        ('a rail that is as hard to push as a ton of load', 'DRAG', 1500.0, 'without need'),
        ('small blocks that carry a quarter', 'MOST', RATED / 12, 'more than a third'),
        ('the bridge runs three times as fast', 'PACE', 3.0, 'more than a third'),
    ]
    for name, key, v, word in P:
        old, g[key] = g[key], v
        said = wrong(table())
        g[key] = old
        any(word in x for x in said) or miss.append(f'{name}: {said or "not noticed"}')
    print(*miss, sep='\n') if miss else None
    print(f'bridge.py: {len(P)} planted mistakes, {len(miss)} not noticed')
    return 1 if miss else 0


def main():
    if '--test' in sys.argv:
        return test()
    T = table()
    bad = wrong(T)
    if '--check' in sys.argv:
        old = SAVED.read_text(encoding='utf-8') if SAVED.exists() else ''
        old == text(T) or bad.append('cells/bridge.csv is old: python bridge.py')
    else:
        SAVED.write_text(text(T), encoding='utf-8', newline='\n')
    print(*bad, sep='\n') if bad else None
    t = max((r for r in T if r['case'] == 'jams'), key=lambda r: r['block_N'])
    print(
        f"bridge.py: {len(CASES)} cases, at most {t['block_N']:.0f} of {MOST:.0f} N at a rail block, a jam noticed after {t['noticed_ms']} ms, {len(bad)} wrong"
    )
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
