"""What each purchased item needs from the wiring. One ordered rule list; an item that matches no rule stops the run."""

import re

# class: (safe inputs, digital in, digital out, analog in, analog out, bridge in, temperature in, encoder in, Ethernet ports, 24 V amps, wires, what it is)
CLASS = dict(
    none=(0,) * 10 + (0, 'no wiring'),
    motor=(0,) * 10 + (0, 'wired as an axis, see axes.csv'),
    switch=(0, 1, 0, 0, 0, 0, 0, 0, 0, 0.02, 3, 'sensor or switch, 24 V PNP, three wires'),
    safe=(2, 0, 0, 0, 0, 0, 0, 0, 0, 0.03, 4, 'safety switch, two forced contacts'),
    analog=(0, 0, 0, 1, 0, 0, 0, 0, 0, 0.05, 4, 'transmitter, 4 to 20 mA'),
    bridge=(0, 0, 0, 0, 0, 1, 0, 0, 0, 0.02, 6, 'load cell, full bridge, six wires'),
    encoder=(0, 0, 0, 0, 0, 0, 0, 1, 0, 0.1, 8, 'magnetic read head, TTL pulses'),
    camera=(0,) * 10 + (0, 'camera: USB cable to the hub in the row, or ribbon cable to the small computer next to it'),
    camera_lamp=(0, 0, 1, 0, 0, 0, 0, 0, 0, 0.1, 2, 'camera on its USB or ribbon cable, with its own small lamp'),
    analog3=(0, 0, 0, 3, 0, 0, 0, 0, 0, 0.05, 9, 'three load buttons, 0.5 to 4.5 V each'),
    analog4=(0, 0, 0, 4, 0, 0, 0, 0, 0, 0.05, 12, 'four load buttons, 0.5 to 4.5 V each'),
    analog2=(0, 0, 0, 2, 0, 0, 0, 0, 0, 0.05, 6, 'two pressure sensors, 1 to 5 V each'),
    serial=(0, 0, 0, 0, 0, 0, 0, 0, 0, 0.05, 4, 'probe on an RS485 port'),
    computer=(0, 0, 0, 0, 0, 0, 0, 0, 1, 0.8, 4, 'small computer, 24 V and Ethernet'),
    code4=(0, 4, 0, 0, 0, 0, 0, 0, 0, 0.02, 5, 'four small switches, common 24 V'),
    ohm=(
        0,
        0,
        1,
        0,
        0,
        1,
        0,
        0,
        0,
        1.0,
        6,
        'four-wire resistance test: 1 A through a 12 ohm reference, read as a ratio on a bridge input',
    ),
    relays32=(0, 0, 0, 2, 0, 0, 0, 0, 0, 0.1, 36, 'each wire goes to a pair of relay contacts on the rail'),
    relays14=(0, 0, 0, 2, 0, 0, 0, 0, 0, 0.1, 18, 'each wire goes to a pair of relay contacts on the rail'),
    reader=(0, 1, 1, 0, 0, 0, 0, 0, 1, 0.2, 6, 'code or tag reader, Ethernet plus trigger'),
    light=(0, 0, 1, 0, 0, 0, 0, 0, 0, 0.4, 2, 'strobe or lamp'),
    valve=(0, 1, 1, 0, 0, 0, 0, 0, 0, 0.25, 5, 'valve with position switch'),
    magnet=(0, 1, 2, 0, 0, 0, 0, 0, 0, 0.5, 5, 'electropermanent magnet, pulsed on and off, holds without power'),
    heater=(
        2,
        0,
        1,
        0,
        0,
        0,
        2,
        0,
        0,
        0.0,
        8,
        'heater through two contactors in series, two sensors for the controller. A third sensor belongs to the limit relay',
    ),
    fan=(0, 1, 1, 0, 0, 0, 0, 0, 0, 0.8, 4, 'fan or blower with speed signal'),
    instrument=(0, 1, 1, 0, 0, 0, 0, 0, 1, 0.5, 6, 'instrument or recorder, Ethernet'),
    board=(
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        1,
        0.5,
        4,
        'circuit board under test or fixture board, supplied and read over Ethernet',
    ),
    unit=(0, 2, 2, 0, 0, 0, 0, 0, 0, 1.0, 8, 'purchased drive with its own controller, start and ready signals'),
    brake=(0, 1, 1, 0, 0, 0, 0, 0, 0, 1.3, 4, 'spring-applied brake on the safe 24 V group, with release switch'),
    pump=(0, 1, 1, 0, 0, 0, 0, 0, 0, 1.2, 4, 'vacuum pump'),
)
# Exact table, one line per class; '#' stands for any number. Checked by hand against the part list.
TABLE = {
    'none': '''# Y track|X track|# load cell spring sleeve|# plunger|#lower arm|(#, #)force jaw|Backplane|Backup jack|Bin floor#|Brake truck|Cleat#|Cascade # #|Controller#|Coupler|Dock seal|Driven intermediate slide|Driven shoe|Enclosed print bar|Filtered cooling inlet|Forcer|Gate guideL|Gate guideR|Guide|Guide #|Guide base|Guide cap|Guide left|Guide right|Guided quill|Guided truck|Inspection objectiveL|Inspection objectiveR|Insulated hearth|Insulated wallL|Insulated wallR|LShoe|RShoe|LForcePad|RForcePad|Lead keeper|Lens|Lift guide#|Loopback|Macro lens|Magnet carriage|Objective|Origin guide#|Origin slide#|Parting insert|Passive reference bank|Photogate collar|PlugStem|Profile scraper|Ram|Rear baffle|Relieved|Roof#|Runner#|Runner#_#|Scope arm|Servo belt stage|Shutter|Shutter tape drum|Side slide#|Sill inner|Sill outer|Transfer rail|Truck #|Vacuum reserve|Vacuum shuttle|Web#|X slider#|Y mover#|Y truck|Z mover|Z truck|Z# guided ram|belt column#|brake servo|braked bearing cassette|braked press|extension|extension#|feed#|feedsocket|floating plunger#|fork drive|guided belt module|guided catch#|head guided ram|inner cable guide #|inner leaf #|interposer|jaw drive#|jaw extension #|jaw extension ##|lift carriage|lift sleeve#|long lip|long shoe|short lip|short shoe|lower centre and braked bearings|outer cable guide #|outer leaf #|probe foot|rail shoe#|rail shoe##|receiver card|returnsocket|scale pedestal|sealed PLA cartridge|nozzle|slide#|sleeve#|N#|spring locknew#|spring lockold#|stator|supply reel #|telescopic quill|Telescopic servo#|tip beam#|tip beam##|vacuum seal|test module|golden bridge|airKnife|Service block|Telemetry manifold|X absolute scale|Y absolute scale|Z scale|Encoder scale|Cup # #|Cup#|Cup##|check valve cup|#vacuum scorer|Cup#_#|cup # #|cup#|cup##|Contact#L|Contact#R|Data probe|ID probe|Sense probe|Return probe|Spring #|spring #|Spring array|Spring connector|matrix|Contact board #''',
    'motor': '''(#, #) locking gripper''',
    'switch': '''Index head|Part eye|Beam #|Beam receiver|Beam sender|Clear beam inner|Clear beam outer|End sensor#|Home switch|Limit#|Lock prox|Release prox|Left seat switch|Right seat switch|Rear seat switch|Park sensor|Seat detector|Seat optical switch#|Seat sensor|Seat sensor plate|Seat switch|entry switch|exit switch|lock sensor#|nest# sense|hook# probe|seat prox|tray sensor|leak tape|Pressure switch|pressure switch #|vacuum switch|LPinSwitch|RPinSwitch|Datum probe|probe#|load stopnew#|load stopold#|load button|Encoded stop|DatumEye|Gap eye#|entry seat reader|exit seat reader|stackProbe''',
    'analog': '''LScaleHead|RScaleHead|Balance#|Comparator#|Extract flow monitor|Flux probe|Flux sensor|Luminance eye|Optical gauge|Seat laser|Thickness laser|face laser|radial laser#|laser#|optical gap and Hall head|radial Hall pair|rim gauge|gap sensor#|depth gauge|feed pressure|return pressure|Vacuum gauge and flow meter|Base peak integrator|Process peak integrator|Service peak integrator|Vibration pickup|IR and profile|Climate recorder|Optical comparator''',
    'bridge': '''# scale|Grade scale|Reuse scale|Scale|scale|Load cell|Load cell#|load cell#|loadCell|Load eye|LLoad|RLoad|Strain bridge # #|force cell|force bridge|load shoe#''',
    'encoder': '''Depth readhead|Encoder|Encoder#|Encoder shoe#|Encoder shoe L|Encoder shoe R|Encoder shoeL|Encoder shoeR|Home encoder|Readhead|web encoder''',
    'camera': '''#vision|Angle camera|Camera|Code and witness camera|Corner imager|Darkfield#|Fiducial camera#|Grazing inspection|Imager|Lot and length camera|Profile camera|RGB depth camera|Registration scope|SPI camera|Telemetry imager|Web and residue scanner|Witness optics|camera|camera#|code imager|edge reader|fiducial camera|index camera|inspection line camera|line camera|profile camera#|strobed camera|telecentric|uplook|vision|vision IR''',
    'reader': '''# keyed RFID|Grade keyed RFID|Reuse keyed RFID|Code reader|Dock code|Flag reader|IR and coupon reader|Reader|Seal reader|code reader|reader''',
    'light': '''Light|Strobe|Raking light#|SPI projector''',
    'valve': '''feed NC valve|return NC valve|Disconnect A|Disconnect B''',
    'magnet': '''EPM coupler|FluxLatch|Latching magnet|Latching magnet#|Switch magnet|electropermanent coupler with seat sensor|latching magnet#|magnetic holder#|switch magnet''',
    'heater': '''heater''',
    'brake': '''Second lift brake''',
    'fan': '''Heater fan''',
    'instrument': '''Battery ohmmeter and relay bank|Dry state recorder|Journal RTC|Journal controller|Receipt controller|Matrix meter|independent recorder|pattern driver|Bridge ADC''',
    'board': '''CPU|Bridge A|Bridge B|Bridge C|Kelvin feedback|Trip matrix|Flash#''',
}
TABLE[
    'none'
] += '|Slitting blade|#applicator|index peel and waste cassette #|Feed rail|Feed carriage #|Feed rack|Floor rail #|Jaw rail#|Jaw carriage#|Travel rack|Travel pinion|Lift worm gearbox|Lift pulley#|Belt back strand#|Idler pulley#|Mast rail#|Lift carriages#|heated chuck|Lock screw#|scribe#|Hook rail|Hook carriage#|Hook actuator#|Driven intermediate slide body #|Driven intermediate slide body # body #'
KEY = {n: c for c, v in TABLE.items() for n in v.split('|')}


