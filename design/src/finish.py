"""Which finish a made part gets, and the notes that hold for every sheet. The sheets, the part lists, the list for the anodiser and the list for the paint all ask here,
so that a drawing cannot say one thing and the order another. finishcheck.py reads the finished files back.

Aluminium stays as the mill leaves it. Only what slides or touches the product is anodised, and only that is ordered. Plate, flat bar and tube of plain steel get primer and one coat.
Ground, bright, turned and hardened steel gets light oil: paint would spoil its fits. Stainless steel, spring strip, copper, brass, plastic, rubber and glass get nothing.
"""

import re

BARE = 'as machined, bare'
ANODISED = 'clear anodise 10 um, mask bores and threads'
PAINTED = 'primer and one coat, but threads, fits and contact faces bare'
OILED = 'light oil, no paint'
ROLLER = 'light oil on the steel, nothing on the rubber'
PRINTED = 'as printed, holes cleared with a drill'
NONE = 'none'
ALL = (BARE, ANODISED, PAINTED, OILED, ROLLER, PRINTED, NONE)

# joints of the machine tables where a part slides or where the product lies on it
TOUCH = ('plain slide', 'moving contact', 'work rests here', 'contact land')
# the same for parts outside the machine folders, in the words of their tables
SLIDES = re.compile(r'belt slides on it|slides on the housing|strip lies on it')

# steel that runs on something or is clamped between rings: paint would rub off or set
RUNS = re.compile(r'\d ?[hg]\d\b|[Gg]rease|guides the|runs in|moves freely|polished|washer|shaft|bush|cap\b')
HOT = re.compile(
    r'oven wall|shutter|board its play|on top of the roof'
)  # sheet at the oven of N09: paint and oil would smoke
OIL = r'\dh\d|\bh\d\b|ground|harden|silver steel|tool steel|blade|bright|drawn|c45|cf53|turned|rack|\brod\b|\bpins?\b|steel tube|hexagon key'


def of(material, slides=False):
    """The finish of a part of this material. slides: it slides, or the product touches it, which counts for aluminium only."""
    m = material.lower()
    if 'printed' in m:
        return PRINTED
    steel = bool(re.search(r'steel|\bs[23]\d\d|c45|cf53|blade|rack|hexagon key', m))
    if steel and 'rubber' in m:
        return ROLLER
    if re.search(r'en aw|alumin', m):
        return ANODISED if slides else BARE
    if re.search(r'stainless|1\.4\d{3}|spring|shim', m) or not steel:
        return NONE
    return OILED if re.search(OIL, m) else PAINTED  # a plain steel part that touches something keeps that face bare


def touched(joints):
    """Numbers of the parts of one machine that slide or touch the product. joints: rows of joints.csv."""
    return {j[k] for j in joints if j['type'] in TOUCH for k in 'ab'}


def part(file, name, material, note=''):
    """The finish of a part outside the machine folders, from the words of its table. The small actuators of Slides/ run in their aluminium housings, and their steel rubs on the slider."""
    own = file.startswith('Slides') and (name.endswith('_housing') or not re.search(r'EN AW|alumin', material))
    runs = bool(own or SLIDES.search(note))
    f = of(material, runs)
    if f == PAINTED:
        f = OILED if runs else NONE if HOT.search(note) else OILED if RUNS.search(f'{name} {note}') else f
    return f


def flat(t, middle, folds):
    """Length of the flat sheet. middle: length of the profile along the middle of its thickness, with sharp corners. Each fold of 90 degrees has an inside radius
    of one thickness, and what lies at 0.42 of the thickness keeps its length: usual values for a press brake, not measured. One trial strip shows the rest.
    """
    return round(middle - folds * (3 - 3.14159 / 2 * 1.42) * t, 1)


def fold_note(t, middle, folds, long):
    f = f'{flat(t, middle, folds):g}'
    return f'Flat size {f} x {long:g}, {folds} fold{"s" if folds > 1 else ""}, inside radius {t:g}. Calculated: fold one strip first and correct the flat size.'


# ---------------------------------------------------------------- the page with the general notes

