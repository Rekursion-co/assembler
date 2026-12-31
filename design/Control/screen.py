"""The operator's page: a web page on the control computer for any tablet in the workshop. Shows every machine with its state, step, fault and last verdicts; buttons reset, start, stop, "I have turned it", and the job list.
After a stop in the middle of a job: go on, or drop the job. Hand mode moves one axis by 0.1, 1 or 10 mm for each press, or goes one step back along the way it came. An axis whose place is not certain is named until a person has looked at it.
Everybody may look and press Stop. Every other order needs the code from site.json. Without a code the page answers only on the control computer itself.
It is not a safety device: the emergency stop is wired. Orders go through a queue and are done by the control program in its own round. python screen.py --test runs a machine through the page.
"""

import hmac, http.server, ipaddress, json, pathlib, queue, socket, sys, threading, time, urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import runtime as R

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
PAGE = '''<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width"><title>Factory</title><style>
body{font:16px system-ui;margin:0;background:#f4f4f2;color:#1c1c1c}header{position:sticky;top:0;background:#fff;border-bottom:1px solid #bbb;padding:10px 14px;display:flex;gap:16px;align-items:center;flex-wrap:wrap}header b{font-size:20px}
main{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:10px;padding:12px}article{background:#fff;border:1px solid #c9c9c4;border-left:8px solid #8a8a8a;border-radius:6px;padding:10px 12px}article h2{font-size:17px;margin:0 0 2px}
.RUN{border-left-color:#1769aa}.READY{border-left-color:#2e7d32}.FAULT,.NEED_PERSON{border-left-color:#b71c1c;background:#fff4f3}.why{color:#8e1414;font-weight:600;margin:6px 0}.hand{background:#fff3cd;padding:6px;margin:6px 0;border-radius:4px}small{color:#555}
button,select{font:inherit;min-height:42px;padding:0 14px;margin:6px 6px 0 0;border:1px solid #777;border-radius:5px;background:#fafafa}details{margin-top:8px}details div{margin:4px 0}details button{min-height:34px;padding:0 9px}button.stop{background:#b71c1c;color:#fff;border-color:#b71c1c}#lost{display:none;background:#b71c1c;color:#fff;padding:10px 14px;font-weight:600}</style>
<div id=lost>No connection to the control computer. What you see is old.</div><header><b id=sum></b><label><input type=checkbox id=only> only those that need somebody</label><label>Code <input id=code type=password autocomplete=off style="font:inherit;width:7em;min-height:34px"></label><span id=last></span></header><div id=note style="display:none;background:#ffe08a;padding:10px 14px;font-weight:600"></div><div id=ring style="display:none;background:#ffe08a;padding:10px 14px;font-weight:600"></div><div id=air></div><section id=line style="background:#fff;margin:12px;padding:8px 12px"></section><main id=cells></main><main id=m></main><script>
const HAND=(n,v)=>{const b=(a,x,t)=>`<button data-a=${a} data-m="${E(n)}" data-j='${E(JSON.stringify(x))}'>${t}</button>`;return (v.hold?`<div class=hand>${E(v.hold)}. Look at the part and the machine. ${b('go on',null,'Go on')}${b('drop',null,'Drop this job')}</div>`:'')+v.check.map(c=>`<div class=hand>${E(c.axis)}: ${E(c.why)}. Does it stand at ${c.at} ${E(c.unit)}? ${b('seen',c.axis,'Yes')}${b('home',c.axis,'It stands on its home mark')}</div>`).join('')+(v.byhand?`<div class=hand><b>Hand mode</b> ${v.holds?b('let go',null,'Let go of the piece'):''}${v.way?b('back',null,'One step back')+b('here',null,'The tool stands right here: keep this place'):''}${b('auto',null,'End hand mode')}${v.axes.map(a=>`<details data-k="${E(n+a.axis)}" ${open_[n+a.axis]?'open':''}><summary>${E(a.axis)} at ${a.at} ${E(a.unit)}</summary>${[-10,-1,-.1,.1,1,10].map(d=>b('jog',[a.axis,d,null],d>0?'+'+d:d)).join('')}${a.sides>1?[0,1].map(i=>`<div>only side ${i+1}: ${[-.1,.1].map(d=>b('jog',[a.axis,d,i],d>0?'+'+d:d)).join('')}</div>`).join(''):''}${b('home',a.axis,'It stands on its home mark')}</details>`).join('')}</div>`:`<div>${b('hand',null,'Hand mode')}</div>`)};let open_={},typed={};
document.addEventListener('toggle',e=>{if(e.target.dataset&&e.target.dataset.k)open_[e.target.dataset.k]=e.target.open},true);const $=i=>document.getElementById(i),E=s=>String(s).replace(/[&<>"]/g,c=>'&#'+c.charCodeAt(0)+';');let S={},pick={};
const CODE=document.getElementById('code');CODE.value=sessionStorage.code||'';CODE.addEventListener('input',()=>sessionStorage.code=CODE.value);
async function go(m,a,x){const r=await fetch('/do',{method:'POST',headers:{'Content-Type':'application/json','X-Code':encodeURIComponent(CODE.value)},body:JSON.stringify({machine:m,action:a,arg:x})});$('last').textContent=m+' '+a+': '+(r.ok?'sent':await r.text())}
const LINE=L=>`<h2>Product ${E(L.unit||'')}</h2>${L.said?`<div class=why>${E(L.said)}</div>`:''}`+(L.steps.length?L.steps.filter(q=>q.state!='wait'&&q.state!='done').map(q=>`<div class=${q.state=='look'?'why':'hand'}><b>${E(q.step)}</b> ${E(q.machine)} ${q.times}: ${E(q.text||q.word)} ${E(q.why)} ${q.state=='before'||q.state=='after'?`<button data-a="line ok" data-m=line data-x="${E(q.step)}">Done</button>`:q.state=='look'?`<button data-a="line again" data-m=line data-x="${E(q.step)}">Do it again</button><button data-a="line done" data-m=line data-x="${E(q.step)}">A person has finished it</button>`:''}</div>`).join('')+`<small>${L.steps.map(q=>E(q.step)+' '+E(q.word)).join(', ')}</small>`:'')+`<div><button data-a="line begin" data-m=line>New product</button><button data-a="line drop" data-m=line>Give up this product</button></div>`;
const CELL=([n,c])=>{const b=(a,t,x)=>`<button ${a=='cell stop'?'class=stop':''} data-a="${a}" data-m="${E(n)}" data-j='${E(JSON.stringify(x??null))}'>${t}</button>`,q=c.list,w=c.needs?'NEED_PERSON':c.state=='ready'?'READY':c.state=='off'?'':'RUN';
return `<article class="${w}"><h2>Cell ${E(n)}: ${E(c.state)}</h2>${c.say.map(t=>`<div class=${c.needs?'why':'hand'}>${E(t)}</div>`).join('')}${c.answer?`<div class=why>${E(c.answer)}</div>`:''}<div><small>${E(c.said)}</small></div><div>${q.done} done, ${q.scrap} scrap, ${q.left} left, ${q.refused} cannot run yet, ${q.hours} h</div>${c.look.map(r=>`<div class=hand>${E(r.name)}: ${E(r.why)} ${b('list good','It is good',r.nr)}${b('list scrap','Scrap',r.nr)}${b('list again','Make it again',r.nr)}</div>`).join('')}${c.care.map(r=>`<div class=${r.due?'why':'hand'}>${E(r.ask)}${r.buttons?' '+b('care yes','Yes',r.nr)+b('care no','No',r.nr):''} <small>${r.due?'no new job begins before that':'within '+r.days+' days'}${r.last?', last time '+E(r.last):''}</small></div>`).join('')}<div>${b('cell stop','Stop')}${b('cell reset','Reset')}${b('cell start','Start')}${c.types?`<input class=typed id="typed ${E(n)}" data-n="${E(n)}" inputmode=decimal placeholder="mm" value="${E(typed[n]||'')}" style="font:inherit;width:7em;min-height:38px"> `:''}${b('cell done','Done here')}</div>${c.strip?`<div><small>sheet of the coil: ${c.strip.mm?c.strip.mm+' mm':'not typed yet'}</small> ${b('cell strip','A new coil is in')}</div>`:''}<div>${b(c.going?'list pause':'list go',c.going?'Pause the list':'Go')}${b('cell go on','Go on')}${b('cell seen','The axes stand where the page says')}${c.now.map(r=>b('cell drop',c.now.length>1?'Drop '+r.name:'Drop this job',r.nr)).join('')}</div><details data-k="${E('cell'+n)}" ${open_['cell'+n]?'open':''}><summary>Units and list</summary>${c.units.map(u=>`<div>${E(u.name)}: ${E(u.state)} <small>${E(u.job)} ${E(u.say)}</small></div>`).join('')}${c.next.map(r=>`<div>next: ${E(r.name)} ${b('list skip','Skip',r.nr)}</div>`).join('')}${c.last.map(r=>`<div>${E(r.state)}: ${E(r.name)}, ${r.minutes} min ${E(r.why)} ${b('list again','Make it again',r.nr)}</div>`).join('')}${c.refused.map(r=>`<div><small>${r.count} cannot run: ${E(r.why)}</small></div>`).join('')}</details></article>`};
function draw(){$('note').textContent=S.note||'';$('note').style.display=S.note?'block':'none';const G=S.ring||{};$('ring').style.display=G.text?'block':'none';$('ring').innerHTML=G.text?E(G.text)+(G.ask?' <button data-a="one way" data-m=drives>Go on without the second way</button>':'')+(G.said?` <span class=why>${E(G.said)}</span>`:''):'';const W=S.air||{rows:[]};$('air').innerHTML=W.rows.map(r=>`<div style="background:${r.stops?'#b71c1c;color:#fff':'#ffe08a'};padding:10px 14px;font-weight:600;margin-top:2px">${r.stops?'NOTHING NEW BEGINS. ':''}${E(r.text[0].toUpperCase()+r.text.slice(1))}${r.ask.map(b=>` <button data-a="${b.order}" data-m=air data-x="${E(r.name)}">${E(b.word)}</button>`).join('')}</div>`).join('')+(W.said?`<div style="background:#ffe08a;padding:10px 14px" class=why>${E(W.said)}</div>`:'');const M=Object.entries(S.machines),bad=M.filter(([,v])=>v.needs);$('sum').textContent=(S.safe?'':'EMERGENCY STOP  ')+bad.length+' need somebody, '+M.filter(([,v])=>v.state=='RUN').length+' of '+M.length+' running';const F=document.activeElement;if(F.tagName=='SELECT')return;
$('line').innerHTML=S.line?LINE(S.line):'';$('cells').innerHTML=Object.entries(S.cells||{}).map(CELL).join('');if(F.className=='typed'&&$(F.id)){const i=$(F.id);i.focus();i.setSelectionRange(9,9)}$('m').innerHTML=M.filter(([,v])=>!$('only').checked||v.needs).sort((a,b)=>b[1].needs-a[1].needs).map(([n,v])=>`<article class=${v.state}><h2>${E(n)}</h2><small>${v.word}${v.job?`, ${E(v.job)}, step ${v.step} of ${v.steps}`:''}</small>${v.fault?`<div class=why>${E(v.fault)}</div>`:''}${v.said?`<div class=why>${E(v.said)}</div>`:''}${v.hand.map(h=>`<div class=hand>Turn ${E(h.axis)} to ${h.to} ${h.unit} <button data-a=turned data-x="${E(h.axis)}" data-m="${E(n)}">Done</button></div>`).join('')}${v.doing?`<div><small>${E(v.doing)}</small></div>`:''}${v.serves?`<div class=hand>${E(v.serves)} <button data-a=release data-m="${E(n)}">Finish</button></div>`:''}${v.waits?`<div class=hand>${E(v.waits)} ${v.asks?`<button data-a=release data-m="${E(n)}">Done, go on</button>`:''}</div>`:''}${v.results.map(r=>`<div><small>${r.ok===true?'good':r.ok===false?'BAD':'unclear'}: ${E(r.check)} ${E(r.value??'')}</small></div>`).join('')}<div><button class=stop data-a=stop data-m="${E(n)}">Stop</button><button data-a=reset data-m="${E(n)}">Reset</button><button data-a=start data-m="${E(n)}">Start</button></div><div><select data-m="${E(n)}">${v.jobs.map(j=>`<option ${pick[n]==j?'selected':''}>${E(j)}</option>`).join('')}</select><button data-a=job data-m="${E(n)}">Give job</button>${v.teaches?`<button data-a=teach data-m="${E(n)}">Teach the camera with the test piece</button>`:''}</div>${HAND(n,v)}</article>`).join('')}
document.body.addEventListener('input',e=>{if(e.target.className=='typed')typed[e.target.dataset.n]=e.target.value});document.body.addEventListener('click',e=>{const d=e.target.dataset;if(d.a=='cell done'&&typed[d.m]){const x=Number(typed[d.m].trim().replace(',','.'));delete typed[d.m];go(d.m,d.a,Number.isFinite(x)?x:null)}else if(d.a)go(d.m,d.a,d.a=='job'?e.target.previousElementSibling.value:d.a=='line begin'?'SB8-'+new Date().toISOString().slice(0,16).replace(/[-:T]/g,''):d.j!==undefined?JSON.parse(d.j):d.x)});document.body.addEventListener('change',e=>{if(e.target.tagName=='SELECT'){pick[e.target.dataset.m]=e.target.value;e.target.blur()}});
async function loop(){try{const r=await fetch('/state',{signal:AbortSignal.timeout(2000)});S=await r.json();$('lost').style.display='none';draw()}catch(e){$('lost').style.display='block'}setTimeout(loop,700)}loop()</script>'''
WORD = dict(
    SAFE_OFF='power off, press reset',
    STANDBY='standing by, press start',
    ENERGISE='switching on',
    READY='ready',
    RUN='running',
    STOPPING='stopping',
    FAULT='fault',
    NEED_PERSON='a person must look',
)


