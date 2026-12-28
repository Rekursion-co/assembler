"""Modbus RTU for the terminal modules. Frames and register numbers are those of the maker's pages (Waveshare wiki, read 23 Dec 2026):
IO 8CH and Relay (D): inputs function 2 from 0, outputs functions 1, 5 and 15 from 0, "on for n x 0.1 s" function 5 at 0x0200 + channel. Analog output: uA, functions 6 and 16 from 0.
Analog input: function 4 from 0, range of each channel at 0x1000 (0 = 0 to 5 V in mV, 3 = 4 to 20 mA in uA). All: address 0x4000, speed 0x2000, version 0x8000.
The modules have no time-out of their own: an output would stay on when this computer stops. Heaters, pumps and winches are therefore only ever switched on for 3 s at a time and renewed every second.
A module comes with address 1 and 9600 baud. python modbus.py --number PORT RAIL SLOT gives it the address of address.csv and 115200 baud; only this one module may be on the line.
The modules of a cell: python modbus.py --number PORT Motors M7, with the address and the speed of its line from electrical/channels.csv.
Never yet tried on a real module. Relay 16CH is taken to have the same numbers with 16 channels.
"""

import struct, sys

BAUD, FAST, NEW = 5, 115200, 9600  # code for 115200 without parity, and the speed a module comes with
SPEEDS = {38400: 3, FAST: BAUD}  # a line with a slow module on it runs at 38400
KINDS = ('DIO8', 'RL8', 'RL16', 'AO8', 'AI8')  # those whose register numbers are known


class Lost(Exception):
    pass


class Refused(Exception):
    pass


def _byte(c):
    for _ in range(8):
        c = c >> 1 ^ 0xA001 if c & 1 else c >> 1
    return c


CRC = [_byte(i) for i in range(256)]


def crc(b):
    c = 0xFFFF
    for x in b:
        c = c >> 8 ^ CRC[(c ^ x) & 255]
    return struct.pack('<H', c)


