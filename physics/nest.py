"""One sensor in the nest of the module N22, with the real programs of the card C1 and of the sensor. They are written in Rust, see verify/src/physics/nest.rs.

A Nest is a port for modbus.Line of the control program: bytes go in, bytes come out. The bus tells it where sled and press stand.
"""

import ctypes as C
import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
ENDS = dict(win32='factory.dll', darwin='libfactory.dylib').get(sys.platform, 'libfactory.so')
SLED, PRESS = ('N22/Y1', 'N22/Z2')


def library():
    f = pathlib.Path(os.environ.get('FACTORY_LIB') or ROOT / 'target/release' / ENDS)
    if not f.exists():
        raise SystemExit(f'{f} is missing. Run: cargo build --release')
    L = C.CDLL(str(f))
    for name, gives, *takes in (
        ('new', C.c_void_p, C.c_char_p, C.c_char_p),
        ('free', None, C.c_void_p),
        ('step', C.c_int, C.c_void_p, C.c_uint32, C.c_double, C.c_double),
        ('lid', None, C.c_void_p, C.c_int, C.c_int),
        ('frame', C.c_size_t, C.c_void_p, C.c_char_p, C.c_size_t, C.c_char_p),
        ('report', C.c_size_t, C.c_void_p, C.c_char_p, C.c_size_t),
    ):
        f = getattr(L, 'nest_' + name)
        f.restype, f.argtypes = gives, takes
    return L


class Nest:
    """sensor: name in recipes.csv. fault: one of those in nest.rs, or nothing."""

    def __init__(s, sensor, seed=1, fault=''):
        s.lib, s.back, s.ms = library(), b'', 0
        s.nest = s.lib.nest_new(
            str(ROOT).encode(), json.dumps(dict(sensor=sensor, seed=seed, fault=fault or '')).encode()
        )
        if not s.nest:
            raise SystemExit(f'no sensor {sensor} in the simulated nest, see the message above')

    def follow(s, bus, machine):
        """From now on the nest goes on whenever the bus does."""
        axes = bus.cfg['machines'][machine]['axes']
        drive = {a: (axes[a]['drives'][0], axes[a]['per_mm']) for a in (SLED, PRESS)}
        step = bus.step
        s.axis = lambda a: bus.position(drive[a][0]) / drive[a][1]

        def both(dt):
            step(dt)
            ms = round(bus.now * 1000) - s.ms
            if ms > 0:
                s.ms += ms
                if not s.lib.nest_step(s.nest, ms, s.axis(SLED), s.axis(PRESS)):
                    raise RuntimeError('the simulated nest broke, see the message above')

        bus.step = both

    def lid(s, first, second):
        """Both relays of the lid of the bench: 1 closed, 0 open."""
        s.lib.nest_lid(s.nest, first, second)

    # --- port of modbus.Line ---
    def flush(s):
        s.back = b''

    def write(s, q):
        out = C.create_string_buffer(256)
        n = s.lib.nest_frame(s.nest, q, len(q), out)
        s.back += out.raw[:n]

    def read(s, n):
        r, s.back = s.back[:n], s.back[n:]
        return r

    def report(s):
        """What the sensor shows for known things after its calibration."""
        out = C.create_string_buffer(65536)
        n = s.lib.nest_report(s.nest, out, 65536)
        if not n:
            raise RuntimeError('the simulated nest broke, see the message above')
        return json.loads(out.raw[:n])

    def close(s):
        if s.nest:
            s.lib.nest_free(s.nest)
            s.nest = None