LINE = ('line begin', 'line ok', 'line again', 'line done', 'line drop')
WRONG, PAUSE = 5, 30.0  # after so many wrong codes nobody can give orders for so many seconds. Stop always works
HANDS = ('jog', 'hand', 'auto', 'home', 'seen', 'go on', 'drop', 'back', 'let go', 'here')


class Screen:
    """serve() starts the page. The control program calls tick() in each round: it takes the orders and writes a new picture of the state."""

    def __init__(s, plant, line=None, cells=None):
        """cells: name -> panel.Panel, the cells beside the line"""
        s.P = plant
        s.line = line
        s.cells = cells or {}
        s.q = queue.Queue()
        s.text = b'{}'
        s.n = 0
        s.done = 0
        s.res = {n: [] for n in plant.m}
        s.said = {}  # why the last order in hand mode was not done
        s.note = ''  # a line in yellow above all machines
        s.gate = None  # ring.Gate, when a second cable leads to the drives
        s.air = None  # air.Air, when somebody reads the thermometers of the cabinets
        s.tick()

    def tick(s):
        while not s.q.empty():
            n, a, x = s.q.get()
            if a in LINE:
                s.said['line'] = (
                    s.line.begin(x)
                    if a == 'line begin'
                    else (
                        s.line.drop()
                        if a == 'line drop'
                        else s.line.ok(x) if a == 'line ok' else s.line.decide(x, a.split()[1])
                    )
                )
                continue
            if n == 'drives':
                s.said[n] = s.gate.accept()
                continue
            if n == 'air':
                s.said[n] = s.air.accept(a, x)
                continue
            if n in s.cells:
                s.said[n] = s.cells[n].do(a, x)
                continue
            m = s.P.m[n]
            if a == 'reset':
                m.reset = True
            elif a == 'start':
                m.start = True
            elif a == 'stop':
                m.stop = True
            elif a == 'release':
                m.release = True
            elif a == 'job':
                s.P.ask(n, x)
            elif a == 'teach':
                s.P.ask(n, R.JOB, teach=True)
            elif a in HANDS:
                s.said[n] = (
                    s.P.jog(n, *x)
                    if a == 'jog'
                    else {
                        'hand': lambda: m.by_hand(True),
                        'auto': lambda: m.by_hand(False),
                        'home': lambda: m.at_home(x),
                        'seen': lambda: m.seen(x),
                        'go on': m.go_on,
                        'drop': m.drop,
                        'back': m.back,
                        'let go': m.let_go,
                        'here': m.here,
                    }[a]()
                ) or ''
            elif a == 'turned':
                [s.P.bus.turned(d) for d in m.cfg['axes'][x]['drives']]
        for r in s.P.j.lines[s.done :]:
            if 'check' in r:
                s.res[r['machine']] = [*s.res[r['machine']], r][-3:]
        s.done = len(s.P.j.lines)
        s.n += 1
        if s.n % 20 != 1:
            return  # five times a second is enough
        h = getattr(s.P.bus, 'hand', {})
        out = {}
        for n, m in s.P.m.items():
            H_ = [
                dict(axis=a, to=round(h[d]['ask'] / c['per_mm'], 2), unit=c['unit'])
                for a, c in m.cfg['axes'].items()
                if c['kind'] == 'hand'
                for d in c['drives']
                if h.get(d, {}).get('ask') is not None
            ]
            out[n] = dict(
                state=m.state,
                word=WORD.get(m.state, m.state),
                job=m.job,
                step=m.k,
                steps=len(m.cfg['moves'].get(m.job, [])) if m.job else 0,
                fault=m.latch or m.fault,
                serves=m.serving['text'] if m.serving else m.saying or '',
                waits=m.at_wait
                and (m.at_wait if s.asks(m) else f'stands still for the step "{m.at_wait}" of its neighbour'),
                asks=s.asks(m),
                teaches=bool(m.cfg.get('teach')),
                hand=H_,
                results=[dict(check=r['check'], ok=r['ok'], value=r['value']) for r in s.res[n]],
                jobs=[
                    q for q in m.cfg['moves'] if q.removesuffix(' (way back)') in (R.JOB, *m.cfg.get('products', ()))
                ],
                needs=bool(H_ or m.hold or m.check or m.at_wait and s.asks(m)) or m.state in ('FAULT', 'NEED_PERSON'),
                hold=m.hold,
                way=bool(m.trail),
                byhand=m.hand,
                holds=bool(m.held or m.locked),
                doing=m.doing,
                said=s.said.get(n, ''),
                check=[
                    dict(axis=a, why=w, at=round(m.goal[a], 2), unit=m.cfg['axes'][a]['unit'])
                    for a, w in m.check.items()
                ],
                axes=(
                    [
                        dict(axis=a, at=round(m.goal[a], 2), unit=c['unit'], sides=len(c['drives']))
                        for a, c in m.cfg['axes'].items()
                        if c['kind'] != 'hand'
                    ]
                    if m.hand
                    else []
                ),
            )
        s.text = json.dumps(
            dict(
                safe=bool(s.P.bus.safety()),
                note=s.note,
                ring=s.gate and s.gate.view() | {'said': s.said.get('drives', '')},
                air=s.air and dict(rows=s.air.view(), said=s.said.get('air', '')),
                machines=out,
                line=s.line and s.line.view() | {'said': s.said.get('line', '')},
                cells={n: c.view() | {'answer': s.said.get(n, '')} for n, c in s.cells.items()},
            ),
            default=str,
        ).encode()

    def asks(s, m):
        """Is it a person that the machine waits for? Not when the line is at work: then only the neighbour lets it go on."""
        return bool(m.at_wait) and (not (s.line and s.line.unit) or m.at_wait not in s.line.st)

    def order(s, b):
        """Checks an order before it goes to the control program. Gives '' or what is wrong with it."""
        try:
            n, a, x = b['machine'], b['action'], b.get('arg')
        except (KeyError, TypeError, AttributeError):
            return 'order not understood'
        if n == 'line' and a in LINE and s.line:
            if a not in ('line begin', 'line drop') and x not in s.line.st:
                return 'no such step'
            s.q.put((n, a, x))
            return ''
        if n == 'drives' and a == 'one way' and s.gate:
            s.q.put((n, a, x))
            return ''
        if n == 'air' and s.air:
            why = s.air.may(a, x)
            if not why:
                s.q.put((n, a, x))
            return why
        if n in s.cells:
            why = s.cells[n].may(a, x)
            if not why:
                s.q.put((n, a, x))
            return why
        if n not in s.P.m:
            return 'no such machine'
        if a in ('job', 'teach', 'drop') and getattr(s.P.m[n], 'cell', None):
            return 'the jobs of a cell come from its list: use the buttons of the cell'
        if a not in ('reset', 'start', 'stop', 'job', 'teach', 'turned', 'release', *HANDS):
            return 'no such order'
        if a == 'job' and x not in s.P.m[n].cfg['moves']:
            return 'no such job'
        if a == 'release' and s.P.m[n].at_wait and not s.asks(s.P.m[n]):
            return 'its neighbour has not finished'
        if a == 'job' and x.removesuffix(' (way back)') not in (R.JOB, *s.P.m[n].cfg.get('products', ())):
            return 'a trial for the computer only'
        if a == 'job' and (s.P.m[n].held or s.P.m[n].locked) and not x.endswith('(way back)'):
            return 'it still holds a piece: take it in hand mode first'
        if a in ('job', 'teach') and s.gate and not str(x).endswith('(way back)') and (why := s.gate.blocked()):
            return why
        if a in ('job', 'teach') and s.air and not str(x).endswith('(way back)') and (why := s.air.blocked()):
            return why
        if a == 'teach' and not s.P.m[n].cfg.get('teach'):
            return 'no camera to teach here'
        if a in ('job', 'teach') and s.P.m[n].state != 'READY':
            return 'machine is not ready'
        if a == 'turned' and s.P.m[n].cfg['axes'].get(x, {}).get('kind') != 'hand':
            return 'no such hand wheel'
        if a in ('home', 'seen') and x not in s.P.m[n].cfg['axes']:
            return 'no such axis'
        if a == 'home' and not (s.P.m[n].hand or x in s.P.m[n].check):
            return 'only in hand mode'
        if a == 'jog' and not (
            isinstance(x, list)
            and len(x) == 3
            and x[0] in s.P.m[n].cfg['axes']
            and isinstance(x[1], (int, float))
            and 0 < abs(x[1]) <= 10
            and x[2] in (None, 0, 1)
        ):
            return 'no such move'
        s.q.put((n, a, x))
        return ''

    def serve(s, port=8080, host='', code=''):
        S = s
        host = host if code else '127.0.0.1'
        names = {'localhost', socket.gethostname().lower(), socket.gethostname().lower() + '.local'}
        miss, gate = [0, 0.0], threading.Lock()

        def ours(name):
            """Asked by its address or its own name? A foreign name that points here is a trick of another web page."""
            name = (name or '').lower()
            name = name[1:].split(']')[0] if name.startswith('[') else name.split(':')[0]
            try:
                return bool(ipaddress.ip_address(name))
            except ValueError:
                return name in names

        def allowed(got):
            """'' or why this order is not taken."""
            if not code:
                return ''
            with gate:
                if time.monotonic() < miss[1]:
                    return 'too many wrong codes, wait half a minute'
                if hmac.compare_digest(str(got or '').encode(), str(code).encode()):
                    miss[0] = 0
                    return ''
                miss[0] += 1
                if miss[0] >= WRONG:
                    miss[:] = 0, time.monotonic() + PAUSE
                return 'wrong code'

        class R(http.server.BaseHTTPRequestHandler):
            def give(r, code, b, kind):
                r.send_response(code)
                r.send_header('Content-Type', kind)
                r.send_header('Content-Length', str(len(b)))
                r.send_header('Cache-Control', 'no-store')
                r.end_headers()
                r.wfile.write(b)

            def do_GET(r):
                if not ours(r.headers.get('Host')):
                    r.send_error(403)
                    return
                (
                    r.give(200, S.text, 'application/json')
                    if r.path == '/state'
                    else r.give(200, PAGE.encode(), 'text/html; charset=utf-8') if r.path == '/' else r.send_error(404)
                )

            def do_POST(r):
                n = int(r.headers.get('Content-Length') or 0)
                if not ours(r.headers.get('Host')):
                    r.send_error(403)
                    return
                if r.path != '/do' or not 0 < n <= 2000 or 'application/json' not in r.headers.get('Content-Type', ''):
                    r.send_error(400)
                    return  # a page from elsewhere cannot send this kind without asking first
                no = ''
                try:
                    b = json.loads(r.rfile.read(n))
                    if not (
                        isinstance(b, dict) and b.get('action') in ('stop', 'cell stop')
                    ):  # everybody may stop a machine
                        no = allowed(r.headers.get('X-Code'))
                    w = no or S.order(b)
                except ValueError:
                    w = 'order not understood'
                r.give(403 if no else 400 if w else 200, w.encode(), 'text/plain; charset=utf-8')

            def log_message(r, *a):
                pass

        s.web = http.server.ThreadingHTTPServer((host, port), R)
        threading.Thread(target=s.web.serve_forever, daemon=True).start()
        return s.web.server_address[1]


