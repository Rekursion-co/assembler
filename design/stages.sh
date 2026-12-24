# The stage search needs SciPy, which FreeCAD's own Python brings along. Same arguments as stages.py.
export OPENBLAS_NUM_THREADS=1
"${FREECAD_PYTHON:-/c/Program Files/FreeCAD 26.3/bin/python.exe}" -B src/stages.py "$@"
