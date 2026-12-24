# Rebuild all solids in eight parallel FreeCAD processes, then print the combined verdict.
cd "$(dirname "$0")"; F="${FREECAD_PYTHON:-/c/Program Files/FreeCAD 26.3/bin/python.exe}"
for i in 0 1 2 3 4 5 6 7; do "$F" -B src/solidcheck.py $i 8 > /dev/null 2>solid_$i.err & done; "$F" -B src/solidcheck.py frame > /dev/null 2>solid_f.err & wait
python -B - <<'P'
import json,glob,csv
r=[];b=[]
for f in sorted(glob.glob('solid_*.json')): d=json.load(open(f));r+=d['rows'];b+=d['bad']
assert len(r)==57,len(r)
with open('data/solids.csv','w',newline='') as f: w=csv.DictWriter(f,r[0],lineterminator='\n');w.writeheader();w.writerows(sorted(r,key=lambda x:x['module']))
print(len(r),'assemblies',sum(x['solids'] for x in r),'solids',sum(x['holes'] for x in r),'holes',len(b),'faults');[print(x) for x in b[:20]]
P
rm -f solid_*.json solid_*.err