def test():
    from runtime import Plant
    from sim import SimBus

    C = json.loads((H / 'plant.json').read_text(encoding='utf-8'))
    names = ['N04', 'N05', 'E-Distribution', 'N16']
    c = dict(machines={n: C['machines'][n] for n in names}, interlocks=[])
    b = SimBus(c)
    P = Plant(c, b)
    s = Screen(P)
    port = s.serve(0, '127.0.0.1')
    bad = []
    u = f'http://127.0.0.1:{port}'
    stop = [False]

    def loop():
        while not stop[0]:
            P.tick()
            s.tick()
            time.sleep(0.0002)

    t = threading.Thread(target=loop, daemon=True)
    t.start()
    state = lambda: json.loads(urllib.request.urlopen(u + '/state').read())

    def do(m, a, x=None, kind='application/json'):
        try:
            return urllib.request.urlopen(
                urllib.request.Request(
                    u + '/do', json.dumps(dict(machine=m, action=a, arg=x)).encode(), {'Content-Type': kind}
                )
            ).status
        except urllib.error.HTTPError as e:
            return e.code

    def until(f, sec=15.0):
        t0 = time.time()
        while time.time() - t0 < sec:
            if f(state()['machines']):
                return True
            time.sleep(0.02)
        return False

    ok = lambda v, w: v or bad.append(w)
    ok(b'<!doctype html>' in urllib.request.urlopen(u + '/').read(), 'no page')
    ok(do('N99', 'start') == 400, 'unknown machine taken')
    ok(do('N04', 'blow') == 400, 'unknown order taken')
    ok(do('N04', 'job', 'nominal') == 400, 'job taken before the machine is ready')
    ok(do('N04', 'start', None, 'text/plain') == 400, 'order from another page taken')
    until(lambda M: M['N04']['state'] == 'SAFE_OFF', 3)
    do('N04', 'reset')
    ok(until(lambda M: M['N04']['state'] == 'STANDBY'), 'reset does nothing')
    do('N04', 'start')
    ok(until(lambda M: M['N04']['state'] == 'READY'), 'start does nothing')
    ok(do('N04', 'job', 'nominal') == 200, 'job refused')
    ok(until(lambda M: M['N04']['state'] == 'RUN' and M['N04']['step'] > 1), 'job does not run')
    do('N04', 'stop')
    ok(until(lambda M: M['N04']['state'] != 'RUN'), 'stop does nothing')
    ok(state()['machines']['N05']['state'] == 'SAFE_OFF', 'another machine moved')
    b.safe = False
    ok(until(lambda M: not state()['safe']), 'emergency stop not shown')
    ok(s.web.server_address[0] == '127.0.0.1', 'open to the network')
    s.web.shutdown()
    s.web.server_close()
    s.serve(0, '')  # nobody has set a code
    ok(s.web.server_address[0] == '127.0.0.1', 'without a code the page is open to the whole network')
    s.web.shutdown()
    s.web.server_close()
    u = f"http://127.0.0.1:{s.serve(0, '127.0.0.1', '48213377')}"

    def ask(a, got=None, name=None):
        h = {'Content-Type': 'application/json'} | ({'X-Code': got} if got else {}) | ({'Host': name} if name else {})
        try:
            q = urllib.request.Request(u + '/do', json.dumps(dict(machine='N05', action=a, arg=None)).encode(), h)
            return urllib.request.urlopen(q).status
        except urllib.error.HTTPError as e:
            return e.code

    ok(ask('start') == 403, 'an order without the code is taken')
    ok(ask('start', '48213378') == 403, 'an order with a wrong code is taken')
    ok(ask('start', '48213377') == 200, 'the right code is refused')
    ok(ask('stop') == 200, 'stop needs a code')
    ok(ask('start', '48213377', 'evil.example') == 403, 'an order under a foreign name is taken')
    [ask('start', str(i)) for i in range(WRONG)]
    ok(ask('start', '48213377') == 403, 'codes can be tried without end')
    ok(ask('stop') == 200, 'stop does not work during the pause')
    stop[0] = True
    t.join(2)
    s.web.shutdown()
    s.web.server_close()
    print(f'operator page: 21 checks, wrong {len(bad)}', bad)
    return bad


