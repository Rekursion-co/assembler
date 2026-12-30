"""Lets the real control program (design/Control/modbus.py) talk to a stand-in of R1 and keeps every frame: python test_bus.py

1. The classes Line and Module of the control program run unchanged on a stand-in that has only the registers of the makers' pages. The test looks at what the program then believes.
2. Every question and answer goes into core/tests/talk.csv. The Rust test core/tests/talk.rs asks the program of R1 the same questions and compares the answers byte by byte.
So the stand-in cannot be right by accident: two programs written apart have to give the same bytes.
python test_bus.py --write   keeps a new talk.csv
"""

import csv
import io
import pathlib
import re
import struct
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parents[1] / 'design/Control')]
import modbus  # noqa: E402  the real one
import plan  # noqa: E402
import setup  # noqa: E402

RAIL = 'N08'  # has one of each kind, a motor with up, down and brake, vacuum pumps, valves and the vacuum sensor
DANGER = plan.DANGER


class StandIn:
    """R1 seen from the line, by the register pages of the makers."""

    def __init__(s, words):
        s.now, s.talk, s.left = 0, [], b''
        s.mod, n = {}, words[1] & 0xFF
        s.silence = (words[1] >> 8) * 100
        for m in range(n):
            w = words[2 + 10 * m : 12 + 10 * m]
            s.mod[w[0] & 0xFF] = dict(
                kind=w[0] >> 8,
                map=w[1:9],
                watch=w[9],
                on=[False] * 8,
                end=[None] * 8,
                range=[0] * 8,
                ua=[0] * 8,
                heard=0,
            )
        s.inputs, s.mv, s.vacuum = 0, [0] * 10, 4500  # mV of the sensor: no vacuum
        s.ranges_told = 0

    # --- time
    def wait(s, ms):
        for _ in range(ms):
            s.now += 1
            for m in s.mod.values():
                for i in range(8):
                    if m['end'][i] is not None and s.now > m['end'][i]:
                        m['on'][i], m['end'][i] = False, None
                if m['kind'] < 3 and s.now - m['heard'] > s.silence:
                    for i in range(8):
                        if m['watch'] >> i & 1:
                            m['on'][i], m['end'][i] = False, None

    # --- the port of the control program
    def flush(s):
        s.left = b''

    def write(s, q):
        a = s.answer(q)
        s.talk.append((s.now, 'ask', q.hex(), a.hex()))
        s.left = a

    def read(s, n):
        r, s.left = s.left[:n], s.left[n:]
        return r

    def answer(s, q):
        m = s.mod.get(q[0])
        if m is None or modbus.crc(q[:-2]) != q[-2:]:
            return b''
        m['heard'] = s.now
        f, d = q[1], q[2:-2]
        at, v = struct.unpack('>HH', d[:4])
        good = lambda b: (r := q[:2] + b) + modbus.crc(r)  # noqa: E731
        no = lambda k: (r := bytes([q[0], f | 0x80, k])) + modbus.crc(r)  # noqa: E731
        k, sw = m['kind'], m['kind'] < 3
        if f in (1, 2, 5, 15) and not sw:
            return no(1)
        if f == 1:
            return good(bytes([1, sum(x << i for i, x in enumerate(m['on'][at : at + v]))]))
        if f == 2:
            n = [w & 0xFF for w in m['map']]
            return good(
                bytes([1, sum((s.inputs >> (n[i] - 1) & 1) << i - at if n[i] else 0 for i in range(at, at + v))])
            )
        if f == 5:
            if 0x200 <= at < 0x208:
                m['on'][at - 0x200], m['end'][at - 0x200] = True, s.now + 100 * v
            elif at < 8 and v in (0, 0xFF00):
                m['on'][at], m['end'][at] = v == 0xFF00, None
            else:
                return no(2)
            return good(d[:4])
        if f == 15:
            for i in range(v):
                m['on'][at + i], m['end'][at + i] = bool(d[5 + i // 8] >> i % 8 & 1), None
            return good(d[:4])
        regs = m['range'] if k == 3 and at >= 0x1000 else m['ua'] if k == 4 else None
        if f == 4 and k == 3:
            return good(bytes([2 * v]) + struct.pack(f'>{v}H', *[s.analog(m, i) for i in range(at, at + v)]))
        if f == 3 and at == 0x4000:
            return good(bytes([2, 0, q[0]]))
        if f == 3 and regs is not None:
            return good(bytes([2 * v]) + struct.pack(f'>{v}H', *regs[at & 7 : (at & 7) + v]))
        if f == 16 and regs is not None:
            regs[at & 7 : (at & 7) + v] = struct.unpack(f'>{v}H', d[5:])
            return good(d[:4])
        return no(2)

    def analog(s, m, i):
        n = m['map'][i] & 0xFF
        if n == 0:
            return 0
        if n == 0x40:
            return 1000 + (4500 - s.vacuum) * 100 // 101
        return s.mv[n - 1] * 1000000 // 99950 if m['range'][i] >= 2 else s.mv[n - 1]

    # --- what the pins do
    def bridges(s):
        half, ahead, back = 0, 0, 0
        for m in s.mod.values():
            for i, w in enumerate(m['map']):
                if m['kind'] < 3 and m['on'][i]:
                    how, x = w >> 12, w >> 8 & 15
                    half |= (how == 1) << x
                    ahead |= (how == 2) << x
                    back |= (how == 3) << x
        out = 0
        for b in range(8):
            a, c, h = ahead >> b & 1, back >> b & 1, half >> 2 * b & 3
            out |= (0 if a and c else 1 if a else 2 if c else {0: 0, 1: 2, 2: 1, 3: 3}[h]) << 2 * b
        return out

    def currents(s):
        out = [0] * 6
        for m in s.mod.values():
            for i, w in enumerate(m['map']):
                if m['kind'] == 4 and w >> 12 == 4:
                    out[(w >> 8 & 15) - 1] = m['ua'][i]
        return out


def run():
    row = next(r for r in csv.DictReader(open(HERE / 'setup.csv', encoding='utf-8')) if r['rail'] == RAIL)
    words = [int(w, 16) for w in row['words'].split()]
    r1 = StandIn(words)
    line = modbus.Line(r1)
    use = plan.uses(RAIL)
    mods = {}
    for m in csv.DictReader(open(HERE.parents[1] / 'design/Control/address.csv', encoding='utf-8')):
        if m['rail'] != RAIL or m['module'] not in modbus.KINDS:
            continue
        q = modbus.Module(line, int(m['address']), m['module'], m['module'])
        first = {'DIO8': 9, 'RL8': 1}.get(q.kind)
        name = lambda c: use.get((int(m['slot']), c), '')  # noqa: E731, B023
        q.short = {i for i in range(8) if first and re.search(DANGER, name(first + i), re.I)}  # as in bus.py
        q.names = {i: name(first + i) for i in range(8)} if first else {}
        if q.kind == 'AI8':
            sets = plan.uses(RAIL, 'setting')
            q.range = [3 if sets.get((int(m['slot']), c), '').startswith('4 to 20 mA') else 0 for c in range(1, 9)]
        mods[q.kind] = q
    assert set(mods) == {'DIO8', 'RL8', 'AI8', 'AO8'}, mods
    rows = [(0, 'setup', ' '.join(f'{w:04X}' for w in words), '')]

    def mark(what, text):
        r1.talk.append((r1.now, what, text, ''))

    def go(ms):
        for _ in range(ms // 40):
            for q in mods.values():
                r1.wait(10)
                q.poll(r1.now / 1000)
                assert not q.lost, q.lost

    pins = lambda: mark('drive', f'{r1.bridges():04X}')  # noqa: E731
    go(400)
    r1.inputs, r1.mv = 0b1011, [1200, 4999, 1, 2500, 480, 0, 900, 1500, 3000, 2000]
    mark('inputs', f'{r1.inputs:08X}')
    mark('millivolts', ' '.join(map(str, r1.mv)))
    r1.wait(100)
    go(400)
    d, rl, ai, ao = mods['DIO8'], mods['RL8'], mods['AI8'], mods['AO8']
    seen = [(w & 0xFF) for q in (d, rl) for w in r1.mod[q.addr]['map']]
    assert [x for x in d.di + rl.di] == [bool(n and r1.inputs >> n - 1 & 1) for n in seen]
    want = [r1.analog(r1.mod[ai.addr], i) for i in range(8)]
    assert ai.an == want, (ai.an, want)
    # every output on, one after the other. Dangerous ones are renewed each second by the program itself
    for q in (d, rl):
        for i in range(8):
            if r1.mod[q.addr]['map'][i] >> 8:
                q.out[i] = True
                go(1200)
                assert r1.mod[q.addr]['on'][i], q.names[i]
                pins()
    go(5000)
    pins()
    held = [(q, i) for q in (d, rl) for i in range(8) if q.out[i] and i not in q.short]
    short = [(q, i) for q in (d, rl) for i in q.short if q.out[i]]
    assert held and short, 'the rail should have both kinds'
    for c in range(8):
        ao.mA[c] = 4 + 1.5 * c
    go(400)
    mark('current', ' '.join(map(str, r1.currents())))
    # the computer stops for ten seconds: what is dangerous goes off, what holds a part stays
    r1.wait(10000)
    assert all(r1.mod[q.addr]['on'][i] for q, i in held) and not any(r1.mod[q.addr]['on'][i] for q, i in short)
    pins()
    go(3000)  # and it goes on
    assert all(r1.mod[q.addr]['on'][i] for q, i in held + short)
    pins()
    for q in (d, rl):
        q.out = [False] * 8
    go(400)
    pins()
    for q in (d, rl):
        for i in range(8):
            if r1.mod[q.addr]['map'][i] >> 8 and i not in q.short:
                q.pulse.append(i)  # half a second, as for a magnet
                q.poll(r1.now / 1000)
                assert r1.mod[q.addr]['on'][i]
                r1.wait(600)
                assert not r1.mod[q.addr]['on'][i]
    assert modbus.number(lambda baud: line, d.addr) == f'has address {d.addr} already'
    try:
        line.coil(ai.addr, 0, 0xFF00)
        raise AssertionError('an analog module must refuse to switch')
    except modbus.Refused:
        pass
    r1.talk.sort(key=lambda x: x[0])  # stays in order for equal times
    return rows + r1.talk


class New:
    """The line with one R1 that has no setup yet. It repeats orders as the standard says and refuses questions."""

    def __init__(s, own):
        s.own, s.talk, s.left, s.kept = own, [], b'', False

    def flush(s):
        s.left = b''

    def write(s, q):
        a, f = q[0], q[1]
        if s.kept:
            body = bytes([a, f, 2, 0, a]) if a in s.own else b''
        elif a != setup.FRESH:
            body = b''
        else:
            body = q[:6] if f in (6, 16) else bytes([a, f | 0x80, 2])
            s.kept = f == 6
        s.left = body + modbus.crc(body) if body else b''
        s.talk.append(('kept' if s.kept else 'new', q.hex(), s.left.hex()))

    def read(s, n):
        a, s.left = s.left[:n], s.left[n:]
        return a


def new_board():
    """The program setup.py gives a new board its words. The Rust test asks the same and has to be that rail afterwards."""
    w = setup.words(RAIL, 1)
    port = New([x & 0xFF for x in w[2::10]])
    assert setup.give(modbus.Line(port), w, lambda s: None) == port.own and port.kept
    return port.talk


def main():
    rows = run()
    g = io.StringIO()
    csv.writer(g, lineterminator='\n').writerows([('board', 'ask', 'answer'), *new_board()])
    f = io.StringIO()
    csv.writer(f, lineterminator='\n').writerows([('ms', 'what', 'a', 'b'), *rows])
    path = HERE / 'core/tests/talk.csv'
    more = HERE / 'core/tests/setup.csv'
    if '--write' in sys.argv:
        path.write_text(f.getvalue(), encoding='utf-8', newline='\n')
        more.write_text(g.getvalue(), encoding='utf-8', newline='\n')
    same = all(p.exists() and p.read_text(encoding='utf-8') == t.getvalue() for p, t in ((path, f), (more, g)))
    print(
        f'{sum(r[1] == "ask" for r in rows)} questions of the control program answered as it expects.',
        (
            'talk.csv is up to date'
            if same
            else 'talk.csv is OLD: run python test_bus.py --write, then cargo test -p r1-core'
        ),
    )
    return 0 if same else 1


if __name__ == '__main__':
    sys.exit(main())
