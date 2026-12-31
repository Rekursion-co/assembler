# The made pieces that carry every driven stage: finds them (joins.py), then builds one solid and one STEP file for each. Fails if a joint has no way or a solid is not clean.
cd "$(dirname "$0")"; F="${FREECAD_PYTHON:-/c/Program Files/FreeCAD 26.3/bin/python.exe}"; export OPENBLAS_NUM_THREADS=1; j=0
if [ "$1" != --solids ]; then python -B src/joins.py > Stages/joins.log; j=$?; head -1 Stages/joins.log | cut -c1-300; [ -e Stages/shapes.json ] || exit 1
python -B src/extend.py $2 > Stages/extend.log || j=1; tail -1 Stages/extend.log
python -B src/bands.py > Stages/bands.log || j=1; head -4 Stages/bands.log; fi      # with --solids only the files are built again, after fixings.py has placed the screws
rm -f Stages/*.step Stages/part_*.json
for i in 0 1 2 3 4 5 6 7 8 9 10 11 12 13; do "$F" -B src/holdersolid.py $i 14 Stages > /dev/null 2> Stages/$i.err & done; wait
python -B - <<'P'
import json,glob,csv,sys
S={x['no']:x for f in glob.glob('Stages/part_*.json') for x in json.load(open(f))}; R=list(csv.DictReader(open('Stages/adapters.csv',encoding='utf-8'))); want=json.load(open('Stages/shapes.json')); bad=[]
sys.path.insert(0,'src'); import bodies; ONE=bodies.blocks(); of={a:b for b,L in ONE.items() for a in L[1:]}; mat={r['no']:r['material'] for r in R}
steel={q for L in ONE.values() if any(mat[a]=='steel' for a in L) for q in L}      # one part is one material, the stronger one
for r in R:
    s=S.get(r['no']); r['volume_cm3']=s['volume_cm3'] if s else ''; r['size']=s['size'] if s else ''; r['solid']=('clean' if not s['bad'] else s['bad']) if s else ''
    if r['no'] in of: r['solid']='one part with '+of[r['no']]
    if r['no'] in steel: r['material']='steel'
    if (s and s['bad']) or (r['no'] in want and not s and r['no'] not in of): bad.append((r['no'],r['machine'],r['item'],r['role'],r['joint'],r['solid']))
with open('Stages/adapters.csv','w',newline='',encoding='utf-8') as f: w=csv.DictWriter(f,R[0],lineterminator='\n'); w.writeheader(); w.writerows(R)
print(len(R),'joints |',len(S),'solids of',len(want)-len(of),'| kg',round(sum(float(r['volume_cm3'] or 0) for r in R)*2.7e-3,1),'| faults',len(bad)); [print('  ',b) for b in bad]; sys.exit(1 if bad else 0)
P
r=$?; grep -h -A9 Traceback Stages/*.err; rm -f Stages/part_*.json Stages/*.err; [ $j = 0 ] || exit 1; [ $r = 0 ] || exit 2      # 2: only solids with the old screw places, fixings.py places them again
