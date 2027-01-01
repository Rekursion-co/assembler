"""Conveyors, presses, feeders and the small devices that no shop sells ready made. Same frame, same checks and same lists as units.py.
python feeds.py [--check] [--only=name]. Writes Units/feeds_*.step, feeds.csv, feeds_holes.csv, feeds_small.csv, feeds.json.
"""

from units import *  # FreeCAD comes first in there
import units as Q

BRG = Q.BRG
BRG.update({'625': (5, 16, 5), '626': (6, 19, 6), '608': (8, 22, 7), '6000': (10, 26, 8)})
T5 = {10: 15.05, 12: 18.25}


def conv(
    name,
    mach,
    axis,
    item,
    group,
    k,
    c,
    a0,
    a1,
    zb,
    top,
    end,
    side,
    base,
    feet,
    bw=25,
    T=12,
    dz=12.2,
    tp=5.0,
    deep=None,
    legs=False,
    plate=None,
    why='',
    reps=(),
    leg=20.0,
    kind='S',
    attach=None,
    notch=(),
):
    """Toothed belt T5 over a sliding bed. k = axis of the rollers, a0..a1 = length, top = where the load lies. The drive pulley sits lower than the bed, so that the motor stays below the load.
    end = which end is driven, side = which side the motor is on, feet = places along the belt, plate = lower edge of the side plates.
    """
    f = F(k, 0.0, 0.0)
    m = unit(
        name,
        mach,
        axis,
        item,
        group,
        why
        or 'The motor turns the pulley directly: 12 teeth, 60 mm a turn. The belt slides on the bed and dips to the pulley at the driven end, so the motor stays below the load.',
        list(reps),
        ['belt'],
    )
    R = T5[T] / 2
    Rt = R - 1.2
    h = bw / 2 + 1.5
    lo = zb if plate is None else plate
    ia, ib = c - h, c + h
    ex = lambda s: c + s * h
    ed, et = (a1, a0) if end > 0 else (a0, a1)
    ut, vt = et + end * (Rt + 3.2), top - 2.2 - Rt
    ud, vd = ed - end * 22.0, top - 1 - R - dz
    ub, ue = ut + end * (Rt + 2), ud - end * 31.0
    tb = 10.0 if T == 12 else 8.0
    pin = 6
    low = lambda u: (vt - Rt - 2.2) + (vd - R - 1 - (vt - Rt - 2.2)) * (u - ut) / (
        ud - ut
    )  # lower face of the returning belt
    bed = f.poly(
        [
            (ub, top - 2.2 - tb),
            (ub, top - 3.2),
            (ub + end * 1, top - 2.2),
            (ue - end * 4, top - 2.2),
            (ue - end * 1.6, top - 2.7),
            (ue, top - 4.2),
            (ue, top - 2.2 - tb),
        ],
        c - bw / 2 - 0.5,
        c + bw / 2 + 0.5,
    )
    n = max(2, round(abs(ue - ub) / 180) + 1)
    bs = [ub + end * 12 + i * (abs(ue - ub) - 24) / (n - 1) * end for i in range(n)]
    zs = top - 2.2 - tb / 2
    tap = lambda d, u, v, s, l, g: Part.makeCylinder(d / 2, l, V(*f.p(u, v, g)), AX[f.ax] * s)
    bed = cut(bed, *(tap(3.3, u, zs, -s, 11.0, c + s * (bw / 2 + 0.5)) for u in bs for s in (1, -1)))
    m.add(
        'bed',
        bed,
        AL + ', flat bar',
        'The belt slides on it. Break the edges, then rub in dry PTFE spray. M4 threads in both flanks.',
    )
    feet = [(u, low(u) - 2.0) for u in feet]
    for s in (1, -1):
        g0, g1 = sorted((c + s * h, c + s * (h + tp)))
        P = [(a0, lo), (a1, lo), (a1, top - 3), (a0, top - 3)]
        if end > 0:
            P = [(a0, lo), (a1, lo), (a1, vd + 21.6), (ue + 6, top - 3), (a0, top - 3)]
        else:
            P = [(a0, lo), (a1, lo), (a1, top - 3), (ue - 6, top - 3), (a0, vd + 21.6)]
        pl = f.poly(P, g0, g1)
        H_ = [f.cy(4.5, u, zs, g0 - 1, g1 + 1) for u in bs]
        H_ += [
            f.cy(4.5 if not legs else 5.5, u + q, (lo + z) / 2 if not legs else z - 7.5, g0 - 1, g1 + 1)
            for u, z in feet
            for q in ((0,) if not legs else (-leg / 4, leg / 4))
        ]
        o_ = c + s * (h + tp)
        H_ += [
            f.slab([(ut - end * 1.5, vt, 2.2), (ut + end * 3.5, vt, 2.2)], g0 - 1, g1 + 1),
            f.slab([(ut - end * 1.5, vt, 4.2), (ut + end * 3.5, vt, 4.2)], o_ - s * 2.3, o_ + s),
        ]
        if attach and attach[1] == s:
            H_ += [f.cy(3.3, u, v, g0 - 1, g1 + 1) for u, v in attach[2]]
        if s == side:
            H_ += seat(f, kind, ud, vd, g0 - 1, g1 + 1, 0, 0)
        else:
            H_ += [f.cy(16.02, ud, vd, g0 - 1, g1 + 1)]
        H_ += [box(*b) for b in notch]
        m.add(
            f"side_{'motor' if s == side else 'free'}",
            cut(pl, *H_),
            AL + f', plate {tp:g} mm',
            'Cut to outline. '
            + ('Pilot hole and four holes for the motor.' if s == side else 'Seat 16H7 for the bearing 625.')
            + ' The slot at the other end, countersunk along its length, tensions the belt.',
        )
    m.screws['M4x10'] += 2 * n
    m.screws['M3x10'] += 4
    for i, (u, z) in enumerate(feet):
        b = f.bx(u - leg / 2, u + leg / 2, zb, z, c - h, c + h)
        if legs:
            tall = z - zb > 40 and bw > 20
            W = (c - h / 2 - 1, c + h / 2 + 1) if tall else (c,)
            D_ = 14 if tall else min(14.0, z - zb - 3)
            b = cut(
                b,
                *(
                    tap(4.2, u + q, z - 7.5, -s, 12 if tall else h - 4.0, c + s * h)
                    for s in (1, -1)
                    for q in (-leg / 4, leg / 4)
                ),
                *(f_z(f, u, w, zb - 1, D_ + 1, 4.2) for w in W),
            )
            m.screws['M5x12'] += 4
            m.screws['M5x16 countersunk'] += len(W)
            if base:
                [
                    m.hole(
                        base(u) if callable(base) else base,
                        'z',
                        f.p(u, zb, w),
                        5.5,
                        12,
                        'through, countersunk from below: leg of the conveyor',
                    )
                    for w in W
                ]
        else:
            b = cut(
                b,
                *(tap(3.3, u, (lo + z) / 2, -s, 5, c + s * h) for s in (1, -1)),
                f_z(f, u, c, zb - 1, 60, 4.5),
                f_z(f, u, c, z - 4.4, 60, 8.2),
            )
            m.screws['M4x10'] += 3
            if base:
                m.hole(base, 'z', f.p(u, zb, c), 3.3, 8, 'M4 thread, 7 deep, foot of the conveyor')
        m.add(
            f"{'leg' if legs else 'foot'}_{i + 1}",
            b,
            AL + ', bar',
            (
                'Screw it down first, then lower the conveyor over it and fix it from both sides.'
                if not legs
                else 'Two M5 threads in the lower end, two in each flank.'
            ),
        )
    m.add(
        'tail_roller',
        cut(
            f.cy(2 * Rt, ut, vt, c - bw / 2 - 0.5, c + bw / 2 + 0.5),
            f.cy((13 if T == 12 else 10) + 0.02, ut, vt, c - bw, c + bw),
        ),
        'POM, turned',
        'Bore for two bearings.',
        group='belt',
    )
    bk = '686' if T == 12 else 'MR106'
    for i, w in enumerate((c - bw / 2 - 0.3, c + bw / 2 + 0.3 - BRG[bk][2])):
        bearing(m, f, bk, w, ut, vt, f'_{i + 1}', group='belt')
    m.add(
        'tail_axle',
        cut(
            f.cy(6, ut, vt, c - h, c + h),
            f.cy(3.3, ut, vt, c - h - 1, c - h + 11),
            f.cy(3.3, ut, vt, c + h - 11, c + h + 1),
        ),
        'steel, 6h6 pin, M4 thread at both ends',
        'Clamped between the side plates by two countersunk screws, which slide in the slots.',
    )
    m.screws['M4x14 countersunk'] += 2
    m.screws['shim 6x8 between bearing and side plate'] += 2
    motor(m, f, kind, ud, vd, c + side * (h + tp), side, 0, shaft=min(24.0, 2 * h + tp - 6))
    m.add(
        'pulley',
        cut(f.cy(2 * R, ud, vd, c - h + 0.6, c + h - 0.6), f.cy(5, ud, vd, c - 2 * h, c + 2 * h)),
        BU,
        '',
        buy=True,
        group='belt',
    )
    m.add(
        'pulley_pin', f.cy(5, ud, vd, c - side * (h + tp), c - side * (h - bw / 2 + 5)), BU, '', buy=True, group='belt'
    )
    m.screws['dowel pin 5x20'] += 1
    m.screws[f'pulley T5 {T}T, belt {bw:g} mm, bore 5'] += 1
    g = sorted((c - side * h, c - side * (h + 5)))
    m.add('bearing_end', cut(f.cy(16, ud, vd, *g), f.cy(5, ud, vd, g[0] - 1, g[1] + 1)), BU, '625', buy=True)
    m.screws['bearing 625'] += 1
    # belt: outline round tail roller, bed edge and pulley, seen from the side
    out = f.slab([(ut, vt, Rt + 2.2), (ud, vd, R + 1), (ue - end * 4, top - 1.1, 1.1)], c - bw / 2, c + bw / 2, 72)
    inn = f.slab([(ut, vt, Rt + 0.02), (ud, vd, R + 0.02), (ue - end * 4, top - 2.7, 0.5)], c - bw, c + bw, 72)
    m.add('belt', cut(out, inn), BU, '', buy=True, group='belt')
    L = 2 * abs(ud - ut) + math.pi * (R + Rt + 1.5) + 6
    m.screws[f'belt T5 endless, {bw:g} mm wide, about {5 * round(L / 5)} mm'] += 1
    m.may |= {('belt', 'bed'), ('tail_roller', 'belt'), ('pulley', 'motor_pilot'), ('tail_axle', 'bearing_1')}
    m.belt_mm = L
    return m


def f_z(f, u, w, z, l, d):
    return Part.makeCylinder(d / 2, l, V(*f.p(u, z, w)), AX['z'])


def tote_belts():
    return [
        conv(
            'N17_F5_a',
            'N17',
            'N17/F5',
            'Powered belt -86',
            'fixed',
            1,
            2189.0,
            615.0,
            1135.0,
            495.0,
            540.0,
            1,
            1,
            'Scale',
            (660, 860, 1040),
        ),
        conv(
            'N17_F5_b',
            'N17',
            'N17/F5',
            'Powered belt 30',
            'fixed',
            1,
            2291.0,
            615.0,
            1135.0,
            495.0,
            540.0,
            -1,
            -1,
            'Scale',
            (710, 890, 1090),
        ),
    ]


def tracks():
    L = []
    for i, (a, b, ft) in enumerate(
        ((1397.5, 2207.5, (1500, 1800, 2100)), (2227.5, 2807.5, (2330, 2680)), (2827.5, 3072.5, (2890, 3000)))
    ):
        for s, c in ((-1, 1265.5), (1, 1655.5)):
            L.append(
                conv(
                    f"N18_F6_{i}{'a' if s < 0 else 'b'}",
                    'N18',
                    'N18/F6',
                    f'Powered track{i}{s}',
                    'fixed',
                    0,
                    c,
                    a,
                    b,
                    468.0,
                    592.0,
                    1,
                    s,
                    lambda u: 'Shelf' if u < 2017.5 else 'Tunnel floor',
                    ft,
                    legs=True,
                    plate=542.0,
                    leg=30.0,
                )
            )
    return L


def lifts():
    L = []
    for s in (-1, 1):
        X = lambda x: x if s < 0 else 2921.0 - x
        f = F(0, 0.0, 0.0)
        P = [(3125.0, 562.0), (3190.0, 562.0), (3255.0, 562.0)]
        m = conv(
            f"N18_F7_{'a' if s < 0 else 'b'}",
            'N18',
            'N18/F7',
            f'Receiver belt{s}',
            'down',
            0,
            X(1255.5),
            3087.5,
            3307.5,
            547.0,
            592.0,
            -1,
            -s,
            None,
            (),
            attach=(0, s, P),
        )
        [
            m.hole(f'Side slide{s}', 'x', f.p(u, v, X(1220.5)), 4.5, 16, 'through, counterbore: receiver belt')
            for u, v in P
        ]
        m.screws['M4x16'] += 3
        L.append(m)
        P = [(1215.0, 538.0), (1262.0, 538.0), (1310.0, 538.0)]
        m = conv(
            f"N18_F7_{'c' if s < 0 else 'd'}",
            'N18',
            'N18/F7',
            f'Pickup belt{s}',
            'up',
            0,
            X(1275.5),
            1177.5,
            1334.0,
            523.0,
            568.0,
            -1,
            s,
            None,
            (),
            attach=(0, -s, P),
        )
        [
            m.hole(f'Origin slide{s}', 'x', f.p(u, v, X(1297.5)), 4.5, 3, 'through, countersunk: pickup belt')
            for u, v in P
        ]
        m.screws['M4x8 countersunk'] += 3
        L.append(m)
    m.add(
        'lift_arm',
        cut(
            fuse(box(1664.5, 1670.5, 1290, 1393.5, 527.5, 556.5), box(1644.5, 1664.5, 1373.5, 1393.5, 527.5, 556.5)),
            *(hx(4.5, y, 540, 1660, 1675) for y in (1297.0, 1325.0)),
            *(Part.makeCone(2.1, 4.2, 2.1, V(1668.41, y, 540), V(1, 0, 0)) for y in (1297.0, 1325.0)),
        ),
        AL + ', one piece',
        'Joins the belt to the carriage of the lift behind it.',
        group='up',
    )
    m.screws['M4x10 countersunk'] += 2
    p_ = next(p for p in m.parts if p['name'] == 'side_motor')
    p_['s'] = cut(p_['s'], *(hx(3.3, y, 540, 1655, 1668) for y in (1297.0, 1325.0)))
    return L


def tray_belts():
    return [
        conv(
            f"N11_Y2_{'a' if s < 0 else 'b'}",
            'N11',
            'N11/Y2',
            f'powered conveyor{s}',
            'fixed',
            0,
            1000 + 105.5 * s,
            2057.5,
            2317.5,
            472.0,
            540.0,
            1,
            -s,
            'bed',
            (2090, 2200),
            bw=16,
            T=10,
            tp=4.0,
            plate=497.0,
            dz=14.0,
            legs=True,
            reps=[f'plinth{s}'],
            why='The motor turns the pulley directly: 10 teeth, 50 mm a turn. The motor stands inside, below the tray.',
        )
        for s in (-1, 1)
    ]


def scrap_belts():
    L = [
        conv(
            f"N20_X1_{'a' if s < 0 else 'b'}",
            'N20',
            'N20/X1',
            f'Covered drag belt{s}',
            'fixed',
            1,
            2176.0,
            *((790.0, 978.0) if s < 0 else (1022.0, 1210.0)),
            460.0,
            498.0,
            s,
            -1,
            'Sole plate',
            ((848, 925) if s < 0 else (1075, 1152)),
            dz=-5.6,
            notch=[(808.0, 822.0, 2170.0, 2200.0, 455.0, 474.0), (1178.0, 1192.0, 2170.0, 2200.0, 455.0, 474.0)],
            legs=True,
            plate=462.0,
            reps=[f"Land {5 if s < 0 else 15} Covered drag belt{s}"],
            why='The motor turns the pulley directly. The pulley sits 6 mm higher than the bed, so that the motor clears the base.',
        )
        for s in (-1, 1)
    ]
    for m in L:
        m.may |= {('belt', f'# Cleat{s}{i}') for s in ('-1', '1') for i in range(3)}
        m.screws['cleat, polyurethane 24x13x4 mm, welded on the belt by the supplier'] += 3
    return L


BRG.update({'MR84': (4, 8, 3)})
D0 = lambda k=2: F(k, 0.0, 0.0)


def hz(d, x, y, a, b):
    return Part.makeCylinder(d / 2, abs(b - a), V(x, y, min(a, b)))


def hx(d, y, z, a, b):
    return Part.makeCylinder(d / 2, abs(b - a), V(min(a, b), y, z), AX['x'])


def hy(d, x, z, a, b):
    return Part.makeCylinder(d / 2, abs(b - a), V(x, min(a, b), z), AX['y'])


def forks():
    """N01: a thin flat belt round each blade. Roller in the tip, motor and rubber roller at the inner end, return run in the groove below."""
    L = []
    f = D0(0)
    for s, c, yd, yb in ((-1, 930.0, 2012.0, 2026.0), (1, 1070.0, 2060.0, 2074.0)):
        ys = yb + 30
        m = unit(
            f"N01_F4_{'a' if s < 0 else 'b'}",
            'N01',
            'N01/F4',
            f'transfer belt{s}',
            'fork',
            'One motor for each blade, straight on the rubber roller: no cross shaft and no second belt. Both motors run in step.',
            ['fork drive'] if s < 0 else [],
            ['belt'],
        )
        i = -s
        X = lambda d: c + i * d
        zd = 719.0
        zt = 726.2
        yt = 2742.5 - 6.8
        bd = f'blade{s} body'
        for nm, k in (('inner', 1), ('outer', -1)):
            g = sorted((X(20 * k), X(26 * k)))
            pl = fuse(
                box(*g, yd - 21.2, yd + 21.2, 698, 740),
                box(*g, yd + 15, yb + 58, 718.2, 731.8),
                box(*g, yd + 15, yb + 36, 707, 725),
            )
            H_ = [f.slab([(y - 2.5, 725, 2.25), (y + 2.5, 725, 2.25)], g[0] - 1, g[1] + 1) for y in (yb + 16, yb + 44)]
            H_ += [f.cy(4, ys, 713.3, g[0] - 1, g[1] + 1)]
            H_ += seat(f, 'S', yd, zd, g[0] - 1, g[1] + 1, 0, 0) if k > 0 else [f.cy(16.02, yd, zd, g[0] - 1, g[1] + 1)]
            m.add(
                f'plate_{nm}',
                cut(pl, *H_),
                AL + ', plate 6 mm',
                'Two slots: push the whole drive back to tension the belt, then tighten.',
            )
            m.screws['M4x10'] += 2
            [
                m.hole(
                    f"{bd} {1 if X(20 * k) < c else 2}",
                    'x',
                    (X(20 * k), y, 725.0),
                    3.3,
                    8,
                    'M4 thread, through, plate of the belt drive',
                )
                for y in (yb + 16, yb + 44)
            ]
        motor(m, f, 'S', yd, zd, X(26), i, 0, shaft=24)
        m.add(
            'drive_roller',
            cut(
                f.cy(19.1, yd, zd, X(-14), X(14)),
                f.cy(5, yd, zd, X(-30), X(30)),
                *(f.across(2.5, yd, zd, X(d), 12) for d in (-10, 9)),
            ),
            'steel, turned, with 2 mm rubber vulcanised or glued on',
            'Bore 5H7, two M3 grub screws, sunk below the rubber: tighten them before the belt goes on. Crown it by 0.2 mm so that the belt stays in the middle.',
            group='belt',
        )
        m.screws['grub screw M3x4'] += 2
        m.add('roller_pin', f.cy(5, yd, zd, X(-26), X(-5)), BU, '', buy=True, group='belt')
        m.screws['dowel pin 5x20'] += 1
        bearing(m, f, '625', min(X(-21), X(-26)), yd, zd, '')
        m.screws['M3x10'] += 4
        m.add(
            'tip_roller',
            cut(f.cy(13.2, yt, zt, c - 11.6, c + 11.6), f.cy(8.02, yt, zt, c - 20, c + 20)),
            'steel, turned',
            'Bore 8H7 for two bearings MR84.',
            group='belt',
        )
        [bearing(m, f, 'MR84', w, yt, zt, f'_t{j}', group='belt') for j, w in enumerate((c - 11.4, c + 8.4))]
        m.add('tip_pin', f.cy(4, yt, zt, c - 19.5, c + 19.5), BU, '', buy=True, group='belt')
        m.screws['dowel pin 4x40'] += 1
        [
            m.hole(f"{bd} {j}", 'x', (x, yt, zt), 4, 8, 'through, H7, pin of the tip roller')
            for j, x in ((1, c - 20), (2, c + 20))
        ]
        [m.hole(f"{bd} {j}", 'x', (x, yt, zt), 4, 8, 'through, H7, pin of the tip roller') for j, x in ()]
        m.add('slide_tape', box(c - 12, c + 12, yb + 4, 2726, 732.02, 732.8), BU, '', buy=True)
        m.screws['UHMW-PE tape 0.8 x 24 mm, self-adhesive, 1 m'] += 1
        m.add(
            'snub_roller',
            cut(f.cy(10, ys, 713.3, c - 12, c + 12), f.cy(4.1, ys, 713.3, c - 20, c + 20)),
            'POM, turned',
            'Lifts the return run into the groove.',
            group='belt',
        )
        m.add('snub_pin', f.cy(4, ys, 713.3, c - 25, c + 25), BU, '', buy=True)
        m.screws['dowel pin 4x50'] += 1
        ring = lambda e, w: fuse(
            f.slab([(yt, zt, 6.61 + e), (yb + 6, 732.4, 0.4 + e), (ys, 719.8, 0.2 + e)], c - w, c + w, 72),
            f.slab([(yd, zd, 9.56 + e), (yb + 6, 732.4, 0.4 + e), (ys, 719.8, 0.2 + e)], c - w, c + w, 72),
        )
        out, inn = ring(1.2, 11), ring(0, 20)
        m.add('belt', cut(out, inn), BU, '', buy=True, group='belt')
        LB = 2 * (yt - yd) + math.pi * 17.4
        m.screws[f'flat belt PU 1.2 mm, 22 mm wide, endless {5 * round(LB / 5)} mm, for rollers from 12 mm'] += 1
        m.may |= {
            ('belt', 'drive_roller'),
            ('belt', 'tip_roller'),
            ('drive_roller', 'motor_shaft'),
            ('drive_roller', 'motor_pilot'),
            ('belt', 'slide_tape'),
            ('belt', 'snub_roller'),
        } | {
            (p, f'# {bd} {j}')
            for p in ('tip_roller', 'tip_pin', 'belt', 'bearing_t0', 'bearing_t1')
            for j in (1, 2, '3 body 1', 3)
        }
        L.append(m)
    return L


def lift_belts():
    """Both ends of each lift belt of N01: 12 teeth of each end lie in a toothed plate, an arm behind it carries the pull into the crosshead. One belt alone can hold the lift, 629 N."""
    m = unit(
        'N01_Z6_belt_a',
        'N01',
        'N01/Z6',
        'braked servo',
        'lift',
        'The belt is open and closes to a loop in here. Its two ends meet in the middle of the toothed plate, 12 teeth for each. The teeth carry the pull, the channel in the arm is 0.2 mm shallower than the back of the belt and keeps them in.',
        [],
    )
    m.replaces = []
    foot = 2442 + 15.915 - 0.571  # foot of the teeth on the run behind the pulleys of 20 teeth
    foot = round(foot, 2)
    rows = [609, 643, 677, 711]
    S_ = [(x, z) for x in (638.5, 681.5) for z in rows]
    B_ = [(x, z) for x in (716, 782) for z in (611, 633)]
    D_ = [(x, 622) for x in (733, 765)]
    m.add(
        'arm',
        cut(
            fuse(box(630, 708, foot, foot + 13, 602, 722), box(700, 790, 2452.5, foot + 13, 602, 642)),
            box(647, 673, foot - 1, foot + 1.55, 601, 723),
            *(hy(5.5, x, z, foot - 1, foot + 14) for x, z in S_),
            *(hy(6.6, x, z, 2451, foot + 14) for x, z in B_),
            *(hy(6, x, z, 2451, foot + 14) for x, z in D_),
        ),
        AL + ', plate 20 mm',
        'The channel for the back of the belt is 26 wide and 1.55 deep, +0.05/0. Ream the two holes 6H7 together with the crosshead.',
    )
    m.add(
        'toothed_plate',
        cut(
            box(630, 690, foot - 10, foot, 602, 722),
            *(hx(3.2, foot - 0.5, 604.5 + 5 * i, 629, 691) for i in range(24)),
            *(hy(4.2, x, z, foot - 11, foot + 1) for x, z in S_),
        ),
        AL + ', plate 10 mm',
        '24 grooves for the belt HTD5M, 5.00 mm apart, 2.1 deep, 3.0 wide at the face, edges broken 0.3: ball nose cutter 3 mm, two paths 0.2 mm apart. Threads M5 through.',
    )
    m.screws['M5x25'] += 8
    m.screws['M6x30'] += 4
    m.screws['dowel pin 6x30'] += 2
    for x, z in B_:
        m.hole('crosshead', 'y', (x, 2452.5, z), 5, 16, 'M6 thread, 13 deep, arm of the lift belt')
    for x, z in D_:
        m.hole('crosshead', 'y', (x, 2452.5, z), 6, 13, 'H7, dowel of the arm of the lift belt, reamed together')
    m.may |= {(p, '# Belt back strand-1') for p in ('arm', 'toothed_plate')}
    m.notes.append('Cut the belt so that both ends have 12 whole teeth in the plate. First the eight screws M5 by hand, then crosswise with 5 Nm.')  # fmt: skip
    return twin(m, 1000, {})


def scale():
    m = unit(
        'N17_scale',
        'N17',
        'N17/F5',
        'Scale',
        'fixed',
        'The load buttons had no plate and no seat. The deck stands on four set screws, one over each button: turn them until all four show the same load.',
        [],
    )
    P = [(645.0, 2164.0), (1105.0, 2164.0), (645.0, 2316.0), (1105.0, 2316.0)]
    K = [(875.0, 2164.0), (875.0, 2316.0)]
    m.add(
        'deck',
        cut(
            box(615, 1135, 2144, 2336, 485, 495),
            *(hz(5, *p, 480, 500) for p in P),
            *(hz(10.02, *p, 480, 500) for p in K),
        ),
        AL + ', plate 10 mm',
        'M6 threads over the load buttons. Two bushes 6x10x10 in the middle keep it in place sideways.',
    )
    m.screws['bush POM 6x10x10'] += 2
    for i, p in enumerate(P):
        m.add(
            f'puck_{i + 1}',
            cut(
                hz(34, *p, 465, 477),
                hz(19.9, *p, 474, 478),
                hz(4.5, *p, 460, 480),
                hz(8.2, *p, 469.5, 474.1),
                box(p[0], p[0] + 20, p[1] - 2, p[1] + 2, 474, 478),
            ),
            AL + ', turned',
            'Seat for a load button, with a slot for its cable.',
        )
        m.add(f'button_{i + 1}', hz(19.7, *p, 474, 478.95), BU, '', buy=True)
        m.add(f'set_screw_{i + 1}', hz(6, *p, 478.96, 492), BU, '', buy=True)
        m.screws['set screw M6x12, flat end'] += 1
        m.screws['nut M6, low'] += 1
        m.screws['M4x8'] += 1
        m.hole('Pan', 'z', (*p, 465.0), 3.3, 5, 'M4 thread, through, seat of a load button')
        m.may |= {(f'set_screw_{i + 1}', 'deck')}
    for i, p in enumerate(K):
        m.add(
            f'guide_pin_{i + 1}',
            cut(fuse(hz(14, *p, 465, 470), hz(5.9, *p, 470, 493)), hz(3.3, *p, 460, 473)),
            'steel, turned',
            'M4 thread below, screwed on through the pan.',
        )
        m.add(f'bush_{i + 1}', cut(hz(10, *p, 485, 495), hz(6.05, *p, 480, 500)), BU, '', buy=True)
        m.screws['M4x10 countersunk'] += 1
        m.hole('Pan', 'z', (*p, 465.0), 4.5, 5, 'through, countersunk from below: guide pin of the scale')
    return [m]


