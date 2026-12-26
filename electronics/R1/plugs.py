"""The sockets of R1: which net is on which pin. Pin 1 to N is the row at the latch, N+1 to 2N the other row. Used by circuit.py, plan.py and setup.py."""


def output(k, i, plus=''):
    """Two bridges on one plug."""
    a, b = i, i + 1
    if (
        plus
    ):  # loads that a stop switches off: four pins of the supply, so that a solenoid sits between plus and one output
        return [f'{k}{a}A', f'{k}{a}B', f'{k}{b}A', f'{k}{b}B', plus, plus, plus, plus]
    return [f'{k}{a}A', f'{k}{a}B', 'L24C', f'{k}{b}A', f'{k}{b}B', 'GND']


def inputs(i, fuse):
    """Four sensors on one plug: plus, zero and signal side by side."""
    n = [f'DI{i + k}' for k in range(4)]
    return [fuse, 'GND', n[0], fuse, 'GND', n[1], fuse, 'GND', n[2], fuse, 'GND', n[3]]


PLUGS = {
    'J1': ['L24IN', 'S24IN', 'GND', 'GND'],
    'J2': [
        'BUSA',
        'BUSB',
        'GND',
        'BUSA',
        'BUSB',
        'TERM',
    ],  # if somebody puts it into J3 or J4, the 24 V there meet the screen and not the bus
    'J3': output('L', 1),
    'J4': output('L', 3),
    'J5': output('S', 1, 'S24F'),
    'J6': output('S', 3, 'S24G'),
    'J7': ['V12A', 'GND', 'AI1', 'AO1', 'L24D', 'V12A', 'GND', 'AI2', 'AO2', 'L24D'],
    'J8': ['V12A', 'GND', 'AI3', 'AO3', 'L24D', 'V12A', 'GND', 'AI4', 'AO4', 'L24D'],
    'J9': ['V12B', 'GND', 'AI5', 'AO5', 'L24D', 'V12B', 'GND', 'AI6', 'AO6', 'L24D'],
    # 24 V never stands beside 5 V: a loose strand would kill the processor
    'J10': ['L24D', 'GND', 'AI7', 'V5F', '', 'L24D', 'GND', 'AI8', 'V5F', ''],
    'J11': ['L24D', 'GND', 'AI9', 'V5F', '', 'L24D', 'GND', 'AI10', 'V5F', ''],
} | {f'J{12 + k}': inputs(1 + 4 * k, 'L24' + 'ABEF'[k // 2]) for k in range(8)}

USE = (
    {
        'J1': 'power',
        'J2': 'bus',
        'J3': 'other loads',
        'J4': 'other loads',
        'J5': 'loads that a stop switches off',
        'J6': 'loads that a stop switches off',
    }
    | {f'J{k}': 'analog' for k in range(7, 12)}
    | {f'J{k}': 'inputs' for k in range(12, 20)}
)

VARIANT = {  # sockets that are fitted
    'M': ['J1', 'J2', 'J3', 'J4', 'J5', 'J6', 'J7', 'J8', 'J9', 'J10', 'J11', 'J12', 'J13', 'J14'],
    'N': ['J1', 'J2', 'J5', 'J6'] + [f'J{k}' for k in range(12, 20)],
}
FAMILY = {f'L24{k}': '24L+' for k in 'ABCDEF'} | {  # net at the plug -> what the wiring lists of the machines call it
    'S24F': '24S+',
    'S24G': '24S+',
    'GND': '0V',
    'V12A': '12V',
    'V12B': '12V',
    'V5F': '5V',
}
