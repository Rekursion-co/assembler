"""Build source.json: the pinned R3 geometry plus every change Build32 makes to it, each with a reason.
Adds the recorded motion of each machine so joints can be checked against it. Reads Factory and A75, writes only here.
"""

import math, csv, json, re, trace, parts, pathlib, collections as C, sys, watches

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1]
F = H / 'study'
A = H.parents[1] / 'A75/Replication/Autonomy/Cell'
# Moving groups that are the work, the sample or a removable tool. They rest in the machine and are never fastened to it.
PAY = {
    'A-Datum-press': 'stock pin',
    'A-Lead-comb': 'lead',
    'A-Regrip-cradle': 'work',
    'A-Service-holder': 'old-1 old1 new-1 new1',
    'C-Board-production': 'work',
    'C-Dry-pattern-bench': 'web foil PET',
    'C-Offline-controls': 'card',
    'C-Passive-scanner': 'load',
    'E-Conversion': 'insert',
    'E-Distribution': 'sample',
    'E-Harness': 'lead',
    'E-Metrology': 'rotor',
    'E-Rotary': 'rotor',
    'E-Storage': 'cassette',
    'E-Winder': 'pay',
    'H-Assembly-jig': 'sample',
    'H-Datum-fixture': 'work',
    'H-Finishing': 'P',
    'H-Form-press': 'web b0 b1 b2 b3 b4 b5 lip',
    'H-Mill-drill': 'pallet',
    'H-Polymer': 'sheet nest',
    'H-Stock-saw': 'bar',
    'H-Turning': 'work bar',
    'L-Dispatch-station': 'cargo',
    'L-Issue-rack': 'kit0 kit1 kit2',
    'L-Recovery-bench': 'work',
    'N01': 'load fixed',
    'N03': 'pick',
    'N04': 'work',
    'N05': 'N05new N05old N05spare stock-50 stock0 stock50 quill',
    'N19': 'outer inner tote',
    'N06': 'work',
    'N07': 'wire terminal-1 terminal1',
    'N08': 'chip frame',
    'N09': 'load',
    'N10': 'centre flex-1 flex1 tab-1 tab1 nest',
    'N11': 'screw tray',
    'N13': 'left rail right pick',
    'N14': 'left right',
    'N15': 'pack',
    'N16': 'load',
    'N17': 'tote',
    'N18': 'load',
    'S-Dry-exchange': 'carrier',
    'S-Service-cassette': 'kit',
    'S-Utility-witness': 'work',
}
# machine pattern, part-name pattern, only when the study material is, new material, family, reason
MAT = [
    ('H-Turning', r'^Cross guide$', 'steel', 'bought', 'crossed roller table', 'Bought roller table VRU2110.'),
    (
        'N01',
        r'^load shoe',
        'bought',
        'aluminium',
        '',
        'Nobody had chosen a load cell for it. It is a plain block now, and strain gauges on the root of each steel blade measure the load.',
    ),
    (
        'H-Polymer',
        r'^sliding barrel$',
        'steel',
        'aluminium',
        '',
        'It carries the heat of the nozzle away to its brackets, and it has the bore for the filament tube now.',
    ),
    (
        'H-Polymer',
        r'^nozzle$',
        'copper',
        'bought',
        'long nozzle',
        'A nozzle of 0.4 mm is a bought part. The long one, 21 mm, melts more plastic in a small block.',
    ),
    (
        'H-Polymer',
        r'^wall-?1$',
        'glass',
        'aluminium',
        '',
        'The two walls carry the drives of the sheet, polycarbonate would creep and bend.',
    ),
    (
        'N04',
        r'^drive pedestal$',
        'acetal',
        'aluminium',
        '',
        'It carries the rail of the long stage, which must stay straight.',
    ),
    (
        'H-Stock-saw',
        r'^Slitting blade$',
        'steel',
        'bought',
        'saw blade',
        'A saw blade is bought. It is clamped between two flanges on a 20 mm nose, the two small screws would have needed holes in the hard blade.',
    ),
    (
        'N18',
        r'^Door (inner|outer)$',
        'steel',
        'aluminium',
        '',
        'The door hangs 340 mm beside its lift. In steel it weighed 13 kg and turned the four screws of the lift. In aluminium it weighs a third, and less falls if a belt or screw breaks.',
    ),
    (
        'N18',
        r'^Side slide',
        'bought',
        'aluminium',
        'slide plate',
        'The lift screw has its own rails. A second guide on the same path would only jam: this is a plain plate between lift and belt.',
    ),
    (
        '.*',
        r'camera|objective|lens|telecentric|edge reader|stackprobe|scope|uplook$|level eye|raking light|luminance eye|thickness laser',
        'glass',
        'bought',
        'optical unit',
        'A camera, lens or optical sensor is a purchased unit, not a block of glass.',
    ),
    (
        '.*',
        r'(absolute|encoder|^z) scale',
        'glass',
        'bought',
        'linear encoder scale',
        'Purchased scale with its own mounting holes.',
    ),
    (
        '.*',
        r'shield|guard|lid$|^lid|dust lid|screen|^side-?\d|^front$|^rear$|^door$|wall-?1$|^back$|header|shutter|middle|dust',
        'glass',
        'pc',
        '',
        'Guard panel in polycarbonate, drilled and screwed to steel angles.',
    ),
    ('E-Rotary', r'G10 skin', 'glass', 'g10', '', 'Glass-epoxy laminate, bonded with structural epoxy.'),
    ('.*', r'^cup', 'rubber', 'bought', 'vacuum cup', 'Purchased cup with a threaded fitting.'),
    (
        'A-Lead-comb|E-Harness',
        r'harness insert|slot insert|saddle|keyed cheek|relief clip|land$',
        'acetal|rubber',
        'g10',
        '',
        'Glass-epoxy can be bonded at full strength. Acetal and rubber cannot. Wire contact faces get a 0.5 mm NBR lining.',
    ),
    (
        'C-Forge-verification',
        r'socket plate',
        'acetal',
        'g10',
        '',
        'One drilled glass-epoxy plate, bonded to the force cell.',
    ),
    ('C-Receiver-adapter', r'^index\d', 'acetal', 'g10', '', 'Bonds to the FR-4 interposer.'),
    (
        'A-Lead-comb|E-Harness',
        r'peg$',
        'rubber',
        'steel',
        '',
        'Steel pin with a silicone sleeve. A rubber peg cannot be held in 2 mm plate.',
    ),
    ('A-Lead-comb', r'plunger$', 'steel', 'bought', 'spring plunger', 'Pin of the purchased spring plunger.'),
    (
        'A-Lead-comb|E-Harness',
        r'gripper$|force jaw$',
        'rubber',
        'bought',
        'electric gripper',
        'Finger of the purchased gripper with a bonded 0.5 mm NBR face.',
    ),
    ('E-Drive', r'key cheek', 'acetal', 'g10', '', 'Bonds to the header support.'),
    ('E-Winder', r'^lower cheek|^clip anvil', 'acetal', 'g10', '', 'Bonds to the clip actuator and anvil.'),
    (
        'H-Datum-fixture',
        r'^guided quill',
        'steel',
        'bought',
        'rod of the purchased braked ram',
        'Square rod of the purchased actuator.',
    ),
    (
        'S-Service-cassette',
        r'^ram$|^plugstem',
        'steel',
        'bought',
        'rod of the purchased actuator',
        'Rod of the purchased actuator.',
    ),
    ('H-Datum-fixture', r'^relieved', 'steel', 'bought', 'relieved locating pin 12 mm', 'Purchased ground pin.'),
    ('N10', r'^finger', 'rubber', 'aluminium', '', 'Aluminium finger with a bonded 1 mm NBR face.'),
    (
        'H-Assembly-jig|N11',
        r'index',
        'copper',
        'steel',
        '',
        'Sensor flag milled on the shaft, not a separate copper chip.',
    ),
    (
        'N10',
        r'^(lift )?sleeve-?\d|^extension-?\d|^floating plunger|^telescopic quill',
        'steel',
        'bought',
        'telescopic drive stage',
        'Stage of a purchased telescopic drive. 1.8 mm walls are not a machined part.',
    ),
    ('N17', r'leaf', 'aluminium', 'bought', 'telescopic screen leaf', 'Leaf of a purchased telescopic screen.'),
    (
        'C-Receiver-adapter|H-Polymer',
        r'^extension-?1',
        'steel|aluminium',
        'bought',
        'telescopic drive stage',
        'Stage of a purchased telescopic drive.',
    ),
    (
        'C-Passive-scanner',
        r'^contact\d',
        'copper',
        'bought',
        'spring contact probe',
        'Purchased probe in a pressed receptacle.',
    ),
    (
        'C-Forge-verification',
        r'^spring \d',
        'copper',
        'bought',
        'spring contact probe',
        'Purchased probe in a pressed receptacle.',
    ),
    (
        'E-Distribution',
        r'^spring \d',
        'copper',
        'bought',
        'spring contact probe',
        'Purchased probe in a pressed receptacle.',
    ),
    (
        'S-Utility-witness',
        r' probe$',
        'copper',
        'bought',
        'spring contact probe',
        'Purchased probe soldered to the reader board.',
    ),
    (
        'C-Dry-pattern-bench',
        r'^scribe',
        'steel',
        'bought',
        'scoring blade',
        'Purchased 0.2 mm scoring blade, clamped in the cartridge.',
    ),
    (
        'N20',
        r'^dock seal|^cleat',
        'rubber|steel|aluminium|acetal',
        'bought',
        'part of the purchased conveyor or bellows',
        'Bought with its conveyor or bellows.',
    ),
    ('N11', r'^vacuum seal', 'rubber', 'bought', 'O-ring', 'Purchased O-ring stretched over the bit.'),
    ('E-Linear', r'comb\d|insulating shoe', 'acetal', 'g10', '', 'Slot insulation bonded into the core.'),
    ('A-Lead-comb', r'locking gripper', 'rubber', 'aluminium', '', 'Aluminium finger with a bonded 0.5 mm NBR lining.'),
    ('E-Harness', r'force jaw', 'rubber', 'aluminium', '', 'Aluminium finger with a bonded 0.5 mm NBR lining.'),
    ('N04', r'(long|short) lip', 'acetal', 'bought', 'cam shoe with moulded lip', 'Bought as one cam shoe.'),
    ('E-Winder', r'lead keeper', 'rubber', 'bought', 'clip actuator with keeper', 'Part of the purchased clip.'),
    (
        'N15',
        r'lifting rim',
        'steel',
        'aluminium',
        '',
        'The pack is lifted by hand or gripper. Steel made it 1.4 kg heavier for no gain.',
    ),
]
UNLINK = [
    ('N01', r'(truck body \d|mast-?1|braked servo|crosshead)', r'(belt column-?1|lift shaft)'),
    ('N01', r'crosshead|mast-?1', r'guided catch-?1'),
    ('N01', r'Sole plate', r'rail shoe.*'),
    ('N01', r'crosshead', r'fork drive'),
    ('N09', r'Servo wedge lift.', r'Linear motor track.'),
    ('E-Harness', r'test module', r'\(1, -1\)force jaw'),
    ('H-Stock-saw', r'Encoded stop', r'(Insert|Fence)-177'),
    ('H-Polymer', r'heater', r'IR and profile'),
]  # links that no longer touch
CR0 = 'Real size and place in the new lift head.'
CRANE0 = {
    'braked servo': ((0, 970, 1030), (1, 2190, 2357), (2, 3077, 3137)),
    'belt column-1': ((0, 647.5, 672.5), (1, 2424.2, 2428), (2, 584, 3067)),
    'belt column1': ((0, 1327.5, 1352.5), (1, 2424.2, 2428), (2, 584, 3067)),
    'crosshead': ((0, 707, 1293),),
    'guided catch-1': ((0, 718, 730),),
    'guided catch1': ((0, 1270, 1282),),
}
TB = 'Room for the whole roller table, which is 21 mm high.'
BAR = 'A bar of 440 mm did not get past it into the bed: the real screw of the lock hangs 1 mm over the bar. Lower and thinner, it lets the bar in with 3 mm to spare.'
AIR = 'The slide lay on the bar with no room at all and met the housing of the arbor by half a millimetre. Now it has 1.5 mm over the bar and 0.5 mm under the housing.'
LIP = 'A lip to take it by, so that a gripper can load it as well as a hand.'
FL = 'Its guide is a bought rail now, so it need not be round. A bracket lies flat on it, against the round side it had touched along a line only.'
HB = 'The filament had no way to the nozzle (F242): the barrel was solid, with a screw on its axis. A bought heat break screws into the barrel now, then the block, then a bought long nozzle. The tip stays where it was.'
IRP = 'The sensor hung on the hot block, 240 degrees. Now it hangs on the cool barrel above.'
SQUARE = [('H-Turning', 'Ram', FL), ('H-Turning', 'Cassette seat', FL), ('H-Polymer', 'sliding barrel', FL)]
RESIZE = (
    [
        ('H-Polymer', 'sliding barrel', 2, 676.4, 800.0, HB),
        ('H-Polymer', 'heater', 2, 654.9, 674.4, HB),
        ('H-Polymer', 'nozzle', 0, 996.5, 1003.5, HB),
        ('H-Polymer', 'nozzle', 1, 2236.5, 2243.5, HB),
        ('H-Polymer', 'nozzle', 2, 648.4, 654.9, HB),
        ('H-Polymer', 'IR and profile', 0, 967.0, 991.0, IRP),
        ('H-Polymer', 'IR and profile', 2, 684.0, 703.0, IRP),
        ('H-Stock-saw', 'Encoded stop', 0, 1278.0, 1289.0, BAR),
        ('H-Stock-saw', 'Encoded stop', 2, 590.0, 616.0, BAR),
        ('H-Stock-saw', 'Index motor', 2, 625.5, 637.5, AIR),
        ('H-Stock-saw', 'Index bracket', 2, 590.0, 625.5, AIR),
        ('H-Stock-saw', 'Index finger', 2, 604.0, 625.5, AIR),
        (
            'H-Turning',
            'Optical gauge',
            0,
            893.0,
            937.0,
            'Moved 8 mm away from the lift. The upper support of the lift rail needs the room, it was 10 mm thin and bent by a quarter of a millimetre.',
        ),
        ('H-Turning', 'Slide riser', 2, 475.0, 603.0, TB),
        ('H-Turning', 'Cross guide', 2, 603.0, 624.0, TB),
        ('H-Turning', 'Cross guide', 1, 2220.0, 2260.0, TB),
        ('H-Turning', 'Cross guide', 0, 1051.0, 1161.0, TB),
        ('N01', 'Second lift brake', 0, 702.0, 752.0, 'Room for the flange plate that the brake is screwed to.'),
        (
            'H-Datum-fixture',
            'Vacuum reserve',
            1,
            2235.0,
            2265.0,
            'Room for the hose fittings of the two cups beside it.',
        ),
        (
            'L-Issue-rack',
            'overhang',
            1,
            2130.0,
            2361.0,
            'The overhang met the bridge on 4 mm only. It now runs under the full width of the bridge.',
        ),
        ('N20', 'Front curb', 0, 834.0, 1166.0, 'Room at both ends for the motors of the two belts.'),
        *[
            (
                'N20',
                f'Cleat{s}{i}',
                1,
                2164.0,
                2188.0,
                'Narrower than the belt, so that it passes between the side plates.',
            )
            for s in ('-1', '1')
            for i in range(3)
        ],
        (
            'N20',
            'Elevator foot',
            1,
            2146.0,
            2198.0,
            'The rear curb stood on 1 mm of the foot. It now stands on its full thickness.',
        ),
        *[('N01', n, k, lo, hi, CR0) for n, bx in CRANE0.items() for k, lo, hi in bx],
        *[
            ('N09', f'Servo wedge lift{s}', 2, 468, 496, 'Room for the frame that carries the fork tracks.')
            for s in 'LR'
        ],
        ('H-Form-press', 'Guide 16', 0, 1005, 1015, 'Plain acetal guide, thick enough to screw into.'),
        ('H-Form-press', 'Guide 55', 0, 1050, 1060, 'Plain acetal guide, thick enough to screw into.'),
        ('N01', 'Sole plate', 0, 392, 1608, 'Lengthened to carry the whole rail.'),
    ]
    + [
        ('N01', f'rail shoe{a}{b}', k, lo, hi, 'Real size of the HGH25CA carriage, 40 mm high over the rail base.')
        for a, x in (('-1', 700), ('1', 1300))
        for b, y in (('-1', 2072.5), ('1', 2672.5))
        for k, lo, hi in ((0, x - 42, x + 42), (1, y - 24, y + 24), (2, 475.5, 510))
    ]
    + [
        (
            'N01',
            'travel servo',
            k,
            lo,
            hi,
            'Real size of the motor and gearbox, standing on the truck with its pinion below.',
        )
        for k, lo, hi in ((0, 1169, 1251), (1, 2568, 2650), (2, 564, 874))
    ]
    + [
        ('N01', 'fork drive', k, lo, hi, 'Rides with the forks, because it turns the belts on them.')
        for k, lo, hi in ((1, 2292.5, 2452.5), (2, 644, 696))
    ]
    + [
        ('N01', f'jaw drive{s}', k, lo, hi, 'Screw beside the jaw rail.')
        for s, x0, x1 in (('-1', 730, 905), ('1', 1095, 1270))
        for k, lo, hi in ((0, x0, x1), (1, 2405, 2425), (2, 642, 662))
    ]
    + [
        ('N01', 'braked servo', 1, 2322.5, 2427.5, 'Bolted to the head beam.'),
        (
            'H-Mill-drill',
            'Spring draw spindle',
            2,
            673,
            805,
            'The motor itself, 117 mm long, with its coupling. The drill turns in its own bearings below.',
        ),
    ]
    + [
        (
            'H-Assembly-jig',
            'magnetic holder-25',
            1,
            2123,
            2145,
            'Holder widened so it overlaps the splice plate by 8 mm. It only met it at an edge.',
        ),
        (
            'H-Assembly-jig',
            'magnetic holder25',
            1,
            2123,
            2145,
            'Holder widened so it overlaps the splice plate by 8 mm. It only met it at an edge.',
        ),
        ('N04', 'insert', 1, 2122, 2305, 'Shortened 3 mm so the steel keeper bolts to its end face.'),
        ('N04', 'keeper', 2, 576, 586, 'Deepened so it can be bolted to the end face of the insert.'),
        *[
            (
                'N19',
                'Cascade 1 0',
                a_,
                lo_,
                hi_,
                'The stage of the label head stands left of the tote, where a plain one has room for the whole 105 mm. Above the tote the flaps swing up to 10 mm below the old one.',
            )
            for a_, lo_, hi_ in ((0, 850, 865), (1, 2305, 2365))
        ],
        *[
            (
                'N15',
                'guide-1',
                a_,
                lo_,
                hi_,
                'Deeper and longer, so that the rail of the lift drive lies on it over its whole width and takes two rows of screws.',
            )
            for a_, lo_, hi_ in ((2, 706.5, 759.0), (1, 2071.5, 2151.5))
        ],
        *[
            (
                'N19',
                f'Key beam body {b_}',
                a_,
                lo_,
                hi_,
                'Plate instead of a bar: the three key motors are bolted to its back.',
            )
            for b_, a_, lo_, hi_ in (
                (1, 1, 2172.5, 2256.0),
                (2, 1, 2325.0, 2409.0),
                (1, 2, 756.5, 803.5),
                (2, 2, 756.5, 803.5),
                (3, 2, 756.5, 784.0),
            )
        ],
        *[
            (
                m_,
                n_,
                2,
                *z_,
                'The flat motor with its encoder is 26 mm long, with 1 mm to spare. The bearing plate goes below it and the plate for the quill above it.',
            )
            for m_, n_, z_ in (
                ('E-Metrology', 'hollow servo', (685, 723.0)),
                ('E-Metrology', 'quill', (723.0, 754)),
                ('E-Rotary', 'encoder servo', (685, 723.0)),
                ('E-Rotary', 'guided quill', (723.0, 755)),
            )
        ],
        (
            'N15',
            'guided truck',
            0,
            936.0,
            1040.0,
            'Wider on the left, so that the carriage of the belt axis lies on it with all four screws.',
        ),
        (
            'H-Finishing',
            'Radial flexure',
            1,
            2124.0,
            2164.0,
            'A lug of 20 mm at the back. It lies on the bracket of the slide and takes four screws from below, there was a face of 8 x 7 mm only.',
        ),
        (
            'N15',
            'guided truck',
            1,
            2271.0,
            2392.5,
            'Longer at the back as well: it ended 4.5 mm short of two of these four screws.',
        ),
        (
            'N15',
            'guide1',
            2,
            735.0,
            759.0,
            'Reaches up to the boom, which carries it now that the bought lift is gone.',
        ),
        *[
            (
                'N13',
                f'Ram{i_}',
                1,
                2059.0,
                2157.0,
                'Long enough to need 2 mm of stroke only. The drawn ram had to go 44 mm, which no lever of this size can do.',
            )
            for i_ in (0, 1)
        ],
        ('N07', '-1upper arm', 0, 835, 927.0, 'Wall of 10 mm beside the bush of the crimp ram, it had 4 mm.'),
        ('N07', '1upper arm', 0, 1123.0, 1215, 'As the other side.'),
        (
            'N19',
            'outer clutch',
            0,
            1120,
            1147,
            'Key made 12 mm longer and fixed. It enters an open slot from above, so the undriven 12 mm engage stroke is gone.',
        ),
        ('N19', 'inner clutch', 0, 1120, 1147, 'As the outer key.'),
        ('N19', 'cam clutch', 0, 1120, 1147, 'As the outer key.'),
    ]
    + [
        ('N03', f'cup{i}{j}', 2, 716, 730, 'Threaded fitting added, the cup sat 5 mm below its plate.')
        for i in ('-1', '1')
        for j in ('-1', '1')
    ]
    + [
        (m, f'({i}, {j}{z})' + t, 2, 575, 608, 'Finger lengthened to reach the new gripper.')
        for m, t, z in (('A-Lead-comb', ' locking gripper', ''), ('E-Harness', 'force jaw', ''))
        for i in (-1, 1)
        for j in (-1, 1)
    ]
)
CUT = {
    'H-Polymer': [
        (
            'lid',
            [945, 2181, 857.9],
            [1092, 2287, 864.1],
            'Window for the filament tube. The head moves 78 x 126 mm below it. A hood closes it, see Units/H-Polymer_F7.',
        )
    ],
    'N03': [
        (
            'bridge',
            [976, 2085, 816],
            [1018, 2106, 861],
            'Notch for the roller table that guides the first stage of the lift.',
        )
    ],
    'N11': [('Z slide', [1057, 2207, 735], [1093, 2229, 750], 'Pocket for the pulley on the spindle and its belt.')],
    'H-Assembly-jig': [
        ('sole', [1253.5, 2243.4, 472.5], [1260, 2266.6, 480], 'Notch for the end slider, which moves 6 mm inwards.')
    ],
    'N19': [('Key beam', [1150, 2256, 783], [1167, 2325, 785], 'Room for the carriage plate.')],
    'N09': [('Lift frame', [970, 2259, 496], [1030, 2429, 510], 'Window for the pedestal of the hearth.')],
    'N16': [
        ('Lift plate', [951, 2305.2, 511], [1049, 2387.2, 525], 'Window for the lower part of the support pin jack.'),
        (
            'Skid',
            [1158, 2050, 459],
            [1331, 2069, 468],
            'Notch in the edge for the X motor, which is 2 mm wider than the servo it replaces.',
        ),
    ],
    'N17': [
        (
            'Roof',
            [626, 2226, 835],
            [1289, 2238, 840],
            'Slot for the arm of the belt drive, which stands on the roof under a cover.',
            (1, 0, 2),
        ),
        (
            'Synchronous extension',
            [755, 2197, 745],
            [841, 2283, 761],
            'The tote lift had no motor and no space for one. Its two small actuators and wedge now sit in a recess in the extension.',
        ),
        (
            'Driven intermediate slide',
            [615, 2173, 771],
            [1370, 2207, 787],
            'Groove for the first rail under the slide.',
        ),
        (
            'Driven intermediate slide body 1',
            [615, 2273, 771],
            [1370, 2307, 787],
            'Groove for the second rail under the slide.',
        ),
    ],
    'N07': [
        (
            'payoff pedestal',
            [678, 2319, 573],
            [702, 2350, 597],
            'Bore for the shaft of the motor that brakes the reel.',
        ),
        ('mandrel', [678, 2349, 573], [702, 2352, 597], 'Bore for the same shaft.'),
    ],
    'N01': [
        ('truck', [1183, 2582, 510], [1237, 2636, 564], 'Hole for the shaft of the travel pinion.'),
        ('Head beam', [638, 2422, 3000], [682, 2492, 3012], 'Slot for the belt.'),
        ('Head beam body 2', [1318, 2422, 3000], [1362, 2492, 3012], 'Slot for the belt.'),
        *[
            c
            for s, x in (('-1', 930), ('1', 1070))
            for c in (
                (
                    f'blade{s}',
                    [x - 12, 1990, 717],
                    [x + 12, 2750, 722],
                    'Groove for the return run of the belt. The spine under the blade had closed its way.',
                ),
                (f'blade{s} body 3', [x - 12, 2729.5, 721], [x + 12, 2750, 733], 'Slot for the roller at the tip.'),
            )
        ],
    ],
    'E-Drive': [
        (
            'Header support',
            [985, 2380, 470],
            [1065, 2396, 520],
            'Slot for the toothed belt from the drawer screw to its motor, which sits beside the header.',
        )
    ],
    'H-Mill-drill': [
        (
            'Ram',
            [963, 2412, 699],
            [1037, 2421, 747],
            'Room for a plate of 8 mm on the two carriages. The ram is 160 mm deep: no key reached the screws of the carriages through it.',
        )
    ],
}  # part, recess low corner, high corner, reason
POCKET = {
    'A-Lead-comb': [('comb backplate', (903, 917), (2250.5, 2271.5))],
    'E-Harness': [('beam', (903, 917), (2282, 2303))],
}  # plate, slot x range (mirrored), slot y range
GROW = {
    'N15': [('lifting rim', [970, 1999, 680], [1030, 2044, 690], LIP)],
    'S-Dry-exchange': [('End 56', [860, 2100, 620], [960, 2130, 630], LIP)],  # 4 mm short of the shutters
    'H-Turning': [
        (
            'Carriage',
            [1090, 2221, 624],
            [1122, 2259, 632],
            'Foot beside the tool block for the four screws into the roller table.',
        )
    ],
    'A-Regrip-cradle': [
        (
            'Lift saddle',
            [980, 2240, 640],
            [1003, 2251.5, 706],
            'Rib down to the lower of the two carriages. The saddle was screwed to the upper one only.',
        )
    ],
    'H-Mill-drill': [
        (
            'Ram',
            [972, 2392, 645],
            [1012, 2412, 700],
            'Foot in front of the lower of the two carriages. The ram was screwed to the upper one only.',
        )
    ],
}  # part, low and high corner of what is added to it, one piece with it
LOCK = {'N19': dict(outerkey=[0, 0.0], innerkey=[0, 0.0], camkey=[0, 0.0])}  # group: axis and fixed offset
PAYPART = {
    'H-Assembly-jig': ['keyed splice', 'captive M3 head-25', 'captive M3 head25']
}  # machine, part name, axis, new lo, new hi, reason
REGROUP = [('N01', 'fork drive', 'fork')]
HK = 'The self-locking cross screw that closes both hooks was a drawn block that nobody sells. Two small self-locking actuators close the hooks on one 9 mm rail.'
NF = 'The six-stage telescopic feed of 4 mm thick stages is not sold by anyone. One 390 mm ram on a 9 mm rail, driven by a rack, gives the same 300 mm and stands in free space behind the machine.'
LW = 'The 25 mm high wedge could not raise the table 27 mm, and the four support pins had no drive of their own.'
READER = 'The reader rode on the fork and looked at a telescopic segment that is gone. It now stands still beside the home position of the fork and reads the neck of the tool that goes in next.'
RG = 'A second bought rail beside the hardened rail that already guides this axis. Its place was a closed holder, it could guide nothing.'
DROP = {
    'L-Issue-rack': [(r'^X slider-?105$', RG), (r'^Y mover-?310$', RG)],
    'E-Storage': [
        (r'^Guide$', RG),
        (r'^Brake truck$', 'The carriage of the bought Y axis carries the arm itself, and its motor has the brake.'),
    ],
    'N05': [(r'^feed\d', NF), (r'^code reader$', READER)],
    'A-Regrip-cradle': [(r'^Self locking cross screw', HK)],
    'N01': [
        (
            r'^lift shaft$',
            'One 40 mm shaft screwed to both masts, 62 mm beside the belts. It could not turn. Two line shafts in bearings take its place.',
        ),
        (
            r'^jaw extension',
            'The six-stage telescopic jaw slide is not sold by anyone and had no motor. One arm on a 12 mm rail gives the same 122 mm.',
        ),
        (r'^Land 1 truck', 'The truck stood on four posts and could not move. It now stands on its rails.'),
    ],
    'A-Service-holder': [
        (
            r'^Lock back web',
            'The spring plunger struck this web 3 mm before the end of its stroke. The purchased plunger has its own body.',
        )
    ],
    'H-Stock-saw': [(r'^Phase mark$', 'Etched on the blade, not a part.')],
    'C-Receiver-adapter': [
        (r'^slide-?1$', RG),
        (r'^pad\d\d$', 'Ten loose copper pads become gold-plated lands on two screwed FR-4 contact boards.'),
    ],
    **{
        m: [
            (
                p,
                'A fixed post stood where the tray cross-brace travels, 9 to 12 mm into it. The board is carried by its tray.',
            )
        ]
        for m, p in (
            ('C-Board-production', r'^Land 23 Coupon'),
            ('C-Passive-scanner', r'^Land 29 PCB'),
            ('N08', r'^Land 23 pasted PCB'),
            ('N16', r'^Land 24 Board'),
        )
    },
    'N09': [
        (
            r'^Land 27 PCB',
            'A fixed post stood where the tray cross-brace travels, 9 mm into it. The board is carried by its tray.',
        ),
        (
            r'^Pedestal 33 Rear baffle',
            'This post stood 12 mm into the path of the slide tie bar. The baffle now hangs from the side walls.',
        ),
    ],
    'N14': [
        (
            r'^Land 35 cup|^Land 38 cup',
            'These posts stood 16 mm into the path of the panels and the vacuum head. The cups hang from the head.',
        ),
        (r'^Land 19 cap 336', 'This post rubbed on the moving gantry beam.'),
    ],
    'H-Datum-fixture': [
        (
            r'^Stylus',
            'Sprung pins under the comparators. A laser that repeats to 1 micrometre measures the pallet directly.',
        )
    ],
    'E-Metrology': [
        (r'^Pedestal 16 radial laser', 'This post rubbed on the moving laser. The laser is carried by its own arm.')
    ],
    'N19': [
        (
            r'^Cascade 1 [123]',
            'Three belt-coupled stages that nobody sells. One plain guided stage with a plate in front carries the label head.',
        ),
        (
            r'^Land 41 cam brake|^Land 22 Vacuum shoe',
            'This post touched a moving head that is already carried by its own slide.',
        ),
    ],
    'N11': [
        (
            r'^Pedestal 23 fixture',
            'This post stood in the middle of the tray path. A carrier now rides on the two belts.',
        )
    ],
}
DROP['N16'].append((r'^Guided wedge$', LW))
SU = 'The scoop is emptied by the extractor through one pipe. Bucket conveyor, swivel arm, screw conveyor, gate, seal and bin are left out: three drives fewer, and the gate never had one.'
DROP['N20'] = [
    (
        r'^(Bucket drive|Rotary feeder|Transfer screw|Spring gate|Bellows guide|Dock seal|Bin floor|Level eye|Wall-?1|End-?1|Sliding lid|Shoulder-?1|Header-?1|Land 38 Bin floor)$',
        SU,
    )
]
TH = 'The tip turns on a small hollow-shaft motor that moves up and down with it. The drawn drive stood beside the lift with nothing between it and the tip.'
DROP.setdefault('N08', []).append((r'^(quill|theta drive)$', TH))
EN = 'The motor has its own encoder, and the axis has a home switch.'
[DROP.setdefault(m, []).append((r'^Encoder$', EN)) for m in ('A-Regrip-cradle', 'E-Winder')]
PR = 'One drive for the approach and the 5 kN stroke, from above. The drawn drive under the anvil had no room for its screw. The die stands on the lower arm.'
NN = 'Not needed: '
EC = 'the motor of the axis has an encoder of its own, and the axis homes after power-up.'  # drawn by the study, bought by nobody
DROP.setdefault('C-Board-production', []).append((r'^(Encoder shoe1)$', NN + EC))
DROP.setdefault('C-Offline-controls', []).append(
    (r'^(Flash0|Flash1)$', NN + 'the two computers have their own storage.')
)
DROP.setdefault('C-Offline-controls', []).append((r'^(Home encoder)$', NN + EC))
DROP.setdefault('C-Passive-scanner', []).append((r'^(Encoder shoeR)$', NN + EC))
DROP.setdefault('E-Drive', []).append(
    (
        r'^(Backplane|CPU|Bridge A|Bridge B|Bridge C|Kelvin feedback|Loopback|Trip matrix)$',
        NN + 'eight cards of a home-made motor drive. The motor runs from a bought drive.',
    )
)
DROP.setdefault('H-Finishing', []).append((r'^(Encoder\-1|Encoder1)$', NN + EC))
DROP.setdefault('H-Mill-drill', []).append(
    (
        r'^(Y absolute scale|X absolute scale|Z scale)$',
        NN + 'no read head was ever drawn for it. The screw and the encoder of the motor hold 0.02 mm.',
    )
)
DROP.setdefault('H-Turning', []).append((r'^(Encoder)$', NN + EC))
DROP['H-Turning'].append(
    (
        r'^Screw$',
        'The feed is the ball screw beside the tool block, screwed to it by its nut. The rod that the study had drawn here does nothing.',
    )
)
DROP.setdefault('L-Lot-gate', []).append(
    (r'^(Bridge ADC)$', NN + 'a terminal on the rail of the machine reads the bridge.')
)
DROP.setdefault('L-Recovery-bench', []).append(
    (
        r'^(Grade keyed RFID|Reuse keyed RFID|6061 keyed RFID)$',
        NN + 'the camera over the bins reads a printed code on each bin.',
    )
)
DROP.setdefault('N09', []).append((r'^(Encoder shoeR)$', NN + EC))
DROP.setdefault('C-Receiver-adapter', []).append(
    (
        r'^braked press$',
        'This was the brake motor of the ram. The ram now has a complete drive with its own motor, beside the tower.',
    )
)
DROP['N06'] = [(r'^Slide tongue', 'The jaws run on their own small guided slides now, a tongue would only jam.')]
DROP.setdefault('N15', []).append(
    (r'^brake servo$', 'The belt axis is now one bought unit with its own braked motor on the end.')
)
G1 = 'The gripping jaws had no drive. Purchased electric two-finger gripper, 3 mm travel per finger, fingers pass through a pocket in the plate.'
WN = 'The aisle lift had no rails and nothing to push against. It now runs 480 mm on two floor rails with a rack, because the deck beams, N18 and the shelves leave no longer run.'
LF = 'The two fork tracks were joined by nothing, and the wedges under them had no guide. One frame now carries both tracks, and two small vertical stages lift it.'
# --- the lift of the aisle crane. The study's shaft was screwed to the masts, ran 62 mm beside its belts, the lift had no guide rails and the belts were half as long as a loop needs.
CR = 'The lift could not turn or be guided. New head: belt loops over 20 tooth pulleys on two line shafts in ball bearings, one 15:1 worm gearbox with a double output shaft between them, a second brake on the load side, and a size 15 rail on each mast.'
AXZ, AXY = 3067.0, 2442.0  # height and depth of the head shaft