def cell_seat():
    """The one load cell that the control program of the first line reads. The block of the study was screwed between nose and slide and carried the force itself."""
    x, y = 1000.0, 2292.5
    m = one(
        'A-Datum-press_cell_seat',
        'A-Datum-press',
        'Load cell',
        'ram',
        'The nose pushes on a plunger, the plunger on the button of the cell, and the cell on the slide. No other way for the force: 0.2 mm of air stay between nose and cover. The cell stands 890 N, the drive may push with 350 N.',
        [],
    )
    m.replaces = []  # the cell stays on the order list, Parts/choice.csv
    S3 = [
        (x + 10.4, y - 11.2),
        (x + 10.4, y + 11.2),
        (x - 10.4, y + 11.2),
    ]  # the fourth corner has a screw of a bracket. M2.5 and so far out that the board of F1, 18 mm wide, lies between two of them
    m.add(
        'housing',
        cut(
            box(x - 14, x + 14, y - 14, y + 14, 638.4, 648),
            hz(20.0, x, y, 638, 645.4),
            box(x, x + 15, y - 4, y + 4, 638, 645.4),
            box(x + 9.4, x + 15, y - 9.3, y + 9.3, 638, 645.4),
            *(hz(2.9, *p, 638, 649) for p in S3),
        ),
        AL + ', milled',
        'Seat for the force button F1 of 890 N, 7 mm deep, its floor flat to 0.02 mm. The board of F1 leaves through the slot of 18.6 mm. The bought button FX293X-100A-0200-L fits too.',
    )
    # F1 with its button down: ring, neck and board, which reaches 34 mm from the middle. The bought cell is a disc of 19.7 mm and as high
    m.add(
        'cell',
        fuse(
            hz(19.7, x, y, 640.45, 645.4),
            box(x + 9, x + 10.1, y - 3, y + 3, 640.65, 645.15),
            box(x + 10, x + 34, y - 9, y + 9, 640.65, 645.15),
        ),
        BU,
        '',
        buy=True,
    )
    m.add(
        'plunger',
        cut(
            fuse(hz(19.6, x, y, 638.45, 640.45), hz(11.98, x, y, 635.0, 638.46)),
            hz(4.2, x, y, 634, 639.2),
        ),
        'steel C45, turned',
        'M5 thread for the stud of the nose, 4 mm deep. Turn the upper face last: it lies on the button. Grease the shaft.',
    )
    m.add(
        'cover',
        cut(
            box(x - 14, x + 14, y - 14, y + 14, 635.2, 638.4),
            hz(12.03, x, y, 634, 640),
            *(hz(2.9, *p, 634, 640) for p in S3),
            *(Part.makeCone(2.9, 1.45, 1.45, V(*p, 635.19)) for p in S3),
        ),
        'steel, bright flat 30x4',
        'Guides the plunger and holds it when the ram goes up. The heads sit 0.2 mm deep, so that a screw M2.5x16 takes 3.4 mm of thread in the slide.',
    )
    m.may |= {('plunger', 'cell'), ('plunger', 'cover')}
    m.may |= {
        (p, '# Load cell') for p in ('housing', 'cell', 'plunger', 'cover')
    }  # they stand where the block of the study was
    m.screws['M2.5x16 countersunk'] += 3
    [
        m.hole(
            'Driven slide',
            'z',
            (*p, 648.0),
            2.05,
            3.9,
            'M2.5 thread, 3.5 deep, seat of the load cell. Not deeper: a counterbore passes above',
        )
        for p in S3
    ]
    m.hole(
        'Exchange nose',
        'z',
        (x, y, 635.0),
        5.0,
        3.8,
        'stud M5 only 3.8 long: it must not touch the floor of the plunger',
    )
    return [m]


def oven_fan():
    x, y = 1000.0, 2403.75
    f = F(2, x, y)
    m = unit(
        'N09_F4',
        'N09',
        'N09/F4',
        'Heater fan',
        'fixed',
        'Oven fan with its own cooling wheel. It hangs in a well in the roof, so only shaft and wheel are in the hot space.',
        [],
        ['turns'],
    )
    q = [(-46.0, -33.0), (46.0, -33.0), (-46.0, 33.0), (46.0, 33.0)]
    m.add(
        'plate',
        cut(
            f.bx(-54, 54, -44, 44, 648.4, 650),
            f.cy(12, 0, 0, 640, 660),
            *(f.cy(4.5, *p, 640, 660) for p in q),
            *(f.cy(4.5, u, 0, 640, 660) for u in (-24, 24)),
        ),
        'stainless steel 1.5 mm',
        'Closes the well from inside. The two middle holes carry the fan: check their distance against the fan that was delivered.',
    )
    m.add(
        'well',
        cut(f.cy(80, 0, 0, 650, 676), f.cy(78, 0, 0, 640, 680)),
        'stainless steel 1 mm, rolled',
        'Keeps the insulation out of the well.',
    )
    m.add(
        'washer_frame',
        cut(f.bx(-54, 54, -44, 44, 674, 675.5), f.cy(80.2, 0, 0, 660, 680), *(f.cy(4.5, *p, 660, 680) for p in q)),
        'steel 1.5 mm',
        'Counter plate on top of the roof.',
    )
    m.screws['M4x35 with nut, stainless'] += 4
    m.screws['ceramic fibre seal 1 mm, cut to plate'] += 1
    m.add('fan_motor', f.bx(-28, 28, -24, 24, 652, 712), BU, '', buy=True)
    m.add('fan_shaft', f.cy(6, 0, 0, 626, 651.9), BU, '', buy=True, group='turns')
    m.add(
        'wheel',
        cut(f.cy(76, 0, 0, 630, 642), f.cy(6, 0, 0, 620, 650)),
        BU,
        'Impeller of the fan, trimmed to 76 mm. Balance it by hand on its shaft.',
        buy=True,
        group='turns',
    )
    m.screws['M4x8, stainless'] += 2
    u_ = fuse(
        f.bx(-66, 66, -41.5, 41.5, 647.4, 648.4),
        f.bx(-66, 66, -41.5, -40.5, 624, 648),
        f.bx(-66, 66, 40.5, 41.5, 624, 648),
    )
    m.add(
        'coil_frame',
        cut(
            u_,
            f.cy(14, 0, 0, 640, 660),
            *(f.cy(4.5, *p, 640, 660) for p in q),
            *(hy(12.2, x + c, 636, 2350, 2460) for c in (-59, -46, 46, 59)),
        ),
        'stainless steel 1 mm, folded',
        'Under the plate, on the same four screws. Ceramic beads in the eight holes carry the coils.',
    )
    for i, c in enumerate((-59, -46, 46, 59)):
        m.add(
            f'coil_{i + 1}',
            cut(hy(9.6, x + c, 636, y - 43.5, y + 43.5), hy(7.8, x + c, 636, y - 45, y + 45)),
            BU,
            '',
            buy=True,
        )
    m.screws['Kanthal A1 wire 0.81 mm, 2.15 m, wound on 7 mm'] += 2
    m.screws['ceramic bead 12x5x4'] += 8
    m.hole('Roof1', 'z', (x, y, 650.0), 80, 24, 'opening, through: well of the oven fan')
    [m.hole('Roof1', 'z', f.p(*p, 650.0), 4.5, 24, 'opening, through: screws of the fan plate') for p in q]
    return [m]


def heights():
    """Heights that the tip of N08, its feeder and its job list share."""
    rows = csv.DictReader(open(H / 'inputs/tip_heights.csv', encoding='utf-8-sig', newline=''))
    return {r['what']: float(r['mm']) for r in rows}


def chip_feeder():
    """N08: one grooved plate for the eight tapes, one cover plate with eight windows, one shaft that winds up the cover films."""
    n = 'index peel and waste cassette '
    m = unit(
        'N08_F6',
        'N08',
        'N08/F6',
        n + '7',
        'fixed',
        'The tip pulls each tape on by its sprocket hole. One slow motor winds up all cover films: every spool slips on its O-ring as soon as its film is tight.',
        [n + str(i) for i in range(7)],
        ['wind'],
    )
    X = [1152.0 + 24 * i for i in range(8)]
    U = heights()['ledge'] - 601.3  # everything stands so high that the tape lies where the tip of N08 ends its stroke
    Y0, Y1 = 2226.0, 2386.0
    bars = [2242.0, 2370.0]
    SC = [1140 + 12 + 24 * i + 12 for i in (0, 3, 6)]
    for i, y in enumerate(bars):
        m.add(
            f'riser_{i + 1}',
            cut(box(1140, 1332, y - 8, y + 8, 543, 588 + U), *(hz(5.5, x, y, 540, 590 + U) for x in SC)),
            AL + ', flat bar 50x16',
            f'Stands on edge under the grooved plate, milled to {45 + U:.1f} mm.',
        )
        m.screws['M5x70 countersunk'] += 3
        [m.hole('feeder shelf', 'z', (x, y, 543.0), 4.2, 12, 'M5 thread, 11 deep, tape feeder') for x in SC]
    pl = box(1140, 1332, Y0, Y1, 588 + U, 602.5 + U)
    pl = cut(
        pl,
        *(box(x - 4.15, x + 4.15, Y0 - 1, Y1 + 1, 601.3 + U, 603 + U) for x in X),
        *(box(x - 2.75 - 0.4, x + 3.1, Y0 - 1, Y1 + 1, 598.5 + U, 602 + U) for x in X),
        *(hz(5.5, x, y, 580 + U, 603 + U) for x in SC for y in bars),
        *(Part.makeCone(2.6, 5.4, 2.8, V(x, y, 599.71 + U)) for x in SC for y in bars),
        *(hz(2.5, x, y, 594 + U, 603 + U) for x in [SC[0], SC[2], 1236.0] for y in (2256.0, 2352.0)),
        *(hx(3.3, y, 594 + U, x, x + s * 12) for x, s in ((1140, 1), (1332, -1)) for y in (2374.0, 2382.0)),
    )
    m.add(
        'grooved_plate',
        pl,
        AL + ', plate 15 mm',
        'Eight grooves for 8 mm tape with a deeper groove for the pockets: 3.0 deep fits parts up to 2.6 mm. It reaches under the round holes, so the tip can go through them. The tape bends down over the front edge and is torn off there.',
    )
    cv = cut(
        box(1140, 1332, Y0 + 3, 2362, 602.5 + U, 603.3 + U),
        *(box(x - 4.4, x + 4.4, 2234, 2249.5, 600 + U, 605 + U) for x in X),
        *(box(x - 3.4, x + 3.4, 2251.5, 2253.5, 600 + U, 605 + U) for x in X),
        *(hz(3.4, x, y, 600 + U, 605 + U) for x in [SC[0], SC[2], 1236.0] for y in (2256.0, 2352.0)),
    )
    m.add(
        'cover_plate',
        cv,
        'stainless steel 0.8 mm, laser cut',
        'Eight windows for the tip, and behind each a slot where the cover film is drawn off upwards. Break all edges.',
    )
    m.screws['M3x6 low head'] += 6
    f = F(0, 2397.0, 616.0 + U)
    m.add(
        'shaft',
        f.cy(8, 0, 0, 1133, 1348),
        'steel, 8h6 rod',
        'Eight grooves 1.4 deep for O-rings 6x2, one under each spool.',
        group='wind',
    )
    m.screws['O-ring 6x2'] += 8
    for i, x in enumerate(X):
        m.add(
            f'spool_{i}',
            cut(
                fuse(f.cy(16, 0, 0, x - 8, x + 8), f.cy(26, 0, 0, x - 9.5, x - 8), f.cy(26, 0, 0, x + 8, x + 9.5)),
                f.cy(8.3, 0, 0, x - 20, x + 20),
            ),
            'PETG, printed',
            'Tape the end of the film to it. Pull it off the shaft when it is full.',
            group='wind',
        )
    for s, x0, x1 in (('left', 1134.0, 1140.0), ('right', 1332.0, 1338.0)):
        m.add(
            f'cheek_{s}',
            cut(
                f.poly([(-31, -34), (-7, -34), (12, -12), (12, 12), (-12, 12), (-31, -16)], x0, x1),
                bore(f, 16, x0 - 1, x1 + 1),
                *(f.cy(3.4, y - 2397, 594 - 616, x0 - 1, x1 + 1) for y in (2374.0, 2382.0)),
                *(f.cy(3.4, -8 + 0, -8, x0 - 1, x1 + 1) for _ in range(0)),
            ),
            AL + ', plate 6 mm',
            'Bearing seat 16H7.',
        )
        bearing(m, f, '688', x0 + 0.5, tag='_' + s, group='wind')
        m.screws['M3x12'] += 2
        m.screws['shaft ring 8x0.8'] += 1
    m.may |= {('shaft', f'spool_{i}') for i in range(8)}
    # The study goes straight home from the tape with the tip still down. The program never does: every way back lifts the tip first, and src/returns.py tests each of them.
    # The tip has to stand in the tape. How deep is checked by heights() in src/product.py.
    m.may |= {(p, '# N08_R5 nozzle') for p in ('grooved_plate', 'cover_plate')}
    X0 = 1338.0
    b = cut(
        fuse(
            box(X0, X0 + 3, 2362, 2412, 584 + U, 602 + U),
            box(X0, X0 + 36, 2362, 2412, 582 + U, 585 + U),
            box(X0 + 33, X0 + 36, 2378, 2416, 585 + U, 634 + U),
        ),
        f.cy(14, 0, 0, X0 + 30, X0 + 40),
        *(f.cy(3.4, a, c, X0 + 30, X0 + 40) for a in (-7, 9) for c in (-10, 10)),
        *(hx(3.4, y, 594 + U, X0 - 1, X0 + 4) for y in (2374.0, 2382.0)),
    )
    m.add(
        'motor_bracket',
        b,
        'steel 3 mm, bent',
        'Shares the two screws of the right cheek. The four holes fit the threads in the face of our gear motor M20G.',
    )
    # the gear hangs with its motor down, and its drive board looks away from the machine
    gear_motor(
        m,
        lie(('x', X0 + 36.1 - GEAR['face']), ('-y', f.c[0] + GEAR['y']), ('-z', f.c[1] + GEAR['z'])),
        'M20G, see design/Motors/made/M20G.pdf',
    )
    m.add('worm_shaft', f.cy(6, 0, 0, X0 + 22.1, X0 + 36.0), BU, '', buy=True, group='wind')
    m.add(
        'coupling',
        cut(f.cy(14, 0, 0, X0 + 1.5, X0 + 28), f.cy(8, 0, 0, X0, X0 + 13), f.cy(6, 0, 0, X0 + 13, X0 + 30)),
        BU,
        '',
        buy=True,
        group='wind',
    )
    m.screws['coupling rigid 14x25, 6 to 8 mm'] += 1
    m.screws['M3x8'] += 4
    m.screws['M3x16'] += 2
    for x, y in ((615.0, 2133.75), (645.0, 2163.75)):
        m.hole('column-1-215', 'z', (x, y, 468.0), 3.3, 10, 'M4 thread, 9 deep, ground plate')
        m.hole('ground plate', 'z', (x, y, 460.0), 4.5, 8, 'through, counterbore 8 x 4.3 from below: column')
    m.screws['M4x12'] += 2
    return [m]


def shutter_hoist():
    """H-Polymer/Z4: the gear hangs beside its drum under the lid, with the motor down."""
    y, z, w = (
        1974.0,
        840.0,
        1044.5,
    )  # axis of the drum, and the face of the gear: it stands beside the clamp of the tape, which comes up to 828
    m = unit(
        'H-Polymer_Z4',
        'H-Polymer',
        'H-Polymer/Z4',
        'Shutter hoist motor',
        'fixed',
        'A steel tape winds on a drum of 12 mm and lifts the shutter by 230 mm. The worm of the gear stands still without power, so the shutter stays where it is.',
        ['Shutter tape drum'],
        ['turns'],
    )
    turn = lie(('x', w - GEAR['face']), ('-y', y + GEAR['y']), ('-z', z + GEAR['z']))
    lid = [(w - 20, 1969.0), (w - 9, 1988.0)]
    b = fuse(
        box(w - 4, w, 1962.6, 1992, 825.5, 858),
        box(w - 4, w, 1960.2, 1970, 829, 858),
        box(w - 24, w, 1960.2, 1992, 854, 858),
    )
    b = cut(b, hx(4, 1964.1, 831.2, w - 5, w + 1), *(hz(3.3, *p, 850, 860) for p in lid))
    down = [box(w - 15.75, w - 5.75, 1961.95, 1962.05, 598.1, 831.2)]
    hoist(m, turn, b, 'steel tape 10x0.05 mm, 0.5 m', down)
    m.add('guide_pin', hx(4, 1964.1, 831.2, w - 16.5, w), BU, 'keeps the tape in front of the shutter plate', buy=True)
    m.screws['dowel pin 4x16'] += 1
    m.screws['M4x10'] += 2
    [m.hole('lid body 3', 'z', (*p, 864.0), 4.5, 6, 'opening, through: hoist of the shutter') for p in lid]
    m.may |= {
        ('tape_1', '# header'),
        ('tape_1', '# Shutter tape clamp'),
        ('tape_1', '# shutter'),
        ('tape_1', '# nest envelope'),
    }  # the nest only passes when the tape is wound up
    return [m]


# The two screens of N17 are open when their leaves hang down as one pack. Then totes pass over the pack, so both tapes hang beside the totes, which begin at y 2140.
# z of both drums, x of the tapes: beside leaf 4 of the outer screen, and between leaves 3 and 4 of the inner one. y: middle of both tapes
SCREEN = dict(z=820.0, z_in=807.5, outer=616.0, inner=1417.0, y=2133.75)


def screen_hoists():
    """N17/Z2 and Z3: one hoist for each screen. It pulls leaf 4, and each leaf takes the next one along."""
    z, up = SCREEN['z'], (835.0, 831.0)
    why = 'A steel tape winds on a drum of 12 mm and pulls leaf 4 up by 295 mm. Each leaf hooks the next one. The worm of the gear stands still without power, so the screen stays where it is.'
    L = []
    # outer screen: the drum looks to the guard, the tape hangs beside leaf 4
    x, w = SCREEN['outer'] + 6, 2144.5
    m = unit('N17_Z2', 'N17', 'N17/Z2', 'Outer leaf winch', 'fixed', why, [], ['turns'])
    y0 = SCREEN['y']  # middle of the tape
    assert y0 == w - 10.75
    roof = [(614.5, 2128.0), (635.0, 2136.0)]
    b = cut(
        fuse(box(608.8, 640, w - 4, w, 804, up[0]), box(608.8, 640, w - 23, w, up[1], up[0])),
        *(hz(3.3, *p, 830, 836) for p in roof),
    )
    hoist(
        m,
        lie(('z', x - GEAR['z']), ('x', w - GEAR['face']), ('y', z - GEAR['y'])),
        b,
        'steel tape 10x0.05 mm, 0.5 m',
        [box(x - 6.05, x - 5.95, y0 - 5, y0 + 5, 490, z)],
    )
    lug = cut(box(603.5, x - 6.05, y0 - 4.6, y0 + 5, 474, 490), hx(3.4, y0, 482, 600, 620))
    m.add(
        'lug',
        lug,
        AL + ', bar',
        'On leaf 4: glued with epoxy and held by one screw M3 x 16 from the other side, which goes through leaf and lug into the tape strip.',
        group='outer4',
    )
    m.add(
        'tape_strip',
        cut(box(x - 5.95, x - 4.45, y0 - 5, y0 + 5, 474, 490), hx(2.5, y0, 482, 600, 620)),
        'steel strip 1.5 mm',
        'M3 thread. Presses the end of the tape on the lug.',
        group='outer4',
    )
    m.screws.update({'M3x16 countersunk': 1, 'M4x10': 2})
    [m.hole('Roof body 1', 'z', (*p, 840.0), 4.5, 5, 'opening, through: hoist of the outer screen') for p in roof]
    m.may |= {(p, f'# outer leaf {i}') for p in ('lug', 'tape_strip') for i in (3, 4)}
    L.append(m)
    # inner screen: leaf 4 stands farthest from the drum. The tape goes over a small roller and down between leaves 3 and 4
    x, z = (
        1382.0,
        SCREEN['z_in'],
    )  # the drum stands between the post at x 1371 and the channel at 1393, the motor behind the post
    m = unit(
        'N17_Z3',
        'N17',
        'N17/Z3',
        'Inner leaf winch',
        'fixed',
        why + ' The tape passes over a roller, because leaf 4 stands behind the other four.',
        [],
        ['turns', 'rolls'],
    )
    xt = SCREEN['inner']
    r = (xt - 4, z + 2)  # the roller of 8 mm: its top is level with the upper side of the drum
    roof = [(1380.0, 2135.5), (1408.0, 2135.5)]
    b = cut(
        fuse(box(1367, 1416.6, w - 4, w, 795.5, up[0]), box(1373, 1416.6, w - 14, w, up[1], up[0])),
        hy(4, *r, w - 5, w + 1),
        *(hz(3.3, *p, 830, 836) for p in roof),
    )
    down = [box(xt - 0.05, xt + 0.05, y0 - 5, y0 + 5, 490, r[1]), box(x, r[0], y0 - 5, y0 + 5, z + 5.95, z + 6.05)]
    hoist(
        m,
        lie(('-z', x + GEAR['z']), ('x', w - GEAR['face']), ('-y', z + GEAR['y'])),
        b,
        'steel tape 10x0.05 mm, 0.6 m',
        down,
    )
    m.add(
        'roller',
        cut(hy(8, *r, w - 16.5, w - 4.5), hy(4.1, *r, w - 20, w)),
        'POM, turned',
        'Turns on the pin. Edges round, so that the tape does not catch.',
        group='rolls',
    )
    m.add('roller_pin', hy(4, *r, w - 16.5, w), BU, '', buy=True)
    m.screws['dowel pin 4x16'] += 1
    lug = cut(box(xt + 0.05, 1419.5, y0 - 4.6, y0 + 5, 474, 490), hx(3.4, y0, 482, 1410, 1430))
    m.add(
        'lug',
        lug,
        AL + ', bar',
        'On leaf 4, on the side of leaf 3, whose upper hook has a gap for it. Glued with epoxy and held by one screw M3 x 5 from the other side.',
        group='inner4',
    )
    m.add(
        'tape_strip',
        cut(box(xt - 1.5, xt - 0.05, y0 - 5, y0 + 5, 474, 490), hx(2.5, y0, 482, 1410, 1430)),
        'steel strip 1.5 mm',
        'M3 thread. Presses the end of the tape on the lug.',
        group='inner4',
    )
    m.screws.update({'M3x5 countersunk': 1, 'M4x10': 2})
    [m.hole('Roof body 1', 'z', (*p, 840.0), 4.5, 5, 'opening, through: hoist of the inner screen') for p in roof]
    m.may |= {(p, f'# inner leaf {i}') for p in ('lug', 'tape_strip') for i in (3, 4)}
    L.append(m)
    return L


def cups():
    """N03: the four cups hang in the platen by their own thread. The study had them touching it only."""
    m = one(
        'N03_cups',
        'N03',
        'platen',
        'lift',
        'Schmalz PFYN 20 SI-55, male thread G1/8, 8 mm long. It goes through the platen from below, the hose fitting above is its nut.',
        [],
    )
    m.replaces = []
    m.free = True
    for x in (945.0, 1055.0):
        for y in (2043.0, 2127.0):
            m.hole('platen', 'z', (x, y, 738.0), 10, 8, 'through: suction cup, G1/8')
            m.hole('platen', 'z', (x, y, 738.0), 22, 4.5, 'round pocket from above: fitting that holds the cup')
    m.screws.update({'push-in fitting G1/8 female, 6 mm hose': 4, 'sealing washer G1/8': 4})
    return [m]


def strap():
    """H-Datum-fixture: the gear motor of the lift lies on the gripper plate. A bent strap holds it, because a gearhead has no threads in its side."""
    m = one(
        'H-Datum-fixture_strap',
        'H-Datum-fixture',
        'Gripper',
        'lift',
        'A steel strap goes over the gearhead and under the edge of the plate. It pulls the gearhead down on its 3.3 mm spacer.',
        [],
    )
    m.replaces = []
    m.add(
        'strap',
        cut(
            fuse(
                box(1010, 1024, 2243, 2261, 616, 618),
                box(1010, 1024, 2259, 2261, 616, 681.4),
                box(1010, 1024, 2259, 2323, 679.4, 681.4),
                box(1010, 1024, 2321, 2323, 604, 681.4),
                box(1010, 1024, 2281, 2323, 604, 606),
            ),
            hz(4.5, 1017, 2251, 610, 625),
            hz(4.5, 1017, 2289, 600, 610),
        ),
        'steel 2 mm, bent',
        'Bend it 0.3 mm lower than the gearhead is high. Push it on from the end of the shaft before the pinion is fitted.',
    )
    m.hole('Gripper', 'z', (1017.0, 2251.0, 616.0), 3.3, 8, 'M4 thread, 7 deep, strap of the motor')
    m.hole('Gripper', 'z', (1017.0, 2289.0, 606.0), 3.3, 8, 'M4 thread, 7 deep, strap of the motor')
    m.screws['M4x8'] += 2
    return [m]


