"""Print masters. Fixed metadata and standard PDF faces, no font downloads."""
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
import re

W,H=A4
INK='#092F2C'
SEA='#126960'
PAPER='#F8F5EB'
MIST='#DFECE6'
RUST='#993A1B'

class Sheet(Canvas):
    def __init__(self,path):
        super().__init__(str(path),pagesize=A4,invariant=1)
        self.setAuthor('Rekursion')
        self.setTitle(path.stem.replace('-',' ').title())
    def box(self,x,y,w,h,colour):
        self.setFillColor(HexColor(colour))
        self.rect(x,H-y-h,w,h,stroke=0,fill=1)
    def label(self,x,y,s,size=11,font='Helvetica',colour=INK):
        self.setFillColor(HexColor(colour))
        self.setFont(font,size)
        assert x+stringWidth(s,font,size)<W-20,s
        self.drawString(x,H-y,s)
    def para(self,x,y,s,w=500,size=11,colour=INK):
        for line in simpleSplit(s,'Helvetica',size,w):
            self.label(x,y,line,size,colour=colour)
            y+=size*1.38
        return y
    def start(self,kicker,title):
        self.box(0,0,W,8,SEA)
        self.label(42,42,'REKURSION     /     '+kicker.upper(),10,'Helvetica-Bold',SEA)
        self.label(42,93,title,28,'Times-Bold')
        self.box(42,792,511,1,INK)
        self.label(42,815,'RELEASE CANDIDATE     /     0.1.0-rc.1      +      PASSIVE TOOLING',9,'Helvetica-Bold')
        self.label(514,815,'%02d'%self.getPageNumber(),10,'Helvetica-Bold')
    def block(self,y,h,s):
        self.label(42,y,h,14,'Helvetica-Bold',SEA)
        return self.para(42,y+20,s)
    def ring(self,x,y,r,colour):
        self.setFillColor(HexColor(colour))
        self.circle(x,H-y,r,stroke=0,fill=1)
    def diagram(self,y,od):
        self.box(42,y,511,203,MIST)
        self.label(56,y+21,'01    END VIEW',9,'Helvetica-Bold',SEA)
        self.label(262,y+21,'02    SECTION THROUGH SHAFT AXIS',9,'Helvetica-Bold',SEA)
        cy=y+101
        for r,col in ((64,INK),(od*2,SEA),(17,PAPER)):
            self.ring(143,cy,r,col)
        self.ring(191,cy,4,PAPER)
        for x,h,w in [(345,64,8),(417,64,8),(353,40,64)]:
            self.box(x,cy-h,w,h*2,INK)
        for x in [333,425]:
            self.box(x,cy-2*od,12,4*od,SEA)
        self.box(326,cy-17,119,34,MIST)
        self.box(275,cy-16,220,32,'#92B7AE')
        self.label(365,cy+4,'Ø8 shaft',10,'Helvetica-Bold')
        self.label(60,y+186,'Ø32 flange   /   Ø2 lead at R12',10)
        self.label(265,y+186,'3   +   2   +   16   +   2   +   3     =     26 mm stack',10)
    def finish(self):
        self.showPage()
        self.save()

def drawing(path,od,label):
    c=Sheet(path)
    c.start(f'{label}   /   mm   /   schematic only','Trial bobbin and arbor')
    c.diagram(117,od)
    c.block(353,'A   /   Bobbin, one per setup','Ø20 barrel, clear width 16. Two Ø32 flanges, thickness 2 each. Central Ø8.5 through bore. One Ø2 hole per flange at X +12 from centre, aligned. Axis +Y installed. No scale inference.')
    c.block(432,'B   /   Washer, two per setup',f'Ø{od} outside, Ø8.5 through bore, thickness 3. Nominal radial clearance to nearest lead edge {11-od/2:g} mm. Check real contacts, actual shaft fit, slip and flange bow.')
    c.block(504,'C   /   Stand, two per setup','Base datum Z0. Foot 64 x 36 x 6. Four Ø5.5 holes at X 8 and 56, local Y 6 and 30. Upright 64 x 10 x 50 centred on foot at local Y18. Ø12.2 through along Y at X32 Z40. Set upright centres 80 apart.')
    c.block(597,'D   /   Purchased envelopes','Smooth Ø8 shaft, length at least 150. Bush Ø12 x 10 with Ø8.10 bore and Ø16 x 2 outer flange. Two Ø16 x 8 collars. Fit and retention to be verified. See README.md for stack order and checks.')
    c.box(42,677,511,91,PAPER)
    c.label(56,704,'DESIGN ONLY' if od==18 else 'SYNTHETIC VARIANT   /   NO FIELD RELEASE',11,'Helvetica-Bold',RUST)
    c.para(56,727,'Static screening only. No drive, winding or host. Proposed shaft band 7.98 to 8.02 and bobbin and washer bore band 8.40 to 8.60. Remaining tolerances open.',475)
    c.finish()

