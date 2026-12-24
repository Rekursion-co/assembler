"""Construct only synthetic observations. All files emitted through an explicit list."""
from pathlib import Path
import csv
import json
from shutil import copyfile
from check import digest
from printshop import drawing

HERE=Path(__file__).resolve().parent
TOOLS=HERE.parent/'tooling'
VERSION='0.1.0-rc.1'
TAG='trial-bobbin-T1'
RIGHTS='CERN-OHL-S-2.0 for the design, CC BY 4.0 for the records. No warranty.'
DATE='2026-12-21'

def write(p,s):
    p.parent.mkdir(exist_ok=True,parents=True)
    p.write_bytes(s.encode('utf-8'))

def dump(p,d):
    write(p,json.dumps(d,indent=2,ensure_ascii=False)+'\n')

def inventory(p):
    return [dict(path=f.relative_to(p).as_posix(),sha256=digest(f.read_bytes()))
            for f in sorted(p.rglob('*')) if f.is_file() and f.name!='manifest.json']

def package(p,d):
    dump(p/'manifest.json',dict(d,files=inventory(p)))

def head(design,rev='R1'):
    return dict(spec=VERSION,origin='sample-yard',design=design,revision=rev,released=DATE,
                source='SYNTHETIC exercise 1',rights=RIGHTS,
                contact='Return to sender on the same medium')

def site(name,stock=None):
    return dict(id=name,date='2026-12-10',boundary='SYNTHETIC bench and stores within one workshop',
                tools=[],skills=['inspect'],capacity=1,maintenance=[],calibration='simulated gauge record '+name,
                stock=stock or [])

def requirement(name,operation,criteria,per=1,unit='ea',reuse=True):
    return dict(id=name,operation=operation,perJob=per,unit=unit,reusable=reuse,life='one horizon' if reuse else 'consumed per job',
                critical=True,criteria=criteria,needs=[],waste=0,replaceable=True,cost='unknown',external=True)

def route(name,k,origin,needs=None,local=False,proposed=False,daily=1):
    return dict(id=name,item=k,kind='make' if local else 'buy',needs=needs or [],origin=origin,local=local,
                leadDays=0,qualificationHours=0,limit='one shift, daily cap',daily=daily,observedHours='unknown',
                evidence='unknown' if proposed else 'simulated acceptance '+name,status='proposed' if proposed else 'qualified')

def job(inputs):
    return dict(site='A',capability='inspect',inputs=inputs,quantity=1,horizon=1,perDay=1,
                assumptions='Single daily shift. Qualified supply at start of day. No further waste or maintenance.',
                basis='synthetic',currency='USD',priced=DATE,excluded='Labour, energy and capital',
                losses=[],interventions=[],reproduction=dict(made='none',transferred='files only',
                purchased='starting parts assumed',retained='unknown',overlap='unknown'))

def capability(op):
    return dict(id='inspect',operation=op,input='identified lot',output='inspection decision',
                material='cold sample only',tolerance='see item criteria',quantity=1,unit='ea',
                duty='one job per shift',skills=['inspect'],acceptance='hold on any unmet criterion')

def examples(kit):
    root=kit/'synthetic'
    for key,dest in [('third-party',kit/'examples/third-party'), ('wire',root/'wire')]:
        dest.mkdir(parents=True)
        copyfile(HERE/'examples'/key/'manifest.json',dest/'manifest.json')
    copyfile(HERE/'examples/wire/L-source.csv',root/'wire/L-source.csv')
    row=next(csv.DictReader((root/'wire/L-source.csv').read_text().splitlines()))
    assert row['demand_per_day']=='14' and row['qualified_days_evidenced']=='0' and row['unit']=='m'
    for stage,seeds in [('cold',[]),('hand',['crank','imports']),('installed',['motor','imports'])]:
        items=['crank','imports','winder','motor','gauge']
        d=dict(head('bootstrap-'+stage),capabilities=[capability('repeat winding')],
               sites=[dict(site('A'),tools=seeds)],
               requirements=[requirement(k,'start '+k,'repeat reference duty with previous unit isolated') for k in items],
               routes=[route('first','winder','bench',['crank','imports'],True),
                       route('rewind','motor','bench',['winder','imports'],True),
                       route('replace','winder','bench',['motor','imports'],True)],
               job=job(['winder','motor']))
        package(root/'bootstrap'/stage,d)
    fixture(kit)
    for n,od in [('benefit',16),('regression',20)]:
        fixture(kit,n,od)

