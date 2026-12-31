"""The bench test of one cell: leads a person through everything that has to be right before the program may run it, and writes what it finds into bench_<Cell>.json.

python cellbench.py CELL               all parts, on the wires that site.json names. Never yet done on hardware
python cellbench.py CELL safety force  only these parts again, for example after a repair. What the others have found is kept
python cellbench.py Gauge first        after the first piece: a person has measured it, and the program learns where cutter and ball really stand
python cellbench.py Gauge masters      types in what the certificate of the plate with the master rings and the paper of the ground bar say, and how deep the slot in the plate is
python cellbench.py --test [Cell]      on simulated drives and modules: sound cells pass, planted faults are found. About a minute and a half with three processes

The program asks, a person looks, measures and answers. It never believes itself: how far something moved, whether it turned and what a gauge shows comes from the person.
Before anybody knows that an axis goes where it should, it moves alone, slowly, and only as far as alone.py has found free with all others at home.
The beam of the laser is never switched on here. A fault in one of the first parts ends the test, because what follows would run a cell that is wired wrongly.
While a person answers, the buses go on: a drive that hears nothing for 0.1 s switches off.
Whoever reaches into the cell opens a hatch, and that takes the power of every motor. Before anything moves again the program asks for the hatches and the blue button,
switches the same motors on and drives them over their home switches: a drive forgets its count, and an axis without a brake may have been pushed.
"""

import json, multiprocessing, pathlib, re, sys, time

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import bench, cellbus, cells, ethercat

GATES = 'Cell may run', 'Power is on'
OPEN = 'Heaters are cut'  # a contact that shuts when the contactors open
MAINS = 'Laser has mains'
BEAM = cells.BEAM
SLOW = 0.1  # share of the full speed at which wheels and fans turn here
WARM, CREEP = 8.0, 3.0  # K that a heater has to bring, K that nothing else may gain
FIRST = 'modules', 'supplies', 'safety', 'axes'  # a fault in one of these ends the test
PARTS = (*FIRST, 'small', 'inputs', 'readings', 'outputs', 'spindles', 'heaters', 'force', 'give', 'odrives', 'scales', 'board', 'laser', 'rings', 'camera', 'trays')  # fmt: skip
STAMP = lambda: time.strftime('%Y-%m-%d')
# questions for which a hand reaches into the cell, so a hatch is open and the power of every motor is away
INSIDE = {'mark', 'moved', 'where', 'gap', 'block', 'make', 'load', 'unload', 'lever', 'free', 'card', 'tray'}
LIFT = 20.0  # degrees by which a motor lifts a weight that hangs on a lever from its rest


