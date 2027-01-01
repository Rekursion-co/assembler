"""Every mechanical part between the motor and the driven part, for every driven axis: linear unit or rail, screw, supports, coupling, belt, pulleys, rack, gearbox
and bearings, each with a part number and a source, or marked as made here. Checks the load on each against its rating. Writes Parts/mechanics.csv.
"""

import csv, json, math, pathlib, re, sys, collections as C
import slidein
from restage import SMALL
from rewrite import changed

sys.dont_write_bytecode = True
FRAME = {
    'CS-42': (42, 5),
    'CS-42S': (42, 5),
    'CS-42P': (42, 5),
    'CS-20H': (20, 5),
    'CS-57': (57, 8),
    'CS-57S': (57, 8),
    'A6-100W': (40, 8),
    'A6-400W': (60, 14),
}  # flange and shaft, mm
H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
g = 9.81
A, B, D = rd(H / 'Parts/drives_a.csv'), rd(H / 'Parts/drives_b.csv'), rd(H / 'Parts/drives_c.csv')
ENDS = {r['family']: r for r in rd(H / 'Parts/unit_ends.csv')}
PINION = {
    r['part_number']: (
        2000 * float(r['bending_Nm']) / (float(r['module']) * int(r['teeth'])),
        2000 * float(r['flank_Nm']) / (float(r['module']) * int(r['teeth'])),
        r['source_url'],
    )
    for r in rd(H / 'inputs/pinions.csv')
}  # part number: force in N at the pitch circle that the tooth root and the tooth flank take, page of the maker
HARD = 'CCLU-C2-C-1.0-20-B8-B-P8'  # hardened and ground
GEAR = {
    r['axis']: r['gearbox'] for r in rd(H / 'inputs/gear_play.csv')
}  # small gearbox of the rack drives, by the play that the axis may have
LAST = {r['part_number']: r for r in rd(H / 'Parts/last_parts.csv')}
CAT = {r['part_number']: r for r in A + B + D + list(LAST.values())}
KHK = 'https://catalog.khkgears.us/item/racks/steel-racks-sr/sr1-500'
PIN = 'https://www.khkgears.us/catalog/product/SSA1-20J8'
BELTR = CAT['GBN[length]3GT-90']
# The shop answers 404 when the last part of an address is missing. Low-cost parts of Build32. Prices are in prices.csv. JLCMC sells its own copies of the HIWIN, MISUMI and KHK sizes: check one of each before ordering the rest.
JL = 'https://jlcmc.com/product/s/'
SO = 'https://www.stepperonline.co.uk/'
LOW = {
    'CBTH-AH1-S3M100-20': JL + 'C03/CBTH/timing-belt-pulley-high-torque-arc-teeth-s3m-3-0',
    'CDTC-P1-S3M-100': JL + 'C02/CDTC/timing-belts-s2m-2-0-s3m-3-0-s5m-5-0-s8m-8-0',
    'CDTD-P2-B-S3M-100': JL + 'C02/CDTD/open-ended-timing-belt',
    'CXJH-C-D19': JL + 'C01/CXJH/economical-beam-coupling-screw-fixed-screw-clamping',
    'BPGF-C5-08-5': JL
    + 'B04/BPGF-C5-08/grinding-ball-screw-shaft-diameter-8mm-lead-1-2-2-5-4-5-8-10-12mm-economical-type',
    'BPGF-C5-08-10': JL
    + 'B04/BPGF-C5-08/grinding-ball-screw-shaft-diameter-8mm-lead-1-2-2-5-4-5-8-10-12mm-economical-type',
    'BPGF-C5-10-10': JL + 'B04/BPGF-C5-10/grinding-ball-screw-shaft-diameter-10mm-lead-2-4-10-15-20mm-economical-type',
    'BSHD-C7-8-2': JL + 'B04/BSHD-C7-8/rolled-ball-screw-shaft-diameter-8mm-lead-1-2-2-5mm-economical-type',
    'BCUC-706-DF': JL + 'C15/BCUC/angular-contact-ball-bearing-for-small-screw-support-db-df-paired-type',
    'BCUC-708-DB': JL + 'C15/BCUC/angular-contact-ball-bearing-for-small-screw-support-db-df-paired-type',
    '606ZZ': JL + 'C15/BCTA/miniature-deep-groove-ball-bearing',
    'CALB-C2-JQ-1.0-500-GA': JL + 'C06/CALB/straight-rack',
    'CCLD-S1W-DF-1.0-20-B10-B10': JL + 'C06/CCLD/standard-spur-gear-pressure-angle-20-module-1',
    'MGN': 'https://robotdigg.com/product/766',
    'MGL17': 'https://www.stepperonline.co.uk/mgl-series-planetary-gearbox-gear-ratio-5-1-backlash-30arc-min-for-5mm-shaft-standard-nema-17-stepper-motor-mgl17-g5.html',
    'EG17': 'https://www.omc-stepperonline.com/nema-17-eg-series-planetary-gearbox',
    'EG23': 'https://www.omc-stepperonline.com/nema-23-eg-series-planetary-gearbox',
    'TG40': SO + '40mm-tg-series-planetary-gearbox',
    'ABR42': 'https://www.anaheimautomation.com',
    'HHT-14-50-III-D14': 'https://www.omc-stepperonline.com/hht-series-harmonic-drive-gearbox-70mm-ratio-50-1-backlash-20arcsec-14mm-input-diameter-hht-14-50-iii-d14',
    'AB60': SO,
}
src = lambda pn: CAT[pn]['source_url'] if pn in CAT else next((u for k, u in LOW.items() if pn.startswith(k)), '')
LENG = sorted(
    {int(v) for v in re.findall(r'\b(\d{3})\b', BELTR['note'].split('listed')[1].split('Teeth')[0]) if int(v) % 3 == 0}
)
# guides of the belt driven axes that need no stage search: axis: item, [(driven group, base group, group that holds the carriages, carriage centres, facing axis, rail, spacing of a pair, ratio, rail length, where)]
GUIDES = {
    'N17/X1': (
        'Roof servo guide',
        [
            (
                'stage',
                'fixed',
                'stage',
                [(686, 2190, 816), (686, 2290, 816)],
                2,
                'MGN15H',
                75.0,
                2.0,
                765,
                'on 19 mm bars under the roof, carriages at the inner end of the middle slide',
            ),
            (
                'arm',
                'stage',
                'arm',
                [(690, 2197, 787), (690, 2283, 787)],
                2,
                'MGN15H',
                75.0,
                1.0,
                755,
                'under both flanges of the middle slide, carriages at the inner end of the boom',
            ),
        ],
    ),
    'N18/X1': (
        'Motor guide-1',
        [
            (
                'cart',
                'fixed',
                'cart',
                [(976, 3138, 492), (976, 3268, 492)],
                2,
                'MGN12H',
                70.0,
                1.0,
                1540,
                'on a 19 mm bar on the sole plate, with the belt beside it',
            )
        ],
    ),
}
# further parts of an axis: item, role, maker, part number, quantity, detail, made here, note
EXTRA = {}  # stripping head, conveyors and feeders have their own drawings in Units/
MADE = [
    ('H-Turning/X1', 'Carriage', 'tool carriage', 1, 'steel block 24x40x40 on the crossed roller slide')
]  # pieces the study drew inside a bought unit that the real unit does not contain
PULL = 9 * 507 / 25.4
FAST = 99.0  # 3 mm GT belt, 9 mm wide: recommended working tension below 300 rpm (SDP/SI data sheet, https://fab.cba.mit.edu/classes/865.21/topics/mechanical_design/reference/BeltTensileProperties.pdf), and a cautious value for faster pulleys


