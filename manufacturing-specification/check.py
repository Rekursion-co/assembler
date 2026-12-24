"""Rekursion 0.1.0-rc.1. Run the trusted copy with python -I -B check.py."""
import argparse
from datetime import date
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import stat
import sys

HERE = Path(__file__).resolve().parent
class Invalid(ValueError):
    pass

def require(condition, code, at, fix):
    if not condition:
        raise Invalid(f'{code} {at} | {fix}')

def read(root, name):
    p = Path(root)
    for token in name.split('/'):
        require(re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*', token)
                and not token.endswith('.') and not re.fullmatch(
                    r'(?i:con|prn|aux|nul|com[0-9]|lpt[0-9])', token.split('.')[0]),
                'E_PATH', name, 'use portable relative filenames')
    for token in name.split('/'):
        p = p / token
        try:
            info = p.lstat()
        except FileNotFoundError:
            raise Invalid(f'E_MISSING {name} | restore from the same revision') from None
        require(not stat.S_ISLNK(info.st_mode) and not getattr(info, 'st_file_attributes', 0) & 1024,
                'E_PATH', name, 'remove links and reparse points')
    require(stat.S_ISREG(info.st_mode) and info.st_size <= 32000000 and info.st_nlink == 1,
            'E_PATH', name, 'supply a regular unlinked file under 32 MB')
    data = p.read_bytes()
    require(not data.startswith(b'version https://git-lfs.github.com/spec/'),
            'E_MISSING', name, 'replace pointer with file bytes')
    return data

def parse(data):
    def unique(pairs):
        d = {}
        for k, v in pairs:
            require(k not in d, 'E_DUP', k, 'remove repeated JSON key')
            d[k] = v
        return d
    def number(s):
        n = Decimal(s)
        require(n.is_finite() and abs(n.adjusted()) <= 100, 'E_SCHEMA', s, 'use finite decimal')
        return n
    return json.loads(data.decode('utf-8'), object_pairs_hook=unique,
                      parse_float=number, parse_constant=number)

def validate(x, schema, defs, path='$'):
    # Only keywords occurring in the two trusted, local 2020-12 schemas.
    if '$ref' in schema:
        return validate(x, defs[schema['$ref'].split('/')[-1]], defs, path)
    def ok(condition, fix):
        code = 'E_UNIT' if path.endswith('.unit') else 'E_VERSION' if path=='$.spec' else 'E_SCHEMA'
        require(condition, code, path, fix)
    if 'anyOf' in schema:
        for branch in schema['anyOf']:
            try:
                validate(x, branch, defs, path)
                return
            except Invalid:
                pass
        ok(False, 'use the declared type, unknown or na')
    if 'enum' in schema:
        ok(x in schema['enum'], 'use one of '+str(schema['enum']))
    if 'const' in schema:
        ok(x == schema['const'], 'expected '+schema['const'])
    t = schema.get('type')
    if not t:
        return
    types = dict(string=(str,), object=(dict,), array=(list,), boolean=(bool,),
                 integer=(int,), number=(int, float, Decimal))
    ok(type(x) in types[t], 'supply '+t)
    if t == 'object':
        for k in schema['required']:
            ok(k in x, 'supply '+k)
        for k, v in x.items():
            ok(k in schema['properties'], 'move '+k+' into extensions')
            validate(v, schema['properties'][k], defs, path+'.'+k)
    if t == 'array':
        ok(len(x) >= schema['minItems'], 'add missing entries')
        for i, v in enumerate(x):
            validate(v, schema['items'], defs, f'{path}[{i}]')
    if t == 'string':
        if 'pattern' in schema:
            ok(re.search(schema['pattern'].replace('$',r'\Z'), x), 'match '+schema['pattern'])
        if schema.get('format') == 'date':
            try:
                date.fromisoformat(x)
            except ValueError:
                ok(False, 'supply a calendar date')
    for key, test in [('minimum',lambda b:x>=b),('maximum',lambda b:x<=b),
                      ('exclusiveMinimum',lambda b:x>b)]:
        if key in schema:
            ok(test(schema[key]), key+' '+str(schema[key]))