def filament():
    """H-Polymer: a cartridge with one spool, changed from the aisle, a geared extruder behind it on the shelf, and the tube to the head. The numbers of the tube are in filamentway.py, which checks them."""
    import filamentway as W

    m = unit(
        'H-Polymer_F7',
        'H-Polymer',
        'H-Polymer/F7',
        'dry feed encoder',
        'fixed',
        'Common geared extruder, 3 to 1, on a step motor. The cartridge holds one spool of 1 kg and a bag of drying agent. It stands on the shelf behind the aisle, where a person takes it by the handle.',
        ['sealed PLA cartridge'],
        ['spool'],
    )
    y0, zf = W.AXIS
    (xa, ya, za), (xb, yb, zb) = W.CARTRIDGE
    f = F(1, (xa + xb) / 2, za + 114.0)
    lid = yb - 3.9
    ax = [(a * 71.5, -85) for a in (-1, 1)]
    corner = [
        (a, x, b, z) for a, x in ((-1, xa + 7), (1, xb - 7)) for b, z in ((-1, za + 7), (1, zb - 7))
    ]  # the screws of the lid need something behind the wall of 4 mm
    # box, lid and hood are printed: nobody of us cuts and glues acrylic, and no list had bought any
    m.add(
        'cartridge',
        cut(
            fuse(
                cut(box(xa, xb, ya, lid - 0.1, za, zb), box(xa + 4, xb - 4, ya + 4, yb, za + 4, zb - 4)),
                *(
                    box(*sorted((x + 5 * a, x - 5 * a)), ya + 2, lid - 0.1, *sorted((z + 5 * b, z - 5 * b)))
                    for a, x, b, z in corner
                ),
                *(f.cy(16, *u, ya + 3, ya + 14) for u in ax),
            ),
            hx(10, y0, zf, xb - 5, xb + 1),
            *(hx(4.5, y0, z, xa - 1, xa + 5) for z in (985.0, 1081.0)),
            *(hy(4.0, x, z, lid - 7.5, lid + 1) for _, x, _, z in corner),
            *(f.cy(8.1, *u, ya + 4, ya + 15) for u in ax),
        ),
        'PETG, printed',
        'One piece, printed with its opening up and with four lines of wall, so that no damp air comes through. Press the four inserts into the corner posts with a soldering iron. The spool stands on two rollers.',
    )
    m.add(
        'lid',
        cut(
            box(xa, xb, lid, yb, za, zb),
            *(hy(3.4, x, z, lid - 1, yb + 1) for x in (xa + 7, xb - 7) for z in (za + 7, zb - 7)),
            *(f.cy(8.2, *u, lid - 1, yb + 1) for u in ax),
            Part.makeSphere(2.6, V(760, yb + 1.0, 935)),
        ),
        'PETG, printed',
        'Print it flat. Foam seal 1 mm all round. Four thumb screws. A small dimple for the ball that holds the cartridge in its place.',
    )
    m.screws['thumb screw M3x8'] += 4
    m.screws['insert M3x5.7 for heat'] += 4
    m.screws['foam seal 1x6 mm, self-adhesive, 1 m'] += 1
    m.screws['drying agent bag 50 g'] += 1
    for a, u in zip((-1, 1), ax):
        m.add(f'axle_{a}', f.cy(8, *u, ya + 4, yb), 'steel, 8 mm rod', 'Glued into its ring in the cartridge.')
        [
            m.add(f'roller_{a}_{j}', cut(f.cy(22, *u, w, w + 7), f.cy(8, *u, w - 1, w + 8)), BU, '608', buy=True, group='spool')  # fmt: skip
            for j, w in enumerate((ya + 19, ya + 73))
        ]
        m.screws['bearing 608'] += 2
    m.add('spool', cut(f.cy(200, 0, 0, ya + 15, ya + 84), f.cy(55, 0, 0, ya + 3, ya + 93)), BU, '', buy=True, group='spool')  # fmt: skip
    m.add(
        'nipple',
        cut(fuse(hx(16, y0, zf, xb - 6.4, xb - 4.1), hx(9.8, y0, zf, xb - 5, xb + 7)), hx(2.4, y0, zf, xb - 9, xb + 9)),
        'POM, turned',
        'Way out of the filament, glued into the cartridge. Break both edges of the bore. Before the cartridge goes in, 50 mm of filament stand out here, cut at a slant.',
    )
    m.add(
        'handle',
        fuse(
            box(xa - 28, xa - 20, y0 - 8, y0 + 8, 975, 1091),
            *(box(xa - 21, xa - 0.1, y0 - 8, y0 + 8, z - 6, z + 6) for z in (985.0, 1081.0)),
        ).cut(fuse(*(hx(3.3, y0, z, xa - 13, xa) for z in (985.0, 1081.0)))),
        'PETG, printed',
        'Bow handle. Two M4 screws from inside the cartridge cut their threads into it.',
    )
    m.screws['M4x16'] += 2
    # the dock: one block of aluminium. Of steel sheet it would be bent, but the mills cut every such part from a block, and in steel that took 40 hours
    s0, z1 = W.SHELF, W.SHELF + 4
    m.add(
        'dock',
        cut(
            fuse(
                box(687, 1029, ya - 1.5, yb + 1.5, s0, z1),
                box(687, 724, 1754, 1889, s0, z1),
                box(936, 1029, 1754, 1889, s0, z1),
                box(728, 930, ya - 5.5, ya - 1.5, s0, 942),
                box(728, 930, yb + 1.5, yb + 5.5, s0, 942),
                box(936, 940, y0 - 30, y0 + 30, s0, 984),
            ),
            box(940, 1000, y0 - 31, y0 + 22, s0 - 1, z1 + 1),
            hx(14, y0, zf, 930, 945),
            *(hx(3.4, y0 + a, zf, 930, 945) for a in (-11.5, 11.5)),
            hy(5.0, 760, 935, yb, yb + 7),
            *(hz(5.5, x, y, s0 - 1, z1 + 1) for x, y in ((705, 1760), (705, 1883), (950, 1767), (950, 1875))),
            *(hz(3.3, x, 1880, s0 - 1, z1 + 1) for x in (970, 1022)),
        ),
        'EN AW-6082',
        'Mill it from one block, the two guides and the stop stay standing on a floor of 4 mm. Two M4 threads for the bracket of the extruder, one M6 thread in the guide for the spring plunger. Two strips of PTFE tape on the floor let the cartridge slide.',
    )
    m.screws['M5x12'] += 4
    m.screws['M5 rivet nut, steel'] += 2
    m.screws['spring plunger M6'] += 1
    m.screws['PTFE tape 10 mm, 5 m'] += 1
    m.add('plunger', hy(6, 760, 935, yb + 0.2, yb + 14), BU, 'spring plunger M6', buy=True)
    m.add(
        'funnel',
        cut(
            box(940.1, 963, y0 - 15, y0 + 15, zf - 12, zf + 12),
            hx(14, y0, zf, 939, 943.5),
            Part.makeCone(7, 1.25, 12, V(943.4, y0, zf), V(1, 0, 0)),
            hx(2.5, y0, zf, 950, 970),
            *(hx(2.5, y0 + a, zf, 939, 950) for a in (-11.5, 11.5)),
        ),
        'PETG, printed',
        'Funnel. It leads the loose end of the filament into the extruder. Print it with the wide end down. The two screws cut their threads into it.',
    )
    m.screws['M3x10 countersunk'] += 2
    # the motor is on the side of the guide, the filament passes 23 mm in front of its face and 4.25 mm above its shaft, as the maker of the extruder draws it
    g, face = F(1, 999.0, zf - 4.25), y0 + 23.0
    m.add(
        'bracket',
        cut(
            fuse(box(966, 1027, face, face + 4, z1, 980), box(966, 1027, face, 1888, z1, z1 + 4)),
            *seat(g, 'S', 0, 0, face - 5, face + 8, 0, 0),
            *(hz(4.5, x, 1880, z1 - 1, z1 + 5) for x in (970, 1022)),
        ),
        'steel sheet 4 mm, bent',
        'Motor and extruder clamp it between them. It is screwed to the dock before the motor goes on.',
    )
    m.screws['M4x8'] += 2
    motor(m, g, 'S', 0, 0, face + 4, 1, 0, shaft=20)
    m.add('extruder', cut(box(966, 1029, face - 33, face - 0.1, zf - 25, zf + 17), g.cy(24, 0, 0, face - 40, face + 1), hx(4.1, y0, zf, 960, 1035)), BU, '', buy=True)  # fmt: skip
    m.screws['extruder BMG type, 1.75 mm, right hand'] += 1
    m.screws['M3x35'] += 3
    # the tube: down through the shelf in a printed guide, under it and through the hood to the head
    d = V(*W.down())
    p = V(*W.HOLE, s0 - 1)
    cyl = lambda dia, a, b: Part.makeCylinder(dia / 2, b - a, p + d * a, d)
    ears = [(1125.0, 2007.0), (1153.0, 1969.0)]
    m.add(
        'tube_guide',
        cut(
            fuse(
                box(1113, 1165, 1957, 2019, s0, s0 + 4),
                cyl(16, -36, 0).common(box(1100, 1180, 1930, 2030, s0 + 0.5, 960)),
                cyl(W.GUIDE, -10, 42),
            ),
            cyl(4.6, -60, 60),
            *(hz(4.5, *q, s0 - 1, s0 + 5) for q in ears),
            *(hz(9, *q, s0 + 4, s0 + 40) for q in ears),
        ),
        'PETG, printed',
        'Print it standing on its slanted end. The tube slides through it, so clear the bore with a 4.6 mm drill and round both ends.',
    )
    m.screws['M4x10'] += 2
    m.screws['M4 rivet nut, steel'] += 2
    m.screws['PTFE tube 2x4 mm, 1 m, with two push fittings'] += 1
    (hx0, hy0, hz0), (hx1, hy1, hz1) = W.HOOD
    rim = [(x, y) for x in (hx0 - 6, hx1 + 6) for y in (hy0 + 30, hy1 - 30)]
    m.add(
        'hood',
        cut(
            fuse(
                cut(
                    box(hx0, hx1, hy0, hy1, hz0, hz1), box(hx0 + 1.6, hx1 - 1.6, hy0 + 1.6, hy1 - 1.6, hz0 - 1, hz1 - 1)
                ),
                *(box(*sorted((x, x + a * 12)), hy0, hy1, hz0, hz0 + 1.6) for x, a in ((hx0, -1), (hx1, 1))),
            ),
            box(*W.SLIT, hy0 - 1, hy0 + 2, hz1 - 17, hz1 - 1),
            *(hz(3.4, *q, hz0 - 1, hz0 + 2) for q in rim),
        ),
        'PETG, printed',
        'Closes the window in the lid. Print it with its roof down, with support under the two rims. The tube comes in through the slit, and the extractor draws a little air in there. Round the edges of the slit with a file, so that they do not cut the tube.',
    )
    m.screws['M3x6'] += 4
    [m.hole(f'lid body {1 if q[0] < W.WINDOW[0][0] else 2}', 'z', (*q, hz0), 2.5, 6, 'M3 thread, through, hood over the window') for q in rim]  # fmt: skip
    m.add('tube_above_the_head', hz(4, *W.HEAD, W.TOP - 32.5, W.TOP + 40), BU, '', buy=True, group='x')
    m.may |= {
        ('bracket', 'motor_pilot'),
        ('extruder', 'motor_shaft'),
        ('plunger', 'dock'),
        ('plunger', 'lid'),
        ('tube_above_the_head', '# sliding barrel'),
        *(
            ('tube_above_the_head', f'# {no} {item} {role}') for no, item, role, q in W.guides() if any(map(W.good, q))
        ),  # through a hole of its own: FIXED in extend.py
        (
            'tube_guide',
            '# neighbour',
        ),  # through the shelf: inputs/shelf_holes.csv, filamentway.py looks at the hole and the ribs
    }
    return [m]


def print_head():
    """H-Polymer: what stands between the barrel and the bed. A bought heat break and a bought long nozzle meet in a block of our own."""
    import filamentway as W

    m = one(
        'H-Polymer_head',
        'H-Polymer',
        'heater',
        'head',
        'The drawn head had a solid barrel with a screw on its axis, so no plastic could reach the nozzle, and its heater sat in plastic (F242).',
        ['nozzle'],
    )
    x, y = W.HEAD
    z0, z1, low = 654.9, 674.4, 648.4
    m.add(
        'block',
        cut(
            box(x - 13, x + 13, y - 12, y + 12, z0, z1),
            hz(5.0, x, y, z0 - 1, z1 + 1),
            hy(6.05, x - 8.5, 664.6, y - 13, y + 9),
            hz(2.5, x - 8.5, y - 6, 664.6, z1 + 1),
            *(hy(3.3, x + a, z, y - 13, y - 5) for a, z in ((0.5, 659.9), (8.7, 664.7), (0.5, 669.5))),
        ),
        AL,
        'M6 thread right through for nozzle and heat break. Bore 6.05 for the heater cartridge, held by a grub screw M3. Three M4 threads, 6 deep, for two thermocouples of the controller and the one of the limit relay (F30). Leave it bare.',
    )
    m.add('cartridge_heater', hy(6, x - 8.5, 664.6, y - 11.5, y + 8.5), BU, 'ACC02HTR41740', buy=True)
    m.add(
        'nozzle',
        cut(fuse(hz(7, x, y, low + 2, z0 - 0.5), hz(2, x, y, low, low + 3), hz(5, x, y, low + 3, low + 21)), hz(0.4, x, y, low - 1, low + 22)),  # fmt: skip
        BU,
        'long nozzle 0.4 mm, M6, 21 mm',
        buy=True,
    )
    t = low + 21  # nozzle and heat break meet here, inside the block
    m.add(
        'heat_break',
        cut(fuse(hz(5, x, y, t, t + 5), hz(3, x, y, t + 4, t + 8), hz(6, x, y, t + 7, t + 17.7), hz(5, x, y, t + 17, t + 22.7)), hz(2, x, y, t - 1, t + 24)),  # fmt: skip
        BU,
        'titanium, M7 above, M6 below',
        buy=True,
    )
    m.add(
        'cooling_plate',
        cut(
            box(x + 9.1, x + 12.1, y - 79, y + 39, 684, 753),
            *(Part.makeCone(1.7, 3.2, 1.7, V(x + 10.4, y + a, z), V(1, 0, 0)) for a, z in ((-5.5, 700), (5.5, 716))),
            *(hx(3.4, y + a, z, x + 9, x + 13) for a, z in ((-5.5, 700), (5.5, 716))),
        ),
        AL + ', plate 3 mm',
        'Gives the heat of the barrel to the air. Clear anodised, because that radiates better. A little heat sink paste under it.',
    )
    m.screws['M3x8 countersunk'] += 2
    m.screws['grub screw M3x4'] += 1
    m.screws['M4x6'] += 3
    m.screws['long nozzle 0.4 mm, M6 x 21 mm, hardened steel, for filament of 1.75 mm'] += 1
    m.screws[
        'heater cartridge 24 V 50 W, 6 mm'
    ] += 1  # its three thermocouples are in supply.py, like those of every heater
    m.screws['heat break M7/M6 for filament of 1.75 mm, titanium'] += 1
    m.screws['push-in coupling to press into 8 mm bore, for tube of 4 mm'] += 1
    b = 'sliding barrel'
    m.hole(b, 'z', (x, y, 800.0), 4.2, 130, 'through, filament tube, ream it smooth')
    m.hole(b, 'z', (x, y, 800.0), 8.0, 6, '8H7, push-in coupling pressed in')
    [
        m.hole(b, 'x', (x + 9, y + a, z), 2.5, 6, 'M3 thread, 5 deep, cooling plate')
        for a, z in ((-5.5, 700), (5.5, 716))
    ]
    m.hole(b, 'z', (x, y, 676.4), 6.0, 19, 'M7 thread, 17 deep, heat break')
    m.may |= {('nozzle', 'block'), ('heat_break', 'block'), ('cartridge_heater', 'block')}
    return [m]


def twin(m, xm, names, old='a', new='b'):
    """The same unit mirrored at x = xm. names: old part or group name -> name on the other side."""
    w = lambda n: names.get(
        n, n.replace('-1', '1', 1) if n.startswith('-1') else n[:-2] + '1' if n.endswith('-1') else n
    )
    q = M(m.name[:-1] + new, m.machine, m.axis, w(m.item), w(m.group), '', 0, 1, m.why)
    q.screws = C.Counter(m.screws)
    q.spin = [w(s) for s in m.spin]
    q.replaces = [w(r) for r in m.replaces]
    q.may = {(a_, '# ' + w(b_[2:]) if b_.startswith('# ') else b_) for a_, b_ in m.may}
    q.ride = {w(k): w(v) for k, v in getattr(m, 'ride', {}).items()}
    q.parts = [dict(p, s=p['s'].mirror(V(xm, 0, 0), V(1, 0, 0)), group=w(p['group'])) for p in m.parts]
    q.holes = [dict(h, part=w(h['part']), x=round(2 * xm - h['x'], 2)) for h in m.holes]
    q.notes = ['Mirror image of the other side.']
    return [m, q]


def press():
    """N07: crimp press 5 kN. Ball screw above, four tie rods clamp head, column, arm, spine and lower arm into one frame."""
    s = '-1'
    x, y = 903.0, 2231.5
    f = F(2, x, y)
    m = unit(
        'N07_press_a',
        'N07',
        'N07/Z5',
        s + 'servo',
        'fixed',
        'The ram pushes 5 kN. The old frame was held by M4 screws. Four M8 rods, 12 kN each, now hold the whole stack: 864 Nm against 340 Nm that try to open it.',
        [s + 'applicator', s + 'press ram'],
        ['turns'],
    )
    R = [(-59.0, -13.0), (-59.0, 13.0), (-41.0, -13.0), (-41.0, 13.0)]
    ram = 'ram-1'
    m.add(
        'column',
        cut(
            f.bx(-68, -29, -22, 22, 685, 790), *(f.cy(9, *p, 680, 800) for p in R), f.bx(-36, -28, -5.1, 5.1, 680, 800)
        ),
        ST + ', flat bar 40x45',
        'Both ends milled square and parallel within 0.02 mm. The groove guides the tongue of the ram plate.',
    )
    m.add(
        'head',
        cut(
            f.bx(-68, 34, -30, 30, 790, 814),
            *(f.cy(9, *p, 780, 820) for p in R),
            f.cy(26.1, 0, 0, 789, 799.06),
            f.cy(15, 0, 0, 780, 820),
            bore(f, 28, 806, 815),
            *(f.cy(5, u, v, 802, 815) for u in (-26, 26) for v in (-23, 23)),
        ),
        ST + ', flat bar 60x25',
        'Seat for the thrust bearing below, seat 28H7 for the bearing 6001 above. Four M6 threads for the motor stand.',
    )
    for i, p in enumerate(R):
        m.add(f'tie_rod_{i + 1}', f.cy(8, *p, 487, 826), BU, '', buy=True)
        m.may |= {
            (f'tie_rod_{i + 1}', '# -1lower arm'),
            (f'tie_rod_{i + 1}', '# -1spine'),
            (f'tie_rod_{i + 1}', '# -1upper arm'),
        }
        m.screws['threaded rod M8, 8.8, 339 mm'] += 1
        m.screws['nut M8, high'] += 1
        m.screws['washer M8, hardened'] += 1
        m.hole('-1upper arm', 'z', f.p(*p, 685), 9, 36, 'opening, through: tie rod')
        m.hole('-1spine', 'z', f.p(*p, 649), 9, 137, 'opening, through: tie rod, drilled from both ends')
        m.hole('-1lower arm', 'z', f.p(*p, 512), 6.8, 28, 'M8 thread, 25 deep, tie rod')
    m.hole('-1upper arm', 'z', (x, y, 685.0), 28, 36, 'through, H7, for two bushes 25x28x15')
    [
        m.add(f'bush_{i}', cut(f.cy(28, 0, 0, w, w + 15), f.cy(25.02, 0, 0, w - 1, w + 16)), BU, '', buy=True)
        for i, w in enumerate((649.5, 669.5))
    ]
    m.screws['bush 25x28x15'] += 2
    m.add(
        'ram',
        cut(
            fuse(f.cy(25, 0, 0, 629, 738), f.cy(48, 0, 0, 730, 738)),
            f.cy(17, 0, 0, 684, 740),
            f.cy(10, 0, 0, 628, 645),
            *(f.cy(4.2, *pol(19, 30 + 60 * i), 729, 739) for i in range(6)),
            Part.makeCylinder(2.1, 14, V(*f.p(0, -13, 637)), V(0, 1, 0)),
        ),
        'steel C45, turned, 25h6 ground',
        'Bore 10H7 below for the shank of the crimp punch, held by an M5 set screw. Six M5 threads for the ball nut.',
        group=ram,
    )
    m.screws['set screw M5x8'] += 1
    m.add(
        'ram_plate',
        cut(
            fuse(f.cy(48, 0, 0, 738, 744), f.bx(-35.8, 0, -5, 5, 738, 744)),
            f.cy(17, 0, 0, 730, 750),
            *(f.cy(5.5, *pol(19, 30 + 60 * i), 730, 750) for i in range(6)),
        ),
        'steel 6 mm, laser cut',
        'Its tongue runs in the groove of the column and keeps the ram from turning. Grease it.',
        group=ram,
    )
    m.add(
        'ball_nut',
        cut(fuse(f.cy(48, 0, 0, 744, 754), f.cy(28, 0, 0, 754, 786)), f.cy(16.2, 0, 0, 740, 790)),
        BU,
        '',
        buy=True,
        group=ram,
    )
    m.screws['ball nut SFU1605'] += 1
    m.screws['M5x20'] += 6
    m.add(
        'screw',
        fuse(f.cy(16, 0, 0, 690, 790.05), f.cy(12, 0, 0, 790, 834)),
        BU,
        'Ball screw 1605, 144 mm: end turned to 12h6 over 44 mm, M12x1 thread at 814 to 822.',
        buy=True,
        group='turns',
    )
    m.screws['ball screw 1605, 144 mm, one end turned'] += 1
    m.screws['lock nut M12x1'] += 1
    bearing(m, f, '51101', 790.05, tag='_thrust')
    bearing(m, f, '6001', 806, tag='_top')
    m.add('lock_nut', cut(f.cy(22, 0, 0, 814.2, 820), f.cy(12, 0, 0, 810, 825)), BU, '', buy=True, group='turns')
    for i, (u, v) in enumerate(((-26, -23), (26, -23), (-26, 23), (26, 23))):
        post(m, f, 6, 12, u, v, 814, 862, f'stand_{i + 1}')
    m.add(
        'motor_plate',
        cut(
            f.bx(-34, 34, -31, 31, 862, 872),
            f.cy(40, 0, 0, 860, 880),
            *(f.cy(6.6, u, v, 860, 880) for u in (-26, 26) for v in (-23, 23)),
            *(f.cy(11.5, u, v, 865.4, 873) for u in (-26, 26) for v in (-23, 23)),
        ),
        AL + ', plate 10 mm',
        'Four holes for the gearhead: mark them from the gearhead that was delivered.',
    )
    m.screws['M6x70'] += 4
    m.screws['M5x16'] += 4
    motor(m, f, 'P5', 0, 0, 872, 1, 0, shaft=35)
    m.add(
        'coupling',
        cut(f.cy(30, 0, 0, 821, 860), f.cy(12, 0, 0, 820, 836), f.cy(14, 0, 0, 836, 861)),
        BU,
        '',
        buy=True,
        group='turns',
    )
    m.screws['coupling 30x39, 12 to 14 mm, for 9 Nm'] += 1
    m.add(
        'die_holder',
        cut(
            box(884, 922, 2211.5, 2251.5, 512, 582),
            box(893, 913, 2221.5, 2241.5, 560, 583),
            *(hz(4.5, a, b, 500, 590) for a, b in ((889, 2216.5), (917, 2246.5))),
            *(hz(8.2, a, b, 530, 590) for a, b in ((889, 2216.5), (917, 2246.5))),
            hx(4.2, y, 570, 880, 900),
        ),
        ST + ', flat bar 40x40',
        'Pocket 20 x 20 x 22 for the lower crimp die, held by an M5 set screw. Set it under the ram before the two dowel pins are drilled.',
    )
    m.screws['M4x30'] += 2
    m.screws['dowel pin 5x20'] += 2
    m.screws['set screw M5x8'] += 1
    m.screws['crimp die and punch for the terminal, one set'] += 1
    [
        m.hole('-1lower arm', 'z', (a, b, 512.0), 3.3, 12, 'M4 thread, 10 deep, die holder')
        for a, b in ((889, 2216.5), (917, 2246.5))
    ]
    m.may |= {
        ('ram', 'screw'),
        ('ram_plate', 'screw'),
        ('ball_nut', 'screw'),
        ('coupling', 'screw'),
        ('coupling', 'motor_shaft'),
        ('lock_nut', 'screw'),
        ('coupling', 'lock_nut'),
    }
    return twin(m, 1025.0, {'ram-1': 'ram1'})


def indexer():
    """N07: pushes the strip of terminals on, 4 mm a step, by a wheel with ten pins."""
    f = F(0, 2169.0, 575.4)
    m = unit(
        'N07_F12_a',
        'N07',
        'N07/F12',
        '-1strip indexer',
        'fixed',
        'A wheel with ten pins at 4 mm sits straight on the motor: 40 mm a turn. It takes cut strips of up to 40 terminals. A whole reel would need 250 mm more room in front.',
        [],
        ['turns'],
    )
    m.add(
        'cheek',
        cut(
            box(881, 886, 2130, 2208, 468, 598),
            *seat(f, 'S', 0, 0, 880, 887, 0, 0),
            *(hx(4.5, yy, zz, 880, 887) for yy, zz in ((2138, 478), (2200, 478), (2138, 566), (2200, 566))),
        ),
        AL + ', plate 5 mm',
        'Carries the motor, the table and the foot.',
    )
    motor(m, f, 'S', 0, 0, 881, -1, 0, shaft=24)
    m.screws['M3x8'] += 4
    m.screws['M4x12'] += 4
    m.add(
        'foot',
        cut(
            box(886, 910, 2130, 2208, 468, 488),
            *(hz(4.5, 900, yy, 460, 490) for yy in (2146, 2192)),
            *(hz(8.2, 900, yy, 480, 490) for yy in (2146, 2192)),
            *(hx(3.3, yy, 478, 886, 898) for yy in (2138, 2200)),
        ),
        AL + ', flat bar',
        '',
    )
    m.screws['M4x16'] += 2
    [
        m.hole('bed', 'z', (900.0, yy, 468.0), 3.3, 8, 'M4 thread, 7 deep, foot of the strip feeder')
        for yy in (2146, 2192)
    ]
    m.add(
        'table',
        cut(
            box(886, 912, 2130, 2208, 558, 581.8),
            box(887.5, 897.5, 2160, 2178, 550, 590),
            box(886, 887.6, 2160, 2178, 550, 590),
            hx(8, 2169, 575.4, 880, 907),
            *(hx(3.3, yy, 566, 886, 898) for yy in (2138, 2200)),
            *(hz(2.5, xx, yy, 572, 583) for xx, yy in ((889, 2136), (889, 2202), (909.6, 2136), (909.6, 2202))),
        ),
        AL + ', flat bar',
        'The strip lies on it, its edge with the holes over the wheel.',
    )
    w = fuse(
        f.cy(12.4, 0, 0, 888.5, 893),
        *(
            Part.makeCylinder(
                0.7,
                1.6,
                V(*f.p(6.0 * math.cos(math.radians(36 * i)), 6.0 * math.sin(math.radians(36 * i)), 890.5)),
                V(0, math.cos(math.radians(36 * i)), math.sin(math.radians(36 * i))),
            )
            for i in range(10)
        ),
        f.cy(12, 0, 0, 893, 897),
    )
    m.add(
        'pin_wheel',
        cut(w, f.cy(5, 0, 0, 880, 900), f.across(2.5, 0, 0, 895, 8)),
        'steel, turned, with ten pins 1.4 mm',
        'Bore 5H7, M3 set screw. The pins fit the holes of the strip: check pitch and hole against the strip that was delivered.',
        group='turns',
    )
    m.screws['set screw M3x3'] += 1
    m.add(
        'cover',
        (
            cut(
                box(886, 912, 2132, 2206, 581.8, 590),
                box(888, 911, 2120, 2210, 581, 585.6),
                box(887.9, 897.5, 2158, 2180, 580, 588),
                *(hz(3.4, xx, yy, 570, 591) for xx, yy in ((889.9, 2136), (889.9, 2202))),
            )
            if False
            else cut(
                box(886, 912, 2132, 2206, 581.8, 592),
                box(890.5, 908, 2120, 2210, 581, 587.6),
                box(887.5, 897.5, 2160, 2178, 580, 588.5),
                *(hz(2.9, xx, yy, 570, 593) for xx, yy in ((889, 2136), (889, 2202), (909.6, 2136), (909.6, 2202))),
            )
        ),
        'PETG, printed',
        'Tunnel for the strip.',
    )
    m.screws['M2.5x14'] += 4
    m.may |= {('pin_wheel', 'motor_shaft')}
    return twin(m, 1025.0, {})