def workshop(kit):
    c=Sheet(kit/'quick-start.pdf')
    c.start('Workshop   /   1 of 2','Check the shaft first')
    c.block(128,'Tools and effort','Allow 30 to 60 minutes for a first screen with finished parts. This is an estimate. Bring a calibrated outside micrometer, bore gauge, indicator with stand and a stable flat base. Record instrument IDs and uncertainty before starting.')
    c.block(216,'Make or obtain','Two deburred polymer stands, two end washers and one trial bobbin. Open design/T1/drawing.pdf first. The editable model and three STEP files sit beside it. Allow separate time for sourcing and finishing.')
    c.block(304,'Buy or borrow','One smooth Ø8 mm shaft at least 150 mm long, two matching flanged bushes, two collars and four clamps. Read the purchase envelopes in design/T1/README.md. A second bobbin is useful for a fresh trial.')
    c.diagram(385,18)
    c.block(622,'Keep the fixture unpowered','Check edges, pinch points, clamps and shaft retention. Stop for binding, movement, missing calibration or doubtful fit. No winding, host connection or load test. The physical trial remains open.')
    c.block(708,'First measurement','Measure the bare shaft at both ends and the middle, in two directions. Write all six readings on the test sheet. Hold if any reading plus or minus its uncertainty falls outside 7.98 to 8.02 mm.')
    c.showPage()
    c.start('Workshop   /   2 of 2','Send back a useful result')
    c.block(129,'01    Check the media','Compare the ZIP digest with one obtained independently from the sender before extraction. Open START.html. From the kit folder use Python 3.10 or later. Run only the trusted checker on a static copy of each received directory.')
    c.box(42,200,511,66,INK)
    for i,s in enumerate(['python -I -B check.py design/T1','python -I -B check.py synthetic/wire --json']):
        c.label(55,226+i*21,s,11,'Courier',PAPER)
    c.block(300,'02    Record missing tools before substituting','Copy forms/ to a fresh folder. Keep T1 unchanged. Agree a duty, useful effect, repeats, uncertainty rule and limits with the other workshop. If a tool or measurement is missing, record the gap and stop that step.')
    c.block(390,'03    Check the bore and seat','Measure both washer bores and the bobbin. Hold outside 8.40 to 8.60 mm including uncertainty. Follow the static stack sequence in the design notes only after local review. Record bare and installed indicator ranges. No runout limit has been qualified.')
    c.box(42,470,511,93,MIST)
    for x,h,s in [(55,'A   /   Issue','T1 + blank plan'),(225,'B   /   Return','Changes + raw data'),(387,'A   /   Decide','Rebuild + retest')]:
        c.label(x,504,h,13,'Helvetica-Bold',SEA)
        c.label(x,533,s)
    c.block(602,'04    Return every attempt','Record failures and aborts. Use forms/return.md with changed files and hashes on separate media, or share by agreed email or issue after clearance. Keep originals. The sender checks the parent, rebuilds separately and records a decision.')
    c.block(698,'05    Practise without hardware','Follow exchange.md. Simulated results in synthetic/ count as zero physical achievements. Restore T1 after a rejection. A valid record can describe a failed part.')
    c.finish()
    for path,title,fields in [
        ('test-sheet','Dimensional test sheet',[
        'Site / date / attempt / setup / operator code','Design revision / recipe / part serial / lot / temperature (°C)',
        'Instrument / calibration ID and validity / expanded uncertainty (mm)','Shaft end 1 (mm)     X                              Y',
        'Shaft middle (mm)   X                              Y','Shaft end 2 (mm)     X                              Y',
        'Bores (mm)    Washer 1                         Washer 2                         Bobbin',
        'Indicator range (mm)    Bare                           Installed                       Reset',
        'Retention / seat / slip / lead clearance / missing evidence','Outcome / failures / raw file and digest / reviewer']),
        ('report','Workshop return report',[
        'Example job    T1 static screen    /    site, date and elapsed time','Parent revision and manifest SHA-256 / receipt medium',
        'Attempt IDs, rejected parts and stopped steps','Missing item / local substitute / source and limits',
        'Baseline and proposed change / reason / affected users','Plan, repetitions, useful effect, uncertainty and guardrails',
        'Observed or synthetic / results, units and raw attachment list','New dependencies, cost, waste and repair consequences',
        'Independent rebuild / retained parent work / decision and dissent','Migration or rollback / reviewer code / return route'])]:
        c=Sheet(kit/'forms'/(path+'.pdf'))
        c.start('Write in ink   /   one copy per run',title)
        c.para(42,124,'Use unknown for gaps and na for inapplicable fields. Keep failures. Never mix simulated and physical records. Attach extra readings as needed.')
        for i,h in enumerate(fields):
            y=182+i*60
            c.label(42,y,h,10,'Helvetica-Bold',SEA)
            c.box(42,y+36,511,0.6,'#71918A')
        c.finish()

def manual(path,text):
    c=Sheet(path)
    def page():
        c.start('Implementer   /   candidate','Manufacturing specification')
        return 131
    y=page()
    for line in text.splitlines():
        if not line.strip() or line.startswith('# '):
            continue
        title=line.startswith('## ')
        line=re.sub(r'[*\x60]','',line.removeprefix('## '))
        size=15 if title else 10.6
        font='Helvetica-Bold' if title else 'Helvetica'
        lines=simpleSplit(line,font,size,504)
        if y+len(lines)*15+(60 if title else 0)>779:
            c.showPage()
            y=page()
        if title:
            y+=9
        for s in lines:
            c.label(42,y,s,size,font,SEA if title else INK)
            y+=19 if title else 15
        y+=8
    c.finish()