def load(root, kind='manifest'):
    schema = parse((HERE/'schemas'/(kind+'.schema.json')).read_bytes())
    d = parse(read(root, kind+'.json'))
    validate(d, schema, schema.get('$defs', {}))
    names = set()
    for f in d['files']:
        k = f['path']
        require(k.casefold() not in names | {kind+'.json'}, 'E_DUP', k, 'list each attachment once')
        names.add(k.casefold())
        require(digest(read(root, k)) == f['sha256'], 'E_HASH', k, 'restore exact bytes or issue a new revision')
    return d

def digest(data):
    return hashlib.sha256(data).hexdigest()

def distinct(items, at):
    require(len(items) == len(set(items)), 'E_DUP', at, 'assign unique identities')

def lookup(mapping, key, at):
    require(key in mapping, 'E_REF', at, 'supply referenced record '+str(key))
    return key if isinstance(mapping,set) else mapping[key]

def audit(root):
    d = load(root)
    for x in d.get('extensions', []):
        require(not x['mandatory'], 'E_EXT', x['name'], 'use a reader supporting this extension')
    distinct([x['name'] for x in d.get('extensions',[])], 'extensions')
    tables = {k:{v['id']:v for v in d.get(k,[])} for k in (
        'sites','capabilities','requirements','routes','interfaces','revisions','attempts','claims')}
    distinct([v['id'] for k in tables for v in d.get(k,[])], 'records')
    sites, caps, req, routes, ports, revs, trials, claims = tables.values()
    files = {f['path'] for f in d['files']}
    for i, port in ports.items():
        lookup(files,port['drawing'],i)
    if revs:
        lookup(revs,d['revision'],'revision')
    done = set()
    def visit(i, ancestors):
        if i in done:
            return
        require(i not in ancestors, 'E_REV', i, 'remove ancestry cycle')
        parents = lookup(revs,i,'parents')['parents']
        distinct(parents,i)
        for p in parents:
            visit(p, ancestors | {i})
        done.add(i)
    for i in revs:
        visit(i,set())
    for i,r in {**req,**routes}.items():
        distinct(r['needs'],i)
        for k in r['needs']:
            require(lookup(req,k,i)['reusable'],'E_REF',i,'roll consumed input '+k+' into job inputs')
        if i in routes:
            lookup(req,r['item'],i)
            require(r['status']!='qualified' or r['evidence'] not in ('unknown','na'),
                    'E_EVIDENCE',i,'give qualification evidence or mark proposed')
    for i,s in sites.items():
        distinct(s['tools'],i)
        distinct([x['lot'] for x in s['stock']],i)
        for lot in s['stock']:
            r = lookup(req,lot['item'],i)
            require(lot['unit']==r['unit'],'E_UNIT',lot['lot'],'use '+r['unit'])
            if not isinstance(lot['amount'],str):
                require(lot['reserved']<=lot['amount'],'E_STOCK',lot['lot'],'reduce reservation')
    results = {}
    require(len({t['basis'] for t in trials.values()})<=1,'E_EVIDENCE','attempts','separate simulated and physical files')
    for i,t in trials.items():
        s = lookup(sites,t['site'],i)
        lookup(revs,t['revision'],i)
        for lot in t['lots']:
            lookup({v['lot'] for v in s['stock']},lot,i)
        if t['raw'] not in ('unknown','na'):
            lookup(files,t['raw'],i)
        reasons = []
        if t['basis']=='synthetic':
            reasons.append('synthetic')
        if s['calibration'] in ('unknown','na'):
            reasons.append('missing calibration')
        if t['raw'] in ('unknown','na') or isinstance(t['uncertainty'],str) or isinstance(t['value'],str):
            reasons.append('incomplete measurement')
        results[i] = {'outcome':t['outcome'],'hold':reasons,'failure':t['failure']}
    report = dict(package='/'.join([d['origin'],d['design'],d['revision']]),
                  conformant=True, attempts=results, verifiedPhysicalClaims=0, claims={})
    for i,c in claims.items():
        lookup(revs,c['revision'],i)
        distinct(c['attempts'],i)
        for a in c['attempts']:
            lookup(trials,a,i)
        require(any(trials[a]['revision']==c['revision'] for a in c['attempts']),
                'E_REV',i,'include an attempt for this revision')
        blocked = c['basis']=='synthetic' or any(results[a]['hold'] or trials[a]['outcome']!='accepted'
                                                  for a in c['attempts'])
        report['claims'][i]='withheld' if blocked else 'human review required'
        if c['kind']=='return':
            require('comparison' in d,'E_REF',i,'include comparison')
    if 'comparison' in d:
        for k in ('receiver','proposer'):
            lookup(sites,d['comparison'][k],'comparison')
        report['comparison']=compare(d['comparison'],revs,trials,results)
        report['comparison']['basis']=next(iter(trials.values()))['basis']
    if 'job' in d:
        j=d['job']
        report['independence']=plan(j,lookup(sites,j['site'],'job'),lookup(caps,j['capability'],'job'),req,routes)
    return report