def crane():
    out = [
        dict(
            id='A22',
            name='Head beam',
            size=[756, 174, 12],
            centre=[1000, 2405, 3006],
            material='aluminium',
            group='cart',
            to=['mast-1', 'mast1'],
            axis=2,
            why=CR,
        ),
        dict(
            id='A35',
            name='Gearbox pad',
            size=[96, 100, 5],
            centre=[1000, AXY, 3014.5],
            material='aluminium',
            group='cart',
            to=['Head beam'],
            axis=2,
            why=CR,
        ),
        dict(
            id='A36',
            name='Lift worm gearbox',
            size=[78, 123, 121.5],
            centre=[1000, 2430.5, 3077.75],
            material='bought',
            group='cart',
            to=['Gearbox pad'],
            axis=2,
            family='worm gearbox',
            why=CR,
        ),
        dict(
            id='A37',
            name='Lift motor adapter',
            size=[100, 12, 100],
            centre=[1000, 2363, 3107],
            material='aluminium',
            group='cart',
            to=['Lift worm gearbox', 'braked servo'],
            axis=1,
            why=CR,
        ),
        dict(
            id='A21',
            name='Second lift brake',
            size=[50, 102, 102],
            centre=[719, AXY, AXZ],
            material='bought',
            group='cart',
            to=['Bearing cheek-1 inner'],
            axis=0,
            family='spring-applied brake',
            why='Takes the place of the two guided catches, which nobody sells in this size. Two belts, the motor brake and this brake hold the load.',
        ),
    ]
    for n, (s, k) in enumerate((('-1', -1), ('1', 1))):
        X = lambda a, b: ([abs(b - a), 0, 0], 1000 + k * (a + b) / 2)

        def box(i, name, xa, xb, y0, y1, z0, z1, mat, gr='cart', to=(), **kw):
            return dict(
                id=f'A{38 + 12 * n + i}',
                name=name,
                size=[round(xb - xa, 2), round(y1 - y0, 2), round(z1 - z0, 2)],
                centre=[1000 + k * (xa + xb) / 2, (y0 + y1) / 2, (z0 + z1) / 2],
                material=mat,
                group=gr,
                to=list(to),
                why=CR,
                **kw,
            )

        out += [
            box(0, f'Bearing cheek{s} outer', 362, 374, 2370, 2466, 3012, 3093, 'aluminium', to=['Head beam'], axis=2),
            box(1, f'Bearing cheek{s} inner', 306, 318, 2370, 2466, 3012, 3093, 'aluminium', to=['Head beam'], axis=2),
            box(
                2,
                f'Line shaft{s}',
                100,
                374,
                AXY - 7.5,
                AXY + 7.5,
                AXZ - 7.5,
                AXZ + 7.5,
                'steel',
                shape='x',
                product_g=380.0,
            ),
            box(
                3,
                f'Lift pulley{s}',
                322,
                358,
                AXY - 18,
                AXY + 18,
                AXZ - 18,
                AXZ + 18,
                'bought',
                family='toothed pulley',
            ),
            box(
                4, f'Belt back strand{s}', 327.5, 352.5, AXY + 14, AXY + 17.8, 584, AXZ, 'bought', family='toothed belt'
            ),
            box(5, f'Idler pulley{s}', 322, 358, AXY - 18, AXY + 18, 566, 602, 'bought', family='toothed pulley'),
            box(
                6,
                f'Idler cheek{s} outer',
                361,
                371,
                2424,
                2458,
                564,
                598,
                'aluminium',
                to=[f'truck body {1 if k < 0 else 2}'],
                axis=2,
            ),
            box(
                7,
                f'Idler cheek{s} inner',
                309,
                319,
                2424,
                2458,
                564,
                598,
                'aluminium',
                to=[f'truck body {1 if k < 0 else 2}'],
                axis=2,
            ),
            box(
                8,
                f'Mast rail{s}',
                295,
                310,
                2364.5,
                2379.5,
                596,
                2696,
                'bought',
                to=[f'mast{s}'],
                axis=0,
                family='profile rail',
            ),
            box(
                9,
                f'Lift carriages{s}',
                282,
                295,
                2355,
                2389,
                650,
                790,
                'bought',
                'lift',
                to=[f'guided catch{s}'],
                axis=0,
                family='profile rail',
            ),
            box(10, f'Belt clamp{s}', 240, 356, 2460.5, 2472.5, 602, 642, 'aluminium', 'lift'),
            box(
                11,
                f'Clamp packer{s}',
                240,
                292,
                2452,
                2460.5,
                602,
                642,
                'aluminium',
                'lift',
                to=['crosshead', f'Belt clamp{s}'],
                axis=1,
            ),
        ]
    return out