def test_cell():
    """A job of a cell through the page: the buttons, the person at the hatch, stop, go on, and orders that must not be taken."""
    import cells, panel, shop, simcell

    P, B, K, man = simcell.world(['Gauge'])
    S = shop.shop(K['Gauge'])
    s = Screen(P, cells={'Gauge': panel.Panel(K['Gauge'], S)})
    u = f"http://127.0.0.1:{s.serve(0, '127.0.0.1', '48213377')}"
    P.m['Gauge'].cfg['axes']  # one unit, named like its cell
    stop, bad, n = [False], [], [0]

    def loop():
        while not stop[0]:
            P.tick(0.05)
            S.tick(0.05)
            s.tick()
            time.sleep(0.0001)

    t = threading.Thread(target=loop, daemon=True)
    t.start()

    def do(a, x=None, m='Gauge', code='48213377'):
        h = {'Content-Type': 'application/json'} | ({'X-Code': code} if code else {})
        try:
            q = urllib.request.Request(u + '/do', json.dumps(dict(machine=m, action=a, arg=x)).encode(), h)
            return urllib.request.urlopen(q).status
        except urllib.error.HTTPError as e:
            return e.code

    def see():
        return json.loads(urllib.request.urlopen(u + '/state').read())['cells']['Gauge']

    def until(f, sec=30.0):
        t0 = time.time()
        while time.time() - t0 < sec:
            if f(see()):
                return True
            time.sleep(0.01)
        return False

    def ok(v, w):
        n[0] += 1
        v or bad.append(w)

    ok(until(lambda c: c['state'] == 'off'), 'the cell is not off at the start')
    B.w['Gauge'].ok = True  # the blue button at the cell
    do('cell reset')
    ok(until(lambda c: 'Press Start' in c['say']), 'reset does nothing')
    do('cell start')
    ok(until(lambda c: c['state'] == 'ready'), 'start does nothing')
    ok(S.add('x', dict(list='never played', par={})), 'a job that was never played is on the list')
    ok(until(lambda c: c['refused'] and c['refused'][0]['count'] == 1), 'the page does not say what cannot run')
    S.add('bearing block', dict(list='bearing block', par=dict(metal='alu')))
    ok(until(lambda c: any('Press Go' in w for w in c['say'])), 'the page does not ask for Go')
    ok(do('list go', None, 'Gauge', None) == 403, 'the list starts without the code')
    do('list go')
    ok(
        until(lambda c: c['state'] == 'waiting for a person' and 'Lay bearing block' in c['say'][0]),
        'the page does not say what to do',
    )
    ok(until(lambda c: 'Open at the cell' in c['say'][0]), 'the page does not say how the hatch opens')
    w = B.w['Gauge']
    w.shut = False
    time.sleep(0.1)
    w.shut = w.ok = True
    do('cell done')
    ok(until(lambda c: c['state'] == 'running'), 'Done here does nothing')
    ok(do('cell drop') == 400, 'a running job is dropped')
    ok(do('job', 'x', 'Gauge') == 400, 'a unit of a cell takes a job beside the list')
    ok(do('list again', 77) == 400 and do('list again', '1') == 400, 'a job that is not on the list is made again')
    ok(do('cell blow') == 400, 'unknown order taken')
    ok(do('cell stop', None, 'Gauge', None) == 200, 'stop needs a code')
    ok(
        until(lambda c: c['state'] == 'stopped' and not c['going'] and any('Go on or Drop' in x for x in c['say'])),
        'the page does not ask how to go on',
    )
    do('cell go on')
    ok(until(lambda c: c['state'] == 'running'), 'go on does nothing')
    man.tick(K['Gauge'])
    t0 = time.time()
    # a busy computer needs more than a minute
    while S.count()['done'] < 1 and time.time() - t0 < 300 and not P.m['Gauge'].latch:
        man.tick(K['Gauge'])
        time.sleep(0.005)
    ok(
        until(lambda c: c['list']['done'] == 1 and c['last'][0]['name'] == 'bearing block', 5),
        'the finished piece is not counted',
    )
    stop[0] = True
    t.join(2)
    s.web.shutdown()
    s.web.server_close()
    print(f'page of a cell: {n[0]} checks, wrong {len(bad)}', bad)
    return bad


