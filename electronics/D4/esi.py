"""Writes the two descriptions of the board D4 for the network:

D4.xml              the slave information file (ESI) for the tools of a control program
core/src/memory.bin the first 768 bytes of the memory chip beside the network chip (SII). The processor of the board
writes them at the first start

No vendor ID has been given to this project. Both files carry the number 0, which nobody may use for a device that is
sold or handed on.
The structure follows public descriptions of ETG.1000.6, ETG.1020 and ETG.2000. Those papers are only for members of the
EtherCAT Technology Group,
so neither file has been compared with them, and neither has been read by a master.
"""

import struct
import xml.etree.ElementTree as X
from pathlib import Path

HERE = Path(__file__).parent
VENDOR, PRODUCT, REVISION = 0, 0x4434_0001, 1
COMPANY, NAME, GROUP = 'NO VENDOR ID YET - NOT FOR SALE', 'Assembler step drive D4', 'Step drives'
CYCLE = 4_000_000  # ns
MAIL = 128
SIZE = 2048  # bytes of the memory chip
ROOM = 768  # what we use of it

ACT = [('Control word', 0x6040, 'UINT', 16), ('Target position', 0x607A, 'DINT', 32)]
BACK = [
    ('Status word', 0x6041, 'UINT', 16),
    ('Actual position', 0x6064, 'DINT', 32),
    ('Error code', 0x603F, 'UINT', 16),
    ('Digital inputs', 0x60FD, 'UDINT', 32),
]
KIND = {'UINT': 6, 'DINT': 4, 'UDINT': 7}  # numbers of the basic types of CoE


def group(entries, motors):
    return [(f'{n} {m + 1}', i + 0x800 * m, k, b) for m in motors for n, i, k, b in entries]


PDO = {  # index: (sync manager, name, entries)
    0x1600: (2, 'Orders to motors 1 to 4', group(ACT, range(4))),
    0x1A00: (3, 'State of motors 1 and 2', group(BACK, (0, 1))),
    0x1A01: (3, 'State of motors 3 and 4', group(BACK, (2, 3))),
}


def size(sm):
    return sum(b for s, _, e in PDO.values() if s == sm for *_, b in e) // 8


# start, length, control, name, kind
MANAGERS = [
    (0x1000, MAIL, 0x26, 'MBoxOut', 1),
    (0x1080, MAIL, 0x22, 'MBoxIn', 2),
    (0x1100, size(2), 0x64, 'Outputs', 3),
    (0x1400, size(3), 0x20, 'Inputs', 4),
]
# what the network chip loads at its start, after table 12-3 of its data sheet DS00001909A:
# 0140h SPI. 0141h better detection of a dead line on all ports. 0151h SYNC0 is an output, push-pull, high when active,
# and no event. Pulse of 100 us
CONFIG = struct.pack('<HHHHHHH', 0x0280, 0x0600, 10_000, 0x00FF, 0, 0, 0)
ACTIVATE = 0x0300  # register 0980h: common clock on, SYNC0 on


def crc(data):
    c = 0xFF
    for b in data:
        c ^= b
        for _ in range(8):
            c = (c << 1 ^ 0x07 if c & 0x80 else c << 1) & 0xFF
    return c