def wire_drive():
    """N07: rubber roll straight on a strong step motor, second roll on a sprung lever."""
    f = F(2, 818.0, 2415.5)
    m = unit(
        'N07_F13',
        'N07',
        'N07/F13',
        'drive base',
        'fixed',
        'Roll 30 mm on the motor shaft: 94 mm of wire a turn. The second roll presses with 40 N.',
        ['encoder roll -1', 'encoder roll 1'],
        ['turns', 'idle'],
    )
    P = [(-28.0, -36.5), (20.0, -36.5), (-28.0, 39.5), (20.0, 39.5)]
    m.add(
        'plate',
        cut(
            f.bx(-34, 25, -42, 57, 555, 561),
            *seat(f, 'N23', 0, 0, 550, 565, 0, 0),
            *(f.cy(4.5, *p, 550, 565) for p in P),
            f.cy(4.2, -24, 32, 550, 565),
            *(f.cy(3.3, u, 52, 550, 565) for u in (10, 21)),
        ),
        AL + ', plate 6 mm',
        'Stands on four spacers over the motor.',
    )
    m.screws['M5x16'] += 4
    motor(m, f, 'N23', 0, 0, 555, -1, 0, shaft=21)
    for i, p in enumerate(P):
        post(m, f, 4, 10, *p, 468, 555, f'post_{i + 1}')
        m.hole('bed', 'z', f.p(*p, 468.0), 3.3, 8, 'M4 thread, 7 deep, post of the wire drive')
    m.screws['M4x100 countersunk'] += 4
    m.add(
        'hub',
        cut(f.cy(20, 0, 0, 562, 603), f.cy(8, 0, 0, 550, 578.5), f.across(3.3, 0, 0, 570, 12)),
        'steel, turned',
        'Bore 8H7, M4 set screw on the flat of the shaft.',
        group='turns',
    )
    m.screws['set screw M4x5'] += 1
    m.add(
        'tyre',
        cut(f.cy(30, 0, 0, 568, 602), f.cy(20, 0, 0, 550, 610)),
        'polyurethane tube 20x30',
        'Pressed on, ground round on the running shaft.',
        group='turns',
    )
    m.add(
        'lever',
        cut(
            f.slab([(-24, 32, 7), (0, 32, 9), (22, 34, 5)], 561.2, 567.2),
            f.cy(6.05, -24, 32, 550, 570),
            f.cy(6.8, 0, 32, 550, 570),
        ),
        ST + ', plate 6 mm',
        'Turns on a shoulder screw. M8 thread for the pin of the roll.',
    )
    m.screws['shoulder screw 6x8 M5'] += 1
    m.add('shoulder_screw', fuse(f.cy(6, -24, 32, 561, 567.4), f.cy(10, -24, 32, 567.4, 571)), BU, '', buy=True)
    m.add(
        'roll_pin',
        fuse(f.cy(8, 0, 32, 561.5, 600), f.cy(12, 0, 32, 567.2, 568.2)),
        'steel, turned, 8h6',
        'M8 thread below, ring groove above.',
    )
    m.add(
        'idle_roll',
        cut(f.cy(30, 0, 32, 569, 599), f.cy(16.02, 0, 32, 560, 605)),
        'POM, turned',
        'Bore 16H7 for two bearings 688. V groove 1 mm deep at the height of the wire.',
        group='idle',
    )
    [bearing(m, f, '688', w, 0, 32, f'_{i + 1}', group='idle') for i, w in enumerate((569.5, 593.5))]
    m.screws['shaft ring 8x0.8'] += 1
    m.add(
        'spring_block',
        (
            cut(
                f.bx(4, 25, 46, 57, 561, 575),
                *(f.cy(4.5, u, 52, 560, 570.5) for u in (10, 21)),
                *(f.cy(8.2, u, 52, 570.4, 576) for u in (10, 21)),
                Part.makeCylinder(2.1, 20, V(*f.p(15.5, 40, 566)), V(0, 1, 0)),
            )
            if False
            else cut(
                f.bx(4, 27, 47.6, 57, 561, 575),
                *(f.cy(4.5, u, 52, 560, 576) for u in (10, 21)),
                Part.makeCylinder(2.1, 20, V(*f.p(15.5, 40, 566)), V(0, 1, 0)),
            )
        ),
        AL + ', bar',
        'M5 set screw sets the spring.',
    )
    m.screws['M4x20'] += 2
    m.screws['set screw M5x16'] += 1
    m.screws['compression spring 0.8x6x15'] += 1
    m.may |= {('hub', 'motor_shaft'), ('hub', 'motor_pilot'), ('roll_pin', 'lever')}
    return [m]


# mm of bare wire. The maker of the terminal of the first product asks for 2.54 to 2.92 (Product/SB8/README.md)
STRIP = 2.7


def scorer():
    """N07: strips 2.7 mm. Two levers with V blades, closed by a fixed cam bar while the slide pulls the head outwards."""
    y = 2336.5
    more = STRIP - 2.4  # the levers were drawn for 2.4 mm
    g = 'strip-1'
    m = unit(
        'N07_scorer_a',
        'N07',
        'N07/X1',
        '-1vacuum scorer',
        g,
        'The slide moves 6 mm outwards: 0.8 mm to close, 2.1 mm to cut the insulation all round, 3.1 mm to pull it off. The wire comes in from above between the open blades.',
        [],
        [],
    )
    m.item = '-1vacuum scorer'
    b = box(884, 908, y - 13.5, y + 13.5, 536, 566)
    b = cut(
        b,
        box(880, 915, y - 5.3, y + 5.3, 543, 567),
        box(892, 903, y - 12.6, y + 12.6, 543, 567),
        *(hx(4.02, y + s * 8.5, 559.7, 880, 915) for s in (1, -1)),
        *(hz(4.5, 895, y + s * 8.6, 530, 545) for s in (1, -1)),
        *(hx(2.05, y + s * 9.5, 548, 900, 909) for s in (1, -1)),
        hx(2.05, y + 9.6, 554.5, 902, 909),
    )
    m.add(
        'body',
        b,
        AL + ', bar',
        'Two walls carry the pins of the levers. Screwed to the slide before the levers go in.',
        group=g,
    )
    m.screws['M4x10 low head'] += 2
    for s, n in ((1, 'left'), (-1, 'right')):
        P = lambda L: L if s > 0 else [(-u, v, r) for u, v, r in L]
        h = F(0, y, 0.0)
        lv = fuse(
            h.slab(P([(7.95, 547, 2.9), (8.5, 559.7, 4.0)]), 893, 898),
            h.slab(P([(8.5, 559.7, 4.0), (8.8, 577, 2.7)]), 893, 898),
            box(893, (909.2 if s > 0 else 910.3) + more, *sorted((y + s * 4.2, y + s * 11.5)), 575, 590),
        )
        lv = cut(
            lv,
            hx(4.02, y + s * 8.5, 559.7, 880, 915),
            hx(2.5, y + s * 7.95, 547, 880, 915),
            *(hx(1.6, y + s * 8.6, z, 903, 912) for z in (578.5, 587.5)),
        )
        m.add(
            f'lever_{n}',
            lv,
            'steel C45, milled',
            'Arms 25.3 and 12.7 mm: the blade moves twice as far as the roller.',
            group=g,
        )
        m.add(f'pin_{n}', hx(4, y + s * 8.5, 559.7, 884, 908), BU, '', buy=True, group=g)
        m.screws['dowel pin 4x24'] += 1
        m.add(
            f'roller_{n}',
            cut(hx(8, y + s * 7.95, 547, 898.4, 901.4), hx(3, y + s * 7.95, 547, 890, 905)),
            BU,
            'MR83',
            buy=True,
            group=g,
        )
        m.screws['bearing MR83 (3x8x3)'] += 1
        m.screws['M3x8 low head'] += 1
        x0 = (909.25 if s > 0 else 910.35) + more
        vb = Part.Face(
            Part.makePolygon(
                [
                    V(x0, y + s * a, z)
                    for a, z in (
                        (1.1, 581),
                        (1.1, 583.88),
                        (2.22, 585),
                        (1.1, 586.12),
                        (1.1, 588.5),
                        (4.0, 590),
                        (11.5, 590),
                        (11.5, 575),
                        (4.0, 575),
                        (1.1, 581),
                    )
                ]
            )
        ).extrude(V(1.0, 0, 0))
        m.add(
            f'blade_{n}',
            cut(vb, *(hx(2.2, y + s * 8.6, z, 900, 915) for z in (578.5, 587.5))),
            'tool steel 1.2842, 1 mm, hardened',
            'V of 90 degrees, ground sharp from the outside. Try first with a strip from a bought V blade.',
            group=g,
        )
        m.screws['M2x5 countersunk'] += 2
    P = [(918.0, -4.5), (912.0, -4.5), (912.0, -3.83), (898.4, -3.83), (897.6, -4.13), (895.5, -4.48), (886.0, -4.5)]
    P += [(a, -b) for a, b in P[::-1]]
    W = [V(a, y + b, 545) for a, b in P]
    m.add(
        'cam_bar',
        cut(Part.Face(Part.makePolygon(W + W[:1])).extrude(V(0, 0, 4)), hz(3.3, 915, y, 540, 550)),
        'steel, bright flat 9x4',
        'Stands still. Oil it lightly. The last 0.35 mm of its width sets the depth of the cut: lap it to size on sample wires.',
        group='fixed',
    )
    m.screws['M4x12'] += 1
    m.add(
        'bridge',
        cut(
            box(912.2, 917.8, 2311.5, 2361.5, 536, 545),
            box(911, 919, 2321, 2352, 535, 538.5),
            *(hz(3.4, 915, a, 530, 546) for a in (2314.5, 2358.5)),
            hz(4.5, 915, y, 530, 546),
        ),
        'steel, bright flat',
        'Across the slide. Screwed to the two strips of the housing: drill them together.',
        group='fixed',
    )
    m.screws['M3x14'] += 2
    # a cup hangs in the channel of the body, above the cam bar. It slides out towards the wire, below the blades
    m.add(
        'cup',
        cut(
            fuse(box(886, 911, y - 4, y + 4, 552, 574.5), box(908, 910.5, y - 4, y + 13, 552.5, 565)),
            box(887, 910, y - 3, y + 3, 553.2, 576),
            hx(2.7, y + 9.6, 554.5, 905, 912),
        ),
        'PETG, printed',
        'Catches the pieces of insulation, they fall. It has room for 100. Empty it after every 80 leads: one screw M2.5 on its front, then pull it out towards the wire.',
        group=g,
    )
    m.screws['M2.5x8'] += 1
    m.screws['O-ring 14x1.5'] += 1
    m.may |= {('blade_left', '# lead'), ('blade_right', '# lead'), ('lever_left', '# lead')}
    return twin(m, 1025.0, {'-1vacuum scorer': '1vacuum scorer', 'strip-1': 'strip1'})


def lie(*rows):
    """How one of our own motors lies in the room: for x, y and z of the room the motor's own axis with its sign, and where its zero stands."""
    v = []
    for ax, at in rows:
        v += [(-1.0 if ax[0] == '-' else 1.0) * (ax[-1] == c) for c in 'xyz'] + [at]
    t = FreeCAD.Matrix(*v)
    assert abs(t.determinant() - 1) < 1e-9, 'a mirror image of the motor'
    return t


def own_shapes(kind, turn):
    """The parts of one of our own motors as solids, from the list that its papers are made of (ownparts.py), so that both drawings stay the same.
    Its drive board comes with it: strip_0 is the piece with the parts, strip_1 the front piece with the pads of the winding.
    """
    import ownparts, ownsolids

    o = ownparts.build(kind)
    ops = {p['key']: p['ops'] for p in o.parts if p['ops']}
    left = [q for _, q in o.strip]  # blocks, those that touch are one piece
    for i in range(9):
        if not left:
            break
        near, k = [left.pop(0)], 0
        while k < len(near):
            a = near[k]
            on = [b for b in left if all(a[j] - 0.02 <= b[j + 1] and b[j] - 0.02 <= a[j + 1] for j in (1, 3, 5))]
            left = [b for b in left if b not in on]
            near += on
            k += 1
        ops[f'strip_{i}'] = [(1, b) for b in near]
    out = {}
    for k, v in ops.items():
        out[k] = ownsolids.solid(v)
        out[k].transformShape(turn)
    return out


# our gear motor M20G in its own axes: the shaft lies along x at this y and z, its bare end from x = -26.5 to the face of the case at -12.5
GEAR = dict(y=11.55, z=-21.5, face=-12.5, end=-26.5)


def gear_motor(m, turn, note):
    """M20G as its papers draw it, with frame and drive board: 63 x 37.4 x 25 mm."""
    import ownparts

    own = own_shapes('M20G', turn)
    can = box(-10, 10, -10, 10, 0, ownparts.build('M20').said['long'])
    can.transformShape(turn)
    m.add(
        'worm_motor',
        fuse(own['case'], own['lid'], own['lid_screws'], can, own['tray'], own['strip_0']).removeSplitter(),
        BU,
        note,
        buy=True,
    )
    m.add('drive_board', own['strip_1'], BU, 'front piece of the drive board, comes with the motor', buy=True)


def gear_holes(d, x0, x1):
    """The four holes of its face, in its own axes."""
    return [
        Part.makeCylinder(d / 2, x1 - x0, V(x0, GEAR['y'] + a, GEAR['z'] + b), AX['x'])
        for a in (-9, 7)
        for b in (-10, 10)
    ]


def hoist(m, turn, bracket, tape, lug):
    """Drum of 12 mm on the shaft of the M20G, and the steel tape on it. bracket: solid in the axes of the room, its holes for the gear are cut here."""
    f, a, z = GEAR['face'], GEAR['y'], GEAR['z']
    x = lambda d, x0, x1: Part.makeCylinder(d / 2, x1 - x0, V(x0, a, z), AX['x'])
    here = lambda s: (s.transformShape(turn), s)[1]
    gear_motor(m, turn, 'M20G, see design/Motors/made/M20G.pdf')
    sunk = [
        Part.makeCone(3.2, 1.7, 1.5, V(f - 4.01, GEAR['y'] + i, GEAR['z'] + j), AX['x'])
        for i in (-9, 7)
        for j in (-10, 10)
    ]
    m.add(
        'bracket',
        cut(bracket, *map(here, [x(8, f - 5, f + 1), *gear_holes(3.4, f - 5, f + 1), *sunk])),
        AL + ', angle 40x40x4',
        'Four screws M3 go through it into the face of the gear motor. Cut the angle to size, then drill all holes in one clamping.',
    )
    m.screws['M3x8 countersunk'] += 4
    d0, d1 = f - 17, f - 4.5
    side = lambda d, s: Part.makeCylinder(d / 2, 9, V((d0 + d1) / 2, a, z), V(0, s, 0))
    m.add(
        'drum',
        here(
            cut(
                fuse(x(12, d0, d1), x(16, d0, d0 + 1), x(16, d1 - 1, d1)),
                x(6, d0 - 1, d1 + 1),
                side(2.5, 1),
                side(1.6, -1),
            )
        ),
        AL + ', turned',
        'Bore 6H7. M3 set screw on the flat of the shaft. The screw M2 on the other side holds the end of the tape. Room for a tape of 10 mm.',
        group='turns',
    )
    m.add(
        'drum_shaft',
        here(cut(x(6, GEAR['end'], f - 0.01), box(GEAR['end'] - 1, f - 1, a + 2.5, a + 4, z - 4, z + 4))),
        BU,
        'shaft of the M20G',
        buy=True,
        group='turns',
    )
    m.screws.update({'set screw M3x3': 1, 'M2x3': 1, tape: 1})
    m.may |= {('drum_shaft', 'worm_motor')}
    for i, s in enumerate(lug, 1):
        m.add(f'tape_{i}', s, BU, 'the tape as it hangs when the shutter is down', buy=True)


def label_head():
    """N19: labels printed in advance on a small roll. A rubber roller pulls the backing round an edge, the label slides under the suction shoe.
    Motor, roller and right cheek are our own M20F: design/Motors/made/M20F.pdf."""
    m = unit(
        'N19_F8',
        'N19',
        'N19/F8',
        'Peel and print cassette',
        'seal',
        'No printer in the machine: rolls of 50 numbered labels are printed beside it. The camera reads the number after the label is on. Motor, roller and right cheek are our own M20F.',
        [],
        ['turns'],
    )
    f = F(0, 2290.5, 830.0)
    m.add(
        'block',
        cut(
            box(932, 968, 2277, 2313.5, 807, 815),
            hz(4, 950, 2290.5, 806, 812),
            hy(4, 950, 811, 2290.5, 2320),
            *(hx(2.5, a, 811, b, b + c) for a in (2282, 2305) for b, c in ((932, 9), (968, -9))),
            *(hy(2.5, a, 811, 2313.5, 2304) for a in (938, 962)),
        ),
        AL + ', bar',
        'Holds the suction shoe, with the air duct to the back. M5 push fitting through the head plate.',
    )
    m.screws['M3x12'] += 2
    [
        m.hole('Label head plate', 'y', (a, 2321.5, 811.0), 3.4, 8, 'opening, through: label head')
        for a in (938.0, 962.0)
    ]
    m.hole('Label head plate', 'y', (950.0, 2321.5, 811.0), 6, 8, 'opening, through: air duct')
    import ownparts

    own = own_shapes('M20F', lie(('z', 970.0), ('x', 2281.5), ('y', 821.0)))
    long = ownparts.build('M20').said['long']
    m.add(
        'cheek_left',
        cut(
            box(930, 932, 2267.5, 2313, 808, 847),
            *(hx(3.4, c, 811, 929, 933) for c in (2282, 2305)),
            hx(5.05, 2296, 833, 929, 933),
            *(hx(4.05, c, z, 929, 933) for c, z in ((2272.6, 824.5), (2281.5, 821))),
        ),
        'steel 2 mm, laser cut',
        '',
    )
    m.screws['M3x6'] += 2
    m.add(
        'cheek_right',
        own['cheek'],
        BU,
        'Comes with the motor M20F, and so do its two screws DIN 965 M3 x 6. It goes on the block before the motor, which covers their heads, and the left cheek goes on last.',
        buy=True,
    )
    m.add(
        'peel_edge',
        box(934, 966, 2275.2, 2276.8, 806, 816),
        'steel 1.6 mm',
        'Edge rounded to 0.5 mm and polished. Glued and screwed to the front of the block.',
    )
    m.screws['M2x5 countersunk'] += 2
    m.add('roll_pin', hx(5, 2296, 833, 930, 970), 'steel, 5h9 rod', 'Pull it out to change the roll.')
    m.add('label_roll', cut(hx(24, 2296, 833, 936, 964), hx(8, 2296, 833, 930, 970)), BU, '', buy=True, group='turns')
    m.screws['roll of 50 numbered labels, 25 mm, 8 mm core'] += 1
    m.add(
        'drive_roller',
        own['roller'].fuse(own['tyre']).removeSplitter(),
        BU,
        'Comes with the motor M20F.',
        buy=True,
        group='turns',
    )
    m.add(
        'small_motor',
        box(970, 970 + long, 2271.5, 2291.5, 811, 831),
        BU,
        'M20F, see design/Motors/made/M20F.pdf',
        buy=True,
    )
    m.add('board_arm', own['arm'], BU, 'Comes with the motor M20F and carries its drive board.', buy=True)
    m.add(
        'drive_board',
        own['strip_0'],
        BU,
        'longer piece of the drive board A15G, its Hall sensors stand over the magnet of the motor',
        buy=True,
    )
    m.add('drive_board_front', own['strip_1'], BU, 'front piece of the drive board', buy=True)
    for i, s in enumerate(own['motor_screws'].common(box(960, 968, 2260, 2300, 800, 840)).Solids, 1):
        m.add(f'screw_head_{i}', s, BU, 'head of a screw that holds the motor on its cheek', buy=True)
    m.add(
        'press_roller',
        hx(9.4, 2272.6, 824.5, 934, 957),
        'POM, turned',
        'Pressed on by a rubber ring at both ends.',
        group='turns',
    )
    m.screws['label roll motor'] += 1  # Motors/inputs/replaces.csv: our own M20F takes its place
    m.may |= {('press_roller', 'drive_roller')}
    return [m]


def one(name, mach, item, group, why, reps=()):
    return unit(name, mach, '', item, group, why, list(reps), [])


def yz(P, x0, x1):
    W = [V(x0, a, b) for a, b in P]
    return Part.Face(Part.makePolygon(W + W[:1])).extrude(V(x1 - x0, 0, 0))


def idler(m, f, u, v, w0, s, gap, plate, group=None):
    """Return pulley of an open belt: plain roller with two flanges on a screw. w0 = face of the plate on the belt side, s = direction from there to the roller."""
    a = w0 + s * gap
    b = a + s * 11.0
    lo, hi = sorted((a, b))
    g = dict(group=group) if group else {}
    m.add(
        'idler',
        cut(
            fuse(f.cy(18.3, u, v, lo, hi), f.cy(23, u, v, lo, lo + 1), f.cy(23, u, v, hi - 1, hi)),
            f.cy(9, u, v, lo - 1, hi + 1),
            f.cy(11.02, u, v, lo - 1, lo + 4),
            f.cy(11.02, u, v, hi - 4, hi + 1),
        ),
        'POM, turned',
        'Two seats 11H7 x 4 for the bearings.',
        group='turns',
    )
    for i, w in enumerate((lo, hi - 4)):
        m.add(
            f'idler_bearing_{i + 1}',
            cut(f.cy(11, u, v, w, w + 4), f.cy(5.02, u, v, w - 1, w + 5)),
            BU,
            'MR115',
            buy=True,
            **g,
        )
    m.add(
        'idler_spacer',
        cut(f.cy(8, u, v, w0, a), f.cy(5.2, u, v, *sorted((w0 - s, a + s)))),
        'steel or brass, turned',
        'Keeps the flange off the plate.',
        **g,
    )
    m.add(
        'idler_screw',
        fuse(f.cy(5, u, v, w0 - s * plate, b + s * 7.0), f.cy(8, u, v, b, b + s * 5.0)),
        BU,
        '',
        buy=True,
        **g,
    )
    m.may |= {
        ('idler', 'idler_screw'),
        ('idler_bearing_1', 'idler'),
        ('idler_bearing_2', 'idler'),
        ('idler_screw', 'idler_bearing_1'),
        ('idler_screw', 'idler_bearing_2'),
    }
    m.screws.update(
        {
            'bearing MR115': 2,
            f'M5x{5 * math.ceil((plate + gap + 11 + 6) / 5)} countersunk': 1,
            'nut M5': 1,
            'washer M5': 1,
        }
    )


def loop(m, f, p, q, a, b, metres, grp='turns'):
    """Open toothed belt round two equal pulleys of 20 teeth, its ends clamped side by side on the moving part."""
    r = 20 * 3 / math.pi / 2 - 0.38
    m.add(
        'belt',
        cut(
            f.slab([(*p, r + 1.9), (*q, r + 1.9)], a, b, 60), f.slab([(*p, r + 0.02), (*q, r + 0.02)], a - 1, b + 1, 60)
        ),
        BU,
        '',
        buy=True,
        group=grp,
    )
    m.screws[f'belt S3M open, 10 mm wide, {metres:g} m'] += 1
    m.may |= {('belt', 'arm'), ('belt', 'belt_clamp'), ('belt', 'idler')}


def rail12(m, name, x, y0, y1, z, axis='y', w=12.0, h=8.0):
    lo = (x - w / 2, y0, z) if axis == 'y' else (y0, x - w / 2, z)
    hi = (x + w / 2, y1, z + h) if axis == 'y' else (y1, x + w / 2, z + h)
    m.add(name, box(lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]), BU, '', buy=True)


def car(m, name, x, y, z, axis, grp, W, L, lo_, H_, w, h):
    """Carriage on a rail that lies on level z. W wide, L long, from lo_ to H_ above the foot of the rail."""
    a, b = (W / 2, L / 2) if axis == 'y' else (L / 2, W / 2)
    s = box(x - a, x + a, y - b, y + b, z + lo_, z + H_)
    g = (w / 2 + 0.1, 99.0) if axis == 'y' else (99.0, w / 2 + 0.1)
    m.add(name, cut(s, box(x - g[0], x + g[0], y - g[1], y + g[1], z - 1, z + h + 0.1)), BU, '', buy=True, group=grp)


def truck_drive():
    """E-Conversion: camera truck. Two bars on the wings, a rail on each, one belt between them."""
    m = unit(
        'E-Conversion_Y1',
        'E-Conversion',
        'E-Conversion/Y1',
        'Servo belt stage',
        'fixed',
        'The list had two bought rails and nothing under them, no belt and no motor mount. Belt 60 mm a turn, straight on the motor.',
        ['Track-1', 'Track1', 'Guided truck', 'Drive'],
        ['turns'],
    )
    f = F(2, 900.5, 0.0)
    XR = (875.5, 925.5)
    for n, x0, x1, xr, xs, o_ in (
        ('left', 855.5, 883.5, XR[0], 861.5, 'Front wing Rear wing'),
        ('right', 917.5, 945.5, XR[1], 939.0, 'Bridge Rear seat'),
    ):
        a, b = o_[: o_.index(' Rear')], o_[o_.index('Rear') :]
        S_ = [(xs, 2224.0), (xs, 2264.0), (xs, 2390.0)]
        ho = [(xs + (8 if n == 'left' else -7.5), y) for y in (2410.0, 2434.0)] + [
            (xs + (8 if n == 'left' else -7.5), y) for y in (2140.0, 2184.0)
        ]
        m.add(
            f'bar_{n}',
            cut(
                box(x0, x1, 2134, 2444, 789, 824),
                *(hz(4.5, *p, 780, 830) for p in S_),
                *(hz(8.2, *p, 804, 830) for p in S_),
                *(hz(2.5, xr, 2150.5 + 25 * i, 815, 825) for i in range(12)),
                *(hz(3.3, *p, 788, 800) for p in ho),
            ),
            AL + ', bar 35x28',
            'Top face milled flat within 0.02 mm. Twelve M3 threads for the rail, four M4 below for the plates of motor and idler. Three M4 screws, heads 20 mm deep.'
            + (
                ' Glue the printed holders of the two limit switches to the outer side with epoxy, 23 to 37 mm and 263 to 277 mm from the front end, tops 1 mm under the upper edge. Roughen both faces first.'
                if n == 'right'
                else ''
            ),
        )
        rail12(m, f'rail_{n}', xr, 2138, 2438, 824)
        car(m, f'carriage_{n}', xr, 2374.0, 824, 'y', 'scan', 27, 45.4, 3, 13, 12, 8)
        m.screws.update({'M4x25': 3, 'M3x10': 12, 'rail MGN12, 300 mm': 1, 'carriage MGN12H': 1})
        m.may |= {(f'carriage_{n}', f'rail_{n}')}
        [m.hole(a, 'z', (*p, 789.0), 3.3, 12, 'M4 thread, through, bar of the camera truck') for p in S_[:2]]
        m.hole(b, 'z', (*S_[2], 789.0), 3.3, 12, 'M4 thread, through, bar of the camera truck')
    m.add(
        'truck',
        cut(
            box(860.5, 1020.5, 2324, 2424, 837, 847),
            *(
                hz(d, x + i, 2374.0 + j, *z)
                for x in XR
                for i in (-10, 10)
                for j in (-10, 10)
                for d, z in ((3.4, (830, 850)), (6.5, (842, 850)))
            ),
            *(hz(4.5, 904.3, y, 830, 850) for y in (2376.0, 2400.0)),
            *(Part.makeCone(2.2, 4.4, 2.2, V(904.3, y, 844.81)) for y in (2376.0, 2400.0)),
            hz(3.3, 985.5, 2329, 836, 848),
            hz(3.3, 1015.5, 2413, 836, 848),
        ),
        AL + ', plate 10 mm',
        'Eight M3 screws into the two carriages. Two M4 threads for the extension beam, its holes stay as drawn.',
        group='scan',
    )
    m.screws.update({'M3x8': 8, 'M4x16 countersunk': 2, 'M4x16': 2})
    sc = [(y, 809.5) for y in (2374.0, 2402.0)]
    m.add(
        'arm',
        cut(
            box(899, 909.6, 2368, 2408, 792.5, 837),
            *(hx(2.5, *c, 900, 910) for c in sc),
            *(hz(3.3, 904.3, y, 825, 838) for y in (2376.0, 2400.0)),
        ),
        AL,
        'Lead both ends of the belt onto it on the bench, clamp them, then lower it between the two bars and screw the truck to it from above.',
        group='scan',
    )
    m.add(
        'belt_clamp',
        cut(
            box(909.6, 914.6, 2368, 2408, 792.5, 815),
            box(909, 911.5, 2360, 2410, 790, 803.2),
            *(hx(3.4, *c, 909, 916) for c in sc),
            *(Part.makeCone(1.7, 3.2, 1.5, V(913.11, *c), V(1, 0, 0)) for c in sc),
        ),
        AL + ', flat bar 5 mm',
        'Pocket 1.8 mm deep pinches the belt of 2.2 mm.',
        group='scan',
    )
    m.screws['M3x12 countersunk'] += 2
    m.add(
        'motor_plate',
        cut(
            box(863.5, 937.5, 2399, 2490, 783, 789),
            *seat(f, 'S', 0, 2466, 780, 790, 0, 2, 90),
            *(hz(4.5, x, y, 780, 790) for x in (869.5, 931.5) for y in (2410.0, 2434.0)),
        ),
        AL + ', plate 6 mm',
        'The holes of the motor are slots, 4 mm long, to tension the belt.',
    )
    motor(m, f, 'S', 0, 2466, 783, -1, 0)
    pulley(m, f, 20, 0, 2466, 792, 803, 5, 'pulley', hub=(15, 803, 808.5), flanged=True)
    m.add(
        'idler_plate',
        cut(
            box(863.5, 937.5, 2134, 2190, 783, 789),
            hz(5.3, 900.5, 2150, 780, 790),
            Part.makeCone(5.2, 2.6, 2.6, V(900.5, 2150, 782.99)),
            *(hz(4.5, x, y, 780, 790) for x in (869.5, 931.5) for y in (2140.0, 2184.0)),
        ),
        AL + ', plate 6 mm',
        '',
    )
    idler(m, f, 0, 2150, 789, 1, 3, 6)
    loop(m, f, (0, 2150), (0, 2466), 792.5, 802.5, 0.8)
    m.screws.update({'M4x12': 8, 'M3x10 ': 4})
    m.may |= {('idler_plate', 'idler_screw')}
    return [m]