def test_size():
    """A size that a person has measured, typed on the page: nothing goes on without it, and a slip of the finger is not taken."""
    import cells, panel, shop, simcell

    P, B, K, man = simcell.world(['Lathe'])
    S = shop.shop(K['Lathe'])
    S.care.rest()  # the float of the coolant is asked for before the first job
    p = panel.Panel(K['Lathe'], S)
    q, w, m, bad = K['Lathe'].q, B.w['Lathe'], P.m['Lathe'], []
    name, plan = next((n, t) for n, t in q['turned'].items() if any(o.get('fit') for o in t['sides'][0]['ops']))
    par = next(r[2] for r in q['work'] if r[1] == name)
    w.tray = 1 if par['metal'] == 'steel' else 2
    S.add('x', dict(list=name, par=par))
    simcell.up(P, B, 0.05)
    p.do('list go')

    def until(f):
        for _ in range(20000):
            if f():
                return True
            P.tick(0.05)
            S.tick(0.05)
            if not m.number:
                man.tick(K['Lathe'])
        return False

    ok = lambda v, t: v or bad.append(t)
    ok(until(lambda: m.number), f'nobody is asked for a size: {m.words()}')
    r, k = m.number, m.k
    v = p.view()
    ok(v['types'] and 'How many mm' in v['say'][0], 'the page shows no field for the size')
    for x, why in ((None, 'Type the size'), (r['value'] + 10, 'cannot be right'), (0, 'cannot be right'), ('28', 'number'), (float('nan'), 'number'), (True, 'number')):  # fmt: skip
        ok(why in p.do('cell done', x), f'{x} is taken as a size')
        for _ in range(40):
            P.tick(0.05)
    ok(m.k == k and m.number is r, 'it goes on without a size')
    ok(p.do('cell done', r['value'] + 0.04) == '', 'a good size is not taken')
    ok(until(lambda: w.cuts and m.k > max(w.cuts)[1]) and abs(max(w.cuts.items())[1][1] - 0.02) < 0.002, 'the last cut does not take off what is too much')  # fmt: skip
    print(f'size on the page: 12 checks, wrong {len(bad)}', bad)
    return bad


if __name__ == '__main__':
    import urllib.error

    if '--test' in sys.argv:
        sys.exit(1 if test() + test_cell() + test_size() else 0)
    print(__doc__)
