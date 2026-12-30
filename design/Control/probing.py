"""Where a blank really lies. The probe touches it from above, at both ends along the pallet and once across, and then the milling programs go along with it.

A person leans a blank against its bar and pushes it to its mark. That is good to about a millimetre along the pallet, and too coarse for holes that have to meet those of another part.
The bar gives the place across, but a chip behind the blank does not. And the height says whether this is the right blank: one that still carries metal below the part, or metal that has
to come off, is up to 8 mm higher than the part, and a cutter that does not know it goes down into the metal at full speed.

Where each face can be touched stands in design/Mill/data/touch.csv, see design/Mill/src/faces.py. The planner asks here which touches a blank needs, and the control program makes its moves from the same answer.
In the long mill the blanks lie along the bed, so there both ends stand in front and behind, and the stops with their jaws stand to the left and to the right (finding F155).
"""

NAMES = dict(top='it from above', left='its left end', right='its right end', behind='it from behind', front='it from the front')  # fmt: skip
ENDS = dict(
    u=('left', 'right'), v=('front', 'behind')
)  # both ends of a blank, for each way in which blanks may lie: u along x, v along y. The first one meets the blank going up the axis
ASIDE = dict(
    u=('behind', 'front'), v=('left', 'right')
)  # one of these is enough: against the stop if the ball comes to it
OUT = dict(x0=(-1, 0), x1=(1, 0), y0=(0, -1), y1=(0, 1))  # away from the blank, in the frame of its program
START = 3.0  # mm before the place where the face should be: here the slow part begins
BEYOND = 1.5  # mm behind that place. If nothing came until there the blank is not there, or the probe is silent. The stylus gives way by more
FINE = 0.02  # mm to which a face is found
SIDE = 0.2  # mm between the ball and a bar beside it, as for every cutter
ABOVE = 0.9  # mm between the ball and the board. The probe may be 0.3 mm longer than its table says, and the board is not quite flat


def spots(row, size, to, ball, bar, along='u', may=None):
    """The touches of one blank in their order: {name: (u, v, away along u, away along v, height of the lower end of the ball over the underside of the blank)}. For the top the height is that of the face.

    row: {x0, x1, y0, y1, top} as in touch.csv. size: of the blank along x, y and z of its program. to: gives for a point of the program its place on the pallet.
    ball: radius. bar: the lower end of the ball has to stay over this height where bars stand. A blank that is too low for that leans on its bar and nobody touches it across.
    along: u on the pallets, v on the bed of the long mill. may: asks for (name, touch) whether the probe comes there.
    """
    x, y, z = size
    out = {}
    if row.get('top'):
        a, b, *step = (float(v) for v in row['top'].split(':'))
        out['top'] = (*to(a, b), 0, 0, z - sum(step))
    found = {}
    for f, n in OUT.items():
        if not row.get(f):
            continue
        s, t, d = (float(v) for v in row[f].split(':'))
        p = dict(x0=(d, s), x1=(x - d, s), y0=(s, d), y1=(s, y - d))[f]
        a, b = to(*p), to(p[0] + n[0], p[1] + n[1])
        away = round(b[0] - a[0]), round(b[1] - a[1])
        name = {(-1, 0): 'left', (1, 0): 'right', (0, 1): 'behind', (0, -1): 'front'}[away]
        low = z - t - ball
        if low >= (ABOVE if name in ENDS[along] else bar) - 0.01:
            found[name] = (*a, *away, low)
    return out | picked({n: s for n, s in found.items() if not may or may(n, s)}, along)


def picked(found, along='u'):
    """Both ends, and one touch across them."""
    out, (best, other) = {}, ASIDE[along]
    for name in (*ENDS[along], best if best in found else other):
        if name in found:
            out[name] = found[name]
    return out


def ends(name, q, ball):
    """Where the middle of the ball stands before the slow part, where it should touch, and at the last place of its search: (u, v, height of its lower end) each."""
    u, v, du, dv, h = q
    if name == 'top':
        return [(u, v, h + k) for k in (START, 0.0, -BEYOND)]
    return [(u + du * (ball + k), v + dv * (ball + k), h) for k in (START, 0.0, -BEYOND)]


def enough(S, along='u'):
    """'' or why these touches do not say where the blank lies."""
    if 'top' not in S:
        return 'no flat spot on top'
    if not any(n in S for n in ENDS[along]):
        return 'no flat face at its ends'
    return ''


def lies(got, limits):
    """((mm to the right, mm to the back, mm up), '') from the touches of one blank, or (None, words). got: {name: mm by which the face came later than drawn}.
    limits: {shift, across, size, high}, and along if the blanks do not lie as on a pallet."""
    way = limits.get('along', 'u')
    first, last = ENDS[way]
    along = {n: got[n] * (1 if n == first else -1) for n in (first, last) if n in got}
    if len(along) == 2 and abs(longer := along[last] - along[first]) > limits['size']:
        return None, f"is {abs(longer):.1f} mm {'longer' if longer > 0 else 'shorter'} than the list says. Is it the right one, and does the right side look up?"  # fmt: skip
    u = sum(along.values()) / len(along)
    v = next((got[n] * (1 if n in ('front', 'left') else -1) for n in ASIDE[way] if n in got), 0.0)
    up = -got['top']
    if abs(up) > limits['high']:
        return None, f"stands {abs(up):.1f} mm {'higher' if up > 0 else 'lower'} than the list says. Is it the right one, does it lie flat, are there chips below it?"  # fmt: skip
    if abs(u) > limits['shift']:
        return None, f"lies {abs(u):.1f} mm too far {dict(u=('left', 'right'), v=('to the front', 'to the back'))[way][u > 0]}. Its neighbours were planned without that: push it to its mark"  # fmt: skip
    if abs(v) > limits['across']:
        return None, f"stands {abs(v):.1f} mm away from its {dict(u='bar', v='stop')[way]}. Look for chips between them"
    return (*(round(q, 3) for q in ((u, v) if way == 'u' else (v, u))), round(up, 3)), ''