class Line:
    """One RS485 line. port needs write(bytes), read(n) that gives fewer bytes when the time is up, and flush()."""

    def __init__(s, port, tries=3):
        s.port, s.tries, s.asked, s.bad = port, tries, 0, 0

    def ask(s, addr, fc, body, n):
        q = bytes([addr, fc]) + body
        q += crc(q)
        for _ in range(s.tries):
            s.asked += 1
            s.port.flush()
            s.port.write(q)
            r = s.port.read(5)
            if len(r) == 5 and r[0] == addr and r[1] == fc | 0x80 and crc(r[:3]) == r[3:]:
                raise Refused(f'module {addr} refuses function {fc}, code {r[2]}')
            if len(r) == 5:
                r += s.port.read(n - 1)
            if len(r) == n + 4 and r[0] == addr and r[1] == fc and crc(r[:-2]) == r[-2:]:
                return r[2:-2]
            s.bad += 1
        raise Lost(f'module {addr} does not answer')

    def bits(s, addr, fc, a, n):
        k = (n + 7) // 8
        r = s.ask(addr, fc, struct.pack('>HH', a, n), 1 + k)
        return [bool(r[1 + i // 8] >> i % 8 & 1) for i in range(n)]

    def words(s, addr, fc, a, n):
        return list(struct.unpack(f'>{n}H', s.ask(addr, fc, struct.pack('>HH', a, n), 1 + 2 * n)[1:]))

    def _echo(s, addr, fc, body):
        if s.ask(addr, fc, body, 4) != body[:4]:
            raise Lost(f'module {addr} repeats an order wrongly')

    def coil(s, addr, a, v):
        s._echo(addr, 5, struct.pack('>HH', a, v))

    def coils(s, addr, V):
        s._echo(
            addr,
            15,
            struct.pack('>HHB', 0, len(V), (len(V) + 7) // 8)
            + sum(v << i for i, v in enumerate(V)).to_bytes((len(V) + 7) // 8, 'little'),
        )

    def reg(s, addr, a, v):
        s._echo(addr, 6, struct.pack('>HH', a, v))

    def regs(s, addr, a, V):
        s._echo(addr, 16, struct.pack(f'>HHB{len(V)}H', a, len(V), 2 * len(V), *V))


HOLD, RENEW = 30, 1.0  # 3 s in steps of 0.1 s


class Module:
    """Keeps the picture of one module: what it last showed and what it should do."""

    def __init__(s, line, addr, kind, name):
        s.line, s.addr, s.kind, s.name = line, addr, kind, name
        s.seen = -1.0
        s.lost = ''
        s.di = [False] * 8
        s.an = [0] * 8
        s.out = [False] * (16 if kind == 'RL16' else 8)
        s.set = None
        s.mA = [0.0] * 8
        s.short = set()
        s.fast = set()  # like short, but off within half a second: the beam of a laser
        s.renewed = {}
        s.pulse = []
        s.sent = None
        s.range = None
        s.n = 0
        s.map = None
        s.val = [0.0] * 4

    def start(s):
        """After switching on: everything off, ranges as wanted."""
        if s.kind in ('DIO8', 'RL8', 'RL16'):
            s.line.coils(s.addr, [False] * len(s.out))
            s.set = [False] * len(s.out)
        if s.map:
            s.map.pop('asked', None)  # somebody may have changed its settings meanwhile
        if s.kind == 'AI8' and s.range:
            s.line.regs(s.addr, 0x1000, s.range)
            if s.line.words(s.addr, 3, 0x1000, 8) != s.range:
                raise Lost(f'{s.name}: ranges not taken')

    def poll(s, now):
        try:
            if s.set is None and s.sent is None or s.lost:
                s.start()
                s.sent = None
            if s.kind in ('DIO8', 'RL8', 'RL16'):
                held = s.short | s.fast
                want = [v and i not in held for i, v in enumerate(s.out)]
                while s.pulse:
                    s.line.coil(s.addr, 0x200 + s.pulse[0], 5)
                    s.pulse.pop(0)
                    s.n = 1  # half a second, for magnets that lock and let go. The next reading back waits until it is over
                for i in held:  # dangerous when forgotten: on for 3 s, renewed each second
                    if s.out[i] and now - s.renewed.get(i, -9.0) >= (0.15 if i in s.fast else RENEW):
                        s.line.coil(s.addr, 0x200 + i, 5 if i in s.fast else HOLD)
                        s.renewed[i] = now
                    if not s.out[i] and i in s.renewed:
                        s.line.coil(s.addr, i, 0)
                        del s.renewed[i]
                for i, v in enumerate(want):
                    if i not in held and v != s.set[i]:
                        s.line.coil(s.addr, i, 0xFF00 if v else 0)
                        s.set[i] = v
                if s.n % 20 == 19 and [
                    v for i, v in enumerate(s.line.bits(s.addr, 1, 0, len(s.out))) if i not in held
                ] != [v for i, v in enumerate(want) if i not in held]:
                    s.set = [None] * len(s.out)  # it was off in between: say everything again
                if s.kind != 'RL16':
                    s.di = s.line.bits(s.addr, 2, 0, 8)
            elif s.kind == 'AO8':
                u = [min(20000, max(0, round(v * 1000))) for v in s.mA]
                if u != s.sent or s.n % 20 == 0:
                    s.line.regs(s.addr, 0, u)
                    s.sent = u
            elif s.map:
                import registers

                s.val = registers.read(s.line, s.addr, s.map)
                s.sent = True  # load cell, temperature, counter: where the value stands was found by registers.py
            elif s.kind == 'AI8':
                s.an = s.line.words(s.addr, 4, 0, 8)
                s.sent = True
            s.lost = ''
            s.seen = now
            s.n += 1
        except (Lost, Refused) as e:
            s.lost = f'{s.name}: {e}'


def number(open_, new, fast=FAST):
    """Gives one new module, alone on the line, its address and speed. open_(baud) gives a Line. Address 0 reaches any module. Gives what was done."""
    l = open_(fast)
    try:
        if l.words(new, 3, 0x4000, 1) == [new]:
            return f'has address {new} already'
    except (Lost, Refused):
        pass
    for baud in dict.fromkeys((NEW, fast, FAST)):  # as delivered, or stopped half way the last time
        l = open_(baud)
        try:
            was = l.words(0, 3, 0x4000, 1)[0]
        except Lost:
            continue
        l.reg(0, 0x4000, new)
        if baud != fast:
            try:
                l.reg(new, 0x2000, SPEEDS[fast])
            except Lost:
                pass  # some change their speed before they answer
        if open_(fast).words(new, 3, 0x4000, 1) != [new]:
            raise Lost('the module does not answer at its new address')
        return f'address {was} changed to {new}'
    raise Lost('no module answers, neither at 9600 nor at 115200 baud. Is it alone on the line and does it have power?')


WAIT = 0.02, 0.03  # s for an answer, longer on a slow line


class Port:
    """pyserial on Linux or Windows. After an error the device is opened anew, as often as it takes."""

    def __init__(s, port, baud=FAST):
        s.name, s.baud, s.p = port, baud, None
        s.open()

    def open(s):
        import serial

        s.close()
        s.p = serial.Serial(s.name, s.baud, timeout=WAIT[s.baud < FAST])

    def close(s):
        try:
            s.p and s.p.close()
        except Exception:
            pass
        s.p = None

    def _do(s, f, *a):
        if s.p is None:
            s.open()
        try:
            return getattr(s.p, f)(*a)
        except Exception:
            s.close()
            raise

    write = lambda s, b: s._do('write', b)
    read = lambda s, n: s._do('read', n)
    flush = lambda s: s._do('reset_input_buffer')


def serial_line(port, baud=FAST):
    return Line(Port(port, baud))


def main():
    import csv, pathlib

    if '--number' not in sys.argv:
        print(__doc__)
        return 0
    port, rail, slot = sys.argv[sys.argv.index('--number') + 1 :][:3]
    f = pathlib.Path(__file__).resolve().parent / 'address.csv'
    r = next((r for r in csv.DictReader(open(f, encoding='utf-8')) if (r['rail'], r['slot']) == (rail, slot)), None)
    if rail == 'safety':
        r = dict(address=60, module='DIO8', line='of the safety input, see site.json')
    fast = FAST
    if rail in ('Motors', 'Mill', 'Lathe', 'Gauge'):
        import cellbus

        r = next((dict(address=q['address'], module=q['type'], line=q['bus'].split()[-1]) for q in cellbus.channels(rail) if q['module'] == slot), None)  # fmt: skip
        fast = cellbus.baud(rail, int(r['line'])) if r else FAST
    if not r:
        print('no such rail and slot in address.csv')
        return 1
    if r['module'] not in KINDS:
        print(f"{r['module']}: its registers are not known yet, set the address by its own manual to {r['address']}")
        return 1
    last = []

    def open_(baud):
        [l.port.close() for l in last]
        last[:] = [serial_line(port, baud)]
        return last[0]

    print(
        f"{rail} slot {slot} {r['module']}, line {r['line']}:",
        number(open_, int(r['address']), fast),
        f'at {fast} baud',
    )
    return 0


if __name__ == '__main__':
    sys.exit(main())