class CellBench(bench.Bench):
    span = 4000.0, 20000.0  # uA
    slack = 0.35  # our own actuators are as long as the way of their axis, and nobody finds the mark better than that
    think = 0.1  # the simulated person is quick
    warm = 120.0  # s that a heater may need for WARM. Then twice a quarter of it: its heat comes through, and nothing goes on
    boot = 40.0  # s until the last drive has to answer after the contactors have shut
    only = None  # for the test: signals that inputs, readings, outputs, spindles, force and give look at. None: all

    def __init__(s, cell, bus, ask, cfg, has=None, dt=0.02, save=None):
        """ask(kind, text, *more): the person. has: what an earlier test has found. save: gets everything after each part."""
        s.m, s.bus, s.ask, s.cfg, s.dt, s.save = cell, bus, ask, cfg, dt, save or (lambda q: None)
        s.q = cells.load(cell)
        s.sig, s.A = s.q['signals'], {n: a for u in s.q['units'].values() for n, a in u.items()}
        s.has = dict(edge={}, small={}, load={}, can={}, give={}, zero={}, parts={}) | (has or {})
        bus.cal = s.has  # the bus counts with it from now on
        s.F, s.can, s.dev = cellbus.facts(cell, s.q), cellbus.can(cell), cellbus.devices(cell)
        s.t, s.hands, s.pulse, s.bad, s.homed = 0.0, 0, {}, [], set()
        s.hold = set()  # drives that the program has switched on. A stop switches them off without asking it
        s.tried = set()  # axes whose brake has held

    # --- what the program sees and does ---
    see = cells.Unit.sees

    def each(s, L):
        return [(n, q) for n, q in L.items() if s.only is None or n in s.only]

    def within(s, n, sec, f):
        """Does the signal come true within so many seconds?"""
        return s.wait(sec, lambda: f(s.see(n)))

    def on(s, D, v):
        if v and not s.power():
            return False
        s.hold = s.hold | {*D} if v else s.hold - {*D}
        return super().on(D, v)

    def go(s, d, a, z, sec):
        return s.power() and super().go(d, a, z, sec)

    def power(s):
        """Called before anything moves or is switched on. An open hatch has taken the power: a person shuts the cell, and the motors that were on come back where they stood."""
        if s.bus.safety():
            return True
        was, s.hold = sorted(s.hold), set()
        w = [k.split('/')[1] for k, a in s.A.items() if {*a['drives']} & {*was} and all(d in s.has['edge'] for d in a['drives'])]  # fmt: skip
        if not s.shut(f". {' and '.join(w)} then goes slowly over its home switch, up to 3 mm, or 14 degrees where it turns: its drive has forgotten where it stands, and it may have been pushed" if w else ''):  # fmt: skip
            return False
        if was and not s.on(was, True):
            s.fault('after the hatch was shut these drives do not switch on again:', ', '.join(was))
            return False
        return all([s.known(k) for k, a in s.A.items() if {*a['drives']} & {*was}])

    def known(s, n):
        """After the power was away: does the axis still stand where the program believes it to be? Its home switch says so."""
        a, w = s.A[n], n.split('/')[1]
        D = a['drives']
        if 'edge' not in a or any(d not in s.has['edge'] for d in D):
            return True  # in the part axes: a person measures its place at the next question anyway
        x = s.bus.position(D[0]) / a['per_mm']
        for d in D:
            m = s.over(n, a, d)
            off = None if m is None else m / a['per_mm'] - s.has['edge'][d]
            if off is None or abs(off) > 0.25 * min(1.0, abs(a['edge']) / 1.5):
                s.homed.discard(n)
                by = 'its home switch does not change' if off is None else f"it is {off:+.2f} {a['unit']}s"
                s.fault(f'{w} does not stand where it stood before the hatch was opened: {by}. Somebody has pushed it, or its brake slips. Do this part again')  # fmt: skip
                return False
        s.slide(D, a, x, 15.0)
        return True

    def over(s, n, a, d):
        """A slow pass over the home switch, all drives of the axis together. Where it changes, in counts, or None."""
        e = a['edge']
        far = min(abs(e) + ethercat.swing(a), s.free(n)[1]) * (1 if e > 0 else -1)  # by then the switch is off again
        s.slide(a['drives'], a, far)
        s.bus.met(d, True)
        s.slide(a['drives'], a, 0.0, 1.0)
        return s.bus.met(d)

    def put(s, n, on):
        if on and not s.power():
            return
        s.bus.write(tuple(s.sig[n]['at']), 'on' if on else 'off')

    def dial(s, n, v):
        if v and not s.power():
            return
        q = s.sig[n]
        if q['kind'] == 'spindle':
            return s.bus.spin(tuple(q['at']), v)
        s.bus.dial(tuple(q['at']), cells.output(q, v))

    def drives(s):
        return [d for d in s.bus.chain.d if d not in s.can]

    def raw(s, d):
        """What the drive shows of its force, the middle of half a second."""
        s.power()
        L = []
        s.wait(0.5, lambda: L.append(s.bus.chain.load(d)))
        L = [v for v in L if v is not None]
        return sum(L) / len(L) if L else None

    def shut(s, then=''):
        """The cell gets its power, the only way that there is: at its own buttons."""
        s.person(
            'reset',
            f'Take your hands and tools out, shut every hatch, let go of the stop button and press the blue button at the cell{then}. Then Enter',
        )
        return s.awake()

    def awake(s):
        D = s.bus.chain.d
        ok = s.wait(s.boot, lambda: s.bus.safety() and all(D[d].ok and not s.bus.chain.error(d) for d in D))
        if not ok:
            off = [n for n in GATES if not s.see(n)] or [f"{d} {s.bus.chain.error(d) or 'does not answer'}" for d in D if s.bus.chain.error(d) or not D[d].ok]  # fmt: skip
            s.fault('the cell does not get its power:', ', '.join(off))
        return ok

    def run(s, parts=PARTS):
        """What comes first and has never been passed is done first, whatever somebody asks for."""
        s.wait(3.0)
        ok = lambda p: s.has['parts'].get(p, {}).get('ok')
        for p in [p for p in PARTS if p in parts or p in FIRST and not ok(p)]:
            n = len(s.bad)
            if p != 'modules' and not s.bus.safety() and not s.shut():
                break
            getattr(s, p)()
            s.off()
            new = s.bad[n:]
            s.has['parts'][p] = dict(when=STAMP(), ok=not new, faults=new)
            if p == 'axes':
                s.has.pop('numbered', None)
                if not new:
                    s.has['numbered'] = STAMP()
            if p == 'safety':
                s.has.pop('signed', None)
                if not new:
                    who = s.person('sign', 'Everything that has to take the power away has done so, and nothing came back by itself. Who has seen it? Name, or empty when nobody signs')  # fmt: skip
                    s.has |= dict(signed=dict(by=who, when=STAMP())) if who else {}
            s.has.pop('passed', None)
            if all(ok(k) for k in PARTS):
                s.has['passed'] = STAMP()
            s.save(s.has)
            if new and p in FIRST:
                break
        return not s.bad

    def off(s):
        for n, q in s.sig.items():
            if q['kind'] == 'do':
                s.put(n, False)
            elif q['kind'] in ('dial', 'spindle'):
                s.dial(n, 0.0)
        for d in s.bus.chain.d:
            s.bus.torque(d, False)
            s.bus.brake(d, False)
        s.hold = set()
        s.wait(0.3)

    # --- parts ---
    def modules(s):
        [s.fault(q.lost or f'{q.name} does not answer') for q in s.bus.by[s.m] if q.lost or q.seen < 0]
        used = {q['at'][1] for q in s.sig.values()}
        for k in sorted({(r['module'], r['type']) for r in s.bus.unknown if r['module'] in used}):
            s.fault(*k, 'nobody knows its registers: python registers.py')
        if not s.bad:
            s.shut()

    def supplies(s):
        for d in s.dev:
            if d['kind'] != 'supply':
                continue
            v = float(re.search(r'(?:NDR|UHP|DDR)-\w+-(\d+)', d['part_number'])[1])
            x = s.person(
                'volts', f"Volts at the output of {d['name']}, {d['part_number']}. It should give {v:g}", d['name'], v
            )
            if x is None or abs(x - v) > 0.05 * v:
                s.fault(f"supply {d['name']} gives {x} V and not {v:g}")
        for d in s.dev:  # it hangs on no output, so nothing later looks at it
            if d['kind'] == 'fan' and not d['driven_by'] and not s.person('confirm', f"{d['name']}: it runs and blows through its filter (y/n)", d['name']):  # fmt: skip
                s.fault(f"{d['name']} stands: look at its two wires and at the fuse of the outputs")

    def safety(s):
        """Each thing that has to take the power away, one after the other. Nothing may come back before somebody presses the blue button."""
        L = [d for d in s.dev if d['safety'] == 'yes' and (d['kind'] == 'lock' or d['name'] == 'Stop button')]
        L.sort(key=lambda d: d['name'] != 'Stop button')
        for i, d in enumerate(L):
            n = d['name']
            if 'limit' in d['safe_state']:  # only the safety controller sees this one
                if not s.person('confirm', f"{n}: {d['safe_state']}. Try both and look at the lamps of the safety controller. Right (y/n)", n):  # fmt: skip
                    s.fault(f'{n} does not do what it should')
                continue
            laser = 'laser' in d['safe_state']
            gate = MAINS if laser else GATES[0]
            if laser:
                s.person(
                    'leaf',
                    'Shut the box of the laser, its drawer and its sliding door, all by hand. The key of the laser stays off. Then Enter',
                )
                if not s.within(gate, 5.0, bool):
                    return s.fault(f'{gate} stays off')
            s.person('trip', f'{n}: open it or press it, and leave it like that. A lock opens after its button. Then Enter', n)  # fmt: skip
            if not s.within(gate, 1.0, lambda v: not v):
                return s.fault(f'{n} does not take the power away')
            if laser:
                s.person('leaf', f'{n}: shut it again. Then Enter')
                continue
            if not s.within(GATES[1], 3.0, lambda v: not v):
                return s.fault(f'{n}: a contactor stays shut')
            if OPEN in s.sig and not s.within(OPEN, 3.0, bool):
                return s.fault(f'{OPEN} does not come: the contactors of the heaters stay shut, or its wire is broken')
            if not i and not s.person('dead', 'Measure behind the contactors: is the 48 V gone (y/n)'):
                return s.fault('the 48 V stays although both contactors say that they are open')
            s.person('heal', f'{n}: shut it or let it go again, but do not press the blue button. Then Enter', n)
            if n in cellbus.returns(s.m):
                if not s.within(GATES[1], 5.0, bool) or not s.see(GATES[0]):
                    return s.fault(
                        f'{n}: the power has to come back by itself, because nobody can reach in there. It stays off'
                    )
                if not s.awake():
                    return
                continue
            s.wait(2.0)
            if s.see(GATES[0]) or s.see(GATES[1]):
                return s.fault(f'{n}: the power comes back by itself')
            if not s.shut():
                return
            if OPEN in s.sig and not s.within(OPEN, 3.0, lambda v: not v):
                return s.fault(f'{OPEN} stays on although the contactors are shut')

    # --- axes ---
    def free(s, n):
        """(side, how far): the way that this axis may go alone from home. To the side of its home switch, otherwise to the longer one."""
        a = s.A[n]
        lo, hi = s.q['alone'][n]
        side = (1 if a['edge'] > 0 else -1) if 'edge' in a else (1 if hi >= -lo else -1)
        return side, hi if side > 0 else -lo

    def home(s, n, a):
        """The program asks where the axis stands, because nothing else can tell it on the first day. A person has to bring it into the way that is free."""
        w, (lo, hi) = n.split('/')[1], s.q['alone'][n]
        hold = ' Its brake holds it: hold up what could sink and turn the screw while the brake gets 24 V from another supply.' if s.brake(a) else ''  # fmt: skip
        x = s.person('mark', f"{w}: open the hatch and bring it to its home mark by hand while its motor is off.{hold} How far from the mark does it stand now, in {a['unit']}s with its sign (0: at the mark)", n)  # fmt: skip
        if x is None or not lo - 0.05 <= x <= hi + 0.05:
            return s.fault(f'{w}: {x} from its home mark, it may stand between {lo:g} and {hi:g}')
        for d in a['drives']:
            s.bus.chain.place(d, x * a['per_mm'], s.bus.ref.get(d), a['per_mm'])
        s.wait(0.2)
        s.homed.add(n)
        return min(max(x, lo), hi)

    def brake(s, a):
        return any(s.F.get(d, {}).get('brake') == 'yes' for d in a['drives'])

    def ready(s, n, a):
        """For the later parts: the axis stands at home and has its power."""
        w = n.split('/')[1]
        if n not in s.homed and s.home(n, a) is None:
            return False
        if not s.on(a['drives'], True):
            s.fault(f'{w}: its drive does not switch on', *(f'{d} {s.bus.chain.error(d)}' for d in a['drives']))
            return False
        s.slide(a['drives'], a, 0.0)
        return True

    def slide(s, D, a, z, speed=5.0):
        """All these drives to z, slowly."""
        if not s.power():
            return False
        speed *= 4 if a['unit'] == 'degree' else 1
        sec = max(max(abs(z - s.bus.position(d) / a['per_mm']) for d in D) / speed, 0.3)
        [s.bus.move(d, z * a['per_mm'], sec, 0.0) for d in D]
        return s.wait(sec + 2.0, lambda: all(s.bus.standstill(d) for d in D))

    def far(s, n, D, a, x, z, tol, text=''):
        """Goes from x to z mm or degrees from home and asks how far it really stands from there."""
        w = n.split('/')[1]
        s.slide(D, a, z)
        r = s.person('moved', f"{w}: how far from its home mark does it stand now, in {a['unit']}s with its sign? It should be {z:g}{text}", n, D)  # fmt: skip
        if r is not None and abs(r - z) <= tol:
            return True
        why = ''
        if r is not None and abs(r - x) <= tol:
            why = '. If another axis has moved, two motors have changed their plugs'
        elif r is not None and (r - x) * (z - x) < 0:
            why = '. It went the wrong way'
        s.fault(f"{w}, {' and '.join(D)}: told to go from {x:g} to {z:g}, it stands at {r}{why}")
        s.on(a['drives'], False)
        return False

    def axes(s):
        for n, a in s.A.items():
            if a['kind'] != 'servo' or a.get('loose'):
                continue
            D, w, turn = a['drives'], n.split('/')[1], a['unit'] == 'degree'
            [s.has['edge'].pop(d, None) for d in D]  # found anew below
            x = s.home(n, a)
            if x is None:
                return
            if not s.on(D, True):
                return s.fault(f'{w}: its drive does not switch on', *(f'{d} {s.bus.chain.error(d)}' for d in D))
            if s.brake(a) and not s.holds(w, a):
                return
            side, most = s.free(n)
            for d in D:  # each side of a pair alone, 0.25 mm: that much a gantry can take
                by = 0.25 if len(D) > 1 else min(20.0 if turn else 2.0, most)
                z = x + side * by * (1 if (x + side * by) * side <= most else -1)
                if not s.far(n, [d], a, x, z, 0.1 * by + (1.0 if turn else 0.05)):
                    return
                s.slide([d], a, x)
            s.slide(D, a, 0.0)
            if not turn and min(20.0, most) >= 2.5:  # the pitch and the gear: 1 % and what a calliper misses
                z = side * min(20.0, most)
                if not s.far(n, D, a, 0.0, z, 0.01 * abs(z) + 0.05, ', measured with a calliper'):
                    return
            for d in D if 'edge' in a else ():
                s.switch(n, a, d)
            s.slide(D, a, 0.0)
            s.on(D, False)

    def holds(s, w, a):
        """The next questions put a hand under this axis, and then only its brake holds it. So the brake is tried first, while the cell is shut."""
        D = a['drives']
        p = [s.bus.position(d) for d in D]
        s.on(D, False)
        s.wait(1.5)
        far = max(abs(s.bus.position(d) - q) for d, q in zip(D, p)) / a['per_mm']
        if far > bench.SAG:
            return s.fault(
                f'{w} sinks {far:.2f} {a["unit"]}s on its brake. Nobody may reach under it: prop it up before a hatch is opened'
            )
        s.tried.add(w)
        return s.on(D, True) or s.fault(f'{w}: its drive does not switch on a second time')

    def switch(s, n, a, d):
        """Where the home switch really changes: a slow pass over it, all drives of the axis together. The later program corrects itself by this place."""
        w, e = n.split('/')[1], a['edge']
        off, m = min(1.0, abs(e) / 1.5), s.over(n, a, d)
        if m is None:
            s.fault(f'{w}, {d}: its home switch does not change between {e:g} and 0')
        elif abs(m / a['per_mm'] - e) > 0.6 * off:
            s.fault(
                f"{w}, {d}: its home switch changes at {m / a['per_mm']:.2f}, it should be near {e:g}: move its flag"
            )
        else:
            s.has['edge'][d] = round(m / a['per_mm'], 3)
            s.bus.ref[d] = m
            s.bus.chain.d[d].edge, s.bus.chain.d[d].slip = m, 0.0

    def small(s):
        """The small drives measure their own place. Which way the rod points and where the axis has its home is found with one small move."""
        for n, a in s.A.items():
            if a['kind'] != 'small':
                continue
            for d in a['drives']:
                w = n.split('/')[1]
                k = len(s.bad)
                if not s.meet(w, a, d):
                    if len(s.bad) == k:
                        s.fault(f'{w}, {d}: its place could not be found')
                    s.has['small'].pop(d, None)
                    continue
                side, most = s.free(n)
                z = side * 0.9 * most
                s.slide([d], a, z)
                r = s.person('moved', f'{w}: how far from its home mark does it stand now, in mm with its sign? It should be {z:g}', n, [d])  # fmt: skip
                if r is None or abs(r - z) > 0.3 * a['stroke'] / 50 + a.get('inpos', 0.15):
                    s.fault(f'{w}, {d}: told {z:g} mm, went {r}')
                    s.has['small'].pop(d, None)
                s.slide([d], a, 0.0)

    # --- inputs and outputs ---
    @property
    def shown(s):
        """Signals that another part looks at, because something is switched on there."""
        return {p for q in s.sig.values() for p in q.get('proof', ())} | set(s.q['block']) | {*GATES, OPEN, MAINS}

    def inputs(s):
        for n, q in s.each(s.sig):
            if q['kind'] not in ('di', 'turns') or n in s.shown:
                continue
            old = bool(s.see(n))
            for v in (not old, old) if q['kind'] == 'di' else (True, False):
                how = ('Turn or pull by hand what it counts' if v else 'Let it stand') if q['kind'] == 'turns' else f"Make it show {'on' if v else 'off'}: hold a target there, block it or pull its plug"  # fmt: skip
                if v and 'bench' in q:
                    how = q['bench']
                s.person('make', f'{n}: {how}. Then Enter', n, v)
                # what counts pulses says only after some readings that it stands
                if not s.within(n, max(3.0, q['most_s'] if q['kind'] == 'turns' else 0.0), lambda x: x is not None and bool(x) == v):  # noqa: B023  # fmt: skip
                    s.fault(f"{n} does not show {'on' if v else 'off'}")
                    break

    def readings(s):
        """Against an instrument of the person. What rests at zero says nothing there, so it gets a known load."""
        for n, q in s.each(s.sig):
            if q['kind'] != 'ai' or f'{n} out' in s.sig or n in s.rings_:
                continue
            if q.get('range') == 'button':  # each button has a zero of its own
                s.person('unload', f'{n}: nothing may press on it or pull at it now, a wire neither. Then Enter', n)
                s.wait(1.0)
                u = s.bus.level(tuple(q['at']))
                if not 290 <= u <= 710:
                    s.fault(
                        f'{n} shows {u / 1000:.2f} V without a load, and its maker allows 0.3 to 0.7 V: something presses on it, or its wire is broken'
                    )
                    continue
                s.has['zero'][n] = round(u, 1)
            s.wait(0.3)
            v, full = s.see(n), q['full']
            text = f"{n}: the program sees {'nothing' if v is None else format(v, '.4g')}. "
            if v is not None and abs(v) < 0.05 * full:
                how = (
                    q.get('bench')
                    or f'Put a known load on it, about a third of {full:g}: a weight, a voltage, a resistor'
                )
                r = s.person('load', f'{text}{how}. How much is it, in the same unit', n)
                s.wait(1.0)
                v = s.see(n)
                s.person('unload', f'{n}: take the load away again. Then Enter', n)
            else:
                r = s.person(
                    'read',
                    f"{text}{q['bench'] + '. ' if 'bench' in q else ''}"
                    + f'What does your own instrument say, in the same unit (0 to {full:g})',
                    n,
                )
            if v is None or r is None or abs(v - r) > 0.03 * full or abs(r) < 0.05 * full:
                s.fault(f"{n} shows {'nothing: its wire is broken' if v is None else format(v, '.4g')}, a person measures {r}")  # fmt: skip

    def outputs(s):
        relays = {tuple(h['main']) for h in s.q['heaters'].values()}
        enables = {q['enable'] for q in s.sig.values() if 'enable' in q}
        for n, q in s.each(s.sig):
            if q['kind'] != 'do' or n == BEAM or n in enables or tuple(q['at'][1:]) in relays:
                continue
            s.proved(n, lambda: s.put(n, True), lambda: s.put(n, False), f'{n} is on')  # noqa: B023

    def proved(s, n, start, stop, text):
        """Switches something on and off. Its own sensors have to follow, and a person has to see it."""
        q = s.sig[n]
        P = q.get('proof', ())
        rests = [p for p in P if s.sig[p].get('rests') == 0]
        for p in rests:
            if not s.within(p, 15.0, lambda v: v is False):
                return s.fault(f'{p} is on although {n} is off')
        if 'bench' in q:
            text += '. ' + q['bench']
        start()
        s.wait(1.0)  # one round of the slowest line, and a relay
        for p in P:
            if not s.within(p, max(q.get('most_s', 5.0), s.sig[p]['most_s']) + 1.0, bool):
                s.fault(f'{n} is on, but {p} does not come')
        if not s.person(
            'works', f'{text}. Do you see it, hear it or measure it there, and nothing else (y/n)', n, True
        ):
            s.fault(f'{n} does not work, or something else does')
        stop()
        for p in rests:
            if not s.within(p, 40.0, lambda v: v is False):
                s.fault(f'{p} stays on although {n} is off')
        s.wait(0.5)
        if not s.person('works', f'{n} is off again. Right (y/n)', n, False):
            s.fault(f'{n} does not go off')

    def spindles(s):
        for n, q in s.each(s.sig):
            if q['kind'] not in ('spindle', 'dial'):
                continue
            if q['kind'] == 'dial' and 'enable' not in q:
                s.level(n, q)
                continue
            flow = any(
                s.sig[p]['kind'] == 'di' for p in q.get('proof', ())
            )  # a suction switch needs nearly all of the air
            v = (0.8 if flow else SLOW) * q['full']
            at = tuple(q['at'])

            def start():
                s.dial(n, v)  # noqa: B023
                if 'enable' in q:  # noqa: B023
                    s.put(q['enable'], True)  # noqa: B023
                elif not s.wait(20.0, lambda: abs((s.bus.speed(at) or 0.0) - v) < 0.1 * v):  # noqa: B023
                    s.fault(f'{n} does not come to {v:g} turns a minute: {s.bus.speed(at)} {s.bus.chain.error(s.bus._motor(at))}')  # noqa: B023  # fmt: skip

            def stop():
                s.dial(n, 0.0)  # noqa: B023
                if 'enable' in q:  # noqa: B023
                    s.put(q['enable'], False)  # noqa: B023
                    s.wait(5.0)
                elif not s.wait(60.0, lambda: s.bus.speed(at) is not None and abs(s.bus.speed(at)) < 60):  # noqa: B023
                    s.fault(f'{n} does not come to rest')  # noqa: B023

            s.proved(n, start, stop, f"{n} turns{'' if flow else ' slowly'}. It has to turn the way of its arrow, and only this one")  # fmt: skip

    def level(s, n, q):
        """An output that gives volts or a current. A person measures it at the device. The laser gets its largest value, with its beam off."""
        full, back = q['full'], n.removesuffix(' out')
        top = min(q.get('high', full), full) if n == 'Laser source power' else 0.5 * full
        off = (
            0.2 if 'line' in q else 0.03
        )  # no two powder brakes are alike. The program corrects it while the wire runs
        s.dial(n, top)
        s.wait(s.sig[back].get('most_s', 1.5))
        r = s.person(
            'level',
            f"{n}: {q['bench'] + '. ' if 'bench' in q else ''}Measure at the device, in its unit (0 to {full:g}). It should be {top:g}",
            n,
        )
        v = s.see(back) if back != n else top
        s.dial(n, 0.0)
        s.wait(1.5)
        if r is None or abs(r - top) > off * top + 0.015 * full:
            s.fault(f'{n} gives {r} and not {top:g}')
        if v is None or abs(v - top) > 0.03 * full:
            s.fault(f'{back} shows {v} and not {top:g}')

    def heaters(s):
        """Each heater alone until it is a few degrees warmer. Its own sensor follows, no other gets warm, and nothing goes on once it is off."""
        K = s.q['heaters']
        T = lambda: {n: s.bus.temp((s.m, *h['sensors'][0])) for n, h in K.items()}
        for n, h in K.items():
            s.power()
            a = T()
            if not -20 < a[n] < 100:
                s.fault(f'{n}: its sensor shows {a[n]:.0f} degrees')
                continue
            s.bus.write((s.m, *h['main']), 'on')
            ok = s.wait(s.warm, lambda: T()[n] - a[n] > WARM)  # noqa: B023
            s.bus.write((s.m, *h['main']), 'off')
            b = T()
            if not ok:
                s.fault(f'{n} does not get warm: {b[n] - a[n]:+.1f} degrees')
            for o in K:
                if o != n and b[o] - a[o] > CREEP:
                    s.fault(f'{n} heats the place of the {o}')
            s.wait(s.warm / 4)
            c = T()[n]
            s.wait(s.warm / 4)
            if T()[n] - c > CREEP:
                s.fault(f'{n} goes on heating after it was switched off')

    # --- forces ---
    def force(s):
        """What a drive shows of its force, against a gauge: without a load, and at some known ones."""
        for n, q in s.each(s.sig):
            if q['kind'] != 'current' or q['at'][1] in s.can or n in s.weighed:
                continue
            d, full = q['at'][1], q['full']
            w, a = next((k, a) for k, a in s.A.items() if d in a['drives'])
            D, axis, turn = a['drives'], w.split('/')[1], a['unit'] == 'degree'
            unit = 'Nm' if turn else 'N'
            if not s.ready(w, a):
                continue
            side, most = s.free(w)
            most = min(most, 26.0 if turn else 6.0)
            z = s.person('gap', f"{axis}: put a {'torque' if turn else 'force'} gauge for {0.5 * full:g} {unit} where it presses, {0.5 * most:.1f} to {0.7 * most:.1f} {a['unit']}s before it touches: nearer it would stand in the way to the home switch. Turn its face to the window. An axis with a brake stays where it is while the hatch is open, do not push any other. How far is that", n)  # fmt: skip
            if z is None or not 0.45 * most <= z <= 0.75 * most:
                s.fault(f'{axis}: the gauge is {z} away, so it cannot be reached or stands in the way')
                s.on(D, False)
                continue
            z -= 0.03 * most  # nothing touches yet, whatever a calliper misses
            s.slide(D, a, side * z)
            zero, seen, v = s.raw(d), [], 0.0
            step = 1.0 if turn else 0.02 if a['per_mm'] > 6000 else 0.05
            while z < most and zero is not None and abs(v) < 500:  # half of what the motor can do is enough
                z = min(z + step, most)
                s.slide(D, a, side * z)
                F = s.person('gauge', f'{axis}: what does the gauge show, read through the window, in {unit}', n)
                v = s.raw(d) - zero
                if F and F > 0.05 * full:
                    seen.append((F, v))
                if F and F >= 0.25 * full:
                    break
            s.slide(D, a, 0.0)
            s.on(D, False)
            if not seen:
                s.fault(f'{axis}: the gauge never showed a force, but its drive {v:+.0f}')
                continue
            F, v = seen[-1]
            off = max(abs(b / v * F - f) for f, b in seen) if v else 0.0
            if abs(v) < 20:  # 2 % of what the motor can do
                s.fault(f'{axis}: its drive does not show its force: {F:g} {unit} and {v:+.0f}')
            elif off > 0.12 * F:
                s.fault(f'{axis}: what its drive shows does not follow the force: {off:.3g} {unit} beside it')
            else:
                s.has['load'][d] = dict(zero=round(zero, 1), full=round(v * full / F, 1))

    def give(s):
        """How far the press and its screw bend until the switch of the springs comes, with a block of known height. The program looks for a stack from there."""
        for n, (w, block) in s.each(s.q['block']):
            a, axis, need = s.A[w], w.split('/')[1], s.sig[n]['full']
            D, travel = a['drives'], next(float(r['value']) for r in s.q['rules'] if r['do'] == 'press' and r['name'] == n)  # fmt: skip
            if s.see(n):
                s.fault(f'{n} is on although nothing presses')
                continue
            if not s.ready(w, a):
                continue
            high = s.person('block', f'{axis}: lay a force gauge with a block on it where the work lies. How high are both together, in mm', n)  # fmt: skip
            z = block - high if high else 0.0
            if not 10.0 < z <= min(a['limits'][1], s.q['alone'][w][1]) - 2.0:
                s.fault(f'{axis}: with {high} mm it would have to go to {z:g}, take another block')
                s.on(D, False)
                continue
            s.slide(D, a, z - 5.0, 15.0)
            gap = s.person('gap', f'{axis}: how far is it from the block now, in mm? It should be 5', n)
            if gap is None or abs(gap - 5.0) > 0.7:
                s.fault(
                    f'{axis}: {gap} mm to the block and not 5: look at its home mark and at the height that was typed'
                )
                s.slide(D, a, 0.0, 15.0)
                s.on(D, False)
                continue
            x = -1.5
            while x < 1.5 and not s.see(n):
                x = round(x + 0.05, 3)
                s.slide(D, a, z + x)
                s.wait(0.3)
            got = bool(s.see(n))
            F = s.person('gauge', f'{axis}: what does the gauge show now, read through the window, in N', n)
            s.slide(D, a, 0.0, 15.0)
            s.on(D, False)
            if not got:
                s.fault(f'{n} does not come, 1.5 mm after the block. The gauge shows {F} N')
            elif F is None or abs(F - need) > 0.08 * need:
                s.fault(f'{n} comes at {F} N, it should be {need:g} N: look at the springs')
            else:
                s.has['give'][n] = round(x - travel, 3)

    # --- devices with a program of their own ---
    def odrives(s):
        """The version of each drive on the CAN line, and its watchdog: without that a motor runs on when the cable breaks."""
        for d, r in s.can.items():
            x, place = s.bus.chain.d[d], r['task'] == 'place'
            if x.heard is None:
                s.fault(f"{r['device']}, {d}: it does not say its version")
                continue
            if place:
                a = next(a for a in s.A.values() if d in a['drives'])
                s.on([d], True)
                s.bus.move(d, s.bus.position(d) + 1440 * a['per_mm'], 12.0, 0.0)
                s.wait(3.0)
            else:
                n = next(n for n, q in s.sig.items() if q['kind'] == 'spindle' and s.bus._motor(tuple(q['at'])) == d)
                s.dial(n, SLOW * s.sig[n]['full'])
                s.wait(8.0)
            ok = s.person('plug', f"{r['device']} turns slowly. Pull the plug of its CAN cable now. Does it run down by itself (y/n)", d)  # fmt: skip
            s.person('back', 'Put the CAN plug in again. Then Enter', d)
            if place:
                s.bus.halt(d)
                s.on([d], False)
            else:
                s.dial(n, 0.0)
            s.wait(2.0)
            s.bus.chain.clear(d)
            s.wait(3.0)
            if ok:
                s.has['can'][d] = list(x.heard)
            else:
                s.fault(f"{r['device']} runs on without its cable: set the watchdog of {d}, see odrive.py")

    def scales(s):
        """Glass scales and the sensor of the wrist against their motors, which a person has checked in axes. What the wrist shows at each of its places is written down: its magnet sits anyhow."""
        for n, q in s.each(s.sig):
            if q['kind'] != 'scale':
                continue
            w, a = q['axis'].split('/')[1], s.A[q['axis']]
            if not s.ready(q['axis'], a):
                continue
            side, most = s.free(q['axis'])
            z, L = side * min(20.0, most), []
            for to in (0.0, z):
                s.slide(a['drives'], a, to)
                s.wait(0.5)
                L.append(s.see(n))
            s.slide(a['drives'], a, 0.0)
            s.on(a['drives'], False)
            if None in L:
                s.fault(f'{n} gives no answer')
            elif abs(L[1] - L[0] - z) > 0.15:
                way = ': it counts the wrong way, find its registers again' if abs(L[0] - L[1] - z) < 0.15 else ''
                s.fault(f'{n}: {w} has gone {z:g} mm and the scale shows {L[1] - L[0]:.3f}{way}')
        for n, q in s.each(s.sig):
            if q['kind'] != 'ib' or 'axis' not in q or not s.ready(q['axis'], s.A[q['axis']]):
                continue
            a, seen = s.A[q['axis']], []
            for c in sorted({r[3][q['axis']] for L in s.q['lists'].values() for r in L if q['axis'] in r[3]}):
                s.slide(a['drives'], a, c, 10.0)
                s.wait(1.0)
                seen.append([c, s.see(n)])
            s.slide(a['drives'], a, 0.0, 10.0)
            s.on(a['drives'], False)
            s.has.setdefault('angle', {}).pop(n, None)
            if any(v is None for _, v in seen):
                s.fault(f'{n} gives no value')
                continue
            by = [((w - v + 180) % 360 - 180) / (d - c) for (c, v), (d, w) in zip(seen, seen[1:])]
            if any(abs(abs(x) - 1) > 0.03 for x in by) or min(by) * max(by) < 0:
                s.fault(f'{n} does not follow the wrist: {seen}')
            else:
                s.has['angle'][n] = [[c, round(v, 2)] for c, v in seen]

    def board(s):
        """The input board of the probe: it says its version, and it feels the probe."""
        n = next((n for n, q in s.sig.items() if q['kind'] == 'ib'), None)
        if n is None:
            return
        if not s.within(n, 1.0, lambda v: v is not None and abs(v) < 0.05):
            return s.fault(f'{n} shows {s.see(n)} although nothing touches it')
        if s.wait(1.0, lambda: s.see(n) is None):
            return s.fault(f'{n}: its board repeats an old reading, or says that its probe is not sound')
        s.person(
            'make', f'{n}: push the ball about 0.5 mm to the side, never more than 0.9, and hold it. Then Enter', n, 0.5
        )
        if not s.within(n, 3.0, lambda v: v is not None and 0.2 < v < 1.0):
            return s.fault(f'{n} does not feel that somebody pushes it: {s.see(n)}')
        s.person('make', f'{n}: let go of it. Then Enter', n, 0.0)
        if not s.within(n, 3.0, lambda v: v is not None and abs(v) < 0.02):
            return s.fault(f'{n} does not come back to zero: {s.see(n)}')
        s.has['ib'] = int(s.bus.mod[s.bus._at(tuple(s.sig[n]['at']))].val[1])

    def laser(s):
        """Its maker has to answer first. The line for the beam is not tried here: that belongs to the first cut, with the maker's instructions."""
        if BEAM not in s.sig:
            return
        who = s.person('maker', 'Laser source: who of its maker has confirmed in writing how its inputs work and that it gives 300 W without a break (F109)? Name and date of the letter, or empty when there is none')  # fmt: skip
        s.has.pop('laser', None)
        if who:
            s.has['laser'] = who

    # --- what only the axis cell has ---
    @property
    def rings_(s):
        """Torque ring -> (signal of the motor behind it, its axis). They hang on a module that only counts."""
        counts = {r['module'] for r in cellbus.channels(s.m) if r['type'] == 'LC3'}
        pair = lambda n: (f"{n.split()[0]} turn load", f"{s.m}/{n.split()[0]} turn")  # noqa: E731
        return {n: pair(n) for n, q in s.sig.items() if q['kind'] == 'ai' and q['at'][1] in counts}

    @property
    def weighed(s):
        """Signals of motors that a weight on a lever measures, and not a gauge."""
        loose = {d for a in s.A.values() if a.get('loose') for d in a['drives']}
        return {v for v, _ in s.rings_.values()} | {n for n, q in s.sig.items() if q['kind'] == 'current' and q['at'][1] in loose}  # fmt: skip

    def mean(s, f):
        L = []
        s.wait(0.6, lambda: L.append(f()))
        L = [v for v in L if v is not None]
        return sum(L) / len(L) if L else None

    def scale(s, n, seen, back):
        """What one Nm is, from pairs of torque and reading. None when the reading does not follow."""
        if any(F is None or F < 0.1 for F, _ in seen):
            return s.fault(f'{n}: nobody knows how much hung on the lever')
        F, v = seen[-1]
        if abs(v) < 20:
            return s.fault(f'{n} does not feel the weight')
        off = max(abs(b / v * F - f) for f, b in seen)
        if off > 0.5 * F:
            return s.fault(f'{n} does not feel the weight')
        if off > 0.04 * F:
            return s.fault(f'{n} does not follow the weight: {off:.2f} Nm beside it')
        if abs(back / v * F) > 0.03 * F:
            return s.fault(f'{n} does not come back when the weight is gone: {back / v * F:.2f} Nm are left')
        return F / v

    def rings(s):
        """Each torque ring and the motor behind it, with weights on a lever at the bit. The motor holds, so both feel the same. A screw gets what the ring says."""
        for n, (load, w) in s.rings_.items():
            if s.only and n not in s.only:
                continue
            a, at, d = s.A[w], tuple(s.sig[n]['at']), s.A[w]['drives'][0]
            if not s.ready(w, a):
                continue
            ring, motor = lambda: s.mean(lambda: s.bus.count(at)), lambda: s.raw(d)  # noqa: B023
            s.person('free', f'{n}: nothing may touch the bit. Then Enter', n)
            if not s.power():  # the motor has to hold for that
                continue
            z, v = ring(), motor()
            if z is None or v is None:
                s.fault(f'{n}: its module or its drive does not answer')
                continue
            R, M = [], []
            for about in (1.0, 2.5):
                F = s.person('lever', f"{n}: clamp the lever on the bit and let it lie on its rest. Hang a weight on it, at the upright driver over the roll, that pulls against the way in which a screw is tightened, with about {about:g} Nm. How many Nm is it: newtons times metres", n, about)  # fmt: skip
                s.slide(a['drives'], a, LIFT)  # the motor lifts it off its rest
                s.wait(1.0)
                R.append((F, ring() - z))
                M.append((F, motor() - v))
                s.slide(a['drives'], a, 0.0)
            s.person('free', f'{n}: take weight and lever away. Then Enter', n)
            if not s.power():
                continue
            s.wait(1.0)
            one, two = s.scale(n, R, ring() - z), s.scale(load, M, motor() - v)
            s.on(a['drives'], False)
            if one and one * R[-1][1] > 0 and two:
                s.has.setdefault('ring', {})[n] = dict(zero=round(z, 1), one=one)
                s.has['load'][d] = dict(zero=round(v, 1), full=round(s.sig[load]['full'] / two, 1))

    def camera(s):
        """Where the camera stands beside the upright driver. The driver has a felt pen in place of its bit and makes its dots itself, then the camera looks at them. The moves were played like those of a tray."""
        n = next((n for n, q in s.sig.items() if q['kind'] == 'camera'), None)
        if n is None:
            return
        import holes

        k = f'{s.m}/Upright'
        W = f'{s.m}/X', f'{s.m}/Y', k
        if not all([s.ready(w, s.A[w]) for w in W]):
            return
        s.person('card', 'Put the felt pen into the upright bit holder, its tip as deep as that of the bit. Lay the white card with the step into an empty tray in the first place, against its pins. No other tray, all other tools up. Shut the hatch. Then Enter', n)  # fmt: skip
        if not s.power():
            return
        rest = s.see('Upright load') or 0.0
        for what, to in s.q['card']:
            to = {w: x for w, x in to.items() if w in W}
            down = what.endswith('pen on the card')
            for w, x in to.items():
                s.go_to(w, x + (3.0 if down else 0.0))
            s.stand(to)
            at = 3.0
            while down and abs((s.see('Upright load') or 0.0) - rest) < 5.0:
                at -= 0.1
                if at < -2.0:
                    s.fault(f'{n}: the pen does not come to the card: look how deep it sits in its holder')
                    s.go_to(k, 0.0)
                    s.stand({k: 0.0})
                    return s.on(s.A[k]['drives'], False)
                s.go_to(k, to[k] + at, 0.1)
                s.stand([k])
            if 'camera' in what:
                s.wait(0.5)
                img, t = [None], s.t

                def shot():
                    img[0] = s.bus.picture(tuple(s.sig[n]['at']), t)  # noqa: B023
                    return img[0] is not None

                if not s.wait(10.0, shot):
                    s.fault(f'{n} gives no picture: look at its cable, at its ring light and at site.json')
                    continue
                q = holes.learn(img[0])
                if isinstance(q, str):
                    s.fault(f'{n}: {q}')
                else:
                    s.has['camera'] = q[0]
        for w in W:
            s.on(s.A[w]['drives'], False)
        s.person('free', 'Take the card and the pen out again and put the bit back. Then Enter', n)

    def go_to(s, w, x, speed=30.0):
        a = s.A[w]
        for d in a['drives']:
            far = abs(x - s.bus.position(d) / a['per_mm'])
            s.bus.move(d, x * a['per_mm'], max(far / speed, 0.05), 0.0)

    def stand(s, W):
        return s.wait(60.0, lambda: all(s.bus.standstill(d) for w in W for d in s.A[w]['drives']))

    def trays(s):
        """The contacts under both places, with a finished axis in its tray: its motor turns, its home switch comes, and the drive shows its torque."""
        for n, a in s.A.items():
            if not a.get('loose'):
                continue
            load = next(k for k, q in s.sig.items() if q['kind'] == 'current' and q['at'][1] == a['drives'][0])
            if s.only and load not in s.only:
                continue
            d, p = a['drives'][0], n[-1]
            s.person('tray', f'Place {p}: take a finished axis with a screw of 5 mm for each turn or less, plug it into its tray, push its carriage by hand to about 30 mm from its home switch and lay the tray against the stop. Its motor shaft has to be free at its back. Then Enter', n)  # fmt: skip
            s.bus.clear(d)
            if not s.on([d], True):
                s.fault(f'the motor in place {p} does not switch on ({s.bus.chain.error(d) or d}): look at the pins of the contact block and at its cable')  # fmt: skip
                s.on([d], False)
                continue
            z = s.bus.position(d) / a['per_mm']
            s.slide([d], a, z + 360.0, 45.0)
            if not s.person('turned', f'Place {p}, through the window: did its motor make one turn, and the carriage go away from the home mark of the axis (y/n)', n):  # fmt: skip
                s.fault(f'the motor in place {p} turns the wrong way or not at all: two wires of a winding are swapped, or it is the motor of the other place')  # fmt: skip
            s.bus.met(d, True)
            for k in range(60):  # back, a quarter of a turn at a time, until the switch comes
                s.slide([d], a, z + 360.0 - 90.0 * (k + 1), 90.0)
                if s.bus.met(d) is not None:
                    break
            else:
                s.fault(
                    f'the home switch of the axis in place {p} does not reach its drive, 14 turns back from where the carriage stood'
                )
            z = s.bus.position(d) / a['per_mm']
            v = s.raw(d)
            F = s.person('lever', f'Place {p}: clamp the small lever on the free end of the motor shaft and let it lie on its rest. Hang a weight on it, about 0.2 Nm, that pulls against the way in which the carriage goes away from the home switch. How many Nm is it', load, 0.2)  # fmt: skip
            s.slide([d], a, z + LIFT)
            s.wait(1.0)
            seen = [(F, s.raw(d) - v)]
            s.slide([d], a, z)
            s.person('free', f'Place {p}: take weight and lever away. Then Enter', load)
            if not s.power():
                continue
            s.wait(1.0)
            one = s.scale(load, seen, s.raw(d) - v)
            s.on([d], False)
            if one:
                s.has['load'][d] = dict(zero=round(v, 1), full=round(s.sig[load]['full'] / one, 1))


