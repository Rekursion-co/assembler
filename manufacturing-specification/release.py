"""Build the workshop kit. Only explicitly selected source paths enter the kit."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
import markdown
from fixtures import VERSION, TAG, DATE, HERE, TOOLS, inventory, digest, dump, write, examples
from printshop import manual, workshop

OUT=HERE/'out'
ZIP=f'rekursion-{VERSION}.zip'
BASE=f'specification/{VERSION}/'
DESIGN='build/trial-bobbin/T1/'
FILES=['check.py','verify.py','schemas/manifest.schema.json','schemas/return.schema.json',
       'tests/test_kit.py','forms/measurements.csv','forms/plan.md','forms/return.md']
DOCS=['specification.md','mapping.md','CHANGELOG.md','LICENCES.md','dependencies.md','exchange.md']
def cp(a,b):
    b.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(a,b)

def html(md):
    return markdown.markdown(md,extensions=['tables','fenced_code'])

def site_page(name,title,subtitle,body,actions='',art=False):
    mark='<a href="/"><img alt="" src="/assets/fold-ivory.svg">rekursion</a>'
    nav=f'<header><nav>{mark}<a href="/build/">Build</a><a href="/specification/">Specification</a></nav></header>'
    return f"""<!doctype html><html lang="en-AU"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex">
<title>{name} | Rekursion</title><style>{(HERE/'site/style.css').read_text()}</style>
{nav}<div class="hero"><div class="inside {'grid' if art else ''}"><div>
<div class="k">Release candidate &nbsp; / &nbsp; {VERSION}</div><h1>{title}</h1><p>{subtitle}</p>
{actions}</div>{(HERE/'site/bobbin.svg').read_text(encoding='utf8') if art else ''}</div></div>
<main>{body}</main><footer><div class="inside">Rekursion &nbsp; / &nbsp; Digital example only.
<a href="/specification/catalogue.json">Version history</a></div></footer></html>"""

def web(site,kit,archive,sha):
    folder=site/BASE
    for f in [ZIP,ZIP+'.sha256', 'files.txt','release.json']:
        cp(archive/f,folder/f)
    for f in ['quick-start.pdf','specification.pdf','forms/test-sheet.pdf','forms/report.pdf',
              'forms/return.md','forms/plan.md','schemas/manifest.schema.json','schemas/return.schema.json',
              'tests/test_kit.py','CHANGELOG.md','exchange.md']:
        cp(kit/f,folder/f)
    cp(kit/'design/T1/drawing.pdf',site/DESIGN/'drawing.pdf')
    dump(site/'specification/catalogue.json',dict(asOf=DATE,versions=[
        dict(version=VERSION,status='release candidate',path='/'+BASE,supersededBy=None,withdrawn=None)]))
    size=(archive/ZIP).stat().st_size
    actions=f"""<div class="actions"><a href="/{BASE}{ZIP}" download>Download the offline kit</a>
    <a href="/{BASE}">Read the specification</a><a href="/build/#return">Return a result</a></div>"""
    intro=site_page('Build and specification','Can your workshop make this?',
        "Start with a drawing, the materials you can get and the tools you already have. Find what's missing, test a replacement and send the next workshop a better design.",
        f"""<section><h2>What happens when a mill stops?</h2><p>Two sellers use the same wire mill. In this synthetic exercise both stop delivering. The workshop uses 14 metres a day for 90 days. It has 42 metres of qualified stock. A local substitute still needs testing.</p>
        <div class="facts"><div><strong>1,260 m</strong>required</div><div><strong>Day 4</strong>first interruption</div><div><strong>1,218 m</strong>shortfall</div></div></section>
        <section><h2>Four questions for one job</h2><ol><li>Can we make, inspect and repair this here?</li><li>Which loss stops work first and how do we recover?</li><li>Can we equip another shop and still fill our own orders?</li><li>Can we test their improvement here and reverse it?</li></ol>
        <p><a href="/build/">Try the passive fixture</a> or open the <a href="/{BASE}quick-start.pdf">two-page guide</a>.</p></section>
        <section><h2>Check your copy</h2><p>{size:,} bytes. Confirm this SHA-256 with the sender separately before extraction.</p><code>{sha}</code>
        <p>Tests on real parts and a review by another workshop are pending.</p></section>""",actions,True)
    write(site/'specification/index.html',intro)
    links=['specification.pdf','schemas/manifest.schema.json','schemas/return.schema.json','tests/test_kit.py',
           'CHANGELOG.md','files.txt',ZIP,ZIP+'.sha256','release.json']
    index=''.join(f'<li><a href="{n}">{n}</a></li>' for n in links)
    text=(kit/'specification.md').read_text(encoding='utf8').split('\n',1)[1]
    write(folder/'index.html',site_page('Implementer reference','Manufacturing specification',
        'Start with a design. Add records only for the claims you make.',
        f'<section><h2>Version {VERSION}</h2><ul>{index}</ul><p>{size:,} bytes</p><code>{sha}</code></section><article>{html(text)}</article>'))
    write(site/'build/index.html',site_page('Workshop','Check the first part.',
        'Begin with a smooth shaft, a gauge and the T1 drawing. Keep everything unpowered.',
        f"""<section><h2>Trial bobbin</h2><p>Allow 30 to 60 minutes with finished parts. Bring two stands, two washers, one bobbin, bushes, collars, clamps, a flat base and a smooth 8 mm shaft. Measure the shaft before fitting anything.</p>
        <p><a href="/{DESIGN}">View T1 and its drawing</a> &nbsp; <a href="/{BASE}quick-start.pdf">Quick start</a> &nbsp; <a href="/{BASE}forms/test-sheet.pdf">Test sheet</a></p></section>
        <section id="return"><h2>Return a result</h2><p>Keep the original. Mark missing tools and failures. Copy the <a href="/{BASE}forms/plan.md">blank plan</a> and <a href="/{BASE}forms/return.md">return form</a> or print the <a href="/{BASE}forms/report.pdf">one-page report</a>. Send changed files, raw readings and parent digest back on separate media or as an issue.</p>
        <a href="/{BASE}exchange.md">Follow the synthetic exchange</a></section>""",actions,True))
    write(site/DESIGN/'index.html',site_page('Trial bobbin T1','A passive fit check.',
        'Revision T1 is the only design proposed for field review. Both washer variations are simulations.',
        '<section><a href="drawing.pdf">Open the dimensioned drawing</a></section><article>'+
        html((kit/'design/T1/README.md').read_text().split('\n',1)[1])+'</article>',actions))

def build(root):
    kit=root/'kit'
    for name in FILES:
        cp(HERE/name,kit/name)
    for name in DOCS:
        cp(HERE/'docs'/name,kit/name)
    examples(kit)
    workshop(kit)
    md=(kit/'specification.md').read_text(encoding='utf8')
    manual(kit/'specification.pdf',md)
    style=(HERE/'site/style.css').read_text()
    for name in ['specification','exchange']:
        write(kit/(name+'.html'),f'<!doctype html><html lang="en-AU"><meta charset="utf-8"><title>{name}</title><style>{style}</style><main><article>'+
              html((kit/(name+'.md')).read_text(encoding='utf8'))+'</article></main></html>')
    write(kit/'START.html',f"""<!doctype html><html lang="en-AU"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Rekursion | Offline workshop</title><style>{style}</style><main><article>