CRANE = crane()
SP = 'Blade and spine are one steel bar 40x14 now, with a groove for the belt in its lower side.'
DROP.setdefault('N01', []).append((r'^(spine|tip beam)-?1', SP))
PRE = {
    'N01': (
        [
            ('blade-1', [910.0, 2026.0, 718.0], [950.0, 2742.5, 732.0]),
            ('blade1', [1050.0, 2074.0, 718.0], [1090.0, 2742.5, 732.0]),
        ],
        [('blade-1', 'load shoe-1'), ('blade1', 'load shoe1')],
        SP,
    )
}  # new outline before anything is cut, and new neighbours
ADD = {
    'N08': [
        dict(
            id='A9',
            name='theta drive',
            size=[22, 24, 39],
            centre=[1000, 2343.75, 680.5],
            material='bought',
            group='z',
            to=['Z servo', 'vacuum tip'],
            why=TH,
        )
    ],
    'N20': [
        dict(
            id='A1',
            name='Suction pipe',
            size=[44, 40, 266],
            centre=[1000, 2146, 605],
            material='acetal',
            group='fixed',
            to=['Scoop', 'Elevator foot', 'Front curb'],
            why=SU,
        )
    ],
    'N09': [
        dict(
            id='A1',
            name='Lift frame',
            size=[248, 540, 14],
            centre=[1000, 2349, 503],
            material='aluminium',
            group='lift',
            to=['Linear motor trackL', 'Linear motor trackR'],
            why=LF,
        ),
        dict(
            id='A2',
            name='Fork post',
            size=[20, 29, 42],
            centre=[1090, 2566.5, 557],
            material='aluminium',
            group='slide',
            to=['BladeR'],
            axis=2,
            why='The right blade hung 42 mm above its carriage with nothing between them.',
        ),
    ],
    'N18': [
        dict(
            id='A1',
            name='Door hanger inner',
            size=[80, 12, 40],
            centre=[1728, 2218, 808],
            material='aluminium',
            group='inner',
            to=['Door inner'],
            why='The tunnel wall stands between the door and its lift, and the study left the coupling open. This hanger rises from the top edge of the door through the ceiling slot to the lift carriage outside the wall.',
        ),
        dict(
            id='A2',
            name='Door hanger outer',
            size=[80, 12, 40],
            centre=[1728, 2818, 808],
            material='aluminium',
            group='outer',
            to=['Door outer'],
            why='The tunnel wall stands between the door and its lift, and the study left the coupling open. This hanger rises from the top edge of the door through the ceiling slot to the lift carriage outside the wall.',
        ),
    ],
    'N19': [
        dict(
            id='A9',
            name='Label head plate',
            size=[102, 8, 42],
            centre=[919, 2317.5, 827],
            material='aluminium',
            group='seal',
            to=['Peel and print cassette'],
            axis=1,
            why='Arm from the stage beside the tote to the label head, past the corner camera.',
        )
    ],
    'N16': [
        *[
            dict(
                id=f'A{20 + 2 * i + n}',
                name=f'Column {w} {s}',
                size=[10, dy, 200],
                centre=[1000 + k * x, y, 567],
                material='aluminium',
                group='fixed',
                to=[],
                why='The printing bridge hangs 0.25 m in front of two slim columns that stand on a 7 mm plate. Welded on, takes the bending moment.',
            )
            for i, (s, k) in enumerate((('L', -1), ('R', 1)))
            for n, (w, x, y, dy) in enumerate((('plate', 383, 2576, 130), ('rib', 360, 2546.25, 70)))
        ],
        dict(
            id='A2',
            name='Turn plate',
            size=[320, 540, 8],
            centre=[1000, 2347.2, 504],
            material='aluminium',
            group='turn',
            to=[],
            why=LW,
        ),
        dict(
            id='A3',
            name='Lift plate',
            size=[230, 540, 14],
            centre=[1000, 2347.2, 518],
            material='aluminium',
            group='lift',
            to=['Y linear motor L', 'Y linear motor R', 'Backup jack'],
            why=LW,
        ),
        *[
            dict(
                id=f'A{4 + i}',
                name=f'Lift stage {s}',
                size=[36, 100, 100],
                centre=[x, 2346.2, 558],
                material='bought',
                group='turn',
                to=['Turn plate'],
                family='vertical linear stage',
                why=LW,
            )
            for i, (s, x) in enumerate((('L', 860), ('R', 1140)))
        ],
        dict(
            id='A6',
            name='Backup jack well',
            size=[98, 82, 13],
            centre=[1000, 2346.2, 518.5],
            material='aluminium',
            group='lift',
            to=['Backup jack'],
            why='The jack is 37 mm high, so that its wedge can raise the pins 24 mm. Its lower part hangs through a window in the lift plate.',
        ),
        dict(
            id='A1',
            name='Fork tie',
            size=[220, 28, 12],
            centre=[1000, 2600, 584],
            material='aluminium',
            group='fork',
            to=['Encoder shoe L', 'Encoder shoe R'],
            why='The two forks were joined only by the tray they carry. Tied together, one drive moves both, and the left side has no room for a second motor.',
        ),
    ],
    'A-Regrip-cradle': [
        dict(
            id='A1',
            name='Hook beam',
            size=[20, 152, 16],
            centre=[1000, 2148.5, 674],
            material='aluminium',
            group='head',
            to=['Quarter stop rotary drive'],
            axis=2,
            why=HK,
        ),
        dict(
            id='A2',
            name='Hook rail',
            size=[9, 152, 6.5],
            centre=[1000, 2148.5, 662.75],
            material='bought',
            group='head',
            to=['Hook beam'],
            family='profile rail',
            why=HK,
        ),
        *[
            dict(
                id=f'A{3 + i}',
                name=f'Hook carriage{s}',
                size=[20, 28.9, 3.5],
                centre=[1000, y, 657.75],
                material='bought',
                group=f'hook{s}',
                to=[f'hook{s}'],
                family='profile rail',
                why=HK,
            )
            for i, (s, y) in enumerate((('-1', 2088), ('1', 2209)))
        ],
        *[
            dict(
                id=f'A{5 + i}',
                name=f'Hook actuator{s}',
                size=[15, 82, 18],
                centre=[x, y, 670],
                material='bought',
                group='head',
                to=['Hook beam'],
                axis=0,
                family='micro linear actuator',
                why=HK,
            )
            for i, (s, x, y) in enumerate((('-1', 982.5, 2151), ('1', 1017.5, 2146)))
        ],
        *[
            dict(
                id=f'A{7 + i}',
                name=f'Hook tab{s}',
                size=[14, 8, 19],
                centre=[x, y, 665.5],
                material='aluminium',
                group=f'hook{s}',
                to=[f'hook{s}'],
                why=HK,
            )
            for i, (s, x, y) in enumerate((('-1', 983, 2084), ('1', 1017, 2213)))
        ],
        *[
            dict(
                id=f'A{9 + i}',
                name=f'Probe arm{s}',
                size=[24, 10, 6],
                centre=[1022, y, 679],
                material='aluminium',
                group='head',
                to=['Hook beam', f'hook{s} probe'],
                why='Held the probe on the block that is gone.',
            )
            for i, (s, y) in enumerate((('-1', 2082.5), ('1', 2214.5)))
        ],
    ],
    'N05': [
        dict(
            id='A1',
            name='Feed slide',
            size=[150, 102, 4],
            centre=[1780, 2261, 598],
            material='aluminium',
            group='N05r0',
            to=['Y servo way'],
            why=NF,
        )
    ]
    + [
        dict(
            id=f'A{i + 2}',
            name=f'Feed carriage {i + 1}',
            size=[28.9, 20, 3.5],
            centre=[x, 2240, 601.75],
            material='bought',
            group='N05r0',
            to=['Feed slide'],
            family='profile rail',
            why=NF,
        )
        for i, x in enumerate((1725, 1775))
    ]
    + [
        dict(
            id='A4',
            name='Feed rail',
            size=[390, 9, 6.5],
            centre=[1900, 2240, 606.75],
            material='bought',
            group='N05r5',
            to=['Feed ram'],
            family='profile rail',
            why=NF,
        ),
        dict(
            id='A5',
            name='Feed ram',
            size=[390, 30, 10],
            centre=[1900, 2240, 615],
            material='aluminium',
            group='N05r5',
            to=['comb'],
            why=NF,
        ),
        dict(
            id='A6',
            name='Feed rack',
            size=[390, 12, 10],
            centre=[1900, 2261, 615],
            material='bought',
            group='N05r5',
            to=['Feed ram'],
            family='gear rack',
            why=NF,
        ),
        dict(
            id='A7',
            name='Feed post',
            size=[40, 12, 24],
            centre=[1822, 2304, 612],
            material='aluminium',
            group='N05r0',
            to=['Feed slide'],
            why=NF,
        ),
        dict(
            id='A8',
            name='Feed motor plate',
            size=[60, 60, 8],
            centre=[1822, 2281, 628],
            material='aluminium',
            group='N05r0',
            to=['Feed post'],
            why=NF,
        ),
        dict(
            id='A9',
            name='Feed servo',
            size=[42, 42, 174],
            centre=[1822, 2276, 719],
            material='bought',
            group='N05r0',
            to=['Feed motor plate'],
            family='servo motor with gearbox',
            why=NF,
        ),
        dict(
            id='A10',
            name='code reader',
            size=[14, 14, 20],
            centre=[1685, 2340, 592],
            material='bought',
            group='fixed',
            to=['web1'],
            why=CR,
        ),
    ],
    'N01': [
        dict(
            id=f'A{i + 1}',
            name=f'Floor rail {i + 1}',
            size=[1210, 23, 5.5],
            centre=[1000, y, 472.75],
            material='bought',
            group='fixed',
            to=[f'Rail bar {i + 1}'],
            family='profile rail',
            why=WN,
        )
        for i, y in enumerate((2072.5, 2672.5))
    ]
    + [
        dict(
            id=f'A{i + 17}',
            name=f'Rail bar {i + 1}',
            size=[1210, 40, 10],
            centre=[1000, y, 465],
            material='steel',
            group='fixed',
            to=['Sole plate'],
            why='Lifts the 40 mm high carriage of the size 25 rail to the truck.',
        )
        for i, y in enumerate((2072.5, 2672.5))
    ]
    + [
        dict(
            id='A3',
            name='Travel rack',
            size=[1005.3, 24, 24],
            centre=[1000, 2574.0, 472],  # pitch line 22 mm over the back, 25.1 mm beside the axis of the pinion
            material='bought',
            group='fixed',
            to=['Sole plate'],
            family='gear rack',
            why=WN,
        ),
        dict(
            id='A4',
            name='Stop lug',
            size=[30, 60, 32],
            centre=[1000, 2372.5, 494],
            material='steel',
            group='cart',
            to=['truck body 1'],
            why=WN,
        ),
        dict(
            id='A19',
            name='Travel pinion',
            size=[50, 48, 104],
            centre=[1210, 2609.1, 512],
            material='bought',
            group='cart',
            to=[],
            family='gear pinion',
            why=WN,
        ),
        dict(
            id='A20',
            name='Fork drive plate',
            size=[100, 100, 10],
            centre=[1000, 2372.5, 701],
            material='aluminium',
            group='fork',
            to=['fork drive'],
            why='The belt drive had no motor of its own and stood on the wrong side of a sliding joint.',
        ),
    ]
    + CRANE
    + [
        v
        for s, x in (('-1', 819.0), ('1', 1181.0))
        for k in ((1 if s == '1' else -1),)
        for v in (
            dict(
                id=f'A{25 + 2 * k}',
                name=f'Jaw rail{s}',
                size=[172, 12, 8],
                centre=[x, 2372.5, 646],
                material='bought',
                group='lift',
                to=['crosshead'],
                family='profile rail',
                why='The six-stage telescopic jaw slide is not sold by anyone and had no motor. One arm on a 12 mm rail gives the same 122 mm.',
            ),
            dict(
                id=f'A{26 + 2 * k}',
                name=f'Jaw carriage{s}',
                size=[45.4, 27, 5],
                centre=[1000 + 244 * k, 2372.5, 652.5],
                material='bought',
                group=f'jaw{s}',
                to=[],
                family='profile rail',
                why='The six-stage telescopic jaw slide is not sold by anyone and had no motor. One arm on a 12 mm rail gives the same 122 mm.',
            ),
            dict(
                id=f'A{31 + 2 * k}',
                name=f'Jaw arm foot{s}',
                size=[45, 46, 8],
                centre=[1000 + 244 * k, 2382, 659],
                material='aluminium',
                group=f'jaw{s}',
                to=[f'Jaw carriage{s}'],
                why='The six-stage telescopic jaw slide is not sold by anyone and had no motor. One arm on a 12 mm rail gives the same 122 mm.',
            ),
            dict(
                id=f'A{32 + 2 * k}',
                name=f'Jaw arm{s}',
                size=[12, 60, 79],
                centre=[1000 + 248 * k, 2372.5, 702.5],
                material='aluminium',
                group=f'jaw{s}',
                to=[f'Jaw arm foot{s}'],
                why='The six-stage telescopic jaw slide is not sold by anyone and had no motor. One arm on a 12 mm rail gives the same 122 mm.',
            ),
        )
    ]
    + [
        dict(
            id=f'A{i + 5}',
            name=f'Travel stop {i + 1}',
            size=[40, 60, 36],
            centre=[x, 2372.5, 478],
            material='steel',
            group='fixed',
            to=['Sole plate'],
            why=WN,
        )
        for i, x in enumerate((718, 1282))
    ]
    + [
        dict(
            id=f'A{i + 7}',
            name=f'Floor packer {i + 1}',
            size=[80, 60, 50],
            centre=[x, y, 425],
            material='aluminium',
            group='fixed',
            to=['Sole plate'],
            why='Carries the rail between the two dock bars, so the 10 mm plate does not bend.',
        )
        for i, (x, y) in enumerate((x, y) for y in (2072.5, 2672.5) for x in (446, 816, 1006, 1196, 1566))
    ],
    'A-Lead-comb': [
        dict(
            id='A1',
            name='Electric gripper L',
            size=[35, 32, 80],
            centre=[910, 2261, 648],
            material='bought',
            group='head',
            to=[],
            why=G1,
            family='electric gripper',
        ),
        dict(
            id='A2',
            name='Electric gripper R',
            size=[35, 32, 80],
            centre=[1090, 2261, 648],
            material='bought',
            group='head',
            to=[],
            why=G1,
            family='electric gripper',
        ),
    ],
    'E-Harness': [
        dict(
            id='A1',
            name='Electric gripper L',
            size=[35, 32, 80],
            centre=[910, 2292.5, 648],
            material='bought',
            group='head',
            to=[],
            why=G1,
            family='electric gripper',
        ),
        dict(
            id='A2',
            name='Electric gripper R',
            size=[35, 32, 80],
            centre=[1090, 2292.5, 648],
            material='bought',
            group='head',
            to=[],
            why=G1,
            family='electric gripper',
        ),
    ],
    'H-Polymer': [
        dict(
            id='A1',
            name='Shutter hoist motor',
            size=[60, 40, 40],
            centre=[1070, 1988, 838],
            material='bought',
            group='fixed',
            to=['lid body 3'],
            family='braked gearmotor with tape drum',
            why='The 230 mm shutter lift had no drive. A worm gearmotor winds a steel tape. The shutter stays where it is if power is lost.',
        ),
        dict(
            id='A2',
            name='Shutter tape drum',
            size=[40, 24, 24],
            centre=[1020, 1974, 846],
            material='bought',
            group='fixed',
            to=[],
            family='braked gearmotor with tape drum',
            why='Part of the shutter hoist.',
        ),
        dict(
            id='A3',
            name='Shutter tape clamp',
            size=[40, 2, 15],
            centre=[1020, 1963, 590.5],
            material='steel',
            group='door',
            to=['shutter'],
            axis=1,
            why='Fixes the hoist tape to the shutter.',
        ),
    ],
    'H-Form-press': [
        dict(
            id='A1',
            name='Laser bracket',
            size=[36, 12, 20],
            centre=[985, 2361, 613],
            material='aluminium',
            group='pick',
            to=['Thickness laser'],
            axis=1,
            why='The laser head sat 1 mm clear of the platen with no fixing.',
        ),
        dict(
            id='A2',
            name='Laser bracket foot',
            size=[20, 10, 20],
            centre=[977, 2372, 613],
            material='aluminium',
            group='pick',
            to=['Vacuum platen'],
            axis=2,
            why='Second screw position for the laser bracket.',
        ),
    ],
    'H-Mill-drill': [
        dict(
            id='A1',
            name='Drill spindle housing',
            size=[40, 40, 33],
            centre=[1000, 2240, 656.5],
            material='aluminium',
            group='quill',
            to=['Spring draw spindle'],
            why='No 40 mm spindle with a drawbar is sold for this torque. Two 7001 bearings carry a 12 mm ER11 collet shaft, turned by an ordinary servo.',
        )
    ],
    'N13': [
        dict(
            id='A1',
            name='Index actuator',
            size=[56, 20, 40],
            centre=[672, 2165, 545],
            material='bought',
            group='fixed',
            to=['Index pillar'],
            axis=0,
            family='micro linear actuator',
            why='The 20 mm index stop had no drive.',
        )
    ],
    'N17': [
        dict(
            id='A1',
            name='Outer leaf winch',
            size=[120, 38, 34],
            centre=[668, 2150, 818],
            material='bought',
            group='fixed',
            to=['Roof body 1'],
            family='braked gearmotor with tape drum',
            why='The telescopic screens had no drive. One worm geared winch each, the screens stay where they are if power is lost.',
        ),
        dict(
            id='A2',
            name='Inner leaf winch',
            size=[120, 38, 34],
            centre=[1332, 2150, 818],
            material='bought',
            group='fixed',
            to=['Roof body 1'],
            family='braked gearmotor with tape drum',
            why='The telescopic screens had no drive. One worm geared winch each, the screens stay where they are if power is lost.',
        ),
    ],
    'N11': [
        dict(
            id='A1',
            name='Belt carrier plate',
            size=[236, 130, 12],
            centre=[1000, 2217.5, 546],
            material='aluminium',
            group='tray',
            to=['Carrier riser 1', 'Carrier riser 2', 'Carrier riser 3', 'Carrier riser 4'],
            why='The tray floated 36 mm above the belts that move it.',
        )
    ]
    + [
        dict(
            id=f'A{i + 2}',
            name=f'Carrier riser {i + 1}',
            size=[20, 20, 24],
            centre=[x, y, 564],
            material='aluminium',
            group='tray',
            to=['fixture'],
            why='The tray floated 36 mm above the belts that move it.',
        )
        for i, (x, y) in enumerate(((915, 2165), (1085, 2165), (915, 2270), (1085, 2270)))
    ],
    'C-Receiver-adapter': [
        dict(
            id='A1',
            name='Contact board 0',
            size=[84, 8, 1],
            centre=[1000, 2258, 600.5],
            material='pcb',
            group='feed',
            to=['socket0'],
        ),
        dict(
            id='A2',
            name='Contact board 1',
            size=[84, 8, 1],
            centre=[1000, 2298, 600.5],
            material='pcb',
            group='feed',
            to=['socket1'],
        ),
    ],
}
KINDS = {
    'Welded on.': 'same unit',
    'Belt on its pulley.': 'same unit',
    'Turned 14 mm end in the pulley.': 'spinX',
    'Ground pin of the idler in its cheek.': 'spinX',
    'Turntable under the rotary drive.': 'spinZ',
    'Carriage on its rail along y.': 'slideY',
    'Carriage on its rail along z.': 'slideZ',
    'Rod of the small actuator along y.': 'slideY',
    'Roller bearing.': 'bearing seat',
    'Probe seat.': 'probe seat',
    'Rod of the purchased actuator.': 'slideZ',
    'Moulded as one pad.': 'same unit',
    'Relieved locating pin with an 8 mm shank.': 'shank 8x16',
    'Fingers ride in the purchased gripper.': 'same unit',
    'Pinion on the gearbox shaft.': 'same unit',
    'Nut of the jaw screw.': 'slideX',
    'Carriage on its rail.': 'slideX',
    'Brake rotor on the shaft.': 'spinX',
    'ER11 collet of the spindle shaft.': 'spinZ',
    'Pin of the purchased spring plunger.': 'same unit',
    'Drum on the hoist motor shaft.': 'same unit',
    'Purchased M6 spring plunger body with load pin.': 'thread 6x12',
    'Turned 8 mm end in the hollow gearbox shaft.': 'hollow 8x16',
    'Heat break of the nozzle, M7 in the barrel.': 'thread 7x19',
}
LINK = (
    [
        ('C-Passive-scanner', 'BladeL', 'Tie', 'Welded on.'),
        ('E-Conversion', 'Rear wing', 'Rear seat', 'Moulded as one pad.'),
        *[
            v
            for s, b in (('L', 'Skid body 1'), ('R', 'Skid body 2'))
            for w in ('plate', 'rib')
            for v in (
                ('N16', f'Column {w} {s}', f'Rear column {s}', 'Welded on.'),
                ('N16', f'Column {w} {s}', b, 'Welded on.'),
            )
        ],
        *[
            ('N15', f'guide{s}', 'box boom', 'The guides hung from the bought lift. They are screwed to the boom now.')
            for s in ('-1', '1')
        ],
        *[
            v
            for s in ('-1', '1')
            for v in (
                ('N01', f'Line shaft{s}', f'Bearing cheek{s} outer', 'Roller bearing.'),
                ('N01', f'Line shaft{s}', f'Bearing cheek{s} inner', 'Roller bearing.'),
                ('N01', f'Line shaft{s}', f'Lift pulley{s}', 'Turned 14 mm end in the pulley.'),
                ('N01', f'belt column{s}', f'Lift pulley{s}', 'Belt on its pulley.'),
                ('N01', f'Belt back strand{s}', f'Lift pulley{s}', 'Belt on its pulley.'),
                ('N01', f'Belt back strand{s}', f'Idler pulley{s}', 'Belt on its pulley.'),
                ('N01', f'Idler pulley{s}', f'Idler cheek{s} outer', 'Ground pin of the idler in its cheek.'),
                ('N01', f'Lift carriages{s}', f'Mast rail{s}', 'Carriage on its rail along z.'),
                ('N01', f'crosshead', f'guided catch{s}', 'The guide plate carries the crosshead.'),
            )
        ],
        *[
            ('N09', f'Servo wedge lift{s}', f'Lift frame body {n}', 'Carriage on its rail along z.')
            for n, s in ((1, 'L'), (2, 'R'))
        ],
        ('N16', 'Turn plate', 'Theta table', 'Turntable under the rotary drive.'),
        ('N16', 'Lift stage L', 'Lift plate body 1', 'Carriage on its rail along z.'),
        ('N16', 'Lift stage R', 'Lift plate body 2', 'Carriage on its rail along z.'),
        ('A-Regrip-cradle', 'Hook beam', 'Quarter stop rotary drive', 'Turntable under the rotary drive.'),
        *[
            v
            for s in ('-1', '1')
            for v in (
                ('A-Regrip-cradle', f'Hook carriage{s}', 'Hook rail', 'Carriage on its rail along y.'),
                ('A-Regrip-cradle', f'Hook tab{s}', f'Hook actuator{s}', 'Rod of the small actuator along y.'),
            )
        ],
        ('N05', 'Feed carriage 1', 'Feed rail', 'Carriage on its rail.'),
        ('N05', 'Feed carriage 2', 'Feed rail', 'Carriage on its rail.'),
        ('N01', 'Travel pinion', 'travel servo', 'Pinion on the gearbox shaft.'),
        ('N01', 'travel servo', 'truck body 1', 'The travel motor stands on the truck.'),
        ('N01', 'Second lift brake', 'Line shaft-1', 'Brake rotor on the shaft.'),
        ('N01', 'Fork drive plate', 'load shoe-1', 'The belt drive rides with the forks.'),
        ('N01', 'Fork drive plate', 'load shoe1', 'The belt drive rides with the forks.'),
        ('H-Mill-drill', 'Drill', 'Drill spindle housing', 'ER11 collet of the spindle shaft.'),
    ]
    + [
        v
        for s in ('-1', '1')
        for v in (
            ('N01', f'Jaw carriage{s}', f'Jaw rail{s}', 'Carriage on its rail.'),
            ('N01', f'Jaw arm foot{s}', f'jaw drive{s}', 'Nut of the jaw screw.'),
            ('N01', f'grip{s}', f'Jaw arm{s}', 'The grip pad had lost its slide.'),
        )
    ]
    + [
        ('A-Lead-comb', '-1 plunger', '-1 load cell spring sleeve wall 1', 'Pin of the purchased spring plunger.'),
        ('A-Lead-comb', '1 plunger', '1 load cell spring sleeve wall 1', 'Pin of the purchased spring plunger.'),
        ('H-Polymer', 'Shutter tape drum', 'Shutter hoist motor', 'Drum on the hoist motor shaft.'),
        ('H-Polymer', 'heater', 'sliding barrel', 'Heat break of the nozzle, M7 in the barrel.'),
        ('H-Polymer', 'nozzle', 'heater', 'Long nozzle, M6 in the block, tightened against the heat break.'),
        ('H-Polymer', 'IR and profile', 'sliding barrel', IRP),
        ('C-Receiver-adapter', 'spring00', 'guide0 web 1', 'Probe seat.'),
        ('C-Receiver-adapter', 'spring10', 'guide1 web 1', 'Probe seat.'),
    ]
    + [
        (m, f'({i}, {j}){t}', f"Electric gripper {'L' if i < 0 else 'R'}", 'Fingers ride in the purchased gripper.')
        for m, t in (('A-Lead-comb', ' locking gripper'), ('E-Harness', 'force jaw'))
        for i in (-1, 1)
        for j in (-1, 1)
    ]
    + [
        ('H-Form-press', 'Laser bracket', 'Laser bracket foot', 'One milled bracket.'),
        (
            'H-Form-press',
            'Laser bracket',
            'Vacuum platen',
            'The laser head sat 1 mm clear of the platen with no fixing.',
        ),
        ('H-Datum-fixture', 'Guided quill', 'Brake ram wall 1', 'Rod of the purchased actuator.'),
        ('S-Service-cassette', 'Ram', 'BrakeLift wall 1', 'Rod of the purchased actuator.'),
        ('S-Service-cassette', 'PlugStem', 'PlugDrive wall 1', 'Rod of the purchased actuator.'),
        ('N04', 'short lip', 'short shoe', 'Moulded as one pad.'),
        ('H-Datum-fixture', 'Relieved', 'Pin pedestal1', 'Relieved locating pin with an 8 mm shank.'),
        ('N12', 'Link', 'LWorm', 'Turned 8 mm end in the hollow gearbox shaft.'),
        ('N12', 'Link', 'RWorm', 'Turned 8 mm end in the hollow gearbox shaft.'),
        ('N12', 'Input', 'RWorm', 'Turned 8 mm end in the hollow gearbox shaft.'),
        (
            'A-Lead-comb',
            '-1 load cell spring sleeve wall 1',
            'comb backplate web 0',
            'Purchased M6 spring plunger body with load pin.',
        ),
        (
            'A-Lead-comb',
            '1 load cell spring sleeve wall 1',
            'comb backplate web 4',
            'Purchased M6 spring plunger body with load pin.',
        ),
        ('A-Regrip-cradle', 'nest-11', 'Dock screwnest-1', 'Second nest jaw had no fixing to its screw.'),
        ('A-Regrip-cradle', 'nest11', 'Dock screwnest1', 'Second nest jaw had no fixing to its screw.'),
        ('C-Offline-controls', 'Z truck', 'Braked vertical guide', 'The reader head was not attached to its lift.'),
        ('E-Metrology', 'gauge spine', 'boom', 'The laser gauge frame was not attached to the boom.'),
        (
            'E-Metrology',
            'lower centre and braked bearings',
            'Land 22 lower centre and braked bearings',
            'The lower bearing only rested on its post.',
        ),
        (
            'E-Rotary',
            'braked bearing cassette',
            'Land 17 braked bearing cassette',
            'The bearing only rested on its post.',
        ),
        ('E-Metrology', 'live centre tip', 'hollow servo', 'Tip had no seat in the spindle.'),
        ('E-Winder', 'Clip actuator', 'Lower cheek', 'Clip actuator had no fixing.'),
        ('H-Assembly-jig', 'keyed splice', 'magnetic holder-25', 'Splice plate had no fixing.'),
        ('H-Assembly-jig', 'keyed splice', 'magnetic holder25', 'Splice plate had no fixing.'),
        ('N15', 'lift ram', 'lift drive', 'The lift head was guided but not driven.'),
        ('N17', 'Intermediate lift shoe', 'Guided lift', 'The pickup head was not attached to its lift.'),
        ('C-Dry-pattern-bench', 'drive journal-100', 'journal wall-110', 'Roller bearing.'),
        ('C-Dry-pattern-bench', 'drive journal80', 'journal wall100', 'Roller bearing.'),
        ('C-Dry-pattern-bench', 'preload journal-100', 'journal wall-110', 'Roller bearing.'),
        ('C-Dry-pattern-bench', 'preload journal80', 'journal wall100', 'Roller bearing.'),
    ]
    + [('C-Forge-verification', f'spring {i}', f'socket plate web {i}', 'Probe seat.') for i in range(8)]
    + [
        ('C-Passive-scanner', f'Contact{i}{s}', w, 'Probe seat.')
        for i in range(5)
        for s, w in (('L', 'Guide web 1'), ('R', 'Guide web 5'))
    ]
)  # machine, name a, name b, reason: load paths the study never had
RD = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))


