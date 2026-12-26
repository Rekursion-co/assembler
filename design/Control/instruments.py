"""The measuring programs behind the 46 relay contacts and the resistance loop. They run in small steps beside the control program, so no machine ever waits for them blindly.
Circuit of both contact scanners (parts in instruments.csv): 5 V through 220 ohm to the source rail, 10 k from the source rail to 0 V, every probe through one relay to the source rail and through another to the return rail,
return rail through 10 ohm to 0 V. Input 1 reads the source rail, input 2 the return rail. At most 23 mA flow, at most 5 V are open.
  resistance between two probes = (V1 - V2) * 215.3 / (Vopen - V1). The current is known twice (220 ohm side and 10 ohm side): if the two differ, current leaks to somewhere else.
Loop of E-Harness: 24 V through two 12 ohm resistors gives 1 A through the lead, two other contacts read the voltage with the 24 bit bridge input, with the current off and on.
Not covered: insulation at high voltage. 5 V finds a bridge, not a weak insulation; that is a sample test by hand with a 250 V insulation tester.
"""

import csv, json, math, pathlib, sys

import modules

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
B = H.parent
RTH, SHUNT, SHORT, OPEN = (
    10e3 * 220 / 10220,
    10.0,
    5.0,
    10e3,
)  # ohm. Below SHORT joined, above OPEN apart, between the two: not clear, never a pass
SETTLE, LOST = 0.02, 3.0  # s: relay contacts stop bouncing after 10 ms by the data sheet; longest wait for a module


class Quiet(Exception):
    pass


