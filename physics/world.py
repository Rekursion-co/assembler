"""Lets the real control program drive the simulated factory. The factory itself is written in Rust, see verify/src/physics.

The control program talks to a bus. This bus passes every order on and reads the answers from the memory of the simulation.
"""

import ctypes as C
import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'design/Control'))
import sim  # noqa: E402  inputs without physics, as in the tests of the program

STARTS = dict(win32='', darwin='lib').get(sys.platform, 'lib')
ENDS = dict(win32='.dll', darwin='.dylib').get(sys.platform, '.so')
TORQUE, BRAKE, MOVE, HALT, CLEAR, CORRECT = range(6)  # verify/src/physics/ffi.rs, world_order
ON, STANDS, SHUT, FAULT = 1, 2, 4, 8  # world_flags


def library():
    f = pathlib.Path(os.environ.get('FACTORY_LIB') or ROOT / f'target/release/{STARTS}factory{ENDS}')
    if not f.exists():
        raise SystemExit(f'{f} is missing. Run: cargo build --release')
    L = C.CDLL(str(f))
    pointer, text, number, size = C.c_void_p, C.c_char_p, C.c_double, C.c_size_t
    for name, gives, *takes in (
        ('new', pointer, text, text),
        ('free', None, pointer),
        ('ask', text, pointer, text),
        ('places', C.POINTER(number), pointer, C.c_int),
        ('flags', C.POINTER(C.c_ubyte), pointer),
        ('order', None, pointer, size, C.c_int, number, number),
        ('fault', text, pointer, size),
        ('out', None, pointer, size, C.c_int),
        ('level', number, pointer, size),
        ('temp', number, pointer, text, text, C.c_uint),
        ('work', None, pointer, size, C.c_int),
        ('mains', None, pointer, C.c_int),
        ('spoil', C.c_int, pointer, text),
        ('step', C.c_int, pointer, number, C.c_int),
    ):
        f = getattr(L, 'world_' + name)
        f.restype, f.argtypes = gives, takes
    return L


class Bus(sim.SimBus):
    def __init__(s, cfg, **options):
        """options: case, change, joints. See world_new."""
        super().__init__(cfg)
        s.d = {}  # the drives without mass of the plain stand-in
        s.lib = library()
        options['machines'] = list(cfg['machines'])
        s.world = s.lib.world_new(str(ROOT).encode(), json.dumps(options).encode())
        if not s.world:
            raise SystemExit('the simulated factory did not start, see the message above')
        names = s.ask('names')
        s.i = {d: k for k, d in enumerate(names['drives'])}
        s.o = {tuple(a): k for k, a in enumerate(names['outputs'])}
        s.vacuum = {tuple(a): k for k, a in enumerate(names['levels'])}
        s.machines = names['machines']
        s.at, s.wanted = (s.lib.world_places(s.world, k) for k in (0, 1))
        s.flags = s.lib.world_flags(s.world)
        s.busy, s.turns, s.opens = {}, {}, {}
        s.events = []  # (s, fault to plant, or "mains off" and "mains on")
        s.has_job = lambda m: True

    def ask(s, what):
        return json.loads(s.lib.world_ask(s.world, what.encode()))

    def close(s):
        s.lib.world_free(s.world)
        s.world = None

    def order(s, d, what, a=0.0, b=0.0):
        s.lib.world_order(s.world, s.i[d], what, a, b)

    # --- orders ---
    def torque(s, d, on):
        if s.turns.get(d) != on:  # the program repeats this order a hundred times a second
            s.turns[d] = on
            s.opens.pop(d, None)
            s.order(d, TORQUE, on)

    def brake(s, d, open_):
        if s.opens.get(d) != open_:
            s.opens[d] = open_
            s.order(d, BRAKE, open_)

    def move(s, d, z, sec, dist):
        s.order(d, MOVE, z, sec)

    def halt(s, d):
        s.order(d, HALT)

    def clear(s, d):
        s.order(d, CLEAR)

    def correct(s, d, by):
        s.order(d, CORRECT, by)

    def write(s, a, v):
        super().write(a, v)
        if (m := (a[0], str(a[1]), int(a[2]))) in s.o:
            s.lib.world_out(s.world, s.o[m], v == 'on')

    # --- answers ---
    def enabled(s, d):
        return bool(s.flags[s.i[d]] & ON)

    def standstill(s, d):
        return bool(s.flags[s.i[d]] & STANDS)

    def brake_set(s, d):
        return bool(s.flags[s.i[d]] & SHUT)

    def position(s, d):
        return s.at[s.i[d]]

    def demand(s, d):
        return s.wanted[s.i[d]]

    def error(s, d):
        k = s.i[d]
        if s.flags[k] & FAULT:
            return s.lib.world_fault(s.world, k).decode()
        return super().error(d) if s.err or s.lost else ''

    def read(s, a):
        if a in s.act:
            return s.act[a]
        v = s.sens.get(a)
        return bool(v) and abs(s.position(v[0])) > abs(v[1])

    def level(s, a):
        k = s.vacuum.get((a[0], str(a[1]), int(a[2])))
        return super().level(a) if k is None or a in s.shows else s.lib.world_level(s.world, k)

    def temp(s, a):
        return s.lib.world_temp(s.world, a[0].encode(), str(a[1]).encode(), int(a[2]))

    # --- time ---
    def step(s, dt):
        while s.events and s.now >= s.events[0][0]:
            what = s.events.pop(0)[1]
            if what.startswith('mains'):
                s.lib.world_mains(s.world, what.endswith('on'))
            elif not s.lib.world_spoil(s.world, what.encode()):
                raise SystemExit(f'cannot plant the fault "{what}"')
        for k, m in enumerate(s.machines):
            job = bool(s.has_job(m))
            if s.busy.get(m) != job:
                s.busy[m] = job
                s.lib.world_work(s.world, k, job)
        if not s.lib.world_step(s.world, dt, s.safe):
            raise SystemExit('the simulated factory broke down, see the message above')
        s.now += dt