# --- the first piece of the gauge cell ---
FAR = 0.4  # mm that cutter or ball may stand beside their places. More is no tolerance but a mistake


def first(has, ask, P):
    """What a person has measured at the first piece, and what the page says about it. Nothing moves here. The faults, empty when has['place'] is new.
    A cutter that stands beside its place makes the chamfer wider where the part looks to one side and narrower where it looks to the other.
    The ball touches both ends from the same side, so its error along Y shows as length. Along X the program sees it by itself.
    P: what cells.json knows about the places of hand, ball and cutter.
    """
    straight, over = P['straight'], P['over']
    want = (
        P['aim'] if has.get('place') else P['wide']
    )  # a piece that was cut with known places is a little narrower on purpose
    ask('read_first', 'The part lies in the second tray, turned over. Turn it back so that its R is on the right again and its end near the R looks to you. All chamfers that are asked for now run round the side that lies below. Then Enter')  # fmt: skip
    say = 'How wide is the chamfer {}, seen along the lower side of the part? A measuring loupe, to 0.05 mm'
    q = {
        k: ask('piece', text, k)
        for k, text in (
            ('high', f'Put a dial gauge on a stand onto the tool plate. How many mm higher than the top of the ball does the ring round the cone stand, while nothing touches the two? Drawn are {over:g} mm, and its stop has to let it stand 0.1 to 0.5 mm higher'),
            ('ball', 'The page says about this part: ball beside its place. How many mm, with its sign?'),
            ('shown', 'The page says about this part: length. How many mm, with its sign?'),
            ('length', 'Measure its length with a micrometer or a caliper of 0.01 mm. How many mm longer than drawn is it? Shorter: with minus'),
            ('side near', say.format('at the long side with the R, in the last 50 mm of the end that looks to you')),
            ('side far', say.format('at the long side with the R, in the last 50 mm of the other end')),
            ('end near', say.format('at the end that looks to you')),
            ('end far', say.format('at the other end')),
        )
    }  # fmt: skip
    if None in q.values():
        return ['a number is missing: nothing was changed']
    w = {k: v for k, v in q.items() if k[:4] in ('side', 'end ')}
    bad = [f'chamfer at the {k}: {v:g} mm. The cone does not reach there, or it cuts far too deep: look at its height and at its ring' for k, v in w.items() if not 0.0 < v < 2 * want]  # fmt: skip
    if not bad and abs(sum(w.values()) / 4 - want) > 0.1 + abs(q['length'] - q['shown']) / 4:
        bad.append(f'the chamfers are {sum(w.values()) / 4:.2f} mm wide on average and not {want:g}: the ring under the cone stands at the wrong height')  # fmt: skip
    if abs(w['end near'] - w['end far']) > 2 * straight:
        bad.append('the chamfers of the two ends differ by more than the program can leave: measure again, or the part has moved in the jaws')  # fmt: skip
    high = round(q['high'] - over, 3)
    if not 0.1 <= high <= 0.5:
        bad.append(f"the ring stands {q['high']:g} mm over the ball. Right are {over + 0.1:g} to {over + 0.5:g}: lower, and a part that hangs a little higher does not reach it. Set the stop of the cutter slide")  # fmt: skip
    if bad:
        return bad
    old = has.get('place') or dict(ball=(0.0, 0.0), cone=(0.0, 0.0))
    y = (q['length'] - q['shown']) / 2
    ball = old['ball'][0] + q['ball'], old['ball'][1] + y
    cone = old['cone'][0] - (w['side near'] - w['side far']) / 2, old['cone'][1] + y + want - (w['end near'] + w['end far']) / 2  # fmt: skip
    if max(map(abs, ball + cone)) > FAR:
        return [f'ball {ball[0]:+.2f} {ball[1]:+.2f}, cutter {cone[0]:+.2f} {cone[1]:+.2f} mm beside their drawn places: that is too much, somebody has to set them']  # fmt: skip
    has['place'] = dict(ball=[round(v, 4) for v in ball], cone=[round(v, 4) for v in cone], high=high, at=STAMP())
    return []