def norm(name):
    return re.sub(r'-?\d+(\.\d+)?', '#', re.sub(r' wall ?\d', '', name))


# what the chosen part needs, by the start of its part number. It overrules the name table above, so the wiring follows the real part.
PART = {
    'D2MQ': 'switch',
    'E2S': 'switch',
    'EX-': 'switch',
    'DP-001': 'switch',
    'MU051': 'camera',
    'IMX708': 'camera',
    'IMX335': 'camera',
    'KA800': 'encoder',
    'MAG-TAPE': 'none',
    'SC1111': 'computer',
    'SC1176': 'computer',
    'LED-BAR': 'light',
    'PDA-CR': 'analog',
    'DPS-301': 'switch',
    '82635': 'camera',
    'C6015': 'computer',
    'RADXA': 'computer',
    'UC-2101': 'computer',
    'DHL': 'encoder',
    'DS-16': 'encoder',
    'FSH04857': 'bridge',
    'DYHW': 'bridge',
    'FX29': 'analog',
    'AS5600': 'analog',
    'DRO-150': 'none',
    'QSH0': 'bridge',
    '1-VY41': 'bridge',
    '1266': 'magnet',
    'HG-C1': 'analog',
    'ILD1220': 'analog',
    'PSE541': 'analog2',
    'T201DCH': 'analog',
    'NAT6': 'analog',
    'EE575': 'analog',
    'HS-422S': 'analog',
    '1601-1112': 'analog',
    'EE072': 'serial',
    'LDL2': 'light',
    'SQR-TP': 'light',
    'DRV5055': 'analog',
    'OPTCS': 'analog',
    'MLX90614': 'analog',
    'IG-028': 'analog',
    '614NHH': 'fan',
    'CA2-B0': 'switch',
    '20060310': 'valve',
    'P19-': 'none',
    'P70-': 'none',
    '0906-': 'none',
}
SPECIAL = {
    ('H-Turning', 'Cross guide'): 'none',
    ('N16', 'Encoder shoe L'): 'none',
    ('N16', 'Encoder shoe R'): 'none',
    ('E-Harness', 'test module'): 'ohm',
    ('N02', 'Dock code'): 'code4',
    ('E-Distribution', 'Matrix meter'): 'relays32',
    ('C-Passive-scanner', 'Battery ohmmeter and relay bank'): 'relays14',
}
_chosen = {}


