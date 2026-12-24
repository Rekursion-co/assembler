"""Release rehearsal. Compare isolated service replicas and a fresh unpack."""
from pathlib import Path
import sys
import hashlib
import tempfile
import zipfile
import json
import subprocess
import shutil

out=Path(__file__).resolve().parents[1]/'out'
archive=out/'archive'
meta=json.loads((archive/'release.json').read_bytes())
name='rekursion-'+meta['version']+'.zip'
expected=meta['sha256']

def verify(data):
    assert hashlib.sha256(data).hexdigest()==expected and len(data)==meta['bytes']

def retrieve(channels):
    for channel in channels:
        try:
            data=(channel/name).read_bytes()
        except FileNotFoundError:
            continue
        verify(data)
        return data
    raise FileNotFoundError(name)

# No network, site packages, CAD or project import paths available to the child.
runner="""import sys,runpy
def deny(event, args):
    if event.startswith('socket.'):
        raise RuntimeError('offline test')
sys.addaudithook(deny)
sys.argv=sys.argv[1:]
runpy.run_path(sys.argv[0],run_name='__main__')
"""
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    github=root/'editorial'
    domain=root/'mirror'
    lost=root/'unavailable'
    restored=root/'restored'
    github.mkdir()
    domain.mkdir()
    restored.mkdir()
    shutil.copyfile(archive/name,github/name)
    shutil.copyfile(out/'site'/'specification'/meta['version']/name,domain/name)
    assert retrieve([lost,domain])==retrieve([lost,github])
    shutil.copyfile(archive/name,restored/name)
    verify(retrieve([lost,restored]))
    print('PASS both isolated channel losses and archive recovery',expected,flush=True)
    kit=root/'fresh'
    with zipfile.ZipFile(restored/name) as z:
        assert z.namelist()==(archive/'files.txt').read_text().splitlines()
        assert all(not p.startswith(('/','\\')) and '..' not in p.split('/') for p in z.namelist())
        z.extractall(kit)
    def run(*args):
        return subprocess.check_output([sys.executable,'-I','-S','-B','-c',runner,*args],cwd=kit)
    print(run('verify.py').decode().strip())
    assert b'Check the shaft' in (kit/'START.html').read_bytes()
    assert (kit/'design/T1/drawing.pdf').read_bytes().startswith(b'%PDF-')
    print(run('check.py','design/T1').decode().strip())
    draft=json.loads(run('check.py','design/T1','--draft'))
    assert draft['parent']=='T1' and draft['parentHash']==hashlib.sha256((kit/'design/T1/manifest.json').read_bytes()).hexdigest()
    (root/'return.json').write_text(json.dumps(draft))
    run('tests/test_kit.py')
    print('PASS isolated Python, socket operations denied, drawing present, return draft linked')