def masters(has, ask, P):
    """What the cell measures itself with: a person reads it off the papers, and measures the slot in the plate once. Nothing moves here. The faults, empty when has['masters'] is new."""
    Q = {f'{d:g}': ask('paper', f'The certificate of the plate: which size does its bore of {d:g} mm have at 20 degrees, in mm with all its digits? The mean, if it names two', f'{d:g}') for *_, d in P['rings']}  # fmt: skip
    say = 'The plate and the micrometer have lain side by side for an hour. How thick is the plate {}, in mm to 0.001?'
    beside = [ask('paper', say.format(f'beside its slot, {w}'), w) for w in ('on the left', 'on the right')]
    inside = ask('paper', say.format('in the slot'), 'slot')
    micro = ask('paper', 'How many mm can this micrometer be wrong, by its paper?', 'micro')
    bar = ask('paper', 'The paper of the ground bar: how many mm is its narrow side from flat?', 'bar')
    if None in (*Q.values(), *beside, inside, micro, bar):
        return ['a number is missing: nothing was changed']
    step = round(sum(beside) / 2 - inside, 4)
    bad = [f'the bore of {k} mm cannot have {v:g} mm: read the certificate of the plate again' for k, v in Q.items() if abs(v - float(k)) > 0.01]  # fmt: skip
    if abs(beside[0] - beside[1]) > 0.005:
        bad.append(f'the plate is {abs(beside[0] - beside[1]):.3f} mm thicker on one side of its slot: wipe it and measure again. If it stays so, the plate has to be ground')  # fmt: skip
    if abs(step - P['step']) > 0.1:
        bad.append(f"the slot is {step:g} mm deep and not {P['step']:g}: the cell looks for its floor there")
    if not 0 < micro <= 0.004:
        bad.append(f'a micrometer that can be {micro:g} mm wrong is not good enough: 0.004 at most')
    if not 0 < bar <= 0.01:
        bad.append(f'a bar that is {bar:g} mm from flat is not good enough: 0.01 at most, and none has 0')
    if not bad:
        has['masters'] = dict(rings=Q, step=step, micro=micro, bar=bar, at=STAMP())
    return bad


