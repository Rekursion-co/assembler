"""Writes core/tests/orders.txt: every different list of orders that the control program sends to a drive for step
motors before it may run.

The lists come out of the real function ethercat.setup() with the real drive list, so the test of the firmware cannot
drift away from it. python orders.py --check compares and writes nothing."""

import sys
from pathlib import Path

D4 = Path(__file__).resolve().parent
sys.path.insert(0, str(D4.parents[1] / 'design/Control'))
import ethercat as E  # noqa: E402

facts = E.listed()
lists = {}
for names in E.layout(list(facts)):
    if len(names) == 1:
        continue  # a servo
    lines = []
    E.setup(
        lambda i, s, v, n: lines.append(f'must {i:04x} {s} {v} {n}'),
        lambda i, s, v, n: lines.append(f'may {i:04x} {s} {v} {n}'),
        names,
        facts,
    )
    lists.setdefault('\n'.join(lines), []).append(names[0])
out = ''.join(f'# {len(who)} drives, the first has {who[0]}\n{text}\n' for text, who in lists.items())
place = D4 / 'core/tests/orders.txt'
if '--check' in sys.argv:
    if place.read_text(encoding='utf-8') != out:
        sys.exit('The control program sends other orders than core/tests/orders.txt has. Run python orders.py')
else:
    place.write_text(out, encoding='utf-8', newline='\n')
print(len(lists), 'different lists for', sum(map(len, lists.values())), 'drives')
