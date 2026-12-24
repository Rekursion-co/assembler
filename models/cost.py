"""Cost: does the price stay inside the limit, does it cover everything that is wired, and how much of it is a guess?"""

import glob
import re

from models.lib import DESIGN, judge, num, rows

AREA = 'cost'
LIMIT = 162_075  # US dollars, set by the owner as 250,000 Australian dollars. Parts of one line, without tools, workshop and work


def total():
    r = next(r for r in rows('data/cost_parts_only.csv') if r['what'] == 'Total')
    return judge(
        'cost.parts_total',
        AREA,
        'Price of all parts of one line, middle estimate with reserve',
        num(r['mid_USD']),
        'USD',
        LIMIT,
        'lower',
        '',
        'data/cost_parts_only.csv',
        'About a third of the money rests on guesses. The high estimate is far above the limit.',
    )


def cables():
    """Every sensor cable of a machine has to be in the buying list. Power cables are left out: their lines also hold the feeds of the rails."""
    wired = sum(
        'signal' in w['cable'] and num(w['cores']) > 0
        for f in glob.glob(str(DESIGN / 'Machines/*/wires*.csv'))
        for w in rows(f)
    )
    buy = [r for r in rows('Electrical/terminals_to_buy.csv') if re.search(r'signal cable \d', r['item'])]
    runs = sum(int(re.search(r'(\d+) runs', r['what'])[1]) for r in buy)
    return judge(
        'cost.cables_counted',
        AREA,
        'Signal cables that are drawn but not on the buying list',
        max(wired - runs, 0),
        'cables',
        0,
        'lower',
        f'{wired} drawn, {runs} runs bought',
        'count of wires*.csv against terminals_to_buy.csv',
    )


def unpriced():
    L = [r for r in rows('data/cost_lines.csv') if num(r['quantity']) > 0 and r['basis'] == 'NONE']
    return judge(
        'cost.unpriced',
        AREA,
        'Lines of the price list without a price',
        len(L),
        'lines',
        0,
        'lower',
        ', '.join(r['name'] for r in L[:3]),
        'data/cost_lines.csv',
    )


def run():
    return [total(), cables(), unpriced()]