# --- a real person and real wires ---
YES = 'dead', 'confirm', 'works', 'plug', 'turned'
NUMBER = 'piece', 'paper', 'volts', 'mark', 'moved', 'where', 'read', 'load', 'level', 'gap', 'gauge', 'block', 'lever'


def asking(kind, text, *more):
    if kind == 'where':  # bench.meet() has no sentence of its own
        text = f'{text}: how far from its home mark does it stand now, in mm with its sign'
    while True:
        x = input(text + ': ').strip()
        if kind in YES:
            if x[:1].lower() in ('y', 'n'):
                return x[:1].lower() == 'y'
        elif kind in NUMBER:
            try:
                return float(x.replace(',', '.'))
            except ValueError:
                if not x:
                    return None  # nobody knows: that counts as a fault
        else:
            return x
        print('  that was no answer to this question')


def real(cell, parts):
    """On the wires of site.json, with the threads that also run the cell later."""
    import run

    import release

    if left := release.unsigned(True, place=cell):  # a spindle, a press or the laser moves in this test
        print(f'{cell} STAYS OFF: {len(left)} signatures are missing, see python release.py {cell}')
        return 1
    sites = json.loads((H / 'site.json').read_text(encoding='utf-8')) if (H / 'site.json').exists() else {}
    if cell not in sites.get('cells', {}):
        print('site.json does not name its network card, CAN adapter and serial ports: python run.py --templates')
        return 1
    f, has = H / f'bench_{cell}.json', cellbus.bench(cell)
    bus = run.wires(cell, sites['cells'][cell], cal=has)
    step = bus.step

    def wait(dt):
        step(dt)
        time.sleep(dt)

    bus.step = wait
    save = lambda q: f.write_text(json.dumps(q, indent=1, ensure_ascii=False), encoding='utf-8')
    b = CellBench(cell, bus, asking, bus.cfg, has, save=save)
    b.live = True
    try:
        ok = b.run(parts)
    finally:
        bus.end()
    print(f"{cell}: {'no fault' if ok else 'FAULTS'}", *b.bad, sep='\n   ')
    left = cellbus.lacks(cell)
    print(*(['still missing before it may run:', *left] if left else ['nothing is missing any more']), sep='\n   ')
    return 0 if ok else 1


