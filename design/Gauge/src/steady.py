"""The few functions whose last digit differs from one computer to the next. The planner uses them only from here.

Adding, dividing and square roots come out the same everywhere. Sine, hypot and the outline round a shape do not, because each system has its own way to
work them out. A last digit is enough to choose another one of two equal places, and then the list of moves is another one than the list that was proved.
So these results are rounded far below anything that the cell can do, and all that follows is the same on each computer. Now and then a number still lies
at the edge between two rounded ones. So wherever places are put in order, or a distance is held against a limit, the numbers are rounded once more and
coarser, and equal ones keep their order. The sort of numpy without a name puts equal ones in another order on another processor.
"""

import math

import numpy as np
import shapely

DIGITS = 7  # after the point, in mm. The numbers of a drawing have three
CHOICE = 5  # where one of several is chosen, or something is held against a limit


def rounded(v):
    return round(float(v), DIGITS) if np.ndim(v) == 0 else np.round(v, DIGITS)


def level(v):
    """A number by which one of several places is chosen."""
    return round(float(v), CHOICE) if np.ndim(v) == 0 else np.round(v, CHOICE)


def order(*keys):
    """The numbers of the places in order, the first key first. Equal ones stay as they are."""
    return np.lexsort([level(k) for k in reversed(keys)])


def distance(a, b):
    return level(shapely.distance(a, b))


def hypot(*v):
    return rounded(math.hypot(*v) if all(np.ndim(q) == 0 for q in v) else np.hypot(*v))


def cos(v):
    return rounded(np.cos(v))


def sin(v):
    return rounded(np.sin(v))


def degrees(y, x):
    """The angle of a direction."""
    return rounded(np.degrees(np.arctan2(y, x)))


def mean(v):
    return rounded(np.mean(v))


def buffer(shape, far, *more, **how):
    """All that lies this near to a shape, or a shape made smaller."""
    out = shape.buffer(far, *more, **how)
    return out if out.is_empty else shapely.transform(out, lambda c: np.round(c, DIGITS))
