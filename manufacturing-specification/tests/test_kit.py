"""Run from an unpacked kit with python -I -B tests/test_kit.py."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

KIT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(KIT))
import check

class Sample(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/'sample'

    def sample(self,name='design/T1',filename='manifest.json'):
        shutil.copytree(KIT/name,self.root)
        self.path=self.root/filename
        self.d=json.loads(self.path.read_bytes())
        return self.d

    def save(self):
        self.path.write_bytes(json.dumps(self.d).encode())

    def run_check(self,code=None):
        self.save()
        if code:
            with self.assertRaisesRegex(check.Invalid,code):
                check.audit(self.root)
        else:
            return check.audit(self.root)

class Envelope(Sample):
    def test_third_party_and_extension(self):
        d=self.sample('examples/third-party')
        before=self.path.read_bytes()
        self.assertTrue(check.audit(self.root)['conformant'])
        self.assertEqual(before,self.path.read_bytes())
        d['extensions'][0]['mandatory']=True
        self.run_check('E_EXT')

    def test_duplicate(self):
        d=self.sample()
        d['requirements']*=2
        self.run_check('E_DUP')
        with self.assertRaisesRegex(check.Invalid,'E_DUP'):
            check.parse(b'{"x":1,"x":2}')

    def test_path(self):
        d=self.sample()
        for name in ('../x','/etc/x','C:/x','a\\x','NUL.txt','x:stream','sub/./file'):
            d['files'][0]['path']=name
            self.run_check('E_PATH')

    def test_inert_code(self):
        d=self.sample()
        code=b'raise RuntimeError("must never run")'
        (self.root/'model.py').write_bytes(code)
        next(f for f in d['files'] if f['path']=='model.py')['sha256']=check.digest(code)
        self.assertTrue(self.run_check()['conformant'])

    def test_damage(self):
        self.sample()
        p=self.root/'drawing.pdf'
        p.write_bytes(b'broken')
        self.run_check('E_HASH drawing.pdf')
        p.unlink()
        self.run_check('E_MISSING drawing.pdf')

    def test_versions(self):
        d=self.sample()
        d['spec']='0.1.0'
        self.run_check('E_VERSION')

    def test_reference(self):
        self.sample()['interfaces'][0]['drawing']='elsewhere'
        self.run_check('E_REF')

    def test_history(self):
        d=self.sample()
        rev=d['revisions'][0]
        d['revisions'] += [dict(rev,id=k,parents=['T1']) for k in ('fork1','fork2')]
        d['revisions'].append(dict(rev,id='merge',parents=['fork1','fork2']))
        d['revision']='merge'
        self.run_check()
        rev['parents']=['merge']
        self.run_check('E_REV')

    def test_wrong_parent(self):
        d=self.sample('synthetic/benefit/B-return','return.json')
        d['parentHash']='0'*64
        self.save()
        with self.assertRaisesRegex(check.Invalid,'E_REV'):
            check.check_return(KIT/'design/T1',self.root)

    def test_draft(self):
        d=check.draft(KIT/'design/T1')
        self.assertEqual(d['parent'],'T1')
        self.assertEqual(len(d['parentHash']),64)
        self.assertFalse(d['files'])

class Planning(Sample):
    def test_wire(self):
        self.sample('synthetic/wire')
        p=self.run_check()['independence']
        self.assertEqual(p['stock']['wire'],dict(unit='m',usable=42,demand=1260,days=3,completeJobs=3))
        self.assertEqual(p['outage']['firstBlocked']['day'],4)
        self.assertEqual(p['outage']['shortfall']['wire']['amount'],1218)
        self.assertEqual(p['originGroups']['mill'],['seller1','seller2'])
        self.assertEqual(p['outage']['blockedRoutes'],['local','seller1','seller2'])
        self.assertEqual([i['restoresJobs'] for i in p['interventions']],[87,0,0])
        self.assertEqual(p['replacement']['fraction'],'0/1')
        self.assertEqual(p['recovery']['local']['estimateHours'],8)
        self.assertEqual(p['spending']['share'],1)
        self.assertIn('local',p['unresolvedRoutes'])

    def test_reservations(self):
        d=self.sample('synthetic/wire')
        lot=d['sites'][0]['stock'][0]
        lot['reserved']=7
        p=self.run_check()['independence']
        self.assertEqual(p['stock']['wire']['days'],2.5)
        self.assertEqual(p['outage']['output'],2)
        lot['reserved']=43
        self.run_check('E_STOCK')

    def test_waste_and_maintenance(self):
        d=self.sample('synthetic/wire')
        d['requirements'][0]['waste']=0.5
        d['sites'][0]['maintenance']=[1]
        p=self.run_check()['independence']
        self.assertEqual(p['outage']['output'],2)
        self.assertEqual(p['baseline']['output'],89)
        self.assertEqual(p['critical'],[])

    def test_idle_unknown(self):
        d=self.sample('synthetic/wire')
        for val,want in [(0,'idle'),('unknown','unknown')]:
            d['job']['perDay']=val
            self.assertEqual(self.run_check()['independence']['stock']['wire']['days'],want)

    def test_wrong_units(self):
        d=self.sample('synthetic/wire')
        for unit in ['mm','metres']:
            d['sites'][0]['stock'][0]['unit']=unit
            self.run_check('E_UNIT')

    def test_delayed(self):
        d=self.sample('synthetic/wire')
        d['routes'][2].update(status='qualified',origin='alternate',leadDays=3,evidence='synthetic test')
        self.assertEqual(self.run_check()['independence']['outage']['output'],89)

    def test_bootstrap(self):
        for k,n in [('cold',0),('hand',1),('installed',1)]:
            r=check.audit(KIT/'synthetic/bootstrap'/k)['independence']['outage']
            self.assertEqual(r['output'],n)
            self.assertNotIn('gauge',r['available'])
            if not n:
                self.assertEqual(r['firstBlocked']['item'],'winder')
                self.assertIn('first',r['blockedRoutes'])

class Exchange(Sample):
    def test_round_trip(self):
        original=KIT/'design/T1'
        before=(original/'manifest.json').read_bytes()
        for name,decision,margin in [('benefit','adopt',9),('regression','reject',-13)]:
            base=KIT/'synthetic'/name
            check.check_return(original,base/'B-return')
            for f in check.load(base/'B-return','return')['files']:
                if f['path']!='provenance.json':
                    self.assertEqual((base/'B-return'/f['path']).read_bytes(),(base/'standalone'/f['path']).read_bytes())
            out=check.audit(base/'standalone')
            c=out['comparison']
            self.assertEqual(c['decision'],decision)
            self.assertEqual(c['effectLowerBound'],{'A':margin,'B':margin})
            self.assertEqual(out['verifiedPhysicalClaims'],0)
            self.assertIn('restore',c['rollback'])
            self.assertEqual((original/'manifest.json').read_bytes(),before)
            check.audit(original)

    def test_failure(self):
        self.sample('synthetic/failed')
        r=self.run_check()
        self.assertEqual(r['attempts']['AS162']['outcome'],'rejected')
        self.assertEqual(r['comparison']['result'],'inconclusive')

    def test_calibration(self):
        self.sample('synthetic/uncalibrated')
        r=self.run_check()
        self.assertIn('missing calibration',r['attempts']['AT10']['hold'])
        self.assertEqual(r['claims']['proposal'],'withheld')

    def test_tradeoff(self):
        d=self.sample('synthetic/tradeoff')
        r=self.run_check()['comparison']
        self.assertEqual(r['result'],'benefit')
        self.assertTrue(r['tradeoffRequired'])
        d['comparison']['decision']='adopt'
        self.run_check('E_DECISION')
        d['comparison']['tradeoff']='rejected'
        self.run_check('E_DECISION')
        d['comparison']['tradeoff']='accepted - independent gauge reserved'
        self.run_check()

    def test_guard_against_abort(self):
        d=self.sample('synthetic/benefit/standalone')
        d['attempts'][0]['outcome']='aborted'
        self.run_check('E_DECISION')
        d['comparison']['decision']='pending'
        self.assertEqual(self.run_check()['comparison']['result'],'inconclusive')

    def test_independent(self):
        d=self.sample('synthetic/benefit/standalone')
        for k,v in [('independentRebuild',False),('repetitions',4),('review','unknown')]:
            old=d['comparison'][k]
            d['comparison'][k]=v
            self.run_check('E_DECISION')
            d['comparison'][k]=old

    def test_evidence(self):
        d=self.sample('synthetic/benefit/standalone')
        d['attempts'][0]['basis']='observed'
        self.run_check('E_EVIDENCE')

if __name__=='__main__':
    unittest.main(verbosity=2)