def cart_drive():
    """N18: board cart. Two rails 1.5 m long, four carriages, one belt between the rails instead of two bought belt axes."""
    m = unit(
        'N18_X1',
        'N18',
        'N18/X1',
        'Motor guide-1',
        'fixed',
        'Stood in the list as two bought belt axes of 1.5 m with two motors that must run together. One motor pulls in the middle now and four carriages keep the cart straight.',
        ['Motor guide1'],
        ['turns'],
    )
    f = F(2, 0.0, 3202.5)
    m.screws.update({'rail MGN12, 1500 mm': 2, 'carriage MGN12H': 4})
    for n, y in (('front', 3138.0), ('rear', 3268.0)):
        for i, (x0, x1, sx) in enumerate(
            ((205.0, 975.0, (250.0, 475.0, 700.0, 925.0)), (975.0, 1745.0, (1025.0, 1250.0, 1475.0, 1700.0)))
        ):
            m.add(
                f'bar_{n}_{i + 1}',
                cut(
                    box(x0, x1, y - 12.5, y + 12.5, 460, 479),
                    *(hz(4.2, x, y, 459, 473) for x in sx),
                    *(hz(2.5, x, y, 470, 480) for x in [237.5 + 50 * j for j in range(30)] if x0 < x < x1),
                ),
                AL + ', flat bar 25x20, milled to 19',
                'Mill the top of all four bars in one clamping. M5 threads below, M3 threads above, every 50 mm.',
            )
            m.screws.update({'M5x20 countersunk': 4})
            [
                m.hole(
                    'Sole plate', 'z', (x, y, 460.0), 5.5, 10, 'through, countersunk from below: rail bar of the cart'
                )
                for x in sx
            ]
        rail12(m, f'rail_{n}', y, 225, 1725, 479, 'x')
        m.screws['M3x10'] += 30
        for i, x in enumerate((1250.5, 1670.5)):
            car(m, f'carriage_{n}_{i + 1}', x, y, 479, 'x', 'cart', 27, 45.4, 3, 13, 12, 8)
            m.may |= {(f'carriage_{n}_{i + 1}', f'rail_{n}')}
            m.screws['M3x10'] += 4
            [
                m.hole(
                    'Cross saddle',
                    'z',
                    (x + a, y + b, 508.0),
                    3.4,
                    16,
                    'through, counterbore 6.5, 9 deep: carriage of the cart',
                )
                for a in (-10, 10)
                for b in (-10, 10)
            ]
    po = [(a, b) for a in (1750.0, 1790.0) for b in (-31.0, 31.0)]
    m.add(
        'motor_plate',
        cut(
            box(1740, 1800, 3162.5, 3242.5, 482, 490),
            *(f.slab([(a - 4, b, 2.3), (a + 4, b, 2.3)], 480, 495) for a, b in po),
            *head(f, 'G5', 'N18/X1', 'motor_plate', 1770, 0, 490, 1, 8),
        ),
        AL + ', plate 8 mm',
        'Four slots to tension the belt. Bore 25H7 for the centring of the gearhead, its four holes are countersunk from below.',
    )
    [post(m, f, 4, 10, a, b, 460, 482, f'post_{i + 1}') for i, (a, b) in enumerate(po)]
    m.screws.update({'M4x40': 4, 'washer M4': 4, 'M4x12 countersunk': 4})
    [
        m.hole('Sole plate', 'z', (a, 3202.5 + b, 460.0), 3.3, 10, 'M4 thread, through, motor plate of the cart')
        for a, b in po
    ]
    motor(m, f, 'G5', 1770, 0, 490, 1, 0)
    pulley(m, f, 20, 1770, 0, 466.5, 477.5, 8, 'pulley', hub=(15, 477.5, 481.5), flanged=True)
    idler(m, f, 213, 0, 460, 1, 6.5, 10)
    m.hole('Sole plate', 'z', (213.0, 3202.5, 460.0), 5.5, 10, 'through, countersunk from below: idler of the cart')
    loop(m, f, (213, 0), (1770, 0), 467, 477, 3.3)
    m.may |= {('idler_screw', '# Sole plate')}
    sc = [(1450.0, 484.5), (1470.0, 484.5)]
    m.add(
        'arm',
        cut(
            box(1440, 1480, 3197.5, 3211.6, 466.5, 492),
            *(hz(3.3, x, 3204.5, 478, 493) for x in (1446.0, 1474.0)),
            *(hy(2.5, *c, 3200, 3212) for c in sc),
        ),
        AL,
        'Clamp both ends of the belt on it before it goes under the saddle.',
        group='cart',
    )
    m.add(
        'belt_clamp',
        cut(
            box(1440, 1480, 3211.6, 3217.6, 466.5, 491),
            box(1430, 1490, 3211, 3213.5, 460, 477.7),
            *(hy(3.4, *c, 3210, 3220) for c in sc),
            *(Part.makeCone(1.7, 3.2, 1.5, V(c[0], 3216.11, c[1]), V(0, 1, 0)) for c in sc),
        ),
        AL + ', flat bar 6 mm',
        'Pocket 1.8 mm deep pinches the belt of 2.2 mm.',
        group='cart',
    )
    m.screws.update({'M3x16 countersunk': 2, 'M4x16': 2})
    [
        m.hole(
            'Cross saddle', 'z', (x, 3204.5, 508.0), 4.5, 16, 'through, counterbore 8.2, 9 deep: belt arm of the cart'
        )
        for x in (1446.0, 1474.0)
    ]
    return [m]


def wiper_drive():
    """N20: carries the scrap wiper to and fro, and lifts it for the way back. One rail and one belt on each side."""
    f = F(0, 0.0, 0.0)
    m = unit(
        'N20_Y2_a',
        'N20',
        'N20/Y2',
        'Belt way-1',
        'fixed',
        'Belt, rail and lift were bought items without a type. Now: a wall with a small rail on top, the belt on its inner side, and on the carriage a guide post with the small actuator beside it.',
        ['Lift slide-1', 'Lift rod-1'],
        ['turns'],
    )
    PO = [(2496.0, 510.0), (2496.0, 468.0), (2538.0, 510.0), (2538.0, 468.0)]
    ft = (2200.0, 2310.0, 2420.0, 2530.0)
    m.add(
        'wall',
        cut(
            yz([(2178, 460), (2543, 460), (2543, 542), (2513, 542), (2513, 528), (2178, 528)], 738, 750),
            *(hz(4.2, 744, y, 459, 474) for y in ft),
            *(hz(2.5, 744, 2184 + 20 * i, 520, 529) for i in range(17)),
            hx(5.3, 2192, 489, 730, 760),
            Part.makeCone(5.2, 2.6, 2.6, V(737.99, 2192, 489), V(1, 0, 0)),
            *(hx(d, *p, *w) for p in PO for d, w in ((4.5, (730, 760)), (8.2, (730, 742.4)))),
        ),
        AL + ', plate 12 mm',
        'Top face milled flat, 17 M3 threads for the rail. Four M5 threads below. Four screws and the axle of the idler go in from the outer side.',
    )
    m.screws.update({'M5x20 countersunk': 4, 'M3x8': 17, 'rail MGN9, 330 mm': 1, 'carriage MGN9H': 1})
    [
        m.hole('Sole plate', 'z', (744.0, y, 460.0), 5.5, 10, 'through, countersunk from below: wall of the wiper')
        for y in ft
    ]
    rail12(m, 'rail', 744, 2179, 2509, 528, w=9.0, h=6.5)
    car(m, 'carriage', 744, 2221.0, 528, 'y', 'travel', 20, 39.9, 2, 10, 9, 6.5)
    m.may |= {('carriage', 'rail')}
    ac = [(759.5, 2230.0), (768.5, 2230.0), (764.0, 2240.0)]
    cr = [(797.1, 2219.0), (797.1, 2241.0)]
    K = lambda x, y, r, z: Part.makeCone(r, 2 * r, r, V(x, y, z - r + 0.01))
    m.add(
        'plate',
        cut(
            box(732, 810, 2208, 2250, 538, 544),
            *(hz(3.4, 744 + a, 2221 + b, 530, 550) for a in (-7.5, 7.5) for b in (-8, 8)),
            *(K(744 + a, 2221 + b, 1.6, 544) for a in (-7.5, 7.5) for b in (-8, 8)),
            *(hz(3.4, *p, 530, 550) for p in ac),
            *(K(*p, 1.6, 544) for p in ac),
            *(hz(4.5, *p, 530, 550) for p in cr),
            *(K(*p, 2.1, 544) for p in cr),
            box(775.6, 791.4, 2220.6, 2239.4, 530, 550),
            hz(4.5, 800, 2230, 530, 550),
            Part.makeCone(4.2, 2.1, 2.1, V(800, 2230, 537.99)),
        ),
        AL + ', plate 6 mm',
        'Window for the actuator. The guide post is screwed on from below.',
        group='travel',
    )
    m.screws.update({'M3x8 countersunk': 4, 'M3x12 countersunk': 3, 'M4x16 countersunk': 2, 'M4x12 countersunk': 1})
    cs = [(768.7, 2230.0), (768.7, 2240.0)]
    m.add(
        'arm',
        cut(
            box(754.5, 772.5, 2225, 2245, 500.1, 538),
            *(hz(2.5, *p, 528, 539) for p in ac),
            *(hz(2.5, *p, 499, 509) for p in cs),
        ),
        AL,
        'Clamp both ends of the belt on it, then screw it under the plate.',
        group='travel',
    )
    m.add(
        'belt_clamp',
        cut(
            box(754.5, 772.5, 2225, 2245, 492.5, 500.1),
            box(750, 764.7, 2220, 2250, 498.2, 501),
            *(hz(3.4, *p, 490, 502) for p in cs),
            *(Part.makeCone(3.2, 1.7, 1.5, V(*p, 492.49)) for p in cs),
        ),
        AL,
        'Pocket 1.8 mm deep pinches the belt of 2.2 mm.',
        group='travel',
    )
    m.screws['M3x12 countersunk'] += 2
    m.add(
        'cradle',
        cut(
            box(791.2, 803, 2213.5, 2246.5, 517, 538),
            *(hz(3.3, *p, 527, 539) for p in cr),
            *(hx(2.5, y, 521.5, 790, 801) for y in (2217.6, 2242.4)),
        ),
        AL,
        'The strap presses the actuator against it.',
        group='travel',
    )
    m.add(
        'strap',
        cut(
            box(772.9, 775.9, 2213.5, 2246.5, 517, 537.5),
            *(hx(3.4, y, 521.5, 770, 780) for y in (2217.6, 2242.4)),
            *(Part.makeCone(3.2, 1.7, 1.5, V(772.89, y, 521.5), V(1, 0, 0)) for y in (2217.6, 2242.4)),
        ),
        'steel, bright flat 3 mm',
        'Screw it on before the arm.',
        group='travel',
    )
    m.screws['M3x25 countersunk'] += 2
    m.add('actuator', box(776, 791, 2221, 2239, 469, 551), BU, '', buy=True, group='travel')
    m.add(
        'guide_post',
        cut(hz(6, 800, 2230, 544, 582), hz(3.3, 800, 2230, 543, 555)),
        'steel Cf53, 6h6 rod, hardened',
        'M4 thread, 9 deep, in the lower end.',
        group='travel',
    )
    m.add(
        'lift_block',
        cut(
            box(776, 810, 2209, 2240, 551, 561),
            hz(8.01, 800, 2230, 550, 562),
            hz(4.3, 783.5, 2230, 550, 562),
            K(783.5, 2230, 2.1, 561),
            *(hz(2.5, x, 2219, 552, 562) for x in (782.0, 804.0)),
        ),
        AL,
        'Bore 8H7 for the bushing. The crossbar lies on it.',
        group='blade',
    )
    m.add('bushing', cut(hz(8, 800, 2230, 551, 561), hz(6.03, 800, 2230, 550, 562)), BU, '', buy=True, group='blade')
    m.screws.update({'bushing 6x8x10': 1, 'M4x12 countersunk': 1, 'M3x10 countersunk': 2})
    [m.hole('Crossbar', 'z', (x, 2219.0, 565.0), 3.4, 4, 'through, countersunk: lift block') for x in (782.0, 804.0)]
    m.add(
        'motor_plate',
        cut(
            box(770, 778, 2489, 2543, 461, 517),
            *seat(f, 'S', 2521, 489, 760, 780, 0, 2, 0),
            *(hx(3.3, *p, 760, 780) for p in PO),
        ),
        AL + ', plate 8 mm',
        'The holes of the motor are slots, 4 mm long, to tension the belt.',
    )
    [post(m, f, 4, 8, *p, 750, 770, f'post_{i + 1}') for i, p in enumerate(PO)]
    m.screws.update({'M4x35': 4, 'M3x12': 4})
    motor(m, f, 'S', 2521, 489, 778, 1, 0)
    pulley(m, f, 20, 2521, 489, 753.5, 764.5, 5, 'pulley', hub=(15, 764.5, 769.5), flanged=True)
    idler(m, f, 2192, 489, 750, 1, 3.5, 12)
    loop(m, f, (2192, 489), (2521, 489), 754, 764, 0.8)
    m.may |= {('wall', 'idler_screw'), ('actuator', 'plate'), ('bushing', 'guide_post')}
    return twin(
        m,
        1000.0,
        {
            'Sole plate': 'Sole plate',
            'Crossbar': 'Crossbar',
            'travel': 'travel',
            'blade': 'blade',
            'fixed': 'fixed',
            'turns': 'turns',
        },
    )


def gate():
    """N09: strips that hold the shutter of the oven in its two guides. The drawing had it screwed to one of them."""
    m = unit(
        'N09_gate',
        'N09',
        'N09/Z2',
        'Shutter',
        'fixed',
        'The shutter slides between the front strips and the oven wall. Cut it to 307 mm so it has 0.5 mm of play at each end, and cover its two edges with stainless foil.',
        [],
    )
    m.replaces = []
    for s, x0, x1, xs in (('L', 828.0, 856.0, 837.0), ('R', 1144.0, 1172.0, 1163.0)):
        a, b = (x0, x1 - 11) if s == 'L' else (x0 + 11, x1)
        Z = (575.0, 640.0, 705.0, 770.0)
        m.add(
            f'packer_{s}',
            cut(box(a, b, 2212.75, 2213.75, 554, 799), *(hy(3.4, xs, z, 2200, 2215) for z in Z)),
            'steel 1 mm',
            'Gives the 25 mm board its play.',
        )
        m.add(
            f'front_{s}',
            cut(
                box(x0, x1, 2210.75, 2212.75, 554, 799),
                *(hy(3.4, xs, z, 2200, 2215) for z in Z),
                *(Part.makeCone(3.2, 1.7, 1.5, V(xs, 2210.74, z), V(0, 1, 0)) for z in Z),
            ),
            'steel 2 mm',
            'Countersunk from the front. Smooth the edge that touches the shutter.',
        )
        m.add(
            f'back_{s}',
            cut(
                box(x0, x1, 2238.75, 2240.75, 676, 796),
                *(hy(3.4, xs, z, 2230, 2250) for z in (690, 782)),
                *(Part.makeCone(1.7, 3.2, 1.5, V(xs, 2239.26, z), V(0, 1, 0)) for z in (690, 782)),
            ),
            'steel 2 mm',
            'Takes over from the oven wall above the roof. Countersunk from the back.',
        )
        [
            m.hole(f'Gate guide{s}', 'y', (xs, 2213.75, z), 2.5, 9, 'M3 thread, 8 deep, front strip of the shutter')
            for z in Z
        ]
        [
            m.hole(f'Gate guide{s}', 'y', (xs, 2238.75, z), 2.5, 9, 'M3 thread, 8 deep, back strip of the shutter')
            for z in (690.0, 782.0)
        ]
    m.screws.update({'M3x10 countersunk': 12, 'stainless foil 0.1 mm, self-adhesive, 0.5 m': 1})
    return [m]


def bar_(m, name, axis, w0, w1, a, b, z0, z1, rail, first, pitch, feet, M_, sink, mat, note, avoid=()):
    """Bar with a rail on its top face. axis = direction of the rail, w0..w1 across, a..b along, z0..z1 high. feet = screws through the bar into the part below, sunk under the rail."""
    c = (w0 + w1) / 2
    w, h = {'MGN9': (9.0, 6.5), 'MGN12': (12.0, 8.0)}[rail]
    P = lambda u, v: (v, u) if axis == 'x' else (u, v)
    ra, rb = first
    head = {4: 8.2, 5: 9.6}[M_]
    clr = {4: 4.5, 5: 5.5}[M_]
    th = [
        ra + (10.0 if rail == 'MGN12' else 7.5) + pitch * i
        for i in range(99)
        if ra + (10.0 if rail == 'MGN12' else 7.5) + pitch * i < rb - 4
    ]
    ok = [v for v in th if all(math.hypot(c - fu, v - fv) > head / 2 + 2.4 for fu, fv in feet)]
    s = box(w0, w1, a, b, z0, z1) if axis == 'y' else box(a, b, w0, w1, z0, z1)
    m.add(
        name,
        cut(
            s,
            *(hz(clr, *P(*q), z0 - 1, z1 + 1) for q in feet),
            *(hz(head, *P(*q), z1 - sink, z1 + 1) for q in feet),
            *(hz(2.5, *P(c, v), z1 - 9, z1 + 1) for v in ok),
        ),
        mat,
        f'{note} {len(ok)} M3 threads for the rail, 8 deep. Screw the bar down first, then the rail over the sunk heads.'
        + (f' {len(th) - len(ok)} holes of the rail stay empty.' if len(ok) < len(th) else ''),
    )
    rail12(m, name.replace('bar', 'rail'), c, ra, rb, z1, axis, w, h)
    m.screws[f'M3x{8 if rail == "MGN9" else 10}'] += len(ok)
    m.screws[f'rail {rail}, {rb - ra:g} mm'] += 1
    return c, z1


def seat_(m, name, axis, c, at, z, rail, grp):
    """A carriage and the four places of its screws."""
    W, L, lo_, H_, w, h, B, C_ = {
        'MGN9C': (20, 28.9, 2, 10, 9, 6.5, 15, 10),
        'MGN12H': (27, 45.4, 3, 13, 12, 8, 20, 20),
    }[rail]
    car(m, name, *((c, at) if axis == 'y' else (at, c)), z, axis, grp, W, L, lo_, H_, w, h)
    m.screws[f'carriage {rail}'] += 1
    return [
        (c + i * B / 2, at + j * C_ / 2) if axis == 'y' else (at + j * C_ / 2, c + i * B / 2)
        for i in (-1, 1)
        for j in (-1, 1)
    ]


def rail_bars():
    """Passive guides: rails whose place in the drawing was a closed holder. Open bars with a rail on top, carriages with the maker's screw pattern."""
    L = []
    m = unit(
        'A-Regrip-cradle_Y4',
        'A-Regrip-cradle',
        'A-Regrip-cradle/Y4b',
        'Runner-190',
        'fixed',
        'The belt drive guides the other side. This rail only carries: push the slide through its whole travel before you tighten its last screws.',
        ['Runner-190'],
    )
    ft = [(816.25, 2539.75), (833.75, 2557.25), (816.25, 2069.75), (833.75, 2087.25)]
    c, z = bar_(
        m,
        'bar',
        'y',
        810,
        840,
        2023.5,
        2603.5,
        810,
        825,
        'MGN12',
        (2028.5, 2598.5),
        25,
        ft,
        5,
        5.5,
        'steel, bright flat 30x15',
        'Two screws in each post.',
    )
    m.screws['M5x20'] += 4
    [
        m.hole('Block-190', 'z', (*p, 848.0), 3.4, 10, 'through, counterbore 6.5 x 3.2: carriage')
        for p in seat_(m, 'carriage', 'y', c, 2323.5, z, 'MGN12H', 'slide')
    ]
    m.screws['M3x10'] += 4
    m.may |= {('carriage', 'rail')}
    L.append(m)
    m = unit(
        'S-Service-cassette_Y1',
        'S-Service-cassette',
        'S-Service-cassette/Y1b',
        'LGuide',
        'fixed',
        'Two rails carry the drawer, the hardened axis at the right only pulls it. Both carriages sit at the rear end of the shoe, so they stay on the rail when the drawer is 435 mm out.',
        ['LShoe', 'RGuide', 'RShoe'],
    )
    for s, x0, posts, rib in (
        (
            'L',
            820.0,
            ((825.0, 2495.0), (845.0, 2525.0), (825.0, 1950.0), (845.0, 1980.0)),
            [(825.0, 2220.0), (825.0, 2530.0), (845.0, 2220.0), (845.0, 2530.0)],
        ),
        (
            'R',
            1150.0,
            ((1155.0, 2502.0), (1175.0, 2524.0), (1155.0, 1950.0), (1175.0, 1980.0)),
            [(x, y) for x in (1155.0, 1175.0) for y in (2220.0, 2297.5, 2375.0, 2452.5, 2530.0)],
        ),
    ):
        c, z = bar_(
            m,
            f'bar_{s}',
            'y',
            x0,
            x0 + 30,
            1940,
            2540,
            760,
            780,
            'MGN12',
            (1945, 2535),
            25,
            posts,
            4,
            10.0,
            'steel, bright flat 30x20',
            'Two screws in each post.',
        )
        m.screws['M4x16'] += 4
        C_ = [
            q
            for i, y in enumerate((2424.0, 2500.0))
            for q in seat_(m, f'carriage_{s}{i + 1}', 'y', c, y, z, 'MGN12H', 'slide')
        ]
        m.add(
            f'shoe_{s}',
            cut(
                box(x0, x0 + 30, 2215, 2535, 793, 805),
                *(hz(3.3, *p, 792, 806) for p in rib),
                *(hz(3.4, *p, 792, 806) for p in C_),
                *(hz(6.5, *p, 799.8, 806) for p in C_),
            ),
            AL + ', flat bar 30x12',
            f'{len(rib)} M4 threads right through for the rib above. The carriage screws are sunk 5.2 mm and go in before the rib.',
            group='slide',
        )
        m.screws['M3x10'] += 8
        m.may |= {(f'carriage_{s}{i}', f'rail_{s}') for i in (1, 2)}
        m.screws['M4x20'] += len(rib)
        for p in (posts[:2] if s == 'R' else ()):
            m.hole('R250', 'z', (*p, 760.0), 3.3, 8, 'M4 thread, 7 deep, rail bar of the drawer')
    L.append(m)
    m = unit(
        'S-Reference-witness_X1',
        'S-Reference-witness',
        'S-Reference-witness/X1b',
        'Rail-50',
        'fixed',
        'The two outer rails carry the saddle, the middle one drives it. Set a dial gauge on the saddle: the two bars must be level within 0.02 mm over the travel, shim under the bars.',
        ['Rail34', 'Runner-92_-50', 'Runner62_-50', 'Runner-92_34', 'Runner62_34'],
    )
    for s, y in (('front', 2198.0), ('rear', 2282.0)):
        c, z = bar_(
            m,
            f'bar_{s}',
            'x',
            y - 8,
            y + 8,
            810,
            1190,
            472,
            492,
            'MGN9',
            (815, 1185),
            20,
            [(y, 815.0 + 74 * i) for i in range(6)],
            4,
            10.0,
            AL + ', flat bar 20x16',
            'Mill the top faces of both bars in one clamping.',
        )
        m.screws['M4x16'] += 6
        for i, x in enumerate((923.0, 1077.0)):
            C_ = seat_(m, f'carriage_{s}{i + 1}', 'x', c, x, z, 'MGN9C', 'index')
            m.may |= {(f'carriage_{s}{i + 1}', f'rail_{s}')}
            m.screws['M3x6 countersunk'] += 4
            m.add(
                f'plate_{s}{i + 1}',
                cut(
                    box(x - 15, x + 15, y - 11, y + 11, 502, 506),
                    *(hz(3.4, *p, 500, 508) for p in C_),
                    *(Part.makeCone(1.7, 3.4, 1.7, V(*p, 504.01)) for p in C_),
                    *(hz(3.3, x + a, y, 500, 508) for a in (-10, 10)),
                ),
                'steel 4 mm',
                'Two M4 threads for the screws of the saddle. Countersunk for the carriage.',
                group='index',
            )
    L.append(m)
    return L


VR = {
    'VRU2080': (80.0, (35.0, 20.0), (7.5, 22.5)),
    'VRU2110': (110.0, (50.0, 35.0), (7.5, 22.5, 37.5)),
}  # THK catalogue 509-1E: length, base screws and table threads along the travel. Base 30 mm across, 3.5 mm holes sunk 6 x 3.5; table 15 mm across, M3.


def vru(m, kind, axis, face, c, w0, s, at, grp, base=None):
    """Crossed roller table 40 x 21 mm. axis = travel, face = axis out of the table, c = centre across, w0 = foot of the base, s = direction from foot to table, at = centre of base and of table."""
    L = VR[kind][0]
    k, f = 'xyz'.index(axis), 'xyz'.index(face)
    o = 3 - k - f

    def b(cc, a, z, W=40.0):
        lo, hi = [0] * 3, [0] * 3
        lo[k], hi[k] = cc - L / 2, cc + L / 2
        lo[o], hi[o] = c - W / 2, c + W / 2
        lo[f], hi[f] = sorted((w0 + s * a, w0 + s * z))
        return box(lo[0], hi[0], lo[1], hi[1], lo[2], hi[2])

    m.add('table_base', b(at[0], 0, 11.5), BU, kind, buy=True, **({'group': base} if base else {}))
    m.add('table_top', b(at[1], 12, 21), BU, kind, buy=True, group=grp)
    m.screws[f'roller table {kind}'] += 1

    def pts(cc, U, w, q):
        out = []
        [
            out.append(tuple({k: cc + i * u, o: c + j * w, f: q}[n] for n in range(3)))
            for u in U
            for i in (-1, 1)
            for j in (-1, 1)
        ]
        return out

    return pts(at[0], VR[kind][1], 15.0, w0), pts(at[1], VR[kind][2], 7.5, w0 + s * 21)


