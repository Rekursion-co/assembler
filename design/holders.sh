# Shapes, solids and STEP or STL files for every small holder. Fails if one is not a single clean solid.
cd "$(dirname "$0")"; F="${FREECAD_PYTHON:-/c/Program Files/FreeCAD 26.3/bin/python.exe}"; python -B src/holders.py | cut -c1-300 || exit 1
rm -f Holders/*.step Holders/*.stl Holders/part_*.json
for i in 0 1 2 3 4 5 6 7; do "$F" -B src/holdersolid.py $i 8 > /dev/null 2> Holders/$i.err & done; wait
python -B - <<'P'
import json,glob,csv,sys,collections as C
S={x['no']:x for f in glob.glob('Holders/part_*.json') for x in json.load(open(f))}; R=list(csv.DictReader(open('Holders/holders.csv',encoding='utf-8'))); want=json.load(open('Holders/shapes.json')); bad=[]
for r in R:
    s=S.get(r['no']); r['volume_cm3']=s['volume_cm3'] if s else ''; r['size']=s['size'] if s else r['size']; r['solid']=('clean' if not s['bad'] else s['bad']) if s else 'no file, see fixing'
    if s and s['bad'] or r['no'] in want and not s or r['result'][:5]=='NEEDS': bad.append((r['no'],r['machine'],r['item'],r['part_number'],r['result'],r['fixing'],r['solid']))
with open('Holders/holders.csv','w',newline='',encoding='utf-8') as f: w=csv.DictWriter(f,R[0],lineterminator='\n'); w.writeheader(); w.writerows(R)
n=C.Counter(); [n.update({r['material'].split(',')[0]:int(r['quantity'])}) for r in R]
print(len(R),'holders |',len(S),'solids | pieces',dict(n),'| faults',len(bad)); [print('  ',b) for b in bad]; sys.exit(1 if bad else 0)
P
r=$?; rm -f Holders/part_*.json Holders/*.err; exit $r
