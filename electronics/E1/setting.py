"""Sets an encoder board E1 to 1,000 lines a turn. Runs on a Raspberry Pi Pico with MicroPython: copy this file onto it as main.py. It needs no computer after that.

Hold the six spring tips on the six round pads of the board and watch the lamp on the Pico:
  one short blink a second   no board, or a tip that does not touch
  fast blinking              it writes: hold still for 7 s
  half on, half off          written. Take the tips off for a second and put them on again
  on                         read back after the power was off, and right: this board is ready
  three blinks and a pause   the chip did not take it, or lost it. Try again, then the board goes away

Wires from the Pico to the pads: 3V3 (36) to V5, GND (38), GP18 (24) to SCK, GP19 (25) to MOSI, GP16 (21) from MISO, GP17 (22) to CSN.
On a computer: python setting.py --test, with a chip made of software and with faults in it.
"""

import sys
import time

# register and value: lines a turn less one (999), its lower bits with A, B and Z on, the opposites of A, B and Z on legs 1 to 3
WANT = ((0x007, 0x0F), (0x008, 0x9C), (0x00B, 0x20))
READ, WRITE, KEEP = 0x30, 0x60, 0xC0
TAKEN = 0x55  # the chip answers this when it has begun to keep its registers
WAIT = 7.0  # s: the data sheet asks for 6 before the power goes off


class Station:
    """One step after the other. link(three bytes) -> three bytes, clock() -> s, both given from outside."""

    def __init__(s, link, clock):
        s.link, s.clock = link, clock
        s.state, s.until, s.fresh = 'none', 0.0, False

    def ask(s, register):
        return s.link((READ | register >> 8, register & 0xFF, 0))[2]

    def there(s):
        """A pad that hangs in the air reads 00 or FF everywhere. A chip gives back what is written into its register 7."""
        old = s.ask(0x007)
        for v in (0x0A, 0x05):
            s.link((WRITE, 0x07, v))
            if s.ask(0x007) != v:
                return False
        s.link((WRITE, 0x07, old))
        return s.ask(0x007) == old

    def right(s):
        return all(s.ask(r) == v for r, v in WANT)

    def step(s):
        """Called many times a second. Returns the state: none, write, lift, ready, bad."""
        now = s.clock()
        if s.state == 'write':
            if now < s.until:
                return s.state
            s.state, s.fresh = ('lift', True) if s.right() else ('bad', False)
            return s.state
        if not s.there():
            if s.state != 'none':
                s.state = 'none'
            return s.state
        if s.state != 'none':  # the same board, its power never went off
            return s.state
        if s.right():
            s.state, s.fresh = 'ready', False
        elif s.fresh:
            s.state, s.fresh = 'bad', False  # it had the numbers and lost them
        else:
            for r, v in WANT:
                s.link((WRITE | r >> 8, r & 0xFF, v))
            if s.right() and s.link((KEEP, 0, 0))[2] == TAKEN:
                s.state, s.until = 'write', now + WAIT
            else:
                s.state = 'bad'
        return s.state


# lamp: on for the first part of each period, s
LAMP = {'none': (0.05, 1.0), 'write': (0.05, 0.1), 'lift': (0.5, 1.0), 'ready': (1.0, 1.0)}


def lamp(state, t):
    if state == 'bad':
        t %= 1.5
        return t < 0.75 and t % 0.25 < 0.12
    on, period = LAMP[state]
    return t % period < on


def pico():
    from machine import SPI, Pin

    spi = SPI(0, baudrate=1000000, polarity=1, phase=1, sck=Pin(18), mosi=Pin(19), miso=Pin(16, Pin.IN, Pin.PULL_DOWN))
    chosen, light = Pin(17, Pin.OUT, value=1), Pin(25, Pin.OUT)

    def link(b):
        back = bytearray(3)
        chosen(0)
        spi.write_readinto(bytes(b), back)
        chosen(1)
        return back

    s = Station(link, lambda: time.ticks_ms() / 1000)
    while True:
        light(lamp(s.step(), time.ticks_ms() / 1000))
        time.sleep_ms(20)