def tables():
    """Three crossed roller tables whose place was drawn, but not the way they are held."""
    L = []
    m = one(
        'A-Datum-press_guide',
        'A-Datum-press',
        'Guide',
        'fixed',
        'The ram hangs on the table of a roller slide. A plate behind the bridge carries its base.',
        [],
    )
    m.replaces = ['Guide']
    b, t = vru(m, 'VRU2080', 'z', 'y', 1000.0, 2333.5, -1, (657.5, 663.0), 'ram')
    m.add(
        'back_plate',
        cut(
            box(978, 1022, 2330.5, 2345.5, 616, 741),
            box(970, 1030, 2330, 2333.5, 610, 710.2),
            *(hy(2.5, p[0], p[2], 2333, 2342.5) for p in b),
            *(hy(5.5, x, 726, 2330, 2346) for x in (988, 1012)),
            *(hy(10, x, 726, 2340, 2346) for x in (988, 1012)),
        ),
        'steel, bright flat 45x15',
        'Pocket 3 mm deep for the slide. Eight M3 threads, 8 deep.',
    )
    [
        m.hole('Bridge', 'y', (x, 2330.5, 726.0), 4.2, 12, 'M5 thread, 10 deep, plate of the ram guide')
        for x in (988.0, 1012.0)
    ]
    [
        m.hole('Driven slide', 'y', (p[0], 2276.5, p[2]), 3.4, 36, 'through, counterbore 6.5 x 29: roller table')
        for p in t
        if abs(p[2] - 663) < 8
    ]
    m.screws.update({'M3x10': 12, 'M5x20': 2})
    L.append(m)
    m = one(
        'H-Turning_table',
        'H-Turning',
        'Cross guide',
        'fixed',
        'Feed of the parting tool. The table lies on the riser, the tool block stands on it with a foot.',
        [],
    )
    m.replaces = ['Cross guide']
    b, t = vru(m, 'VRU2110', 'x', 'z', 2240.0, 603.0, 1, (1106.0, 1106.0), 'tool')
    [m.hole('Slide riser', 'z', (p[0], p[1], 603.0), 2.5, 9, 'M3 thread, 8 deep, roller table') for p in b]
    [
        m.hole('Carriage foot', 'z', (p[0], p[1], 632.0), 3.4, 8, 'through, counterbore 6.5 x 3.4: roller table')
        for p in t
        if 1096 < p[0] < 1116
    ]
    m.screws.update({'M3x12': 8, 'M3x8': 4})
    L.append(m)
    m = one(
        'H-Turning_holder',
        'H-Turning',
        'Blade clamp',
        'tool',
        'Holder of the parting insert. No holder this small is sold. The insert reaches 6 mm out of it, the cut needs 4.1 mm.',
    )
    m.add(
        'holder',
        cut(
            box(1026, 1066, 2227, 2253, 649, 664),
            box(1020, 1036, 2236, 2240, 656, 658),
            box(1035, 1052, 2220, 2260, 656, 657),
            hz(3.4, 1040.5, 2238, 657, 670),
            hz(6.5, 1040.5, 2238, 660.6, 670),
            hz(2.5, 1040.5, 2238, 650.5, 657),
            *(hx(3.4, y, 660.4, 1020, 1070) for y in (2231.8, 2248.2)),
            *(hx(6.5, y, 660.4, 1020, 1054) for y in (2231.8, 2248.2)),
        ),
        'steel C45, bright flat 40x16',
        'Measure the first insert, then mill its seat 0.02 mm narrower than the insert is thick. Saw the slit 1 mm wide. One M3 screw closes it on the insert, two M3 hold the block on the carriage.',
    )
    [
        m.hole('Carriage', 'x', (1066.0, y, 660.4), 2.5, 8, 'M3 thread, 7 deep, holder of the insert')
        for y in (2231.8, 2248.2)
    ]
    m.screws.update({'M3x12': 1, 'M3x20': 2})
    L.append(m)
    m = one(
        'N03_table',
        'N03',
        'firstSlide',
        'half',
        'Guide of the first stage of the lift. The table is screwed to the first slide before the second one goes on.',
        [],
    )
    m.replaces = []
    b, t = vru(m, 'VRU2110', 'z', 'y', 997.0, 2106.0, -1, (794.0, 827.0), 'half', base='Y')
    [
        m.hole('bridge body 3', 'y', (p[0], 2106.0, p[2]), 2.5, 9, 'M3 thread, 8 deep, roller table')
        for p in b
        if p[2] > 818
    ]
    [
        m.hole('firstSlide', 'y', (p[0], 2057.0, p[2]), 3.4, 28, 'through, counterbore 6.5 x 21: roller table')
        for p in t
        if round(p[2], 1) in (789.5, 819.5, 834.5)
    ]
    m.screws.update({'M3x12': 4, 'M3x10': 6})
    L.append(m)
    m = one(
        'N01_brake_plate',
        'N01',
        'Second lift brake',
        'cart',
        'The spring brake had no flange: its lining needs a flat steel face, and its bolt circle is wider than the bearing cheek.',
        [],
    )
    m.replaces = []
    sc = [(2378.0, 3022.0), (2378.0, 3082.0), (2404.0, 3020.0), (2456.0, 3020.0)]
    m.add(
        'flange',
        cut(
            box(694, 702, 2371, 2494, 3013, 3118),
            hx(40, 2442, 3067, 690, 710),
            *(hx(5.5, *p, 690, 710) for p in sc),
            *(Part.makeCone(2.75, 5.2, 2.5, V(699.51, *p), V(1, 0, 0)) for p in sc),
        ),
        'steel plate 8 mm',
        'Turn or grind the face for the lining flat. Mark the holes of the brake from the brake that was delivered and tap them.',
    )
    [
        m.hole('Bearing cheek-1 inner', 'x', (694.0, *p), 4.2, 11, 'M5 thread, 9 deep, flange plate of the brake')
        for p in sc
    ]
    m.screws.update({'M5x16 countersunk': 4})
    L.append(m)
    return L


def jacks():
    """N12: two bought screw jacks with a turning screw. The study had drawn the screw, the nut and the shaft as parts of its own."""
    m = one(
        'N12_jacks',
        'N12',
        'LWorm',
        'fixed',
        'Worm screw jack 50 x 50 x 60 with a turning screw Tr14x4 and a flange nut. The nut lifts the tube, the tube lifts the pad. One shaft turns both jacks.',
        [],
    )
    m.replaces = ['LWorm', 'RWorm', 'LScrew', 'RScrew', 'LNutSleeve', 'RNutSleeve', 'Link', 'Input']
    m.spin = ['turns', 'drive']
    for s, x, g in (('L', 623.0, 'L'), ('R', 1303.0, 'R')):
        m.add(
            f'jack_{s}',
            cut(
                box(x - 25, x + 25, 2215, 2265, 482, 542),
                hz(14.4, x, 2240, 500, 550),
                hx(9.4, 2240, 504, x - 30, x + 30),
            ),
            BU,
            'LMK2.5',
            buy=True,
        )
        m.add(f'screw_{s}', hz(14, x, 2240, 512, 648), BU, 'Tr14x4', buy=True, group='turns')
        m.add(f'shaft_{s}', hx(9, 2240, 504, x - 25 - (20 if s == 'R' else 0), x + 45), BU, '', buy=True, group='drive')
        m.add(
            f'nut_{s}',
            cut(fuse(hz(48, x, 2240, 543, 555), hz(28, x, 2240, 555, 587)), hz(14.2, x, 2240, 540, 590)),
            BU,
            'flange nut Tr14x4',
            buy=True,
            group=g,
        )
        m.add(
            f'tube_{s}',
            cut(
                box(x - 25, x + 25, 2215, 2265, 555, 640),
                hz(29, x, 2240, 550, 645),
                *(hz(4.2, x + a, 2240 + b, 628, 641) for a in (-18, 18) for b in (-18, 18)),
            ),
            AL + ', square bar 50',
            'Mark the screws of the flange nut from the nut and tap them M5, 12 deep.',
            group=g,
        )
        m.hole(f'{s}ForcePad', 'z', (x, 2240.0, 650.0), 17, 10, 'opening, through: end of the lifting screw')
        [
            m.hole(f'{s}ForcePad', 'z', (x + a, 2240.0 + b, 650.0), 5.5, 10, 'through, countersunk')
            for a in (-18, 18)
            for b in (-18, 18)
        ]
        m.screws.update(
            {
                'M5x20 countersunk': 4,
                'M5x20': 4,
                'M5x16': 4,
                'screw jack LMK2.5, turning screw Tr14x4 x 110 mm, flange nut': 1,
            }
        )
        m.may |= {
            (f'screw_{s}', f'jack_{s}'),
            (f'shaft_{s}', f'jack_{s}'),
            (f'screw_{s}', f'nut_{s}'),
            (f'screw_{s}', f'shaft_{s}'),
        }
    for i, a in enumerate((650.5, 1235.5)):
        m.add(
            f'coupling_{i + 1}',
            (
                cut(hx(25, 2240, 504, a, a + 40), hx(9, 2240, 504, a - 1, a + 20), hx(12, 2240, 504, a + 20, a + 41))
                if i == 0
                else cut(
                    hx(25, 2240, 504, a, a + 40), hx(12, 2240, 504, a - 1, a + 20), hx(9, 2240, 504, a + 20, a + 41)
                )
            ),
            BU,
            'rigid clamp coupling',
            buy=True,
            group='drive',
        )
        m.screws['rigid clamp coupling 12 mm to the shaft of the jack'] += 1
    m.add(
        'rod',
        hx(12, 2240, 504, 671, 1255),
        'steel, ground rod 12h6',
        'Measure the two jacks first: length of their shaft ends and height of the shaft. Then cut the rod.',
        group='drive',
    )
    m.add(
        'hub',
        cut(
            hx(24, 2240, 504, 1329, 1364),
            hx(9, 2240, 504, 1328, 1351),
            hx(4.2, 2240, 504, 1350, 1365),
            hx(3, 2248, 504, 1354, 1365),
            hz(3.3, 1338, 2240, 503, 520),
        ),
        'steel, turned',
        'Bore it to the shaft of the jack. Clamp screw M4 on a flat of the shaft, M5 thread for the lever, dowel 3 mm.',
        group='drive',
    )
    m.hole('Lever', 'x', (1374.0, 2240.0, 504.0), 5.5, 10, 'through, countersunk')
    m.hole('Lever', 'x', (1364.0, 2248.0, 504.0), 3, 10, 'through, H7: dowel 3 mm')
    m.screws.update({'M5x16 countersunk': 1, 'dowel pin 3x16': 1, 'M4x8': 1})
    m.may |= {
        ('coupling_1', 'shaft_L'),
        ('coupling_2', 'shaft_R'),
        ('coupling_1', 'rod'),
        ('coupling_2', 'rod'),
        ('hub', 'shaft_R'),
    }
    return [m]


def rh(m, base, q, d, t_, what, axis='z'):
    """Hole in the body of a part that lies there: a part with a recess is stored as several bodies."""
    import unitspace as U

    k = 'xyz'.index(axis)
    n = next(
        p['name']
        for p in U.S[m.machine]['parts']
        if (p['name'] == base or p['name'].startswith(base + ' body'))
        and all(abs(q[i] - p['centre'][i]) < p['size'][i] / 2 - 0.1 for i in range(3) if i != k)
    )
    m.hole(n, axis, q, d, t_, what)


def boom():
    """N17: the boom that carries the tote. Two guided stages: rails under the roof, a middle slide, rails under that, and the boom below. A belt from the motor moves the slide, a belt round the slide moves the boom twice as far."""
    m = unit(
        'N17_X1',
        'N17',
        'N17/X1',
        'Roof servo guide',
        'fixed',
        'It was drawn as one bought unit that nobody sells. The motor stands on the roof and pulls the middle slide, the belt round the slide pulls the boom twice as far.',
        ['Driven intermediate slide'],
        ['turns', 'turns2'],
    )
    f = F(2, 0.0, 2240.0)
    G = F(1, 0.0, 789.0)
    st = dict(group='stage')
    for n, y in (('front', 2190.0), ('rear', 2290.0)):
        m.add(
            f'bar_{n}',
            cut(
                box(610, 1375, y - 12.5, y + 12.5, 816, 835),
                *(hz(4.2, x, y, 824, 836) for x in (652.5, 812.5, 972.5, 1132.5, 1332.5)),
                *(hz(2.5, 632.5 + 40 * i, y, 815, 825) for i in range(19)),
                hz(4.2, 1355.5, y, 826, 836),
            ),
            AL + ', flat bar 25x20, milled to 19',
            'M5 threads above, M3 threads below. Mill the lower faces of both bars in one clamping.',
        )
        rail12(m, f'rail_{n}', y, 610, 1375, 806, 'x', 15, 10)
        m.screws['M3x10'] += 19
        m.screws['M5x12 countersunk'] += 5
        m.screws['rail MGN15, 765 mm'] += 1
        [
            rh(m, 'Roof', (x, y, 840.0), 5.5, 5, 'through, countersunk: rail bar of the boom')
            for x in (652.5, 812.5, 972.5, 1132.5, 1332.5)
        ]
        y2 = 2197.0 if n == 'front' else 2283.0
        m.add(f'low_rail_{n}', box(615, 1370, y2 - 7.5, y2 + 7.5, 777, 787), BU, '', buy=True, **st)
        m.screws['M3x12'] += 18
        m.screws['rail MGN15, 755 mm'] += 1
        for i, x in enumerate((648.5, 723.5)):
            inv(m, f'carriage_{n}_{i + 1}', x, y, 816, 'stage')
            m.may |= {(f'carriage_{n}_{i + 1}', f'rail_{n}')}
        for i, x in enumerate((652.5, 727.5)):
            inv(m, f'low_carriage_{n}_{i + 1}', x, y2, 787, 'arm')
            m.may |= {(f'low_carriage_{n}_{i + 1}', f'low_rail_{n}')}
            [
                m.hole(
                    'Synchronous extension body 1',
                    'z',
                    (x + a, y2 + b, 745.0),
                    3.4,
                    26,
                    'through, counterbore 6.5 x 20: carriage of the boom',
                )
                for a in (-12.5, 12.5)
                for b in (-12.5, 12.5)
            ]
        m.screws['M3x12'] += 16
        m.screws['M3x10'] += 16
        m.screws['carriage MGN15H'] += 4
    XB = (
        (700.0, (708.0, 722.0)),
        (1341.0, (1349.0, 1363.0)),
    )  # the roof lay loose on plastic walls. Fully out, the boom pulls at it with about 240 Nm
    for i, (x0, xs) in enumerate(XB):
        for n, y0 in (('front', 2120.0), ('rear', 2350.0)):
            y = y0 + 5
            m.add(
                f'post_{n}_{i + 1}',
                cut(
                    box(x0, x0 + 30, y0, y0 + 10, 465, 835),
                    *(hz(4.2, x, y, a, b) for x in xs for a, b in ((464, 482), (818, 836))),
                    *(hy(3.3, x0 + 15, z, y0 - 1, y0 + 11) for z in (500.0, 650.0, 790.0)),
                ),
                'steel, bright flat 30x10',
                'M5 threads 15 deep in both ends, M4 threads for the wall. All four posts the same length within 0.05 mm: saw and mill them together.',
            )
            for x in xs:
                m.hole('Sole plate', 'z', (x, y, 450.0), 5.5, 10, 'through, countersunk: post of the roof')
                m.hole('Pan', 'z', (x, y, 465.0), 5.5, 5, 'through: post of the roof')
                rh(
                    m,
                    'Roof',
                    (x, y, 840.0),
                    5.5,
                    5,
                    'through: post and cross beam' if i else 'through, countersunk: post of the roof',
                )
            [
                m.hole(
                    'Guard -125' if n == 'front' else 'Guard 120',
                    'y',
                    (x0 + 15, 2115.0 if n == 'front' else 2365.0, z),
                    4.5,
                    5,
                    'through: post',
                )
                for z in (500.0, 650.0, 790.0)
            ]
    m.add(
        'cross_beam',
        cut(
            box(1343, 1368, 2117, 2363, 840, 860),
            *(
                hz(5.5, *p, 839, 861)
                for p in ((1355.5, 2190), (1355.5, 2290), *((x, y) for x in XB[1][1] for y in (2125, 2355)))
            ),
            *(
                hz(10, *p, 857, 861)
                for p in ((1355.5, 2190), (1355.5, 2290), *((x, y) for x in XB[1][1] for y in (2125, 2355)))
            ),
        ),
        'steel, bright flat 25x20',
        'Lies on the roof over the front carriages and hangs both rail bars on the two posts.',
    )
    [rh(m, 'Roof', (1355.5, y, 840.0), 5.5, 5, 'through: cross beam') for y in (2190.0, 2290.0)]
    m.screws.update(
        {'M5x30 countersunk': 8, 'M5x16 countersunk': 4, 'M5x35': 4, 'M5x30': 2, 'M4x12': 12, 'washer M4': 12}
    )
    up = [
        (x + a, y + b) for x in (648.5, 723.5) for y in (2190.0, 2290.0) for a in (-12.5, 12.5) for b in (-12.5, 12.5)
    ]
    pins = [(687.5, 2220.0), (687.5, 2260.0), (1342.0, 2220.0), (1342.0, 2260.0)]
    low = [(648.0, y) for y in (2231.0, 2249.0)] + [(1314.5, y) for y in (2231.0, 2249.0)]
    ac = [(641.0, 2220.0), (661.0, 2220.0), (641.0, 2260.0), (661.0, 2260.0)]
    s = fuse(box(615, 1370, 2170, 2310, 787, 800), box(615, 1370, 2214, 2266, 772, 800))
    s = cut(
        s,
        box(600, 1400, 2226, 2254, 792, 801),
        box(600, 1400, 2226, 2254, 771, 785),
        box(600, 642, 2226, 2254, 770, 801),
        box(1341.5, 1400, 2226, 2254, 770, 801),
        box(627.5, 632.5, 2216, 2264, 786.5, 801),
        box(1349.5, 1358.5, 2216, 2264, 786.5, 801),
        *(hz(3.4, *p, 780, 801) for p in up),
        *(hz(6.5, *p, 780, 792) for p in up),
        *(hz(4, *p, 792, 801) for p in pins),
        *(hz(4, *p, 784, 793) for p in low),
        *(hz(3.3, *p, 788, 801) for p in ac),
        *(hz(2.5, 640.0 + 40 * i, y, 786, 796) for i in range(18) for y in (2197.0, 2283.0)),
        *(hz(2.5, *p, 790, 801) for p in ((635.2, 2219.0), (635.2, 2261.0), (1346.6, 2219.0), (1346.6, 2261.0))),
    )
    m.add(
        'slide',
        s,
        AL + ', plate 30 mm',
        'Grooves for the belt above and below. Screw the upper carriages on before the lower rails. The two rail seats below must be level within 0.03 mm.',
        **st,
    )
    m.parts[-1]['at'] = ([642, 1341.5], [2214, 2226, 2254, 2266], [785, 787, 792])
    m.screws.update({'dowel pin 4x14': 4, 'dowel pin 4x16': 4, 'M3x6': 4, 'washer M3': 4})
    [m.add(f'stop_{i + 1}', hz(4, *p, 792, 806), BU, '', buy=True, **st) for i, p in enumerate(pins)]
    [m.add(f'low_stop_{i + 1}', hz(4, *p, 775, 791), BU, '', buy=True, **st) for i, p in enumerate(low)]
    m.may |= {(f'{a}stop_{i}', 'slide') for a in ('', 'low_') for i in range(1, 5)}
    for i, x in enumerate((630.0, 1354.0)):
        n = f'roller_{i + 1}'
        m.add(
            n,
            cut(
                fuse(G.cy(18.3, x, 0, 2234.5, 2245.5), G.cy(23, x, 0, 2234.5, 2235.5), G.cy(23, x, 0, 2244.5, 2245.5)),
                G.cy(9, x, 0, 2230, 2250),
                G.cy(11.02, x, 0, 2234, 2238.5),
                G.cy(11.02, x, 0, 2241.5, 2246),
            ),
            'POM, turned',
            'Two seats 11H7 x 4 for the bearings.',
            group='turns2',
        )
        for j, y in enumerate((2234.5, 2241.5)):
            m.add(
                f'{n}_bearing_{j + 1}',
                cut(G.cy(11, x, 0, y, y + 4), G.cy(5.02, x, 0, y - 1, y + 5)),
                BU,
                'MR115',
                buy=True,
                **st,
            )
            m.may |= {(f'{n}_bearing_{j + 1}', n), (f'{n}_bearing_{j + 1}', f'{n}_pin')}
        for j, (a, b) in enumerate(((2226.3, 2234.5), (2245.5, 2253.7))):
            m.add(
                f'{n}_spacer_{j + 1}',
                cut(G.cy(8, x, 0, a, b), G.cy(5.2, x, 0, a - 1, b + 1)),
                'steel or brass, turned',
                'Keeps the roller in the middle.',
                **st,
            )
        m.add(
            f'{n}_pin',
            G.cy(5, x, 0, 2216.2, 2263.8),
            'steel, ground pin 5h6',
            'Lies in the groove from above. The washers of two screws beside the groove keep it there.'
            + (' Push it outwards with shims until the belt is tight.' if i else ''),
            **st,
        )
        m.may |= {(f'{n}_pin', 'slide'), (f'{n}_pin', n)}
        m.screws['bearing MR115'] += 2
    m.add(
        'low_belt',
        cut(
            G.slab([(630, 0, 10.3), (1354, 0, 10.3)], 2235, 2245, 60),
            G.slab([(630, 0, 9.17), (1354, 0, 9.17)], 2234, 2246, 60),
        ),
        BU,
        '',
        buy=True,
        group='turns2',
    )
    m.screws['belt S3M open, 10 mm wide, 1.6 m'] += 1
    hc = [(1311.0, 2231.5), (1327.0, 2231.5), (1311.0, 2248.5), (1327.0, 2248.5)]
    m.add(
        'roof_arm',
        cut(
            fuse(box(1306, 1332, 2214, 2266, 801, 835), box(1306, 1332, 2228, 2252, 799.2, 801)),
            *(hz(4.2, 1319, y, 822, 836) for y in (2221, 2259)),
            *(hz(2.5, *p, 798, 809) for p in hc),
        ),
        AL,
        'Holds the upper run of the belt round the slide. Clamp the belt before the slide goes in, then screw the arm to the roof from above.',
    )
    m.add(
        'roof_clamp',
        cut(
            box(1306, 1332, 2228, 2252, 792.8, 799.2),
            box(1300, 1340, 2234.8, 2245.2, 797.4, 800),
            *(hz(3.4, *p, 790, 800) for p in hc),
            *(Part.makeCone(3.2, 1.7, 1.5, V(*p, 792.79)) for p in hc),
        ),
        AL + ', flat bar 25x8',
        'Pocket 1.8 mm deep pinches the belt of 2.2 mm.',
    )
    [rh(m, 'Roof', (1319.0, y, 840.0), 5.5, 5, 'through, countersunk: arm of the belt') for y in (2221.0, 2259.0)]
    lc = [(661.0, 2231.5), (689.0, 2231.5), (661.0, 2248.5), (689.0, 2248.5)]
    lb = [(667.0, 2240.0), (683.0, 2240.0)]
    m.add(
        'lug',
        cut(
            box(655, 695, 2228, 2252, 771, 778.8),
            *(hz(2.5, *p, 770, 780) for p in lc),
            *(hz(3.3, *p, 770, 780) for p in lb),
        ),
        AL + ', flat bar 25x8',
        'Both ends of the belt lie on it, 20 mm each.',
        group='arm',
    )
    m.add(
        'lug_clamp',
        cut(
            box(655, 695, 2228, 2252, 778.8, 784.2),
            box(650, 700, 2234.8, 2245.2, 778, 780.6),
            *(hz(3.4, *p, 778, 785) for p in lc),
            *(Part.makeCone(1.7, 3.2, 1.5, V(*p, 782.71)) for p in lc),
        ),
        AL + ', flat bar 25x6',
        'Pocket 1.8 mm deep pinches the belt of 2.2 mm.',
        group='arm',
    )
    [
        m.hole(
            'Synchronous extension body 1', 'z', (*p, 745.0), 4.5, 26, 'through, counterbore 8 x 16: lug of the belt'
        )
        for p in lb
    ]
    m.screws.update({'M3x10 countersunk': 8, 'M4x16': 2, 'M5x12 countersunk': 2})
    m.may |= {('low_belt', x) for x in ('roof_arm', 'roof_clamp', 'lug', 'lug_clamp', 'roller_1', 'roller_2')}
    r1, r2, zb = 620.0, 1294.0, 862.5
    K = F(1, 0.0, 0.0)
    fs = [(592.0, 2212.0), (616.0, 2212.0), (592.0, 2233.0)]
    ms = [
        (1300.0, 2212.0),
        (1326.0, 2212.0),
        (1326.0, 2233.0),
    ]  # the first belt runs above the roof: under it there is no room for a motor, and 57 mm above it hangs the next deck
    m.add(
        'idler_bracket',
        cut(
            fuse(box(585, 624, 2206, 2251, 840, 846), box(585, 636, 2245, 2251, 840, 876)),
            hy(5.5, r1, zb, 2240, 2255),
            Part.makeCone(2.75, 5.2, 2.5, V(r1, 2248.51, zb), V(0, 1, 0)),
            *(hz(4.5, *p, 838, 848) for p in fs),
        ),
        AL + ', angle 50x40x6',
        'Cut from a standard angle.',
    )
    m.add(
        'motor_bracket',
        cut(
            fuse(box(1290, 1335, 2206, 2251, 840, 846), box(1268, 1335, 2245, 2251, 840, 885)),
            *head(K, 'G5', 'N17/X1', 'motor_bracket', r2, zb, 2251, 1, 6),
            *(f.slab([(x - 4, y - 2240, 2.3), (x + 4, y - 2240, 2.3)], 838, 848) for x, y in ms),
        ),
        AL + ', angle 50x50x6',
        'Three slots to tension the belt. Bore 25H7 for the centring of the gearhead, its four holes are countersunk from the side of the belt.',
    )
    [rh(m, 'Roof', (*p, 840.0), 3.3, 5, 'M4 thread, through, belt drive of the boom') for p in fs + ms]
    m.screws.update({'M4x10': 6, 'washer M4': 6, 'M4x10 countersunk': 4})
    motor(m, K, 'G5', r2, zb, 2251, 1, 0)
    pulley(m, K, 20, r2, zb, 2226.5, 2237.5, 8, 'pulley', hub=(15, 2237.5, 2241.5), flanged=True)
    idler(m, K, r1, zb, 2245, -1, 7.5, 6)
    loop(m, K, (r1, zb), (r2, zb), 2227, 2237, 1.5)
    hs = [(643.0, 2232.0), (659.0, 2232.0)]
    cs = [(x, y) for x in (640.0, 662.0) for y in (2223.6, 2240.4)]
    m.add(
        'arm',
        cut(
            fuse(
                box(636, 666, 2214, 2226, 800, 806),
                box(636, 666, 2254, 2266, 800, 806),
                box(636, 666, 2214, 2266, 801, 806),
                box(636, 666, 2228, 2236, 801, 846.3),
            ),
            *(hz(4.5, *p, 799, 807) for p in ac),
            *(hz(3.3, *p, 836, 847) for p in hs),
        ),
        AL,
        'Goes through the slot in the roof when the slide is pushed in.',
        **st,
    )
    m.add(
        'head',
        cut(
            box(636, 666, 2220.5, 2243.5, 846.3, 852.3),
            *(hz(4.5, *p, 845, 853) for p in hs),
            *(Part.makeCone(2.25, 4.2, 2, V(*p, 850.31)) for p in hs),
            *(hz(2.5, *p, 845, 853) for p in cs),
        ),
        AL + ', flat bar 25x6',
        'Screw it on the arm from above the roof, then lay both ends of the belt on it.',
        **st,
    )
    m.add(
        'belt_clamp',
        cut(
            box(636, 666, 2220.5, 2243.5, 852.3, 857.7),
            box(630, 672, 2226.8, 2237.2, 851, 854.1),
            *(hz(3.4, *p, 851, 859) for p in cs),
            *(Part.makeCone(1.7, 3.2, 1.5, V(*p, 856.21)) for p in cs),
        ),
        AL + ', flat bar 25x6',
        'Pocket 1.8 mm deep pinches the belt of 2.2 mm.',
        **st,
    )
    m.may |= {('belt', 'head')}
    ct = [(x, 2199.0) for x in (700.0, 900.0, 1100.0, 1250.0)] + [(x, 2259.0) for x in (700.0, 900.0, 1100.0)]
    m.add(
        'cover',
        cut(
            fuse(
                cut(
                    box(583, 1340, 2203, 2255, 840, 881),
                    box(584.5, 1338.5, 2204.5, 2253.5, 839, 879.5),
                    box(1262, 1341, 2244, 2256, 839, 882),
                ),
                box(583, 1340, 2194, 2203.5, 840, 841.5),
                box(583, 1262, 2254, 2264, 840, 841.5),
            ),
            *(hz(3.4, *p, 839, 843) for p in ct),
        ),
        'EN AW-5754-H22, sheet 1.5 mm, folded',
        'Covers the belt, so that nobody can reach into it. Open at the motor.',
    )
    [rh(m, 'Roof', (*p, 840.0), 2.5, 5, 'M3 thread, through, cover of the belt') for p in ct]
    m.screws.update({'M3x6': 7, 'M4x12': 4, 'M4x10 countersunk': 2, 'M3x10 countersunk': 4})
    m.may |= {
        (a, f'# inner leaf {i}')
        for a in ('lug', 'lug_clamp', *(f'low_carriage_{n}_{i}' for n in ('front', 'rear') for i in (1, 2)))
        for i in (3, 4)
    }  # the screen closes when the boom is home: the boom below these parts has the same rule
    return [m]


