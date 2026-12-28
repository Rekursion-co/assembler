"""The cable of the drives as a model: which drives a frame reaches when plugs are out or drives have no supply, and how long the exchange takes.
How a frame runs through a drive is the public rule of the bus: it comes in at IN, is worked on, and leaves at OUT. An end without a partner sends it back. From OUT it goes to IN without being worked on,
but when IN has no partner it turns round there, is worked on and leaves at OUT again. So with a second cable to the computer both halves of a broken line still work.
What is done with the frames is that of the library SOEM in pysoem 1.1.12: ecx_outframe_red, ecx_waitinframe_red and ecx_receive_processdata_group in oshw/linux/nicdrv.c and soem/ethercatmain.c, written again here in Python.
"""

HOP = 1e-6  # s through one drive, assumed
BYTE = 80e-9  # s for one byte at 100 Mbit/s
FRAME = 1486  # bytes of process data in one frame at most
RETRY = 0.002  # s that the library waits for the second try


class Wire:
    """n drives. Cable k comes before drive k, cable n leads back to the computer."""

    def __init__(s, n, back=False):
        s.n, s.back = n, back
        s.cut = set()  # cables that are open
        s.dead = set()  # drives without supply
        s.turned = set()  # drives with IN and OUT interchanged
        s.crossed = False  # both cables interchanged at the computer
        s.lost = [[0, 0] for _ in range(n)]  # the counter of each drive: how often its IN and its OUT lost the partner
        s.was = None
        s.done = {}
        s.look()

    def link(s, k):
        """Do both ends of cable k see each other?"""
        ends = {k - 1, k} & set(range(s.n))
        return k not in s.cut and not ends & s.dead and (k < s.n or s.back)

    def ports(s, i):
        """(IN, OUT) of drive i has a partner."""
        a, b = s.link(i), s.link(i + 1)
        return (b, a) if i in s.turned else (a, b)

    def look(s):
        """Called after each change: the drives count when a partner goes away."""
        now = [s.ports(i) for i in range(s.n)]
        for i in range(s.n):
            for p in (0, 1):
                if i in s.dead:
                    s.lost[i][p] = 0  # the counter starts anew with its supply
                elif s.was and s.was[i][p] and not now[i][p]:
                    s.lost[i][p] = min(s.lost[i][p] + 1, 255)
        s.was = now

    def plugs(s):
        """(first port, second port) of the computer sees something at the other end."""
        a, b = s.link(0), s.link(s.n)
        return (b, a) if s.crossed else (a, b)

    def walk(s, first):
        """One frame, sent from the first or the second port. Gives (drives that work on it in their order, port where it comes back, drives that it passes)."""
        left = first != s.crossed  # does it go into cable 0?
        if not s.link(0 if left else s.n):
            return [], None, 0
        done, hops = [], 0
        i, right = (0, True) if left else (s.n - 1, False)  # right: it moves towards higher places
        while 0 <= i < s.n:
            hops += 1
            port = int(right == (i in s.turned))  # 0: it comes in at IN
            on = s.ports(i)
            if port == 0:
                done.append(i)
                out = 1 if on[1] else 0
            elif on[0]:
                out = 0
            else:
                done.append(i)
                out = 1
            right = (out == 1) != (i in s.turned)
            i += 1 if right else -1
        return done, (i < 0) != s.crossed, hops

    def exchange(s, sizes, wait):
        """The same faults give the same answer, so it is worked out once."""
        k = (frozenset(s.cut), frozenset(s.dead), frozenset(s.turned), s.crossed, s.back, tuple(sizes), wait)
        if k not in s.done:
            s.done[k] = s._exchange(sizes, wait)
        return s.done[k]

    def _exchange(s, sizes, wait):
        """Sends frames of these sizes at once and collects them. wait: s that the library waits for each. Gives (drives that worked on them in their order, s)."""
        go, home, hops = s.walk(True)
        if not s.back:
            if home is not True:
                return [], wait * len(sizes)
            return go, sum(sizes) * BYTE + hops * HOP
        turn, end, more = s.walk(False)
        own, other = home is True, end is True  # at the first port: its own frame came back, or that of the second port
        sent, theirs = home is False, end is False  # the same at the second port
        t, done = 0.0, []
        for j, z in enumerate(sizes):
            arrive = sum(sizes[: j + 1]) * BYTE + hops * HOP
            if (own or other) and (sent or theirs):
                t = max(t, arrive)
            else:
                t += wait
            if other and sent:
                done = go  # the usual case: both have gone round
            elif theirs:  # the second port got its own frame: what the first one has brought goes in there once more
                done = (go if own else []) + turn
                t += z * BYTE + more * HOP
            elif own:
                done = go
            else:
                done = []
        return done, t


def frames(n, size=72):
    """Sizes of the frames for n drives with so many bytes each."""
    z = n * size
    return [min(FRAME, z - a) + 58 for a in range(0, z, FRAME)]