class Chip:
    """The registers of the MT6835 as its data sheet tells them, version 1.3, pages 20 to 34. fault: what is wrong with this one."""

    def __init__(s, fault=''):
        s.fault, s.kept, s.busy, s.now, s.on = fault, {}, None, 0.0, True
        s.live = {}

    def power(s, on):
        if on and not s.on:
            s.live = dict(s.kept)
        if not on:
            if s.busy and s.now >= s.busy:
                s.kept = dict(s.saved) if s.fault != 'forgets' else {}
            s.busy = None
        s.on = on

    def link(s, b):
        if not s.on or s.fault == 'open':
            return (0, 0, 0)
        r, what = (b[0] & 15) << 8 | b[1], b[0] & 0xF0
        if what == READ:
            return (0, 0, s.live.get(r, 0))
        if what == WRITE:
            s.live[r] = b[2] & (0xDF if s.fault == 'a leg of the chip' and r == 0x00B else 0xFF)
        if what == KEEP:
            if s.fault == 'does not keep':
                return (0, 0, 0)
            s.busy, s.saved = s.now + 6.0, dict(s.live)
            return (0, 0, TAKEN)
        return (0, 0, 0)


def try_one(chip, hold=8.0, again=True):
    """A person holds the tips on for so long, lifts them for a second and puts them on again. Returns the states that the lamp showed."""
    s, seen = Station(chip.link, lambda: chip.now), []
    for on, long in ((False, 0.5), (True, hold), (False, 1.0), *(((True, 1.0),) if again else ())):
        chip.power(on)
        for _ in range(int(long / 0.02)):
            chip.now += 0.02
            q = s.step()
            if not seen or seen[-1] != q:
                seen.append(q)
    return seen


def test():
    bad = []

    def expect(what, seen, want):
        if seen != want:
            bad.append(what + ': ' + ' '.join(seen))

    expect('a new board', try_one(Chip()), ['none', 'write', 'lift', 'none', 'ready'])
    done = Chip()
    done.kept = dict(WANT)
    expect('a board that is set already', try_one(done), ['none', 'ready', 'none', 'ready'])
    expect('a tip that does not touch', try_one(Chip('open')), ['none'])
    expect('a chip that does not take the order to keep', try_one(Chip('does not keep')), ['none', 'bad', 'none', 'bad'])
    expect('a bit that stays 0', try_one(Chip('a leg of the chip')), ['none', 'bad', 'none', 'bad'])
    expect('a chip that forgets', try_one(Chip('forgets')), ['none', 'write', 'lift', 'none', 'bad'])
    early = Chip()
    seen = try_one(early, hold=3.0)  # lifted while it was writing: it must not say ready
    if 'ready' in seen or early.kept:
        bad.append('lifted too early: ' + ' '.join(seen))
    import pathlib
    import re

    text = (pathlib.Path(__file__).parent / 'README.md').read_text(encoding='utf-8')
    rows = tuple((int(a[1] + b, 16), int(c, 16)) for a, b, c in re.findall(r'^\| (6\d) ([0-9A-F]{2}) ([0-9A-F]{2}) \|', text, re.M))
    if rows != WANT:
        bad.append(f'README.md has other numbers: {rows}')
    if [lamp('ready', t / 50) for t in range(50)].count(False) or not 0 < [lamp('bad', t / 50) for t in range(75)].count(True) < 25:
        bad.append('the lamp')
    print('setting.py:', 'FAULTS ' + '; '.join(bad) if bad else 'all fine, 7 boards of software: a good one, one that was set, five with faults')
    return len(bad)


if sys.implementation.name == 'micropython':
    pico()
elif __name__ == '__main__':
    if '--test' in sys.argv:
        sys.exit(test())
    print(__doc__)
