# Everything of the cells and of the first line, in order, after a change of a cell, a part on its lists or a price. bash cells.sh [folder for the logs]
# It leaves the machines of the line alone: rebuild.sh does those, and comes first if both have changed. Needs FreeCAD for the drawings
cd "$(dirname "$0")"; export OPENBLAS_NUM_THREADS=1; L="${1:-$(mktemp -d)}"; mkdir -p "$L"; rm -f "$L/failed"; echo "logs in $L"
run() { n=$1; shift; a=$SECONDS; "$@" > "$L/$n.log" 2>&1; r=$?; echo "$r $n $((SECONDS-a))s | $(tail -1 "$L/$n.log" | cut -c1-150)"; [ $r = 0 ] || echo "$n" >> "$L/failed"; }
run around python -B Motors/src/around.py                                            # what stands beside the motor cell
run pallet python -B Mill/src/pallet.py
for c in Motors Mill Lathe Gauge; do run "$c" python -B $c/src/cell.py; run "$c-moves" python -B $c/src/program.py; done # parts, screws and axes of the cell, then its moves
run frame python -B src/frame.py --draw; run modes python -B src/framemodes.py; run cutlist python -B src/cutlist.py   # shelves for the weights of today, and how they shake
run bed python -B Mill/src/bed.py                                                    # casting sheet of the bed of the mill cell, with its inserts and tie rods
run turned python -B Lathe/src/turned.py                                             # a list of moves for each turned part, those of the cells too
run jets python -B Lathe/src/jets.py                                                 # the two jets of the tool nozzle, against the planned holes
run spring python -B Gauge/src/cutterspring.py; run masterplate python -B Gauge/masterplate/plate.py # small things of the gauge cell with sums or a sheet of their own
run shapes python -B Gauge/src/shapes.py; run gaugejobs python -B Gauge/src/jobs.py --procs 6 # a list of moves for each part that the gauge cell takes, each proved
run loops python -B src/cellloops.py --check                                         # room for the cables that move. A fault: python -B src/cellloops.py CELL "--only=GROUP" --say
run wires python -B src/cellwires.py; run wiring python -B ../evals/cellwiring.py     # devices, wires, terminals, cabinet
run safety python -B ../evals/cellsafety.py --write                                  # every single fault of the safety circuit
run control python -B Control/build_cells.py; run ways python -B Control/build_cells.py --ways
run sheets python -B src/cellsheets.py; run sheetcheck python -B src/cellsheetcheck.py # drawings, screws, order of assembly, points for the workshop
run schedule python -B src/schedule.py; run late python -B src/late_additions.py; run simulation "${FREECAD_PYTHON:-/c/Program Files/FreeCAD 26.3/bin/python.exe}" -B ../simulation/export.py   # the plan of the line, and the film of it. The film needs the solids of rebuild.sh
run lathework python -B Lathe/src/work.py; run gaugework python -B Gauge/src/work.py; run millshop python -B Mill/src/shop.py
run small python -B src/cellsmall.py                                                 # glue, grease, pins and other things that only notes name
run plant python -B Control/build_plant.py; run cost python -B src/cost.py; run railboards python -B ../electronics/R1/plan.py; run railprices python -B ../electronics/R1/price.py; run stepboards python -B ../electronics/tools_d4/lists.py; run buying python -B src/buying.py; run sourced python -B ../tools/sourced.py
run plan cargo run --release --locked --manifest-path ../Cargo.toml -- price              # writes planning/price_plan.csv
run firstline python -B src/firstline.py; run warm python -B src/cabinetwarm.py                # the heat of the cabinets needs the order, and the papers of the order name how warm the hall may be
run firstline2 python -B src/firstline.py; run millshop2 python -B Mill/src/shop.py; run ownmotors python -B src/ownmotors.py            # drawings, lists and steps of our own motors for the number that the order asks for
run firstpapers python -B src/first_papers.py; run floor python -B src/floor.py; run framekit python -B src/framekit.py; run assembly python -B src/first_assembly.py; run papers python -B src/papers.py
run options python -B ../tools/options.py; run partner python -B ../tools/partner.py; run docs python -B ../tools/docs.py
[ ! -e "$L/failed" ] && echo "now: python tools/preflight.py --full" || { echo "failed:"; cat "$L/failed"; exit 1; }
