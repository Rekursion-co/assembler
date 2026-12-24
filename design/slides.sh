# Housings, sliders and lugs of all small actuators: plan, solids, checks. See slides.py. The drawings are made by sheets.py
cd "$(dirname "$0")"; export OPENBLAS_NUM_THREADS=1; "${FREECAD_PYTHON:-/c/Program Files/FreeCAD 26.3/bin/python.exe}" -B -W ignore src/slides.py "$@"; r=$?
case "$*" in *--only*) ;; *) "${FREECAD_PYTHON:-/c/Program Files/FreeCAD 26.3/bin/python.exe}" -B -W ignore src/slideown.py || r=1;; esac
exit $r