# --- test ---
class Hand:
    """An honest person at a simulated cell: looks, measures and does what the program asks for. It answers from what really stands and turns there."""

    def __init__(s, r, b, dice):
        s.r, s.b, s.w, s.dice = r, b, r.w, dice
        s.off, s.volt, s.asleep, s.welded, s.returns = (
            {},
            {},
            set(),
            False,
            False,
        )  # off: marks that are in the wrong place
        s.backward, s.shown, s.wrong = set(), {}, set()  # turns the other way round. dial -> share of its value
        s.sticks = set()  # locks that do not give the power back
        # signals that show only a share of a small weight, something when it is gone, or nothing at all
        s.light, s.stays, s.numb = {}, set(), set()
        s.asked = []
        s.push = None  # (axis, mm): what somebody pushes while the hatch is open
        s.blind = []  # orders that move or switch something on while nobody has shut the cell and pressed its button

    def __call__(s, kind, text, *more):
        s.asked.append(kind)
        if kind in INSIDE:
            s.w.shut = s.w.ok = False
            s.b.wait(0.2)
            if kind == 'moved' and s.b.brake(s.b.A[more[0]]) and more[0].split('/')[1] not in s.b.tried:
                s.blind.append(f'a hand is under {more[0]} {UNTRIED}')
            if s.push and kind == 'gap':
                (n, by), s.push = s.push, None
                for d in s.b.A[n]['drives']:
                    s.r.dr[d].p += by * s.b.A[n]['per_mm']
        return s.where(text) if kind == 'where' else getattr(s, kind)(*more)  # bench.meet() only says which drive

    place = lambda s, n, d: s.r.truth(n, d) + s.off.get(n, 0.0)
    near = lambda s, v, by=0.02: round(v + s.dice.uniform(-by, by), 2)

    def reset(s):
        s.w.shut = s.w.ok = True

    sign = lambda s: 'made up for the test'
    maker = lambda s: 'made up for the test'
    volts = lambda s, n, v: v * s.volt.get(n, 1.004)
    confirm = lambda s, n: n not in s.asleep
    dead = lambda s: not s.w.power() and not s.welded

    def trip(s, n):
        d = next(d for d in s.b.dev if d['name'] == n)
        if n in s.asleep:
            return
        if n in cellbus.returns(s.b.m):
            s.w.open = True
        elif 'laser' in d['safe_state']:
            s.w.gone.add('leaf')
        else:
            s.w.shut = False

    def leaf(s):
        s.w.gone.discard('leaf')
        s.r.dr[next(d for d, n in s.r.axis.items() if n == 'cut/Door')].p = 0.0

    def heal(s, n):
        if n in cellbus.returns(s.b.m):
            s.w.open = n in s.sticks
            return
        s.w.shut = True
        s.w.ok = s.returns

    # axes
    mark = lambda s, n: s.near(s.place(n, s.b.A[n]['drives'][0]))
    moved = lambda s, n, D: s.near(s.place(n, D[0]))
    where = lambda s, d: s.near(s.place(next(n for n, a in s.b.A.items() if d in a['drives']), d))

    # signals
    def make(s, n, v):
        if n not in s.asleep:
            s.w.stuck[n] = 'pulses' if v is True and s.b.sig[n]['kind'] == 'turns' else v

    read = lambda s, n: s.w.shown(n) * s.dice.uniform(0.995, 1.005)

    def load(s, n):
        s.w.stuck[n] = 0.33 * s.b.sig[n]['full']
        return round(s.w.stuck[n], 3)

    def unload(s, n):
        """The first time the wire comes off its pulley: its brake pulls a little even without current. After the known load it goes on again."""
        if n == 'Wire load cell' and n not in s.w.stuck:
            s.w.stuck[n] = 0.0
        else:
            s.w.stuck.pop(n, None)

    level = lambda s, n: s.w.set[n] * s.shown.get(n, 1.0)

    def works(s, n, on):
        """Everything that is on, not only what the program wants to know."""
        w, sig = s.w, s.b.sig
        hides = {q['enable'] for q in sig.values() if 'enable' in q}
        runs = {k for k in sig if sig[k]['kind'] == 'do' and k not in hides and k not in w.dead and w.power() and w.out.get(k)}  # fmt: skip
        runs |= {k for k, q in sig.items() if (q['kind'] == 'spindle' or 'enable' in q) and abs(w.rpm[k]) > 0.02 * q['full']}  # fmt: skip
        return n not in s.backward and runs == {n} if on else n not in runs

    # forces
    def gap(s, n):
        if n in s.b.q['block']:
            return s.near(s.b.q['block'][n][1] - s.w.block[n.split()[0]] - s.r.truth(s.b.q['block'][n][0], None))
        w = next(k for k, a in s.b.A.items() if s.b.sig[n]['at'][1] in a['drives'])
        side, most = s.b.free(w)
        most = min(most, 26.0 if s.b.A[w]['unit'] == 'degree' else 6.0)
        s.w.gauges[n] = w, side, 0.55 * most, s.b.sig[n]['full'] / most
        return s.near(0.55 * most)

    def block(s, n):
        s.w.block[n.split()[0]] = 80.0
        return 80.0

    def gauge(s, n):
        F = s.w.springs(n.split()[0])[1] if n in s.b.q['block'] else s.w.shown(n)
        return round(F * s.dice.uniform(0.99, 1.01), 2)

    # the axis cell: levers with weights, the card, a tray with an axis
    def lever(s, n, about):
        """The weight lies on its rest until the motor lifts it."""
        F = round(about * s.dice.uniform(0.93, 1.07), 3)
        w = (
            s.b.rings_[n][1]
            if n in s.b.rings_
            else next(k for k, a in s.b.A.items() if s.b.sig[n]['at'][1] in a['drives'])
        )
        z = s.w.z(w)
        for k in (n, *s.b.rings_.get(n, ())[:1]):
            v = 0.0 if k in s.numb else F * s.light.get(k, 1.0) if about < 2 else F
            s.w.hung[k] = lambda v=v: v if s.w.z(w) - z > 0.5 * LIFT else 0.0
        return F

    def free(s, n):
        for k in (n, *s.b.rings_.get(n, ())[:1]):
            s.w.hung.pop(k, None)
            if k in s.stays:
                s.w.stuck[k] = 0.3
        s.w.card = None

    def card(s, n):
        s.w.card = {}

    def tray(s, n):
        place, z = int(n[-1]), s.w.z(n)
        s.was = s.r.truth(n, None)
        s.w.own.trays[place] = True
        s.w.own.axis = dict(place=place, lead=5.0, zero=z - 360.0 * 30.0 / 5.0, c=30.0, room=[-6.0, 120.0], v=0.0)

    def turned(s, n):
        return 300 < s.r.truth(n, None) - s.was < 420

    # plugs
    def plug(s, d):
        s.r.can[d].dark = True
        s.b.wait(1.0)
        return s.r.can[d].state != 8

    def back(s, d):
        s.r.can[d].dark = False


def table(cell, seed=1, cycle=ethercat.CYCLE):
    """The cell as it stands on the first day, with simulated drives and modules: empty, nothing was ever made in it, and a person can push and pull at everything."""
    import random
    import simaxis, simcell, simwire

    class Table(simcell.World):
        def shown(w, n):
            if n in w.hung:
                return w.hung[n]()
            return w.force(n) if w.q['signals'][n]['kind'] == 'current' and n not in w.stuck else super().shown(n)

        def pen(w):
            """How hard the pen presses on the card. Where it touches it leaves a dot."""
            z = {k: w.z(f'Axis/{k}') for k in ('X', 'Y', 'Upright')}
            for i, (x, y, top) in enumerate(w.dots):
                if abs(z['X'] - x) < 3 and abs(z['Y'] - y) < 3:
                    deep = top - 0.4 - z['Upright']  # this pen sits a little too high in its holder
                    if deep > 0 and w.writes and i != w.dry:
                        w.card[i] = z['X'] - x, z['Y'] - y
                    return 30.0 * max(deep, 0.0) * (w.writes or 0)
            return 0.0

        def seen(w):
            """What the camera shows of the card."""
            if 'Camera' in w.dead or w.card is None:
                return None
            at = next(to for what, to in w.q['card'] if 'camera' in what)
            by = w.z('Axis/X') - at['Axis/X'], w.z('Axis/Y') - at['Axis/Y']
            see = [
                [i, x + by[0] - w.card[i][0], y - by[1] + w.card[i][1], 3.0, up]
                for i, x, y, _, up in simaxis.holes.card()
                if i in w.card
            ]
            return simaxis.holes.draw(w.own.eye, see, noise=3.0, light=200)

        def force(w, n):
            if n == 'Upright load' and w.card is not None:
                return w.pen()
            if n not in w.gauges:
                return 0.0
            axis, side, at, k = w.gauges[n]
            return max(0.0, side * w.z(axis) - at) * k

        def springs(w, k):
            q = simcell.SPRING[k]
            load = q['load'] * w.soft.get(k, 1.0)
            if k not in w.block:
                return 0.0, 0.0
            top = next(b for n, (_, b) in w.q['block'].items() if n.startswith(k))
            x = max(0.0, w.z(q['axis']) - (top - w.block[k]))
            p = min(max((q['bends'] * x - load) / (q['bends'] + q['rate']), 0.0), q['stop'])
            return p, q['bends'] * (x - p)

        stop = lambda w, n: None
        _pressed = lambda w: None

    r = simwire.Hard(cell, seed)
    dice = random.Random(seed)
    r.w.__class__ = Table  # the simulated bus has made its own world
    r.w.hung = {}
    r.w.gauges, r.w.block, r.w.card, r.w.writes, r.w.dry = {}, {}, None, 1.0, None
    if 'card' in r.w.q:
        C = [to for _, to in r.w.q['card']]
        r.w.dots = [(C[i]['Axis/X'], C[i]['Axis/Y'], C[i + 1]['Axis/Upright']) for i in range(1, len(C) - 3, 3)]
    for d in r.can:
        r.chain.of[d].d[d].hw = None  # nobody has read the versions yet
    b = CellBench(cell, r.connect({}, cycle=cycle), None, r.cfg)
    for at in r.bus.eyes:
        r.bus.eyes[at] = r.w.seen
    r.w.plant = simcell.R.Plant(r.cfg, r.bus, None)  # for the picture of the cell only, it does not run
    for n, a in b.A.items():  # nobody has set the axes exactly to their marks
        if a['kind'] == 'servo' and not a.get('feed') and not a.get('loose'):
            side, most = b.free(n)
            x = side * dice.uniform(0.0, min(3.0, most - 0.3))
            for d in a['drives']:
                if d in r.dr:
                    r.dr[d].p = r.dr[d].base = x * a['per_mm']

    def truth(n, d):
        a = b.A[n]
        d = d or a['drives'][0]
        x = r.dr.get(d)
        return r.B.d[d]['p'] / a['per_mm'] if x is None else x.p / a['per_mm'] * x.dir * x.scale

    r.truth = truth
    for d in r.press:  # friction, and a motor that is stronger than it has to be
        r.dr[d].push = lambda d=d: 30.0 + 0.8 * r.press[d]
    b.ask = s = Hand(r, b, dice)

    def watch(name, does, what):
        old = getattr(r.bus, name)

        def order(*k, **q):
            if does(*k) and not r.w.power():
                s.blind.append(f'{what} {k[0]} is ordered while a hatch is open or the button was not pressed')
            return old(*k, **q)

        setattr(r.bus, name, order)

    watch('move', lambda *k: True, 'a move of')
    watch('torque', lambda d, v: v, 'the current of')
    watch('write', lambda at, v: v == 'on', 'the output')
    rests = {tuple(q['at']) for q in b.sig.values() if 'line' in q}  # these pull with all they have at 0 mA
    watch('dial', lambda at, v: v > 4.0 if at not in rests else v < 16.8, 'the output')
    watch('spin', lambda at, v: v != 0, 'the wheel')
    return r, b, s


BLIND = 'is ordered while a hatch is open'  # what the test sees when the program does not wait for a person
UNTRIED = 'before its brake has held'  # and when a person has to trust a brake that nobody has tried
SOUND = 3  # number from which the simulated cell gets its small differences


