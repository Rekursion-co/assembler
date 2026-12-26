"""The small computer beside N21: loads a program into the chip of a board and reads what the program has measured.

    python3 loader.py              on the Raspberry Pi of N21, wants OpenOCD 0.12 or newer
    python loader.py --test        anywhere, with a made-up chip

It answers two questions of the control program (Control/modules.py, class Tester):

    /load?board=R1&what=test.bin   writes that file into the chip, compares it and starts it
    /ask?board=R1&what=supply      one value that the program has left in the memory of the chip

A panel holds many small boards. There `what` ends with the number of the piece, `test.bin@3` or `supply@3`.

electronics/<board>/loader.json says which chip it is and where the values are:

    {"target": "stm32g0x", "flash": "0x08000000", "ready": "ready", "values": {"ready": ["0x20000000", "u32", 1], ...}}

A new STM32G0 looks for a program only when it gets power or loads its option bytes. After its first program it would therefore stay
in its own boot loader. With "reload": "stm32l4x" (the driver of OpenOCD for the flash) the option bytes are loaded again after each program.

`places` in loader.json gives the pad of the test field at which each piece of a panel has its data wire. The card electronics/panel_card.csv
joins the wire of this computer with one of the pads from 20 to 64: three switches CD74HC4067 with 16 ways, wires in ../wires.csv.

It only knows files and names of this table, takes no path from outside and never starts a shell. It has no password: it belongs
on the closed network of the line and on no other.
"""

import argparse
import csv
import http.server
import json
import pathlib
import re
import struct
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
BOARDS = HERE.parents[3] / 'electronics'
PORT = 8091
SWD = ['-f', 'interface/raspberrypi2-native.cfg', '-c', 'transport select swd']
KINDS = {'u8': (8, 'B'), 'i8': (8, 'b'), 'u16': (16, 'H'), 'i16': (16, 'h'), 'u32': (32, 'I'), 'i32': (32, 'i'), 'f32': (32, 'f')}
NAME = re.compile(r'[A-Za-z0-9_-]{1,40}')
RELOAD = {'stm32l4x'}  # drivers of OpenOCD that know `option_load`. Other names are refused
FILE = re.compile(r'[A-Za-z0-9_-]{1,40}\.bin')
ADDRESS, ENABLE, FIRST = (5, 6, 13, 19), (16, 20, 21), 20  # outputs of this computer by their GPIO number, low bit first, and the first pad


def openocd(target, *words):
    """Runs OpenOCD once. Each word is an argument of its own, so nothing can turn into a command of the system."""
    cmd = ['openocd', *SWD, '-f', f'target/{target}.cfg']
    for w in words:
        cmd += ['-c', w]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
    return r.returncode, r.stdout + r.stderr


def pinctrl(gpio, high):
    """Drives one output of the Raspberry Pi. The program pinctrl comes with its system."""
    subprocess.run(['pinctrl', 'set', str(gpio), 'op', 'dh' if high else 'dl'], check=True, timeout=5)


