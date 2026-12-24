"""What stands in a box, seen from a group: python -B near.py machine group x0 x1 y0 y1 z0 z1 [part names to leave out]"""

import sys

sys.dont_write_bytecode = True
import numpy as np, unitspace as U

m, g = sys.argv[1:3]
q = list(map(float, sys.argv[3:9]))
lo, hi = np.array(q[::2]), np.array(q[1::2])
D = {}
for a, b, n, h in U.space(m, g, set(sys.argv[9:])):
    if np.all(a < hi) and np.all(b > lo):
        k = (n, h)
        o = D.get(k)
        D[k] = (a, b) if o is None else (np.minimum(a, o[0]), np.maximum(b, o[1]))
for (n, h), (a, b) in D.items():
    print(f'{n} [{h}]', ' '.join(f'{u:.1f}..{v:.1f}' for u, v in zip(a, b)))
