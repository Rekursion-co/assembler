"""The passive fixture trial-bobbin T1. Run with FreeCAD Python, never via checker."""
import FreeCAD as App
import Part
from pathlib import Path
from itertools import combinations
import json
import sys

V = App.Vector
root = Path(__file__).resolve().parent
od = json.loads((root / 'dimensions.json').read_text())['washer_od_mm']
c = lambda d, h, x=0, y=0, z=0: Part.makeCylinder(d / 2, h, V(x, y, z))
bobbin = c(32, 2).fuse(c(20, 16, z=2)).fuse(c(32, 2, z=18))
bobbin = bobbin.cut(c(8.5, 22, z=-1)).cut(c(2, 22, 12, 0, -1))
washer = c(od, 3).cut(c(8.5, 5, z=-1))
foot = Part.makeBox(64, 36, 6)
for x in (8, 56):
    for y in (6, 30):
        foot = foot.cut(c(5.5, 8, x, y, -1))
stand = foot.fuse(Part.makeBox(64, 10, 50, V(0, 13, 6)))
stand = stand.cut(Part.makeCylinder(6.1, 12, V(32, 12, 40), V(0, 1, 0)))
parts = dict(TrialBobbin=bobbin, EndWasher=washer, ArborStand=stand)

def require(test, name):
    if not test:
        raise ValueError(name)

def verify():
    # Position the actual STEP solids in a common, right-handed frame.
    placed = {}
    loaded = {}
    for key, original in parts.items():
        solid = Part.read(str(root / (key + '.step')))
        require(solid.isValid() and len(solid.Solids) == 1, key)
        require(solid.cut(original).Volume + original.cut(solid).Volume < 0.001, key+' shape mismatch')
        loaded[key] = solid

    def axial(key, shape, y):
        solid = shape.copy()
        solid.rotate(V(), V(1, 0, 0), -90)
        solid.translate(V(32, y, 40))
        placed[key] = solid

    # Illustrative purchased envelopes. Bush flanges face OUT.
    axial('shaft', c(8, 150), -75)
    axial('bobbin', loaded['TrialBobbin'], -10)
    for sign in (-1, 1):
        s = str(sign)
        shoe = loaded['ArborStand'].copy()
        shoe.translate(V(0, sign*40 - 18, 0))
        placed['stand'+s] = shoe
        bush = c(12, 10).fuse(c(16, 2, z=10 if sign>0 else -2)).cut(c(8.1, 16, z=-3))
        axial('bush'+s, bush, 40*sign-5)
        axial('washer'+s, loaded['EndWasher'], 10 if sign>0 else -13)
        axial('collar'+s, c(16, 8).cut(c(8, 10, z=-1)), 13 if sign>0 else -21)
        require(placed['washer'+s].distToShape(placed['bobbin'])[0] < 1e-6, 'washer seat')
    for (a, x), (b, y) in combinations(placed.items(), 2):
        require(x.common(y).Volume < 0.001, a+' clashes with '+b)
    require(0 < 11-od/2 and od > 8.5, 'lead path or washer wall')
    print('Nominal CAD only | %d solids | 45 pairs clear | lead margin %.1f mm' %
          (len(placed), 11-od/2))

if __name__ == '__main__':
    if '--export' in sys.argv:
        out = Path('rebuilt')
        out.mkdir(exist_ok=True)
        for key, shape in parts.items():
            shape.removeSplitter().exportStep(str(out / (key + '.step')))
    elif '--variants' in sys.argv:
        for d in (16, 20):
            c(d, 3).cut(c(8.5, 5, z=-1)).exportStep(str(root.parent / ('washer%d.step' % d)))
    else:
        verify()
