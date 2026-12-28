"""Draws the gauge cell at two moments of its programs: docs/media/gauge-cell.jpg and gauge-turn.jpg.

python design/Gauge/src/draw.py [cell] [turn]"""

import importlib.util
import sys

from cell import HOME, XB, XE, XP, XT, YB, YP

spec = importlib.util.spec_from_file_location('scenes', HOME.parent / 'Lathe/src/draw.py')
scenes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scenes)  # it reads the tables of the folder in which this script lies
scenes.HIDE = ('housing', 'hatch', 'hinge', 'hose', 'side wall')
scenes.COLOUR = {'part': scenes.WORK, 'master plate': scenes.STONE}


def cell():
    scenes.scene('gauge-cell.jpg', 'longest part', 'along the edge', [
        ((4863, 2200, 1445), 'parts come in'), ((5108, 2200, 1445), 'only good parts go out'), ((XP, YP, 1470), 'probe'), ((XB, YB, 1480), 'brush'),
        ((XT, 2190, 1530), 'clamp that turns a part over'), ((5530, 2400, 1816), 'arm'), ((4690, 2230, 1500), 'filter'), ((5700, 2345, 1542), 'part over the cutter'),
        ((5250, 2845, 1520), 'bed'),
    ], (157, 36))  # fmt: skip


def turn():
    scenes.scene('gauge-turn.jpg', 'largest part', 'turns it over', [
        ((XE, YP, 1502), 'cutter in its ring'), ((XP, YP, 1495), 'probe'), ((5445, 2525, 1442), 'stand of the master rings'), ((XB, YB, 1483), 'brush'), ((XT + 40, 2300, 1535), 'part between two pads'),
        ((XT, 2300, 1816), 'arm lets go and waits'),
    ], (150, 42))  # fmt: skip


if __name__ == '__main__':
    for f in (cell, turn):
        if f.__name__ in (sys.argv[1:] or ('cell', 'turn')):
            f()