class Loader:
    def __init__(s, boards=BOARDS, run=openocd, put=pinctrl):
        s.boards, s.run, s.put, s.one, s.pad = pathlib.Path(boards), run, put, threading.Lock(), None

    def join(s, pad):
        """Joins the data wire with this pad. All switches open first, so that never two chips hear the same words. A switch is closed while its enable is low."""
        if pad == s.pad:
            return
        s.pad = None
        for g in ENABLE:
            s.put(g, True)
        if pad is not None:
            switch, way = divmod(pad - FIRST, 16)
            for bit, g in enumerate(ADDRESS):
                s.put(g, bool(way >> bit & 1))
            s.put(ENABLE[switch], False)
        s.pad = pad

    def split(s, q, board, what):
        """Name and pad. A panel wants the number of a piece, a single board must not have one."""
        name, at, piece = what.partition('@')
        places = q.get('places')
        if places is None and not at:
            return name, None
        if not places or piece not in places:
            raise KeyError(f'{board} has no piece {piece!r}')
        pad = places[piece]
        if type(pad) is not int or not FIRST <= pad <= 64:
            raise KeyError(f'no way to pad {pad!r}')
        return name, pad

    def table(s, board):
        if not NAME.fullmatch(board) or not (s.boards / board / 'loader.json').is_file():
            raise KeyError(f'no board {board!r}')
        q = json.loads((s.boards / board / 'loader.json').read_text(encoding='utf-8'))
        if not NAME.fullmatch(q['target']):
            raise KeyError(f'no chip {q["target"]!r}')
        if q.get('reload', 'stm32l4x') not in RELOAD:
            raise KeyError(f'no way to reload {q["reload"]!r}')
        return q

    def load(s, board, what):
        q = s.table(board)
        what, pad = s.split(q, board, what)
        file = s.boards / board / 'bin' / what
        if not FILE.fullmatch(what) or not file.is_file():
            raise KeyError(f'no program {what!r} for {board}')
        s.join(pad)
        code, text = s.run(q['target'], f'program {{{file.as_posix()}}} {int(q["flash"], 0):#x} verify reset exit')
        if code or 'Verified OK' not in text:
            return dict(ok=False, why=reason(text))
        if 'reload' in q:  # the chip resets itself here and the link breaks, so the answer says nothing. `ready` decides
            s.run(q['target'], 'init', 'reset halt', f'{q["reload"]} option_load 0', 'shutdown')
        for _ in range(20):  # the program needs a moment for its own measurements
            try:
                if 'ready' not in q or s.value(q, q['ready']) == 1:
                    return dict(ok=True, why='')
            except OSError:  # just after a reset the chip may not answer yet
                pass
            time.sleep(0.1)
        return dict(ok=False, why='the program does not get ready')

    def value(s, q, what):
        address, kind, times = q['values'][what]
        bits, letter = KINDS[kind]
        code, text = s.run(q['target'], 'init', f'echo "value [read_memory {int(address, 0):#x} {bits} 1]"', 'shutdown')
        found = re.search(r'value (0x[0-9a-fA-F]+|\d+)\b', text)
        if code or not found:
            raise OSError(reason(text))
        raw = int(found[1], 0).to_bytes(bits // 8, 'little')
        return struct.unpack('<' + letter, raw)[0] * float(times)

    def ask(s, board, what):
        q = s.table(board)
        what, pad = s.split(q, board, what)
        if what not in q['values']:
            raise KeyError(f'{board} has no value {what!r}')
        s.join(pad)
        return dict(ok=True, value=s.value(q, what), why='')

    def answer(s, path):
        u = urllib.parse.urlsplit(path)
        q = dict(urllib.parse.parse_qsl(u.query))
        do = {'/load': s.load, '/ask': s.ask}.get(u.path)
        if do is None or set(q) != {'board', 'what'}:
            return 404, dict(ok=False, why='only load and ask, with board and what')
        with s.one:  # one probe, so one question at a time
            try:
                return 200, do(q['board'], q['what'])
            except KeyError as e:
                return 404, dict(ok=False, why=e.args[0])
            except (OSError, subprocess.SubprocessError) as e:
                return 200, dict(ok=False, why=str(e))


def reason(text):
    bad = [x for x in text.splitlines() if 'rror' in x or 'ismatch' in x or 'unable' in x.lower()]
    return (bad or ['the chip does not answer'])[0].strip()[:200]


def serve(loader, where, port):
    class Page(http.server.BaseHTTPRequestHandler):
        def do_GET(s):
            code, body = loader.answer(s.path)
            body = json.dumps(body).encode()
            s.send_response(code)
            s.send_header('Content-Type', 'application/json')
            s.send_header('Content-Length', str(len(body)))
            s.end_headers()
            s.wfile.write(body)

        def log_message(s, *a):
            pass

    return http.server.ThreadingHTTPServer((where, port), Page)


def test():
    """A made-up chip that remembers what was written. Every refusal has to come."""
    import tempfile

    wrong = []

    def check(what, ok):
        print('ok   ' if ok else 'WRONG', what)
        if not ok:
            wrong.append(what)

    class Chip:
        memory, flash, dead, seen, heard = {0x20000000: 1, 0x20000004: 0xFF38}, None, False, [], []
        new = False  # a chip that never had a program: it runs one only after its option bytes were loaded

        def __call__(s, target, *words):
            s.seen.append(words)
            s.heard.append(card())
            if s.dead:
                return 1, 'Error: Error connecting DP: cannot read IDR'
            if words[0].startswith('program'):
                s.flash = pathlib.Path(re.search(r'\{(.*)\}', words[0])[1]).read_bytes()
                return 0, '** Verified OK **' if s.flash != b'broken' else '** Verify Failed ** Error: checksum mismatch'
            if any('option_load' in w for w in words):
                s.new = False
                return 1, 'Error: Error connecting DP: cannot read IDR'
            if s.new:
                return 0, 'value 0x0'
            at = int(re.search(r'read_memory (\S+)', words[1])[1], 0)
            return 0, f'Info : clock speed 1000 kHz\nvalue {s.memory[at]:#x}\n'

    # the card as it is wired: names of the switches in wires.csv, truth table of the data sheet of the CD74HC4067 (S0 is the low bit, E low closes)
    with open(HERE.parent / 'wires.csv', encoding='utf-8') as f:
        wired = {r['device_end']: int(r['pin']) for r in csv.DictReader(f) if r['device'] == 'panel card' and r['pin'].isdigit()}
    level, most = {}, [0]

    def card():
        """Pads that are joined with the data wire at this moment."""
        way = sum(level.get(wired[f'S{b}'], False) << b for b in range(4))
        return [20 + 16 * k + way for k in range(3) if not level.get(wired[f'E{k + 1}'], True)]

    def put(gpio, high):
        level[gpio] = high
        most[0] = max(most[0], len(card()))

    with tempfile.TemporaryDirectory() as t:
        b = pathlib.Path(t) / 'X1'
        (b / 'bin').mkdir(parents=True)
        (b / 'bin/test.bin').write_bytes(b'good')
        (b / 'bin/bad.bin').write_bytes(b'broken')
        (pathlib.Path(t) / 'secret.bin').write_bytes(b'secret')
        table = dict(target='stm32g0x', flash='0x08000000', ready='ready')
        table['values'] = dict(ready=['0x20000000', 'u32', 1], cold=['0x20000004', 'i16', 0.1])
        (b / 'loader.json').write_text(json.dumps(table))
        chip = Chip()
        web = serve(Loader(t, chip, put), '127.0.0.1', 0)
        threading.Thread(target=web.serve_forever, daemon=True).start()

        def get(path):
            try:
                with urllib.request.urlopen(f'http://127.0.0.1:{web.server_port}/{path}', timeout=10) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read())

        check('a program is loaded, compared and started', get('load?board=X1&what=test.bin')[1]['ok'] and chip.flash == b'good')
        check('a value with a sign and a scale', abs(get('ask?board=X1&what=cold')[1]['value'] + 20.0) < 1e-9)
        check('a program that reads back differently is refused', not get('load?board=X1&what=bad.bin')[1]['ok'])
        chip.memory[0x20000000] = 0
        check('a program that never gets ready is refused', not get('load?board=X1&what=test.bin')[1]['ok'])
        chip.memory[0x20000000] = 1
        chip.new = True
        check('a new chip that is not told to reload stays silent', not get('load?board=X1&what=test.bin')[1]['ok'])
        (b / 'loader.json').write_text(json.dumps(table | dict(reload='stm32l4x')))
        check('a new chip runs after its option bytes were loaded', get('load?board=X1&what=test.bin')[1]['ok'] and not chip.new)
        (b / 'loader.json').write_text(json.dumps(table | dict(reload='shutdown; exec')))
        check('another word in place of the driver is refused', get('load?board=X1&what=test.bin')[0] == 404)
        (b / 'loader.json').write_text(json.dumps(table))
        check('a single board leaves all switches open', not any(chip.heard) and not card())
        panel = pathlib.Path(t) / 'P1'
        (panel / 'bin').mkdir(parents=True)
        (panel / 'bin/test.bin').write_bytes(b'good')
        places = {str(n): 19 + n for n in range(1, 46)}
        (panel / 'loader.json').write_text(json.dumps(table | dict(places=places | {'46': 65, '47': 19, '48': '21'})))
        for do in ('load?board=P1&what=test.bin', 'ask?board=P1&what=cold'):
            chip.heard.clear()
            fine = [get(f'{do}@{n}')[1]['ok'] and {*map(tuple, chip.heard)} == {(pad,)} and not chip.heard.clear() for n, pad in places.items()]
            check(f'each of 45 pieces is spoken to at its own pad: {do[:4]}', all(fine))
        check('never two pads at once', most[0] == 1)
        check('after a panel the switches open again for a single board', get('ask?board=X1&what=cold')[1]['ok'] and not card())
        before = len(chip.seen)
        for path in (
            'load?board=X1&what=../../secret.bin',
            'load?board=..&what=secret.bin',
            'load?board=X1&what=%7Dexit%7B.bin',
            'ask?board=X1&what=0x20000000',
            'ask?board=X2&what=cold',
            'shell?board=X1&what=cold',
            'ask?board=X1',
            'ask?board=X1&what=cold@1',
            'ask?board=P1&what=cold',
            'ask?board=P1&what=cold@',
            'ask?board=P1&what=cold@99',
            'load?board=P1&what=test.bin@46',
            'load?board=P1&what=test.bin@47',
            'load?board=P1&what=test.bin@48',
            'load?board=P1&what=../X1/bin/test.bin@1',
        ):
            check(f'refused: {path}', get(path)[0] == 404)
        check('nothing of that has reached the chip', len(chip.seen) == before)
        chip.dead = True
        a = get('ask?board=X1&what=cold')[1]
        check(f'a chip without contact is reported: {a["why"]}', not a['ok'] and 'IDR' in a['why'])
        web.shutdown()
        web.server_close()
    print('wrong', len(wrong))
    return len(wrong)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--test', action='store_true')
    p.add_argument('--address', default='0.0.0.0', help='address of this computer on the network of the line')
    p.add_argument('--port', type=int, default=PORT)
    a = p.parse_args()
    if a.test:
        raise SystemExit(test())
    with serve(Loader(), a.address, a.port) as web:
        web.serve_forever()