def inv(m, name, x, y, z, grp):
    """Carriage MGN15H that hangs under a rail along x whose foot lies at z."""
    s = box(x - 29.4, x + 29.4, y - 16, y + 16, z - 16, z - 4)
    m.add(name, cut(s, box(x - 99, x + 99, y - 7.6, y + 7.6, z - 10.1, z + 1)), BU, '', buy=True, group=grp)


def bolted():
    """Holes for bought rails, carriages, gearboxes, cups and pins that are screwed straight to a machine part: the hole pattern of the maker, in the parts that carry them."""
    L = []
    T = lambda M_, deep, why: f'M{M_:g} thread, {deep}, {why}'

    def new(name, mach, item, why):
        m = one(name, mach, item, 'fixed', why, [])
        m.replaces = []
        L.append(m)
        return m

    m = new(
        'N01_floor_rails',
        'N01',
        'Floor rail 1',
        'HGR25 rails with M6 screws every 60 mm through the bar into the sole plate, HGH25 carriages with four M6 each, rack CALP-2.0-1000 with its own eight holes for M6.',
    )
    for b, y in ((1, 2072.5), (2, 2672.5)):
        for x in [430.0 + 60 * n for n in range(20)]:
            m.hole(f'Rail bar {b}', 'z', (x, y, 470.0), 6.6, 10, 'through: floor rail')
            m.hole('Sole plate', 'z', (x, y, 460.0), 5, 10, T(6, 'through', 'floor rail'))
        for x in (700.0, 1300.0):
            [
                m.hole(
                    'truck body 1' if x < 1000 else 'truck body 2',
                    'z',
                    (x + a, y + c, 564.0),
                    6.6,
                    54,
                    'through, counterbore 11 x 6.4: carriage of the floor rail',
                )
                for a in (-17.5, 17.5)
                for c in (-17.5, 17.5)
            ]
    [
        m.hole('Sole plate', 'z', (560.19 + 125.66 * n, 2570.0, 460.0), 5, 10, T(6, 'through', 'travel rack'))
        for n in range(8)
    ]
    m.screws.update({'M6x30': 40, 'M6x55': 16, 'M6x25': 8})
    m = new(
        'N01_mast_rails',
        'N01',
        'Mast rail-1',
        'HGR15 rails with M4 screws every 60 mm, two HGH15 carriages on each side with four M4 each.',
    )
    for s, xm, xf in (('-1', 690.0, 730.0), ('1', 1310.0, 1270.0)):
        [
            m.hole(f'mast{s}', 'x', (xm, 2372.0, 626.0 + 60 * n), 3.3, 11.4, T(4, '10 deep', 'mast rail'))
            for n in range(35)
        ]
        [
            m.hole(f'guided catch{s}', 'x', (xf, y, z), 4.5, 12, 'through, counterbore 8 x 4.4: lift carriage')
            for y in (2359.0, 2385.0)
            for z in (667.7, 693.7, 746.3, 772.3)
        ]
    m.screws.update({'M4x16': 70, 'M4x12': 16})
    m = new(
        'N01_jaw_rails',
        'N01',
        'Jaw rail-1',
        'MGNR12 rails with M3 screws every 25 mm, one MGN12H carriage on each. Screw the foot on the carriage first, then the arm on the foot.',
    )
    for s, k in (('-1', -1), ('1', 1)):
        [
            m.hole('crosshead', 'z', (1000 + k * (256.0 - 25 * n), 2372.5, 642.0), 2.5, 9, T(3, '8 deep', 'jaw rail'))
            for n in range(7)
        ]
        [
            m.hole(
                f'Jaw arm foot{s}',
                'z',
                (1000 + k * 244.0 + a, 2372.5 + b, 663.0),
                3.4,
                8,
                'through, counterbore 6.5 x 3.3: jaw carriage',
            )
            for a in (-10, 10)
            for b in (-10, 10)
        ]
    m.screws.update({'M3x10': 14, 'M3x8': 8})
    m = new(
        'N01_gearbox',
        'N01',
        'Lift worm gearbox',
        'Worm gearbox NMRV040 on its own feet: four M6, 60 mm along the output shaft and 70 mm along the worm. Order it with flange IEC 71 B14 and a double output shaft.',
    )
    for x in (970.0, 1030.0):
        for y in (2407.0, 2477.0):
            m.hole('Gearbox pad', 'z', (x, y, 3017.0), 6.6, 5, 'through: worm gearbox')
            m.hole('Head beam body 2 body 1', 'z', (x, y, 3012.0), 5, 12, T(6, 'through', 'worm gearbox'))
    [
        m.hole(
            'Lift motor adapter',
            'y',
            (1000.0 + a, 2357.0, 3107.0 + b),
            6.6,
            12,
            'through, counterbore 11 x 6.4: flange of the gearbox',
        )
        for a in (-30.05, 30.05)
        for b in (-30.05, 30.05)
    ]
    [
        m.hole(
            'Lift motor adapter',
            'y',
            (1000.0 + a, 2357.0, 3107.0 + b),
            4.2,
            12,
            T(5, 'through', 'motor, turned by 45 degrees'),
        )
        for a, b in ((-35, 0), (35, 0), (0, -35), (0, 35))
    ]
    m.hole('Lift motor adapter', 'y', (1000.0, 2357.0, 3107.0), 50, 12, 'through, H7: collar of the motor')
    m.screws.update({'M6x25': 4, 'M6x16': 4, 'M5x16': 4})
    m = new(
        'N05_feed_rail',
        'N05',
        'Feed rail',
        'MGNR9 rail with M3 screws every 20 mm, two MGN9C carriages with four M3 each. The rack has no holes: drill and tap six M4, 7 deep, in its back at the places of the screws, clamped to the ram.',
    )
    [
        m.hole('Feed slide', 'z', (x + a, 2240.0 + b, 596.0), 3.4, 4, 'through, countersunk: feed carriage')
        for x in (1725.0, 1775.0)
        for a in (-5, 5)
        for b in (-7.5, 7.5)
    ]
    [m.hole('Feed ram', 'z', (1724.0 + 20 * n, 2240.0, 610.0), 2.5, 9, T(3, '8 deep', 'feed rail')) for n in range(19)]
    [
        m.hole('Feed ram', 'y', (x, 2225.0, 615.0), 4.5, 30, 'through, counterbore 8.2 x 6.4: feed rack')
        for x in (1717.0, 1754.0, 1834.0, 1914.0, 1994.0, 2074.0)
    ]
    m.screws.update({'M3x6 countersunk': 8, 'M3x8': 19, 'M4x30': 6})
    m = new(
        'A-Regrip-cradle_hooks',
        'A-Regrip-cradle',
        'Hook rail',
        'MGNR9 rail with M3 screws, one MGN9C carriage for each hook. The screws of the toe and the cap stand further out, so that the screws of the carriage pass between them.',
    )
    [
        m.hole('Hook beam', 'z', (1000.0, y, 666.0), 2.5, 9, T(3, '7.5 deep', 'hook rail'))
        for y in (2079.5, 2099.5, 2119.5, 2179.5, 2199.5, 2219.5)
    ]
    for s, y, f, g in (('-1', 2083.0, 2076.5, 2088.5), ('1', 2214.0, 2220.5, 2208.5)):
        [
            m.hole(f'hook{s}', 'z', (1000.0 + a, y, 598.0), 3.4, 58, 'through, counterbore 6.2 x 50.8: hook carriage')
            for a in (-7.5, 7.5)
        ]
        for n, z in (('toe', 601.0), ('cap', 627.0)):
            [m.hole(f'hook{s}', 'y', (1000.0 + a, f, z), 2.9, 12, 'through, counterbore: ' + n) for a in (-17.0, 17.0)]
            [
                m.hole(f'hook{s} {n}', 'y', (1000.0 + a, g, z), 2.05, 7.5, T(2.5, '6.5 deep', 'hook'))
                for a in (-17.0, 17.0)
            ]
    m.screws.update({'M3x8': 6, 'M3x10': 4, 'M2.5x16': 8})
    CUP = 'Suction cup with male thread G1/8, 8 mm long. It goes through the plate from below, the hose fitting above is its nut.'
    for name, mach, item, part, C_, top, pocket in (
        (
            'H-Datum-fixture_cups',
            'H-Datum-fixture',
            'Cup-1-1',
            'Gripper',
            [(x, y) for x in (910.0, 1090.0) for y in (2225.0, 2275.0)],
            616.0,
            6.5,
        ),
        (
            'H-Form-press_cups',
            'H-Form-press',
            'Cup-80_-56',
            'Vacuum platen',
            [(x, y) for x in (927.0, 972.0) for y in (2301.0, 2389.0)],
            634.0,
            7.5,
        ),
        ('N13_cups', 'N13', 'Cup-78', 'Vacuum beam', [(940.0, 2240.0), (1060.0, 2240.0)], 710.0, 14.5),
        (
            'N14_cups',
            'N14',
            'cup -74 -20',
            'plenum',
            [(x, y) for x in (926.0, 1074.0) for y in (2340.0, 2380.0)],
            750.0,
            2.5,
        ),
    ):
        m = new(name, mach, item, CUP)
        th = {'Gripper': 10, 'Vacuum platen': 11, 'Vacuum beam': 18, 'plenum': 6}[part]
        [
            (
                m.hole(part, 'z', (*p, top), 10, th, 'through: suction cup, G1/8'),
                m.hole(part, 'z', (*p, top), 22, pocket, 'round pocket from above: fitting that holds the cup'),
            )
            for p in C_
        ]
        m.screws.update({'push-in fitting G1/8 female, 6 mm hose': len(C_), 'sealing washer G1/8': len(C_)})
    L += air_on_heads()
    m = new(
        'E-Storage_yoke',
        'E-Storage',
        'Yoke',
        'The magnet arm lay loose against its carriage. Two M5 screws through the carriage into the end of the arm. Screw it on before the bracket of the lift. Each magnet sits in its printed block: glue it in, drill the block 2.5 mm through the holes of the arm and put two M3x25 in from above, they cut their own thread.',
    )
    for y in (2211.0, 2231.0):
        m.hole('Z carriage', 'x', (1105.0, y, 761.0), 5.5, 20, 'through, countersunk: yoke')
        m.hole('Yoke', 'x', (1085.0, y, 761.0), 4.2, 18, T(5, '15 deep', 'yoke'))
    [
        m.hole('Yoke', 'z', (x, y, 759.0), 3.4, 16, 'through, countersunk: block of the magnet')
        for x in (950.0, 1050.0)
        for y in (2210.5, 2249.5)
    ]
    m.screws.update({'M5x35 countersunk': 2, 'M3x25 countersunk': 4})
    m = new(
        'E-Distribution_pins',
        'E-Distribution',
        'Spring 0',
        'Spring pins P19-0121 have a plain tail and no thread. Each sits in a bore, a drop of epoxy holds it, its wire is soldered on from above.',
    )
    [m.hole('Die', 'z', (*p, 680.0), 1.05, 12, 'through: tail of a spring pin') for p in PINS()]
    return L


def elbow(m, name, at, way, out):
    """Elbow fitting SMC KQ2L06-G01: at = middle of the thread in the face, way = direction out of the face, out = direction of the hose."""
    a, w, o = V(*at), V(*way), V(*out)
    m.add(
        name,
        fuse(Part.makeCylinder(6, 17.6, a, w), Part.makeCylinder(5.2, 20, a + w * 12.4, o)),
        BU,
        'Elbow fitting G1/8 for the hose 6 x 4, SMC KQ2L06-G01. Turn its head to the hose before the thread is tight.',
        buy=True,
    )
    return a + w * 12.4 + o * 20


def air_on_heads():
    """Fittings and short hoses on the heads whose cups had no way for the air. The way from the pump to here: Electrical/vacuum_lines.pdf."""
    L = []
    m = one(
        'N17_air',
        'N17',
        'Vacuum manifold',
        U_group('N17', 'Vacuum manifold'),
        'Two bars on the manifold, each joins the two pads below it. Only 13 mm are free between manifold and boom: no elbow would stand there, so the hoses come in from the front.',
    )
    m.replaces = []
    top = 718.0
    for i, x in enumerate((705.0, 845.0), 1):
        m.add(
            f'air_bar_{i}',
            cut(
                box(x - 8, x + 8, 2180, 2300, top, top + 10),
                box(x - 3, x + 3, 2188, 2292, top - 1, top + 4),
                hy(4.2, x, top + 5.2, 2179, 2198),
            ),
            'EN AW-6082, flat bar 16x10',
            'Groove below 6 wide and 4 deep. Hole 4.2, 18 deep and 5.2 above the glued face, from the front end into the groove, its first 7 mm with thread M5. Roughen both faces and glue the bar on the manifold over the two holes, with epoxy DP420 all round the groove. Blow through it before the epoxy is hard.',
        )
        m.add(
            f'fitting_{i}',
            hy(7.9, x, top + 5.2, 2165.3, 2180),
            BU,
            'Push-in fitting M5 for the hose 4 x 2.5, SMC KQ2H04-M5.',
            buy=True,
        )
        for y in (2192.0, 2288.0):
            m.hole('Vacuum manifold', 'z', (x, y, top), 8, 8, 'through: air of the pad below')
    m.screws.update({'push-in fitting M5, 4 mm hose': 2})
    # the screens pass in front of and behind the head, never over it: only the box round their whole way does
    m.may |= {(p['name'], f'# inner leaf {n}') for p in m.parts for n in (3, 4)}
    L.append(m)
    m = one(
        'L-Issue-rack_air',
        'L-Issue-rack',
        'vacuum manifold',
        U_group('L-Issue-rack', 'vacuum manifold'),
        'The cup screws into the block from below, the hose comes in from the side. Tighten the cup by hand and a quarter of a turn.',
    )
    m.replaces = []
    m.hole('vacuum manifold', 'z', (1000.0, 2160.0, 695.0), 8.8, 14, 'G1/8 thread, 9 deep: cup with male thread')
    m.hole(
        'vacuum manifold', 'y', (1000.0, 2180.0, 704.0), 8.8, 22, 'G1/8 thread, 8 deep, and on into the hole of the cup'
    )
    elbow(m, 'elbow', (1000.0, 2180.0, 704.0), (0, 1, 0), (0, 0, 1))
    m.screws.update({'elbow fitting G1/8, 6 mm hose': 1, 'sealing washer G1/8': 1})
    L.append(m)
    return [*L, flow_block()]


def flow_block():
    """The gauge for vacuum and leak: two sensors and a small hole of known size between them. It takes the place of a printed holder that led no air to them."""
    m = one(
        'S-Utility-witness_flow',
        'S-Utility-witness',
        'Vacuum gauge and flow meter',
        'fixed',
        'The air of the machine under test runs in at A, through the small hole, and out at B. Sensor A shows its vacuum, the difference of both the flow. How to use it: Electrical/vacuum_lines.pdf.',
    )
    m.replaces = []  # the two sensors stay on the order list, Parts/choice.csv
    x0, x1, y0, y1, z0 = 1010.0, 1071.0, 2432.5, 2496.5, 491.0
    top, mid, A, B = z0 + 20, z0 + 10, 1025.0, 1052.0
    m.add(
        'block',
        cut(
            box(x0, x1, y0, y1, z0, top),
            *(hy(5.0, x, mid, 2448, y1 + 1) for x in (A, B)),
            *(hy(8.8, x, mid, y1 - 14, y1 + 1) for x in (A, B)),
            *(hz(4.2, x, 2452.0, mid, top + 1) for x in (A, B)),
            hx(4.2, 2464.0, mid, A + 4.5, x1 + 1),
            hx(0.8, 2464.0, mid, A, A + 5),
            *(hz(4.5, x, y, z0 - 1, top + 1) for x, y in ((1015.0, 2437.5), (1066.0, 2491.5))),
            *(hz(8.0, x, y, z0 + 4, top + 1) for x, y in ((1015.0, 2437.5), (1066.0, 2491.5))),
        ),
        'EN AW-6082, flat bar 65x20',
        'Two holes 5 from the back face, 48.5 deep, the first 14 with thread G1/8, face round it flat. Two holes 4.2 from above into them with thread M5, 5 deep: sensors. From the right side 4.2 to 2 mm before the left hole, its first 8 with thread M5, then drill 0.8 through the last 2 mm, no burr, no countersink: this hole measures. Stamp A beside the left port, B beside the right one. Blow it clean',
    )
    for n, x in (('a', A), ('b', B)):
        m.add(
            f'sensor_{n}',
            fuse(hz(8.0, x, 2452.0, top, top + 5), box(x - 5, x + 5, 2443, 2461, top + 4, top + 28)),
            BU,
            '',
            buy=True,
        )
        elbow(m, f'elbow_{n}', (x, y1, mid), (0, 1, 0), (0, 0, 1))
    m.screws.update({'elbow fitting G1/8, 6 mm hose': 2, 'sealing washer G1/8': 2, 'set screw M5x8': 1})
    m.may |= {(p, '# Vacuum gauge and flow meter') for p in ('block', 'sensor_a', 'sensor_b', 'elbow_a', 'elbow_b')}
    return m


def U_group(machine, part):
    import unitspace as U

    return next(p['group'] for p in U.S[machine]['parts'] if p['name'] == part)


def PINS():
    import unitspace as U

    return [(p['centre'][0], p['centre'][1]) for p in U.S['E-Distribution']['parts'] if p['name'].startswith('Spring ')]


