"""The air in the cabinets: nobody hears a fan that stands, and nobody sees a mat that is full. The table is air.csv, src/cabinetwarm.py proves its numbers.

Two steps. Warning: the air is too warm, or too much warmer than the room, which a full mat or a dead fan does also in winter. The page says what to do, the work goes on.
Stop: the air is one degree below the limit of the weakest part. What runs comes to its end, nothing new begins, and it stays so until the cabinet is cool again and a person has pressed Go on. A new start of the program does not change that.
A thermometer that says nothing, always the same or only the warmth of the room is a warning at once. After a day without it nothing new begins, or a person looks at the fans each day.
The page also asks for the mats every 30 days, and for new ones every third time.

This is no safety device: the stop circuit knows nothing of it, and drives and supplies protect themselves.
The line reads thermistors on a rail board R1 in the cabinet power, address 61 of line 8. Each cell reads its own cabinet, the gauge cell the cells cabinet and the room. They tell each other over small files in records/.

python air.py --test    plays cabinets with a dead fan, a full mat, a broken wire and a stuck thermometer in calculated time, then plants mistakes that have to be noticed
"""

import csv, json, math, os, pathlib, sys, time

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
DAY = 86400.0
DAYS = 30  # between two cleanings of the mats, inputs/maintenance.csv
MATS = 3  # every third time new ones
EVERY = 5.0  # s between two looks
CALM = 60.0  # s over which a reading is smoothed, and after which a silent thermometer counts as broken
SLOW = 2700.0  # s that the air has to be too much over the room: a door that opens in winter cools the room at once and the cabinet in half an hour
STILL = 0.15  # K that a thermometer moves in a day at least
LEARN = 7 * DAY  # after a cleaning: the warmest hour of this week shows what the cabinet does with clean mats
MORE, LEAST = (
    1.25,
    0.6,
)  # so many times warmer than in that week is a warning. Not below this share of the number in the table: a quiet week says little
TOLD = 180.0  # s that a value of another program counts
PULL, B, LOAD = 10e3, 3950.0, 94e3  # Ohm: resistor to 5 V, B of the thermistor of 10 kOhm, input of the board R1
GO, LOOK, CLEAN = 'air go', 'air look', 'air mats'
WORDS = {GO: 'Go on', LOOK: 'I looked: the fans blow and warm air comes out', CLEAN: 'The mats are clean'}


def table(path=H / 'air.csv'):
    return list(csv.DictReader(open(path, encoding='utf-8-sig', newline='')))


def degrees(mv, five):
    """°C of a thermistor from its voltage and the voltage that it gets. None: broken wire, short, or no 5 V."""
    if not 4500 < five < 5600:
        return None
    x = mv / five
    if (
        not 0.1 < x < 0.85
    ):  # over 90 °C or a short, below -20 °C or a broken wire: then the input alone pulls it down to 0.90
        return None
    r = 1 / (1 / (PULL * x / (1 - x)) - 1 / LOAD)
    return 1 / (1 / 298.15 + math.log(r / 10e3) / B) - 273.15


def volts(t, five=5000.0):
    """The other way round, for the simulation."""
    r = 10e3 * math.exp(B * (1 / (t + 273.15) - 1 / 298.15))
    r = 1 / (1 / r + 1 / LOAD)
    return five * r / (r + PULL)


def of_board(bus, m, rows):
    """read() for the line: the thermistors on the board in the cabinet power."""
    at = {r['cabinet']: int(r['channel']) - 1 for r in rows if r['program'] == 'line'}

    def read(r):
        if m.seen < 0 or m.lost or bus.now - m.seen > 5.0:
            return None
        return degrees(m.an[at[r['cabinet']]], m.an[at['5 V']])

    return read


def of_cell(cell):
    """read() for a cell: its own signals."""

    def read(r):
        m = next(iter(cell.m.values()))
        q = m.sig.get(r['reads'])
        return None if q is None or m.bus.lost(tuple(q['at'])) else m.sees(r['reads'])

    return read