def motion(m, parts, at, lock):
    """Unique poses as group offsets, and the largest relative movement between every pair of groups."""
    r = trace.run(m)
    jumps = set()
    seq = [(s['move'], i == 0) for t in r['traces'].values() for i, s in enumerate(x for x in t if 'move' in x)]
    groups = sorted({p.get('group') or 'fixed' for p in parts})
    poses = []
    seen = {}
    rot = {}
    last = None
    moves = set()
    for s, new in seq:
        o = {
            g: [round(float(v), 3) for v in s[g][:3]]
            for g in groups
            if g in s and any(abs(float(v)) > 1e-9 for v in s[g][:3])
        }
        for g, (k, v) in lock.items():
            o[g] = [v if i == k else x for i, x in enumerate(o.get(g, [0, 0, 0]))]
        for g in groups:
            if g in s and len(s[g]) > 7 and abs(float(s[g][4])) > 1e-9:
                rot[g] = [
                    'xyz'.find(s[g][3]),
                    [round(float(v) + w, 3) for v, w in zip(s[g][5:8], at)],
                ]  # dx dy dz axis degrees centre
        k = json.dumps(o, sort_keys=True)
        if k not in seen:
            seen[k] = len(poses)
            poses.append(o)
        (jumps if new and last is not None else moves).add((seen[k] if last is None else last, seen[k]))
        last = seen[k]
    nxt = C.defaultdict(set)
    [nxt[i].add(j) for i, j in moves]
    jumped = 0
    for i, j in (
        sorted(jumps) if not r.get('separate') else ()
    ):  # from the end of one recorded job to the start of the next: the machine goes back along recorded moves, so a straight jump counts only where there is no such way
        ok, todo = {i}, [i]
        while todo:
            for b in nxt[todo.pop()] - ok:
                ok.add(b)
                todo.append(b)
        if j not in ok:
            moves.add((i, j))
            jumped += 1
    rel = {}
    z = [0, 0, 0]
    first = poses[0] if poses else {}
    for i, g in enumerate(groups):
        for h in groups[i + 1 :]:
            v = [0, 0, 0]
            for o in poses:
                for c in range(3):
                    v[c] = max(v[c], abs((o.get(g, z)[c] - o.get(h, z)[c]) - (first.get(g, z)[c] - first.get(h, z)[c])))
            q = max(v)
            if q > 0.05:
                rel[f'{g}|{h}'] = [round(x, 3) for x in v]
            elif (g in rot) != (h in rot) or (g in rot and rot[g] != rot[h]):
                rel[f'{g}|{h}'] = 'rotates'
    return poses, rel, sorted(moves), rot


