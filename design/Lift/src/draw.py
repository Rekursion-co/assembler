"""Draws the lift of the axis cell without its walls: docs/media/tray-lift.jpg.

python design/Lift/src/draw.py"""

import importlib.util
import sys

from cell import HOME
from kit import table

HIDE = (
    'cable lift',
    'gear lift',
    'axis lift wall',
    'axis lift roof',
    'axis lift post',
    'axis lift rail',
    'axis lift foot rivets',
)
TRAY = (0.95, 0.72, 0.30)


def main():
    spec = importlib.util.spec_from_file_location('motor_draw', HOME.parent / 'Motors/src/draw.py')
    motor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(motor)
    full = next(r for r in table('data/pieces.csv') if r['motor'] == 'Axis lift' and r['piece'] == 'tray')
    more = []
    for b in full['bodies'].split('|'):
        kind, *v = b.split()
        more.append((dict(zip(('x0', 'y0', 'z0', 'x1', 'y1', 'z1', 'r'), v + ['0'])) | {'shape': kind}, TRAY))
    motor.draw(HOME.parents[1] / 'docs/media/tray-lift.jpg', HIDE, [
        ((1196, -250, 985), 'full tray'), ((1450, -500, 2350), 'mast'), ((1535, -437, 1600), 'screw that holds itself'), ((1535, -437, 210), 'motor with brake'),
        ((1535, -437, 740), 'nut and catch nut'), ((1360, -437, 600), 'slide'), ((1196, -780, 1000), 'door'), ((1196, -20, 2592), 'way into the axis cell'),
    ], HOME, (32, 20), more, halo=True)  # fmt: skip


if __name__ == '__main__':
    sys.exit(main())