def fixture(kit,case=None,od=18):
    base=kit/'design'/'T1'
    target=kit/'synthetic'/case if case else base
    label={18:'T1',16:'S16',20:'S20'}[od]
    full=target/'standalone' if case else base
    full.mkdir(parents=True)
    for name in ['model.py','README.md','TrialBobbin.step','ArborStand.step','EndWasher.step','dimensions.json']:
        copyfile(TOOLS/'fixture'/name,full/name)
    if case:
        copyfile(TOOLS/f'washer{od}.step',full/'EndWasher.step')
        dump(full/'dimensions.json',dict(washer_od_mm=od))
    drawing(full/'drawing.pdf',od,label)
    d=dict(head('trial-bobbin',label),origin='rekursion',source=TAG+(' / SYNTHETIC '+label if case else ''),
           capabilities=[dict(capability('static fit check'),input='unpowered stack',material='deburred polymer and smooth shaft',
              tolerance='shaft 7.98 to 8.02 mm, bores 8.40 to 8.60 mm',acceptance='all intervals inside limits and no bind')],
           interfaces=[dict(id='hub',feature='washer to flange and shaft',direction='both',datum='base and shaft axis',
               orientation='right handed +Y along shaft',unit='mm',limits=f'{od} OD, 8.5 bore, 3 thick',
               drawing='drawing.pdf',test='check shaft, bore, seat, lead clearance and hand rotation',exclusions='powered duty')],
           requirements=[requirement(k,'static fit',criteria,q) for k,criteria,q in [
               ('stand','12.2 mm cross-bore',2),('bush','retained independently and aligned',2),
               ('shaft','smooth 8 mm by at least 150 mm',1),('collar','8 mm bore, no slip',2),
               ('washer',f'{od} mm OD and free seat',2),('bobbin','two clear lead holes',1),
               ('reference','valid calibration at test date',1),('clamp','stable on base',4),('base','flat',1)]],
           revisions=[dict(id='T1',parents=[],change='isolated nominal geometry',reason='screen fit',consumers=['bench'],
                           migration='start clean',rollback='disassemble and hold')])
    if not case:
        package(full,d)
        return
    delta=target/'B-return'
    delta.mkdir()
    for f in ('EndWasher.step','dimensions.json','drawing.pdf'):
        copyfile(full/f,delta/f)
    trials=[]
    for who in ('B','A'):
        rows=['basis,id,serial,revision,reset_s,U_s,bore_mm,U_mm,slip,lead_clear']
        for rev,times in [('T1',[59,60,61]),(label,[46,47,48] if od==16 else [68,69,70])]:
            for i,v in enumerate(times):
                key=who+rev+str(i)
                serial='pair-'+key
                v+=int(who=='A')
                rows.append(f'synthetic,{key},{serial},{rev},{v},1,8.50,0.02,no,yes')
                trials.append(dict(id=key,site=who,setup='bench'+who,recipe='reset1',revision=rev,
                    lots=['polymer'+who],serials=[serial],method='timed remove, refit and check both washers',
                    date='2026-12-12' if who=='B' else '2026-12-15',raw=who+'.csv',metric='reset time',
                    unit='s',value=v,uncertainty=1,failure='none',outcome='accepted',basis='synthetic'))
        write(full/(who+'.csv'),'\n'.join(rows)+'\n')
    copyfile(full/'B.csv',delta/'B.csv')
    change=f'Use locally cut {od} mm OD washer pair. Keep bore, thickness and duty.'
    reason='B lacks the 18 mm cutter and replacement stock after measuring the supplied control pair'
    dump(delta/'provenance.json',dict(plan='reset1',setup='benchB',attempts=trials[:6],basis='synthetic',
        criteria='Both bore intervals inside 8.40 to 8.60 mm, slip absent and leads clear. Local batch accepted for this simulation only.'))
    dump(delta/'return.json',dict(origin='rekursion',design='trial-bobbin',site='B',received='2026-12-10',
         parent='T1',parentHash=digest((base/'manifest.json').read_bytes()),revision=label,
         missing=['18 mm replacement stock','18 mm annular cutter'],change=change,reason=reason,
         files=inventory(delta),basis='synthetic',custody='A to B on write-protected media, B to A on separate media'))
    d['revisions'].append(dict(id=label,parents=['T1'],change=change,reason=reason,consumers=['bench'],
        migration='replace matched pair and inspect',rollback='remove both, restore design/T1 and repeat screening'))
    d.update(sites=[dict(site(w,[dict(lot='polymer'+w,item='washer',amount=12,unit='ea',reserved=0,qualified=True)]),
               tools=['indicator','gauge']) for w in 'AB'],attempts=trials,
        routes=[dict(route('localPair','washer','workshop',local=True,daily=2),
                     evidence='SYNTHETIC B.csv and A.csv, bore and clearance screen only')],
        comparison=dict(baseline='T1',candidate=label,proposer='B',receiver='A',metric='reset time',unit='s',
          minimum=5,repetitions=3,duty='reset1, one matched pair, independent resets',
          guardrails='unchanged bore band, no slip, leads clear. Manual review of raw rows',
          planDate='2026-12-11',attempts=[t['id'] for t in trials],newCritical=[],tradeoff='none',
          review='A checked raw guards. Separate build from local material. '+('Faster resets.' if od==16 else 'Slower resets. Retain T1.'),
          independentRebuild=True,decision='adopt' if od==16 else 'reject'),
        claims=[dict(id='proposal',kind='return',scope='reset time only',date=DATE,revision=label,
                    attempts=[t['id'] for t in trials],statement='simulated exchange only',basis='synthetic')])
    package(full,d)
    if od==16:
        for name,cal in [('failed','simulated'),('uncalibrated','unknown'),('tradeoff','simulated')]:
            p=kit/'synthetic'/name
            p.mkdir()
            sub=json.loads(json.dumps(d))
            for f in ('drawing.pdf','A.csv','B.csv'):
                copyfile(full/f,p/f)
            sub['sites'][0]['calibration']=cal
            sub['comparison']['decision']='pending'
            if name=='failed':
                sub['attempts'][-1].update(outcome='rejected',failure='cracked edge at removal')
                sub['comparison']['decision']='reject'
                sub['comparison']['review']='Rejected after inspection. Retain failed part and T1.'
            else:
                sub['comparison']['review']='Hold for evidence or trade-off decision.'
            if name=='tradeoff':
                sub['comparison'].update(newCritical=['sole-source alignment gauge'],tradeoff='pending')
            package(p,sub)