def main():
    src = json.loads((F / 'R3/keyed.json').read_text())
    log = []
    for m, L in watches.drawn(src).items():  # eyes of the monitoring duties, inputs/watches.csv
        ADD.setdefault(m, []).extend(L)
    for m, q in src.items():
        P = q['parts']
        r = {p[0]: p for p in trace.run(m)['parts']}
        d = C.Counter(
            tuple(round(p['centre'][i] - (r[p['name']][2 + i] + r[p['name']][5 + i] / 2), 1) for i in range(3))
            for p in P
            if p['name'] in r and r[p['name']][1] == 'box'
        )
        q['frame_match'] = round(d.most_common(1)[0][1] / max(1, sum(d.values())), 3)
        if m in DROP:
            for pat, why in DROP[m]:
                gone = {p['id']: p['name'] for p in P if re.match(pat, p['name'])}
                assert gone, (m, pat)
                P[:] = [p for p in P if p['id'] not in gone]
                q['links'] = [l for l in q['links'] if not set(gone) & set(l['parts'])]
                log += [dict(machine=m, part=n, change='removed', reason=why) for n in dict.fromkeys(gone.values())]
        for pn, lo_, hi_ in PRE.get(m, ((), (), ''))[0]:
            p = next(p for p in P if p['name'] == pn)
            p['size'] = [round(b - a, 3) for a, b in zip(lo_, hi_)]
            p['centre'] = [(a + b) / 2 for a, b in zip(lo_, hi_)]
            log.append(dict(machine=m, part=pn, change='new outline', reason=PRE[m][2]))
        for a, b in PRE.get(m, ((), (), ''))[1]:
            ia, ib = (next(p['id'] for p in P if p['name'] == n) for n in (a, b))
            q['links'].append(dict(parts=[ia, ib], kind='rebated flange', key=f'{m}-L{ia}-{ib}', axis=2))
        for pn, (x0, x1), (y0, y1) in POCKET.get(m, []):
            p = next(p for p in P if p['name'] == pn)
            lo = [c - s / 2 for c, s in zip(p['centre'], p['size'])]
            hi = [c + s / 2 for c, s in zip(p['centre'], p['size'])]
            mid = p['centre'][0]
            new = []

            def piece(tag, xa, xb, ya, yb):
                new.append(
                    dict(
                        p,
                        id=f"{p['id']}{tag.replace(' ', '')}",
                        name=f'{pn} web {tag}',
                        size=[round(xb - xa, 3), round(yb - ya, 3), p['size'][2]],
                        centre=[(xa + xb) / 2, (ya + yb) / 2, p['centre'][2]],
                        material='aluminium',
                        product_g=round((xb - xa) * (yb - ya) * p['size'][2] * 2.7e-3, 2),
                    )
                )

            L, R = (x0, x1), (2 * mid - x1, 2 * mid - x0)
            piece('0', lo[0], L[0], lo[1], hi[1])
            piece('1 L', *L, lo[1], y0)
            piece('2 L', *L, y1, hi[1])
            piece('3', L[1], R[0], lo[1], hi[1])
            piece('1 R', *R, lo[1], y0)
            piece('2 R', *R, y1, hi[1])
            piece('4', R[1], hi[0], lo[1], hi[1])
            P.remove(p)
            P += new
            ln = []
            for l in q['links']:
                if p['id'] not in l['parts']:
                    ln.append(l)
                    continue
                o = (
                    next(x for x in P if x['id'] == [i for i in l['parts'] if i != p['id']][0])
                    if [i for i in l['parts'] if i != p['id']][0] in {x['id'] for x in P}
                    else None
                )
                if o is None:
                    continue
                best = max(
                    new,
                    key=lambda w: math.prod(
                        max(
                            0.01,
                            min(w['centre'][i] + w['size'][i] / 2, o['centre'][i] + o['size'][i] / 2)
                            - max(w['centre'][i] - w['size'][i] / 2, o['centre'][i] - o['size'][i] / 2)
                            + 1,
                        )
                        for i in range(3)
                    ),
                )
                ln.append(dict(l, parts=[best['id'], o['id']]))
            for u, v in (
                ('0', '1 L'),
                ('0', '2 L'),
                ('3', '1 L'),
                ('3', '2 L'),
                ('3', '1 R'),
                ('3', '2 R'),
                ('4', '1 R'),
                ('4', '2 R'),
            ):
                iu, iv = (f"{p['id']}{t.replace(' ', '')}" for t in (u, v))
                ln.append(dict(parts=[iu, iv], kind='rebated flange', key=f'{m}-L{iu}-{iv}', axis=None))
            q['links'] = ln
            log.append(dict(machine=m, part=pn, change='pockets cut', reason=G1))

        def recess(
            pn, cl, ch, why, order=(0, 1, 2)
        ):  # blind recess: what is left of the part, as boxes of one machined piece
            p = next(p for p in P if p['name'] == pn)
            lo = [c - s / 2 for c, s in zip(p['centre'], p['size'])]
            hi = [c + s / 2 for c, s in zip(p['centre'], p['size'])]
            l_, h_ = lo[:], hi[:]
            new = []
            for k in order:
                for a_, b_ in ((l_[k], cl[k]), (ch[k], h_[k])):
                    if b_ - a_ > 0.01:
                        x_, y_ = l_[:], h_[:]
                        x_[k], y_[k] = a_, b_
                        sz = [round(v - u, 3) for u, v in zip(x_, y_)]
                        new.append(
                            dict(
                                p,
                                id=f"{p['id']}{'abcdef'[len(new)]}",
                                name=f"{pn} body {len(new) + 1}",
                                size=sz,
                                centre=[(u + v) / 2 for u, v in zip(x_, y_)],
                                product_g=round(p['product_g'] * math.prod(sz) / math.prod(p['size']), 2),
                            )
                        )
                l_[k], h_[k] = max(l_[k], cl[k]), min(h_[k], ch[k])
            if len(new) == 1:  # only shorter
                new[0].update(id=p['id'], name=pn)
            P.remove(p)
            P.extend(new)
            ln = []
            have = {x['id']: x for x in P}
            near = lambda w, o: math.prod(
                max(
                    0.01,
                    min(w['centre'][i] + w['size'][i] / 2, o['centre'][i] + o['size'][i] / 2)
                    - max(w['centre'][i] - w['size'][i] / 2, o['centre'][i] - o['size'][i] / 2)
                    + 1,
                )
                for i in range(3)
            )
            for l in q['links']:
                if p['id'] in l['parts']:
                    o = have[next(i for i in l['parts'] if i != p['id'])]
                    l = dict(l, parts=[max(new, key=lambda w: near(w, o))['id'], o['id']])
                ln.append(l)
            q['links'] = ln + [
                dict(parts=[new[0]['id'], w['id']], kind='same unit', key=f"{m}-L{new[0]['id']}-{w['id']}", axis=None)
                for w in new[1:]
            ]
            log.append(dict(machine=m, part=pn, change='recess cut', reason=why))

        for c_ in CUT.get(m, []):
            if any(p['name'] == c_[0] for p in P):
                recess(*c_)
        for pn, cl, ch, why in GROW.get(m, []):
            p = next(p for p in P if p['name'] == pn)
            sz = [b - a for a, b in zip(cl, ch)]
            P.append(
                dict(
                    p,
                    id=p['id'] + 'g',
                    name=pn + ' foot',
                    size=sz,
                    centre=[(a + b) / 2 for a, b in zip(cl, ch)],
                    product_g=round(p['product_g'] * math.prod(sz) / math.prod(p['size']), 2),
                )
            )
            q['links'].append(
                dict(parts=[p['id'], p['id'] + 'g'], kind='same unit', key=f"{m}-L{p['id']}-{p['id']}g", axis=None)
            )
            log.append(dict(machine=m, part=pn, change='enlarged', reason=why))
        first = {p['id'] for p in P}
        for a in ADD.get(m, []):
            P.append(
                {
                    **dict(
                        shape='box',
                        product_g=round(
                            a['size'][0]
                            * a['size'][1]
                            * a['size'][2]
                            * dict(aluminium=2.7, steel=7.85, pcb=1.9, bought=3.0, acetal=1.42)[a['material']]
                            * 1e-3,
                            3,
                        ),
                    ),
                    **{k: v for k, v in a.items() if k not in ('to', 'why', 'axis')},
                }
            )
            log.append(dict(machine=m, part=a['name'], change='added', reason=a.get('why') or DROP[m][0][1]))
        for a in ADD.get(m, []):
            for t in a['to'] + (
                ['comb backplate web 1 ' + a['name'][-1]]
                if m == 'A-Lead-comb'
                else ['beam web 1 ' + a['name'][-1]] if m == 'E-Harness' else []
            ):
                q['links'].append(
                    dict(
                        parts=[a['id'], next(p['id'] for p in P if p['name'] == t)],
                        kind='rebated flange',
                        key=f"{m}-{a['id']}-{t}".replace(' ', '_'),
                        axis=a.get('axis', 2),
                    )
                )
        for c_ in CUT.get(m, []):  # recesses in the added parts
            if any(p['name'] == c_[0] and p['id'] not in first for p in P):
                recess(*c_)
        for p in P:
            p.setdefault('group', 'fixed')
            p['group'] = p['group'] or 'fixed'
            p['material'] = p.get('material') or 'aluminium'
            for mm, pat, old, new, fam, why in MAT:
                if (
                    re.fullmatch(mm, m)
                    and re.search(pat, p['name'], re.I)
                    and p['material'] in old.split('|')
                    and not (new == 'pc' and max(p['size']) < 60)
                ):
                    log.append(dict(machine=m, part=p['name'], change=f"{p['material']} to {new}", reason=why))
                    p['material'] = new
                    if fam:
                        p['family'] = fam
                    break
        for p in P:  # plain parts that the study had listed as bought
            if p['material'] == 'bought':
                try:
                    t = parts.route(m, re.sub(r' wall ?\d', '', p['name']))
                except KeyError:
                    continue
                if t['route'][:5] == 'make:':
                    p['material'] = t['route'][5:]
                    log.append(
                        dict(
                            machine=m,
                            part=p['name'],
                            change=f"bought to {p['material']}",
                            reason=t['need'] + '. There is no catalogue part to buy for it.',
                        )
                    )
        for mm, n, ax, lo, hi, why in RESIZE:
            if mm == m:
                p = next((p for p in P if p['name'] == n), None)
                assert p, (m, n, [q_['name'] for q_ in P if n[:6] in q_['name']])
                if ax is None:  # grow the thin side away from its nearest neighbour
                    ax = p['size'].index(lo)
                    new = hi
                    near = min(
                        (
                            q2
                            for q2 in P
                            if q2 is not p
                            and all(
                                abs(q2['centre'][i] - p['centre'][i]) < (q2['size'][i] + p['size'][i]) / 2 - 0.01
                                for i in range(3)
                                if i != ax
                            )
                        ),
                        key=lambda q2: abs(q2['centre'][ax] - p['centre'][ax]) - q2['size'][ax] / 2,
                    )
                    p['centre'][ax] += (new - p['size'][ax]) / 2 * (1 if p['centre'][ax] > near['centre'][ax] else -1)
                    p['size'][ax] = new
                else:
                    p['size'][ax] = hi - lo
                    p['centre'][ax] = (lo + hi) / 2
                log.append(dict(machine=m, part=n, change=f'resized on {"xyz"[ax]}', reason=why))
        for mm, n, why in SQUARE:
            if mm == m:
                p = next(p for p in P if p['name'] == n)
                p['shape'] = 'box'
                log.append(dict(machine=m, part=n, change='square bar instead of round', reason=why))
        for mm, n, gr in REGROUP:
            if mm == m:
                p = next(p for p in P if p['name'] == n)
                p['group'] = gr
                log.append(
                    dict(
                        machine=m,
                        part=n,
                        change=f'moves with {gr}',
                        reason='It drives parts that move with that group.',
                    )
                )
        nm = {p['id']: p['name'] for p in P}
        for mm, a, b in UNLINK:
            if mm == m:
                q['links'] = [
                    l
                    for l in q['links']
                    if not any(
                        re.fullmatch(a, nm[i]) and re.fullmatch(b, nm[j]) for i, j in (l['parts'], l['parts'][::-1])
                    )
                ]
        for mm, a, b, why in LINK:
            if mm == m:
                i, j = ({p['name']: p['id'] for p in P}[n] for n in (a, b))
                q['links'] = [l for l in q['links'] if {i, j} != set(l['parts'])] + [
                    dict(parts=[i, j], kind=KINDS.get(why, 'rebated flange'), key=f'{m}-L{i}-{j}', axis=None)
                ]
                log.append(dict(machine=m, part=f'{a} + {b}', change='load path added', reason=why))
        pay = set(PAY.get(m, '').split())
        miss = pay - {p['group'] for p in P}
        assert not miss, (m, miss)
        for p in P:
            p['payload'] = p['group'] in pay or p['name'] in PAYPART.get(m, ())
        q['offset'] = list(d.most_common(1)[0][0])
        q['poses'], q['rel'], q['moves'], q['spin'] = motion(m, P, q['offset'], LOCK.get(m, {}))
        q['angle'] = {
            g: (
                1.0
                if m == 'N16'
                else max(
                    abs(float(s['move'][g][4]))
                    for t in trace.run(m)['traces'].values()
                    for s in t
                    if 'move' in s and g in s['move'] and len(s['move'][g]) > 7
                )
            )
            for g in q['spin']
        }  # largest turn in degrees; N16 may correct by 1
        if m == 'N07':  # the study let the middle stage stop early; a plain 2:1 belt loop cannot
            for o_ in q['poses']:
                if 'cart' in o_:
                    o_['slide'] = [*o_.get('slide', [0, 0, 0])]
                    o_['slide'][1] = o_['cart'][1] / 2
            log.append(
                dict(
                    machine=m,
                    part='extension',
                    change='moves at half the speed of the cart',
                    reason='A plain 2:1 belt loop drives the second stage.',
                )
            )
        if m == 'N13':  # the longer rams need 2 mm only
            for o_ in q['poses']:
                if 'clamp' in o_:
                    o_['clamp'] = [0.0, 2.0, 0.0]
            for k_ in [k for k in q['rel'] if 'clamp' in k.split('|')]:
                a_, b_ = k_.split('|')
                D_ = [
                    [(o_.get(a_) or [0, 0, 0])[i] - (o_.get(b_) or [0, 0, 0])[i] for i in range(3)]
                    for o_ in [{}, *q['poses']]
                ]
                q['rel'][k_] = [round(max(abs(x) for x in v), 3) for v in zip(*D_)]
        q['reset'] = (
            {}
        )  # a move to the start pose that only a work piece makes is the next job with new material, not a journey
        for i, j in q['moves']:
            d_ = (
                {
                    g: [
                        round(b - a, 1)
                        for a, b in zip(
                            (q['poses'][i].get(g) or [0, 0, 0])[:3], (q['poses'][j].get(g) or [0, 0, 0])[:3]
                        )
                    ]
                    for g in sorted({p['group'] for p in P})
                }
                if q['poses']
                else {}
            )
            mach = [v for g, v in d_.items() if not all(p['payload'] for p in P if p['group'] == g)]
            for g, v in d_.items():
                if j == 0 and i > 1 and any(v) and all(p['payload'] for p in P if p['group'] == g) and v not in mach:
                    q['reset'].setdefault(g, []).append([i, j])
        q['lock'] = {
            **LOCK.get(m, {}),
            **({'slide': ['cart', 1, 0.5]} if m == 'N07' else {}),
        }  # [axis, fixed offset], or [group it follows, axis, share]
    extra = H / 'data/brackets.json'  # the blocks know a part by the number it had before a recess was cut into it

    def whole(P, l):
        """The link of a block. If its part has bodies now, the one that the block lies on."""
        have = {p['id']: p for p in P}
        gone = [i for i in l['parts'] if i not in have]
        if not gone:
            return l
        k = have[next(i for i in l['parts'] if i in have)]
        over = lambda w: sorted(min(w['centre'][i] + w['size'][i] / 2, k['centre'][i] + k['size'][i] / 2) - max(w['centre'][i] - w['size'][i] / 2, k['centre'][i] - k['size'][i] / 2) for i in range(3))  # fmt: skip
        on = [
            w for w in P if w['id'][:-1] == gone[0] and ' body ' in w['name'] and over(w)[0] > -0.05 and over(w)[1] > 5
        ]
        assert len(on) == 1, ('a corner block lies on no body of its part, or on two', l, [w['name'] for w in on])
        return dict(l, parts=sorted([on[0]['id'], k['id']]))

    if extra.exists() and '--bare' not in sys.argv:
        for m, x in json.loads(extra.read_text()).items():
            src[m]['parts'] += x['parts']
            src[m]['links'] += [whole(src[m]['parts'], l) for l in x['links']]
            log += [dict(machine=m, part=n, change='bracket added', reason=w) for n, w in x['why']]
    KG = {
        ('A-Regrip-cradle', 'Quarter stop rotary drive'): 1.0,
        ('A-Service-holder', 'nutrunner-1'): 0.08,
        ('A-Service-holder', 'nutrunner1'): 0.08,
        ('C-Dry-pattern-bench', 'servo reducer'): 0.9,
        ('E-Drive', 'M017 servo'): 1.1,
        ('E-Metrology', 'hollow servo'): 0.55,
        ('E-Rotary', 'encoder servo'): 0.55,
        ('E-Winder', 'Servo bearing pair'): 1.1,
        ('E-Winder', 'Capstan drive'): 0.85,
        ('H-Assembly-jig', 'feed spindle-25'): 0.55,
        ('H-Assembly-jig', 'feed spindle25'): 0.55,
        ('H-Mill-drill', 'Spring draw spindle'): 2.3,
        ('H-Stock-saw', 'Head'): 4.2,
        ('N06', 'Braked rotary-1'): 0.95,
        ('N06', 'Braked rotary1'): 0.95,
        ('N08', 'theta drive'): 0.12,
        ('N11', 'torque spindle'): 1.15,
        ('N19', 'cam brake servo'): 0.95,
        ('N19', 'outer brake servo'): 0.95,
        ('N19', 'inner brake servo'): 0.95,
    }  # drives of units.py with motor, gearhead and housing
    EXTRA_KG = {(r['machine'], r['part']): float(r['kg']) for r in RD(H / 'inputs/carried.csv')}
    RHO = dict(
        aluminium=2.7, steel=7.85, copper=8.9, acetal=1.42, g10=1.85, pcb=1.9, pc=1.2
    )  # weight follows the size and material that the part has now, not those of the study
    for m, q in src.items():
        for p in q['parts']:
            w = math.prod(p['size']) * RHO.get(p['material'], 0) * 1e-3
            if p.get('shape') == 'box' and w and not 0.98 < p['product_g'] / w < 1.02:
                if abs(w - p['product_g']) > 50:
                    log.append(
                        dict(
                            machine=m,
                            part=p['name'],
                            change=f"weight {p['product_g'] / 1000:.2f} to {w / 1000:.2f} kg",
                            reason='Its size or material had changed, its weight had not.',
                        )
                    )
                p['product_g'] = round(w, 2)
    for (m, n), kg in KG.items():
        L = [p for p in src[m]['parts'] if re.sub(r' (wall|body|web) ?\d+.*', '', p['name']) == n]
        s_ = sum(p['product_g'] for p in L)
        assert L, (m, n)
        log.append(
            dict(
                machine=m,
                part=n,
                change=f'weight {s_ / 1000:.2f} to {kg:.2f} kg',
                reason='Real weight of motor, gearhead and housing.',
            )
        )
        for p in L:
            p['product_g'] = round(kg * 1000 * math.prod(p['size']) / sum(math.prod(v['size']) for v in L), 2)
    for (m, n), kg in EXTRA_KG.items():
        p = next(p for p in src[m]['parts'] if p['name'] == n)
        p['product_g'] += kg * 1000
        log.append(dict(machine=m, part=n, change=f'weight +{kg} kg', reason='Carries the motors of the nutrunners.'))
    t_ = json.dumps(src)
    f_ = H / 'data/source.json'
    if not f_.exists() or f_.read_text() != t_:
        f_.write_text(t_)  # check.py runs this while others read the file
    with open(H / 'data/amendments.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, ['machine', 'part', 'change', 'reason'], lineterminator='\n')
        w.writeheader()
        w.writerows(log)
    print(
        len(src),
        'machines',
        sum(len(q['parts']) for q in src.values()),
        'parts',
        sum(p['payload'] for q in src.values() for p in q['parts']),
        'loose parts',
        len(log),
        'amendments',
        C.Counter(x['change'].split(' ')[0] for x in log),
        'frame match below 0.9:',
        {m: q['frame_match'] for m, q in src.items() if q['frame_match'] < 0.9},
    )


if __name__ == '__main__':
    main()