<strong>REKURSION &nbsp; / &nbsp; RELEASE CANDIDATE {VERSION}</strong><h1>Check the shaft first.</h1>
<p>Read the <a href="quick-start.pdf">two-page guide</a> and <a href="design/T1/drawing.pdf">drawing</a>.
Cold dimensional check only. No powered test. Not tested on real parts.</p>
<p><a href="forms/plan.md">Plan</a> · <a href="forms/test-sheet.pdf">Test sheet</a> · <a href="forms/report.pdf">Report</a> · <a href="forms/return.md">Return form</a></p>
<h2>Verify this copy</h2><p>Compare the ZIP with a digest obtained separately from the sender. Use trusted Python 3.10 or later from the kit directory.</p>
<pre>python -I -B verify.py
python -I -B check.py design/T1
python -I -B check.py synthetic/wire
python -I -B tests/test_kit.py</pre>
<p><a href="exchange.html">Run the synthetic exchange</a> · <a href="specification.html">Implementer reference</a> · <a href="specification.pdf">Print specification</a></p>
<p><a href="mapping.md">Sources</a> · <a href="dependencies.md">Prerequisites and limits</a> · <a href="LICENCES.md">Rights</a> · <a href="CHANGELOG.md">Change process</a></p></article></main></html>""")
    # The manifest inventories exclude their own manifest.json, the ZIP list includes them.
    files=sorted(p.relative_to(kit).as_posix() for p in kit.rglob('*') if p.is_file())
    write(kit/'SHA256SUMS.txt',''.join(digest((kit/n).read_bytes())+'  '+n+'\n' for n in files))
    files=sorted(files+['SHA256SUMS.txt'])
    archive=root/'archive'
    write(archive/'files.txt','\n'.join(files)+'\n')
    with zipfile.ZipFile(archive/ZIP,'w') as z:
        for n in files:
            data=(kit/n).read_bytes()
            assert not data.startswith(b'version https://git-lfs.github.com/spec/')
            info=zipfile.ZipInfo(n,(2026,12,21,0,0,0))
            info.create_system=3
            z.writestr(info,data,zipfile.ZIP_DEFLATED,compresslevel=9)
    sha=digest((archive/ZIP).read_bytes())
    write(archive/(ZIP+'.sha256'),sha+'  '+ZIP+'\n')
    dump(archive/'release.json',dict(version=VERSION,source='v'+VERSION,tooling=TAG,status='RELEASE CANDIDATE',
        bytes=(archive/ZIP).stat().st_size,sha256=sha,entries=len(files),date=DATE))
    web(root/'site',kit,archive,sha)
    dump(root/'site-files.json',{x['path']:x['sha256'] for x in inventory(root/'site')})
    print('Release candidate',sha,'| site inventory',digest((root/'site-files.json').read_bytes()))

def check_tooling():
    """The kit carries exactly the drawings of revision T1: compare each file with the list in tooling/."""
    for line in (TOOLS/'SHA256SUMS.txt').read_text(encoding='ascii').splitlines():
        want,name=line.split('  ',1)
        if not (TOOLS/name).is_file() or digest((TOOLS/name).read_bytes())!=want:
            sys.exit(f'tooling/{name} is not revision T1. Give a changed part a new revision.')

if __name__=='__main__':
    check_tooling()
    with tempfile.TemporaryDirectory(dir=HERE) as temp:
        stage=Path(temp)
        build(stage)
        for script in ['verify.py','tests/test_kit.py']:
            subprocess.run([sys.executable,'-I','-B',script],cwd=stage/'kit',check=True)
        if OUT.exists():
            previous=HERE/'out'/'.generated'
            if not previous.is_file():
                sys.exit('Move existing out/ aside first')
            import uuid
            OUT.rename(HERE/('out.previous-'+uuid.uuid4().hex[:8]))
        shutil.copytree(stage,OUT)
        write(OUT/'.generated','Generated review copy\n')
