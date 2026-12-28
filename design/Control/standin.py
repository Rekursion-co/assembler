"""Stand-ins for the packages pysoem and serial, so that the part of the program that talks to real hardware can run without any.
The master behaves like the public pysoem. The step drive keeps to its maker's manual (Xin Lichuan OL57E-4A/CL57E-4A): it knows only the objects listed there, takes two groups of at most 12 entries,
and starts with the values from the factory. A wrong or missing order therefore shows as it would on the real drive: wrong distance, no home switch, a brake that stays shut.
"""

import struct, sys, threading, time, types

import simring

STEP = {
    0x2000,
    0x2001,
    0x2100,
    0x2101,
    0x2200,
    *range(0x2300, 0x230E),
    *range(0x2400, 0x2406),
    *range(0x2510, 0x2514),
    0x2520,
    0x2521,
    0x2530,
    0x2600,
}
CIA = {
    0x603F,
    0x6040,
    0x6041,
    0x605A,
    0x6060,
    0x6061,
    0x6064,
    0x606C,
    0x607A,
    0x6081,
    0x6083,
    0x6084,
    0x60FD,
    0x60FE,
    0x60FF,
    0x6502,
}
SERVO = CIA | {0x6065, 0x6072, 0x60C2}
FACTORY = {0x2302: 10000, 0x2303: 5600, 0x2403: 0, 0x2510: 7, 0x2511: 8, 0x2512: 1, 0x2513: 2}
INIT, PREOP, SAFEOP, OP, ERROR = 1, 2, 4, 8, 16
WATCHDOG = 0.1  # s without data, then a drive leaves operation


class SdoError(Exception):
    pass


class WkcError(Exception):
    pass