def planted(cell):
    """[(what is wrong, part that has to find it, axes or signals that this part looks at or None for all, plant(r, b, h), words of the sentence)]."""
    q, F, dev = cells.load(cell), cellbus.facts(cell), cellbus.devices(cell)
    sig, A = q['signals'], {n: a for u in q['units'].values() for n, a in u.items()}
    can = cellbus.can(cell)
    out = []
    add = lambda name, part, plant, *words, only=None: out.append((name, part, only, plant, words))
    short = lambda n: n.split('/')[1]
    kind = lambda *k: [n for n, s in sig.items() if s['kind'] in k]
    proofs = {p for s in sig.values() for p in s.get('proof', ())}

    # modules, drives, supplies, safety
    slot = sorted({s['at'][1] for s in sig.values() if s['at'][0] == cell and s['kind'] not in ('spindle', 'ib')})[0]
    add(f'module {slot} does not answer', 'modules', lambda r, b, h: setattr(r.M[slot], 'silent', True), slot)
    d0 = next(iter(F))
    add(f'the cable of {d0} is out', 'modules', lambda r, b, h: setattr(r.dr[d0], 'lost', True), d0.split('.')[0])
    add(f'{d0} reports a short circuit', 'modules', lambda r, b, h: setattr(r.dr[d0], 'err', 0x2310), d0.split('.')[0])
    for d in can:
        add(f'the CAN plug of {d} is out', 'modules', lambda r, b, h, d=d: setattr(r.can[d], 'dark', True), d)
        add(f'{d} speaks another protocol', 'modules', lambda r, b, h, d=d: setattr(r.can[d], 'protocol', 1), d)
        add(f'{d} has no watchdog', 'odrives', lambda r, b, h, d=d: setattr(r.can[d], 'watch', 1e9), 'watchdog', d)
    add('a supply gives a fifth too little', 'supplies', lambda r, b, h: h.volt.update(G2=0.8), 'G2')
    if any(d['name'] == 'Cabinet fan' for d in dev):
        add('the fan of the cabinet stands', 'supplies', lambda r, b, h: h.asleep.add('Cabinet fan'), 'Cabinet fan stands')  # fmt: skip
    add('the stop button does nothing', 'safety', lambda r, b, h: h.asleep.add('Stop button'), 'Stop button does not')
    locks = [d for d in dev if d['safety'] == 'yes' and d['kind'] == 'lock']
    for d in locks:
        n = d['name']
        add(f'{n} does nothing', 'safety', lambda r, b, h, n=n: h.asleep.add(n), n)
        if n in cellbus.returns(cell):
            add(f'{n} does not give the power back', 'safety', lambda r, b, h, n=n: h.sticks.add(n), n, 'by itself')
    add('a contactor is welded', 'safety', lambda r, b, h: r.w.stuck.update({GATES[1]: True}), 'contactor stays shut')
    add('the 48 V go past the contactors', 'safety', lambda r, b, h: setattr(h, 'welded', True), '48 V')
    add('the power comes back without the button', 'safety', lambda r, b, h: setattr(h, 'returns', True), 'by itself')
    if OPEN in sig:
        add('the contact of the heaters is dead', 'safety', lambda r, b, h: r.w.stuck.update({OPEN: False}), OPEN)

    # axes
    def odd(r, d, way=1, scale=1.0):
        """Another direction or another pitch, but it stands where it stood."""
        x = r.dr[d]
        x.dir, x.scale = way, scale
        x.p = x.base = x.p / way / scale

    mm = [n for n, a in A.items() if a['kind'] == 'servo' and a['unit'] == 'mm' and len(a['drives']) == 1 and 'edge' in a and max(map(abs, q['alone'][n])) > 15]  # fmt: skip
    n1, n2 = mm[0], mm[-1]  # a cell may have only one such axis
    (d1,), (d2,) = A[n1]['drives'], A[n2]['drives']
    if n1 != n2:
        add(f'the motors of {n1} and {n2} have changed their plugs', 'axes', lambda r, b, h: setattr(r.master, 'D', r.dr | {d1: r.dr[d2], d2: r.dr[d1]}), short(n1), 'plugs', only=[n1, n2])  # fmt: skip
    add(f'{n1} goes the wrong way', 'axes', lambda r, b, h: odd(r, d1, -1), short(n1), 'wrong way', only=[n1])
    add(f'{n2} has a screw with another pitch', 'axes', lambda r, b, h: odd(r, d2, 1, 1.05), short(n2), 'stands at', only=[n2])  # fmt: skip
    add(f'{n1} is jammed', 'axes', lambda r, b, h: setattr(r.dr[d1], 'drag', 0.75), short(n1), 'stands at', only=[n1])
    add(f'the home switch of {n1} is dead', 'axes', lambda r, b, h: r.w.dead.add(f'{n1} home'), short(n1), 'does not change', only=[n1])  # fmt: skip
    add(f'the flag of {n2} sits 0.8 mm beside its place', 'axes', lambda r, b, h: r.shift.update({d2: 0.8}), short(n2), 'flag', only=[n2])  # fmt: skip
    add(f'{n1} stands far from its mark', 'axes', lambda r, b, h: h.off.update({n1: 60.0}), short(n1), 'may stand', only=[n1])  # fmt: skip
    for n in [n for n, a in A.items() if any(F.get(d, {}).get('brake') == 'yes' for d in a['drives'])][:1]:

        def slips(r, b, h, n=n):
            for d in A[n]['drives']:
                x = r.dr[d]
                x.slip, x.g = True, 0.001 * A[n]['per_mm']  # half a mm in each second, also before the test begins
                x.p = x.base = (12 if q['alone'][n][1] > 13 else -12) * A[n]['per_mm']
                x.lo -= 5 * A[n]['per_mm']

        add(f'the brake of {n} slips', 'axes', slips, short(n), 'sinks', only=[n])
        add(f'the bench test lets a person under {n} without trying its brake', 'axes', lambda r, b, h: setattr(b, 'holds', lambda w, a: True), UNTRIED, only=[n])  # fmt: skip
    for n in [n for n, a in A.items() if len(a['drives']) > 1][:1]:
        add(f'one motor of the pair {n} goes the wrong way', 'axes', lambda r, b, h, n=n: odd(r, A[n]['drives'][1], -1), short(n), A[n]['drives'][1], only=[n])  # fmt: skip
    for n in [n for n, a in A.items() if a['kind'] == 'servo' and a['drives'][0] in can]:
        add(f'{n} does not turn', 'axes', lambda r, b, h, n=n: setattr(r.can[A[n]['drives'][0]], 'stuck', True), short(n), only=[n])  # fmt: skip
    for n in [n for n, a in A.items() if a['kind'] == 'small'][:1]:
        rod = A[n]['drives'][0]

        def answer(r, f):
            slot, c, _ = r.bus.small[rod]['w']['position']
            old = r.M[slot].ana
            r.M[slot].ana = lambda i: f(old(i)) if i == c - 1 else old(i)

        add(f'the rod of {n} is jammed', 'small', lambda r, b, h: r.B.d[rod].update(stuck=True), short(n), 'moved')
        add(
            f'the answer of {n} has a broken wire',
            'small',
            lambda r, b, h: answer(r, lambda v: 0),
            short(n),
            'impossible',
        )
        add(f'{n} answers for a longer stroke', 'small', lambda r, b, h: answer(r, lambda v: 4000 + 0.6 * (v - 4000)), short(n))  # fmt: skip

    # a person inside: each part in which somebody reaches into the cell
    def lazy(r, b, h):
        n = []

        def reset():
            n.append(1)
            r.w.shut, r.w.ok = True, len(n) == 1

        h.reset = reset

    blind = lambda r, b, h: setattr(b, 'power', lambda: True)  # noqa: E731
    loads = [n for n in kind('current') if sig[n]['at'][1] not in can and n not in q['block']]
    add('nobody presses the blue button after the hatch was shut', 'axes', lazy, 'does not get its power', only=[n1])
    add(f'the bench test moves {n1} on with an open hatch', 'axes', blind, BLIND, only=[n1])
    for n in loads[:1]:
        add('the bench test presses on a gauge with an open hatch', 'force', blind, BLIND, only=[n])
    for n in [*q['block']][:1]:
        add('the bench test presses on the block with an open hatch', 'give', blind, BLIND, only=[n])
    free = lambda n: next((k for k, a in A.items() if sig[n]['at'][1] in a['drives'] and 'edge' in a and not any(F.get(d, {}).get('brake') == 'yes' for d in a['drives'])), None)  # fmt: skip
    for n in [n for n in loads if free(n)][:1]:
        for by in (0.8, -4.0):

            def pushed(r, b, h, n=n, by=by):
                b.has['edge'], h.push = dict(r.cal['edge']), (free(n), by)

            add(f'somebody pushes {free(n)} by {by:g} while the hatch is open', 'force', pushed, short(free(n)), 'pushed it', only=[n])  # fmt: skip

    # inputs and outputs
    hand = [n for n in kind('di') if n not in {*GATES, OPEN, MAINS, *proofs, *q['block']}]
    di1, di2 = [n for n in hand if n not in ('Air pressure',)][:2]
    add(f'{di1} never changes', 'inputs', lambda r, b, h: h.asleep.add(di1), di1, only=[di1])

    def swap(r, a, c):
        a, c = tuple(sig[a]['at'][1:]), tuple(sig[c]['at'][1:])
        r.sig[a], r.sig[c] = r.sig[c], r.sig[a]

    add(f'the wires of {di1} and {di2} are swapped', 'inputs', lambda r, b, h: swap(r, di1, di2), di1, only=[di1, di2])
    for n in [n for n in kind('turns') if n not in proofs][:1]:
        add(f'{n} gives no pulses', 'inputs', lambda r, b, h, n=n: h.asleep.add(n), n, only=[n])
    for n in kind('ai'):
        if f'{n} out' in sig or n.endswith('torque ring'):
            continue

        def off(r, b, h, n=n, by=0.0):
            _, slot, c = sig[n]['at']
            old, zero = r.M[slot].ana, 4000 if sig[n]['range'] == '4-20' else 500 if sig[n]['range'] == 'button' else 0
            r.M[slot].ana = lambda i: zero * (by > 0) + by * (old(i) - zero) if i == c - 1 else old(i)

        add(f'the wire of {n} is broken', 'readings', off, n, only=[n])
        add(
            f'{n} shows two thirds of the truth',
            'readings',
            lambda r, b, h, off=off: off(r, b, h, by=0.66),
            n,
            only=[n],
        )
    enables = {s['enable'] for s in sig.values() if 'enable' in s}
    do = [n for n in kind('do') if n not in enables and n != BEAM and not n.endswith('heater relay')]
    plain = [n for n in do if not sig[n].get('proof')]
    if plain:
        add(f'{plain[0]} does nothing', 'outputs', lambda r, b, h: r.w.dead.add(plain[0]), plain[0], only=plain[:2])
        add(f'the wires of {plain[0]} and {plain[1]} are swapped', 'outputs', lambda r, b, h: swap(r, plain[0], plain[1]), plain[0], only=plain[:2])  # fmt: skip

    def glued(r, b, h):
        put = r.w.put
        r.w.put = lambda n, v: put(n, v or n == plain[1])

    if plain:
        add(f'the relay of {plain[1]} is welded', 'outputs', glued, plain[1], 'go off', only=[plain[1]])
    for n in [n for n in do if sig[n].get('proof')]:
        p = sig[n]['proof'][-1]
        add(
            f'{n} runs, but {p} does not come',
            'outputs',
            lambda r, b, h, p=p: r.w.stuck.update({p: False}),
            n,
            p,
            only=[n],
        )

    # what only the axis cell has
    for ring in [n for n in kind('ai') if n.endswith('torque ring')][:1]:
        behind = f'{ring.split()[0]} turn load'
        own_ = sig[behind]['at'][1]
        see = lambda name, plant, *words, ring=ring: add(name, 'rings', plant, *words, only=[ring])  # noqa: E731
        see(f'the {ring} feels nothing', lambda r, b, h: h.numb.add(ring), ring, 'does not feel')
        see(f'the {ring} is bent', lambda r, b, h: h.light.update({ring: 0.6}), ring, 'does not follow')
        see(f'something still hangs on the {ring}', lambda r, b, h: h.stays.add(ring), ring, 'weight')
        see(f'the drive behind the {ring} says nothing', lambda r, b, h: setattr(r.dr[own_], 'push', lambda: 30.0), behind, 'does not feel')  # fmt: skip
    if 'card' in q:
        see = lambda name, plant, *words: add(name, 'camera', plant, *words)  # noqa: E731
        see('the camera is not plugged in', lambda r, b, h: r.w.dead.add('Camera'), 'no picture')
        see('the pen does not reach the card', lambda r, b, h: setattr(r.w, 'writes', 0), 'does not come to the card')
        see('the camera stands 4 mm beside its place', lambda r, b, h: setattr(r.w.own, 'eye', r.w.own.eye | dict(x=4.0)), 'set the camera right')  # fmt: skip
        see('a dot is missing on the card', lambda r, b, h: setattr(r.w, 'dry', 2), 'dots are found')
    for tray in [n for n, a in A.items() if a.get('loose')][:1]:
        its = A[tray]['drives'][0]
        load_ = next(k for k in kind('current') if sig[k]['at'][1] == its)
        see = lambda name, plant, *words, load_=load_: add(name, 'trays', plant, *words, only=[load_])  # noqa: E731
        see('a pin under the first place makes no contact', lambda r, b, h: r.w.gone.add('plug'), 'place 1 does not switch on')  # fmt: skip
        see('the motor in the first place turns the wrong way', lambda r, b, h: odd(r, its, -1), 'place 1 turns the wrong way')  # fmt: skip
        see('the home switch of the axis does not come through', lambda r, b, h: r.w.gone.add('mark'), 'home switch of the axis in place 1')  # fmt: skip
        see('the drive of the first place says no torque', lambda r, b, h: setattr(r.dr[its], 'push', lambda: 30.0), load_, 'does not feel')  # fmt: skip

    # what turns, and what gives volts
    for n in kind('spindle', 'dial'):
        s = sig[n]
        see = lambda name, plant, what=n, n=n: add(name, 'spindles', plant, what, only=[n])
        if s['kind'] == 'dial' and 'enable' not in s:
            low = 0.66 if 'line' in s else 0.8  # a powder brake may be off by a fifth
            see(f"{n} gives {low:.0%} of what it should", lambda r, b, h, n=n, low=low: h.shown.update({n: low}))
            back = n.removesuffix(' out')
            if back != n:
                see(f'{back} does not follow', lambda r, b, h, n=back: r.w.wire.update({n: 4000}), back)
            continue
        see(f'{n} turns backwards', lambda r, b, h, n=n: h.backward.add(n))
        if s['kind'] == 'dial':
            see(f'{n} does not turn', lambda r, b, h, n=n: r.w.slip.update({n: 0.0}))
        else:
            d = s['at'][1] if s['at'][0] == 'drive' else next(k for k, w in can.items() if w['device'] == n)
            see(f'{n} is jammed', lambda r, b, h, d=d: setattr(r.can.get(d) or r.dr[d], 'stuck' if d in r.can else 'jam', True))  # fmt: skip

    # heaters, forces, springs, board of the probe
    K = list(q['heaters'])
    if K:
        one, two = K
        add(f'{one} is dead', 'heaters', lambda r, b, h: r.w.dead.add(f'{one} relay'), one, 'warm')

        def cross(r, b, h):
            a, c = (tuple(q['heaters'][k]['power']) for k in K)
            r.hot[a], r.hot[c] = r.hot[c], r.hot[a]

        add('the two heaters are swapped', 'heaters', cross, one, 'heats the place')
        add(f'the relay of {one} is welded', 'heaters', lambda r, b, h: r.w.stuck.update({f'{one} relay': True}), one)
        add(f'the thermocouple of {two} is broken', 'heaters', lambda r, b, h: r.w.wire.update({two: 31000}), two)
    for n in kind('current'):
        d = sig[n]['at'][1]
        if d in can or 'turn load' in n or n.startswith('Tray motor'):
            continue
        axis = short(next(k for k, a in A.items() if d in a['drives']))
        add(f'the drive of {axis} says nothing about its force', 'force', lambda r, b, h, d=d: setattr(r.dr[d], 'push', lambda: 30.0), axis, 'does not show', only=[n])  # fmt: skip
        add(f'the drive of {axis} shows its force only up to a tenth', 'force', lambda r, b, h, d=d: setattr(r.dr[d], 'push', lambda: 30.0 + min(0.8 * r.press[d], 100.0)), axis, 'does not follow', only=[n])  # fmt: skip
    for n, (w, _) in q['block'].items():
        k = n.split()[0]
        add(f'half of the springs under {k} are broken', 'give', lambda r, b, h, k=k: r.w.soft.update({k: 0.5}), n, 'springs', only=[n])  # fmt: skip
        add(f'{n} never comes', 'give', lambda r, b, h, n=n: r.w.stuck.update({n: False}), n, 'does not come', only=[n])
        add(f'{n} is stuck', 'give', lambda r, b, h, n=n: r.w.stuck.update({n: True}), n, 'nothing presses', only=[n])
        add(f'the mark of {w} is 1.5 mm beside its place', 'give', lambda r, b, h, w=w: h.off.update({w: 1.5}), short(w), 'home mark', only=[n])  # fmt: skip
    for n in kind('scale'):
        c = sig[n]['at'][2] - 1

        def turned(r, b, h, n=n, c=c, by=-1.0):
            m = r.M[sig[n]['at'][1]]
            old = m.ana
            m.ana = lambda i: by * old(i) if i == c else old(i)

        add(f'the {n} counts the wrong way', 'scales', turned, n, 'wrong way', only=[n])
        add(f'the {n} loses a tenth of its lines', 'scales', lambda r, b, h, f=turned: f(r, b, h, by=0.9), n, 'the scale shows', only=[n])  # fmt: skip
    for n in [n for n in kind('ib') if 'axis' in sig[n]]:
        add('the magnet of the wrist is gone', 'scales', lambda r, b, h, n=n: setattr(r.M[sig[n]['at'][1]], 'sound', 3), n, 'no value', only=[n])  # fmt: skip
        add('the magnet of the wrist turns on its shaft', 'scales', lambda r, b, h, n=n: r.w.stuck.update({n: 100.0}), n, 'does not follow', only=[n])  # fmt: skip
    for n in kind('ib')[:1]:
        own = sig[n]['at'][1]
        add(
            'the board of the probe repeats an old reading',
            'board',
            lambda r, b, h: setattr(r.M[own], 'frozen', True),
            n,
        )
        add('the probe does not feel', 'board', lambda r, b, h: h.asleep.add(n), n, 'does not feel')

        def sticks(r, b, h):
            old = h.make
            h.make = lambda k, v: old(k, v or 0.1)

        add('the probe sticks', 'board', sticks, n, 'zero')
    return out