class Scanner:
    """Probes are numbered from 0. src and ret: probe -> relay (slot, channel). ref: name -> (relay, ohm)."""

    def __init__(s, bus, m, src, ret, v1, v2, ref=None):
        s.bus, s.m, s.src, s.ret, s.v1, s.v2, s.ref = bus, m, src, ret, v1, v2, ref or {}
        s.all = [*src.values(), *ret.values(), *[r for r, _ in s.ref.values()]]
        s.closed = set()
        s.v0 = None
        s.k = 1.0

    def mods(s):
        return {s.bus.mod[s.m, '', str(sl)] for sl, _ in [*s.all, s.v1, s.v2]}

    def seen(s, slots, t0):
        """Until these modules have answered once more."""
        q = [s.bus.mod[s.m, '', str(x)] for x in slots]
        while not all(x.seen > t0 and not x.lost for x in q):
            if s.bus.now - t0 > LOST:
                raise Quiet(next((x.lost or x.name for x in q if x.lost or x.seen <= t0)))
            yield

    def put(s, want):
        """First open what must open and wait for it, then close: two probes are never joined by the meter itself."""
        want = set(want)
        for now in (s.closed & want, want):
            if now == s.closed:
                continue
            for r in s.closed ^ now:
                s.bus.write((s.m, *r), 'on' if r in now else 'off')
            slots = {r[0] for r in s.closed ^ now}
            t0 = s.bus.now
            s.closed = set(now)
            yield from s.seen(slots, t0)
            t0 = s.bus.now
            while s.bus.now - t0 < SETTLE:
                yield

    def volts(s):
        t0 = s.bus.now
        yield from s.seen({s.v1[0], s.v2[0]}, t0)
        return s.bus.level((s.m, *s.v1)) / 1000, s.bus.level((s.m, *s.v2)) / 1000

    def ohms(s, want):
        yield from s.put(want)
        a, b = yield from s.volts()
        i = (s.v0 - a) / RTH
        if i < 2e-4 and b < 0.006:
            return math.inf
        if abs(b / SHUNT - i) > 0.12 * i + 6e-4:
            raise Quiet(
                f'{i * 1000:.1f} mA go in and {b / SHUNT * 1000:.1f} mA come back: current leaks to another place'
            )
        return (a - b) / i * s.k

    def zero(s):
        """All relays open: full voltage, no current. Finds a contact that sticks, a missing supply and a broken input."""
        yield from s.put(())
        a, b = yield from s.volts()
        if not 4.6 < a < 5.0 or b > 0.006:
            raise Quiet(
                f'with all contacts open {a:.2f} V and {b * 100:.1f} mA instead of 4.9 V and nothing: supply, input or a sticking contact'
            )
        s.v0 = a

    def reference(s):
        """Known resistors in place of the part."""
        yield from s.zero()
        out = {}
        for n, (r, ohm) in s.ref.items():
            out[n] = v = yield from s.ohms({r})
        yield from s.put(())
        bad = [f'{n} reads {v:.1f} ohm' for n, v in out.items() if abs(v - s.ref[n][1]) > max(1.5, 0.06 * s.ref[n][1])]
        return dict(ok=not bad, value={k: round(v, 2) for k, v in out.items()}, why='; '.join(bad))

    def self_test(s):
        """Each probe against itself: both its relays and nothing else."""
        yield from s.zero()
        bad = []
        for p in s.src:
            if p in s.ret:
                v = yield from s.ohms({s.src[p], s.ret[p]})
                if v > 3.0:
                    bad.append(p + 1)
        yield from s.put(())
        return bad

    def matrix(s, pairs):
        yield from s.zero()
        out = {}
        for a, b in pairs:
            out[a, b] = yield from s.ohms({s.src[a], s.ret[b]})
        yield from s.put(())
        yield from s.zero()
        return out  # nothing sticks after the last pair either

    def contact_map(s, pairs, want=None):
        """want: the pairs that must be joined. All others must be apart."""
        try:
            bad = yield from s.self_test()
            if bad:
                return dict(ok=None, value=None, why=f'relay or wire of contact {bad} makes no contact')
            R = yield from s.matrix(pairs)
        except Quiet as e:
            s.off()
            return dict(ok=None, value=None, why=str(e))
        on = sorted(p for p, v in R.items() if v < SHORT)
        mid = {p: round(v) for p, v in R.items() if SHORT <= v <= OPEN}
        if want is None:
            return dict(ok=None if mid else True, value=on, why=f'not clear: {mid}' if mid else '')
        w = set(map(tuple, want))
        miss = sorted(w - set(on))
        more = sorted(set(on) - w)
        why = '; '.join(
            f'{t} {[(a + 1, b + 1) for a, b in L]}'
            for t, L in (
                ('open:', [p for p in miss if p not in mid]),
                ('joined by mistake:', more),
                ('bad contact:', sorted(mid)),
            )
            if L
        )
        return dict(ok=not why, value=on, why=why)

    def off(s):
        [s.bus.write((s.m, *r), 'off') for r in s.all]
        s.closed = set()


class Loop:
    """Four-wire resistance in milliohm. scale: milliohm for each count of the bridge input, from the bench test with a 10 milliohm resistor."""

    def __init__(s, bus, m, switch, read, scale, lo=8.0, hi=16.0):
        s.bus, s.m, s.switch, s.read, s.scale, s.lo, s.hi = bus, m, switch, read, scale, lo, hi

    def off(s):
        s.bus.write((s.m, *s.switch), 'off')

    def mods(s):
        return {s.bus.mod[s.m, '', str(sl)] for sl, _ in (s.switch, s.read)}

    def value(s, n=8):
        q = s.bus.mod[s.m, '', str(s.read[0])]
        V = []
        for _ in range(n):
            t0 = s.bus.now
            while q.seen <= t0:
                if s.bus.now - t0 > LOST:
                    raise Quiet(q.lost or q.name)
                yield
            V.append(q.val[s.read[1] - 1])
        V.sort()
        return sum(V[2:-2]) / (n - 4)

    def test(s):
        q = s.bus.mod.get((s.m, '', str(s.read[0])))
        if q is None or not getattr(q, 'map', None) or not s.scale:
            return dict(ok=None, value=None, why='bridge input not taught yet: run registers.py and the bench test')
        try:
            s.off()
            t0 = s.bus.now
            while s.bus.now - t0 < 0.4:
                yield
            a = yield from s.value()
            s.bus.write((s.m, *s.switch), 'on')
            t0 = s.bus.now
            while s.bus.now - t0 < 0.6:
                yield
            b = yield from s.value()
        except Quiet as e:
            return dict(ok=None, value=None, why=str(e))
        finally:
            s.off()
        r = (b - a) * s.scale
        return dict(
            ok=bool(s.lo <= r <= s.hi),
            value=round(r, 2),
            why=(
                ''
                if s.lo <= r <= s.hi
                else (
                    'no way through'
                    if r > 1000
                    else (
                        'current does not flow'
                        if abs(r) < 0.5
                        else 'resistance too low: another path' if r < s.lo else 'joint resistance too high'
                    )
                )
            ),
        )


