"""Inductance and loss of flat coils between metal plates, to choose the coils of I1 and F1.

Every turn is a ring. The field between two plates is a sum over the wave number k, and each plate throws back a share
R(k) of it: C. V. Dodd and W. E. Deeds, J. Appl. Phys. 39 (1968) 2829. Lengths in m.
The check of the finished tables is separate: verify/src/physics/coil.rs.
"""

import math

import numpy as np

MU0 = 4e-7 * math.pi
METAL = {  # conductivity S/m, relative permeability
    'copper': (58e6, 1.0),
    'CuNi2SiCr': (26e6, 1.0),  # thyssenkrupp data sheet CW111C
    'aluminium': (25e6, 1.0),
    'steel': (6e6, 150.0),  # S235: 0.16 uOhm m. The permeability for weak fast fields is an estimate, 80 to 300
    'stainless': (1.4e6, 1.02),  # 1.4301
}


def j1(x):
    """Bessel function of the first kind and first order. Abramowitz and Stegun 9.4.4 and 9.4.6."""
    x = np.asarray(x, float)
    t = (x / 3) ** 2
    near = x * (
        0.5 + t * (-0.56249985 + t * (0.21093573 + t * (-0.03954289 + t * (0.00443319 + t * (-0.00031761 + t * 1.109e-5)))))
    )
    y = np.maximum(x, 3.0)
    u = 3 / y
    f = 0.79788456 + u * (0.00000156 + u * (0.01659667 + u * (0.00017105 + u * (-0.00249511 + u * (0.00113653 - u * 0.00020033)))))
    a = y - 2.35619449 + u * (0.12499612 + u * (0.0000565 + u * (-0.00637879 + u * (0.00074348 + u * (0.00079824 - u * 0.00029166)))))
    return np.where(x < 3.0, near, f * np.cos(a) / np.sqrt(y))


def ke(m):
    """Complete elliptic integrals K and E of the parameter m, by the arithmetic-geometric mean."""
    a, b, c, s, p = 1.0, np.sqrt(1 - m), np.sqrt(m), m / 2, 1.0
    for _ in range(8):
        a, b, c = (a + b) / 2, np.sqrt(a * b), (a - b) / 2
        s = s + p * c * c
        p *= 2
    k = math.pi / 2 / a
    return k, k * (1 - s)


def rings(a, b, h):
    m = 4 * a * b / ((a + b) ** 2 + h * h)
    k, e = ke(np.minimum(m, 1 - 1e-12))
    q = np.sqrt(m)
    return MU0 * np.sqrt(a * b) * ((2 / q - q) * k - 2 / q * e)


class Coil:
    """turns: (radius, height) of each. width and thick: size of the track."""

    def __init__(s, turns, width=0.15e-3, thick=(35e-6, 17.5e-6)):
        s.r, s.z = np.array(turns).T
        s.width = width
        d = s.z.max() - s.z.min()
        out = (s.z > s.z.max() - 1e-9) | (s.z < s.z.max() - 1.8e-3)
        s.thick = np.where(out, thick[0], thick[1])
        m = rings(s.r[:, None], s.r[None], s.z[:, None] - s.z[None] + np.eye(len(s.r)))
        own = MU0 * s.r * (np.log(8 * s.r / (0.2235 * (width + s.thick))) - 2)  # Grover: strip as a thin ring
        s.air = float((m * (1 - np.eye(len(s.r)))).sum() + own.sum())
        s.dc = float((1.72e-8 * 2 * math.pi * s.r / (width * s.thick)).sum())

    def load(s, f, up=None, down=None, n=4000, top=60e3):
        """Change of the inductance and the resistance by plates: up and down are (height, metal)."""
        k = (np.arange(n) + 0.5) * top / n
        dk = top / n
        j = s.r[:, None] * j1(k * s.r[:, None])
        w = 2 * math.pi * f

        def back(metal):
            if metal is None:
                return np.zeros(n, complex)
            g, mu = METAL[metal] if isinstance(metal, str) else metal
            q = np.sqrt(k * k + 1j * w * MU0 * mu * g)
            return (mu * k - q) / (mu * k + q)

        zu, ru = (up[0], back(up[1])) if up else (1.0, back(None))
        zd, rd = (down[0], back(down[1])) if down else (-1.0, back(None))
        su = (j * np.exp(-k * (zu - s.z[:, None]))).sum(0)
        sd = (j * np.exp(-k * (s.z[:, None] - zd))).sum(0)
        gap = np.exp(-k * (zu - zd))
        t = (ru * su**2 + rd * sd**2 + 2 * ru * rd * gap * su * sd) / (1 - ru * rd * gap**2)
        z = math.pi * MU0 * (t * dk).sum()  # inductance. A lossy plate gives it a negative imaginary part
        return z.real, -z.imag * w

    def at(s, f, up=None, down=None):
        """Inductance and resistance. The tracks get twice their resistance for steady current: skin and neighbours."""
        dl, dr = s.load(f, up, down)
        return s.air + dl, 2.0 * s.dc + dr


def spiral(inner, turns, layers, pitch=0.3e-3):
    return [(inner + pitch * i, z) for z in layers for i in range(turns)]
