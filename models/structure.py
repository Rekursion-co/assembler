"""Structure: do screws hold by friction, do brackets and shelves stay stiff, does the frame shake?"""

import glob
import math
import re

from models.lib import DESIGN, data, judge, missing, num, rows

AREA = 'structure'
FRICTION = 0.15  # dry aluminium or painted steel, lower bound


def friction_joints():
    """Clamp force times friction against the design load. Below 1 the joint slips and leans on its screws."""
    slip, n, worst = 0, 0, (9e9, '')
    for f in sorted(glob.glob(str(DESIGN / 'Machines/*/joints.csv'))):
        machine = f.replace('\\', '/').split('/')[-2]
        for j in rows(f):
            if j['type'] != 'screw' or not num(j['static_N']):
                continue
            n += 1
            margin = num(j['clamp_N']) * num(j['n']) * FRICTION / num(j['static_N'])
            slip += margin < 1
            worst = min(worst, (margin, f"{machine} {j['key']}"))
    return judge(
        'structure.joint_friction',
        AREA,
        'Screwed joints that slip under their static load',
        slip,
        'joints',
        0,
        'lower',
        f'{worst[1]}, {worst[0]:.2f} x' if worst[1] else '',
        'VDI 2230: F ≤ n·clamp·µ, µ 0.15',
        f'{n} joints',
    )


def screw_safety():
    worst = (9e9, '')
    for f in sorted(glob.glob(str(DESIGN / 'Machines/*/joints.csv'))) + [str(DESIGN / 'Frame/joints.csv')]:
        for j in rows(f):
            if j['type'] == 'screw' and num(j['SF']):
                worst = min(worst, (num(j['SF']), j['key']))
    return judge(
        'structure.screw_safety',
        AREA,
        'Lowest screw safety factor in the joint tables',
        worst[0],
        'x',
        2.0,
        'higher',
        worst[1],
        'read from joints.csv, not recalculated',
    )


def brackets():
    w = max((num(r['bend_mm']), r['no']) for r in rows('Stages/adapters.csv'))
    return judge(
        'structure.bracket_bend',
        AREA,
        'Largest bend of a drive bracket',
        w[0],
        'mm',
        0.1,
        'lower',
        w[1],
        'read from Stages/adapters.csv',
    )


def shelves():
    r = min(rows('Frame/light.csv'), key=lambda r: num(r['safety'], 9e9))
    return judge(
        'structure.light_frame',
        AREA,
        'Lowest safety factor of the light frame parts',
        num(r['safety']),
        'x',
        2.0,
        'higher',
        f"part {r['no']} {r['name']}",
        'beam bending, read from Frame/light.csv',
    )