class Slave:
    rude = False  # set up anew while motors were under power: the real package holds up the program for that time
    quiet = staticmethod(lambda: True)

    def __init__(s, names, place, make=None):
        s.names, s.place = names, place  # place: the number written into its memory
        s.man, s.id = (
            (0, 0x44340001) if make == 'D4' else (0x4C49, 0x0057)
        )  # our own drive gives the first pair. The second one is made up
        s.state = INIT
        s.config_func = None
        s.output = b''
        s.input = b''
        s.gone = False
        s.par = {}
        s.t = None
        s.is_lost = False

    def sdo_write(s, i, sub, data):
        v = int.from_bytes(data, 'little', signed=True)
        if i in (0x1C12, 0x1C13):
            if sub > 2:
                raise SdoError(f'{i:04X}h holds two groups at most')
        elif i in (0x1600, 0x1601, 0x1A00, 0x1A01):
            if sub > 12:
                raise SdoError(f'{i:04X}h holds 12 entries at most')
        else:
            n = (i - (0x2000 if i < 0x6000 else 0x6000)) // 0x800
            if n >= len(s.names) or i - 0x800 * n not in (STEP | CIA if len(s.names) > 1 else SERVO):
                raise SdoError(f'object {i:04X}h does not exist')
        s.par[i, sub] = v

    def eeprom_read(s, word):
        return struct.pack('<HH', s.place, 0) if word == 4 else bytes(4)

    def dc_sync(s, *a):
        pass

    def write_state(s):
        if s.state == SAFEOP + ERROR:  # the error is acknowledged
            s.state = SAFEOP
        s.t = time.monotonic()

    def reconfig(s, t=500):
        s.rude = s.rude or not s.quiet()
        if not s.gone:
            s.config_func and s.config_func(s.place)
            s.state = SAFEOP
        return s.state

    def recover(s, t=500):
        s.rude = s.rude or not s.quiet()
        if not s.gone:
            s.state = PREOP
        return not s.gone

    def groups(s, sm):
        """The entries of the process data in one direction: object and bytes."""
        return [
            (s.par[g, k] >> 16 & 0xFFFF, (s.par[g, k] & 0xFF) // 8)
            for j in range(1, s.par.get((sm, 0), 0) + 1)
            for g in [s.par[sm, j]]
            for k in range(1, s.par[g, 0] + 1)
        ]


class Wired(Slave):
    """A drive on a cable that can break. state: what the master believes. real: what the drive does."""

    master, real, known = None, INIT, True  # known: it still has the address of the master. That goes with its supply

    def heard(s):
        return s.known and s in s.master.reached()

    def write_state(s):
        if s.heard():
            s.real = s.state = SAFEOP if s.state == SAFEOP + ERROR else s.state
            s.t = time.monotonic()

    def reconfig(s, t=500):
        s.rude = s.rude or not s.quiet()
        if s.heard():
            s.config_func(s.place)
            s.real = s.state = SAFEOP
        return s.state

    def recover(s, t=500):
        s.rude = s.rude or not s.quiet()
        if s not in s.master.reached():
            return False
        s.known, s.real, s.state = True, PREOP, PREOP
        return True

    def _fprd(s, a, n, t=2000):
        s.master.spent(s.master.wire.exchange([60], t / 1e6)[1])
        if not s.heard():
            raise WkcError
        i = s.master.all.index(s)
        a_, b_ = s.master.wire.ports(i)
        return {
            0x0110: ((0x0200 if a_ else 0x0100) | (0x0800 if b_ else 0x0400)).to_bytes(n, 'little'),
            0x0310: bytes(s.master.wire.lost[i]),
        }[a]

    def _fpwr(s, a, data, t=2000):
        if not s.heard():
            raise WkcError


def install(world, line, boot=lambda: 0.0, swapped=(), number=None, make=None, wire=None, spent=lambda sec: None):
    """world: simhw.World. line: names of the motors of every drive in the order of the cable. boot: s that the drives need after power. swapped: two places exchanged.
    number and make: name of a drive -> what stands in its memory, and what it is. wire: simring.Wire, the cable with its breaks. spent(s) is told how long each exchange takes.
    """
    p = types.ModuleType('pysoem')
    p.NONE_STATE, p.INIT_STATE, p.PREOP_STATE, p.SAFEOP_STATE, p.OP_STATE, p.STATE_ERROR, p.STATE_ACK = (
        0,
        INIT,
        PREOP,
        SAFEOP,
        OP,
        ERROR,
        ERROR,
    )
    p.SdoError, p.WkcError = SdoError, WkcError
    since = [time.monotonic() - 99, True]

    class Master:
        last = None
        told = staticmethod(lambda names, gap: None)  # a drive let go by its own watchdog

        def __init__(s):
            no = lambda i, u: (number or {}).get(next(filter(None, u)).partition('.')[0], 0 if number else i + 1)
            s.slaves = [(Wired if wire else Slave)(u, no(i, u), (make or {}).get(next(filter(None, u)).partition('.')[0])) for i, u in enumerate(line)]  # fmt: skip
            for a, b in [swapped] if swapped else ():
                s.slaves[a - 1], s.slaves[b - 1] = s.slaves[b - 1], s.slaves[a - 1]
            s.state = INIT
            s.starts = 0
            Master.last = p.last = s

        def open(s, card):
            pass

        def up(s):
            if world.power != since[1]:
                since[:] = [time.monotonic(), world.power]
            return world.power and time.monotonic() - since[0] >= boot()

        def write_state(s):
            for x in s.slaves:
                if s.state == INIT:
                    x.state, x.par = INIT, {}
                elif s.state == OP and x.state == SAFEOP and not x.gone:
                    x.state, x.t = OP, time.monotonic()

        def read_state(s):
            for x in s.slaves:
                if x.gone or not s.up():
                    x.state = 0
            return min(x.state for x in s.slaves)

        def config_init(s):
            s.starts += 1
            return sum(not x.gone for x in s.slaves) if s.up() else 0

        def config_map(s):
            for i, x in enumerate(s.slaves):
                x.config_func and x.config_func(i + 1)
                x.state = SAFEOP

        def config_dc(s):
            pass

        def state_check(s, want, t):
            return want if all(x.state == want for x in s.slaves) else 0

        def send_processdata(s):
            now = time.monotonic()
            for x in s.slaves:
                if (x.gone or x.state == OP) and x.t is not None and now - x.t > WATCHDOG:
                    if x.state == OP:
                        s.told(x.names, now - x.t)
                    if not x.gone:
                        x.state = SAFEOP + ERROR
                    for n in x.names:  # without data the drive lets go by itself and shuts its brake
                        if n in world.dr:
                            world.dr[n].st, world.dr[n].brake = 0x40, True
                if not x.gone:
                    x.t = now

        def receive_processdata(s, t):
            if not s.up():
                return -1
            w = 0
            for x in s.slaves:
                if x.gone:
                    continue  # its old bytes stay where they are, as in the real master
                if x.state != OP:
                    w += x.state in (SAFEOP, SAFEOP + ERROR)
                    continue
                w += 3
                x.input = drive(x)
            return w

    class Cabled(Master):
        """The same with a cable that can break, and with a second way back to the computer."""

        def __init__(s):
            super().__init__()
            s.all, s.wire, s.spent, s.sum = list(s.slaves), wire, spent, 0
            for x in s.all:
                x.master = s

        def open(s, card, back=None):
            assert wire.back == bool(back), 'the program and the cable do not agree about the second way'

        def reached(s):
            """The drives that get the data and whose answer comes back, in the order in which the data go through them."""
            return [s.all[i] for i in wire.exchange([60], 1.0)[0]] if s.up() else []

        def let_go(s, x):
            for n in x.names:
                if n in world.dr:
                    world.dr[n].st, world.dr[n].brake = 0x40, True

        def _settle(s):
            """What the cable has done to the drives since the last time."""
            now, there = time.monotonic(), s.reached()
            near = set(map(id, there))
            for i, x in enumerate(s.all):
                if i in wire.dead or not s.up():
                    if x.known:
                        s.let_go(x)
                    x.known, x.real, x.par, x.t = False, INIT, {}, None
                elif x.real == OP and now - x.t > WATCHDOG:
                    s.told(x.names, now - x.t)
                    x.real = SAFEOP + ERROR
                    s.let_go(x)
                if id(x) in near and x.known:
                    x.t = now
            return there

        def write_state(s):
            for x in s._settle():
                if s.state == INIT:
                    x.real = x.state = INIT
                    x.known, x.par = True, {}
                elif s.state == OP and x.real == SAFEOP:
                    x.real, x.t = OP, time.monotonic()

        def read_state(s):
            there = s._settle()
            spent(2 * wire.exchange([60], 0.002)[1])
            for x in s.slaves:
                x.state = x.real if x in there and x.known else 0
            return min(x.state for x in s.slaves)

        def config_init(s):
            s.starts += 1
            s.slaves = s._settle()
            return len(s.slaves)

        def config_map(s):
            super().config_map()
            for x in s.slaves:
                x.real = SAFEOP

        def state_check(s, want, t):
            s.read_state()
            return super().state_check(want, t)

        def send_processdata(s):
            s.there = s._settle()

        def receive_processdata(s, t):
            size = simring.frames(len(s.slaves))
            done, sec = wire.exchange(size, t / 1e6)
            spent(sec)
            if not done or not s.up():
                return -1
            w = 0
            for x in s.there:
                if x.known and x.real == OP:
                    x.input = drive(x)
                    w += 3
                else:
                    w += x.known and x.real in (SAFEOP, SAFEOP + ERROR)
            return w

    def drive(x):
        if not any(n in world.dr for n in x.names):  # nobody simulates its motors: it answers and stands still
            b = [0x800 * k for k in range(len(x.names))]
            still = {0x6041 + k: 0x40 for k in b}
            return (
                b''.join(still.get(i, 0).to_bytes(n, 'little') for i, n in x.groups(0x1C13))
                if x.input == b''
                else x.input
            )
        o, at = {}, 0
        for i, n in x.groups(0x1C12):
            o[i] = int.from_bytes(x.output[at : at + n].ljust(n, b'\0'), 'little', signed=True)
            at += n
        a = {}
        for k, name in enumerate(x.names):
            b = 0x800 * k
            q = world.dr.get(name)
            if q is None:
                a.update({0x6041 + b: 0x40, 0x6064 + b: 0, 0x603F + b: 0, 0x60FD + b: 0})
                continue
            step = len(x.names) > 1
            g = lambda i: x.par.get((i + b, 0), FACTORY.get(i, 0))
            assert x.par.get((0x6060 + b, 0)) == 8, 'not told to follow positions'
            f = 4000 / g(0x2302) if step else 1.0
            c = o[0x6040 + b] & 0xFFFF
            if step and x.brakes.get(name) and not g(0x2403):
                c &= ~8  # the brake holds the axis: it does not turn
            z = struct.pack('<Hi', c, round(o[0x607A + b] * f))
            st, raw, err, di = struct.unpack('<HiHI', q.round(z))
            on = bool(di)
            bit = {1: 4, 2: 2, 3: 1}.get(g(0x2510) if step else 1, 0)
            a.update({0x6041 + b: st, 0x6064 + b: round(raw / f), 0x603F + b: err, 0x60FD + b: bit if on else 0})
        out = b''
        for i, n in x.groups(0x1C13):
            v = a[i]
            out += v.to_bytes(n, 'little', signed=v < 0)
        return out

    import csv, pathlib

    f = pathlib.Path(__file__).resolve().parents[1] / 'Electrical/drives.csv'
    Slave.brakes = {r['drive']: r['brake'] == 'yes' for r in csv.DictReader(open(f, encoding='utf-8-sig'))}
    p.Master = Cabled if wire else Master
    p.last = None
    Slave.rude = False
    Slave.quiet = staticmethod(lambda: not any(d.st == 0x27 for d in world.dr.values()))
    sys.modules['pysoem'] = p
    ser = types.ModuleType('serial')

    class Serial:
        """port: 'line5'. gone: names of adapters that are pulled out."""

        gone = set()
        opened = 0

        def __init__(s, port, baud, timeout=None):
            if port in s.gone:
                raise OSError('no such device')
            Serial.opened += 1
            s.name, s.p, s.wait = port, world.port[int(port[4:])], timeout or 0.02

        def _ok(s):
            if s.name in s.gone:
                raise OSError('device was taken away')

        def write(s, b):
            s._ok()
            s.p.write(b)

        def read(s, n):
            s._ok()
            r = s.p.read(n)
            time.sleep(0.001 if len(r) == n else s.wait)
            return r

        def reset_input_buffer(s):
            s._ok()
            s.p.flush()

        def close(s):
            pass

    ser.Serial = Serial
    sys.modules['serial'] = ser
    return p, Serial


def turn(world):
    """Lets the simulated world run in real time. Clear the list to end it."""
    go = [True]

    def f():
        t = time.monotonic()
        while go:
            n = time.monotonic()
            world.step(min(n - t, 0.05))
            t = n
            time.sleep(0.004)

    threading.Thread(target=f, daemon=True).start()
    return go