def memory():
    strings = []

    def text(s):
        if s not in strings:
            strings.append(s)
        return strings.index(s) + 1

    def part(kind, data):
        data += b'\0' * (len(data) % 2)
        return struct.pack('<HH', kind, len(data) // 2) + data

    order, family, name = text('D4'), text(GROUP), text(NAME)
    # CoE: lists of objects in the mailbox, process data may be chosen and changed. Two ports with twisted pairs
    general = struct.pack('<12BhHH', family, 0, order, name, 0, 0b1101, 0, 0, 0, 4, 0, 0, 0, 0, 0x0011)
    parts = [part(30, general.ljust(32, b'\0')), part(40, bytes([1, 2, 3, 0]))]
    parts.append(part(41, b''.join(struct.pack('<HHBBBB', a, n, c, 0, 1, k) for a, n, c, _, k in MANAGERS)))
    for index, (sm, what, entries) in PDO.items():
        body = struct.pack('<HBBBBH', index, len(entries), sm, 0, text(what), 0)
        for n, i, kind, bits in entries:
            body += struct.pack('<HBBBBH', i, 0, 0, KIND[kind], bits, 0)  # without its name: the chip has little room
        parts.append(part(50 if sm == 3 else 51, body))
    parts.append(part(60, struct.pack('<IiihHhBB4x', CYCLE, 0, 0, 0, ACTIVATE, 1, text('Common clock'), 0)))
    names = bytes([len(strings)]) + b''.join(bytes([len(s)]) + s.encode() for s in strings)
    head = CONFIG + struct.pack('<H', crc(CONFIG)) + struct.pack('<IIII', VENDOR, PRODUCT, REVISION, 0)
    head += struct.pack('<4H', 0, 0, 0, 0)  # hardware delays: not measured
    head += struct.pack('<4H', 0, 0, 0, 0)  # no mailbox for a new program over the network
    head += struct.pack('<5H', MANAGERS[0][0], MAIL, MANAGERS[1][0], MAIL, 0x0004)  # 4: CoE
    head = head.ljust(0x3E * 2, b'\0') + struct.pack('<HH', SIZE * 8 // 1024 - 1, 1)
    out = head + part(10, names) + b''.join(parts) + b'\xff\xff'
    assert len(out) <= ROOM, len(out)
    return out.ljust(ROOM, b'\xff')


def description(sii):
    def add(up, tag, text=None, **more):
        e = X.SubElement(up, tag, {k: str(v) for k, v in more.items()})
        e.text = None if text is None else str(text)
        return e

    root = X.Element(
        'EtherCATInfo',
        {
            'xmlns:xsi': 'http://www.w3.org/2001/XMLSchema-instance',
            'xsi:noNamespaceSchemaLocation': 'EtherCATInfo.xsd',
            'Version': '1.6',
        },
    )
    vendor = add(root, 'Vendor')
    add(vendor, 'Id', f'#x{VENDOR:X}')
    add(vendor, 'Name', COMPANY)
    what = add(root, 'Descriptions')
    g = add(add(what, 'Groups'), 'Group', SortOrder=0)
    add(g, 'Type', 'STEP')
    add(g, 'Name', GROUP)
    d = add(add(what, 'Devices'), 'Device', Physics='YY')
    add(d, 'Type', 'D4', ProductCode=f'#x{PRODUCT:08X}', RevisionNo=f'#x{REVISION:08X}')
    add(d, 'Name', NAME, LcId=1033)
    add(d, 'GroupType', 'STEP')
    p = add(d, 'Profile')
    add(p, 'ProfileNo', 402)
    add(p, 'AddInfo', 4)
    for f in ('Outputs', 'Inputs', 'MBoxState'):
        add(d, 'Fmmu', f)
    for a, n, c, name, _ in MANAGERS:
        add(d, 'Sm', name, DefaultSize=n, StartAddress=f'#x{a:04X}', ControlByte=f'#x{c:02X}', Enable=1)
    for tag, sm in (('RxPdo', 2), ('TxPdo', 3)):
        for index, (s, title, entries) in PDO.items():
            if s != sm:
                continue
            q = add(d, tag, Sm=sm)
            add(q, 'Index', f'#x{index:04X}')
            add(q, 'Name', title)
            for name, i, kind, bits in entries:
                e = add(q, 'Entry')
                for t, v in (
                    ('Index', f'#x{i:04X}'), ('SubIndex', 0), ('BitLen', bits), ('Name', name), ('DataType', kind)
                ):
                    add(e, t, v)
    add(add(d, 'Mailbox'), 'CoE', SdoInfo=0, PdoAssign=1, PdoConfig=1, CompleteAccess=0)
    m = add(add(d, 'Dc'), 'OpMode')
    add(m, 'Name', 'Common clock')
    add(m, 'Desc', 'Targets every 4 ms, all motors at the same moment')
    add(m, 'AssignActivate', f'#x{ACTIVATE:04X}')
    add(m, 'CycleTimeSync0', CYCLE)
    add(m, 'ShiftTimeSync0', 0)
    e = add(d, 'Eeprom')
    add(e, 'ByteSize', SIZE)
    add(e, 'ConfigData', CONFIG.hex())
    X.indent(root, ' ')
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!-- Made by esi.py. Vendor ID 0: this project has none. Never read by a master. -->\n'
        + X.tostring(root, encoding='unicode')
        + '\n'
    )


if __name__ == '__main__':
    sii = memory()
    (HERE / 'core/src/memory.bin').write_bytes(sii)
    (HERE / 'D4.xml').write_text(description(sii), encoding='utf-8', newline='\n')
    print(len(sii.rstrip(b'\xff')) + 2, f'of {ROOM} bytes')
