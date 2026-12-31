"""Writes a table only if something in it has changed.

The checks run side by side. A program that empties a table and fills it again with the same rows can meet another one that reads it at that moment.
So on 1 January 2027 papers.py counted no step drives at all: buying.py was writing Parts/to_order.csv.
"""

import contextlib, io, pathlib


@contextlib.contextmanager
def changed(path):
    """Like open(path, 'w', newline='', encoding='utf-8'), but a file that would stay the same is left alone. The two kinds of line ends count as the same."""
    f = io.StringIO(newline='')
    yield f
    new, p = f.getvalue().encode('utf-8'), pathlib.Path(path)
    if not p.exists() or p.read_bytes().replace(b'\r\n', b'\n') != new.replace(b'\r\n', b'\n'):
        p.write_bytes(new)
