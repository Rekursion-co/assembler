"""The functions whose result differs a little from one computer to the next. The planner uses them only from here.

Adding, dividing and square roots come out the same everywhere. Sine, hypot and the outline round a shape do not, because each system has its own way to
work them out. A last digit is enough to choose another one of two equal places, and then the list of moves is another one than the list that was proved.
So these results are rounded far below anything that the cell can do, and all that follows is the same on each computer. Now and then a number still lies
at the edge between two rounded ones. So wherever places are put in order, or a distance is held against a limit, the numbers are rounded once more and
coarser, and equal ones keep their order. The sort of numpy without a name puts equal ones in another order on another processor.

The library that joins and cuts outlines does not promise at which point a closed line begins, which way a line runs and which part comes first. On
Linux 27 of 1,725 lists began to cut round a hole one point further on than on Windows. So each outline is brought into one form, see plain().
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


def plain(shape):
    """The same outline in one form: rounded, each closed line from its smallest point on and always the same way round, the parts in order."""
    # adding zero takes the sign from a -0.0
    return shapely.normalize(shapely.transform(shape, lambda c: np.round(c, DIGITS) + 0.0))


def buffer(shape, far, *more, **how):
    """All that lies this near to a shape, or a shape made smaller."""
    return plain(shapely.buffer(plain(shape), far, *more, **how))


def minus(a, b):
    return plain(shapely.difference(a, b))


def common(a, b):
    return plain(shapely.intersection(a, b))


def union(shapes):
    return plain(shapely.union_all(shapes))


def joined(lines):
    """Lines that meet end to end become one line."""
    return plain(shapely.line_merge(union(lines)))