def compare(c,revs,trials,results):
    old,new=c['baseline'],c['candidate']
    lookup(revs,old,'comparison')
    require(old in lookup(revs,new,'comparison')['parents'],'E_REV',new,'use matching baseline parent')
    distinct(c['attempts'],'comparison')
    require(set(c['attempts'])==set(trials),'E_REF','comparison','include every attempt in this experiment')
    a,b=c['receiver'],c['proposer']
    require(a!=b,'E_REV',a,'use independent sites')
    groups={(site,rev):[] for site in (a,b) for rev in (old,new)}
    incomplete=not c['independentRebuild'] or c['review'] in ('unknown','na','pending')
    incomplete |= len({t['recipe'] for t in trials.values()})!=1
    for i in c['attempts']:
        t=trials[i]
        require(t['unit']==c['unit'] and t['metric']==c['metric'],'E_UNIT',i,'match plan metric and unit')
        require(t['date']>c['planDate'],'E_REV',i,'record plan before trials')
        pair=t['site'],t['revision']
        lookup(groups,pair,i)
        if t['outcome']!='accepted' or any(x!='synthetic' for x in results[i]['hold']):
            incomplete=True
            continue
        groups[pair].append((t['value'],t['uncertainty']))
    margins={}
    for site in (a,b):
        x,y=groups[site,old],groups[site,new]
        if min(len(x),len(y))<c['repetitions']:
            incomplete=True
        elif x and y:
            margins[site]=min(v-u for v,u in x)-max(v+u for v,u in y)
    verdict='inconclusive' if incomplete else ('benefit' if min(margins.values())>=c['minimum'] else
              'regression' if max(margins.values())<0 else 'inconclusive')
    trade=bool(c['newCritical']) and not c['tradeoff'].startswith('accepted - ')
    require(c['decision']!='adopt' or (verdict=='benefit' and not trade),
            'E_DECISION',new,'hold for independent repeats, guardrails and explicit trade-off review')
    return dict(effectLowerBound=margins,unit=c['unit'],result=verdict,decision=c['decision'],
                newCritical=c['newCritical'],tradeoffRequired=trade,rollback=revs[new]['rollback'])