def right(cell, has):
    """What a sound cell has written down has to be what the simulation has inside."""
    import simcell, simwire

    r, b, _ = table(cell, SOUND)
    bad = []
    near = lambda what, a, z, by: a is not None and abs(a - z) <= by or bad.append(f'{what}: found {a}, it is {z:g}')
    for d, e in r.cal['edge'].items():
        near(f'home switch {d}', has['edge'].get(d), e, 0.12)
    for d in r.act:
        near(f'zero of {d}', has['small'].get(d, {}).get('zero'), r.cal['small'][d]['zero'], 0.1)
    for d in r.press:
        near(f'force of {d}', has['load'].get(d, {}).get('full'), 800.0, 40.0)
    for d in r.can:
        if tuple(has['can'].get(d, ())) != simwire.VERSION[d]:
            bad.append(f"version of {d}: {has['can'].get(d)}")
    for n, L in has.get('angle', {}).items():
        for c, v in L:
            near(f'{n} at {c:g}', v, simcell.wrist(c), 0.2)
    for n in has['zero']:
        near(f'zero of {n}', has['zero'][n], simcell.ZERO[n], 5.0)
    for n, c in r.cal['ring'].items():
        near(f'one Nm of the {n}', has.get('ring', {}).get(n, {}).get('one'), c['one'], 0.03 * c['one'])
    if r.cal['camera']:
        import holes

        for up in (0.0, 23.0):
            a, z = (holes.place(c, 15.0, 10.0, up)[0] for c in (has['camera'], r.w.own.eye))
            near(f'camera at {up:g}, pixels', float(abs(a - z).max()), 0.0, 1.5)
    for n in b.q['block']:
        k = simcell.SPRING[n.split()[0]]
        near(f'give of {n}', has['give'].get(n), (k['load'] + k['rate'] * k['switch']) / k['bends'], 0.08)
    return bad + [f'still said to be missing: {t}' for t in cellbus.lacks(cell, has, r.maps, [])]


def one(job):
    """One run: (cell, what, wrong, s of the cell). A sound cell has no fault, a planted one is named."""
    cell, i, parts, half = job
    still = i is not None and not {*parts} & {'modules', 'axes', 'spindles', 'force', 'give', 'odrives'}
    r, b, h = table(cell, SOUND + (0 if i is None else i), 0.01 if still else ethercat.CYCLE)
    before = PARTS[: PARTS.index(parts[0])]
    b.boot, b.warm, t0 = 12.0, 20.0, time.monotonic()  # the simulated cell is small and quick
    b.has['parts'] = {p: dict(ok=True) for p in FIRST if p in before}
    if i is None:
        all_, want = dict(b.A), parts
        if half is not None:
            b.A = {n: a for k, (n, a) in enumerate(all_.items()) if k % 2 == half}
        b.run(parts)
        never = [f'{p} was never done' for p in want if not b.has['parts'].get(p, {}).get('ok')]
        bad = list(b.bad) + h.blind[:1] + never
        return (
            cell,
            'sound',
            bad,
            b.t,
            (len(h.asked), time.monotonic() - t0),
            b.has | dict(parts={p: v for p, v in b.has['parts'].items() if p in want}),
        )
    name, part, only, plant, words = planted(cell)[i]
    if part == 'axes' and only:
        b.A = {n: b.A[n] for n in only}
    elif only:
        b.only = only
    if part == 'camera':  # an earlier part has found what this drive shows
        b.has['load'] = {d: dict(zero=30.0, full=800.0) for d in r.press}
    plant(r, b, h)
    b.run((part,))
    said = ' | '.join(b.bad + h.blind[:1])
    ok = (
        said
        and (BLIND in words or UNTRIED in words) == bool(h.blind)
        and all(w in said for w in words)
        and not b.has.get('passed')
    )
    return (
        cell,
        name,
        [] if ok else [f"{name}: {said or 'nobody noticed it'}"],
        b.t,
        (len(h.asked), time.monotonic() - t0),
        None,
    )


def test(names):
    bad, n, t0 = [], 0, time.monotonic()
    J = []
    for c in names:
        J += [(c, None, FIRST, 0), (c, None, FIRST, 1), (c, None, PARTS[4:], None)] if c == 'Motors' else [(c, None, PARTS, None)]  # fmt: skip
        J += [(c, i, (f[1],), None) for i, f in enumerate(planted(c))]
    J.sort(key=lambda j: (j[1] is not None, j[0] != 'Motors'))  # the long ones first
    count, found = dict.fromkeys(names, 0), {}
    with multiprocessing.get_context('spawn').Pool(3) as pool:
        for c, name, wrong, sec, asked, has in pool.imap_unordered(one, J):
            bad += [f'{c}: {w}' for w in wrong]
            count[c] += name != 'sound'
            n += name != 'sound'
            for k, v in (has or {}).items():  # the motor cell was looked at in three pieces
                old = found.setdefault(c, {}).get(k)
                found[c][k] = old | v if isinstance(old, dict) else v
            if '-v' in sys.argv:
                print(f'{time.monotonic() - t0:5.0f} s  {c} {name}: {asked[0]} questions, {sec:.0f} s of the cell in {asked[1]:.0f} s', *wrong, flush=True)  # fmt: skip
    for c, has in found.items():
        if all(has['parts'].get(p, {}).get('ok') for p in PARTS):
            has['passed'] = STAMP()
        bad += [f'{c}, sound: {w}' for w in right(c, has)]
    print('planted: ' + ', '.join(f'{c} {k}' for c, k in count.items()))
    print(f'cellbench.py: {n} planted faults, wrong {len(bad)}, {time.monotonic() - t0:.0f} s', *bad, sep='\n  ')
    return 1 if bad else 0


def main():
    a = sys.argv[1:]
    if '--test' in a:
        return test([c for c in cells.CELLS if c in a] or cells.CELLS)
    if a in (['Gauge', 'first'], ['Gauge', 'masters']):
        f, has = H / 'bench_Gauge.json', cellbus.bench('Gauge')
        q = cells.load('Gauge')['stand']
        bad = (first if a[1] == 'first' else masters)(has, asking, q)
        if not bad:
            f.write_text(json.dumps(has, indent=1, ensure_ascii=False), encoding='utf-8')
        if a[1] == 'masters':
            print(*(bad or ['written down. Start the program anew, then do the jobs master rings and ground bar']), sep='\n')  # fmt: skip
            return 1 if bad else 0
        print(*(bad or [f"ball {has['place']['ball']}, cutter {has['place']['cone']} mm beside their drawn places. Cut a second piece and measure it again: all chamfers have to be 0.2 to 0.4 mm"]), sep='\n')  # fmt: skip
        return 1 if bad else 0
    if not a or a[0] not in cells.CELLS or any(p not in PARTS for p in a[1:]):
        print(__doc__, 'Cells: ' + ', '.join(cells.CELLS), 'Parts: ' + ', '.join(PARTS), sep='\n')
        return 1
    return real(a[0], a[1:] or PARTS)


if __name__ == '__main__':
    sys.exit(main())