def meters(bus, cal=None):
    """The three devices, with their relay numbers from the terminal tables."""
    rd = lambda m: list(csv.DictReader(open(B / 'Machines' / m / 'terminals.csv', encoding='utf-8')))
    find = lambda m, t, k: [(r['slot'], int(r['channel'])) for r in rd(m) if r['terminal'] == t and k in r['use']]
    out = {}
    have = bus.cfg['machines']
    cal = cal or {}
    if 'C-Passive-scanner' in have:
        r = find('C-Passive-scanner', 'RL16', 'relay bank contact')
        v = find('C-Passive-scanner', 'AI8', 'relay bank')
        assert len(r) == 14 and len(v) == 2
        out['C-Passive-scanner'] = Scanner(
            bus,
            'C-Passive-scanner',
            dict(enumerate(r[:5])),
            dict(enumerate(r[5:10])),
            *v,
            dict(zip(('10 ohm', '1 k', '20 k', 'link'), zip(r[10:], (10.0, 1000.0, 20000.0, 0.0)))),
        )
    if 'E-Distribution' in have:
        r = find('E-Distribution', 'RL16', 'Matrix meter contact')
        v = find('E-Distribution', 'AI8', 'Matrix meter')
        assert len(r) == 32 and len(v) == 2
        out['E-Distribution'] = Scanner(bus, 'E-Distribution', dict(enumerate(r[:16])), dict(enumerate(r[16:])), *v)
    if 'E-Harness' in have:
        (a,) = find('E-Harness', 'RL8', 'test module')
        (b,) = find('E-Harness', 'LC3', 'test module')
        out['E-Harness'] = Loop(bus, 'E-Harness', a, b, cal.get('loop'))
    for m, q in cal.get('modules', {}).items():
        if m in have and q.get('tester'):
            out[m] = modules.Tester(bus, m, q['tester'])
    for n, q in cal.get('modules', {}).items():
        m = modules.home_of(n, have) if q.get('card') else None
        if m in have:
            import calibrator, modbus

            c = calibrator.Calibrator(
                bus, m, calibrator.Card(q['card'] if hasattr(q['card'], 'words') else modbus.serial_line(q['card']))
            )
            if m in out:
                out[m].cal = c
            else:
                out[m] = c
    return out


def program(M, m, check, want=None):
    """The measuring program for one order of looks.csv."""
    q = M[m]
    if check == 'board test':
        return q.program(want)
    if check == 'calibrate':
        return (getattr(q, 'cal', None) or q).program(want)
    if check == 'loop':
        return q.test()
    if check == 'reference':

        def ref():
            try:
                return (yield from q.reference())
            except Quiet as e:
                q.off()
                return dict(ok=None, value=None, why=str(e))

        return ref()
    P = (
        [(a, b) for a in range(5) for b in range(5)]
        if m == 'C-Passive-scanner'
        else [(a, b) for a in range(16) for b in range(a + 1, 16)]
    )
    if (
        m == 'C-Passive-scanner'
    ):  # source and return side are different probes here: no probe can be read against itself
        q.self_test = lambda: iter(())
        q.self_test = _none
    return q.contact_map(P, want)


def _none():
    return []
    yield