def plan(j,s,cap,req,routes):
    keys=j['inputs']
    distinct(keys,'job.inputs')
    for k in keys:
        lookup(req,k,'job')
    origins={r['origin'] for r in routes.values()}
    sources=origins | set(routes) | set(req) | set(s['tools'])
    for x in j['losses']+[v for a in j['interventions'] for v in a['restore']]:
        lookup(sources,x,'losses')
    missing=set(cap['skills'])-set(s['skills'])
    if s['calibration'] in ('unknown','na') and 'inspect' in cap['skills']:
        missing.add('inspection calibration')
    stock={i:0 for i in req}
    for l in s['stock']:
        if l['qualified']:
            if isinstance(l['amount'],str):
                missing.add('quantity '+l['lot'])
            else:
                stock[l['item']]+=l['amount']-l['reserved']
    gross={i:Decimal(r['perJob'])*(1+Decimal(r['waste'])) for i,r in req.items()}
    demand=j['perDay']
    scope=[k for k in keys if req[k]['replaceable']]
    allowed=[r for r in routes.values() if r['status']=='qualified']
    unresolved=[i for i,r in routes.items() if r['origin']=='unknown' or
                r['status']=='unknown' or isinstance(r['daily'],str)]
    local=[i for i in scope if any(r['item']==i and r['local'] for r in allowed)]
    unpriced=[i for i in keys if isinstance(req[i]['cost'],str)]
    priced=[i for i in keys if i not in unpriced]
    total=sum(req[i]['cost'] for i in priced)
    external=sum(req[i]['cost'] for i in priced if req[i]['external'])
    report=dict(basis=j['basis'],boundary=s['boundary'],quantity=j['quantity'],horizon=j['horizon'],
        assumptions=j['assumptions'],unresolvedRoutes=unresolved,missing=sorted(missing),
        spending=dict(total=total,external=external,share=Decimal(external)/Decimal(total) if total else 'unknown',
                      currency=j['currency'],date=j['priced'],excluded=j['excluded'],missing=unpriced),
        replacement=dict(local=local,scope=scope,criticalExceptions=[k for k in scope if k not in local
                         and req[k]['critical']],unknown=[k for k in scope if not any(
                         r['item']==k and r['status']=='qualified' for r in routes.values())],
                         fraction=f'{len(local)}/{len(scope)}' if scope else 'na'),
        reproduction=j['reproduction'],stock={},recovery={i:dict(estimateHours=r['leadDays']*24+
        r['qualificationHours'],observedHours=r['observedHours'],status=r['status'],test=req[r['item']]['criteria'])
        for i,r in routes.items()})
    for k in keys:
        q=gross[k]
        idle='unknown' if isinstance(demand,str) else 'idle' if not demand else None
        report['stock'][k]=dict(unit=req[k]['unit'],usable=stock[k],demand=q*j['quantity']
            if not req[k]['reusable'] else q,completeJobs=int(stock[k]//q) if not req[k]['reusable'] else 'na',
            days='na' if req[k]['reusable'] else idle or stock[k]/(q*demand))
    if isinstance(demand,str) or not demand or missing:
        report['stop']='unknown or idle demand, skills or stock | resolve before planning'
        return report
    def run(lost):
        # Availability is a least fixed point. Cycles cannot create a seed.
        balance={k:(0 if k in lost else v) for k,v in stock.items()}
        usable=[r for r in allowed if not {r['id'],r['origin'],r['item']} & lost and
                not isinstance(r['daily'],str)]
        ready=set(s['tools'])-lost
        first=None
        count=0
        waiting={}
        unlocked=set()
        for day in range(1,j['horizon']+1):
            ready.update(k for k in req if balance[k]>=gross[k] and req[k]['reusable'])
            while True:
                prior=len(unlocked)
                for r in usable:
                    k=r['item']
                    if r['id'] in unlocked or not set(r['needs']+req[k]['needs'])<=ready:
                        continue
                    start=waiting.setdefault(r['id'],day)
                    if day-start<r['leadDays']+int((Decimal(r['qualificationHours'])/24).to_integral_value(rounding='ROUND_CEILING')):
                        continue
                    unlocked.add(r['id'])
                    if req[k]['reusable'] and r['daily']>=gross[k]:
                        ready.add(k)
                if prior==len(unlocked):
                    break
            for i in unlocked:
                r=routes[i]
                if not req[r['item']]['reusable']:
                    balance[r['item']]+=r['daily']
            wanted=min(demand,j['quantity']-count)
            possible=wanted
            block=None
            for k in keys:
                if req[k]['critical']:
                    limit=(possible if k in ready else 0) if req[k]['reusable'] else int(balance[k]//gross[k])
                    if limit<possible:
                        possible=limit
                        block=k
            capacity=0 if day in s['maintenance'] else s['capacity']
            if capacity<possible:
                possible=capacity
                block='capacity or maintenance'
            if possible<wanted and first is None:
                first=dict(day=day,item=block,operation=req[block]['operation'] if block in req else cap['operation'])
            for k in keys:
                if not req[k]['reusable'] and req[k]['critical']:
                    balance[k]-=possible*gross[k]
            count+=possible
            if count==j['quantity']:
                break
        short={}
        for k in keys:
            if not req[k]['critical']:
                continue
            gap=(0 if k in ready else gross[k]) if req[k]['reusable'] else max(0,(j['quantity']-count)*gross[k]-balance[k])
            if gap:
                short[k]=dict(amount=gap,unit=req[k]['unit'],release=req[k]['criteria'],
                              alternatives=[r['id'] for r in routes.values() if r['item']==k])
        return dict(output=count,firstBlocked=first,shortfall=short,available=sorted(ready),
                    blockedRoutes=sorted(set(routes)-unlocked))
    loss=set(j['losses'])
    report['baseline']=base=run(set())
    report['outage']=out=run(loss)
    report['unmetPrerequisites']={i:sorted(set(r['needs']+req[r['item']]['needs'])-set(out['available']))
                                  for i,r in routes.items() if i in out['blockedRoutes']}
    report['singleLoss']={k:run({k}) for k in sorted(sources-{'unknown'})}
    report['originGroups']={k:sorted(i for i,r in routes.items() if r['origin']==k) for k in sorted(origins)}
    report['originStatus']='unverified' if unresolved else 'declared, review evidence'
    report['critical']=[k for k,v in report['singleLoss'].items()
                        if v['output']<j['quantity']==base['output']]
    ranked=[]
    for a in j['interventions']:
        restored=run(loss-set(a['restore']))['output']-out['output']
        ranked.append(dict(a,restoresJobs=restored))
    def rank(a):
        return (-a['restoresJobs'],*(float('inf') if isinstance(a[k],str) else a[k] for k in ('cost','hours')))
    report['interventions']=sorted(ranked,key=rank)[:3]
    report['rankingRule']='More restored jobs, then lower cost, then fewer hours. Unknown last per field. Preserve input order for ties.'
    return report

def check_return(parent,delta):
    audit(parent)
    d=load(parent)
    r=load(delta,'return')
    require(all(d[k]==r[k] for k in ('origin','design')) and d['revision']==r['parent']
            and r['revision']!=r['parent'] and digest(read(parent,'manifest.json'))==r['parentHash'],
            'E_REV','return.json','use exact parent and assign a new revision')
    old={a['path']:a['sha256'] for a in d['files']}
    for f in r['files']:
        require(f['sha256']!=old.get(f['path']),'E_DELTA',f['path'],'omit unchanged file')
    return dict(conformant=True,parent=r['parent'],revision=r['revision'],basis=r['basis'],
                status='received | independent review and rebuild required')

def draft(parent):
    audit(parent)
    d=load(parent)
    return dict(origin=d['origin'],design=d['design'],parent=d['revision'],
                parentHash=digest(read(parent,'manifest.json')),revision='',site='',received='',
                missing=[],change='',reason='',files=[],basis='',custody='')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('package',type=Path)
    p.add_argument('--return-dir',type=Path)
    p.add_argument('--draft',action='store_true',help='print an incomplete return form with exact parent')
    p.add_argument('--json',action='store_true')
    args=p.parse_args()
    try:
        if args.draft:
            print(json.dumps(draft(args.package),indent=2))
            return 0
        result=check_return(args.package,args.return_dir) if args.return_dir else audit(args.package)
    except (OSError, ValueError, ArithmeticError, RecursionError, OverflowError) as err:
        result={'conformant':False,'error':str(err) if isinstance(err,Invalid) else 'E_READ | '+str(err)}
    if args.json:
        print(json.dumps(result,default=float,allow_nan=False))
    else:
        def display(data,prefix=''):
            for k,v in data.items():
                if isinstance(v,dict) and v:
                    print(prefix+k)
                    display(v,prefix+'  ')
                else:
                    print(prefix+k+'  '+str(v))
        display(result)
    return 0 if result['conformant'] else 1

if __name__=='__main__':
    sys.exit(main())
