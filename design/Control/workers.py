"""Results of jobs that run side by side, with a look that none is missing.

A StopIteration inside a worker ends the loop over pool.imap_unordered without a word: the jobs after it are lost, and the test says that all is fine.
That happened on 31 December 2026: one of nine jobs of the motor cell ran, and nobody saw it.

    python workers.py    shows that a lost job is noticed
"""

import multiprocessing
import sys


def results(pool, work, jobs):
    """Like pool.imap_unordered, but it complains when a job ends without a result."""
    n = 0
    for r in pool.imap_unordered(work, jobs):
        n += 1
        yield r
    if n != len(jobs):
        raise RuntimeError(f'{len(jobs) - n} of {len(jobs)} jobs ended without a result')


def _job(i):
    return i if i != 3 else next(iter(()))


def main():
    with multiprocessing.get_context('spawn').Pool(2) as pool:
        try:
            print(
                'NOT NOTICED: a job ended without a result,',
                len(list(results(pool, _job, list(range(6))))),
                'of 6 came',
            )
            return 1
        except RuntimeError as e:
            print('noticed:', e)
        good = sorted(results(pool, _job, [0, 1, 2]))
    print('without a fault:', good)
    return good != [0, 1, 2]


if __name__ == '__main__':
    sys.exit(main())