class Air:
    def __init__(s, who, read, journal=None, rows=None, clock=time.time, folder=None):
        """who: 'line' or the name of a cell. read(row) gives °C or None. folder: where the programs of the cells tell each other."""
        rows = table() if rows is None else rows
        s.who, s.read, s.j, s.clock, s.folder = who, read, journal, clock, folder and pathlib.Path(folder)
        s.rows = {r['cabinet']: r for r in rows if r['stop_C'] and who in r['stops'].split()}
        s.own = [r for r in rows if r['program'] == who and r['reads'] != 'volts']
        s.warmth = next((r for r in rows if r['cabinet'] == 'room' and r['program'] == who), None)
        old = (journal.mem.get('air', {}) if journal else {}).get('cabinets', {})
        now = clock()
        new = dict(held=False, blind=0.0, why='', clean=now, times=0, top=0.0, base=0.0)
        s.q = {c: new | old.get(c, {}) for c in s.rows}
        s.T, s.heard = {}, {}  # cabinet -> °C, when it was heard last
        s.high = dict.fromkeys(s.rows, 0.0)  # since when it is too much over the room
        s.hours = {c: [] for c in s.rows}  # one dict for each hour of the last day
        s.t = s.told = -1e9
        s.begun = now
        if s.rows and s.q.keys() - old.keys():
            s.keep()

    def keep(s):
        if s.j:
            s.j.put(machine='air', cabinets={c: dict(q) for c, q in s.q.items()})

    def set(s, c, **v):
        if any(s.q[c][k] != x for k, x in v.items()):
            s.q[c].update(v)
            s.keep()

    # --- what is read ---
    def tell(s, now):
        """The other cells hear what this one reads."""
        if s.folder and now - s.told >= 20.0:
            s.told = now
            f = s.folder / f'air_{s.who}.json'
            try:
                f.with_suffix('.new').write_text(json.dumps(dict(at=now, C={r['cabinet']: s.T.get(r['cabinet']) for r in s.own})), encoding='utf-8')  # fmt: skip
                os.replace(f.with_suffix('.new'), f)
            except OSError:
                pass  # the next time

    def hear(s, now):
        out = {}
        for f in s.folder.glob('air_*.json') if s.folder else ():
            try:
                q = json.loads(f.read_text(encoding='utf-8'))
                if f.stem != f'air_{s.who}' and abs(now - q['at']) < TOLD:
                    out |= {c: v for c, v in q['C'].items() if v is not None}
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                pass
        return out

    def look(s, now):
        """One reading of each cabinet and of the room, smoothed."""
        mine, dt = {r['cabinet'] for r in s.own}, min(max(now - s.t, 0.0), CALM)
        got = {r['cabinet']: s.read(r) for r in s.own}
        if set(s.rows) - mine or not s.warmth:
            got |= {c: v for c, v in s.hear(now).items() if c not in mine and (c in s.rows or c == 'room')}
        for c, v in got.items():
            if v is None:
                continue
            old = s.T.get(c)
            s.T[c] = v if old is None else old + (v - old) * (1 - math.exp(-dt / CALM))
            s.heard[c] = now
        for c in (*s.rows, 'room'):
            if s.T.get(c) is not None and not 0 <= now - s.heard[c] <= CALM:
                s.T[c] = None

    # --- what follows from it ---
    def over(s, c):
        """K over the room, or None."""
        a, b = s.T.get(c), s.T.get('room')
        return None if a is None or b is None else a - b

    def most(s, c):
        """K over the room from which on something is wrong."""
        q, r = s.q[c], float(s.rows[c]['rise_K'])
        return r if not q['base'] else min(r, max(q['base'] * MORE, q['base'] + 1.0, LEAST * r))

    def tick(s):
        now = s.clock()
        if 0 <= now - s.t < EVERY:
            return
        s.look(now)
        s.t = now
        s.tell(now)
        for c, r in s.rows.items():
            t, k, q = s.T.get(c), s.over(c), s.q[c]
            if q['clean'] > now + DAY:
                s.set(c, clean=now - DAYS * DAY)  # a clock that was set back would never ask again
            s.count(c, now, t, k)
            why = s.mute(c, now)
            if why and not q['why']:
                s.set(c, blind=now, why=why)
            elif not why and q['why'] and t is not None:
                s.set(c, blind=0.0, why='')
            if t is not None and t >= float(r['stop_C']):
                s.set(c, held=True)
            if k is None or k < s.most(c) - (0.5 if s.high[c] else 0.0):
                s.high[c] = 0.0
            elif not s.high[c]:
                s.high[c] = now

    def count(s, c, now, t, k):
        """The last day hour by hour, and what the cabinet does with clean mats."""
        L, h, q = s.hours[c], int(now // 3600), s.q[c]
        if t is None:
            return
        if not L or L[-1]['h'] != h:
            if L and L[-1]['nk'] and now - q['clean'] < LEARN and L[-1]['h'] * 3600 > q['clean']:
                q['top'] = max(
                    q['top'], round(L[-1]['k'] / L[-1]['nk'], 2)
                )  # the disk hears of it with the next change
            elif q['top'] and now - q['clean'] >= LEARN:
                s.set(c, base=q['top'], top=0.0)
            L.append(dict(h=h, n=0, t=0.0, low=t, high=t, nk=0, k=0.0, most=None))
            s.hours[c] = L = [x for x in L if h - 24 <= x['h'] <= h]
        x = L[-1]
        x.update(n=x['n'] + 1, t=x['t'] + t, low=min(x['low'], t), high=max(x['high'], t))
        if k is not None:
            x.update(nk=x['nk'] + 1, k=x['k'] + k, most=k if x['most'] is None else max(x['most'], k))

    def day(s, c):
        """The hours of the last day, when a whole day is there."""
        L = s.hours[c]
        return L if len(L) >= 24 and L[-1]['h'] - L[0]['h'] >= 24 else []

    def mute(s, c, now):
        """'' or why the thermometer of a cabinet says nothing that anybody can believe."""
        r = s.rows[c]
        if s.T.get(c) is None:
            if now - s.begun < 2 * CALM:
                return ''
            if r['program'] != s.who:
                return f'the program of the {r["program"]} cell does not say how warm the {c} is. Start it'
            return f'the thermometer of the cabinet {c} says nothing: broken wire, loose plug or no supply'
        if L := s.day(c):
            if max(x['high'] for x in L) - min(x['low'] for x in L) < STILL:
                return f'the thermometer of the cabinet {c} has shown the same for a day: it is stuck'
            K = [x['most'] for x in L if x['most'] is not None]
            if r['least_K'] and K and max(K) < float(r['least_K']):
                return (
                    f'the thermometer of the cabinet {c} shows only the warmth of the room: does it hang in its place?'
                )
        return ''

    def cause(s, c):
        k, room = s.over(c), s.T.get('room')
        near = [x for x in s.rows if s.high[x]]
        if len(near) > 1:
            return f'{" and ".join(near)} get too warm at the same time: look first at the fuse of the fans, then at the mats'
        if k is None:
            return 'Clean the mats, look whether each fan blows, and look how warm the room is'
        if k >= s.most(c) - 0.5:
            return f'It is {k:.1f} K warmer than the room, {s.most(c):.1f} K would be too much: clean the mats, then look whether each fan blows'
        return f'Mats and fans do their work, but the room has {room:.1f} °C: cool the room'

    def blocked(s):
        """'' or why nothing new begins. What runs comes to its end."""
        for c, q in s.q.items():
            r = s.rows[c]
            if q['held']:
                t = s.T.get(c)
                now = f'it has {t:.1f} °C now' if t is not None else 'nobody knows how warm it is now'
                return f'cabinet {c} was too warm, {r["part"]} take {r["limit_C"]} °C, {now}. {s.cause(c)}. At {s.cool(c):g} °C or less press "{WORDS[GO]}"'
            if q['why'] and not 0 <= s.clock() - q['blind'] < DAY:
                return f'{q["why"]}. Repair it, or look at the fans each day and press "{WORDS[LOOK]}"'
        return ''

    def cool(s, c):
        return float(s.rows[c]['warn_C']) - 1.0

    def warned(s, c, now):
        """'' or the warning for this cabinet, without the stop."""
        t, r = s.T.get(c), s.rows[c]
        if t is not None and t >= float(r['warn_C']):
            return f'{t:.1f} °C in the cabinet {c}. {s.cause(c)}'
        if s.high[c] and now - s.high[c] >= SLOW:
            return f'cabinet {c}: {s.cause(c)}'
        L = s.day(c)
        if r['day_C'] and L and (m := sum(x['t'] for x in L) / sum(x['n'] for x in L)) > float(r['day_C']):
            return f'cabinet {c}: {m:.1f} °C in the mean of a day, {r["part"]} take {r["day_C"]} °C for so long. {s.cause(c)}'
        return ''

    def due(s, c, now):
        return now - s.q[c]['clean'] >= DAYS * DAY

    def view(s):
        """For the page: one line for each thing that a person has to do."""
        now, out = s.clock(), []
        for c, q in s.q.items():
            stop = q['held'] or q['why'] and not 0 <= now - q['blind'] < DAY
            if q['held']:
                out.append(
                    dict(
                        name=c,
                        text=s.blocked() if s.first() == c else f'cabinet {c} was too warm. {s.cause(c)}',
                        stops=True,
                        ask=[GO, CLEAN],
                    )
                )
                continue
            if q['why']:
                out.append(
                    dict(
                        name=c,
                        text=q['why'] + ('. Nothing new begins' if stop else '. The work goes on for a day'),
                        stops=bool(stop),
                        ask=[LOOK],
                    )
                )
            if w := s.warned(c, now):
                out.append(dict(name=c, text=w, stops=False, ask=[CLEAN] if s.high[c] else []))
            if s.due(c, now):
                new = (q['times'] + 1) % MATS == 0
                out.append(dict(name=c, text=f'cabinet {c}: the mats were cleaned {(now - q["clean"]) / DAY:.0f} days ago. ' + ('Put in new ones' if new else 'Take them out, knock them out and put them back') + ', and look whether each fan blows', stops=False, ask=[CLEAN]))  # fmt: skip
        if s.warmth and s.T.get('room') is None and now - s.begun >= 2 * CALM:
            out.append(dict(name='room', text='the thermometer of the room says nothing: broken wire or loose plug. Until it is repaired a dead fan shows only when the cabinet gets hot', stops=False, ask=[]))  # fmt: skip
        for r in out:
            r['ask'] = [dict(order=a, word=WORDS[a]) for a in r['ask']]
        return out

    def first(s):
        return next((c for c, q in s.q.items() if q['held']), '')

    # --- what a person says ---
    def may(s, a, c):
        """'' or why this order is not taken."""
        if c not in s.q or a not in WORDS:
            return 'no such cabinet'
        q, t = s.q[c], s.T.get(c)
        if a == GO:
            if not q['held']:
                return 'nobody has stopped it'
            if t is None:
                return 'first its thermometer has to work again'
            if t > s.cool(c):
                return f'it still has {t:.1f} °C. Wait until it has {s.cool(c):g} °C'
        if a == LOOK and not q['why']:
            return 'its thermometer works'
        return ''

    def accept(s, a, c):
        why, now = s.may(a, c), s.clock()
        if why:
            return why
        if a == GO:
            s.set(c, held=False)
        elif a == LOOK:
            s.set(c, blind=now)
        else:
            s.high[c] = 0.0
            s.set(c, clean=now, times=s.q[c]['times'] + 1, top=0.0, base=0.0)
        return ''


# --- test ---
CAB = {
    'power': (436, 10.6, 3),
    'D1': (272, 10.6, 2),
    'D2': (237, 10.6, 2),
}  # W at full work, W/K of the walls and fans, src/cabinetwarm.py
NEW, FULL, MASS = 63.5, 52.3, 40e3  # m3/h of a fan with new and with full mats, J/K of a cabinet


class World:
    """Three cabinets, a room and a line that works 16 hours a day, in calculated time."""

    def __init__(s, made=Air, warm=22.0, swing=3.0, share=1.0, rows=None, lazy=False):
        s.t, s.warm, s.swing, s.share, s.lazy = 1.8e9, warm, swing, share, lazy
        s.made, s.rows, s.mem, s.lines = made, rows, {}, []
        s.fans, s.air = {c: q[2] for c, q in CAB.items()}, dict.fromkeys(CAB, NEW)
        s.wire, s.stuck, s.loose = (
            set(),
            {},
            set(),
        )  # broken wires, thermometers that show the same, thermometers that hang in the room
        s.C = {c: s.room() + 3.0 for c in CAB}
        s.most = dict.fromkeys(CAB, -99.0)
        s.log, s.still = [], None  # (s, warning), since when nothing new begins
        s.t0 = s.t
        s.start()

    def put(s, **r):
        s.mem[r['machine']] = json.loads(json.dumps(r))
        s.lines.append(r)

    def start(s):
        s.a = s.made('line', s.read, s, s.rows, lambda: s.t)

    def room(s):
        return s.warm + s.swing * math.sin(2 * math.pi * (s.t / DAY - 0.4))

    def read(s, r):
        c = r['cabinet']
        if c in s.wire:
            return degrees(volts(-60.0), 5000.0)
        return s.stuck.get(c, degrees(volts(s.room() if c == 'room' or c in s.loose else s.C[c]), 5000.0))

    def go(s, days, until=lambda s: False, step=300.0):
        end, n = s.t + days * DAY, 0
        while s.t < end and not until(s):
            s.t += step
            n += 1
            busy = s.t / 3600 % 24 >= 6 and s.t / 3600 % 24 < 22 and s.still is None
            for c, (loss, wall, _) in CAB.items():
                w = loss * s.share * (1.0 if busy else 0.4)
                g = wall + s.fans[c] * s.air[c] * 0.34
                s.C[c] += (s.room() + w / g - s.C[c]) * (1 - math.exp(-g * step / MASS))
                s.most[c] = max(s.most[c], s.C[c])
            s.a.tick()
            if s.a.blocked():
                s.still = s.still or s.t
            else:
                s.still = None
            for r in s.a.view() if n % 5 == 1 else ():
                k = r['name'], (
                    r['text'][:60]
                    if 'days ago' in r['text']
                    else ''.join(x for x in r['text'] if not x.isdigit())[:120]
                )
                if not any(k == q for _, q in s.log[-12:]):
                    s.log.append((s.t - s.t0, k))
                if not s.lazy:
                    [s.a.accept(CLEAN, r['name']) for q in r['ask'] if q['order'] == CLEAN and 'days ago' in r['text']]
        return s

    def said(s, word, since=0.0):
        """h after `since` when the page said this first. None: never."""
        return next(((t - since) / 3600 for t, (_, w) in s.log if word in w and t >= since), None)


def wrong(good, text):
    if not good:
        yield text


def scenes(made=Air):
    """Plays them and gives what went wrong, one after the other."""
    late = lambda h, most: h is None or h > most

    w = World(made).go(33, step=900.0)
    yield from wrong(w.still is None and not w.a.blocked(), 'everything is well and the line stands')
    yield from wrong(
        not [k for _, k in w.log if 'days ago' not in k[1]], f'everything is well and the page says: {w.log[:3]}'
    )
    yield from wrong(
        len({k[0] for _, k in w.log}) == 3 and all(29.9 < t / DAY < 31 for t, _ in w.log),
        f'the mats are not asked for after 30 days: {w.log}',
    )
    w = World(made).go(62, step=900.0)
    yield from wrong(all(q['times'] == 2 for q in w.a.q.values()), 'the mats are not counted')
    yield from wrong(len(w.lines) < 60, f'{len(w.lines)} lines on the disk in 62 days')
    w.lazy = True
    w.go(30, step=900.0)
    yield from wrong(
        sum('Put in new ones' in r['text'] for r in w.a.view()) == 3, 'nobody asks for new mats the third time'
    )

    for c in CAB:  # a dead fan in each cabinet, in an ordinary room
        w = World(made).go(2)
        w.fans[c] -= 1
        t = w.t - w.t0
        w.go(2, lambda w: w.said('warmer than the room', t) is not None)
        yield from wrong(not late(w.said('warmer than the room', t), 24), f'{c}: a dead fan is not noticed in a day')
        yield from wrong(w.still is None, f'{c}: a dead fan in a cool room stops the line')
    w = World(made, share=0.6).go(9)  # less heat than calculated: the week after the cleaning has shown how much
    for c in CAB:
        w.a.accept(CLEAN, c)
    w.go(9)
    yield from wrong(not [k for _, k in w.log], f'a line with less heat, and the page says {w.log[:2]}')
    w.fans['power'], t = 2, w.t - w.t0
    w.go(2)
    yield from wrong(
        not late(w.said('warmer than the room', t), 24),
        'a dead fan is not noticed when the line makes less heat than calculated',
    )
    w = World(made, warm=26.0, lazy=True).go(1)
    w.air['power'] = FULL - 1.5
    w.go(2)
    yield from wrong(not late(w.said('warmer than the room'), 48), 'a full mat is not noticed')

    w = World(made, warm=33.0, swing=0.0).go(0.5)  # so warm may the hall be with new mats
    yield from wrong(w.still is None, 'the line stands in a hall of 33 °C with good fans and new mats')
    w = World(made, warm=30.0, swing=0.0).go(0.3)  # the hottest room of the plan
    yield from wrong(w.still is None, 'the line stands in the hottest room with good fans and new mats')
    w.t0, w.log = w.t, []
    w.fans['D1'], w.warm = (
        1,
        32.0,
    )  # at 30 °C a dead fan alone does not stop the line any more, D1 has less heat without N18
    w.go(0.3, lambda w: w.still, 30.0)
    yield from wrong(w.still and w.C['D1'] < 40.0, f"a dead fan in a hot room: {w.C['D1']:.1f} C at the stop")
    t = w.t
    w.go(0.002, step=60.0)
    yield from wrong(
        w.a.accept(GO, 'D1') and w.a.accept(GO, 'power') and w.a.blocked(), 'somebody lets it go on while it is hot'
    )
    w.fans['D1'], w.warm = 2, 22.0
    w.go(1)
    yield from wrong(w.C['D1'] < 35 and w.a.blocked(), 'it goes on by itself when it is cool again')
    w.start()
    w.go(0.1)
    yield from wrong(w.a.blocked(), 'a new start of the program forgets the stop')
    yield from wrong(
        not w.a.accept(GO, 'D1') and not w.a.blocked(),
        'it does not go on when it is cool and somebody has pressed the button',
    )

    w = World(made, warm=26.0).go(0.3)
    for c in CAB:
        w.fans[c] = 0  # one fuse feeds all of them
    w.t0, w.log = w.t, []
    w.go(0.2, lambda w: w.still, 15.0)
    w.go(0.01, step=15.0)
    yield from wrong(w.still and w.C['power'] < 42.5, f"all fans stand: {w.C['power']:.1f} C at the stop")
    yield from wrong('fuse of the fans' in w.a.blocked(), 'all fans stand, and nobody speaks of their fuse')

    w = World(made, warm=34.0, swing=0.0).go(0.4)
    yield from wrong(
        w.said('the room has') is not None or 'the room has' in ' '.join(r['text'] for r in w.a.view()),
        'a hot room, and the page speaks of mats',
    )

    w = World(made).go(2)  # a broken wire
    w.wire.add('D2')
    t = w.t - w.t0
    w.go(0.9)
    yield from wrong(not late(w.said('says nothing', t), 0.1), 'a broken wire is not noticed at once')
    yield from wrong(w.still is None, 'a broken wire stops the line at once')
    w.go(0.2)
    yield from wrong(
        w.still is not None and not w.a.accept(LOOK, 'D2'), 'after a day with a broken wire the line goes on'
    )
    w.go(0.1)
    yield from wrong(w.still is None, 'somebody has looked at the fans, and the line stands')
    w.start()
    w.go(1.0)
    yield from wrong(w.still is not None, 'a new start of the program gives a broken wire another day')
    w.wire.clear()
    w.go(0.1)
    yield from wrong(w.still is None and not w.a.view(), 'the wire is whole again, and the page still speaks of it')

    w = World(made).go(1)  # stuck
    w.stuck['power'] = 27.3
    t = w.t - w.t0
    w.go(1.3)
    yield from wrong(not late(w.said('has shown the same', t), 26), 'a stuck thermometer is not noticed in a day')
    w = World(made).go(1)
    w.loose.add('D1')
    t = w.t - w.t0
    w.go(1.3)
    yield from wrong(
        not late(w.said('only the warmth of the room', t), 26),
        'a thermometer that has fallen out is not noticed in a day',
    )
    w = World(made).go(1)
    w.wire.add('room')
    t = w.t - w.t0
    w.go(1.5)
    yield from wrong(not late(w.said('thermometer of the room', t), 0.1), 'nobody misses the temperature of the room')
    yield from wrong(w.still is None, 'without the temperature of the room the line stands')


def cells_talk(made=Air):
    """The gauge cell reads the cells cabinet and the room, the others hear of it. Then its program ends."""
    import tempfile

    bad, t, T = [], [1.8e9], {'Cells cabinet thermometer': 30.0, 'Cabinet thermometer': 28.0, 'Part thermometer': 22.0}
    with tempfile.TemporaryDirectory() as d:
        A = {
            c: made(c, lambda r: T[r['reads']], None, None, lambda: t[0], d)
            for c in ('Motors', 'Mill', 'Lathe', 'Gauge')
        }

        def go(sec, only=tuple(A), step=75.0):
            for _ in range(int(sec / step)):
                t[0] += step
                [A[c].tick() for c in only]

        go(600)
        if any(a.view() or a.blocked() for a in A.values()):
            bad.append(f'all is well, and a cell says {[a.view() for a in A.values()]}')
        T['Cells cabinet thermometer'] = 39.5
        go(900)
        if not all(a.blocked() for a in A.values()):
            bad.append('the cells cabinet is too hot, and a cell goes on')
        T['Cells cabinet thermometer'] = 30.0
        go(900)
        [a.accept(GO, 'cells cabinet') for a in A.values()]
        T['Cabinet thermometer'] = 60.0
        go(900, ['Lathe'])
        if not A['Lathe'].blocked():
            bad.append('the cabinet of the lathe is too hot, and the lathe goes on')
        T['Cabinet thermometer'] = 28.0
        go(900, ['Mill', 'Motors'])
        if not any('does not say' in r['text'] for r in A['Mill'].view()) or A['Mill'].blocked():
            bad.append('the program of the gauge cell has ended, and nobody notices')
        go(DAY + 1800, ['Mill', 'Motors'], 1200.0)
        if not A['Mill'].blocked():
            bad.append('a day without the temperature of the cells cabinet, and the mill goes on')
    return bad


def test():
    bad = []
    for x, v in (
        (25.0, 2374.0),
        (40.0, 1671.0),
    ):  # by hand: 10 and 5.30 kOhm beside the 94 kOhm of the input, under 10 kOhm
        if abs(volts(x) - v) > 5:
            bad.append(f'{x} C should give about {v} mV and gives {volts(x):.0f}')
    bad += [
        f'{x} C reads {degrees(volts(x), 5000)}'
        for x in range(-15, 81, 5)
        if abs((degrees(volts(x), 5000) or 0) - x) > 0.01
    ]
    bad += [f'{x} C reads otherwise at 4.8 V' for x in (0, 40) if abs(degrees(volts(x, 4800.0), 4800.0) - x) > 0.01]
    bad += [f'{name} gives {degrees(*q)}' for name, q in (('a broken wire', (volts(-99.0), 5000.0)), ('a short', (0.0, 5000.0)), ('no 5 V', (0.0, 0.0)), ('24 V on the wire', (6600.0, 5000.0)), ('a blown fuse', (1700.0, 900.0))) if degrees(*q) is not None]  # fmt: skip
    bad += [*scenes()] + cells_talk()

    # planted: each has to be noticed
    def broken(**more):
        return type('Broken', (Air,), more)

    never = lambda *a: ''
    P = {
        'the stop stops nothing': dict(blocked=lambda s: ''),
        'the stop ends by itself': dict(tick=lambda s: (Air.tick(s), [q.update(held=False) for c, q in s.q.items() if (s.T.get(c) or 99) < 35])),
        'the stop is not kept': dict(keep=lambda s: None),
        'the button works in the heat': dict(may=lambda s, a, c: '' if c in s.q else 'no'),
        'the button does nothing': dict(accept=lambda s, a, c: ''),
        'nobody compares with the room': dict(over=lambda s, c: None),
        'a door in winter counts as a dead fan': dict(warned=lambda s, c, now: 'warmer than the room' if (s.over(c) or 0) > 3 else ''),
        'a broken wire is not noticed': dict(mute=never),
        'a broken wire may stay for ever': dict(blocked=lambda s: Air.blocked(s) if s.first() else ''),
        'a stuck thermometer is not noticed': dict(day=lambda s, c: []),
        'the mats are forgotten': dict(due=lambda s, c, now: False),
        'the mats each day': dict(due=lambda s, c, now: now - s.q[c]['clean'] > DAY),
        'the quiet week is not learned': dict(most=lambda s, c: float(s.rows[c]['rise_K'])),
        'a hot room counts as a full mat': dict(cause=lambda s, c: 'clean the mats'),
        'the fuse of all fans is not named': dict(cause=lambda s, c: Air.cause(s, c).replace('fuse of the fans', 'mats')),
    }  # fmt: skip
    Q = {
        'the others hear nothing': dict(hear=lambda s, now: {}),
        'an old message counts': dict(hear=lambda s, now: getattr(s, 'was', {}) | (setattr(s, 'was', getattr(s, 'was', {}) | Air.hear(s, now)) or {})),
    }  # fmt: skip
    warm = lambda c, **v: [dict(r, **(v if r['cabinet'] == c else {})) for r in table()]
    missed = [k for k, v in P.items() if not next(scenes(broken(**v)), '')] + [
        k for k, v in Q.items() if not cells_talk(broken(**v))
    ]
    for k, rows in {
        'a stop at 45 °C': warm('power', stop_C='45'),
        'a stop at 37 °C': warm('power', stop_C='37', warn_C='36'),
        'a warning at 20 K over the room': warm('D1', rise_K='20'),
    }.items():
        if not next(scenes(lambda who, read, j, _, clock, rows=rows: Air(who, read, j, rows, clock)), ''):
            missed.append(k)
    bad += [f'planted and not noticed: {k}' for k in missed]
    print(*bad, sep='\n', end='\n' * bool(bad))
    print(
        f'air.py: {len(CAB)} cabinets and four cells played, planted {len(P) + len(Q) + 3 - len(missed)} of {len(P) + len(Q) + 3} noticed, wrong {len(bad)}'
    )
    return bool(bad)


if __name__ == '__main__':
    if '--test' not in sys.argv:
        print(__doc__)
    sys.exit(test() if '--test' in sys.argv else 1)