TITLE = 'General notes'
NOTES = [
    ('These notes hold for every sheet of this set. What a sheet says itself goes before them.', ''),
    (
        'Sheet and model',
        'The sheet governs for size, depth, fit, thread and finish. The STEP model of the part with the same name governs for the shape. design/src/partmodels.py makes these models.',
    ),
    (
        'Sizes',
        'mm. General tolerance ISO 2768-mK. Threads 6H and 6g, ISO metric. Faces Ra 3.2, seats with a fit Ra 0.8. Sheets of the light frame give their own, wider tolerances.',
    ),
    (
        'Steel',
        'Steel without a grade is S235JR or S275JR to EN 10025-2. Bright flat bar is S235JRC. Bar that is turned is C45, unless a grade is named.',
    ),
    (
        'Aluminium',
        'EN AW-6082-T6 means plate or bar of 6082 in T651 or T6, as it is delivered. Folded aluminium sheet is EN AW-5754-H22, because 6082-T6 cracks in the fold.',
    ),
    (
        'Folded sheet',
        'Inside radius equal to the thickness, unless marked. Sizes on the sheets are outside sizes with sharp corners. Holes nearer than 4 thicknesses to a fold are drilled after folding.',
    ),
    (
        'Corners and edges',
        'Inside corners may have a radius up to 3 mm, unless the sheet says "keep sharp". There a radius up to 0.5 mm or a relief hole beside the seat is right. Edges broken 0.2 to 0.5 mm.',
    ),
    (
        'Welds',
        'Quality level C: ISO 5817-C for steel, ISO 10042-C for aluminium, unless marked. The size a is the throat. Bores with a fit, threads and faces that carry something are finished after welding.',
    ),
    (
        'Primer and one coat',
        'Two layers of the grey metal primer of the order list. Threads, fits and contact faces stay bare and get a film of oil.',
    ),
    (
        'Clear anodise',
        'ISO 7599, AA10, only on the parts of Parts/anodise.csv. Mask bores with a fit and all threads. All other aluminium stays bare.',
    ),
    (
        'Hardened parts',
        'The sheet names grade and range. These values are chosen by usual practice for the job of the part, not by a test. Check them with a hardness tester or a test file.',
    ),
    (
        'Printed parts',
        'PETG: nozzle 240, bed 80 degrees. ASA: nozzle 260, bed 100 degrees, closed chamber. Layers 0.2 mm, 4 walls, fill 40 %, largest flat side down. Usual values: print one of each kind first.',
    ),
    (
        'Release',
        'Everything here was checked by calculation only. Nothing has been built. A competent person signs before anything is released.',
    ),
]


UNSEEN = ' In this set no program has compared the corners with the parts beside them: before you leave a radius, look whether a neighbour sits in the corner.'


def lines(n, seen=True):
    """The notes cut into lines of n characters: [(heading or text, bold)]. seen: corners.py has looked at the inside corners of this set."""
    out = []
    for head, text in NOTES:
        if head == 'Corners and edges' and not seen:
            text += UNSEEN
        for t, bold in ((head, True), (text, False)):
            row = ''
            for w in t.split():
                if row and len(row) + len(w) + 1 > n:
                    out.append((row, bold))
                    row = ''
                row += (' ' if row else '') + w
            if row:
                out.append((row, bold))
        out.append(('', False))
    return out


def page(doc, seen=True):
    """The notes as the last page of a set that is drawn with fitz."""
    p = doc.new_page(width=1190.6, height=841.9)
    sh = p.new_shape()
    sh.insert_text((40, 44), TITLE, fontsize=14, fontname='hebo')
    y = 72
    for t, bold in lines(150, seen):
        if t:
            sh.insert_text((40, y), t, fontsize=10, fontname='hebo' if bold else 'helv')
        y += 14.5 if t else 7
    sh.commit()


def figure(pdf):
    """The same page for a set that is drawn with matplotlib."""
    import matplotlib.pyplot as plt

    fig = plt.figure(figsize=(11.69, 8.27))
    fig.text(0.05, 0.95, TITLE, fontsize=13, weight='bold')
    y = 0.91
    for t, bold in lines(150):
        if t:
            fig.text(0.05, y, t, fontsize=8, weight='bold' if bold else 'normal')
        y -= 0.0205 if t else 0.010
    pdf.savefig(fig)
    plt.close(fig)