def weld_distortion():
    """Faces of the welded parts that can move further than the metal to spare on them, and parts that are drilled before the welding.
    The movement is worked out here from the study's boxes: 1 mm of length and 20 minutes of tilt over the arm from the seam (ISO 13920, class A).
    """
    question = 'Welded parts with holes before the welding, or a face that can move further than the metal left on it'
    basis = 'ISO 13920 class A for the movement, to be compared with the first real part'
    welded = {}
    for r in rows('data/welds.csv'):
        welded.setdefault((r['machine'], r['part']), []).append(r)
    if not (DESIGN / 'Parts/weld_route.csv').exists():
        return judge('structure.weld_distortion', AREA, question, len(welded), 'parts', 0, 'lower', 'no route', basis)
    source = data('data/source.json')
    route, faces = {}, {}
    for r in rows('Parts/weld_route.csv'):
        route.setdefault((r['machine'], r['part']), []).append(r)
    for r in rows('data/weldments.csv'):
        faces.setdefault((r['machine'], r['part']), []).append(r)
    bad, n = [], 0
    for k, seams in sorted(welded.items()):
        box = {p['id']: p for p in source[k[0]]['parts']}
        rest = [int(r['step']) for r in route.get(k, []) if r['station'] == 'REST']
        weld = [int(r['step']) for r in route.get(k, []) if r['station'] == 'WELD']
        made = [int(r['step']) for r in route.get(k, []) if re.search(r'\d+ holes', r['what'])]
        F = faces.get(k, [])
        if (
            not rest
            or not weld
            or max(weld) > min(rest)
            or not made
            or min(made) < min(rest)
            or sum(f['datum'] == '1' for f in F) != 1
        ):
            bad.append(' '.join(k))
        for f in F:
            if f['way'] != 'mill' or f['datum'] == '1':
                continue
            n += 1
            a, arms = 'xyz'.index(f['axis']), []
            p = box[f['piece']]
            for s in seams:
                if f['piece'] in (s['id_a'], s['id_b']):
                    q = box[s['id_b'] if f['piece'] == s['id_a'] else s['id_a']]
                    gap = [abs(p['centre'][i] - q['centre'][i]) - (p['size'][i] + q['size'][i]) / 2 for i in range(3)]
                    w = gap.index(max(gap))  # the seam lies across this direction
                    if math.prod(p['size'][i] for i in range(3) if i != w) > math.prod(
                        q['size'][i] for i in range(3) if i != w
                    ):
                        arms.append(0.0)  # this one is the base of the other
                    else:
                        arms.append(p['size'][w] if w != a else max(p['size'][i] for i in range(3) if i != a) / 2)
            need = 1.0 + math.tan(math.radians(20 / 60)) * min(arms) if min(arms) else 0.5
            if num(f['to_spare_mm']) < need - 0.05:
                bad.append(f"{k[0]} {k[1]} {f['axis']} at {f['at']}: {need:.1f} mm")
    return judge(
        'structure.weld_distortion',
        AREA,
        question,
        len(bad),
        'places',
        0,
        'lower',
        ', '.join(bad[:3]),
        basis,
        f'{len(welded)} parts, {n} faces beside the datum',
    )


def frame_modes():
    """The frame sways at a few hertz. A machine carries tool and workpiece on one base plate, so the sway only matters through the sag of the machine itself:
    movement between tool and workpiece = sag under gravity x shaking of the base / g. The tool side and the work side may both sag.
    """
    modes = [num(r['Hz']) for r in rows('data/frame_modes.csv') if r['no'] == '1']
    heavy = {}
    for r in rows('data/axes.csv'):
        if r['axis'].split('/')[1][0] in 'XY':
            heavy[r['machine']] = max(heavy.get(r['machine'], 0), num(r['moved_kg']))
    sag = 2 * max(num(r['bend_mm']) for r in rows('Stages/adapters.csv'))
    seen = set()
    worst = (0.0, '')
    for r in rows('data/frame_sway.csv'):
        seen.add(r['machine'].split('-')[0] if r['machine'].startswith('N02') else r['machine'])
        by = r['shaken_by']
        push = 0.5 * heavy.get(by, heavy.get(by.split('-')[0], 0))  # N at the 0.5 m/s2 of every axis
        shake = num(r['per_N']) * push  # mm/s2
        worst = max(worst, (sag * shake / 9810, f"{r['machine']}, shaken by {by}, joints {r['joints']}"))
    lost = [
        m
        for m in {r['machine'] for r in rows('data/axes.csv')}
        if m not in seen and m != 'N01' and not m.startswith('N02')
    ]
    lost = [m for m in lost if num(next((r['kg'] for r in rows('data/machines.csv') if r['module'] == m), 0))]
    return judge(
        'structure.frame_modes',
        AREA,
        'Movement between tool and workpiece while the shared frame sways',
        None if lost or len(modes) < 3 else worst[0],
        'mm',
        0.01,
        'lower',
        worst[1] if not lost else f'not in data/frame_sway.csv: {lost[0]}',
        'beam model src/framemodes.py with soft, middle and stiff joints, damping 2 %; pushes from data/axes.csv, sag from Stages/adapters.csv',
        f'The frame itself sways at {min(modes):.1f} to {max(modes):.1f} Hz, far below 15 Hz. The machines are decoupled: a fifth of the 0.05 mm tasks is allowed. The lift stands on the floor. Joint stiffness is assumed until the bump test on the real frame',
    )


def run():
    return [
        friction_joints(),
        screw_safety(),
        brackets(),
        shelves(),
        frame_modes(),
        weld_distortion(),
    ]