def closed(across):
    """Closed 3GT belt, 9 mm, for two 20 tooth pulleys at about this centre distance: length and the distance it gives."""
    v = min((v for v in LENG if (v - 60) / 2 > across - 1), key=lambda v: abs((v - 60) / 2 - across))
    return v, (v - 60) / 2


def main():
    S = C.defaultdict(list)
    [S[r['axis']].append(r) for r in rd(H / 'data/stages.csv')]
    MS = {(r['axis'], r['item']): r for r in rd(H / 'data/motor_space.csv')}
    out = []
    miss = []

    def add(x, it, role, maker, pn, qty, detail, load='', rating='', url='', made='', note=''):
        out.append(
            dict(
                machine=x['machine'],
                axis=x['axis'],
                item=it,
                role=role,
                maker=maker,
                part_number=pn,
                quantity=qty,
                detail=detail,
                load=load if load == '' else round(load, 2),
                rating=rating if rating == '' else round(rating, 2),
                safety='' if load == '' or rating == '' or not load else round(rating / load, 1),
                source_url=url,
                made_here=made,
                note=note,
            )
        )
        if not pn and not made:
            miss.append((x['axis'], it, role))

    def pulley(x, it, bore, qty=1, d=''):
        add(
            x,
            it,
            'pulley',
            'JLCMC',
            f'CBTH-AH1-S3M100-20-d{bore:g}',
            qty,
            '20 teeth, S3M, 10 mm belt, ' + (d or f'{bore:g} mm bore'),
            url=src('CBTH-AH1-S3M100-20'),
        )

    def screws(x, it, D):
        for pn, n in D.items():
            add(x, it, 'small part', 'any maker', pn, n, 'standard part of the motor end')

    def stub(x, it, T, sh, size):
        """The shaft of the unit ends deep in its housing: a coupling and a short shaft in two bearings of its own carry the pulley."""
        couple(x, it, T, 8, sh, 'pulley shaft')
        add(x, it, 'pulley shaft', 'made here', '', 1, 'ground rod 8 h6, about 50 mm', made='yes')
        add(x, it, 'bearing sleeve', 'made here', '', 1, 'aluminium, turned, glued into the motor plate', made='yes')
        F = 1.5 * T / 0.00955  # both strands: the pull of the torque and half as much again to keep the belt tight
        a, d = (
            (9.0, 14.0 - 5.3) if size == 'KK60' else (5.0, 14.0 - 5.3)
        )  # between the bearings, from the outer one to the belt
        add(
            x,
            it,
            'pulley bearing',
            'any maker',
            '688ZZ',
            2,
            '8x16x5 mm, for the pulley shaft',
            F * (a + d) / a,
            590.0,
            note='static rating of the size, as printed by several makers',
        )
        screws(x, it, {'screw M4x10 ISO 4762' if size == 'KK60' else 'screw M3x10 ISO 4762': 4})

    def folded(x, it, T, d1, d2, across, stub=False):
        pulley(x, it, d1, 1, f'{d1:g} mm bore, on the motor')
        b = max(d2, 5)
        pulley(x, it, b, 1, f'{b:g} mm bore, on ' + ('the pulley shaft' if stub else 'the screw'))
        L, c = closed(across)
        pull = 2 * T / 0.0191
        if d2 < 5:
            add(x, it, 'reducing bush', 'made here', '', 1, f'steel bush {d2:g} to 5 mm, slit', made='yes')
        add(
            x,
            it,
            'belt',
            'JLCMC',
            f'CDTC-P1-S3M-100-{L}',
            1,
            f'closed, S3M, 10 mm wide, centre distance {c:g} mm, the model has {across:.1f} mm',
            pull,
            FAST,
            src('CDTC-P1-S3M-100'),
            note='11 N per mm of width is a cautious value for a pulley at motor speed; the data sheet gives 20 N per mm below 300 rpm',
        )
        add(
            x,
            it,
            'motor plate',
            'made here',
            '',
            1,
            '8 mm aluminium plate, holes for the motor are slots to tension the belt',
            made='yes',
        )
        add(x, it, 'belt cover', 'made here', '', 1, 'PETG, printed, one screw in the middle', made='yes')
        screws(x, it, {'screw M3x25 ISO 10642': 1, 'screw M3x12 ISO 4762' if d1 < 6 else 'screw M5x16 ISO 4762': 4})
        if abs(c - across) > 3:
            miss.append((x['axis'], it, f'belt: {across:.1f} mm wanted, {c:g} mm possible'))

    def couple(x, it, T, d1, d2, first='motor shaft', long=False):
        """Zero-backlash coupling: 19 mm size up to 1 Nm, 25 mm size above; the smallest bore sold is 4 or 5 mm."""
        big = T > 0.66 or max(d1, d2) > 8 or long  # long: the two shafts end 9 mm apart
        low_ = 5 if big else 4
        d = max(d2, low_)
        add(
            x,
            it,
            'coupling',
            'JLCMC',
            f"CXJH-C-{'D25' if big else 'D19'}-d{min(d1, d):g}-e{max(d1, d):g}",
            1,
            f'{first} {d1:g} mm to screw {d2:g} mm' + (', at least 28 mm long' if long else ''),
            T,
            2.0 if big else 1.0,
            src('CXJH-C-D19'),
        )
        if d2 < low_:
            add(x, it, 'reducing bush', 'made here', '', 1, f'steel bush {d2:g} to {low_} mm, slit', made='yes')

    SOL = {(r['axis'], r['item']): r for r in json.loads((H / 'data/stages.json').read_text())}

    def across_(a, it):
        r = SOL[a, it]
        k = r['_k']
        B = {v['role']: v for v in r['_solids']}
        mid = lambda v: [(p + q) / 2 for p, q in zip(v['lo'], v['hi'])]
        u, m_ = mid(B.get('unit') or B['screw line']), mid(B['motor'])
        return max(abs(u[i] - m_[i]) for i in range(3) if i != k)

    from stages import BACKED

    UNITS = {
        (e['machine'], e['item']) for e in slidein.units() if any(slidein.is_motor(b['name']) for b in e['boxes'])
    }  # everything after the gearbox is drawn there and counted from its own list
    import moments

    GEO = json.loads((H / 'data/source.json').read_text())
    for x in rd(H / 'data/axes.csv'):
        if x['type'] in ('passive', 'hand', 'solenoid', ''):
            continue
        for it, role, maker, pn, qty, detail, made, note in EXTRA.get(x['axis'], ()):
            add(x, it, role, maker, pn, qty, detail, url=src(pn), made=made, note=note)
        if x['axis'] in GUIDES:
            it, L_ = GUIDES[x['axis']]
            for n_, (h, base, frame, P, face, rail, sp, ratio, lng, where) in enumerate(L_, 1):
                ld = moments.loads(GEO[x['machine']], x['machine'], h, base, frame, 'xyz'.index(x['dir']), ratio)
                u = max(
                    moments.use(
                        ld,
                        float(x['force_N'] or 0),
                        [moments.np.array(p, float) for p in P],
                        i,
                        face,
                        'xyz'.index(x['dir']),
                        moments.rating('', rail),
                        sp,
                    )[0]
                    for i in range(len(P))
                )
                w = re.match(r'MGN(\d+)', rail)[1]
                t_ = f'stage {n_}: ' if len(L_) > 1 else ''
                add(
                    x,
                    it,
                    'rail',
                    'any, HIWIN size',
                    f'MGN{w} rail {lng} mm',
                    len(P),
                    f'{t_}{lng} mm, {where}',
                    url=src('MGN15H'),
                )
                add(
                    x,
                    it,
                    'carriage',
                    'any, HIWIN size',
                    rail + ' carriage',
                    2 * len(P),
                    t_ + 'two on each rail',
                    round(u * 100, 1),
                    100.0,
                    src('MGN15H') or src(rail),
                    note='load and rating in percent of the static moment rating, all recorded poses',
                )
                add(
                    x,
                    it,
                    'rail bar',
                    'made here',
                    '',
                    len(P),
                    t_ + ('19 mm aluminium bar' if n_ == 1 else 'grooves in the slide itself'),
                    made='yes',
                )
            if len(L_) > 1:
                add(
                    x,
                    it,
                    'idler pulley',
                    'made here',
                    'CBTH-AH1-S3M100-20-d8 + 2x MR85ZZ',
                    2,
                    'stage 2: 20 teeth, on 5 mm pins in the brackets at both ends of the middle slide',
                    url=src('CBTH-AH1-S3M100-20'),
                )
                add(
                    x,
                    it,
                    'belt',
                    'JLCMC',
                    'CDTD-P2-B-S3M-100',
                    1,
                    'stage 2: loop round the middle slide, clamped to the roof on one run and to the boom on the other',
                    2 * (float(x['force_N'] or 0) + 0.15 * 9.81 * float(x['moved_kg'] or 0) / 5 + 2),
                    PULL,
                    src('CDTD-P2-B-S3M-100'),
                )
                add(x, it, 'belt clamps', 'made here', '', 2, 'toothed aluminium clamps', made='yes')
        if x['motor'].startswith('Actuonix'):
            for it in x['items'].split(', '):
                add(
                    x,
                    it,
                    'whole actuator',
                    'Actuonix',
                    x['motor'],
                    int(x['motors']) if len(x['items'].split(', ')) == 1 else 1,
                    'screw, guide and motor in one',
                    float(x['force_N'] or 0) or '',
                    '',
                    'https://www.actuonix.com',
                    note='sized in axes.csv, margin ' + (x['torque_SF'] or '-'),
                )
                if x['motor'].endswith('-P'):
                    add(
                        x,
                        it,
                        'control board',
                        'Actuonix',
                        'LAC',
                        1,
                        '4 to 20 mA setpoint on X6 pin 4, 12 V on pin 2, actuator on X2',
                        url='https://www.actuonix.com/lac',
                        note='sits beside the actuator. The position signal is the wiper of its potentiometer, X2 pin 4 against pin 1',
                    )
            continue
        if x['type'] == 'oven fan':
            continue  # Units/feeds.pdf
        if x['type'] == 'vendor' or x['type'] == 'gear':
            add(x, x['items'], 'whole drive', '', x['motor'], 1, 'part of the bought unit, see purchased.csv')
            continue
        T = float(x['peak_Nm'] or x['torque_Nm'] or 0)
        f, ms = FRAME[x['motor']]
        if x['axis'] in S:
            for s in S[x['axis']]:
                it = s['item']
                mo = s['motor']
                ms_ = FRAME.get(mo, (42, 5))[1]
                load = float(s['load_N'] or 0)
                fold = 'folded' in s['arrangement']
                mb = [float(v) for v in s['motor_box'].split('x')] if s['motor_box'] else [0]
                if s['part_number']:
                    fam = re.sub(r' lead.*', '', s['unit'])
                    e = ENDS.get(fam) or ENDS.get(fam + ' A') or {}
                    sh = float(e.get('shaft_dia_mm') or 0)
                    row = next(r for r in rd(H / 'Parts/kits.csv') if r['name'] == s['unit'].strip())
                    add(
                        x,
                        it,
                        'linear unit',
                        s['maker'],
                        s['part_number'],
                        1,
                        f"{s['rail_mm']} mm rail, {s['unit_stroke']} mm stroke, {s['lead']} mm lead",
                        load,
                        float(row['C_N']),
                        s['source_url'],
                    )
                    pl = e.get('motor_plate', '')
                    if fold:
                        stub(x, it, T, sh or 5, fam)
                        folded(x, it, T, ms_, 8, across_(x['axis'], it), True)
                    else:
                        if pl and (min(mb) < 45 or fam.startswith('KK')):
                            add(
                                x,
                                it,
                                'motor plate',
                                s['maker'],
                                f'flange for a {f} mm step motor, comes with the unit',
                                0,
                                'name this flange in the order',
                                url=e.get('source_url', ''),
                            )
                        else:
                            add(
                                x,
                                it,
                                'motor plate',
                                'made here',
                                '',
                                1,
                                f'10 mm aluminium plate, {f} mm motor flange to the end of the unit',
                                made='yes',
                            )
                        couple(x, it, T, ms_, sh or 5, long=fam == 'KK60')
                    continue
                rail = s['rail'].split(' rail travels')[0]
                if rail:
                    n = rail.split()[0]
                    q = 2 if 'pair' in rail else 1
                    w = re.match(r'MGN(\d+)', n)[1]
                    L = math.ceil(float(s['rail_mm']))
                    add(
                        x,
                        it,
                        'rail',
                        'any, HIWIN size',
                        f'MGN{w} rail {L} mm',
                        1,
                        f'{L} mm',
                        url=src(n if n != 'MGN5C' else 'MGN5C-O') or src('MGN12H'),
                    )
                    add(
                        x,
                        it,
                        'carriage',
                        'any, HIWIN size',
                        n + ' carriage',
                        q,
                        'two on one plate' if q == 2 else '',
                        url=src(n) or src('MGN12H'),
                        note='tilting moments: Stages/moments.csv',
                    )
                    add(
                        x,
                        it,
                        'rail bar',
                        'made here',
                        '',
                        1,
                        ('8 mm drawn steel flat behind the rail' if L > 300 else '8 mm aluminium bar behind the rail'),
                        made='yes',
                    )
                if s['unit'].endswith('screw'):
                    pn, sup, fr, j, Cd, sq, Cb = {
                        '8 x 5': ('BPGF-C5-08-5', 'BCUC-706-DF', '606ZZ', 6, 1850, 31, 1440),
                        '8 x 10': ('BPGF-C5-08-10', 'BCUC-706-DF', '606ZZ', 6, 2200, 31, 1440),
                        '8 x 2': ('BSHD-C7-8-2', 'BCUC-706-DF', '606ZZ', 6, 2177, 28, 1440),
                        '10 x 10': ('BPGF-C5-10-10', 'BCUC-708-DB', 'BCUC-708-DB', 8, 3300, 40, 3320),
                    }[s['line']]
                    tip = (
                        5 if j == 6 else 6
                    )  # the end is thinner than the core of the fine thread, so that the nut passes over it
                    two = any(
                        v['role'] == 'free block' for v in SOL[x['axis'], it]['_solids']
                    )  # bought supports are 42 mm wide, the screw line has 28 to 40 mm
                    add(
                        x,
                        it,
                        'ball screw and nut',
                        'JLCMC',
                        pn,
                        1,
                        f"ordered cut for {s['stroke']} mm of travel, ends turned and ground after Stages/ball_screws.pdf",
                        load,
                        Cd,
                        src(pn),
                        note='rating of the same size from TBI and MISUMI, the maker prints none',
                    )
                    add(
                        x,
                        it,
                        'screw bearing',
                        'JLCMC',
                        sup,
                        2,
                        f"matched pair, {'back to back' if sup.endswith('DB') else 'face to face'} on the {j} mm journal at the motor",
                        load,
                        Cb,
                        src(sup),
                        note='rating with axial load only: C / 1.47 for the 15 degree bearing',
                    )
                    add(
                        x,
                        it,
                        'bearing block',
                        'made here',
                        '',
                        1 + two,
                        f'aluminium {sq}x{sq}x20 mm at the motor'
                        + (
                            f', {sq}x{sq}x10 mm at the free end'
                            if two
                            else '; the short screw needs none at its free end'
                        ),
                        made='yes',
                        note='the motor plate or the coupling housing closes the pocket and holds the outer rings',
                    )
                    if two:
                        add(x, it, 'free screw bearing', 'JLCMC', fr, 1, f'{j} mm journal', url=src(fr))
                        screws(x, it, {f'retaining ring {j} DIN 471': 1})
                    screws(x, it, {f"nut {'M6x0.75' if j == 6 else 'M8x1'} DIN 934": 1})
                    if fold:
                        folded(x, it, T, ms_, tip, across_(x['axis'], it))
                        screws(x, it, {'screw M3x10 ISO 4762': 4})
                    else:
                        couple(x, it, T, ms_, tip)
                        screws(x, it, {'screw M3x10 ISO 10642': 4, 'screw M3x8 ISO 4762': 4})
                        add(x, it, 'centring ring', 'made here', '', 1, 'aluminium, 22 H7 for the motor', made='yes')
                        add(
                            x,
                            it,
                            'motor plate',
                            'made here',
                            '',
                            1,
                            'aluminium housing round the coupling, 40 mm long',
                            made='yes',
                        )
                elif 'rack' in s['unit']:
                    ang = 'right-angle' in s['arrangement']
                    i = int(s['arrangement'].split(':')[0])
                    pn = (
                        f"ABR42-{i}-S2-P2, 8 mm bore"
                        if ang
                        else f'TG40-G{i}' if s['motor'][0] == 'A' else GEAR.get(x['axis'], f'EG17-G{i}')
                    )
                    small = pn.startswith(('EG17', 'MGL17'))
                    assert not small or pn.endswith(f'-G{i}'), (x['axis'], pn, i)
                    L = float(s['stroke']) + 24
                    (x['axis'], it) in BACKED and add(
                        x,
                        it,
                        'rail bar',
                        'made here',
                        '',
                        1,
                        'steel strip 6 mm behind the rack, screws every 60 mm',
                        made='yes',
                    )
                    add(
                        x,
                        it,
                        'rack',
                        'JLCMC',
                        'CALB-C2-JQ-1.0-500-GA',
                        1,
                        f'module 1, cut to {L:.0f} mm, own mounting holes',
                        load,
                        575.0,
                        src('CALB-C2-JQ-1.0-500-GA'),
                    )
                    hard = load > 0.9 * PINION['CCLD-S1W-DF-1.0-20-B10-B10'][1]
                    assert not hard or small and load < PINION[HARD][1], (x['axis'], load, pn)
                    pin = HARD if hard else 'CCLD-S1W-DF-1.0-20-B10-B10'
                    add(
                        x,
                        it,
                        'pinion',
                        'JLCMC',
                        pin,
                        1,
                        ('20 teeth hardened and ground, 8 mm bore' if hard else '20 teeth, 10 mm bore'),
                        load,
                        PINION[pin][0],
                        PINION[pin][2] if hard else src(pin),
                        note=(
                            'tooth flank rated 1.94 Nm (194 N). Only the teeth are hard. Cut the hub from 10 to 5 mm, thread M3 in the middle of the hub. It goes on the shaft of the gearbox (8 mm, 21.5 mm long, with a keyway) without a bush: teeth 3 to 11 mm from the gearbox so that they lie on the rack, hub outwards. Retaining compound, and the set screw M3x5 with its tip in the keyway. Grease it'
                            if hard
                            else 'tooth bending 5.75 Nm. The maker rates the soft tooth flank at 0.33 Nm (33 N) for continuous running: grease it, look at it every month'
                        ),
                    )
                    if small and not hard:
                        add(
                            x,
                            it,
                            'reducing bush',
                            'made here',
                            '',
                            1,
                            'steel bush 8 to 10 mm, slit',
                            made='yes',
                            note='shaft of the gearbox to the pinion. Glue with retaining compound. Drill it for the set screw of the pinion, which must reach the shaft',
                        )
                    if x['axis'] in SMALL:
                        add(
                            x,
                            it,
                            'gearhead ring',
                            'made here',
                            '',
                            1,
                            'aluminium 60x60x20 mm, bore 42.2 mm, slit',
                            made='yes',
                            note='between the round gearhead and the place drawn for a 60 mm one. Band or strap closes the slit',
                        )
                    add(
                        x,
                        it,
                        'gearbox',
                        'Newstart or similar' if ang else 'StepperOnline',
                        pn,
                        1,
                        f'{i}:1' + (', right-angle, 42 mm' if ang else ''),
                        T * i * 0.95,
                        {(5, 0): 9.0, (10, 0): 9.0, (5, 1): 12.0, (10, 1): 8.0}[i, ang],
                        src(pn),
                    )
                elif 'belt loop' in s['unit']:
                    add(
                        x,
                        it,
                        'idler pulley',
                        'made here',
                        'CBTH-AH1-S3M100-20-d8 + 2x MR85ZZ',
                        2,
                        '20 teeth, on 5 mm pins in the brackets',
                        url=src('CBTH-AH1-S3M100-20'),
                    )
                    screws(x, it, {'pin 5h6x24': 2, 'shim 5x8x0.5': 6})  # two beside the pulleys, four to set the belt
                    screws(x, it, {'set screw M4x8': 2, 'steel strip 10 x 1 mm, 20 mm': 2})  # in the belt clamps
                    add(
                        x,
                        it,
                        'belt',
                        'JLCMC',
                        'CDTD-P2-B-S3M-100',
                        1,
                        f"{2 * float(s['stroke']) + 200:.0f} mm, both ends in clamps. 50 N in each run: shims of 0 to 1 mm on the screws that go along the belt, between the idler bracket and its part, then one tooth less in the clamp",
                        load * 2,
                        PULL if float(x['stroke'] or 0) else FAST,
                        src('CDTD-P2-B-S3M-100'),
                    )
                    add(x, it, 'belt clamps', 'made here', '', 2, 'toothed aluminium clamps', made='yes')
            continue
        for it in x['items'].split(', '):
            gt = x['gearing']
            r = re.search(r'(\d+):1 gearbox', gt)
            ang = 'right-angle' in MS.get((x['axis'], it), {}).get('result', '')
            out_d = ms
            if 'strain wave' in gt:
                add(
                    x,
                    it,
                    'gearbox',
                    'StepperOnline',
                    'HHT-14-50-III-D14',
                    1,
                    '50:1 with output bearing, 70 mm across',
                    T * 50 * 0.7,
                    18.0,
                    src('HHT-14-50-III-D14'),
                    note='rating of size 14 at 50:1 from Harmonic Drive, confirm the output bearing',
                )
                add(x, it, 'motor adapter', 'made here', '', 1, '20 mm plate and a steel bush 14 to 8 mm', made='yes')
                out_d = 0
            elif r:
                i = int(r[1])
                size = '40' if f < 45 else '60'
                pn = (
                    (f'ABR42-{i}-S2-P2, {ms} mm bore' if f < 45 else f'ABR60-{i}-S2-P2, {ms} mm bore')
                    if ang
                    else (
                        f'EG17-G{i}'
                        if f == 42
                        else f'TG40-G{i}' if f == 40 else f'AB60-G{i}-D14' if f == 60 else f'EG23-G{i}-D8'
                    )
                )
                add(
                    x,
                    it,
                    'gearbox',
                    'Newstart or similar' if ang else 'StepperOnline',
                    pn,
                    1,
                    f"{i}:1{', right-angle' if ang else ''}",
                    T * i * 0.95,
                    {
                        ('40', 0): 9.0 if i < 20 else 14.0,
                        ('40', 1): 12.0 if i < 10 else 8.0,
                        ('60', 0): 44.0 if i < 10 else 28.0,
                        ('60', 1): 30.0,
                    }[size, int(ang)],
                    src(pn.split('-')[0]),
                    note='rating of the class, confirm in the quotation',
                )
                out_d = 10 if size == '40' else 14
            if (x['machine'], it) in UNITS:
                continue
            if 'rack module 2' in gt:
                add(
                    x,
                    it,
                    'rack and pinion',
                    'KHK',
                    'see order.csv',
                    1,
                    'module 2 rack and 25 tooth pinion',
                    note='already bought parts of N01',
                )
                continue
            if 'rack module 1' in gt:
                add(
                    x,
                    it,
                    'rack',
                    'JLCMC',
                    'CALB-C2-JQ-1.0-500-GA',
                    1,
                    f"cut to {float(x['stroke']) + 90:.0f} mm",
                    push := float(x['force_N'] or 0)
                    + 0.15 * 9.81 * float(x['moved_kg'] or 0)
                    + float(x['moved_kg'] or 0) * 2,
                    575.0,
                    src('CALB-C2-JQ-1.0-500-GA'),
                )
                assert push < 0.9 * PINION['CCLD-S1W-DF-1.0-20-B10-B10'][1], (x['axis'], push)
                add(
                    x,
                    it,
                    'pinion',
                    'JLCMC',
                    'CCLD-S1W-DF-1.0-20-B10-B10',
                    1,
                    '20 teeth, 10 mm bore',
                    push,
                    575.0,
                    src('CCLD-S1W-DF-1.0-20-B10-B10'),
                )
                add(
                    x,
                    it,
                    'reducing bush',
                    'made here',
                    '',
                    1,
                    'steel bush 8 to 10 mm, slit',
                    made='yes',
                    note='shaft of the gearbox to the pinion. Glue with retaining compound. Drill it for the set screw of the pinion, which must reach the shaft',
                )
                continue
            b = re.search(r'belt (\d+) mm/rev', gt)
            if b:
                mm = int(b[1])
                pull = T * (int(r[1]) if r else 1) * 0.9 / (mm / 6283.2)
                if x['machine'] == 'N01' and x['group'] == 'lift':
                    W_ = 9.81 * float(x['moved_kg'] or 0) + float(x['force_N'] or 0)
                    a_ = lambda *v, **k: add(x, it, *v, **k)
                    a_(
                        'gearbox',
                        'StepperOnline',
                        'NMRV040-15-B14',
                        1,
                        'worm gearbox 15:1 with an 18 mm shaft out of both sides',
                        T * 15 * 0.8,
                        40.0,
                        'https://www.stepperonline.co.uk/nmrv-worm-gearbox',
                        note='Worm of low efficiency: the load can still turn it back slowly, so two brakes hold it',
                    )
                    a_('line shaft', 'made here', '', 2, 'steel, 15 mm, 14 mm seat for the pulley', made='yes')
                    a_(
                        'coupling',
                        'JLCMC',
                        'CXHG-C-D40-d15-e18',
                        2,
                        'jaw coupling, gearbox to each line shaft',
                        T * 15 * 0.8,
                        60.0,
                        JL + 'C01/CXHG/economy-jaw-coupling-aluminum-hubs',
                    )
                    a_(
                        'shaft bearing',
                        'JLCMC',
                        '6002-2RS',
                        4,
                        'two on each line shaft, in the cheeks',
                        W_ * 0.6,
                        2850.0,
                        src('606ZZ'),
                    )
                    a_(
                        'pulley',
                        'RS PRO',
                        'HTD 20-5M-25',
                        2,
                        '20 teeth, 25 mm belt, bored to 14 mm, two set screws and a key',
                        url='https://uk.rs-online.com',
                    )
                    a_(
                        'idler pulley',
                        'RS PRO',
                        'HTD 20-5M-25',
                        2,
                        'at the foot, on two 6001 bearings',
                        url='https://uk.rs-online.com',
                    )
                    a_('idler bearing', 'JLCMC', '6001-2RS', 4, 'two in each idler', url=src('606ZZ'))
                    a_(
                        'belt',
                        'Ooznest',
                        'HTD5M 25 mm PU steel',
                        11,
                        'metres, two closed loops of 5.07 m, joined in the clamp. One belt can carry everything',
                        W_ + 40,
                        25 * 40.0,
                        'https://ooznest.co.uk',
                        note='40 N per mm of width taken for a steel cord belt',
                    )
                    a_(
                        'belt clamps',
                        'made here',
                        '',
                        0,
                        'an arm and a toothed plate for each belt',
                        made='yes',
                        note='drawn in Units/feeds.pdf and counted in the list there',
                    )
                    a_(
                        'second brake',
                        'Matrix',
                        'RS 194-6347',
                        1,
                        '16 Nm, 24 V, on the gearbox shaft: holds the load alone',
                        W_ * 0.0159,
                        16.0,
                        'https://uk.rs-online.com',
                    )
                    continue
                two = 2 if ' + ' in it or 'both transfer belts' in x['note'] else 1
                pull *= 0.6 if two == 2 else 1
                w_ = float(x['motor_rpm'] or 0) / (int(r[1]) if r else 1)
                lim_ = round(
                    PULL - (PULL - FAST) * min(max((w_ - 300) / 1200, 0.0), 1.0), 1
                )  # the pull a belt may carry falls with the speed of its pulley: full up to 300 rpm, the cautious value from 1,500 rpm
                if two == 2:
                    add(
                        x,
                        it,
                        'cross shaft',
                        'made here',
                        '',
                        1,
                        f'{out_d} mm steel shaft in two bearings, drives both belts',
                        made='yes',
                    )
                if mm == 60:
                    pulley(x, it, out_d, two)
                else:
                    add(
                        x,
                        it,
                        'pulley',
                        'JLCMC',
                        f'CBTH-AH1-S3M100-{mm // 3}-d{out_d:g}',
                        1,
                        f'{mm} mm per turn, bored to {out_d} mm',
                        url=src('CBTH-AH1-S3M100-20'),
                    )
                add(
                    x,
                    it,
                    'idler pulley',
                    'made here',
                    'CBTH-AH1-S3M100-20-d8 + 2x MR85ZZ',
                    two,
                    '20 teeth, on a 5 mm pin in a slot, sets the tension',
                    url=src('CBTH-AH1-S3M100-20'),
                )
                add(
                    x,
                    it,
                    'belt',
                    'JLCMC',
                    'CDTD-P2-B-S3M-100',
                    two,
                    'cut to length, ends in a clamp or a welded joint'
                    + (', one belt taken to carry 60% of the pull' if two == 2 else ''),
                    pull,
                    lim_,
                    src('CDTD-P2-B-S3M-100'),
                )
                continue
            t = re.search(r'(\d):1 toothed belt', gt)
            if t:
                sm, lg = ('20HTD5M-15F', '60HTD5M-15') if t[1] == '3' else ('18HTD5M-15F', '90-5M-15 taper bush 1610')
                add(x, it, 'small pulley', CAT[sm]['maker'], sm, 1, f'bored to {ms} mm', url=src(sm))
                add(x, it, 'large pulley', CAT[lg]['maker'], lg, 1, 'bored to the driven shaft', url=src(lg))
                b_ = '425-5M-15' if t[1] == '3' else '500-5M-15'
                add(
                    x,
                    it,
                    'belt',
                    LAST[b_]['maker'] or 'any',
                    b_,
                    1,
                    'HTD 5M closed, 15 mm wide, ' + LAST[b_]['output'],
                    url=LAST[b_]['source_url'],
                )
                continue
            if 'screw' in gt and it.startswith('-1applicator') or it.startswith('1applicator'):
                add(x, it, 'whole press', '', 'see purchased.csv', 1, 'crimp stroke inside the bought applicator press')
                continue
            if out_d in (10, 14):
                kg = float(x['moved_kg'] or 0)
                add(
                    x,
                    it,
                    'gearbox shaft load',
                    'Neugart',
                    'PLE' + ('040' if out_d == 10 else '060'),
                    0,
                    'weight on the output shaft against its radial rating at 20,000 h',
                    kg * 9.81 + float(x['force_N'] or 0) * (x['dir'] != 'r'),
                    200.0 if out_d == 10 else 400.0,
                    src('PLE040' if out_d == 10 else 'PLE060'),
                )
            add(
                x,
                it,
                'output hub',
                'made here',
                '',
                1,
                f'steel clamp hub on the {out_d} mm shaft' if out_d else 'bolts to the gear flange',
                made='yes',
            )
    for a, i, role, k, d in MADE:
        add(dict(machine=a.split('/')[0], axis=a), i, role, 'made here', '', k, d, made='yes')
    MIN = dict(
        zip(
            (
                'linear unit',
                'rail',
                'carriage',
                'rail bar',
                'ball screw and nut',
                'screw bearing',
                'free screw bearing',
                'bearing block',
                'coupling',
                'motor plate',
                'pulley',
                'belt',
                'gearbox',
                'rack',
                'pinion',
                'idler pulley',
                'belt clamps',
                'whole actuator',
                'output hub',
                'reducing bush',
            ),
            (25, 20, 5, 6, 20, 4, 4, 6, 6, 8, 5, 6, 10, 15, 6, 6, 8, 8, 6, 2),
        )
    )  # minutes to fit one, assumed
    MIN.update(
        {
            'small part': 0.3,
            'belt cover': 2,
            'pulley shaft': 4,
            'bearing sleeve': 5,
            'pulley bearing': 2,
            'centring ring': 1,
        }
    )
    T = C.defaultdict(lambda: [0.0, 0, 0])
    al = {(r['axis'], r['item']) for r in out if r['role'] in ('linear unit', 'rail', 'rack', 'ball screw and nut')}
    for r in out:
        t = T[r['machine']]
        q = int(r['quantity'] or 0)
        t[0] += MIN.get(r['role'], 6) * q
        t[1 if r['part_number'] else 2] += q if r['role'] != 'small part' else 0
    for a, _ in al:
        T[a.split('/')[0]][0] += 15  # straight and square within 0.05 mm, assumed
    if (H / 'Stages/adapters.csv').exists():
        for r in rd(H / 'Stages/adapters.csv'):
            t = T[r['machine']]
            t[0] += 8 if r['no'] else 3
            t[2] += bool(r['no'])
    for m, (a_, b_, c_) in slidein.parts()[0].items():
        t = T[m]
        t[0] += a_
        t[1] += b_
        t[2] += c_
    with changed(H / 'Stages/time.csv') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['machine', 'fit_h', 'bought_parts', 'made_parts'])
        w.writerows([m, round(t[0] / 60, 2), t[1], t[2]] for m, t in sorted(T.items()))
    done = {e['axis'] for e in slidein.units() if e['axis'] in GUIDES}
    seen = set()  # rails, belts and pulleys of these axes are drawn in Units/ and counted in the list there
    for r in out:
        if r['axis'] in done:
            if r['role'] != 'gearbox' or r['axis'] in seen:
                r.update(
                    quantity=0,
                    note='drawn in Units/feeds.pdf and counted in the list there'
                    + ('; ' + r['note'] if r['note'] else ''),
                )
            else:
                seen.add(r['axis'])
    F = list(out[0])
    with changed(H / 'Parts/mechanics.csv') as f:
        w = csv.DictWriter(f, F, lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    return out, miss


if __name__ == '__main__':
    o, m = main()
    print(
        len(o),
        'lines |',
        round(sum(float(r['fit_h']) for r in rd(H / 'Stages/time.csv'))),
        'h to fit |',
        C.Counter(r['role'] for r in o),
    )
    print('without part number:', len(m), *m, sep='\n   ')
    low = [r for r in o if r['safety'] != '' and r['safety'] < 1.5]
    print('below 1.5 times the load:', len(low))
    [print('  ', r['axis'], r['item'], r['role'], r['part_number'], r['load'], r['rating'], r['safety']) for r in low]
    sys.exit(1 if m or low else 0)