def chosen():
    if not _chosen:
        import csv, pathlib

        for x in csv.DictReader(
            open(pathlib.Path(__file__).resolve().parents[1] / 'Parts/choice.csv', encoding='utf-8')
        ):
            _chosen[x['machine'], x['item']] = (x['how'], x['part_number'], x['also'], int(float(x['quantity'] or 1)))
    return _chosen


def classify(name, drive=False, machine=None):
    if drive:
        return 'motor'
    if machine:
        k = re.sub(r' wall ?\d', '', name)
        how, pn, also, qty = chosen().get((machine, k), ('', '', '', 1))
        if (machine, k) in SPECIAL:
            return SPECIAL[machine, k]
        if how in ('none', 'board', 'make'):
            return 'none'
        c = next((v for p, v in PART.items() if pn.startswith(p)), None)
        if c == 'analog' and pn.startswith('FX29') and qty > 1:
            return f'analog{qty}'
        if c == 'camera' and 'LED-BAR' in also:
            return 'camera_lamp'
        if c:
            return c
    n = norm(name)
    if n not in KEY:
        raise KeyError(n)
    if KEY[n] == 'encoder' and machine and chosen().get((machine, re.sub(r' wall ?\d', '', name)), ('',))[0] == 'stage':
        return 'none'  # the encoder of the motor does it
    return KEY[n]


if __name__ == '__main__':
    import json, csv, pathlib, collections as C

    H = pathlib.Path(__file__).resolve().parents[1]
    g = json.loads((H / 'data/source.json').read_text())
    dr = set()
    miss = C.defaultdict(set)
    n = C.Counter()
    for x in csv.DictReader(open(H / 'data/axes.csv', encoding='utf-8')):
        for i in re.split(r', | \+ ', x['items']):
            dr.add((x['machine'], i))
    for m, q in g.items():
        seen = set()
        for p in q['parts']:
            k = re.sub(r' wall ?\d', '', p['name'])
            if p['material'] not in ('bought', 'pcb') or p['payload'] or k in seen:
                continue
            seen.add(k)
            try:
                n[classify(k, (m, k) in dr, m)] += 1
            except KeyError as e:
                miss[e.args[0]].add(m)
    print(dict(n))
    print('unmatched', dict(miss))
    print('unused', [k for k in KEY if not any(norm(p['name']) == k for q in g.values() for p in q['parts'])])
