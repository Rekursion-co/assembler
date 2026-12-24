# The simulation

[index.html](index.html) shows the plan for one line from the first part to the running line. Open it from a copy of this repository with a double click, or [online](https://rekursion-co.github.io/assembler/). It needs no installation and no network.

| Do this | With |
|---|---|
| Turn, zoom, move | Drag, scroll or pinch, right button or two fingers. Arrow keys, `+` and `-` work too |
| Go to a day | The line at the bottom, or `?day=13` in the address |
| Read about a machine | Click it, or `?machine=N11` |
| Look closer | `?view=shop`, `floor`, `line` or `all` |
| Keep a moment as a 3D model | *Save as 3D model*. The STL file opens in FreeCAD, Blender or on GitHub |

## What is real in it

**Nothing in it has been built.** It is the plan, drawn.

| From the design files | Made up for the picture |
|---|---|
| Every solid and its place, 87 machines and the frame | Places of the benches and piles |
| Day and hour when each part is ready, when each machine is assembled, tested and moved | The flight of the parts |
| Order of assembly | Look of the mills, saws and printers of the workshop |
| Travel of every axis, from the recorded poses | Speed of the axes |

Three more things to know. Holes under 10 mm are left out so that a phone can draw it. The schedule counts brackets and drive parts for each machine without naming them, so each of them takes the time of one of these jobs. The plan has no faults in it: the same schedule takes <!-- days -->26.9 days in the middle and 28.7 in the worst of 200 calculated runs with breakdowns, scrap and repeated tests<!-- /days -->.

People and a workshop with ordinary tools make this first line. How much of itself a finished line could make is a [different and smaller number](../docs/self-build.md).

## Make it again after a design change

```sh
"$FREECAD_PYTHON" -B simulation/export.py    # factory.js from design/, two minutes. Needs the STEP files, see design/README.md
python simulation/check.py                   # does factory.js still agree with the design?
python simulation/models.py                  # 3D models for GitHub and for the first page
python simulation/film.py                    # film and pictures, needs ffmpeg
```

`models.py` and `film.py` need `pip install playwright` and `playwright install chromium`.

[app.js](app.js) is plain JavaScript with WebGL 2. There is no library and no build step.
