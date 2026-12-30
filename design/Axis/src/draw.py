"""Draws the axis cell at two moments of its programs: docs/media/axis-cell.jpg and axis-drive.jpg.

python design/Axis/src/draw.py [cell] [drive]"""

import importlib.util
import sys

from cell import HOME, XL, XT

spec = importlib.util.spec_from_file_location('scenes', HOME.parent / 'Lathe/src/draw.py')
scenes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scenes)  # it reads the tables of the folder in which this script lies
WORK, STONE, PLASTIC = scenes.WORK, scenes.STONE, (0.93, 0.93, 0.90)
scenes.COLOUR = {'tray': (0.70, 0.76, 0.84), 'straight edge': STONE, 'nest': PLASTIC, 'nest of the bracket': PLASTIC, 'stand of the lock nut': PLASTIC, 'spring clips': PLASTIC, 'rest of the screw': PLASTIC}  # fmt: skip
scenes.COLOUR |= {n: WORK for n in ('rail', 'bar', 'block', 'bracket', 'motor', 'motor plate', 'fixed block', 'screw', 'nut holder', 'pulleys with belt', 'cover', 'other axis in the tray')}  # fmt: skip
# the housing, and what would float in the air without it
ALWAYS = (
    'housing',
    'hatch',
    'shutter',
    'floor spacer',
    'floor nut',
    'wall nut',
    'rivets',
    'hinge',
    'cable bar',
    'cable foam',
)


def cell():
    scenes.HIDE = ALWAYS
    scenes.scene('axis-cell.jpg', 'rail 472 mm', 'pushes it onto the rail', [
        ((XT, 600, 2470), 'rail on its bar'), ((1010, 352, 2790), 'gripper, two drivers and a probe'), ((926, 760, 2750), 'portal'), ((1395, 400, 2419), 'second place'), ((XL, -60, 2560), 'way of the hook'),
        ((1218, 762, 2571), 'hook that fetches a tray'), ((1591, 185, 2150), 'stands over the bearers of the tunnel'), ((XL - 130, -80, 2425), 'porch to the lift'),
    ], (133, 42))  # fmt: skip


def drive():
    scenes.HIDE = (
        *ALWAYS,
        'control',
        'leg',
        'foot',
        'puller',
        'porch',
        'pull ',
        'hook',
        'bed ',
        'end beam',
        'sill',
        'table rail',
        'rail seat',
        'x ',
    )
    scenes.scene('axis-drive.jpg', 'screw drive 368 mm', 'against block and motor', [
        ((XT + 116, 285, 2532), 'jaws push the motor plate on'), ((XT + 22, 560, 2470), 'ball screw'), ((XT, 118, 2478), 'pulleys with their belt'), ((960, 262, 2466), 'screws in a comb'), ((1030, 360, 2676), 'upright driver'),
        ((1030, 408, 2720), 'lying driver'),
    ], (133, 36))  # fmt: skip


if __name__ == '__main__':
    for f in (cell, drive):
        if f.__name__ in (sys.argv[1:] or ('cell', 'drive')):
            f()