def small_items():
    """Pieces that the lists called 'made here' and that had no drawing."""
    L = []
    m = one(
        'C-Receiver_matrix',
        'C-Receiver-adapter',
        'matrix',
        'fixed',
        'Leads the wires of the contacts away, each to its own terminal.',
    )
    s = cut(
        box(952, 1048, 2303, 2308, 744, 794),
        *(hy(1.5, 958 + 4 * i, z, 2300, 2310) for i in range(21) for z in (762, 768, 774, 780)),
        *(hy(3.4, x, 750, 2300, 2310) for x in (960, 1040)),
        *(hy(3.4, x, 788, 2300, 2310) for x in (960, 1040)),
    )
    m.add(
        'plate',
        s,
        'glass-epoxy G10, 5 mm',
        '84 holes in four rows, 4 mm apart. Solder one wire in each eyelet, number the rows A to D.',
    )
    for i, x in enumerate((960, 1040)):
        m.add(
            f'angle_{i + 1}',
            cut(
                fuse(box(x - 8, x + 8, 2301, 2303, 744, 758), box(x - 8, x + 8, 2287, 2303, 744, 746)),
                hy(3.4, x, 750, 2290, 2310),
                hz(4.5, x, 2294, 740, 750),
            ),
            'steel angle 2 mm',
            '',
        )
        m.hole('crosshead', 'z', (x, 2294, 744.0), 3.3, 10, 'M4 thread, 8 deep, angle of the terminal plate')
    m.screws.update({'M3x12 with nut': 2, 'M4x8': 2})
    L.append(m)
    m = one(
        'E-Linear_foot',
        'E-Linear',
        'probe foot',
        'head',
        'Carries the gap probe beside the Hall head, electrically insulated.',
    )
    m.add(
        'foot',
        cut(
            box(917, 950, 2263, 2283, 639, 654),
            hz(6, 941, 2273, 630, 660),
            hy(2.5, 941, 651.2, 2262, 2271),  # above the two screws, which run across at 645
            *(hx(3.4, y, 645, 910, 960) for y in (2267.5, 2278.5)),
            *(hx(6.5, y, 645, 921, 960) for y in (2267.5, 2278.5)),
        ),
        'glass-epoxy G10, 15 mm',
        'Bore 6 for the shank of the probe, held by an M3 set screw. Two M3 screws into the head.',
    )
    m.screws.update({'M3x12': 2, 'set screw M3x6': 1})
    L.append(m)
    m = one(
        'E-Winder_coupler',
        'E-Winder',
        'Coupler',
        'tow',
        'No 5 mm shaft coupling of 10 mm diameter is sold. Split sleeve, clamped on both ends.',
    )
    s = cut(
        box(850, 890, 2235, 2245, 576, 588),
        hx(5.02, 2240, 582, 840, 900),
        box(840, 900, 2239.6, 2240.4, 582, 590),
        *(hy(2.05, x, 586.1, 2234, 2240) for x in (856, 884)),
        *(hy(2.7, x, 586.1, 2240, 2246) for x in (856, 884)),
        *(hz(3.3, x, 2240, 575, 579) for x in (863, 877)),
    )
    m.add(
        'sleeve',
        s,
        'steel, bright flat bar 12x10 mm',
        'Bore 5H7 right through, then slit from above. The clamping screws run above the shaft.',
    )
    m.screws.update({'M2.5x8': 2, 'M4x16 countersunk, cut to 15': 2})
    [
        m.hole('Tow shoe', 'z', (x, 2240, 564.0), 4.5, 12, 'through, countersunk from below: coupling sleeve')
        for x in (863.0, 877.0)
    ]
    L.append(m)
    for i, x in ((0, 840.0), (1, 1140.0)):
        m = one(
            f'N13_toggle_{i}',
            'N13',
            f'Toggle{i}',
            'fixed',
            'Turned by hand: lever up is open, lever down to the front pushes the ram 1.9 mm and holds itself, because it stops just past its dead point.',
            [f'Toggle{i}', f'Ram{i}'],
        )
        s = cut(
            box(x - 15, x + 15, 2045, 2095, 470, 534.1),
            box(x - 9.2, x + 9.2, 2040, 2063, 482, 540),
            box(x - 7.05, x + 7.05, 2060, 2096, 519.9, 540),
            hx(6.02, 2052, 527, x - 20, x + 20),
            *(hz(4.5, x + a, b, 465, 530) for a, b in ((-5.5, 2051), (5.5, 2051), (0, 2074))),
            *(hz(8.2, x + a, b, 477.5, 530) for a, b in ((-5.5, 2051), (5.5, 2051), (0, 2074))),
            hz(3, x, 2088, 510, 525),
            *(hz(2.5, x + a, b, 524, 536) for a in (-11, 11) for b in (2069, 2090)),
        )
        m.add(
            'body',
            s,
            'steel, bright flat 30x50',
            'Bore 6H7 through both cheeks. Mill the channel 14.1 wide for the ram.',
        )
        m.add(
            'cover',
            cut(
                box(x - 15, x + 15, 2064, 2095, 534.1, 539.1),
                *(hz(3.4, x + a, b, 533, 540) for a in (-11, 11) for b in (2069, 2090)),
            ),
            'steel 5 mm',
            'Closes the channel, the ram moves freely under it.',
        )
        m.add('pin', hx(6, 2052, 527, x - 15, x + 15), 'steel, dowel pin 6x30', 'Glued into the cam.')
        m.add(
            'cam',
            cut(hx(14, 2052, 525.1, x - 9, x + 9), hx(6.02, 2052, 527, x - 10, x + 10), hz(4.2, x, 2052, 529, 540)),
            'silver steel 1.2210, turned',
            'Bore 1.9 mm off centre. M5 thread for the lever. Harden it.',
        )
        m.add(
            'ram',
            cut(
                box(x - 7, x + 7, 2059, 2151, 520, 534),
                box(x - 2.5, x + 2.5, 2066, 2090, 519, 526),
                hy(5, x, 527, 2130, 2152),
            ),
            'steel, bright 14x14',
            'Groove below for the spring that pulls it back. M6 thread in front.',
            group='clamp',
        )
        m.add(
            'front_screw',
            fuse(hy(10, x, 527, 2153.2, 2157), hy(6, x, 527, 2133, 2154)),
            BU,
            'M6x20 with lock nut and a rubber cap. Turn it out until the lever locks with about 150 N.',
            buy=True,
            group='clamp',
        )
        m.add('stop_pin', hz(3, x, 2088, 511.9, 524), 'steel, dowel pin 3x12', '')
        m.add('spring', cut(hy(4.6, x, 523, 2066.1, 2086.4), hy(3.6, x, 523, 2060, 2090)), BU, '', buy=True)
        m.add('handle', fuse(hz(5, x, 2052, 533.2, 575), Part.makeSphere(6, V(x, 2052, 577))), BU, '', buy=True)
        m.screws.update(
            {
                'lever M5x45 with ball': 1,
                'M4x12': 3,
                'M3x8 countersunk': 4,
                'M6x20 with nut and rubber cap': 1,
                'spring 0.4x4.6x25': 1,
                'dowel pin 3x12': 1,
                'dowel pin 6x30': 1,
            }
        )
        m.may |= {('cam', 'handle'), ('pin', 'cam'), ('ram', 'front_screw'), ('front_screw', '# Rail')}
        [
            m.hole('Adapter insert', 'z', (x + a, b, 470.0), 3.3, 9, 'M4 thread, 8 deep, clamp')
            for a, b in ((-5.5, 2051), (5.5, 2051), (0, 2074))
        ]
        L.append(m)
    for n, x, D, bo, gr in (('feedsocket', 970.0, 18.0, 5.0, 10.0), ('returnsocket', 1030.0, 24.0, 8.0, 14.0)):
        m = one(
            f'N15_{n}',
            'N15',
            n,
            'plug',
            'Flat face with an O-ring. The valve behind it shuts the line, so no self-closing coupling is needed.',
        )
        s = fuse(hy(D, x, 630, 2207, 2216), hy(12, x, 630, 2216, 2242))
        s = cut(
            s, hy(bo, x, 630, 2200, 2260), cut(hy(gr + 4.4, x, 630, 2206, 2208.5), hy(gr - 0.4, x, 630, 2200, 2210))
        )
        m.add(
            'face',
            s,
            AL + ', turned',
            f'M12x1 thread behind the plate, nut and hose. Groove for an O-ring {gr:g}x2, 1.5 deep.',
        )
        m.screws.update({f'O-ring {gr:g}x2': 1, 'nut M12x1': 1, f'hose fitting M12x1 for {bo + 1:g} mm hose': 1})
        m.hole('floating plate', 'y', (x, 2216.0, 630.0), 12.2, 20, 'opening, through: water connection')
        m.may |= {
            ('face', '# feedseal'),
            ('face', '# returnseal'),
            ('face', '# feed flexible tail'),
            ('face', '# return flexible tail'),
        }
        L.append(m)
    m = one(
        'N16_wiper',
        'N16',
        'Vacuum shuttle',
        'wipe',
        'Wipes the stencil from below, dry. No vacuum and no web: the fleece is changed by hand after 25 prints or when the camera sees a smear.',
        ['Vacuum shuttle', 'Web and residue scanner'],
    )
    m.add(
        'bar',
        fuse(box(635, 665, 2204.2, 2426.2, 621, 626), box(635, 665, 2204.2, 2228, 621, 630)),
        AL + ', flat bar 30x10',
        'The thick end carries the bracket of the slide. Mill the rest down to 5 mm.',
    )
    m.add(
        'pad',
        box(637, 663, 2230, 2424, 626, 629.9),
        BU,
        'Foam strip 3 mm with a microfibre fleece on top, both self-adhesive. It should press 0.3 to 0.5 mm: set it with paper shims.',
        buy=True,
    )
    m.screws.update({'foam strip 3x26 mm, self-adhesive, 0.2 m': 1, 'microfibre fleece 26x200 mm, self-adhesive': 20})
    L.append(m)
    m = one(
        'N16_print_bar',
        'N16',
        'Enclosed print bar',
        'head',
        'Blade of spring steel, 0.2 mm thick, at 60 degrees. Two end plates keep the paste in front of it.',
    )
    x0, x1 = 738.0, 912.0
    dy, dz = 20 / math.sqrt(3), 20.0
    B = lambda t, z0, z1: [(2266 + (z0 - 630.13) / math.sqrt(3) + t, z0), (2266 + (z1 - 630.13) / math.sqrt(3) + t, z1)]
    a, b_ = B(0, 640, 655), B(0.35, 640, 655)
    m.add(
        'bar',
        cut(
            yz(
                (
                    [
                        (2263.75, 680),
                        (2283.75, 680),
                        (2283.75, 655),
                        (2281.6, 654),
                        b_[0],
                        (B(0.35, 662, 662)[0]),
                        (2263.75, 662),
                    ]
                    if False
                    else (
                        [
                            (2263.75, 680),
                            (2283.75, 680),
                            (2283.75, 656),
                            (2282, 640),
                            (2272.4, 640),
                            (2284.2 - 0.05, 660.3),
                        ]
                        if False
                        else [
                            (2263.75, 680),
                            (2283.75, 680),
                            (2283.75, 640),
                            (2272.3, 640),
                            (2281, 655.1),
                            (2278, 666),
                            (2263.75, 666),
                        ]
                    )
                ),
                x0,
                x1,
            ),
            *(hz(5.5, x, 2269.0, 660, 681) for x in (809.0, 841.0)),
            *(
                Part.makeCylinder(
                    1.25, 9, V(x, 2276.65, 647.5), V(0, math.cos(math.radians(30)), -math.sin(math.radians(30)))
                )
                for x in (750, 787, 825, 863, 900)
            ),
            *(hx(2.5, 2272, 673, a_, a_ + d) for a_, d in ((x0, 9), (x1, -9))),
        ),
        AL + ', bar',
        'The lower face leans 60 degrees. Two holes 5.5 for M5 screws from below into the slider of the pressure drive: put them in before the blade. Five M3 threads for the clamp strip, one in each end.',
    )
    P = [B(0, 630.13, 630.13)[0], B(0, 654.6, 654.6)[0]]
    m.add(
        'blade',
        yz([P[0], P[1], (P[1][0] + 0.3, P[1][1] - 0.1), (P[0][0] + 0.3, P[0][1])], x0 + 1, x1 - 1),
        'spring steel strip 0.2 mm, 28x172',
        'Break the lower edge with a stone. Turn it round when it is worn.',
    )
    m.add(
        'clamp_strip',
        yz(
            [
                (B(-0.05, 640.2, 640.2)[0]),
                B(-0.05, 654.5, 654.5)[0],
                (B(-3.5, 655.5, 655.5)[0]),
                (B(-3.5, 641.2, 641.2)[0]),
            ],
            x0,
            x1,
        ),
        'steel, bright flat 15x3',
        'Five holes 3.4 mm, countersunk.',
    )
    for n, a_, b2 in (('left', 735.0, 738.0), ('right', 912.0, 915.0)):
        m.add(
            f'end_{n}',
            cut(
                yz([(2263.75, 680), (2280, 680), (2280, 650), (2276, 631.6), (2263.75, 631.6)], a_, b2),
                hx(3.4, 2272, 673, a_ - 1, b2 + 1),
            ),
            'POM 3 mm',
            '1.5 mm above the foil. Tape under its edge if paste creeps out.',
        )
    m.screws.update({'M3x10 countersunk': 5, 'M3x8': 2, 'M5x20': 2})
    m.may |= (
        {('blade', 'clamp_strip'), ('blade', 'bar'), ('clamp_strip', 'bar')}
        if False
        else {('blade', 'clamp_strip'), ('blade', 'bar')}
    )
    [m.hole('Pressure servo', 'z', (x, 2273.75, 680.0), 5.5, 3, 'opening') for x in ()]
    L.append(m)
    m = one(
        'N16_projector',
        'N16',
        'SPI projector',
        'fixed',
        'Fixed stripe film, lit from behind. The drive of the tray moves the board a quarter stripe between two pictures.',
    )
    cx, cy_ = 1095.0, 2346.0
    PX, PY = (1061.0, 1129.0), (2302.5, 2390.0)  # screws of the lid: pressed-in brass inserts M3x5.7 in posts of 11 mm
    s = cut(
        box(1055, 1135, 2296.25, 2396.25, 724, 806),
        cut(
            box(1059, 1131, 2300.25, 2392.25, 768, 807),
            *(box(x - 5.5, x + 5.5, y - 5.5, y + 5.5, 767, 808) for x in PX for y in PY),
        ),
        hz(26, cx, cy_, 740, 770),
        hz(12.1, cx, cy_, 720, 745),
        box(cx - 14, cx + 14, 2290, cy_ + 14, 757, 760.2),
        *(hz(4.0, x, y, 799, 807) for x in PX for y in PY),
        box(1054, 1060, 2314, 2378, 785, 800),
    )
    m.add(
        'housing',
        s,
        'PETG, printed black',
        'Bore for a lens M12x0.5 with a brass insert, slot for the film frame, air slots at the side. Paint the inside matt black.',
    )
    m.add(
        'film_frame',
        cut(box(cx - 13.8, cx + 13.8, 2292, cy_ + 13.8, 757.1, 760), hz(20, cx, cy_, 750, 765)),
        'PETG, printed',
        'Holds the stripe film between two cover glasses 24x24x0.15. Pull it out to the front.',
    )
    m.add(
        'lid',
        cut(
            box(1055, 1135, 2296.25, 2396.25, 806, 810),
            *(hz(3.4, x, y, 800, 815) for x in PX for y in PY),
            *(hz(5.5, x, y, 800, 815) for x in (1067.0, 1123.0) for y in (2318.0, 2374.0)),
        ),
        AL + ', plate 4 mm',
        'Cools the lamp. Hangs under the bridge on four M5 screws.',
    )
    m.add('lens', cut(hz(12, cx, cy_, 724.2, 742), hz(6, cx, cy_, 720, 745)), BU, '', buy=True)
    m.add('lamp', hz(20, cx, cy_, 800, 805.9), BU, '', buy=True)
    m.add('condenser', hz(24, cx, cy_, 768.2, 777), BU, '', buy=True)
    m.screws.update(
        {
            'lens M12 16 mm': 1,
            'LED 10 W white on star board': 1,
            'condenser lens 25 mm, f 25 mm': 1,
            'stripe film 20 lines per mm, on order': 1,
            'M3x10': 4,
            'insert M3x5.7 for heat': 4,
            'M5x16': 4,
        }
    )
    [
        m.hole('Bridge', 'z', (x, y, 810.0), 4.2, 14, 'M5 thread, 12 deep, projector')
        for x in (1067.0, 1123.0)
        for y in (2318.0, 2374.0)
    ]
    L.append(m)
    for s_, x0, sx in (('outer', 576.0, 1), ('inner', 1393.0, 1)):
        for j, (y0, y1, dr) in enumerate(((2120.0, 2129.0, 1), (2351.0, 2360.0, -1))):
            m = one(
                f'N17_{s_}_guide_{j}',
                'N17',
                f"{s_} cable guide {-120 if not j else 111}",
                'fixed',
                'Folded channel with a slippery liner. The leaves of the screen run in it.',
            )
            w = sorted((y0 if dr > 0 else y1, (y0 + 1.5) if dr > 0 else y1 - 1.5))
            m.add(
                'channel',
                cut(
                    fuse(
                        box(x0, x0 + 30, *w, 465, 835),
                        box(x0, x0 + 1.5, y0, y1, 465, 835),
                        box(x0 + 28.5, x0 + 30, y0, y1, 465, 835),
                    ),
                    *(hy(4.5, x0 + 15, z, y0 - 1, y1 + 1) for z in (485, 650, 815)),
                    *([box(x0 - 1, x0 + 2, 2126, 2130, 805, 836)] if (s_, j) == ('inner', 0) else []),
                ),
                'EN AW-5754-H22, sheet 1.5 mm, folded',
                'PTFE tape inside.'
                + (
                    ' The tape of the hoist N17_Z3 passes through the notch at the top.'
                    if (s_, j) == ('inner', 0)
                    else ''
                ),
            )
            m.screws.update({'M4x10 countersunk': 3, 'nut M4': 3})
            [
                m.hole(
                    'Guard -125' if not j else 'Guard 120',
                    'y',
                    (x0 + 15, 2115.0 if not j else 2365.0, z),
                    4.5,
                    5,
                    'opening, through: guide of the screen',
                )
                for z in (485.0, 650.0, 815.0)
            ]
            L.append(m)
    m = one(
        'N17_leaf',
        'N17',
        'outer leaf 0',
        'outer0',
        'Ten equal leaves make the two screens, five for each. Each leaf lifts the next by its hook, and its ends run in the guides.',
        [],
    )
    m.free = True
    m.replaces = []
    # leaves stand 6 apart. The upper hook reaches 4 over the sheet, the lower one of the next leaf 3.2 back, so they hold each other by 2.2
    y = SCREEN['y']
    m.add(
        'leaf',
        cut(
            fuse(
                box(578.5, 579.5, 2122.5, 2357.5, 470, 540),
                box(575.3, 579.5, 2131, 2349, 470, 471),
                box(578.5, 583.5, 2131, 2349, 539, 540),
            ),
            box(579.5, 590, y - 7, y + 7, 530, 545),
            hx(3.2, y, 482, 570, 590),
        ),
        'EN AW-5754-H22, sheet 1 mm, folded',
        'Five for each screen. Fold the lower edge by 3.2 mm to one side and the upper by 4 mm to the other: they hook into the next leaf. The gap in the upper hook lets lug and tape pass. The hole is for the lug of the hoist N17_Z2 or N17_Z3, only leaf 4 of each screen needs one. The ends stand out by 8.5 mm and run in the channels.',
        n=10,
    )
    m.screws.update({'PTFE tape 10 mm, 5 m': 1})
    L.append(m)
    m = one('N17_cup', 'N17', 'Cup -720 -48', 'head', 'Four soft pads hold about 390 N at half vacuum.', [])
    m.free = True
    m.replaces = []
    m.add(
        'pad',
        cut(hz(60, 705, 2192, 700, 710), hz(50, 705, 2192, 690, 720)),
        'closed-cell sponge rubber EPDM, 10 mm',
        'Cut with a sharp tube or a printed template. Glue it to the manifold.',
        n=4,
    )
    L.append(m)
    m = one(
        'E-Drive_spring_array', 'E-Drive', 'Spring array', 'fixed', 'Ten spring contacts for the plug of the motor.'
    )
    m.add(
        'block',
        cut(
            box(970, 1030, 2359, 2380, 526, 541),
            *(hy(1.7, 975.5 + 5.45 * i, 533.5, 2350, 2390) for i in range(10)),
            *(hy(3.4, x, z, 2350, 2390) for x, z in ((973.5, 529), (1026.5, 538))),
        ),
        'glass-epoxy G10',
        'Drill the ten holes in one setting. Press the sleeves in until they stand flush.',
    )
    m.screws.update({'M3x30': 2})
    [
        m.hole(b, 'y', (x, 2380.0, z), 2.5, 11, 'M3 thread, 10 deep: spring contacts')
        for b, x, z in (('Header support body 1', 973.5, 529.0), ('Header support body 3', 1026.5, 538.0))
    ]
    L.append(m)
    m = one(
        'E-Harness_test_block', 'E-Harness', 'test module', 'fixed', 'Two contacts carry 1 A, two read the voltage.'
    )
    m.add(
        'block',
        cut(
            box(1075, 1090, 2030.5, 2060.5, 572, 586),
            *(hz(1.7, 1082.5, y, 570, 590) for y in (2037, 2042, 2049, 2054)),
            *(hz(3.4, 1079 + 7 * i, y, 570, 590) for i, y in ((0, 2033.8), (1, 2046.5))),
        ),
        'POM',
        '',
    )
    m.screws.update({'M3x20 with nut': 2})
    [
        m.hole('slot insert', 'z', (x, y, 572.0), 3.4, 2, 'opening, through, nut below: test block')
        for x, y in ((1079.0, 2033.8), (1086.0, 2046.5))
    ]
    L.append(m)
    m = one(
        'N01_stub_shaft',
        'N01',
        'Travel pinion',
        'cart',
        'Carries the travel pinion under the truck. The bearing sits in a plate below the truck, 32 mm over the middle of the teeth, so that the gearbox does not carry the push of the rack alone.',
        [],
    )
    f = F(2, 1210.0, 2609.1)
    m.free = True
    m.replaces = []
    m.add(
        'stub_shaft',
        cut(
            fuse(f.cy(20, 0, 0, 461, 560), f.cy(26, 0, 0, 516, 560), f.cy(32, 0, 0, 530, 560)),
            f.cy(14, 0, 0, 524, 561),
            f.bx(-1, 1, 0, 20, 522, 561),
            hx(5, 2620, 545, 1190, 1210),
            hx(6.6, 2620, 545, 1210, 1230),
            f.bx(-3, 3, 6.5, 12, 472, 490),
        ),
        'steel C45, turned, 20h6',
        'Bore 14H7 with clamp screw M6 for the gearbox shaft. Keyway 6P9, 3.5 deep, for the pinion. The shoulder of 26 mm sits on the inner ring of the bearing. Order from below: pinion with its hub up and its set screw on the key, ring, bearing.',
    )
    m.add(
        'distance_ring',
        cut(f.cy(26, 0, 0, 499, 504), f.cy(20.1, 0, 0, 498, 505)),
        'steel, turned',
        'Between the hub of the pinion and the inner ring of the bearing.',
    )
    P4 = [(1171.0, 2592.0), (1249.0, 2592.0), (1171.0, 2628.0), (1249.0, 2628.0)]
    m.add(
        'bearing_plate',
        cut(
            fuse(box(1164, 1256, 2584, 2636, 502, 510), f.cy(53, 0, 0, 510, 516)),
            f.cy(42, 0, 0, 504, 517),
            f.cy(35, 0, 0, 501, 505),
            *(hz(5.5, *p, 501, 511) for p in P4),
            *(hz(9.5, *p, 501, 507.2) for p in P4),
        ),
        AL + ', plate 16 mm',
        'Bore 42 J7, 12 deep, and the round boss in one clamping. The boss stands in the opening of the truck and centres the plate. Four M5 screws from below into the truck.',
    )
    for x, y in P4:
        m.hole(
            'truck body 1' if x < 1200 else 'truck body 2',
            'z',
            (x, y, 510.0),
            4.2,
            14,
            'M5 thread, 12 deep, plate of the lower bearing',
        )
    m.screws.update({'M6x25': 1, 'key 6x6x18': 1, 'bearing 6004': 1, 'M5x12': 4})
    L.append(m)
    m = one(
        'A-Lead_finger',
        'A-Lead-comb',
        'Electric gripper L',
        'fixed',
        'Fingers of the four small grippers in A-Lead-comb and E-Harness.',
        [],
    )
    m.free = True
    m.replaces = []
    m.add(
        'finger',
        cut(
            box(900, 910, 2250, 2252, 570, 604),
            *(hy(3.4, 905, z, 2240, 2260) for z in (594, 600)),
            *(Part.makeCone(1.7, 2.9, 1.2, V(905, 2250.81, z), V(0, 1, 0)) for z in (594, 600)),
            Part.makeCylinder(1.1, 12, V(899, 2252.6, 574), AX['x']),
        ),
        'EN 1.4310 spring strip 2 mm',
        'All eight are the same. The two countersinks are on the side of the notch and no wider than 5.8, because the holes are 6 apart: use a countersink of carbide. The screws DIN 965 M3 x 6 come with our own gripper A15G, their heads must not stand out.',
        n=8,
    )
    L.append(m)
    m = one(
        'reducing_bush',
        'N19',
        'Cascade 0 0',
        'fixed',
        'Between a 4 mm motor shaft and a 5 mm bore: N19 and S-Service-cassette.',
        [],
    )
    m.free = True
    m.replaces = []
    m.add(
        'bush', cut(hz(5, 0, 0, 0, 12), hz(4, 0, 0, -1, 13), box(0, 5, -0.4, 0.4, -1, 13)), 'steel tube 5x0.5', '', n=2
    )
    L.append(m)
    return L


def suction():
    """Where the hoses of the two extractors begin: hood at the blade of the saw, outlet of the printer, canopy above the mouth of the oven. Collar, hoses and benches: hoods.py."""
    import hoods as K

    prism = lambda P, a, b: Part.Face(Part.makePolygon([V(x, y, a) for x, y in [*P, P[0]]])).extrude(
        V(0, 0, b - a)
    )  # noqa: E731
    L = []
    # the saw. Room only between the motors of the two lock screws, which pass on both sides while the blade cuts. Written in mm of the line, turned into those of the machine
    m = one(
        'H-Stock-saw_hood',
        'H-Stock-saw',
        'Bed',
        'fixed',
        'Takes the chips where the blade throws them. Its mouth stands 9 mm beside the edge of the blade, in line with the cut, and the blade has to turn so that its lower side runs into the hood. The hose goes on to the chip extractor.',
    )
    m.replaces = []
    me = lambda P: [(3496.0 - y, x + 1581.0) for x, y in P]  # noqa: E731
    z0, z1 = 595.0, 715.0
    out = me([(618, 2598), (618, 2677), (736, 2677), (736, 2746), (830, 2652), (830, 2598)])
    into = me([(600, 2600), (600, 2675), (738, 2675), (738, 2739.8), (828, 2649.8), (828, 2600)])
    (cx, cy), n, c = me([(783, 2699)])[0], V(-(0.5**0.5), 0.5**0.5, 0), (z0 + z1) / 2
    at = lambda s, z=0.0: V(cx + n.x * s, cy + n.y * s, c + z)  # noqa: E731
    boss = Part.makeCylinder(8, 11, at(14, 47), V(0, 0, 1))
    h = fuse(prism(out, z0, z1), Part.makeCylinder(K.PIPE / 2, 63, at(-3), n), boss)
    feet = [(x, y) for x, _ in me([(0, 2617), (0, 2657)]) for y in (2235.0, 2291.0)]
    h = cut(
        h,
        prism(into, z0 + 2.5, z1 - 2),
        Part.makeCylinder(K.BORE / 2, 70, at(-6), n),
        Part.makeCylinder(2.1, 20, at(14, 40), V(0, 0, 1)),
        *(hz(4.5, x, y, z0 - 1, z0 + 4) for x, y in feet),
    )
    m.add(
        'hood',
        h,
        'ASA, printed',
        'Print it standing on its lower face, with support in the pipe. Thread M5 in the boss on the pipe for the hose end of the pressure switch.',
    )
    x0, x1 = 3496.0 - 2672.0, 3496.0 - 2602.0
    a, b = 2223.0, 2303.0  # outer faces of the legs
    stand = fuse(
        box(x0, x1, a, b, z0 - 2, z0),
        box(x0, x1, a, a + 2, 470, z0),
        box(x0, x1, b - 2, b, 470, z0),
        box(x0, x1, a - 14, a + 2, 470, 472),
        box(x0, x1, b - 2, b + 14, 470, 472),
    )
    low = [(x, y) for x in (x0 + 12, x1 - 12) for y in (a - 7.5, b + 7.5)]
    m.add(
        'stand',
        cut(stand, *(hz(4.5, x, y, z0 - 3, z0 + 1) for x, y in feet), *(hz(4.5, x, y, 469, 473) for x, y in low)),
        'steel sheet 2 mm, folded',
        'Screw it below the hood on the bench, with the heads inside the hood: the key goes in through the mouth.',
    )
    m.screws.update({'M4x12 with nut': 4, 'M4x8': 4})
    [m.hole('Bed', 'z', (x, y, 470.0), 3.3, 10, 'M4 thread, through, stand of the hood') for x, y in low]
    L.append(m)

    # the printer: the collar on its rear wall, and behind it a hole that makes the pressure for the switch
    m = one(
        'H-Polymer_outlet',
        'H-Polymer',
        'wall1',
        'fixed',
        'Here the fume extractor draws 60 m3/h out of the chamber. The hole of 59 mm in the wall is smaller than the hose: it makes the 60 Pa that the pressure switch needs.',
    )
    m.replaces = []
    x, y, z = 1183.0, 2034.0, 760.0
    m.add('collar', K.collar(Part, V, (x, y, z), (1, 0, 0)), 'ASA, printed', K.COLLAR)
    m.screws['M4x10'] += 4
    m.hole('wall1', 'x', (x, y, z), 59, 6, 'opening, through: outlet to the fume extractor')
    for u, v in K.CORNERS:
        m.hole('wall1', 'x', (x, y + u, z + v), 3.3, 6, 'M4 thread, through, collar of the hose')
    L.append(m)

    # the oven: a canopy above its mouth, a flat duct over the header, a pipe with the flow meter
    m = one(
        'N09_canopy',
        'N09',
        'Header',
        'fixed',
        'Catches the smoke of the flux above the mouth of the oven. It does not draw from the hot space: that would cool the oven by more than its heaters can give. 40 m3/h go to the fume extractor.',
    )
    m.replaces = []
    yb, top, zb = 2213.75, 889.0, 800.0
    a, b, yf = 832.0, 1168.0, yb - 122.0
    p, q = 1026.0, 1166.0  # the duct, beside the drive of the gate
    step, end = yb + 34.0, yb + 122.0
    scr = (852.0, 915.0, 1060.0, 1146.0)
    m.add(
        'canopy',
        cut(
            fuse(
                box(a, b, yf, yb, top - 1, top),
                box(a, b, yf, yf + 1, zb, top),
                box(a, a + 1, yf, yb, zb, top),
                box(b - 1, b, yf, yb, zb, top),
                box(a, b, yb - 1, yb, zb, top),
                box(p + 1, p + 2, yb - 1, yb + 11, 817, 886),
                box(q - 2, q - 1, yb - 1, yb + 11, 817, 886),
            ),
            box(p + 2, q - 2, yb - 2, yb + 1, 816, 888),
            *(hy(4.5, x, 806.5, yb - 3, yb + 1) for x in scr),
            *(hx(3.2, yb + 6, z, p - 1, q + 1) for z in (830, 874)),
        ),
        'steel sheet 1 mm, zinc plated, folded',
        'Box, open below. Close its four corners with solder or with a strip and rivets. Two flaps of the opening stand back into the duct.',
    )
    sides = [(p, p + 1), (q - 1, q)]
    nuts = [(yb + 60, 788.0), (yb + 105, 788.0), (yb + 20, 820.0)]
    m.add(
        'duct',
        cut(
            fuse(
                box(p, q, yb + 0.1, end, top - 1, top),
                *(box(u, v, yb + 0.1, end, 815.1, top) for u, v in sides),
                *(box(u, v, step, end, 781, top) for u, v in sides),
            ),
            *(hx(3.2, yb + 6, z, p - 1, q + 1) for z in (830, 874)),
            *(hx(3.2, y, z, p - 1, q + 1) for y, z in nuts),
            *(hx(3.2, end - 7, z, p - 1, q + 1) for z in (800, 870)),
        ),
        'steel sheet 1 mm, zinc plated, folded',
        'Top and two sides of the duct, one piece. The sides get deeper behind the header.',
    )
    m.add(
        'duct_floor',
        cut(
            fuse(
                box(p + 1, q - 1, yb + 0.1, step + 1, 814.1, 815.1),
                box(p + 1, q - 1, step, step + 1, 781, 815.1),
                box(p + 1, q - 1, step, end - 1.1, 781, 782),
                *(box(u, v, yb + 12, step + 1, 814.1, 826) for u, v in ((p + 1, p + 2), (q - 2, q - 1))),
                *(box(u, v, step, end - 14, 781, 794) for u, v in ((p + 1, p + 2), (q - 2, q - 1))),
            ),
            *(hx(3.2, y, z, p - 1, q + 1) for y, z in nuts),
        ),
        'steel sheet 1 mm, zinc plated, folded',
        'Floor of the duct. Its front part lies on the header and carries the weight.',
    )
    X, Z = 1090.0, 835.0
    m.add(
        'duct_end',
        cut(
            fuse(
                box(p + 1, q - 1, end - 1, end, 782.1, top - 1.1),
                *(box(u, v, end - 12, end, 790, 884) for u, v in ((p + 1, p + 2), (q - 2, q - 1))),
            ),
            hy(K.BORE, X, Z, end - 3, end + 1),
            *(hy(4.5, X + u, Z + v, end - 3, end + 1) for u, v in K.CORNERS),
            *(hx(3.2, end - 7, z, p - 1, q + 1) for z in (800, 870)),
        ),
        'steel sheet 1 mm, zinc plated, folded',
        'End of the duct with the hole for the pipe.',
    )
    m.add('pipe', K.collar(Part, V, (X, end, Z), (0, 1, 0), long=110.0, probe=True), 'ASA, printed', K.PROBE)
    m.add('probe', hx(12, end + 38, Z, X - 150, X), BU, '', buy=True)
    m.screws.update({'M4x8': 4, 'M4x12 with nut': 4, 'M3x6 with nut': 14, 'set screw M4x8': 1})
    for x in scr:
        m.hole('Header', 'y', (x, yb, 806.5), 3.3, 10, 'M4 thread, 8 deep, canopy of the extraction')
    L.append(m)
    return L


FEEDS = [
    rail_bars,
    tables,
    jacks,
    boom,
    bolted,
    truck_drive,
    cart_drive,
    wiper_drive,
    tote_belts,
    tracks,
    lifts,
    tray_belts,
    scrap_belts,
    forks,
    lift_belts,
    scale,
    cell_seat,
    oven_fan,
    chip_feeder,
    shutter_hoist,
    screen_hoists,
    cups,
    strap,
    filament,
    print_head,
    press,
    indexer,
    wire_drive,
    scorer,
    label_head,
    gate,
    small_items,
    suction,
]
if __name__ == '__main__':
    sys.exit(main(FEEDS, 'feeds'))
