# Everything after a change of a part, a drive or a bracket, in order (about three hours, 70 minutes of them outlines.py). bash rebuild.sh [folder for the logs]
cd "$(dirname "$0")"; export OPENBLAS_NUM_THREADS=1; FC="${FREECAD_PYTHON:-/c/Program Files/FreeCAD 26.3/bin/python.exe}"; L="${1:-$(mktemp -d)}"; mkdir -p "$L"; rm -f "$L/failed"; echo "logs in $L"
run() { n=$1; shift; a=$SECONDS; "$@" > "$L/$n.log" 2>&1; r=$?; echo "$r $n $((SECONDS-a))s | $(tail -1 "$L/$n.log" | cut -c1-150)"; [ $r = 0 ] || echo "$n" >> "$L/failed"; }
run amend python -B src/amend.py                                                     # the changed parts of the study -> source.json
run units "$FC" -B -W ignore src/units.py & run feeds "$FC" -B -W ignore src/feeds.py & wait      # drives, heads and feeds made here
run mechs python -B src/mechs.py; run fit python -B src/fit.py; run sight python -B src/sight.py; run stencil python -B src/stencil.py    # what is bought for each item, and does each camera see its target
run adapters bash -c 'bash adapters.sh; r=$?; [ $r = 0 ] || [ $r = 2 ]'                                                    # brackets of the driven stages. The screws in them are placed after that
for i in 1 2; do                                                                 # screws: the planner, the look at every tool path, the planner again
  run release$i python -B src/release.py; run fixings$i python -B src/fixings.py --accept; python -B src/undo.py --learn > "$L/learn$i.log" 2>&1; run again$i python -B src/fixings.py --accept; done
python -B src/undo.py --learn > "$L/learn3.log" 2>&1; run fixings3 python -B src/fixings.py --accept; run release3 python -B src/release.py; run solids bash adapters.sh --solids
run room python -B src/room.py; run holders bash holders.sh; run slides bash slides.sh
run units2 "$FC" -B -W ignore src/units.py & run feeds2 "$FC" -B -W ignore src/feeds.py & wait
run cables python -B src/cables.py                                                   # free place for the cable loop of every moving group
run gateholder python -B src/gateholder.py; run distanceholder python -B src/distanceholder.py; run switchholder python -B src/switchholder.py   # holders of our own sensors, clear of those loops
run chain env OUTLINES_LATER=1 bash chain.sh "$L/chain"; run vacuum python -B src/vacuum.py; run threadwall "$FC" -B -W ignore src/threadwall.py; run outlines "$FC" -B -W ignore src/outlines.py
run welds python -B src/welds.py; run weldments python -B src/weldments.py; run guard python -B src/guard.py; run hoods python -B src/hoods.py; run clamping python -B src/clamping.py; run weldtime python -B src/weldtime.py
run corners python -B src/corners.py; run sheets python -B src/sheets.py; run jigsheet python -B src/jigsheet.py; run sheetcheck python -B src/sheetcheck.py; run inspection python -B src/inspection.py      # a sheet for each bracket, drive part, holder, slide, unit and feed, read back, then the plan of what is measured
run cutlist python -B src/cutlist.py; run stagemetal python -B src/stagemetal.py; run schedule2 python -B src/schedule.py; run steps2 python -B src/steps.py; run late2 python -B src/late_additions.py      # now with the real hours at the mill and the welding bench
[ ! -e "$L/failed" ] && echo "now: bash verify.sh, python -B src/cost.py, python -B src/buying.py, python -B src/papers.py" || { echo "failed:"; cat "$L/failed"; exit 1; }
