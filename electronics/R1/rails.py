"""Reads what hangs on the 59 machine rails today and lays every core on a pin of R1.
Input: design/Electrical/rails.csv, design/Control/address.csv and cores*.csv, wires*.csv of every machine. No program of design/ is used.
"""

import collections, csv, io, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
D = REPO / 'design'
OLD = ('DIO8', 'RL8', 'AI8', 'AO8')  # modules that R1 answers for
GONE = OLD + ('G12', 'G5')
FEED_A = 1.0  # a load above this current keeps its own bought terminal in the feed


STALE = []  # tables that differ from the saved ones, with --check


def save(name, head, rows):
    """Writes a table of this folder. With --check it only compares."""
    f = io.StringIO()
    csv.writer(f, lineterminator='\n').writerows([head, *rows])
    if '--check' not in sys.argv:
        (HERE / name).write_text(f.getvalue(), encoding='utf-8', newline='')
    elif (HERE / name).read_text(encoding='utf-8') != f.getvalue():
        STALE.append(name)


def rd(p):
    with open(p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


class Rail:
    def __init__(s, name):
        s.name = name
        s.modules = {}  # slot -> (kind, address, line)
        s.loads = []  # list of dicts, one for each device
        s.kept = []  # bought modules that stay
        s.feed = []  # loads that keep a bought feed terminal
        s.relay = []  # contacts for mains voltage that need a bought relay


def device(kind, name, wire, **k):
    return dict(kind=kind, device=name, wire=wire, amps=0.0, **k)


def read():
    adr = collections.defaultdict(list)
    for a in rd(D / 'Control/address.csv'):
        adr[a['rail']].append(a)
    out = []
    for r in rd(D / 'Electrical/rails.csv'):
        R = Rail(r['rail'])
        n = R.name
        p = f'Machines/N02/%s_{n[-1]}.csv' if n.startswith('N02') else f'Machines/{n}/%s.csv'
        for a in adr[n]:
            R.modules[int(a['slot'])] = (a['module'], int(a['address']), int(a['line']))
        amps = {w['wire']: float(w['amps'] or 0) for w in rd(D / (p % 'wires'))}
        rows = rd(D / (p % 'cores'))
        com = {}  # (slot, channel) -> supply that feeds the contact
        for c in rows:
            m = re.match(r'M(\d+):COM(\d+)$', c['rail_terminal'])
            if m:
                com[int(m[1]), int(m[2])] = c['device_terminal']
        dev = collections.OrderedDict()
        for c in rows:
            if c['device'] != 'on the rail':
                dev.setdefault((c['wire'], c['device']), []).append(c)
        kept = {}
        for slot, (kind, a, _) in R.modules.items():
            if kind not in OLD:
                kept[slot] = kind
        for c in rows:  # modules without an address of address.csv (network switch, bridge amplifier)
            if c['device'] == 'on the rail':
                m = re.match(r'M(\d+):\+$', c['rail_terminal'])
                if m and int(m[1]) not in R.modules:
                    kept[int(m[1])] = 'other'
        R.kept = sorted(kept.items())

        def old(t, R=R):  # M3:DI4 -> (slot, kind, sort, channel)
            m = re.match(r'M(\d+):(DI|DO|RL|AI|AO)(\d+)([+-]?)$', t)
            if not m or int(m[1]) not in R.modules or R.modules[int(m[1])][0] not in OLD:
                return None
            return int(m[1]), m[2], int(m[3]), m[4]

        for (w, d), cs in dev.items():
            e = device('field', d, w, cores=[], group=w)
            e['amps'] = amps.get(w, 0.0)
            for c in cs:
                e['cores'].append(dict(core=c['core'], end=c['device_terminal'], old=c['rail_terminal']))
            R.loads.append(e)
        inner = collections.OrderedDict()
        for c in rows:
            if c['device'] != 'on the rail':
                continue
            a, b = c['device_terminal'], c['rail_terminal']
            if re.match(r'(X1:|G\d+:|X:)', a) or re.match(r'(G\d+:|X:|mounting)', b) or b in ('12V', '5V'):
                continue
            ma, mb = re.match(r'M(\d+):', a), re.match(r'M(\d+):', b)
            if re.match(r'M\d+:(COM|GND|A|B|\+|-)', b) and c['wire'] == 'rail':
                continue  # supply and bus of the modules, see below
            nets = ('24L+', '24S+', '0V')
            for x, y in ((a, b), (b, a)):
                if x in nets or old(x):
                    e = inner.setdefault(
                        c['wire'], device('rail', 'on the rail ' + c['wire'], c['wire'], cores=[], group=c['wire'])
                    )
                    e['cores'].append(dict(core=c['core'], end=y, old=x))
        for (
            e
        ) in (
            inner.values()
        ):  # several wires from one point are joined at the far side, R1 has one pin for each net or signal
            e['amps'] = 0.6
            R.loads.append(e)
        R.com = com
        R.old = old
        out.append(R)
    return out


if __name__ == '__main__':
    n = collections.Counter()
    for R in read():
        n.update(k for k, _, _ in R.modules.values())
        print(R.name, R.modules, R.kept)
        for e in R.loads:
            if e['kind'] == 'rail':
                print('   ', e['device'], [(c['old'], c['end']) for c in e['cores']])
    print(n)
