# rekursion Assembler

![Computer rendering of a hall with the Assembler line: teal shelves of small machines beside a wall of windows. Nothing has been built yet.](.github/brand/banner.jpg)

**A workshop that builds workshops.** Assembler is an open design for a small factory that makes parts for local jobs and then helps to equip the workshop next door.

[![Simulation: parts leave the workshop, people assemble 87 machines, the machines go into the line and start to work](docs/media/build.webp)](https://rekursion-co.github.io/assembler/)

**[▶ Open the live simulation](https://rekursion-co.github.io/assembler/)** in your browser: stop it on any day, fly through the line, click a machine. No installation. It also starts from your copy with a double click on `simulation/index.html`.

> **Nothing here has been built yet.** The film is a simulation of our plan, made from the CAD files and the schedule in this repository. Assembler exists as drawings, programs and calculations. Our own reviews found faults, and they are all on the [board](planning/README.md). Do not order parts, run the milling programs or wire anything from these files.

### Turn it with your mouse

The build as 3D models, right here on the page. The view starts from above: drag to look into the shelves, scroll to zoom. Open a day to see it grow. The models show only the largest parts, and GitHub paints every model in one colour. *Surface Angle* tells the sides apart. The film above and the pictures below have the real colours.

<details>
<summary><b>Day 6</b>: the frame goes up</summary>

<!-- stl 6.4 70 -->

```stl
solid assembler
facet normal 0 0 -1
outer loop
vertex 226 87 89
vertex 226 150 89
vertex 355 150 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 226 87 89
vertex 355 150 89
vertex 355 87 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 226 87 92
vertex 355 87 92
vertex 355 150 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 226 87 92
vertex 355 150 92
vertex 226 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 226 87 89
vertex 355 87 89
vertex 355 87 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 226 87 89
vertex 355 87 92
vertex 226 87 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 226 150 89
vertex 226 150 92
vertex 355 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 226 150 89
vertex 355 150 92
vertex 355 150 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 226 87 89
vertex 226 87 92
vertex 226 150 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 226 87 89
vertex 226 150 92
vertex 226 150 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 355 87 89
vertex 355 150 89
vertex 355 150 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 355 87 89
vertex 355 150 92
vertex 355 87 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 226 150 89
vertex 226 213 89
vertex 355 213 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 226 150 89
vertex 355 213 89
vertex 355 150 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 226 150 92
vertex 355 150 92
vertex 355 213 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 226 150 92
vertex 355 213 92
vertex 226 213 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 226 150 89
vertex 355 150 89
vertex 355 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 226 150 89
vertex 355 150 92
vertex 226 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 226 213 89
vertex 226 213 92
vertex 355 213 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 226 213 89
vertex 355 213 92
vertex 355 213 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 226 150 89
vertex 226 150 92
vertex 226 213 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 226 150 89
vertex 226 213 92
vertex 226 213 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 355 150 89
vertex 355 213 89
vertex 355 213 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 355 150 89
vertex 355 213 92
vertex 355 150 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 4 195
vertex 4 167 195
vertex 48 167 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 4 195
vertex 48 167 195
vertex 48 4 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 4 197
vertex 48 4 197
vertex 48 167 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 4 197
vertex 48 167 197
vertex 4 167 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 4 195
vertex 48 4 195
vertex 48 4 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 4 195
vertex 48 4 197
vertex 4 4 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 167 195
vertex 4 167 197
vertex 48 167 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 167 195
vertex 48 167 197
vertex 48 167 195
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 4 195
vertex 4 4 197
vertex 4 167 197
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 4 195
vertex 4 167 197
vertex 4 167 195
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 48 4 195
vertex 48 167 195
vertex 48 167 197
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 48 4 195
vertex 48 167 197
vertex 48 4 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 48 4 195
vertex 48 167 195
vertex 92 167 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 48 4 195
vertex 92 167 195
vertex 92 4 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 48 4 197
vertex 92 4 197
vertex 92 167 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 48 4 197
vertex 92 167 197
vertex 48 167 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 48 4 195
vertex 92 4 195
vertex 92 4 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 48 4 195
vertex 92 4 197
vertex 48 4 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 48 167 195
vertex 48 167 197
vertex 92 167 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 48 167 195
vertex 92 167 197
vertex 92 167 195
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 48 4 195
vertex 48 4 197
vertex 48 167 197
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 48 4 195
vertex 48 167 197
vertex 48 167 195
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 92 4 195
vertex 92 167 195
vertex 92 167 197
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 92 4 195
vertex 92 167 197
vertex 92 4 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 92 4 195
vertex 92 167 195
vertex 136 167 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 92 4 195
vertex 136 167 195
vertex 136 4 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 92 4 197
vertex 136 4 197
vertex 136 167 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 92 4 197
vertex 136 167 197
vertex 92 167 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 92 4 195
vertex 136 4 195
vertex 136 4 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 92 4 195
vertex 136 4 197
vertex 92 4 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 92 167 195
vertex 92 167 197
vertex 136 167 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 92 167 195
vertex 136 167 197
vertex 136 167 195
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 92 4 195
vertex 92 4 197
vertex 92 167 197
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 92 4 195
vertex 92 167 197
vertex 92 167 195
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 136 4 195
vertex 136 167 195
vertex 136 167 197
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 136 4 195
vertex 136 167 197
vertex 136 4 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 136 4 195
vertex 136 167 195
vertex 180 167 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 136 4 195
vertex 180 167 195
vertex 180 4 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 136 4 197
vertex 180 4 197
vertex 180 167 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 136 4 197
vertex 180 167 197
vertex 136 167 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 136 4 195
vertex 180 4 195
vertex 180 4 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 136 4 195
vertex 180 4 197
vertex 136 4 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 136 167 195
vertex 136 167 197
vertex 180 167 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 136 167 195
vertex 180 167 197
vertex 180 167 195
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 136 4 195
vertex 136 4 197
vertex 136 167 197
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 136 4 195
vertex 136 167 197
vertex 136 167 195
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 180 4 195
vertex 180 167 195
vertex 180 167 197
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 180 4 195
vertex 180 167 197
vertex 180 4 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 180 4 195
vertex 180 167 195
vertex 224 167 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 180 4 195
vertex 224 167 195
vertex 224 4 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 180 4 197
vertex 224 4 197
vertex 224 167 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 180 4 197
vertex 224 167 197
vertex 180 167 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 180 4 195
vertex 224 4 195
vertex 224 4 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 180 4 195
vertex 224 4 197
vertex 180 4 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 180 167 195
vertex 180 167 197
vertex 224 167 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 180 167 195
vertex 224 167 197
vertex 224 167 195
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 180 4 195
vertex 180 4 197
vertex 180 167 197
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 180 4 195
vertex 180 167 197
vertex 180 167 195
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 224 4 195
vertex 224 167 195
vertex 224 167 197
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 224 4 195
vertex 224 167 197
vertex 224 4 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 4 79
vertex 4 296 79
vertex 14 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 4 79
vertex 14 296 79
vertex 14 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 4 89
vertex 14 4 89
vertex 14 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 4 89
vertex 14 296 89
vertex 4 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 4 79
vertex 14 4 79
vertex 14 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 4 79
vertex 14 4 89
vertex 4 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 296 79
vertex 4 296 89
vertex 14 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 296 79
vertex 14 296 89
vertex 14 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 4 79
vertex 4 4 89
vertex 4 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 4 79
vertex 4 296 89
vertex 4 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 14 4 79
vertex 14 296 79
vertex 14 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 14 4 79
vertex 14 296 89
vertex 14 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 80 4 79
vertex 80 296 79
vertex 90 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 80 4 79
vertex 90 296 79
vertex 90 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 80 4 89
vertex 90 4 89
vertex 90 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 80 4 89
vertex 90 296 89
vertex 80 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 80 4 79
vertex 90 4 79
vertex 90 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 80 4 79
vertex 90 4 89
vertex 80 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 80 296 79
vertex 80 296 89
vertex 90 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 80 296 79
vertex 90 296 89
vertex 90 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 80 4 79
vertex 80 4 89
vertex 80 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 80 4 79
vertex 80 296 89
vertex 80 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 90 4 79
vertex 90 296 79
vertex 90 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 90 4 79
vertex 90 296 89
vertex 90 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 156 4 79
vertex 156 296 79
vertex 166 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 156 4 79
vertex 166 296 79
vertex 166 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 156 4 89
vertex 166 4 89
vertex 166 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 156 4 89
vertex 166 296 89
vertex 156 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 156 4 79
vertex 166 4 79
vertex 166 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 156 4 79
vertex 166 4 89
vertex 156 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 156 296 79
vertex 156 296 89
vertex 166 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 156 296 79
vertex 166 296 89
vertex 166 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 156 4 79
vertex 156 4 89
vertex 156 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 156 4 79
vertex 156 296 89
vertex 156 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 166 4 79
vertex 166 296 79
vertex 166 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 166 4 79
vertex 166 296 89
vertex 166 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 221 4 79
vertex 221 296 79
vertex 231 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 221 4 79
vertex 231 296 79
vertex 231 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 221 4 89
vertex 231 4 89
vertex 231 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 221 4 89
vertex 231 296 89
vertex 221 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 221 4 79
vertex 231 4 79
vertex 231 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 221 4 79
vertex 231 4 89
vertex 221 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 221 296 79
vertex 221 296 89
vertex 231 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 221 296 79
vertex 231 296 89
vertex 231 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 221 4 79
vertex 221 4 89
vertex 221 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 221 4 79
vertex 221 296 89
vertex 221 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 231 4 79
vertex 231 296 79
vertex 231 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 231 4 79
vertex 231 296 89
vertex 231 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 350 4 79
vertex 350 296 79
vertex 360 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 350 4 79
vertex 360 296 79
vertex 360 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 350 4 89
vertex 360 4 89
vertex 360 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 350 4 89
vertex 360 296 89
vertex 350 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 350 4 79
vertex 360 4 79
vertex 360 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 350 4 79
vertex 360 4 89
vertex 350 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 350 296 79
vertex 350 296 89
vertex 360 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 350 296 79
vertex 360 296 89
vertex 360 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 350 4 79
vertex 350 4 89
vertex 350 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 350 4 79
vertex 350 296 89
vertex 350 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 360 4 79
vertex 360 296 79
vertex 360 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 360 4 79
vertex 360 296 89
vertex 360 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 427 4 79
vertex 427 296 79
vertex 437 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 427 4 79
vertex 437 296 79
vertex 437 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 427 4 89
vertex 437 4 89
vertex 437 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 427 4 89
vertex 437 296 89
vertex 427 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 427 4 79
vertex 437 4 79
vertex 437 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 427 4 79
vertex 437 4 89
vertex 427 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 427 296 79
vertex 427 296 89
vertex 437 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 427 296 79
vertex 437 296 89
vertex 437 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 427 4 79
vertex 427 4 89
vertex 427 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 427 4 79
vertex 427 296 89
vertex 427 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 437 4 79
vertex 437 296 79
vertex 437 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 437 4 79
vertex 437 296 89
vertex 437 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 470 4 79
vertex 470 296 79
vertex 480 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 470 4 79
vertex 480 296 79
vertex 480 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 470 4 89
vertex 480 4 89
vertex 480 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 470 4 89
vertex 480 296 89
vertex 470 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 470 4 79
vertex 480 4 79
vertex 480 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 470 4 79
vertex 480 4 89
vertex 470 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 470 296 79
vertex 470 296 89
vertex 480 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 470 296 79
vertex 480 296 89
vertex 480 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 470 4 79
vertex 470 4 89
vertex 470 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 470 4 79
vertex 470 296 89
vertex 470 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 480 4 79
vertex 480 296 79
vertex 480 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 480 4 79
vertex 480 296 89
vertex 480 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 590 4 79
vertex 590 296 79
vertex 600 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 590 4 79
vertex 600 296 79
vertex 600 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 590 4 89
vertex 600 4 89
vertex 600 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 590 4 89
vertex 600 296 89
vertex 590 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 590 4 79
vertex 600 4 79
vertex 600 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 590 4 79
vertex 600 4 89
vertex 590 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 590 296 79
vertex 590 296 89
vertex 600 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 590 296 79
vertex 600 296 89
vertex 600 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 590 4 79
vertex 590 4 89
vertex 590 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 590 4 79
vertex 590 296 89
vertex 590 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 600 4 79
vertex 600 296 79
vertex 600 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 600 4 79
vertex 600 296 89
vertex 600 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 355 87 89
vertex 355 150 89
vertex 436 150 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 355 87 89
vertex 436 150 89
vertex 436 87 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 355 87 92
vertex 436 87 92
vertex 436 150 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 355 87 92
vertex 436 150 92
vertex 355 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 355 87 89
vertex 436 87 89
vertex 436 87 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 355 87 89
vertex 436 87 92
vertex 355 87 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 355 150 89
vertex 355 150 92
vertex 436 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 355 150 89
vertex 436 150 92
vertex 436 150 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 355 87 89
vertex 355 87 92
vertex 355 150 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 355 87 89
vertex 355 150 92
vertex 355 150 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 436 87 89
vertex 436 150 89
vertex 436 150 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 436 87 89
vertex 436 150 92
vertex 436 87 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 355 150 89
vertex 355 213 89
vertex 436 213 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 355 150 89
vertex 436 213 89
vertex 436 150 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 355 150 92
vertex 436 150 92
vertex 436 213 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 355 150 92
vertex 436 213 92
vertex 355 213 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 355 150 89
vertex 436 150 89
vertex 436 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 355 150 89
vertex 436 150 92
vertex 355 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 355 213 89
vertex 355 213 92
vertex 436 213 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 355 213 89
vertex 436 213 92
vertex 436 213 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 355 150 89
vertex 355 150 92
vertex 355 213 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 355 150 89
vertex 355 213 92
vertex 355 213 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 436 150 89
vertex 436 213 89
vertex 436 213 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 436 150 89
vertex 436 213 92
vertex 436 150 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 87 89
vertex 4 150 89
vertex 85 150 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 87 89
vertex 85 150 89
vertex 85 87 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 87 92
vertex 85 87 92
vertex 85 150 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 87 92
vertex 85 150 92
vertex 4 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 87 89
vertex 85 87 89
vertex 85 87 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 87 89
vertex 85 87 92
vertex 4 87 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 150 89
vertex 4 150 92
vertex 85 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 150 89
vertex 85 150 92
vertex 85 150 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 87 89
vertex 4 87 92
vertex 4 150 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 87 89
vertex 4 150 92
vertex 4 150 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 87 89
vertex 85 150 89
vertex 85 150 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 87 89
vertex 85 150 92
vertex 85 87 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 150 89
vertex 4 213 89
vertex 85 213 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 150 89
vertex 85 213 89
vertex 85 150 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 150 92
vertex 85 150 92
vertex 85 213 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 150 92
vertex 85 213 92
vertex 4 213 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 150 89
vertex 85 150 89
vertex 85 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 150 89
vertex 85 150 92
vertex 4 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 213 89
vertex 4 213 92
vertex 85 213 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 213 89
vertex 85 213 92
vertex 85 213 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 150 89
vertex 4 150 92
vertex 4 213 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 150 89
vertex 4 213 92
vertex 4 213 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 150 89
vertex 85 213 89
vertex 85 213 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 150 89
vertex 85 213 92
vertex 85 150 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 87 89
vertex 85 150 89
vertex 161 150 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 87 89
vertex 161 150 89
vertex 161 87 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 87 92
vertex 161 87 92
vertex 161 150 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 87 92
vertex 161 150 92
vertex 85 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 87 89
vertex 161 87 89
vertex 161 87 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 87 89
vertex 161 87 92
vertex 85 87 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 150 89
vertex 85 150 92
vertex 161 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 150 89
vertex 161 150 92
vertex 161 150 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 87 89
vertex 85 87 92
vertex 85 150 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 87 89
vertex 85 150 92
vertex 85 150 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 161 87 89
vertex 161 150 89
vertex 161 150 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 161 87 89
vertex 161 150 92
vertex 161 87 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 150 89
vertex 85 213 89
vertex 161 213 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 150 89
vertex 161 213 89
vertex 161 150 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 150 92
vertex 161 150 92
vertex 161 213 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 150 92
vertex 161 213 92
vertex 85 213 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 150 89
vertex 161 150 89
vertex 161 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 150 89
vertex 161 150 92
vertex 85 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 213 89
vertex 85 213 92
vertex 161 213 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 213 89
vertex 161 213 92
vertex 161 213 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 150 89
vertex 85 150 92
vertex 85 213 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 150 89
vertex 85 213 92
vertex 85 213 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 161 150 89
vertex 161 213 89
vertex 161 213 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 161 150 89
vertex 161 213 92
vertex 161 150 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 161 87 89
vertex 161 150 89
vertex 226 150 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 161 87 89
vertex 226 150 89
vertex 226 87 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 161 87 92
vertex 226 87 92
vertex 226 150 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 161 87 92
vertex 226 150 92
vertex 161 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 161 87 89
vertex 226 87 89
vertex 226 87 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 161 87 89
vertex 226 87 92
vertex 161 87 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 161 150 89
vertex 161 150 92
vertex 226 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 161 150 89
vertex 226 150 92
vertex 226 150 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 161 87 89
vertex 161 87 92
vertex 161 150 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 161 87 89
vertex 161 150 92
vertex 161 150 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 226 87 89
vertex 226 150 89
vertex 226 150 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 226 87 89
vertex 226 150 92
vertex 226 87 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 161 150 89
vertex 161 213 89
vertex 226 213 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 161 150 89
vertex 226 213 89
vertex 226 150 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 161 150 92
vertex 226 150 92
vertex 226 213 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 161 150 92
vertex 226 213 92
vertex 161 213 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 161 150 89
vertex 226 150 89
vertex 226 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 161 150 89
vertex 226 150 92
vertex 161 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 161 213 89
vertex 161 213 92
vertex 226 213 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 161 213 89
vertex 226 213 92
vertex 226 213 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 161 150 89
vertex 161 150 92
vertex 161 213 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 161 150 89
vertex 161 213 92
vertex 161 213 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 226 150 89
vertex 226 213 89
vertex 226 213 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 226 150 89
vertex 226 213 92
vertex 226 150 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 4 89
vertex 3 86 89
vertex 44 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 4 89
vertex 44 86 89
vertex 44 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 4 92
vertex 44 4 92
vertex 44 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 4 92
vertex 44 86 92
vertex 3 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 4 89
vertex 44 4 89
vertex 44 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 4 89
vertex 44 4 92
vertex 3 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 86 89
vertex 3 86 92
vertex 44 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 86 89
vertex 44 86 92
vertex 44 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 4 89
vertex 3 4 92
vertex 3 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 4 89
vertex 3 86 92
vertex 3 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 4 89
vertex 44 86 89
vertex 44 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 4 89
vertex 44 86 92
vertex 44 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 4 89
vertex 44 86 89
vertex 85 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 4 89
vertex 85 86 89
vertex 85 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 4 92
vertex 85 4 92
vertex 85 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 4 92
vertex 85 86 92
vertex 44 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 4 89
vertex 85 4 89
vertex 85 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 4 89
vertex 85 4 92
vertex 44 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 86 89
vertex 44 86 92
vertex 85 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 86 89
vertex 85 86 92
vertex 85 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 4 89
vertex 44 4 92
vertex 44 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 4 89
vertex 44 86 92
vertex 44 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 4 89
vertex 85 86 89
vertex 85 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 4 89
vertex 85 86 92
vertex 85 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 4 89
vertex 85 86 89
vertex 126 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 4 89
vertex 126 86 89
vertex 126 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 4 92
vertex 126 4 92
vertex 126 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 4 92
vertex 126 86 92
vertex 85 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 4 89
vertex 126 4 89
vertex 126 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 4 89
vertex 126 4 92
vertex 85 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 86 89
vertex 85 86 92
vertex 126 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 86 89
vertex 126 86 92
vertex 126 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 4 89
vertex 85 4 92
vertex 85 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 4 89
vertex 85 86 92
vertex 85 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 4 89
vertex 126 86 89
vertex 126 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 4 89
vertex 126 86 92
vertex 126 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 4 89
vertex 126 86 89
vertex 167 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 4 89
vertex 167 86 89
vertex 167 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 4 92
vertex 167 4 92
vertex 167 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 4 92
vertex 167 86 92
vertex 126 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 4 89
vertex 167 4 89
vertex 167 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 4 89
vertex 167 4 92
vertex 126 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 86 89
vertex 126 86 92
vertex 167 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 86 89
vertex 167 86 92
vertex 167 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 4 89
vertex 126 4 92
vertex 126 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 4 89
vertex 126 86 92
vertex 126 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 4 89
vertex 167 86 89
vertex 167 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 4 89
vertex 167 86 92
vertex 167 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 4 89
vertex 167 86 89
vertex 208 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 4 89
vertex 208 86 89
vertex 208 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 4 92
vertex 208 4 92
vertex 208 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 4 92
vertex 208 86 92
vertex 167 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 4 89
vertex 208 4 89
vertex 208 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 4 89
vertex 208 4 92
vertex 167 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 86 89
vertex 167 86 92
vertex 208 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 86 89
vertex 208 86 92
vertex 208 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 4 89
vertex 167 4 92
vertex 167 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 4 89
vertex 167 86 92
vertex 167 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 4 89
vertex 208 86 89
vertex 208 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 4 89
vertex 208 86 92
vertex 208 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 4 89
vertex 208 86 89
vertex 249 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 4 89
vertex 249 86 89
vertex 249 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 4 92
vertex 249 4 92
vertex 249 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 4 92
vertex 249 86 92
vertex 208 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 4 89
vertex 249 4 89
vertex 249 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 4 89
vertex 249 4 92
vertex 208 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 86 89
vertex 208 86 92
vertex 249 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 86 89
vertex 249 86 92
vertex 249 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 4 89
vertex 208 4 92
vertex 208 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 4 89
vertex 208 86 92
vertex 208 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 4 89
vertex 249 86 89
vertex 249 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 4 89
vertex 249 86 92
vertex 249 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 4 89
vertex 249 86 89
vertex 290 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 4 89
vertex 290 86 89
vertex 290 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 4 92
vertex 290 4 92
vertex 290 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 4 92
vertex 290 86 92
vertex 249 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 4 89
vertex 290 4 89
vertex 290 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 4 89
vertex 290 4 92
vertex 249 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 86 89
vertex 249 86 92
vertex 290 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 86 89
vertex 290 86 92
vertex 290 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 4 89
vertex 249 4 92
vertex 249 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 4 89
vertex 249 86 92
vertex 249 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 4 89
vertex 290 86 89
vertex 290 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 4 89
vertex 290 86 92
vertex 290 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 4 89
vertex 290 86 89
vertex 331 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 4 89
vertex 331 86 89
vertex 331 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 4 92
vertex 331 4 92
vertex 331 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 4 92
vertex 331 86 92
vertex 290 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 4 89
vertex 331 4 89
vertex 331 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 4 89
vertex 331 4 92
vertex 290 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 86 89
vertex 290 86 92
vertex 331 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 86 89
vertex 331 86 92
vertex 331 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 4 89
vertex 290 4 92
vertex 290 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 4 89
vertex 290 86 92
vertex 290 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 4 89
vertex 331 86 89
vertex 331 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 4 89
vertex 331 86 92
vertex 331 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 4 89
vertex 331 86 89
vertex 372 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 4 89
vertex 372 86 89
vertex 372 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 4 92
vertex 372 4 92
vertex 372 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 4 92
vertex 372 86 92
vertex 331 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 4 89
vertex 372 4 89
vertex 372 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 4 89
vertex 372 4 92
vertex 331 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 86 89
vertex 331 86 92
vertex 372 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 86 89
vertex 372 86 92
vertex 372 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 4 89
vertex 331 4 92
vertex 331 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 4 89
vertex 331 86 92
vertex 331 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 4 89
vertex 372 86 89
vertex 372 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 4 89
vertex 372 86 92
vertex 372 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 4 89
vertex 372 86 89
vertex 413 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 4 89
vertex 413 86 89
vertex 413 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 4 92
vertex 413 4 92
vertex 413 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 4 92
vertex 413 86 92
vertex 372 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 4 89
vertex 413 4 89
vertex 413 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 4 89
vertex 413 4 92
vertex 372 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 86 89
vertex 372 86 92
vertex 413 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 86 89
vertex 413 86 92
vertex 413 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 4 89
vertex 372 4 92
vertex 372 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 4 89
vertex 372 86 92
vertex 372 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 4 89
vertex 413 86 89
vertex 413 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 4 89
vertex 413 86 92
vertex 413 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 4 89
vertex 413 86 89
vertex 454 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 4 89
vertex 454 86 89
vertex 454 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 4 92
vertex 454 4 92
vertex 454 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 4 92
vertex 454 86 92
vertex 413 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 4 89
vertex 454 4 89
vertex 454 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 4 89
vertex 454 4 92
vertex 413 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 86 89
vertex 413 86 92
vertex 454 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 86 89
vertex 454 86 92
vertex 454 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 4 89
vertex 413 4 92
vertex 413 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 4 89
vertex 413 86 92
vertex 413 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 4 89
vertex 454 86 89
vertex 454 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 4 89
vertex 454 86 92
vertex 454 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 4 89
vertex 454 86 89
vertex 495 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 4 89
vertex 495 86 89
vertex 495 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 4 92
vertex 495 4 92
vertex 495 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 4 92
vertex 495 86 92
vertex 454 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 4 89
vertex 495 4 89
vertex 495 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 4 89
vertex 495 4 92
vertex 454 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 86 89
vertex 454 86 92
vertex 495 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 86 89
vertex 495 86 92
vertex 495 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 4 89
vertex 454 4 92
vertex 454 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 4 89
vertex 454 86 92
vertex 454 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 4 89
vertex 495 86 89
vertex 495 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 4 89
vertex 495 86 92
vertex 495 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 4 89
vertex 495 86 89
vertex 536 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 4 89
vertex 536 86 89
vertex 536 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 4 92
vertex 536 4 92
vertex 536 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 4 92
vertex 536 86 92
vertex 495 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 4 89
vertex 536 4 89
vertex 536 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 4 89
vertex 536 4 92
vertex 495 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 86 89
vertex 495 86 92
vertex 536 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 86 89
vertex 536 86 92
vertex 536 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 4 89
vertex 495 4 92
vertex 495 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 4 89
vertex 495 86 92
vertex 495 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 4 89
vertex 536 86 89
vertex 536 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 4 89
vertex 536 86 92
vertex 536 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 4 89
vertex 536 86 89
vertex 577 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 4 89
vertex 577 86 89
vertex 577 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 4 92
vertex 577 4 92
vertex 577 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 4 92
vertex 577 86 92
vertex 536 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 4 89
vertex 577 4 89
vertex 577 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 4 89
vertex 577 4 92
vertex 536 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 86 89
vertex 536 86 92
vertex 577 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 86 89
vertex 577 86 92
vertex 577 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 4 89
vertex 536 4 92
vertex 536 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 4 89
vertex 536 86 92
vertex 536 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 4 89
vertex 577 86 89
vertex 577 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 4 89
vertex 577 86 92
vertex 577 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 89
vertex 3 296 89
vertex 44 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 89
vertex 44 296 89
vertex 44 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 92
vertex 44 214 92
vertex 44 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 92
vertex 44 296 92
vertex 3 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 89
vertex 44 214 89
vertex 44 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 89
vertex 44 214 92
vertex 3 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 89
vertex 3 296 92
vertex 44 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 89
vertex 44 296 92
vertex 44 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 89
vertex 3 214 92
vertex 3 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 89
vertex 3 296 92
vertex 3 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 89
vertex 44 296 89
vertex 44 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 89
vertex 44 296 92
vertex 44 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 214 89
vertex 44 296 89
vertex 85 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 214 89
vertex 85 296 89
vertex 85 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 214 92
vertex 85 214 92
vertex 85 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 214 92
vertex 85 296 92
vertex 44 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 214 89
vertex 85 214 89
vertex 85 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 214 89
vertex 85 214 92
vertex 44 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 296 89
vertex 44 296 92
vertex 85 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 296 89
vertex 85 296 92
vertex 85 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 214 89
vertex 44 214 92
vertex 44 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 214 89
vertex 44 296 92
vertex 44 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 214 89
vertex 85 296 89
vertex 85 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 214 89
vertex 85 296 92
vertex 85 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 214 89
vertex 85 296 89
vertex 126 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 214 89
vertex 126 296 89
vertex 126 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 214 92
vertex 126 214 92
vertex 126 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 214 92
vertex 126 296 92
vertex 85 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 214 89
vertex 126 214 89
vertex 126 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 214 89
vertex 126 214 92
vertex 85 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 296 89
vertex 85 296 92
vertex 126 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 296 89
vertex 126 296 92
vertex 126 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 214 89
vertex 85 214 92
vertex 85 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 214 89
vertex 85 296 92
vertex 85 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 214 89
vertex 126 296 89
vertex 126 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 214 89
vertex 126 296 92
vertex 126 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 214 89
vertex 126 296 89
vertex 167 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 214 89
vertex 167 296 89
vertex 167 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 214 92
vertex 167 214 92
vertex 167 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 214 92
vertex 167 296 92
vertex 126 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 214 89
vertex 167 214 89
vertex 167 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 214 89
vertex 167 214 92
vertex 126 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 296 89
vertex 126 296 92
vertex 167 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 296 89
vertex 167 296 92
vertex 167 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 214 89
vertex 126 214 92
vertex 126 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 214 89
vertex 126 296 92
vertex 126 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 214 89
vertex 167 296 89
vertex 167 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 214 89
vertex 167 296 92
vertex 167 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 214 89
vertex 167 296 89
vertex 208 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 214 89
vertex 208 296 89
vertex 208 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 214 92
vertex 208 214 92
vertex 208 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 214 92
vertex 208 296 92
vertex 167 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 214 89
vertex 208 214 89
vertex 208 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 214 89
vertex 208 214 92
vertex 167 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 296 89
vertex 167 296 92
vertex 208 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 296 89
vertex 208 296 92
vertex 208 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 214 89
vertex 167 214 92
vertex 167 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 214 89
vertex 167 296 92
vertex 167 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 214 89
vertex 208 296 89
vertex 208 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 214 89
vertex 208 296 92
vertex 208 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 214 89
vertex 208 296 89
vertex 249 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 214 89
vertex 249 296 89
vertex 249 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 214 92
vertex 249 214 92
vertex 249 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 214 92
vertex 249 296 92
vertex 208 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 214 89
vertex 249 214 89
vertex 249 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 214 89
vertex 249 214 92
vertex 208 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 296 89
vertex 208 296 92
vertex 249 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 296 89
vertex 249 296 92
vertex 249 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 214 89
vertex 208 214 92
vertex 208 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 214 89
vertex 208 296 92
vertex 208 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 214 89
vertex 249 296 89
vertex 249 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 214 89
vertex 249 296 92
vertex 249 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 214 89
vertex 249 296 89
vertex 290 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 214 89
vertex 290 296 89
vertex 290 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 214 92
vertex 290 214 92
vertex 290 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 214 92
vertex 290 296 92
vertex 249 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 214 89
vertex 290 214 89
vertex 290 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 214 89
vertex 290 214 92
vertex 249 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 296 89
vertex 249 296 92
vertex 290 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 296 89
vertex 290 296 92
vertex 290 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 214 89
vertex 249 214 92
vertex 249 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 214 89
vertex 249 296 92
vertex 249 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 214 89
vertex 290 296 89
vertex 290 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 214 89
vertex 290 296 92
vertex 290 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 214 89
vertex 290 296 89
vertex 331 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 214 89
vertex 331 296 89
vertex 331 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 214 92
vertex 331 214 92
vertex 331 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 214 92
vertex 331 296 92
vertex 290 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 214 89
vertex 331 214 89
vertex 331 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 214 89
vertex 331 214 92
vertex 290 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 296 89
vertex 290 296 92
vertex 331 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 296 89
vertex 331 296 92
vertex 331 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 214 89
vertex 290 214 92
vertex 290 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 214 89
vertex 290 296 92
vertex 290 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 214 89
vertex 331 296 89
vertex 331 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 214 89
vertex 331 296 92
vertex 331 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 214 89
vertex 331 296 89
vertex 372 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 214 89
vertex 372 296 89
vertex 372 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 214 92
vertex 372 214 92
vertex 372 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 214 92
vertex 372 296 92
vertex 331 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 214 89
vertex 372 214 89
vertex 372 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 214 89
vertex 372 214 92
vertex 331 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 296 89
vertex 331 296 92
vertex 372 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 296 89
vertex 372 296 92
vertex 372 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 214 89
vertex 331 214 92
vertex 331 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 214 89
vertex 331 296 92
vertex 331 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 214 89
vertex 372 296 89
vertex 372 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 214 89
vertex 372 296 92
vertex 372 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 214 89
vertex 372 296 89
vertex 413 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 214 89
vertex 413 296 89
vertex 413 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 214 92
vertex 413 214 92
vertex 413 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 214 92
vertex 413 296 92
vertex 372 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 214 89
vertex 413 214 89
vertex 413 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 214 89
vertex 413 214 92
vertex 372 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 296 89
vertex 372 296 92
vertex 413 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 296 89
vertex 413 296 92
vertex 413 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 214 89
vertex 372 214 92
vertex 372 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 214 89
vertex 372 296 92
vertex 372 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 214 89
vertex 413 296 89
vertex 413 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 214 89
vertex 413 296 92
vertex 413 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 214 89
vertex 413 296 89
vertex 454 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 214 89
vertex 454 296 89
vertex 454 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 214 92
vertex 454 214 92
vertex 454 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 214 92
vertex 454 296 92
vertex 413 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 214 89
vertex 454 214 89
vertex 454 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 214 89
vertex 454 214 92
vertex 413 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 296 89
vertex 413 296 92
vertex 454 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 296 89
vertex 454 296 92
vertex 454 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 214 89
vertex 413 214 92
vertex 413 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 214 89
vertex 413 296 92
vertex 413 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 214 89
vertex 454 296 89
vertex 454 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 214 89
vertex 454 296 92
vertex 454 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 214 89
vertex 454 296 89
vertex 495 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 214 89
vertex 495 296 89
vertex 495 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 214 92
vertex 495 214 92
vertex 495 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 214 92
vertex 495 296 92
vertex 454 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 214 89
vertex 495 214 89
vertex 495 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 214 89
vertex 495 214 92
vertex 454 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 296 89
vertex 454 296 92
vertex 495 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 296 89
vertex 495 296 92
vertex 495 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 214 89
vertex 454 214 92
vertex 454 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 214 89
vertex 454 296 92
vertex 454 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 214 89
vertex 495 296 89
vertex 495 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 214 89
vertex 495 296 92
vertex 495 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 214 89
vertex 495 296 89
vertex 536 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 214 89
vertex 536 296 89
vertex 536 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 214 92
vertex 536 214 92
vertex 536 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 214 92
vertex 536 296 92
vertex 495 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 214 89
vertex 536 214 89
vertex 536 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 214 89
vertex 536 214 92
vertex 495 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 296 89
vertex 495 296 92
vertex 536 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 296 89
vertex 536 296 92
vertex 536 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 214 89
vertex 495 214 92
vertex 495 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 214 89
vertex 495 296 92
vertex 495 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 214 89
vertex 536 296 89
vertex 536 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 214 89
vertex 536 296 92
vertex 536 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 214 89
vertex 536 296 89
vertex 577 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 214 89
vertex 577 296 89
vertex 577 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 214 92
vertex 577 214 92
vertex 577 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 214 92
vertex 577 296 92
vertex 536 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 214 89
vertex 577 214 89
vertex 577 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 214 89
vertex 577 214 92
vertex 536 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 296 89
vertex 536 296 92
vertex 577 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 296 89
vertex 577 296 92
vertex 577 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 214 89
vertex 536 214 92
vertex 536 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 214 89
vertex 536 296 92
vertex 536 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 214 89
vertex 577 296 89
vertex 577 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 214 89
vertex 577 296 92
vertex 577 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 4 136
vertex 249 86 136
vertex 290 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 4 136
vertex 290 86 136
vertex 290 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 4 138
vertex 290 4 138
vertex 290 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 4 138
vertex 290 86 138
vertex 249 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 4 136
vertex 290 4 136
vertex 290 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 4 136
vertex 290 4 138
vertex 249 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 86 136
vertex 249 86 138
vertex 290 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 86 136
vertex 290 86 138
vertex 290 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 4 136
vertex 249 4 138
vertex 249 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 4 136
vertex 249 86 138
vertex 249 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 4 136
vertex 290 86 136
vertex 290 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 4 136
vertex 290 86 138
vertex 290 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 136
vertex 3 296 136
vertex 44 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 136
vertex 44 296 136
vertex 44 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 138
vertex 44 214 138
vertex 44 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 138
vertex 44 296 138
vertex 3 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 136
vertex 44 214 136
vertex 44 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 136
vertex 44 214 138
vertex 3 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 136
vertex 3 296 138
vertex 44 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 136
vertex 44 296 138
vertex 44 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 136
vertex 3 214 138
vertex 3 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 136
vertex 3 296 138
vertex 3 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 136
vertex 44 296 136
vertex 44 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 136
vertex 44 296 138
vertex 44 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 214 136
vertex 126 296 136
vertex 167 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 214 136
vertex 167 296 136
vertex 167 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 214 138
vertex 167 214 138
vertex 167 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 214 138
vertex 167 296 138
vertex 126 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 214 136
vertex 167 214 136
vertex 167 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 214 136
vertex 167 214 138
vertex 126 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 296 136
vertex 126 296 138
vertex 167 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 296 136
vertex 167 296 138
vertex 167 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 214 136
vertex 126 214 138
vertex 126 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 214 136
vertex 126 296 138
vertex 126 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 214 136
vertex 167 296 136
vertex 167 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 214 136
vertex 167 296 138
vertex 167 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 214 136
vertex 167 296 136
vertex 208 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 214 136
vertex 208 296 136
vertex 208 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 214 138
vertex 208 214 138
vertex 208 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 214 138
vertex 208 296 138
vertex 167 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 214 136
vertex 208 214 136
vertex 208 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 214 136
vertex 208 214 138
vertex 167 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 296 136
vertex 167 296 138
vertex 208 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 296 136
vertex 208 296 138
vertex 208 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 214 136
vertex 167 214 138
vertex 167 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 214 136
vertex 167 296 138
vertex 167 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 214 136
vertex 208 296 136
vertex 208 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 214 136
vertex 208 296 138
vertex 208 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 214 136
vertex 208 296 136
vertex 249 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 214 136
vertex 249 296 136
vertex 249 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 214 138
vertex 249 214 138
vertex 249 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 214 138
vertex 249 296 138
vertex 208 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 214 136
vertex 249 214 136
vertex 249 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 214 136
vertex 249 214 138
vertex 208 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 296 136
vertex 208 296 138
vertex 249 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 296 136
vertex 249 296 138
vertex 249 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 214 136
vertex 208 214 138
vertex 208 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 214 136
vertex 208 296 138
vertex 208 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 214 136
vertex 249 296 136
vertex 249 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 214 136
vertex 249 296 138
vertex 249 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 214 136
vertex 249 296 136
vertex 290 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 214 136
vertex 290 296 136
vertex 290 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 214 138
vertex 290 214 138
vertex 290 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 214 138
vertex 290 296 138
vertex 249 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 214 136
vertex 290 214 136
vertex 290 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 214 136
vertex 290 214 138
vertex 249 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 296 136
vertex 249 296 138
vertex 290 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 296 136
vertex 290 296 138
vertex 290 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 214 136
vertex 249 214 138
vertex 249 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 214 136
vertex 249 296 138
vertex 249 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 214 136
vertex 290 296 136
vertex 290 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 214 136
vertex 290 296 138
vertex 290 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 214 136
vertex 290 296 136
vertex 331 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 214 136
vertex 331 296 136
vertex 331 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 214 138
vertex 331 214 138
vertex 331 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 214 138
vertex 331 296 138
vertex 290 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 214 136
vertex 331 214 136
vertex 331 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 214 136
vertex 331 214 138
vertex 290 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 296 136
vertex 290 296 138
vertex 331 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 296 136
vertex 331 296 138
vertex 331 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 214 136
vertex 290 214 138
vertex 290 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 214 136
vertex 290 296 138
vertex 290 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 214 136
vertex 331 296 136
vertex 331 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 214 136
vertex 331 296 138
vertex 331 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 214 136
vertex 331 296 136
vertex 372 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 214 136
vertex 372 296 136
vertex 372 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 214 138
vertex 372 214 138
vertex 372 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 214 138
vertex 372 296 138
vertex 331 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 214 136
vertex 372 214 136
vertex 372 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 214 136
vertex 372 214 138
vertex 331 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 296 136
vertex 331 296 138
vertex 372 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 296 136
vertex 372 296 138
vertex 372 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 214 136
vertex 331 214 138
vertex 331 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 214 136
vertex 331 296 138
vertex 331 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 214 136
vertex 372 296 136
vertex 372 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 214 136
vertex 372 296 138
vertex 372 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 214 136
vertex 372 296 136
vertex 413 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 214 136
vertex 413 296 136
vertex 413 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 214 138
vertex 413 214 138
vertex 413 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 214 138
vertex 413 296 138
vertex 372 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 214 136
vertex 413 214 136
vertex 413 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 214 136
vertex 413 214 138
vertex 372 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 296 136
vertex 372 296 138
vertex 413 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 296 136
vertex 413 296 138
vertex 413 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 214 136
vertex 372 214 138
vertex 372 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 214 136
vertex 372 296 138
vertex 372 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 214 136
vertex 413 296 136
vertex 413 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 214 136
vertex 413 296 138
vertex 413 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 214 136
vertex 413 296 136
vertex 454 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 214 136
vertex 454 296 136
vertex 454 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 214 138
vertex 454 214 138
vertex 454 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 214 138
vertex 454 296 138
vertex 413 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 214 136
vertex 454 214 136
vertex 454 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 214 136
vertex 454 214 138
vertex 413 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 296 136
vertex 413 296 138
vertex 454 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 296 136
vertex 454 296 138
vertex 454 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 214 136
vertex 413 214 138
vertex 413 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 214 136
vertex 413 296 138
vertex 413 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 214 136
vertex 454 296 136
vertex 454 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 214 136
vertex 454 296 138
vertex 454 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 214 136
vertex 454 296 136
vertex 495 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 214 136
vertex 495 296 136
vertex 495 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 214 138
vertex 495 214 138
vertex 495 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 214 138
vertex 495 296 138
vertex 454 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 214 136
vertex 495 214 136
vertex 495 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 214 136
vertex 495 214 138
vertex 454 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 296 136
vertex 454 296 138
vertex 495 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 296 136
vertex 495 296 138
vertex 495 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 214 136
vertex 454 214 138
vertex 454 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 214 136
vertex 454 296 138
vertex 454 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 214 136
vertex 495 296 136
vertex 495 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 214 136
vertex 495 296 138
vertex 495 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 214 136
vertex 495 296 136
vertex 536 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 214 136
vertex 536 296 136
vertex 536 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 214 138
vertex 536 214 138
vertex 536 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 214 138
vertex 536 296 138
vertex 495 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 214 136
vertex 536 214 136
vertex 536 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 214 136
vertex 536 214 138
vertex 495 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 296 136
vertex 495 296 138
vertex 536 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 296 136
vertex 536 296 138
vertex 536 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 214 136
vertex 495 214 138
vertex 495 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 214 136
vertex 495 296 138
vertex 495 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 214 136
vertex 536 296 136
vertex 536 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 214 136
vertex 536 296 138
vertex 536 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 228 4 183
vertex 228 86 183
vertex 269 86 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 228 4 183
vertex 269 86 183
vertex 269 4 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 228 4 185
vertex 269 4 185
vertex 269 86 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 228 4 185
vertex 269 86 185
vertex 228 86 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 228 4 183
vertex 269 4 183
vertex 269 4 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 228 4 183
vertex 269 4 185
vertex 228 4 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 228 86 183
vertex 228 86 185
vertex 269 86 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 228 86 183
vertex 269 86 185
vertex 269 86 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 228 4 183
vertex 228 4 185
vertex 228 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 228 4 183
vertex 228 86 185
vertex 228 86 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 269 4 183
vertex 269 86 183
vertex 269 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 269 4 183
vertex 269 86 185
vertex 269 4 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 183
vertex 3 296 183
vertex 44 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 183
vertex 44 296 183
vertex 44 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 185
vertex 44 214 185
vertex 44 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 185
vertex 44 296 185
vertex 3 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 183
vertex 44 214 183
vertex 44 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 183
vertex 44 214 185
vertex 3 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 183
vertex 3 296 185
vertex 44 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 183
vertex 44 296 185
vertex 44 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 183
vertex 3 214 185
vertex 3 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 183
vertex 3 296 185
vertex 3 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 183
vertex 44 296 183
vertex 44 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 183
vertex 44 296 185
vertex 44 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 228 4 230
vertex 228 86 230
vertex 269 86 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 228 4 230
vertex 269 86 230
vertex 269 4 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 228 4 232
vertex 269 4 232
vertex 269 86 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 228 4 232
vertex 269 86 232
vertex 228 86 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 228 4 230
vertex 269 4 230
vertex 269 4 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 228 4 230
vertex 269 4 232
vertex 228 4 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 228 86 230
vertex 228 86 232
vertex 269 86 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 228 86 230
vertex 269 86 232
vertex 269 86 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 228 4 230
vertex 228 4 232
vertex 228 86 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 228 4 230
vertex 228 86 232
vertex 228 86 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 269 4 230
vertex 269 86 230
vertex 269 86 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 269 4 230
vertex 269 86 232
vertex 269 4 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 230
vertex 3 296 230
vertex 44 296 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 230
vertex 44 296 230
vertex 44 214 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 232
vertex 44 214 232
vertex 44 296 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 232
vertex 44 296 232
vertex 3 296 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 230
vertex 44 214 230
vertex 44 214 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 230
vertex 44 214 232
vertex 3 214 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 230
vertex 3 296 232
vertex 44 296 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 230
vertex 44 296 232
vertex 44 296 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 230
vertex 3 214 232
vertex 3 296 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 230
vertex 3 296 232
vertex 3 296 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 230
vertex 44 296 230
vertex 44 296 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 230
vertex 44 296 232
vertex 44 214 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 221 4 185
vertex 221 167 185
vertex 224 167 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 221 4 185
vertex 224 167 185
vertex 224 4 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 221 4 195
vertex 224 4 195
vertex 224 167 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 221 4 195
vertex 224 167 195
vertex 221 167 195
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 221 4 185
vertex 224 4 185
vertex 224 4 195
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 221 4 185
vertex 224 4 195
vertex 221 4 195
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 221 167 185
vertex 221 167 195
vertex 224 167 195
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 221 167 185
vertex 224 167 195
vertex 224 167 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 221 4 185
vertex 221 4 195
vertex 221 167 195
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 221 4 185
vertex 221 167 195
vertex 221 167 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 224 4 185
vertex 224 167 185
vertex 224 167 195
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 224 4 185
vertex 224 167 195
vertex 224 4 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 18 8
vertex 4 62 8
vertex 47 62 8
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 18 8
vertex 47 62 8
vertex 47 18 8
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 18 10
vertex 47 18 10
vertex 47 62 10
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 18 10
vertex 47 62 10
vertex 4 62 10
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 18 8
vertex 47 18 8
vertex 47 18 10
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 18 8
vertex 47 18 10
vertex 4 18 10
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 62 8
vertex 4 62 10
vertex 47 62 10
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 62 8
vertex 47 62 10
vertex 47 62 8
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 18 8
vertex 4 18 10
vertex 4 62 10
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 18 8
vertex 4 62 10
vertex 4 62 8
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 47 18 8
vertex 47 62 8
vertex 47 62 10
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 47 18 8
vertex 47 62 10
vertex 47 18 10
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 62 8
vertex 4 106 8
vertex 47 106 8
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 62 8
vertex 47 106 8
vertex 47 62 8
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 62 10
vertex 47 62 10
vertex 47 106 10
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 62 10
vertex 47 106 10
vertex 4 106 10
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 62 8
vertex 47 62 8
vertex 47 62 10
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 62 8
vertex 47 62 10
vertex 4 62 10
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 106 8
vertex 4 106 10
vertex 47 106 10
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 106 8
vertex 47 106 10
vertex 47 106 8
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 62 8
vertex 4 62 10
vertex 4 106 10
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 62 8
vertex 4 106 10
vertex 4 106 8
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 47 62 8
vertex 47 106 8
vertex 47 106 10
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 47 62 8
vertex 47 106 10
vertex 47 62 10
endloop
endfacet
endsolid assembler
```

<!-- /stl -->

</details>
<details>
<summary><b>Day 13</b>: the first machines are in</summary>

<!-- stl 13 125 -->

```stl
solid assembler
facet normal 0 0 -1
outer loop
vertex 590 89 5
vertex 480 89 5
vertex 480 211 5
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 590 89 5
vertex 480 211 5
vertex 590 211 5
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 590 89 6
vertex 590 211 6
vertex 480 211 6
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 590 89 6
vertex 480 211 6
vertex 480 89 6
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 590 89 5
vertex 590 211 5
vertex 590 211 6
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 590 89 5
vertex 590 211 6
vertex 590 89 6
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 480 89 5
vertex 480 89 6
vertex 480 211 6
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 480 89 5
vertex 480 211 6
vertex 480 211 5
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 590 89 5
vertex 590 89 6
vertex 480 89 6
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 590 89 5
vertex 480 89 6
vertex 480 89 5
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 590 211 5
vertex 480 211 5
vertex 480 211 6
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 590 211 5
vertex 480 211 6
vertex 590 211 6
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 6 26 139
vertex 6 85 139
vertex 90 85 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 6 26 139
vertex 90 85 139
vertex 90 26 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 6 26 174
vertex 90 26 174
vertex 90 85 174
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 6 26 174
vertex 90 85 174
vertex 6 85 174
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 6 26 139
vertex 90 26 139
vertex 90 26 174
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 6 26 139
vertex 90 26 174
vertex 6 26 174
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 6 85 139
vertex 6 85 174
vertex 90 85 174
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 6 85 139
vertex 90 85 174
vertex 90 85 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 6 26 139
vertex 6 26 174
vertex 6 85 174
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 6 26 139
vertex 6 85 174
vertex 6 85 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 90 26 139
vertex 90 85 139
vertex 90 85 174
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 90 26 139
vertex 90 85 174
vertex 90 26 174
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 132 215 139
vertex 72 215 139
vertex 72 284 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 132 215 139
vertex 72 284 139
vertex 132 284 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 132 215 177
vertex 132 284 177
vertex 72 284 177
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 132 215 177
vertex 72 284 177
vertex 72 215 177
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 132 215 139
vertex 132 284 139
vertex 132 284 177
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 132 215 139
vertex 132 284 177
vertex 132 215 177
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 72 215 139
vertex 72 215 177
vertex 72 284 177
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 72 215 139
vertex 72 284 177
vertex 72 284 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 132 215 139
vertex 132 215 177
vertex 72 215 177
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 132 215 139
vertex 72 215 177
vertex 72 215 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 132 284 139
vertex 72 284 139
vertex 72 284 177
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 132 284 139
vertex 72 284 177
vertex 132 284 177
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 226 87 89
vertex 226 150 89
vertex 355 150 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 226 87 89
vertex 355 150 89
vertex 355 87 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 226 87 92
vertex 355 87 92
vertex 355 150 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 226 87 92
vertex 355 150 92
vertex 226 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 226 87 89
vertex 355 87 89
vertex 355 87 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 226 87 89
vertex 355 87 92
vertex 226 87 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 226 150 89
vertex 226 150 92
vertex 355 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 226 150 89
vertex 355 150 92
vertex 355 150 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 226 87 89
vertex 226 87 92
vertex 226 150 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 226 87 89
vertex 226 150 92
vertex 226 150 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 355 87 89
vertex 355 150 89
vertex 355 150 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 355 87 89
vertex 355 150 92
vertex 355 87 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 226 150 89
vertex 226 213 89
vertex 355 213 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 226 150 89
vertex 355 213 89
vertex 355 150 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 226 150 92
vertex 355 150 92
vertex 355 213 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 226 150 92
vertex 355 213 92
vertex 226 213 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 226 150 89
vertex 355 150 89
vertex 355 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 226 150 89
vertex 355 150 92
vertex 226 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 226 213 89
vertex 226 213 92
vertex 355 213 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 226 213 89
vertex 355 213 92
vertex 355 213 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 226 150 89
vertex 226 150 92
vertex 226 213 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 226 150 89
vertex 226 213 92
vertex 226 213 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 355 150 89
vertex 355 213 89
vertex 355 213 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 355 150 89
vertex 355 213 92
vertex 355 150 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 56 235 186
vertex 56 295 186
vertex 120 295 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 56 235 186
vertex 120 295 186
vertex 120 235 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 56 235 220
vertex 120 235 220
vertex 120 295 220
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 56 235 220
vertex 120 295 220
vertex 56 295 220
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 56 235 186
vertex 120 235 186
vertex 120 235 220
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 56 235 186
vertex 120 235 220
vertex 56 235 220
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 56 295 186
vertex 56 295 220
vertex 120 295 220
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 56 295 186
vertex 120 295 220
vertex 120 295 186
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 56 235 186
vertex 56 235 220
vertex 56 295 220
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 56 235 186
vertex 56 295 220
vertex 56 295 186
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 120 235 186
vertex 120 295 186
vertex 120 295 220
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 120 235 186
vertex 120 295 220
vertex 120 235 220
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 4 195
vertex 4 167 195
vertex 48 167 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 4 195
vertex 48 167 195
vertex 48 4 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 4 197
vertex 48 4 197
vertex 48 167 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 4 197
vertex 48 167 197
vertex 4 167 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 4 195
vertex 48 4 195
vertex 48 4 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 4 195
vertex 48 4 197
vertex 4 4 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 167 195
vertex 4 167 197
vertex 48 167 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 167 195
vertex 48 167 197
vertex 48 167 195
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 4 195
vertex 4 4 197
vertex 4 167 197
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 4 195
vertex 4 167 197
vertex 4 167 195
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 48 4 195
vertex 48 167 195
vertex 48 167 197
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 48 4 195
vertex 48 167 197
vertex 48 4 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 48 4 195
vertex 48 167 195
vertex 92 167 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 48 4 195
vertex 92 167 195
vertex 92 4 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 48 4 197
vertex 92 4 197
vertex 92 167 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 48 4 197
vertex 92 167 197
vertex 48 167 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 48 4 195
vertex 92 4 195
vertex 92 4 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 48 4 195
vertex 92 4 197
vertex 48 4 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 48 167 195
vertex 48 167 197
vertex 92 167 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 48 167 195
vertex 92 167 197
vertex 92 167 195
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 48 4 195
vertex 48 4 197
vertex 48 167 197
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 48 4 195
vertex 48 167 197
vertex 48 167 195
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 92 4 195
vertex 92 167 195
vertex 92 167 197
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 92 4 195
vertex 92 167 197
vertex 92 4 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 92 4 195
vertex 92 167 195
vertex 136 167 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 92 4 195
vertex 136 167 195
vertex 136 4 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 92 4 197
vertex 136 4 197
vertex 136 167 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 92 4 197
vertex 136 167 197
vertex 92 167 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 92 4 195
vertex 136 4 195
vertex 136 4 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 92 4 195
vertex 136 4 197
vertex 92 4 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 92 167 195
vertex 92 167 197
vertex 136 167 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 92 167 195
vertex 136 167 197
vertex 136 167 195
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 92 4 195
vertex 92 4 197
vertex 92 167 197
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 92 4 195
vertex 92 167 197
vertex 92 167 195
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 136 4 195
vertex 136 167 195
vertex 136 167 197
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 136 4 195
vertex 136 167 197
vertex 136 4 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 136 4 195
vertex 136 167 195
vertex 180 167 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 136 4 195
vertex 180 167 195
vertex 180 4 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 136 4 197
vertex 180 4 197
vertex 180 167 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 136 4 197
vertex 180 167 197
vertex 136 167 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 136 4 195
vertex 180 4 195
vertex 180 4 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 136 4 195
vertex 180 4 197
vertex 136 4 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 136 167 195
vertex 136 167 197
vertex 180 167 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 136 167 195
vertex 180 167 197
vertex 180 167 195
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 136 4 195
vertex 136 4 197
vertex 136 167 197
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 136 4 195
vertex 136 167 197
vertex 136 167 195
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 180 4 195
vertex 180 167 195
vertex 180 167 197
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 180 4 195
vertex 180 167 197
vertex 180 4 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 180 4 195
vertex 180 167 195
vertex 224 167 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 180 4 195
vertex 224 167 195
vertex 224 4 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 180 4 197
vertex 224 4 197
vertex 224 167 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 180 4 197
vertex 224 167 197
vertex 180 167 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 180 4 195
vertex 224 4 195
vertex 224 4 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 180 4 195
vertex 224 4 197
vertex 180 4 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 180 167 195
vertex 180 167 197
vertex 224 167 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 180 167 195
vertex 224 167 197
vertex 224 167 195
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 180 4 195
vertex 180 4 197
vertex 180 167 197
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 180 4 195
vertex 180 167 197
vertex 180 167 195
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 224 4 195
vertex 224 167 195
vertex 224 167 197
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 224 4 195
vertex 224 167 197
vertex 224 4 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 5 4 92
vertex 5 86 92
vertex 94 86 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 5 4 92
vertex 94 86 92
vertex 94 4 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 5 4 93
vertex 94 4 93
vertex 94 86 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 5 4 93
vertex 94 86 93
vertex 5 86 93
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 5 4 92
vertex 94 4 92
vertex 94 4 93
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 5 4 92
vertex 94 4 93
vertex 5 4 93
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 5 86 92
vertex 5 86 93
vertex 94 86 93
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 5 86 92
vertex 94 86 93
vertex 94 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 5 4 92
vertex 5 4 93
vertex 5 86 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 5 4 92
vertex 5 86 93
vertex 5 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 94 4 92
vertex 94 86 92
vertex 94 86 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 94 4 92
vertex 94 86 93
vertex 94 4 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 508 294 232
vertex 508 213 232
vertex 419 213 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 508 294 232
vertex 419 213 232
vertex 419 294 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 508 294 233
vertex 419 294 233
vertex 419 213 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 508 294 233
vertex 419 213 233
vertex 508 213 233
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 508 294 232
vertex 419 294 232
vertex 419 294 233
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 508 294 232
vertex 419 294 233
vertex 508 294 233
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 508 213 232
vertex 508 213 233
vertex 419 213 233
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 508 213 232
vertex 419 213 233
vertex 419 213 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 508 294 232
vertex 508 294 233
vertex 508 213 233
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 508 294 232
vertex 508 213 233
vertex 508 213 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 419 294 232
vertex 419 213 232
vertex 419 213 233
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 419 294 232
vertex 419 213 233
vertex 419 294 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 562 110 11
vertex 482 110 11
vertex 482 190 11
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 562 110 11
vertex 482 190 11
vertex 562 190 11
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 562 110 16
vertex 562 190 16
vertex 482 190 16
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 562 110 16
vertex 482 190 16
vertex 482 110 16
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 562 110 11
vertex 562 190 11
vertex 562 190 16
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 562 110 11
vertex 562 190 16
vertex 562 110 16
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 482 110 11
vertex 482 110 16
vertex 482 190 16
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 482 110 11
vertex 482 190 16
vertex 482 190 11
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 562 110 11
vertex 562 110 16
vertex 482 110 16
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 562 110 11
vertex 482 110 16
vertex 482 110 11
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 562 190 11
vertex 482 190 11
vertex 482 190 16
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 562 190 11
vertex 482 190 16
vertex 562 190 16
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 5 5 138
vertex 5 86 138
vertex 90 86 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 5 5 138
vertex 90 86 138
vertex 90 5 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 5 5 139
vertex 90 5 139
vertex 90 86 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 5 5 139
vertex 90 86 139
vertex 5 86 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 5 5 138
vertex 90 5 138
vertex 90 5 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 5 5 138
vertex 90 5 139
vertex 5 5 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 5 86 138
vertex 5 86 139
vertex 90 86 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 5 86 138
vertex 90 86 139
vertex 90 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 5 5 138
vertex 5 5 139
vertex 5 86 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 5 5 138
vertex 5 86 139
vertex 5 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 90 5 138
vertex 90 86 138
vertex 90 86 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 90 5 138
vertex 90 86 139
vertex 90 5 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 246 215 139
vertex 246 275 139
vertex 291 275 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 246 215 139
vertex 291 275 139
vertex 291 215 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 246 215 171
vertex 291 215 171
vertex 291 275 171
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 246 215 171
vertex 291 275 171
vertex 246 275 171
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 246 215 139
vertex 291 215 139
vertex 291 215 171
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 246 215 139
vertex 291 215 171
vertex 246 215 171
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 246 275 139
vertex 246 275 171
vertex 291 275 171
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 246 275 139
vertex 291 275 171
vertex 291 275 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 246 215 139
vertex 246 215 171
vertex 246 275 171
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 246 215 139
vertex 246 275 171
vertex 246 275 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 291 215 139
vertex 291 275 139
vertex 291 275 171
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 291 215 139
vertex 291 275 171
vertex 291 215 171
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 272 214 250
vertex 272 272 250
vertex 314 272 250
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 272 214 250
vertex 314 272 250
vertex 314 214 250
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 272 214 285
vertex 314 214 285
vertex 314 272 285
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 272 214 285
vertex 314 272 285
vertex 272 272 285
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 272 214 250
vertex 314 214 250
vertex 314 214 285
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 272 214 250
vertex 314 214 285
vertex 272 214 285
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 272 272 250
vertex 272 272 285
vertex 314 272 285
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 272 272 250
vertex 314 272 285
vertex 314 272 250
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 272 214 250
vertex 272 214 285
vertex 272 272 285
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 272 214 250
vertex 272 272 285
vertex 272 272 250
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 314 214 250
vertex 314 272 250
vertex 314 272 285
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 314 214 250
vertex 314 272 285
vertex 314 214 285
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 304 215 93
vertex 304 271 93
vertex 344 271 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 304 215 93
vertex 344 271 93
vertex 344 215 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 304 215 130
vertex 344 215 130
vertex 344 271 130
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 304 215 130
vertex 344 271 130
vertex 304 271 130
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 304 215 93
vertex 344 215 93
vertex 344 215 130
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 304 215 93
vertex 344 215 130
vertex 304 215 130
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 304 271 93
vertex 304 271 130
vertex 344 271 130
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 304 271 93
vertex 344 271 130
vertex 344 271 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 304 215 93
vertex 304 215 130
vertex 304 271 130
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 304 215 93
vertex 304 271 130
vertex 304 271 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 344 215 93
vertex 344 271 93
vertex 344 271 130
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 344 215 93
vertex 344 271 130
vertex 344 215 130
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 4 79
vertex 4 296 79
vertex 14 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 4 79
vertex 14 296 79
vertex 14 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 4 89
vertex 14 4 89
vertex 14 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 4 89
vertex 14 296 89
vertex 4 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 4 79
vertex 14 4 79
vertex 14 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 4 79
vertex 14 4 89
vertex 4 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 296 79
vertex 4 296 89
vertex 14 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 296 79
vertex 14 296 89
vertex 14 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 4 79
vertex 4 4 89
vertex 4 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 4 79
vertex 4 296 89
vertex 4 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 14 4 79
vertex 14 296 79
vertex 14 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 14 4 79
vertex 14 296 89
vertex 14 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 80 4 79
vertex 80 296 79
vertex 90 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 80 4 79
vertex 90 296 79
vertex 90 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 80 4 89
vertex 90 4 89
vertex 90 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 80 4 89
vertex 90 296 89
vertex 80 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 80 4 79
vertex 90 4 79
vertex 90 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 80 4 79
vertex 90 4 89
vertex 80 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 80 296 79
vertex 80 296 89
vertex 90 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 80 296 79
vertex 90 296 89
vertex 90 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 80 4 79
vertex 80 4 89
vertex 80 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 80 4 79
vertex 80 296 89
vertex 80 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 90 4 79
vertex 90 296 79
vertex 90 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 90 4 79
vertex 90 296 89
vertex 90 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 156 4 79
vertex 156 296 79
vertex 166 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 156 4 79
vertex 166 296 79
vertex 166 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 156 4 89
vertex 166 4 89
vertex 166 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 156 4 89
vertex 166 296 89
vertex 156 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 156 4 79
vertex 166 4 79
vertex 166 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 156 4 79
vertex 166 4 89
vertex 156 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 156 296 79
vertex 156 296 89
vertex 166 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 156 296 79
vertex 166 296 89
vertex 166 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 156 4 79
vertex 156 4 89
vertex 156 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 156 4 79
vertex 156 296 89
vertex 156 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 166 4 79
vertex 166 296 79
vertex 166 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 166 4 79
vertex 166 296 89
vertex 166 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 221 4 79
vertex 221 296 79
vertex 231 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 221 4 79
vertex 231 296 79
vertex 231 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 221 4 89
vertex 231 4 89
vertex 231 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 221 4 89
vertex 231 296 89
vertex 221 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 221 4 79
vertex 231 4 79
vertex 231 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 221 4 79
vertex 231 4 89
vertex 221 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 221 296 79
vertex 221 296 89
vertex 231 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 221 296 79
vertex 231 296 89
vertex 231 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 221 4 79
vertex 221 4 89
vertex 221 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 221 4 79
vertex 221 296 89
vertex 221 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 231 4 79
vertex 231 296 79
vertex 231 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 231 4 79
vertex 231 296 89
vertex 231 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 350 4 79
vertex 350 296 79
vertex 360 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 350 4 79
vertex 360 296 79
vertex 360 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 350 4 89
vertex 360 4 89
vertex 360 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 350 4 89
vertex 360 296 89
vertex 350 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 350 4 79
vertex 360 4 79
vertex 360 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 350 4 79
vertex 360 4 89
vertex 350 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 350 296 79
vertex 350 296 89
vertex 360 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 350 296 79
vertex 360 296 89
vertex 360 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 350 4 79
vertex 350 4 89
vertex 350 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 350 4 79
vertex 350 296 89
vertex 350 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 360 4 79
vertex 360 296 79
vertex 360 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 360 4 79
vertex 360 296 89
vertex 360 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 427 4 79
vertex 427 296 79
vertex 437 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 427 4 79
vertex 437 296 79
vertex 437 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 427 4 89
vertex 437 4 89
vertex 437 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 427 4 89
vertex 437 296 89
vertex 427 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 427 4 79
vertex 437 4 79
vertex 437 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 427 4 79
vertex 437 4 89
vertex 427 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 427 296 79
vertex 427 296 89
vertex 437 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 427 296 79
vertex 437 296 89
vertex 437 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 427 4 79
vertex 427 4 89
vertex 427 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 427 4 79
vertex 427 296 89
vertex 427 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 437 4 79
vertex 437 296 79
vertex 437 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 437 4 79
vertex 437 296 89
vertex 437 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 470 4 79
vertex 470 296 79
vertex 480 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 470 4 79
vertex 480 296 79
vertex 480 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 470 4 89
vertex 480 4 89
vertex 480 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 470 4 89
vertex 480 296 89
vertex 470 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 470 4 79
vertex 480 4 79
vertex 480 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 470 4 79
vertex 480 4 89
vertex 470 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 470 296 79
vertex 470 296 89
vertex 480 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 470 296 79
vertex 480 296 89
vertex 480 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 470 4 79
vertex 470 4 89
vertex 470 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 470 4 79
vertex 470 296 89
vertex 470 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 480 4 79
vertex 480 296 79
vertex 480 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 480 4 79
vertex 480 296 89
vertex 480 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 590 4 79
vertex 590 296 79
vertex 600 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 590 4 79
vertex 600 296 79
vertex 600 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 590 4 89
vertex 600 4 89
vertex 600 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 590 4 89
vertex 600 296 89
vertex 590 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 590 4 79
vertex 600 4 79
vertex 600 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 590 4 79
vertex 600 4 89
vertex 590 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 590 296 79
vertex 590 296 89
vertex 600 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 590 296 79
vertex 600 296 89
vertex 600 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 590 4 79
vertex 590 4 89
vertex 590 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 590 4 79
vertex 590 296 89
vertex 590 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 600 4 79
vertex 600 296 79
vertex 600 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 600 4 79
vertex 600 296 89
vertex 600 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 345 65 139
vertex 345 5 139
vertex 303 5 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 345 65 139
vertex 303 5 139
vertex 303 65 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 345 65 169
vertex 303 65 169
vertex 303 5 169
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 345 65 169
vertex 303 5 169
vertex 345 5 169
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 345 65 139
vertex 303 65 139
vertex 303 65 169
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 345 65 139
vertex 303 65 169
vertex 345 65 169
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 345 5 139
vertex 345 5 169
vertex 303 5 169
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 345 5 139
vertex 303 5 169
vertex 303 5 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 345 65 139
vertex 345 65 169
vertex 345 5 169
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 345 65 139
vertex 345 5 169
vertex 345 5 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 303 65 139
vertex 303 5 139
vertex 303 5 169
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 303 65 139
vertex 303 5 169
vertex 303 65 169
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 355 87 89
vertex 355 150 89
vertex 436 150 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 355 87 89
vertex 436 150 89
vertex 436 87 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 355 87 92
vertex 436 87 92
vertex 436 150 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 355 87 92
vertex 436 150 92
vertex 355 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 355 87 89
vertex 436 87 89
vertex 436 87 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 355 87 89
vertex 436 87 92
vertex 355 87 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 355 150 89
vertex 355 150 92
vertex 436 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 355 150 89
vertex 436 150 92
vertex 436 150 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 355 87 89
vertex 355 87 92
vertex 355 150 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 355 87 89
vertex 355 150 92
vertex 355 150 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 436 87 89
vertex 436 150 89
vertex 436 150 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 436 87 89
vertex 436 150 92
vertex 436 87 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 355 150 89
vertex 355 213 89
vertex 436 213 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 355 150 89
vertex 436 213 89
vertex 436 150 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 355 150 92
vertex 436 150 92
vertex 436 213 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 355 150 92
vertex 436 213 92
vertex 355 213 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 355 150 89
vertex 436 150 89
vertex 436 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 355 150 89
vertex 436 150 92
vertex 355 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 355 213 89
vertex 355 213 92
vertex 436 213 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 355 213 89
vertex 436 213 92
vertex 436 213 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 355 150 89
vertex 355 150 92
vertex 355 213 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 355 150 89
vertex 355 213 92
vertex 355 213 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 436 150 89
vertex 436 213 89
vertex 436 213 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 436 150 89
vertex 436 213 92
vertex 436 150 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 55 214 185
vertex 55 295 185
vertex 121 295 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 55 214 185
vertex 121 295 185
vertex 121 214 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 55 214 186
vertex 121 214 186
vertex 121 295 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 55 214 186
vertex 121 295 186
vertex 55 295 186
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 55 214 185
vertex 121 214 185
vertex 121 214 186
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 55 214 185
vertex 121 214 186
vertex 55 214 186
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 55 295 185
vertex 55 295 186
vertex 121 295 186
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 55 295 185
vertex 121 295 186
vertex 121 295 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 55 214 185
vertex 55 214 186
vertex 55 295 186
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 55 214 185
vertex 55 295 186
vertex 55 295 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 121 214 185
vertex 121 295 185
vertex 121 295 186
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 121 214 185
vertex 121 295 186
vertex 121 214 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 425 240 139
vertex 425 295 139
vertex 459 295 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 425 240 139
vertex 459 295 139
vertex 459 240 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 425 240 180
vertex 459 240 180
vertex 459 295 180
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 425 240 180
vertex 459 295 180
vertex 425 295 180
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 425 240 139
vertex 459 240 139
vertex 459 240 180
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 425 240 139
vertex 459 240 180
vertex 425 240 180
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 425 295 139
vertex 425 295 180
vertex 459 295 180
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 425 295 139
vertex 459 295 180
vertex 459 295 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 425 240 139
vertex 425 240 180
vertex 425 295 180
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 425 240 139
vertex 425 295 180
vertex 425 295 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 459 240 139
vertex 459 295 139
vertex 459 295 180
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 459 240 139
vertex 459 295 180
vertex 459 240 180
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 87 89
vertex 4 150 89
vertex 85 150 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 87 89
vertex 85 150 89
vertex 85 87 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 87 92
vertex 85 87 92
vertex 85 150 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 87 92
vertex 85 150 92
vertex 4 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 87 89
vertex 85 87 89
vertex 85 87 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 87 89
vertex 85 87 92
vertex 4 87 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 150 89
vertex 4 150 92
vertex 85 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 150 89
vertex 85 150 92
vertex 85 150 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 87 89
vertex 4 87 92
vertex 4 150 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 87 89
vertex 4 150 92
vertex 4 150 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 87 89
vertex 85 150 89
vertex 85 150 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 87 89
vertex 85 150 92
vertex 85 87 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 150 89
vertex 4 213 89
vertex 85 213 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 150 89
vertex 85 213 89
vertex 85 150 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 150 92
vertex 85 150 92
vertex 85 213 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 150 92
vertex 85 213 92
vertex 4 213 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 150 89
vertex 85 150 89
vertex 85 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 150 89
vertex 85 150 92
vertex 4 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 213 89
vertex 4 213 92
vertex 85 213 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 213 89
vertex 85 213 92
vertex 85 213 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 150 89
vertex 4 150 92
vertex 4 213 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 150 89
vertex 4 213 92
vertex 4 213 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 150 89
vertex 85 213 89
vertex 85 213 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 150 89
vertex 85 213 92
vertex 85 150 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 6 25 93
vertex 6 85 93
vertex 94 85 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 6 25 93
vertex 94 85 93
vertex 94 25 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 6 25 93
vertex 94 25 93
vertex 94 85 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 6 25 93
vertex 94 85 93
vertex 6 85 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 87 89
vertex 85 150 89
vertex 161 150 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 87 89
vertex 161 150 89
vertex 161 87 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 87 92
vertex 161 87 92
vertex 161 150 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 87 92
vertex 161 150 92
vertex 85 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 87 89
vertex 161 87 89
vertex 161 87 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 87 89
vertex 161 87 92
vertex 85 87 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 150 89
vertex 85 150 92
vertex 161 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 150 89
vertex 161 150 92
vertex 161 150 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 87 89
vertex 85 87 92
vertex 85 150 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 87 89
vertex 85 150 92
vertex 85 150 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 161 87 89
vertex 161 150 89
vertex 161 150 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 161 87 89
vertex 161 150 92
vertex 161 87 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 150 89
vertex 85 213 89
vertex 161 213 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 150 89
vertex 161 213 89
vertex 161 150 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 150 92
vertex 161 150 92
vertex 161 213 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 150 92
vertex 161 213 92
vertex 85 213 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 150 89
vertex 161 150 89
vertex 161 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 150 89
vertex 161 150 92
vertex 85 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 213 89
vertex 85 213 92
vertex 161 213 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 213 89
vertex 161 213 92
vertex 161 213 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 150 89
vertex 85 150 92
vertex 85 213 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 150 89
vertex 85 213 92
vertex 85 213 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 161 150 89
vertex 161 213 89
vertex 161 213 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 161 150 89
vertex 161 213 92
vertex 161 150 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 258 27 139
vertex 258 85 139
vertex 302 85 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 258 27 139
vertex 302 85 139
vertex 302 27 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 258 27 163
vertex 302 27 163
vertex 302 85 163
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 258 27 163
vertex 302 85 163
vertex 258 85 163
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 258 27 139
vertex 302 27 139
vertex 302 27 163
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 258 27 139
vertex 302 27 163
vertex 258 27 163
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 258 85 139
vertex 258 85 163
vertex 302 85 163
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 258 85 139
vertex 302 85 163
vertex 302 85 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 258 27 139
vertex 258 27 163
vertex 258 85 163
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 258 27 139
vertex 258 85 163
vertex 258 85 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 302 27 139
vertex 302 85 139
vertex 302 85 163
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 302 27 139
vertex 302 85 163
vertex 302 27 163
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 150 214 232
vertex 150 273 232
vertex 232 273 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 150 214 232
vertex 232 273 232
vertex 232 214 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 150 214 233
vertex 232 214 233
vertex 232 273 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 150 214 233
vertex 232 273 233
vertex 150 273 233
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 150 214 232
vertex 232 214 232
vertex 232 214 233
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 150 214 232
vertex 232 214 233
vertex 150 214 233
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 150 273 232
vertex 150 273 233
vertex 232 273 233
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 150 273 232
vertex 232 273 233
vertex 232 273 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 150 214 232
vertex 150 214 233
vertex 150 273 233
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 150 214 232
vertex 150 273 233
vertex 150 273 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 232 214 232
vertex 232 273 232
vertex 232 273 233
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 232 214 232
vertex 232 273 233
vertex 232 214 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 91 86 138
vertex 152 86 138
vertex 152 9 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 91 86 138
vertex 152 9 138
vertex 91 9 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 91 86 139
vertex 91 9 139
vertex 152 9 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 91 86 139
vertex 152 9 139
vertex 152 86 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 91 86 138
vertex 91 9 138
vertex 91 9 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 91 86 138
vertex 91 9 139
vertex 91 86 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 152 86 138
vertex 152 86 139
vertex 152 9 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 152 86 138
vertex 152 9 139
vertex 152 9 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 91 86 138
vertex 91 86 139
vertex 152 86 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 91 86 138
vertex 152 86 139
vertex 152 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 91 9 138
vertex 152 9 138
vertex 152 9 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 91 9 138
vertex 152 9 139
vertex 91 9 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 150 215 233
vertex 150 272 233
vertex 231 272 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 150 215 233
vertex 231 272 233
vertex 231 215 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 150 215 234
vertex 231 215 234
vertex 231 272 234
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 150 215 234
vertex 231 272 234
vertex 150 272 234
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 150 215 233
vertex 231 215 233
vertex 231 215 234
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 150 215 233
vertex 231 215 234
vertex 150 215 234
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 150 272 233
vertex 150 272 234
vertex 231 272 234
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 150 272 233
vertex 231 272 234
vertex 231 272 233
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 150 215 233
vertex 150 215 234
vertex 150 272 234
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 150 215 233
vertex 150 272 234
vertex 150 272 233
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 231 215 233
vertex 231 272 233
vertex 231 272 234
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 231 215 233
vertex 231 272 234
vertex 231 215 234
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 92 85 139
vertex 152 85 139
vertex 152 9 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 92 85 139
vertex 152 9 139
vertex 92 9 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 92 85 140
vertex 92 9 140
vertex 152 9 140
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 92 85 140
vertex 152 9 140
vertex 152 85 140
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 92 85 139
vertex 92 9 139
vertex 92 9 140
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 92 85 139
vertex 92 9 140
vertex 92 85 140
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 152 85 139
vertex 152 85 140
vertex 152 9 140
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 152 85 139
vertex 152 9 140
vertex 152 9 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 92 85 139
vertex 92 85 140
vertex 152 85 140
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 92 85 139
vertex 152 85 140
vertex 152 85 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 92 9 139
vertex 152 9 139
vertex 152 9 140
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 92 9 139
vertex 152 9 140
vertex 92 9 140
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 133 214 138
vertex 71 214 138
vertex 71 284 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 133 214 138
vertex 71 284 138
vertex 133 284 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 133 214 139
vertex 133 284 139
vertex 71 284 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 133 214 139
vertex 71 284 139
vertex 71 214 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 133 214 138
vertex 133 284 138
vertex 133 284 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 133 214 138
vertex 133 284 139
vertex 133 214 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 71 214 138
vertex 71 214 139
vertex 71 284 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 71 214 138
vertex 71 284 139
vertex 71 284 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 133 214 138
vertex 133 214 139
vertex 71 214 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 133 214 138
vertex 71 214 139
vertex 71 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 133 284 138
vertex 71 284 138
vertex 71 284 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 133 284 138
vertex 71 284 139
vertex 133 284 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 161 87 89
vertex 161 150 89
vertex 226 150 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 161 87 89
vertex 226 150 89
vertex 226 87 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 161 87 92
vertex 226 87 92
vertex 226 150 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 161 87 92
vertex 226 150 92
vertex 161 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 161 87 89
vertex 226 87 89
vertex 226 87 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 161 87 89
vertex 226 87 92
vertex 161 87 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 161 150 89
vertex 161 150 92
vertex 226 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 161 150 89
vertex 226 150 92
vertex 226 150 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 161 87 89
vertex 161 87 92
vertex 161 150 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 161 87 89
vertex 161 150 92
vertex 161 150 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 226 87 89
vertex 226 150 89
vertex 226 150 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 226 87 89
vertex 226 150 92
vertex 226 87 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 161 150 89
vertex 161 213 89
vertex 226 213 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 161 150 89
vertex 226 213 89
vertex 226 150 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 161 150 92
vertex 226 150 92
vertex 226 213 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 161 150 92
vertex 226 213 92
vertex 161 213 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 161 150 89
vertex 226 150 89
vertex 226 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 161 150 89
vertex 226 150 92
vertex 161 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 161 213 89
vertex 161 213 92
vertex 226 213 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 161 213 89
vertex 226 213 92
vertex 226 213 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 161 150 89
vertex 161 150 92
vertex 161 213 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 161 150 89
vertex 161 213 92
vertex 161 213 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 226 150 89
vertex 226 213 89
vertex 226 213 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 226 150 89
vertex 226 213 92
vertex 226 150 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 207 214 92
vertex 156 214 92
vertex 156 291 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 207 214 92
vertex 156 291 92
vertex 207 291 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 207 214 93
vertex 207 291 93
vertex 156 291 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 207 214 93
vertex 156 291 93
vertex 156 214 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 207 214 92
vertex 207 291 92
vertex 207 291 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 207 214 92
vertex 207 291 93
vertex 207 214 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 156 214 92
vertex 156 214 93
vertex 156 291 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 156 214 92
vertex 156 291 93
vertex 156 291 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 207 214 92
vertex 207 214 93
vertex 156 214 93
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 207 214 92
vertex 156 214 93
vertex 156 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 207 291 92
vertex 156 291 92
vertex 156 291 93
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 207 291 92
vertex 156 291 93
vertex 207 291 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 394 62 185
vertex 394 86 185
vertex 554 86 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 394 62 185
vertex 554 86 185
vertex 554 62 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 394 62 186
vertex 554 62 186
vertex 554 86 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 394 62 186
vertex 554 86 186
vertex 394 86 186
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 394 62 185
vertex 554 62 185
vertex 554 62 186
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 394 62 185
vertex 554 62 186
vertex 394 62 186
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 394 86 185
vertex 394 86 186
vertex 554 86 186
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 394 86 185
vertex 554 86 186
vertex 554 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 394 62 185
vertex 394 62 186
vertex 394 86 186
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 394 62 185
vertex 394 86 186
vertex 394 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 554 62 185
vertex 554 86 185
vertex 554 86 186
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 554 62 185
vertex 554 86 186
vertex 554 62 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 5 138
vertex 208 86 138
vertex 256 86 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 5 138
vertex 256 86 138
vertex 256 5 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 5 139
vertex 256 5 139
vertex 256 86 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 5 139
vertex 256 86 139
vertex 208 86 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 5 138
vertex 256 5 138
vertex 256 5 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 5 138
vertex 256 5 139
vertex 208 5 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 86 138
vertex 208 86 139
vertex 256 86 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 86 138
vertex 256 86 139
vertex 256 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 5 138
vertex 208 5 139
vertex 208 86 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 5 138
vertex 208 86 139
vertex 208 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 256 5 138
vertex 256 86 138
vertex 256 86 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 256 5 138
vertex 256 86 139
vertex 256 5 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 527 181 16
vertex 517 181 16
vertex 517 187 16
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 527 181 16
vertex 517 187 16
vertex 527 187 16
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 527 181 260
vertex 527 187 260
vertex 517 187 260
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 527 181 260
vertex 517 187 260
vertex 517 181 260
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 527 181 16
vertex 527 187 16
vertex 527 187 260
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 527 181 16
vertex 527 187 260
vertex 527 181 260
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 517 181 16
vertex 517 181 260
vertex 517 187 260
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 517 181 16
vertex 517 187 260
vertex 517 187 16
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 527 181 16
vertex 527 181 260
vertex 517 181 260
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 527 181 16
vertex 517 181 260
vertex 517 181 16
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 527 187 16
vertex 517 187 16
vertex 517 187 260
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 527 187 16
vertex 517 187 260
vertex 527 187 260
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 527 113 16
vertex 517 113 16
vertex 517 119 16
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 527 113 16
vertex 517 119 16
vertex 527 119 16
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 527 113 260
vertex 527 119 260
vertex 517 119 260
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 527 113 260
vertex 517 119 260
vertex 517 113 260
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 527 113 16
vertex 527 119 16
vertex 527 119 260
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 527 113 16
vertex 527 119 260
vertex 527 113 260
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 517 113 16
vertex 517 113 260
vertex 517 119 260
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 517 113 16
vertex 517 119 260
vertex 517 119 16
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 527 113 16
vertex 527 113 260
vertex 517 113 260
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 527 113 16
vertex 517 113 260
vertex 517 113 16
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 527 119 16
vertex 517 119 16
vertex 517 119 260
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 527 119 16
vertex 517 119 260
vertex 527 119 260
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 207 215 93
vertex 157 215 93
vertex 157 291 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 207 215 93
vertex 157 291 93
vertex 207 291 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 207 215 93
vertex 207 291 93
vertex 157 291 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 207 215 93
vertex 157 291 93
vertex 157 215 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 4 89
vertex 3 86 89
vertex 44 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 4 89
vertex 44 86 89
vertex 44 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 4 92
vertex 44 4 92
vertex 44 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 4 92
vertex 44 86 92
vertex 3 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 4 89
vertex 44 4 89
vertex 44 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 4 89
vertex 44 4 92
vertex 3 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 86 89
vertex 3 86 92
vertex 44 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 86 89
vertex 44 86 92
vertex 44 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 4 89
vertex 3 4 92
vertex 3 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 4 89
vertex 3 86 92
vertex 3 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 4 89
vertex 44 86 89
vertex 44 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 4 89
vertex 44 86 92
vertex 44 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 4 89
vertex 44 86 89
vertex 85 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 4 89
vertex 85 86 89
vertex 85 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 4 92
vertex 85 4 92
vertex 85 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 4 92
vertex 85 86 92
vertex 44 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 4 89
vertex 85 4 89
vertex 85 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 4 89
vertex 85 4 92
vertex 44 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 86 89
vertex 44 86 92
vertex 85 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 86 89
vertex 85 86 92
vertex 85 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 4 89
vertex 44 4 92
vertex 44 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 4 89
vertex 44 86 92
vertex 44 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 4 89
vertex 85 86 89
vertex 85 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 4 89
vertex 85 86 92
vertex 85 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 4 89
vertex 85 86 89
vertex 126 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 4 89
vertex 126 86 89
vertex 126 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 4 92
vertex 126 4 92
vertex 126 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 4 92
vertex 126 86 92
vertex 85 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 4 89
vertex 126 4 89
vertex 126 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 4 89
vertex 126 4 92
vertex 85 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 86 89
vertex 85 86 92
vertex 126 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 86 89
vertex 126 86 92
vertex 126 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 4 89
vertex 85 4 92
vertex 85 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 4 89
vertex 85 86 92
vertex 85 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 4 89
vertex 126 86 89
vertex 126 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 4 89
vertex 126 86 92
vertex 126 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 4 89
vertex 126 86 89
vertex 167 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 4 89
vertex 167 86 89
vertex 167 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 4 92
vertex 167 4 92
vertex 167 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 4 92
vertex 167 86 92
vertex 126 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 4 89
vertex 167 4 89
vertex 167 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 4 89
vertex 167 4 92
vertex 126 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 86 89
vertex 126 86 92
vertex 167 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 86 89
vertex 167 86 92
vertex 167 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 4 89
vertex 126 4 92
vertex 126 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 4 89
vertex 126 86 92
vertex 126 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 4 89
vertex 167 86 89
vertex 167 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 4 89
vertex 167 86 92
vertex 167 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 4 89
vertex 167 86 89
vertex 208 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 4 89
vertex 208 86 89
vertex 208 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 4 92
vertex 208 4 92
vertex 208 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 4 92
vertex 208 86 92
vertex 167 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 4 89
vertex 208 4 89
vertex 208 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 4 89
vertex 208 4 92
vertex 167 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 86 89
vertex 167 86 92
vertex 208 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 86 89
vertex 208 86 92
vertex 208 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 4 89
vertex 167 4 92
vertex 167 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 4 89
vertex 167 86 92
vertex 167 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 4 89
vertex 208 86 89
vertex 208 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 4 89
vertex 208 86 92
vertex 208 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 4 89
vertex 208 86 89
vertex 249 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 4 89
vertex 249 86 89
vertex 249 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 4 92
vertex 249 4 92
vertex 249 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 4 92
vertex 249 86 92
vertex 208 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 4 89
vertex 249 4 89
vertex 249 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 4 89
vertex 249 4 92
vertex 208 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 86 89
vertex 208 86 92
vertex 249 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 86 89
vertex 249 86 92
vertex 249 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 4 89
vertex 208 4 92
vertex 208 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 4 89
vertex 208 86 92
vertex 208 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 4 89
vertex 249 86 89
vertex 249 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 4 89
vertex 249 86 92
vertex 249 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 4 89
vertex 249 86 89
vertex 290 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 4 89
vertex 290 86 89
vertex 290 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 4 92
vertex 290 4 92
vertex 290 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 4 92
vertex 290 86 92
vertex 249 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 4 89
vertex 290 4 89
vertex 290 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 4 89
vertex 290 4 92
vertex 249 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 86 89
vertex 249 86 92
vertex 290 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 86 89
vertex 290 86 92
vertex 290 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 4 89
vertex 249 4 92
vertex 249 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 4 89
vertex 249 86 92
vertex 249 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 4 89
vertex 290 86 89
vertex 290 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 4 89
vertex 290 86 92
vertex 290 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 4 89
vertex 290 86 89
vertex 331 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 4 89
vertex 331 86 89
vertex 331 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 4 92
vertex 331 4 92
vertex 331 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 4 92
vertex 331 86 92
vertex 290 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 4 89
vertex 331 4 89
vertex 331 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 4 89
vertex 331 4 92
vertex 290 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 86 89
vertex 290 86 92
vertex 331 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 86 89
vertex 331 86 92
vertex 331 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 4 89
vertex 290 4 92
vertex 290 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 4 89
vertex 290 86 92
vertex 290 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 4 89
vertex 331 86 89
vertex 331 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 4 89
vertex 331 86 92
vertex 331 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 4 89
vertex 331 86 89
vertex 372 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 4 89
vertex 372 86 89
vertex 372 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 4 92
vertex 372 4 92
vertex 372 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 4 92
vertex 372 86 92
vertex 331 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 4 89
vertex 372 4 89
vertex 372 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 4 89
vertex 372 4 92
vertex 331 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 86 89
vertex 331 86 92
vertex 372 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 86 89
vertex 372 86 92
vertex 372 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 4 89
vertex 331 4 92
vertex 331 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 4 89
vertex 331 86 92
vertex 331 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 4 89
vertex 372 86 89
vertex 372 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 4 89
vertex 372 86 92
vertex 372 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 4 89
vertex 372 86 89
vertex 413 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 4 89
vertex 413 86 89
vertex 413 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 4 92
vertex 413 4 92
vertex 413 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 4 92
vertex 413 86 92
vertex 372 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 4 89
vertex 413 4 89
vertex 413 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 4 89
vertex 413 4 92
vertex 372 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 86 89
vertex 372 86 92
vertex 413 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 86 89
vertex 413 86 92
vertex 413 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 4 89
vertex 372 4 92
vertex 372 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 4 89
vertex 372 86 92
vertex 372 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 4 89
vertex 413 86 89
vertex 413 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 4 89
vertex 413 86 92
vertex 413 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 4 89
vertex 413 86 89
vertex 454 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 4 89
vertex 454 86 89
vertex 454 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 4 92
vertex 454 4 92
vertex 454 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 4 92
vertex 454 86 92
vertex 413 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 4 89
vertex 454 4 89
vertex 454 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 4 89
vertex 454 4 92
vertex 413 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 86 89
vertex 413 86 92
vertex 454 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 86 89
vertex 454 86 92
vertex 454 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 4 89
vertex 413 4 92
vertex 413 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 4 89
vertex 413 86 92
vertex 413 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 4 89
vertex 454 86 89
vertex 454 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 4 89
vertex 454 86 92
vertex 454 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 4 89
vertex 454 86 89
vertex 495 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 4 89
vertex 495 86 89
vertex 495 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 4 92
vertex 495 4 92
vertex 495 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 4 92
vertex 495 86 92
vertex 454 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 4 89
vertex 495 4 89
vertex 495 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 4 89
vertex 495 4 92
vertex 454 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 86 89
vertex 454 86 92
vertex 495 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 86 89
vertex 495 86 92
vertex 495 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 4 89
vertex 454 4 92
vertex 454 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 4 89
vertex 454 86 92
vertex 454 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 4 89
vertex 495 86 89
vertex 495 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 4 89
vertex 495 86 92
vertex 495 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 4 89
vertex 495 86 89
vertex 536 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 4 89
vertex 536 86 89
vertex 536 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 4 92
vertex 536 4 92
vertex 536 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 4 92
vertex 536 86 92
vertex 495 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 4 89
vertex 536 4 89
vertex 536 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 4 89
vertex 536 4 92
vertex 495 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 86 89
vertex 495 86 92
vertex 536 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 86 89
vertex 536 86 92
vertex 536 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 4 89
vertex 495 4 92
vertex 495 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 4 89
vertex 495 86 92
vertex 495 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 4 89
vertex 536 86 89
vertex 536 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 4 89
vertex 536 86 92
vertex 536 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 4 89
vertex 536 86 89
vertex 577 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 4 89
vertex 577 86 89
vertex 577 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 4 92
vertex 577 4 92
vertex 577 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 4 92
vertex 577 86 92
vertex 536 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 4 89
vertex 577 4 89
vertex 577 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 4 89
vertex 577 4 92
vertex 536 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 86 89
vertex 536 86 92
vertex 577 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 86 89
vertex 577 86 92
vertex 577 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 4 89
vertex 536 4 92
vertex 536 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 4 89
vertex 536 86 92
vertex 536 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 4 89
vertex 577 86 89
vertex 577 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 4 89
vertex 577 86 92
vertex 577 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 89
vertex 3 296 89
vertex 44 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 89
vertex 44 296 89
vertex 44 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 92
vertex 44 214 92
vertex 44 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 92
vertex 44 296 92
vertex 3 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 89
vertex 44 214 89
vertex 44 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 89
vertex 44 214 92
vertex 3 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 89
vertex 3 296 92
vertex 44 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 89
vertex 44 296 92
vertex 44 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 89
vertex 3 214 92
vertex 3 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 89
vertex 3 296 92
vertex 3 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 89
vertex 44 296 89
vertex 44 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 89
vertex 44 296 92
vertex 44 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 214 89
vertex 44 296 89
vertex 85 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 214 89
vertex 85 296 89
vertex 85 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 214 92
vertex 85 214 92
vertex 85 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 214 92
vertex 85 296 92
vertex 44 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 214 89
vertex 85 214 89
vertex 85 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 214 89
vertex 85 214 92
vertex 44 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 296 89
vertex 44 296 92
vertex 85 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 296 89
vertex 85 296 92
vertex 85 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 214 89
vertex 44 214 92
vertex 44 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 214 89
vertex 44 296 92
vertex 44 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 214 89
vertex 85 296 89
vertex 85 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 214 89
vertex 85 296 92
vertex 85 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 214 89
vertex 85 296 89
vertex 126 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 214 89
vertex 126 296 89
vertex 126 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 214 92
vertex 126 214 92
vertex 126 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 214 92
vertex 126 296 92
vertex 85 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 214 89
vertex 126 214 89
vertex 126 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 214 89
vertex 126 214 92
vertex 85 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 296 89
vertex 85 296 92
vertex 126 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 296 89
vertex 126 296 92
vertex 126 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 214 89
vertex 85 214 92
vertex 85 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 214 89
vertex 85 296 92
vertex 85 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 214 89
vertex 126 296 89
vertex 126 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 214 89
vertex 126 296 92
vertex 126 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 214 89
vertex 126 296 89
vertex 167 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 214 89
vertex 167 296 89
vertex 167 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 214 92
vertex 167 214 92
vertex 167 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 214 92
vertex 167 296 92
vertex 126 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 214 89
vertex 167 214 89
vertex 167 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 214 89
vertex 167 214 92
vertex 126 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 296 89
vertex 126 296 92
vertex 167 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 296 89
vertex 167 296 92
vertex 167 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 214 89
vertex 126 214 92
vertex 126 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 214 89
vertex 126 296 92
vertex 126 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 214 89
vertex 167 296 89
vertex 167 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 214 89
vertex 167 296 92
vertex 167 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 214 89
vertex 167 296 89
vertex 208 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 214 89
vertex 208 296 89
vertex 208 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 214 92
vertex 208 214 92
vertex 208 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 214 92
vertex 208 296 92
vertex 167 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 214 89
vertex 208 214 89
vertex 208 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 214 89
vertex 208 214 92
vertex 167 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 296 89
vertex 167 296 92
vertex 208 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 296 89
vertex 208 296 92
vertex 208 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 214 89
vertex 167 214 92
vertex 167 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 214 89
vertex 167 296 92
vertex 167 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 214 89
vertex 208 296 89
vertex 208 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 214 89
vertex 208 296 92
vertex 208 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 214 89
vertex 208 296 89
vertex 249 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 214 89
vertex 249 296 89
vertex 249 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 214 92
vertex 249 214 92
vertex 249 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 214 92
vertex 249 296 92
vertex 208 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 214 89
vertex 249 214 89
vertex 249 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 214 89
vertex 249 214 92
vertex 208 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 296 89
vertex 208 296 92
vertex 249 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 296 89
vertex 249 296 92
vertex 249 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 214 89
vertex 208 214 92
vertex 208 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 214 89
vertex 208 296 92
vertex 208 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 214 89
vertex 249 296 89
vertex 249 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 214 89
vertex 249 296 92
vertex 249 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 214 89
vertex 249 296 89
vertex 290 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 214 89
vertex 290 296 89
vertex 290 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 214 92
vertex 290 214 92
vertex 290 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 214 92
vertex 290 296 92
vertex 249 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 214 89
vertex 290 214 89
vertex 290 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 214 89
vertex 290 214 92
vertex 249 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 296 89
vertex 249 296 92
vertex 290 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 296 89
vertex 290 296 92
vertex 290 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 214 89
vertex 249 214 92
vertex 249 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 214 89
vertex 249 296 92
vertex 249 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 214 89
vertex 290 296 89
vertex 290 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 214 89
vertex 290 296 92
vertex 290 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 214 89
vertex 290 296 89
vertex 331 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 214 89
vertex 331 296 89
vertex 331 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 214 92
vertex 331 214 92
vertex 331 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 214 92
vertex 331 296 92
vertex 290 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 214 89
vertex 331 214 89
vertex 331 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 214 89
vertex 331 214 92
vertex 290 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 296 89
vertex 290 296 92
vertex 331 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 296 89
vertex 331 296 92
vertex 331 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 214 89
vertex 290 214 92
vertex 290 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 214 89
vertex 290 296 92
vertex 290 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 214 89
vertex 331 296 89
vertex 331 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 214 89
vertex 331 296 92
vertex 331 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 214 89
vertex 331 296 89
vertex 372 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 214 89
vertex 372 296 89
vertex 372 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 214 92
vertex 372 214 92
vertex 372 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 214 92
vertex 372 296 92
vertex 331 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 214 89
vertex 372 214 89
vertex 372 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 214 89
vertex 372 214 92
vertex 331 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 296 89
vertex 331 296 92
vertex 372 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 296 89
vertex 372 296 92
vertex 372 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 214 89
vertex 331 214 92
vertex 331 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 214 89
vertex 331 296 92
vertex 331 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 214 89
vertex 372 296 89
vertex 372 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 214 89
vertex 372 296 92
vertex 372 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 214 89
vertex 372 296 89
vertex 413 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 214 89
vertex 413 296 89
vertex 413 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 214 92
vertex 413 214 92
vertex 413 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 214 92
vertex 413 296 92
vertex 372 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 214 89
vertex 413 214 89
vertex 413 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 214 89
vertex 413 214 92
vertex 372 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 296 89
vertex 372 296 92
vertex 413 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 296 89
vertex 413 296 92
vertex 413 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 214 89
vertex 372 214 92
vertex 372 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 214 89
vertex 372 296 92
vertex 372 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 214 89
vertex 413 296 89
vertex 413 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 214 89
vertex 413 296 92
vertex 413 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 214 89
vertex 413 296 89
vertex 454 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 214 89
vertex 454 296 89
vertex 454 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 214 92
vertex 454 214 92
vertex 454 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 214 92
vertex 454 296 92
vertex 413 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 214 89
vertex 454 214 89
vertex 454 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 214 89
vertex 454 214 92
vertex 413 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 296 89
vertex 413 296 92
vertex 454 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 296 89
vertex 454 296 92
vertex 454 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 214 89
vertex 413 214 92
vertex 413 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 214 89
vertex 413 296 92
vertex 413 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 214 89
vertex 454 296 89
vertex 454 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 214 89
vertex 454 296 92
vertex 454 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 214 89
vertex 454 296 89
vertex 495 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 214 89
vertex 495 296 89
vertex 495 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 214 92
vertex 495 214 92
vertex 495 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 214 92
vertex 495 296 92
vertex 454 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 214 89
vertex 495 214 89
vertex 495 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 214 89
vertex 495 214 92
vertex 454 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 296 89
vertex 454 296 92
vertex 495 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 296 89
vertex 495 296 92
vertex 495 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 214 89
vertex 454 214 92
vertex 454 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 214 89
vertex 454 296 92
vertex 454 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 214 89
vertex 495 296 89
vertex 495 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 214 89
vertex 495 296 92
vertex 495 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 214 89
vertex 495 296 89
vertex 536 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 214 89
vertex 536 296 89
vertex 536 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 214 92
vertex 536 214 92
vertex 536 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 214 92
vertex 536 296 92
vertex 495 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 214 89
vertex 536 214 89
vertex 536 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 214 89
vertex 536 214 92
vertex 495 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 296 89
vertex 495 296 92
vertex 536 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 296 89
vertex 536 296 92
vertex 536 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 214 89
vertex 495 214 92
vertex 495 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 214 89
vertex 495 296 92
vertex 495 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 214 89
vertex 536 296 89
vertex 536 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 214 89
vertex 536 296 92
vertex 536 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 214 89
vertex 536 296 89
vertex 577 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 214 89
vertex 577 296 89
vertex 577 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 214 92
vertex 577 214 92
vertex 577 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 214 92
vertex 577 296 92
vertex 536 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 214 89
vertex 577 214 89
vertex 577 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 214 89
vertex 577 214 92
vertex 536 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 296 89
vertex 536 296 92
vertex 577 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 296 89
vertex 577 296 92
vertex 577 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 214 89
vertex 536 214 92
vertex 536 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 214 89
vertex 536 296 92
vertex 536 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 214 89
vertex 577 296 89
vertex 577 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 214 89
vertex 577 296 92
vertex 577 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 4 136
vertex 3 86 136
vertex 44 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 4 136
vertex 44 86 136
vertex 44 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 4 138
vertex 44 4 138
vertex 44 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 4 138
vertex 44 86 138
vertex 3 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 4 136
vertex 44 4 136
vertex 44 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 4 136
vertex 44 4 138
vertex 3 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 86 136
vertex 3 86 138
vertex 44 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 86 136
vertex 44 86 138
vertex 44 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 4 136
vertex 3 4 138
vertex 3 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 4 136
vertex 3 86 138
vertex 3 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 4 136
vertex 44 86 136
vertex 44 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 4 136
vertex 44 86 138
vertex 44 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 4 136
vertex 44 86 136
vertex 85 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 4 136
vertex 85 86 136
vertex 85 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 4 138
vertex 85 4 138
vertex 85 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 4 138
vertex 85 86 138
vertex 44 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 4 136
vertex 85 4 136
vertex 85 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 4 136
vertex 85 4 138
vertex 44 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 86 136
vertex 44 86 138
vertex 85 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 86 136
vertex 85 86 138
vertex 85 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 4 136
vertex 44 4 138
vertex 44 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 4 136
vertex 44 86 138
vertex 44 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 4 136
vertex 85 86 136
vertex 85 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 4 136
vertex 85 86 138
vertex 85 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 4 136
vertex 85 86 136
vertex 126 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 4 136
vertex 126 86 136
vertex 126 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 4 138
vertex 126 4 138
vertex 126 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 4 138
vertex 126 86 138
vertex 85 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 4 136
vertex 126 4 136
vertex 126 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 4 136
vertex 126 4 138
vertex 85 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 86 136
vertex 85 86 138
vertex 126 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 86 136
vertex 126 86 138
vertex 126 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 4 136
vertex 85 4 138
vertex 85 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 4 136
vertex 85 86 138
vertex 85 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 4 136
vertex 126 86 136
vertex 126 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 4 136
vertex 126 86 138
vertex 126 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 4 136
vertex 126 86 136
vertex 167 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 4 136
vertex 167 86 136
vertex 167 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 4 138
vertex 167 4 138
vertex 167 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 4 138
vertex 167 86 138
vertex 126 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 4 136
vertex 167 4 136
vertex 167 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 4 136
vertex 167 4 138
vertex 126 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 86 136
vertex 126 86 138
vertex 167 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 86 136
vertex 167 86 138
vertex 167 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 4 136
vertex 126 4 138
vertex 126 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 4 136
vertex 126 86 138
vertex 126 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 4 136
vertex 167 86 136
vertex 167 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 4 136
vertex 167 86 138
vertex 167 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 4 136
vertex 167 86 136
vertex 208 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 4 136
vertex 208 86 136
vertex 208 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 4 138
vertex 208 4 138
vertex 208 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 4 138
vertex 208 86 138
vertex 167 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 4 136
vertex 208 4 136
vertex 208 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 4 136
vertex 208 4 138
vertex 167 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 86 136
vertex 167 86 138
vertex 208 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 86 136
vertex 208 86 138
vertex 208 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 4 136
vertex 167 4 138
vertex 167 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 4 136
vertex 167 86 138
vertex 167 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 4 136
vertex 208 86 136
vertex 208 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 4 136
vertex 208 86 138
vertex 208 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 4 136
vertex 208 86 136
vertex 249 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 4 136
vertex 249 86 136
vertex 249 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 4 138
vertex 249 4 138
vertex 249 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 4 138
vertex 249 86 138
vertex 208 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 4 136
vertex 249 4 136
vertex 249 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 4 136
vertex 249 4 138
vertex 208 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 86 136
vertex 208 86 138
vertex 249 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 86 136
vertex 249 86 138
vertex 249 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 4 136
vertex 208 4 138
vertex 208 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 4 136
vertex 208 86 138
vertex 208 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 4 136
vertex 249 86 136
vertex 249 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 4 136
vertex 249 86 138
vertex 249 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 4 136
vertex 249 86 136
vertex 290 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 4 136
vertex 290 86 136
vertex 290 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 4 138
vertex 290 4 138
vertex 290 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 4 138
vertex 290 86 138
vertex 249 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 4 136
vertex 290 4 136
vertex 290 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 4 136
vertex 290 4 138
vertex 249 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 86 136
vertex 249 86 138
vertex 290 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 86 136
vertex 290 86 138
vertex 290 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 4 136
vertex 249 4 138
vertex 249 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 4 136
vertex 249 86 138
vertex 249 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 4 136
vertex 290 86 136
vertex 290 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 4 136
vertex 290 86 138
vertex 290 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 4 136
vertex 290 86 136
vertex 331 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 4 136
vertex 331 86 136
vertex 331 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 4 138
vertex 331 4 138
vertex 331 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 4 138
vertex 331 86 138
vertex 290 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 4 136
vertex 331 4 136
vertex 331 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 4 136
vertex 331 4 138
vertex 290 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 86 136
vertex 290 86 138
vertex 331 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 86 136
vertex 331 86 138
vertex 331 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 4 136
vertex 290 4 138
vertex 290 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 4 136
vertex 290 86 138
vertex 290 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 4 136
vertex 331 86 136
vertex 331 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 4 136
vertex 331 86 138
vertex 331 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 4 136
vertex 331 86 136
vertex 372 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 4 136
vertex 372 86 136
vertex 372 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 4 138
vertex 372 4 138
vertex 372 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 4 138
vertex 372 86 138
vertex 331 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 4 136
vertex 372 4 136
vertex 372 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 4 136
vertex 372 4 138
vertex 331 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 86 136
vertex 331 86 138
vertex 372 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 86 136
vertex 372 86 138
vertex 372 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 4 136
vertex 331 4 138
vertex 331 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 4 136
vertex 331 86 138
vertex 331 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 4 136
vertex 372 86 136
vertex 372 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 4 136
vertex 372 86 138
vertex 372 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 4 136
vertex 372 86 136
vertex 413 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 4 136
vertex 413 86 136
vertex 413 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 4 138
vertex 413 4 138
vertex 413 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 4 138
vertex 413 86 138
vertex 372 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 4 136
vertex 413 4 136
vertex 413 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 4 136
vertex 413 4 138
vertex 372 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 86 136
vertex 372 86 138
vertex 413 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 86 136
vertex 413 86 138
vertex 413 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 4 136
vertex 372 4 138
vertex 372 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 4 136
vertex 372 86 138
vertex 372 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 4 136
vertex 413 86 136
vertex 413 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 4 136
vertex 413 86 138
vertex 413 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 4 136
vertex 413 86 136
vertex 454 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 4 136
vertex 454 86 136
vertex 454 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 4 138
vertex 454 4 138
vertex 454 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 4 138
vertex 454 86 138
vertex 413 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 4 136
vertex 454 4 136
vertex 454 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 4 136
vertex 454 4 138
vertex 413 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 86 136
vertex 413 86 138
vertex 454 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 86 136
vertex 454 86 138
vertex 454 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 4 136
vertex 413 4 138
vertex 413 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 4 136
vertex 413 86 138
vertex 413 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 4 136
vertex 454 86 136
vertex 454 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 4 136
vertex 454 86 138
vertex 454 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 4 136
vertex 454 86 136
vertex 495 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 4 136
vertex 495 86 136
vertex 495 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 4 138
vertex 495 4 138
vertex 495 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 4 138
vertex 495 86 138
vertex 454 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 4 136
vertex 495 4 136
vertex 495 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 4 136
vertex 495 4 138
vertex 454 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 86 136
vertex 454 86 138
vertex 495 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 86 136
vertex 495 86 138
vertex 495 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 4 136
vertex 454 4 138
vertex 454 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 4 136
vertex 454 86 138
vertex 454 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 4 136
vertex 495 86 136
vertex 495 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 4 136
vertex 495 86 138
vertex 495 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 4 136
vertex 495 86 136
vertex 536 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 4 136
vertex 536 86 136
vertex 536 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 4 138
vertex 536 4 138
vertex 536 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 4 138
vertex 536 86 138
vertex 495 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 4 136
vertex 536 4 136
vertex 536 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 4 136
vertex 536 4 138
vertex 495 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 86 136
vertex 495 86 138
vertex 536 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 86 136
vertex 536 86 138
vertex 536 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 4 136
vertex 495 4 138
vertex 495 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 4 136
vertex 495 86 138
vertex 495 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 4 136
vertex 536 86 136
vertex 536 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 4 136
vertex 536 86 138
vertex 536 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 4 136
vertex 536 86 136
vertex 577 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 4 136
vertex 577 86 136
vertex 577 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 4 138
vertex 577 4 138
vertex 577 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 4 138
vertex 577 86 138
vertex 536 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 4 136
vertex 577 4 136
vertex 577 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 4 136
vertex 577 4 138
vertex 536 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 86 136
vertex 536 86 138
vertex 577 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 86 136
vertex 577 86 138
vertex 577 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 4 136
vertex 536 4 138
vertex 536 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 4 136
vertex 536 86 138
vertex 536 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 4 136
vertex 577 86 136
vertex 577 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 4 136
vertex 577 86 138
vertex 577 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 136
vertex 3 296 136
vertex 44 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 136
vertex 44 296 136
vertex 44 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 138
vertex 44 214 138
vertex 44 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 138
vertex 44 296 138
vertex 3 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 136
vertex 44 214 136
vertex 44 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 136
vertex 44 214 138
vertex 3 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 136
vertex 3 296 138
vertex 44 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 136
vertex 44 296 138
vertex 44 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 136
vertex 3 214 138
vertex 3 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 136
vertex 3 296 138
vertex 3 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 136
vertex 44 296 136
vertex 44 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 136
vertex 44 296 138
vertex 44 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 214 136
vertex 44 296 136
vertex 85 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 214 136
vertex 85 296 136
vertex 85 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 214 138
vertex 85 214 138
vertex 85 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 214 138
vertex 85 296 138
vertex 44 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 214 136
vertex 85 214 136
vertex 85 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 214 136
vertex 85 214 138
vertex 44 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 296 136
vertex 44 296 138
vertex 85 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 296 136
vertex 85 296 138
vertex 85 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 214 136
vertex 44 214 138
vertex 44 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 214 136
vertex 44 296 138
vertex 44 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 214 136
vertex 85 296 136
vertex 85 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 214 136
vertex 85 296 138
vertex 85 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 214 136
vertex 85 296 136
vertex 126 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 214 136
vertex 126 296 136
vertex 126 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 214 138
vertex 126 214 138
vertex 126 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 214 138
vertex 126 296 138
vertex 85 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 214 136
vertex 126 214 136
vertex 126 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 214 136
vertex 126 214 138
vertex 85 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 296 136
vertex 85 296 138
vertex 126 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 296 136
vertex 126 296 138
vertex 126 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 214 136
vertex 85 214 138
vertex 85 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 214 136
vertex 85 296 138
vertex 85 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 214 136
vertex 126 296 136
vertex 126 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 214 136
vertex 126 296 138
vertex 126 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 214 136
vertex 126 296 136
vertex 167 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 214 136
vertex 167 296 136
vertex 167 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 214 138
vertex 167 214 138
vertex 167 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 214 138
vertex 167 296 138
vertex 126 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 214 136
vertex 167 214 136
vertex 167 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 214 136
vertex 167 214 138
vertex 126 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 296 136
vertex 126 296 138
vertex 167 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 296 136
vertex 167 296 138
vertex 167 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 214 136
vertex 126 214 138
vertex 126 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 214 136
vertex 126 296 138
vertex 126 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 214 136
vertex 167 296 136
vertex 167 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 214 136
vertex 167 296 138
vertex 167 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 214 136
vertex 167 296 136
vertex 208 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 214 136
vertex 208 296 136
vertex 208 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 214 138
vertex 208 214 138
vertex 208 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 214 138
vertex 208 296 138
vertex 167 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 214 136
vertex 208 214 136
vertex 208 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 214 136
vertex 208 214 138
vertex 167 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 296 136
vertex 167 296 138
vertex 208 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 296 136
vertex 208 296 138
vertex 208 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 214 136
vertex 167 214 138
vertex 167 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 214 136
vertex 167 296 138
vertex 167 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 214 136
vertex 208 296 136
vertex 208 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 214 136
vertex 208 296 138
vertex 208 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 214 136
vertex 208 296 136
vertex 249 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 214 136
vertex 249 296 136
vertex 249 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 214 138
vertex 249 214 138
vertex 249 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 214 138
vertex 249 296 138
vertex 208 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 214 136
vertex 249 214 136
vertex 249 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 214 136
vertex 249 214 138
vertex 208 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 296 136
vertex 208 296 138
vertex 249 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 296 136
vertex 249 296 138
vertex 249 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 214 136
vertex 208 214 138
vertex 208 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 214 136
vertex 208 296 138
vertex 208 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 214 136
vertex 249 296 136
vertex 249 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 214 136
vertex 249 296 138
vertex 249 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 214 136
vertex 249 296 136
vertex 290 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 214 136
vertex 290 296 136
vertex 290 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 214 138
vertex 290 214 138
vertex 290 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 214 138
vertex 290 296 138
vertex 249 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 214 136
vertex 290 214 136
vertex 290 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 214 136
vertex 290 214 138
vertex 249 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 296 136
vertex 249 296 138
vertex 290 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 296 136
vertex 290 296 138
vertex 290 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 214 136
vertex 249 214 138
vertex 249 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 214 136
vertex 249 296 138
vertex 249 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 214 136
vertex 290 296 136
vertex 290 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 214 136
vertex 290 296 138
vertex 290 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 214 136
vertex 290 296 136
vertex 331 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 214 136
vertex 331 296 136
vertex 331 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 214 138
vertex 331 214 138
vertex 331 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 214 138
vertex 331 296 138
vertex 290 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 214 136
vertex 331 214 136
vertex 331 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 214 136
vertex 331 214 138
vertex 290 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 296 136
vertex 290 296 138
vertex 331 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 296 136
vertex 331 296 138
vertex 331 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 214 136
vertex 290 214 138
vertex 290 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 214 136
vertex 290 296 138
vertex 290 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 214 136
vertex 331 296 136
vertex 331 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 214 136
vertex 331 296 138
vertex 331 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 214 136
vertex 331 296 136
vertex 372 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 214 136
vertex 372 296 136
vertex 372 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 214 138
vertex 372 214 138
vertex 372 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 214 138
vertex 372 296 138
vertex 331 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 214 136
vertex 372 214 136
vertex 372 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 214 136
vertex 372 214 138
vertex 331 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 296 136
vertex 331 296 138
vertex 372 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 296 136
vertex 372 296 138
vertex 372 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 214 136
vertex 331 214 138
vertex 331 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 214 136
vertex 331 296 138
vertex 331 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 214 136
vertex 372 296 136
vertex 372 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 214 136
vertex 372 296 138
vertex 372 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 214 136
vertex 372 296 136
vertex 413 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 214 136
vertex 413 296 136
vertex 413 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 214 138
vertex 413 214 138
vertex 413 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 214 138
vertex 413 296 138
vertex 372 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 214 136
vertex 413 214 136
vertex 413 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 214 136
vertex 413 214 138
vertex 372 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 296 136
vertex 372 296 138
vertex 413 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 296 136
vertex 413 296 138
vertex 413 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 214 136
vertex 372 214 138
vertex 372 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 214 136
vertex 372 296 138
vertex 372 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 214 136
vertex 413 296 136
vertex 413 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 214 136
vertex 413 296 138
vertex 413 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 214 136
vertex 413 296 136
vertex 454 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 214 136
vertex 454 296 136
vertex 454 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 214 138
vertex 454 214 138
vertex 454 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 214 138
vertex 454 296 138
vertex 413 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 214 136
vertex 454 214 136
vertex 454 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 214 136
vertex 454 214 138
vertex 413 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 296 136
vertex 413 296 138
vertex 454 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 296 136
vertex 454 296 138
vertex 454 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 214 136
vertex 413 214 138
vertex 413 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 214 136
vertex 413 296 138
vertex 413 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 214 136
vertex 454 296 136
vertex 454 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 214 136
vertex 454 296 138
vertex 454 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 214 136
vertex 454 296 136
vertex 495 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 214 136
vertex 495 296 136
vertex 495 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 214 138
vertex 495 214 138
vertex 495 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 214 138
vertex 495 296 138
vertex 454 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 214 136
vertex 495 214 136
vertex 495 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 214 136
vertex 495 214 138
vertex 454 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 296 136
vertex 454 296 138
vertex 495 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 296 136
vertex 495 296 138
vertex 495 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 214 136
vertex 454 214 138
vertex 454 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 214 136
vertex 454 296 138
vertex 454 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 214 136
vertex 495 296 136
vertex 495 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 214 136
vertex 495 296 138
vertex 495 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 214 136
vertex 495 296 136
vertex 536 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 214 136
vertex 536 296 136
vertex 536 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 214 138
vertex 536 214 138
vertex 536 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 214 138
vertex 536 296 138
vertex 495 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 214 136
vertex 536 214 136
vertex 536 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 214 136
vertex 536 214 138
vertex 495 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 296 136
vertex 495 296 138
vertex 536 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 296 136
vertex 536 296 138
vertex 536 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 214 136
vertex 495 214 138
vertex 495 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 214 136
vertex 495 296 138
vertex 495 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 214 136
vertex 536 296 136
vertex 536 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 214 136
vertex 536 296 138
vertex 536 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 214 136
vertex 536 296 136
vertex 577 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 214 136
vertex 577 296 136
vertex 577 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 214 138
vertex 577 214 138
vertex 577 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 214 138
vertex 577 296 138
vertex 536 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 214 136
vertex 577 214 136
vertex 577 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 214 136
vertex 577 214 138
vertex 536 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 296 136
vertex 536 296 138
vertex 577 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 296 136
vertex 577 296 138
vertex 577 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 214 136
vertex 536 214 138
vertex 536 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 214 136
vertex 536 296 138
vertex 536 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 214 136
vertex 577 296 136
vertex 577 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 214 136
vertex 577 296 138
vertex 577 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 228 4 183
vertex 228 86 183
vertex 269 86 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 228 4 183
vertex 269 86 183
vertex 269 4 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 228 4 185
vertex 269 4 185
vertex 269 86 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 228 4 185
vertex 269 86 185
vertex 228 86 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 228 4 183
vertex 269 4 183
vertex 269 4 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 228 4 183
vertex 269 4 185
vertex 228 4 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 228 86 183
vertex 228 86 185
vertex 269 86 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 228 86 183
vertex 269 86 185
vertex 269 86 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 228 4 183
vertex 228 4 185
vertex 228 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 228 4 183
vertex 228 86 185
vertex 228 86 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 269 4 183
vertex 269 86 183
vertex 269 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 269 4 183
vertex 269 86 185
vertex 269 4 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 269 4 183
vertex 269 86 183
vertex 310 86 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 269 4 183
vertex 310 86 183
vertex 310 4 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 269 4 185
vertex 310 4 185
vertex 310 86 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 269 4 185
vertex 310 86 185
vertex 269 86 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 269 4 183
vertex 310 4 183
vertex 310 4 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 269 4 183
vertex 310 4 185
vertex 269 4 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 269 86 183
vertex 269 86 185
vertex 310 86 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 269 86 183
vertex 310 86 185
vertex 310 86 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 269 4 183
vertex 269 4 185
vertex 269 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 269 4 183
vertex 269 86 185
vertex 269 86 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 310 4 183
vertex 310 86 183
vertex 310 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 310 4 183
vertex 310 86 185
vertex 310 4 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 310 4 183
vertex 310 86 183
vertex 351 86 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 310 4 183
vertex 351 86 183
vertex 351 4 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 310 4 185
vertex 351 4 185
vertex 351 86 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 310 4 185
vertex 351 86 185
vertex 310 86 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 310 4 183
vertex 351 4 183
vertex 351 4 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 310 4 183
vertex 351 4 185
vertex 310 4 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 310 86 183
vertex 310 86 185
vertex 351 86 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 310 86 183
vertex 351 86 185
vertex 351 86 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 310 4 183
vertex 310 4 185
vertex 310 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 310 4 183
vertex 310 86 185
vertex 310 86 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 351 4 183
vertex 351 86 183
vertex 351 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 351 4 183
vertex 351 86 185
vertex 351 4 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 351 4 183
vertex 351 86 183
vertex 392 86 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 351 4 183
vertex 392 86 183
vertex 392 4 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 351 4 185
vertex 392 4 185
vertex 392 86 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 351 4 185
vertex 392 86 185
vertex 351 86 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 351 4 183
vertex 392 4 183
vertex 392 4 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 351 4 183
vertex 392 4 185
vertex 351 4 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 351 86 183
vertex 351 86 185
vertex 392 86 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 351 86 183
vertex 392 86 185
vertex 392 86 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 351 4 183
vertex 351 4 185
vertex 351 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 351 4 183
vertex 351 86 185
vertex 351 86 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 392 4 183
vertex 392 86 183
vertex 392 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 392 4 183
vertex 392 86 185
vertex 392 4 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 392 4 183
vertex 392 86 183
vertex 433 86 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 392 4 183
vertex 433 86 183
vertex 433 4 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 392 4 185
vertex 433 4 185
vertex 433 86 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 392 4 185
vertex 433 86 185
vertex 392 86 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 392 4 183
vertex 433 4 183
vertex 433 4 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 392 4 183
vertex 433 4 185
vertex 392 4 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 392 86 183
vertex 392 86 185
vertex 433 86 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 392 86 183
vertex 433 86 185
vertex 433 86 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 392 4 183
vertex 392 4 185
vertex 392 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 392 4 183
vertex 392 86 185
vertex 392 86 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 433 4 183
vertex 433 86 183
vertex 433 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 433 4 183
vertex 433 86 185
vertex 433 4 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 433 4 183
vertex 433 86 183
vertex 474 86 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 433 4 183
vertex 474 86 183
vertex 474 4 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 433 4 185
vertex 474 4 185
vertex 474 86 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 433 4 185
vertex 474 86 185
vertex 433 86 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 433 4 183
vertex 474 4 183
vertex 474 4 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 433 4 183
vertex 474 4 185
vertex 433 4 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 433 86 183
vertex 433 86 185
vertex 474 86 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 433 86 183
vertex 474 86 185
vertex 474 86 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 433 4 183
vertex 433 4 185
vertex 433 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 433 4 183
vertex 433 86 185
vertex 433 86 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 474 4 183
vertex 474 86 183
vertex 474 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 474 4 183
vertex 474 86 185
vertex 474 4 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 474 4 183
vertex 474 86 183
vertex 515 86 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 474 4 183
vertex 515 86 183
vertex 515 4 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 474 4 185
vertex 515 4 185
vertex 515 86 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 474 4 185
vertex 515 86 185
vertex 474 86 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 474 4 183
vertex 515 4 183
vertex 515 4 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 474 4 183
vertex 515 4 185
vertex 474 4 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 474 86 183
vertex 474 86 185
vertex 515 86 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 474 86 183
vertex 515 86 185
vertex 515 86 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 474 4 183
vertex 474 4 185
vertex 474 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 474 4 183
vertex 474 86 185
vertex 474 86 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 515 4 183
vertex 515 86 183
vertex 515 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 515 4 183
vertex 515 86 185
vertex 515 4 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 515 4 183
vertex 515 86 183
vertex 556 86 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 515 4 183
vertex 556 86 183
vertex 556 4 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 515 4 185
vertex 556 4 185
vertex 556 86 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 515 4 185
vertex 556 86 185
vertex 515 86 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 515 4 183
vertex 556 4 183
vertex 556 4 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 515 4 183
vertex 556 4 185
vertex 515 4 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 515 86 183
vertex 515 86 185
vertex 556 86 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 515 86 183
vertex 556 86 185
vertex 556 86 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 515 4 183
vertex 515 4 185
vertex 515 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 515 4 183
vertex 515 86 185
vertex 515 86 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 556 4 183
vertex 556 86 183
vertex 556 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 556 4 183
vertex 556 86 185
vertex 556 4 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 183
vertex 3 296 183
vertex 44 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 183
vertex 44 296 183
vertex 44 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 185
vertex 44 214 185
vertex 44 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 185
vertex 44 296 185
vertex 3 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 183
vertex 44 214 183
vertex 44 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 183
vertex 44 214 185
vertex 3 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 183
vertex 3 296 185
vertex 44 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 183
vertex 44 296 185
vertex 44 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 183
vertex 3 214 185
vertex 3 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 183
vertex 3 296 185
vertex 3 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 183
vertex 44 296 183
vertex 44 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 183
vertex 44 296 185
vertex 44 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 214 183
vertex 44 296 183
vertex 85 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 214 183
vertex 85 296 183
vertex 85 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 214 185
vertex 85 214 185
vertex 85 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 214 185
vertex 85 296 185
vertex 44 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 214 183
vertex 85 214 183
vertex 85 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 214 183
vertex 85 214 185
vertex 44 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 296 183
vertex 44 296 185
vertex 85 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 296 183
vertex 85 296 185
vertex 85 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 214 183
vertex 44 214 185
vertex 44 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 214 183
vertex 44 296 185
vertex 44 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 214 183
vertex 85 296 183
vertex 85 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 214 183
vertex 85 296 185
vertex 85 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 214 183
vertex 85 296 183
vertex 126 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 214 183
vertex 126 296 183
vertex 126 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 214 185
vertex 126 214 185
vertex 126 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 214 185
vertex 126 296 185
vertex 85 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 214 183
vertex 126 214 183
vertex 126 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 214 183
vertex 126 214 185
vertex 85 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 296 183
vertex 85 296 185
vertex 126 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 296 183
vertex 126 296 185
vertex 126 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 214 183
vertex 85 214 185
vertex 85 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 214 183
vertex 85 296 185
vertex 85 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 214 183
vertex 126 296 183
vertex 126 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 214 183
vertex 126 296 185
vertex 126 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 214 183
vertex 126 296 183
vertex 167 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 214 183
vertex 167 296 183
vertex 167 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 214 185
vertex 167 214 185
vertex 167 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 214 185
vertex 167 296 185
vertex 126 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 214 183
vertex 167 214 183
vertex 167 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 214 183
vertex 167 214 185
vertex 126 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 296 183
vertex 126 296 185
vertex 167 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 296 183
vertex 167 296 185
vertex 167 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 214 183
vertex 126 214 185
vertex 126 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 214 183
vertex 126 296 185
vertex 126 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 214 183
vertex 167 296 183
vertex 167 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 214 183
vertex 167 296 185
vertex 167 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 214 183
vertex 167 296 183
vertex 208 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 214 183
vertex 208 296 183
vertex 208 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 214 185
vertex 208 214 185
vertex 208 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 214 185
vertex 208 296 185
vertex 167 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 214 183
vertex 208 214 183
vertex 208 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 214 183
vertex 208 214 185
vertex 167 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 296 183
vertex 167 296 185
vertex 208 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 296 183
vertex 208 296 185
vertex 208 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 214 183
vertex 167 214 185
vertex 167 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 214 183
vertex 167 296 185
vertex 167 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 214 183
vertex 208 296 183
vertex 208 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 214 183
vertex 208 296 185
vertex 208 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 214 183
vertex 208 296 183
vertex 249 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 214 183
vertex 249 296 183
vertex 249 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 214 185
vertex 249 214 185
vertex 249 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 214 185
vertex 249 296 185
vertex 208 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 214 183
vertex 249 214 183
vertex 249 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 214 183
vertex 249 214 185
vertex 208 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 296 183
vertex 208 296 185
vertex 249 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 296 183
vertex 249 296 185
vertex 249 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 214 183
vertex 208 214 185
vertex 208 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 214 183
vertex 208 296 185
vertex 208 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 214 183
vertex 249 296 183
vertex 249 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 214 183
vertex 249 296 185
vertex 249 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 214 183
vertex 249 296 183
vertex 290 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 214 183
vertex 290 296 183
vertex 290 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 214 185
vertex 290 214 185
vertex 290 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 214 185
vertex 290 296 185
vertex 249 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 214 183
vertex 290 214 183
vertex 290 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 214 183
vertex 290 214 185
vertex 249 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 296 183
vertex 249 296 185
vertex 290 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 296 183
vertex 290 296 185
vertex 290 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 214 183
vertex 249 214 185
vertex 249 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 214 183
vertex 249 296 185
vertex 249 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 214 183
vertex 290 296 183
vertex 290 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 214 183
vertex 290 296 185
vertex 290 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 214 183
vertex 290 296 183
vertex 331 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 214 183
vertex 331 296 183
vertex 331 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 214 185
vertex 331 214 185
vertex 331 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 214 185
vertex 331 296 185
vertex 290 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 214 183
vertex 331 214 183
vertex 331 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 214 183
vertex 331 214 185
vertex 290 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 296 183
vertex 290 296 185
vertex 331 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 296 183
vertex 331 296 185
vertex 331 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 214 183
vertex 290 214 185
vertex 290 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 214 183
vertex 290 296 185
vertex 290 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 214 183
vertex 331 296 183
vertex 331 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 214 183
vertex 331 296 185
vertex 331 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 214 183
vertex 331 296 183
vertex 372 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 214 183
vertex 372 296 183
vertex 372 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 214 185
vertex 372 214 185
vertex 372 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 214 185
vertex 372 296 185
vertex 331 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 214 183
vertex 372 214 183
vertex 372 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 214 183
vertex 372 214 185
vertex 331 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 296 183
vertex 331 296 185
vertex 372 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 296 183
vertex 372 296 185
vertex 372 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 214 183
vertex 331 214 185
vertex 331 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 214 183
vertex 331 296 185
vertex 331 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 214 183
vertex 372 296 183
vertex 372 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 214 183
vertex 372 296 185
vertex 372 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 214 183
vertex 372 296 183
vertex 413 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 214 183
vertex 413 296 183
vertex 413 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 214 185
vertex 413 214 185
vertex 413 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 214 185
vertex 413 296 185
vertex 372 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 214 183
vertex 413 214 183
vertex 413 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 214 183
vertex 413 214 185
vertex 372 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 296 183
vertex 372 296 185
vertex 413 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 296 183
vertex 413 296 185
vertex 413 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 214 183
vertex 372 214 185
vertex 372 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 214 183
vertex 372 296 185
vertex 372 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 214 183
vertex 413 296 183
vertex 413 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 214 183
vertex 413 296 185
vertex 413 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 214 183
vertex 413 296 183
vertex 454 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 214 183
vertex 454 296 183
vertex 454 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 214 185
vertex 454 214 185
vertex 454 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 214 185
vertex 454 296 185
vertex 413 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 214 183
vertex 454 214 183
vertex 454 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 214 183
vertex 454 214 185
vertex 413 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 296 183
vertex 413 296 185
vertex 454 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 296 183
vertex 454 296 185
vertex 454 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 214 183
vertex 413 214 185
vertex 413 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 214 183
vertex 413 296 185
vertex 413 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 214 183
vertex 454 296 183
vertex 454 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 214 183
vertex 454 296 185
vertex 454 214 185
endloop
endfacet
endsolid assembler
```

<!-- /stl -->

</details>
<details open>
<summary><b>Day 23</b>: the finished line</summary>

<!-- stl 99 190 -->

```stl
solid assembler
facet normal 0 0 -1
outer loop
vertex 221 5 197
vertex 6 5 197
vertex 6 165 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 221 5 197
vertex 6 165 197
vertex 221 165 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 221 5 198
vertex 221 165 198
vertex 6 165 198
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 221 5 198
vertex 6 165 198
vertex 6 5 198
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 221 5 197
vertex 221 165 197
vertex 221 165 198
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 221 5 197
vertex 221 165 198
vertex 221 5 198
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 6 5 197
vertex 6 5 198
vertex 6 165 198
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 6 5 197
vertex 6 165 198
vertex 6 165 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 221 5 197
vertex 221 5 198
vertex 6 5 198
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 221 5 197
vertex 6 5 198
vertex 6 5 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 221 165 197
vertex 6 165 197
vertex 6 165 198
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 221 165 197
vertex 6 165 198
vertex 221 165 198
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 590 89 5
vertex 480 89 5
vertex 480 211 5
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 590 89 5
vertex 480 211 5
vertex 590 211 5
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 590 89 6
vertex 590 211 6
vertex 480 211 6
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 590 89 6
vertex 480 211 6
vertex 480 89 6
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 590 89 5
vertex 590 211 5
vertex 590 211 6
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 590 89 5
vertex 590 211 6
vertex 590 89 6
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 480 89 5
vertex 480 89 6
vertex 480 211 6
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 480 89 5
vertex 480 211 6
vertex 480 211 5
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 590 89 5
vertex 590 89 6
vertex 480 89 6
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 590 89 5
vertex 480 89 6
vertex 480 89 5
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 590 211 5
vertex 480 211 5
vertex 480 211 6
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 590 211 5
vertex 480 211 6
vertex 590 211 6
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 6 26 139
vertex 6 85 139
vertex 90 85 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 6 26 139
vertex 90 85 139
vertex 90 26 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 6 26 174
vertex 90 26 174
vertex 90 85 174
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 6 26 174
vertex 90 85 174
vertex 6 85 174
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 6 26 139
vertex 90 26 139
vertex 90 26 174
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 6 26 139
vertex 90 26 174
vertex 6 26 174
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 6 85 139
vertex 6 85 174
vertex 90 85 174
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 6 85 139
vertex 90 85 174
vertex 90 85 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 6 26 139
vertex 6 26 174
vertex 6 85 174
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 6 26 139
vertex 6 85 174
vertex 6 85 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 90 26 139
vertex 90 85 139
vertex 90 85 174
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 90 26 139
vertex 90 85 174
vertex 90 26 174
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 132 215 139
vertex 72 215 139
vertex 72 284 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 132 215 139
vertex 72 284 139
vertex 132 284 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 132 215 177
vertex 132 284 177
vertex 72 284 177
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 132 215 177
vertex 72 284 177
vertex 72 215 177
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 132 215 139
vertex 132 284 139
vertex 132 284 177
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 132 215 139
vertex 132 284 177
vertex 132 215 177
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 72 215 139
vertex 72 215 177
vertex 72 284 177
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 72 215 139
vertex 72 284 177
vertex 72 284 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 132 215 139
vertex 132 215 177
vertex 72 215 177
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 132 215 139
vertex 72 215 177
vertex 72 215 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 132 284 139
vertex 72 284 139
vertex 72 284 177
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 132 284 139
vertex 72 284 177
vertex 132 284 177
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 226 87 89
vertex 226 150 89
vertex 355 150 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 226 87 89
vertex 355 150 89
vertex 355 87 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 226 87 92
vertex 355 87 92
vertex 355 150 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 226 87 92
vertex 355 150 92
vertex 226 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 226 87 89
vertex 355 87 89
vertex 355 87 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 226 87 89
vertex 355 87 92
vertex 226 87 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 226 150 89
vertex 226 150 92
vertex 355 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 226 150 89
vertex 355 150 92
vertex 355 150 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 226 87 89
vertex 226 87 92
vertex 226 150 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 226 87 89
vertex 226 150 92
vertex 226 150 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 355 87 89
vertex 355 150 89
vertex 355 150 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 355 87 89
vertex 355 150 92
vertex 355 87 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 226 150 89
vertex 226 213 89
vertex 355 213 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 226 150 89
vertex 355 213 89
vertex 355 150 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 226 150 92
vertex 355 150 92
vertex 355 213 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 226 150 92
vertex 355 213 92
vertex 226 213 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 226 150 89
vertex 355 150 89
vertex 355 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 226 150 89
vertex 355 150 92
vertex 226 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 226 213 89
vertex 226 213 92
vertex 355 213 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 226 213 89
vertex 355 213 92
vertex 355 213 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 226 150 89
vertex 226 150 92
vertex 226 213 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 226 150 89
vertex 226 213 92
vertex 226 213 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 355 150 89
vertex 355 213 89
vertex 355 213 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 355 150 89
vertex 355 213 92
vertex 355 150 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 155 215 93
vertex 97 215 93
vertex 97 276 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 155 215 93
vertex 97 276 93
vertex 155 276 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 155 215 132
vertex 155 276 132
vertex 97 276 132
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 155 215 132
vertex 97 276 132
vertex 97 215 132
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 155 215 93
vertex 155 276 93
vertex 155 276 132
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 155 215 93
vertex 155 276 132
vertex 155 215 132
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 97 215 93
vertex 97 215 132
vertex 97 276 132
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 97 215 93
vertex 97 276 132
vertex 97 276 93
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 155 215 93
vertex 155 215 132
vertex 97 215 132
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 155 215 93
vertex 97 215 132
vertex 97 215 93
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 155 276 93
vertex 97 276 93
vertex 97 276 132
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 155 276 93
vertex 97 276 132
vertex 155 276 132
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 56 235 186
vertex 56 295 186
vertex 120 295 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 56 235 186
vertex 120 295 186
vertex 120 235 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 56 235 220
vertex 120 235 220
vertex 120 295 220
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 56 235 220
vertex 120 295 220
vertex 56 295 220
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 56 235 186
vertex 120 235 186
vertex 120 235 220
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 56 235 186
vertex 120 235 220
vertex 56 235 220
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 56 295 186
vertex 56 295 220
vertex 120 295 220
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 56 295 186
vertex 120 295 220
vertex 120 295 186
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 56 235 186
vertex 56 235 220
vertex 56 295 220
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 56 235 186
vertex 56 295 220
vertex 56 295 186
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 120 235 186
vertex 120 295 186
vertex 120 295 220
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 120 235 186
vertex 120 295 220
vertex 120 235 220
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 4 195
vertex 4 167 195
vertex 48 167 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 4 195
vertex 48 167 195
vertex 48 4 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 4 197
vertex 48 4 197
vertex 48 167 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 4 197
vertex 48 167 197
vertex 4 167 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 4 195
vertex 48 4 195
vertex 48 4 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 4 195
vertex 48 4 197
vertex 4 4 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 167 195
vertex 4 167 197
vertex 48 167 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 167 195
vertex 48 167 197
vertex 48 167 195
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 4 195
vertex 4 4 197
vertex 4 167 197
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 4 195
vertex 4 167 197
vertex 4 167 195
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 48 4 195
vertex 48 167 195
vertex 48 167 197
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 48 4 195
vertex 48 167 197
vertex 48 4 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 48 4 195
vertex 48 167 195
vertex 92 167 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 48 4 195
vertex 92 167 195
vertex 92 4 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 48 4 197
vertex 92 4 197
vertex 92 167 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 48 4 197
vertex 92 167 197
vertex 48 167 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 48 4 195
vertex 92 4 195
vertex 92 4 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 48 4 195
vertex 92 4 197
vertex 48 4 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 48 167 195
vertex 48 167 197
vertex 92 167 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 48 167 195
vertex 92 167 197
vertex 92 167 195
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 48 4 195
vertex 48 4 197
vertex 48 167 197
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 48 4 195
vertex 48 167 197
vertex 48 167 195
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 92 4 195
vertex 92 167 195
vertex 92 167 197
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 92 4 195
vertex 92 167 197
vertex 92 4 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 92 4 195
vertex 92 167 195
vertex 136 167 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 92 4 195
vertex 136 167 195
vertex 136 4 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 92 4 197
vertex 136 4 197
vertex 136 167 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 92 4 197
vertex 136 167 197
vertex 92 167 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 92 4 195
vertex 136 4 195
vertex 136 4 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 92 4 195
vertex 136 4 197
vertex 92 4 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 92 167 195
vertex 92 167 197
vertex 136 167 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 92 167 195
vertex 136 167 197
vertex 136 167 195
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 92 4 195
vertex 92 4 197
vertex 92 167 197
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 92 4 195
vertex 92 167 197
vertex 92 167 195
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 136 4 195
vertex 136 167 195
vertex 136 167 197
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 136 4 195
vertex 136 167 197
vertex 136 4 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 136 4 195
vertex 136 167 195
vertex 180 167 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 136 4 195
vertex 180 167 195
vertex 180 4 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 136 4 197
vertex 180 4 197
vertex 180 167 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 136 4 197
vertex 180 167 197
vertex 136 167 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 136 4 195
vertex 180 4 195
vertex 180 4 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 136 4 195
vertex 180 4 197
vertex 136 4 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 136 167 195
vertex 136 167 197
vertex 180 167 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 136 167 195
vertex 180 167 197
vertex 180 167 195
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 136 4 195
vertex 136 4 197
vertex 136 167 197
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 136 4 195
vertex 136 167 197
vertex 136 167 195
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 180 4 195
vertex 180 167 195
vertex 180 167 197
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 180 4 195
vertex 180 167 197
vertex 180 4 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 180 4 195
vertex 180 167 195
vertex 224 167 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 180 4 195
vertex 224 167 195
vertex 224 4 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 180 4 197
vertex 224 4 197
vertex 224 167 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 180 4 197
vertex 224 167 197
vertex 180 167 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 180 4 195
vertex 224 4 195
vertex 224 4 197
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 180 4 195
vertex 224 4 197
vertex 180 4 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 180 167 195
vertex 180 167 197
vertex 224 167 197
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 180 167 195
vertex 224 167 197
vertex 224 167 195
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 180 4 195
vertex 180 4 197
vertex 180 167 197
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 180 4 195
vertex 180 167 197
vertex 180 167 195
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 224 4 195
vertex 224 167 195
vertex 224 167 197
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 224 4 195
vertex 224 167 197
vertex 224 4 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 5 4 92
vertex 5 86 92
vertex 94 86 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 5 4 92
vertex 94 86 92
vertex 94 4 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 5 4 93
vertex 94 4 93
vertex 94 86 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 5 4 93
vertex 94 86 93
vertex 5 86 93
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 5 4 92
vertex 94 4 92
vertex 94 4 93
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 5 4 92
vertex 94 4 93
vertex 5 4 93
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 5 86 92
vertex 5 86 93
vertex 94 86 93
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 5 86 92
vertex 94 86 93
vertex 94 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 5 4 92
vertex 5 4 93
vertex 5 86 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 5 4 92
vertex 5 86 93
vertex 5 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 94 4 92
vertex 94 86 92
vertex 94 86 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 94 4 92
vertex 94 86 93
vertex 94 4 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 508 294 232
vertex 508 213 232
vertex 419 213 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 508 294 232
vertex 419 213 232
vertex 419 294 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 508 294 233
vertex 419 294 233
vertex 419 213 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 508 294 233
vertex 419 213 233
vertex 508 213 233
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 508 294 232
vertex 419 294 232
vertex 419 294 233
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 508 294 232
vertex 419 294 233
vertex 508 294 233
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 508 213 232
vertex 508 213 233
vertex 419 213 233
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 508 213 232
vertex 419 213 233
vertex 419 213 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 508 294 232
vertex 508 294 233
vertex 508 213 233
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 508 294 232
vertex 508 213 233
vertex 508 213 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 419 294 232
vertex 419 213 232
vertex 419 213 233
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 419 294 232
vertex 419 213 233
vertex 419 294 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 562 110 11
vertex 482 110 11
vertex 482 190 11
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 562 110 11
vertex 482 190 11
vertex 562 190 11
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 562 110 16
vertex 562 190 16
vertex 482 190 16
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 562 110 16
vertex 482 190 16
vertex 482 110 16
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 562 110 11
vertex 562 190 11
vertex 562 190 16
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 562 110 11
vertex 562 190 16
vertex 562 110 16
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 482 110 11
vertex 482 110 16
vertex 482 190 16
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 482 110 11
vertex 482 190 16
vertex 482 190 11
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 562 110 11
vertex 562 110 16
vertex 482 110 16
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 562 110 11
vertex 482 110 16
vertex 482 110 11
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 562 190 11
vertex 482 190 11
vertex 482 190 16
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 562 190 11
vertex 482 190 16
vertex 562 190 16
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 5 5 138
vertex 5 86 138
vertex 90 86 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 5 5 138
vertex 90 86 138
vertex 90 5 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 5 5 139
vertex 90 5 139
vertex 90 86 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 5 5 139
vertex 90 86 139
vertex 5 86 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 5 5 138
vertex 90 5 138
vertex 90 5 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 5 5 138
vertex 90 5 139
vertex 5 5 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 5 86 138
vertex 5 86 139
vertex 90 86 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 5 86 138
vertex 90 86 139
vertex 90 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 5 5 138
vertex 5 5 139
vertex 5 86 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 5 5 138
vertex 5 86 139
vertex 5 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 90 5 138
vertex 90 86 138
vertex 90 86 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 90 5 138
vertex 90 86 139
vertex 90 5 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 136 100 198
vertex 30 100 198
vertex 30 162 198
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 136 100 198
vertex 30 162 198
vertex 136 162 198
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 136 100 199
vertex 136 162 199
vertex 30 162 199
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 136 100 199
vertex 30 162 199
vertex 30 100 199
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 136 100 198
vertex 136 162 198
vertex 136 162 199
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 136 100 198
vertex 136 162 199
vertex 136 100 199
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 30 100 198
vertex 30 100 199
vertex 30 162 199
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 30 100 198
vertex 30 162 199
vertex 30 162 198
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 136 100 198
vertex 136 100 199
vertex 30 100 199
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 136 100 198
vertex 30 100 199
vertex 30 100 198
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 136 162 198
vertex 30 162 198
vertex 30 162 199
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 136 162 198
vertex 30 162 199
vertex 136 162 199
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 36 285 93
vertex 87 285 93
vertex 87 215 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 36 285 93
vertex 87 215 93
vertex 36 215 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 36 285 118
vertex 36 215 118
vertex 87 215 118
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 36 285 118
vertex 87 215 118
vertex 87 285 118
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 36 285 93
vertex 36 215 93
vertex 36 215 118
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 36 285 93
vertex 36 215 118
vertex 36 285 118
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 87 285 93
vertex 87 285 118
vertex 87 215 118
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 87 285 93
vertex 87 215 118
vertex 87 215 93
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 36 285 93
vertex 36 285 118
vertex 87 285 118
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 36 285 93
vertex 87 285 118
vertex 87 285 93
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 36 215 93
vertex 87 215 93
vertex 87 215 118
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 36 215 93
vertex 87 215 118
vertex 36 215 118
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 55 214 232
vertex 55 277 232
vertex 149 277 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 55 214 232
vertex 149 277 232
vertex 149 214 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 55 214 233
vertex 149 214 233
vertex 149 277 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 55 214 233
vertex 149 277 233
vertex 55 277 233
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 55 214 232
vertex 149 214 232
vertex 149 214 233
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 55 214 232
vertex 149 214 233
vertex 55 214 233
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 55 277 232
vertex 55 277 233
vertex 149 277 233
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 55 277 232
vertex 149 277 233
vertex 149 277 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 55 214 232
vertex 55 214 233
vertex 55 277 233
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 55 214 232
vertex 55 277 233
vertex 55 277 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 149 214 232
vertex 149 277 232
vertex 149 277 233
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 149 214 232
vertex 149 277 233
vertex 149 214 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 156 27 93
vertex 156 85 93
vertex 206 85 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 156 27 93
vertex 206 85 93
vertex 206 27 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 156 27 121
vertex 206 27 121
vertex 206 85 121
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 156 27 121
vertex 206 85 121
vertex 156 85 121
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 156 27 93
vertex 206 27 93
vertex 206 27 121
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 156 27 93
vertex 206 27 121
vertex 156 27 121
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 156 85 93
vertex 156 85 121
vertex 206 85 121
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 156 85 93
vertex 206 85 121
vertex 206 85 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 156 27 93
vertex 156 27 121
vertex 156 85 121
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 156 27 93
vertex 156 85 121
vertex 156 85 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 206 27 93
vertex 206 85 93
vertex 206 85 121
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 206 27 93
vertex 206 85 121
vertex 206 27 121
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 246 215 139
vertex 246 275 139
vertex 291 275 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 246 215 139
vertex 291 275 139
vertex 291 215 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 246 215 171
vertex 291 215 171
vertex 291 275 171
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 246 215 171
vertex 291 275 171
vertex 246 275 171
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 246 215 139
vertex 291 215 139
vertex 291 215 171
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 246 215 139
vertex 291 215 171
vertex 246 215 171
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 246 275 139
vertex 246 275 171
vertex 291 275 171
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 246 275 139
vertex 291 275 171
vertex 291 275 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 246 215 139
vertex 246 215 171
vertex 246 275 171
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 246 215 139
vertex 246 275 171
vertex 246 275 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 291 215 139
vertex 291 275 139
vertex 291 275 171
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 291 215 139
vertex 291 275 171
vertex 291 215 171
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 263 232 186
vertex 263 290 186
vertex 305 290 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 263 232 186
vertex 305 290 186
vertex 305 232 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 263 232 221
vertex 305 232 221
vertex 305 290 221
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 263 232 221
vertex 305 290 221
vertex 263 290 221
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 263 232 186
vertex 305 232 186
vertex 305 232 221
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 263 232 186
vertex 305 232 221
vertex 263 232 221
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 263 290 186
vertex 263 290 221
vertex 305 290 221
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 263 290 186
vertex 305 290 221
vertex 305 290 186
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 263 232 186
vertex 263 232 221
vertex 263 290 221
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 263 232 186
vertex 263 290 221
vertex 263 290 186
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 305 232 186
vertex 305 290 186
vertex 305 290 221
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 305 232 186
vertex 305 290 221
vertex 305 232 221
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 56 215 233
vertex 56 277 233
vertex 148 277 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 56 215 233
vertex 148 277 233
vertex 148 215 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 56 215 234
vertex 148 215 234
vertex 148 277 234
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 56 215 234
vertex 148 277 234
vertex 56 277 234
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 56 215 233
vertex 148 215 233
vertex 148 215 234
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 56 215 233
vertex 148 215 234
vertex 56 215 234
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 56 277 233
vertex 56 277 234
vertex 148 277 234
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 56 277 233
vertex 148 277 234
vertex 148 277 233
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 56 215 233
vertex 56 215 234
vertex 56 277 234
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 56 215 233
vertex 56 277 234
vertex 56 277 233
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 148 215 233
vertex 148 277 233
vertex 148 277 234
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 148 215 233
vertex 148 277 234
vertex 148 215 234
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 304 215 93
vertex 304 271 93
vertex 344 271 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 304 215 93
vertex 344 271 93
vertex 344 215 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 304 215 130
vertex 344 215 130
vertex 344 271 130
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 304 215 130
vertex 344 271 130
vertex 304 271 130
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 304 215 93
vertex 344 215 93
vertex 344 215 130
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 304 215 93
vertex 344 215 130
vertex 304 215 130
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 304 271 93
vertex 304 271 130
vertex 344 271 130
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 304 271 93
vertex 344 271 130
vertex 344 271 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 304 215 93
vertex 304 215 130
vertex 304 271 130
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 304 215 93
vertex 304 271 130
vertex 304 271 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 344 215 93
vertex 344 271 93
vertex 344 271 130
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 344 215 93
vertex 344 271 130
vertex 344 215 130
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 4 79
vertex 4 296 79
vertex 14 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 4 79
vertex 14 296 79
vertex 14 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 4 89
vertex 14 4 89
vertex 14 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 4 89
vertex 14 296 89
vertex 4 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 4 79
vertex 14 4 79
vertex 14 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 4 79
vertex 14 4 89
vertex 4 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 296 79
vertex 4 296 89
vertex 14 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 296 79
vertex 14 296 89
vertex 14 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 4 79
vertex 4 4 89
vertex 4 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 4 79
vertex 4 296 89
vertex 4 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 14 4 79
vertex 14 296 79
vertex 14 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 14 4 79
vertex 14 296 89
vertex 14 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 80 4 79
vertex 80 296 79
vertex 90 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 80 4 79
vertex 90 296 79
vertex 90 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 80 4 89
vertex 90 4 89
vertex 90 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 80 4 89
vertex 90 296 89
vertex 80 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 80 4 79
vertex 90 4 79
vertex 90 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 80 4 79
vertex 90 4 89
vertex 80 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 80 296 79
vertex 80 296 89
vertex 90 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 80 296 79
vertex 90 296 89
vertex 90 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 80 4 79
vertex 80 4 89
vertex 80 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 80 4 79
vertex 80 296 89
vertex 80 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 90 4 79
vertex 90 296 79
vertex 90 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 90 4 79
vertex 90 296 89
vertex 90 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 156 4 79
vertex 156 296 79
vertex 166 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 156 4 79
vertex 166 296 79
vertex 166 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 156 4 89
vertex 166 4 89
vertex 166 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 156 4 89
vertex 166 296 89
vertex 156 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 156 4 79
vertex 166 4 79
vertex 166 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 156 4 79
vertex 166 4 89
vertex 156 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 156 296 79
vertex 156 296 89
vertex 166 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 156 296 79
vertex 166 296 89
vertex 166 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 156 4 79
vertex 156 4 89
vertex 156 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 156 4 79
vertex 156 296 89
vertex 156 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 166 4 79
vertex 166 296 79
vertex 166 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 166 4 79
vertex 166 296 89
vertex 166 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 221 4 79
vertex 221 296 79
vertex 231 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 221 4 79
vertex 231 296 79
vertex 231 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 221 4 89
vertex 231 4 89
vertex 231 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 221 4 89
vertex 231 296 89
vertex 221 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 221 4 79
vertex 231 4 79
vertex 231 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 221 4 79
vertex 231 4 89
vertex 221 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 221 296 79
vertex 221 296 89
vertex 231 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 221 296 79
vertex 231 296 89
vertex 231 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 221 4 79
vertex 221 4 89
vertex 221 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 221 4 79
vertex 221 296 89
vertex 221 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 231 4 79
vertex 231 296 79
vertex 231 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 231 4 79
vertex 231 296 89
vertex 231 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 350 4 79
vertex 350 296 79
vertex 360 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 350 4 79
vertex 360 296 79
vertex 360 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 350 4 89
vertex 360 4 89
vertex 360 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 350 4 89
vertex 360 296 89
vertex 350 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 350 4 79
vertex 360 4 79
vertex 360 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 350 4 79
vertex 360 4 89
vertex 350 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 350 296 79
vertex 350 296 89
vertex 360 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 350 296 79
vertex 360 296 89
vertex 360 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 350 4 79
vertex 350 4 89
vertex 350 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 350 4 79
vertex 350 296 89
vertex 350 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 360 4 79
vertex 360 296 79
vertex 360 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 360 4 79
vertex 360 296 89
vertex 360 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 427 4 79
vertex 427 296 79
vertex 437 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 427 4 79
vertex 437 296 79
vertex 437 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 427 4 89
vertex 437 4 89
vertex 437 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 427 4 89
vertex 437 296 89
vertex 427 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 427 4 79
vertex 437 4 79
vertex 437 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 427 4 79
vertex 437 4 89
vertex 427 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 427 296 79
vertex 427 296 89
vertex 437 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 427 296 79
vertex 437 296 89
vertex 437 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 427 4 79
vertex 427 4 89
vertex 427 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 427 4 79
vertex 427 296 89
vertex 427 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 437 4 79
vertex 437 296 79
vertex 437 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 437 4 79
vertex 437 296 89
vertex 437 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 470 4 79
vertex 470 296 79
vertex 480 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 470 4 79
vertex 480 296 79
vertex 480 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 470 4 89
vertex 480 4 89
vertex 480 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 470 4 89
vertex 480 296 89
vertex 470 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 470 4 79
vertex 480 4 79
vertex 480 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 470 4 79
vertex 480 4 89
vertex 470 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 470 296 79
vertex 470 296 89
vertex 480 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 470 296 79
vertex 480 296 89
vertex 480 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 470 4 79
vertex 470 4 89
vertex 470 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 470 4 79
vertex 470 296 89
vertex 470 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 480 4 79
vertex 480 296 79
vertex 480 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 480 4 79
vertex 480 296 89
vertex 480 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 590 4 79
vertex 590 296 79
vertex 600 296 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 590 4 79
vertex 600 296 79
vertex 600 4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 590 4 89
vertex 600 4 89
vertex 600 296 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 590 4 89
vertex 600 296 89
vertex 590 296 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 590 4 79
vertex 600 4 79
vertex 600 4 89
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 590 4 79
vertex 600 4 89
vertex 590 4 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 590 296 79
vertex 590 296 89
vertex 600 296 89
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 590 296 79
vertex 600 296 89
vertex 600 296 79
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 590 4 79
vertex 590 4 89
vertex 590 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 590 4 79
vertex 590 296 89
vertex 590 296 79
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 600 4 79
vertex 600 296 79
vertex 600 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 600 4 79
vertex 600 296 89
vertex 600 4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 308 85 233
vertex 353 85 233
vertex 353 33 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 308 85 233
vertex 353 33 233
vertex 308 33 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 308 85 269
vertex 308 33 269
vertex 353 33 269
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 308 85 269
vertex 353 33 269
vertex 353 85 269
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 308 85 233
vertex 308 33 233
vertex 308 33 269
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 308 85 233
vertex 308 33 269
vertex 308 85 269
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 353 85 233
vertex 353 85 269
vertex 353 33 269
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 353 85 233
vertex 353 33 269
vertex 353 33 233
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 308 85 233
vertex 308 85 269
vertex 353 85 269
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 308 85 233
vertex 353 85 269
vertex 353 85 233
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 308 33 233
vertex 353 33 233
vertex 353 33 269
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 308 33 233
vertex 353 33 269
vertex 308 33 269
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 345 65 139
vertex 345 5 139
vertex 303 5 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 345 65 139
vertex 303 5 139
vertex 303 65 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 345 65 169
vertex 303 65 169
vertex 303 5 169
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 345 65 169
vertex 303 5 169
vertex 345 5 169
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 345 65 139
vertex 303 65 139
vertex 303 65 169
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 345 65 139
vertex 303 65 169
vertex 345 65 169
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 345 5 139
vertex 345 5 169
vertex 303 5 169
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 345 5 139
vertex 303 5 169
vertex 303 5 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 345 65 139
vertex 345 65 169
vertex 345 5 169
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 345 65 139
vertex 345 5 169
vertex 345 5 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 303 65 139
vertex 303 5 139
vertex 303 5 169
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 303 65 139
vertex 303 5 169
vertex 303 65 169
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 213 273 185
vertex 213 214 185
vertex 122 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 213 273 185
vertex 122 214 185
vertex 122 273 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 213 273 186
vertex 122 273 186
vertex 122 214 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 213 273 186
vertex 122 214 186
vertex 213 214 186
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 213 273 185
vertex 122 273 185
vertex 122 273 186
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 213 273 185
vertex 122 273 186
vertex 213 273 186
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 213 214 185
vertex 213 214 186
vertex 122 214 186
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 213 214 185
vertex 122 214 186
vertex 122 214 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 213 273 185
vertex 213 273 186
vertex 213 214 186
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 213 273 185
vertex 213 214 186
vertex 213 214 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 122 273 185
vertex 122 214 185
vertex 122 214 186
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 122 273 185
vertex 122 214 186
vertex 122 273 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 355 87 89
vertex 355 150 89
vertex 436 150 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 355 87 89
vertex 436 150 89
vertex 436 87 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 355 87 92
vertex 436 87 92
vertex 436 150 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 355 87 92
vertex 436 150 92
vertex 355 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 355 87 89
vertex 436 87 89
vertex 436 87 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 355 87 89
vertex 436 87 92
vertex 355 87 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 355 150 89
vertex 355 150 92
vertex 436 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 355 150 89
vertex 436 150 92
vertex 436 150 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 355 87 89
vertex 355 87 92
vertex 355 150 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 355 87 89
vertex 355 150 92
vertex 355 150 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 436 87 89
vertex 436 150 89
vertex 436 150 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 436 87 89
vertex 436 150 92
vertex 436 87 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 355 150 89
vertex 355 213 89
vertex 436 213 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 355 150 89
vertex 436 213 89
vertex 436 150 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 355 150 92
vertex 436 150 92
vertex 436 213 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 355 150 92
vertex 436 213 92
vertex 355 213 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 355 150 89
vertex 436 150 89
vertex 436 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 355 150 89
vertex 436 150 92
vertex 355 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 355 213 89
vertex 355 213 92
vertex 436 213 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 355 213 89
vertex 436 213 92
vertex 436 213 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 355 150 89
vertex 355 150 92
vertex 355 213 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 355 150 89
vertex 355 213 92
vertex 355 213 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 436 150 89
vertex 436 213 89
vertex 436 213 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 436 150 89
vertex 436 213 92
vertex 436 150 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 70 296 138
vertex 70 214 138
vertex 5 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 70 296 138
vertex 5 214 138
vertex 5 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 70 296 139
vertex 5 296 139
vertex 5 214 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 70 296 139
vertex 5 214 139
vertex 70 214 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 70 296 138
vertex 5 296 138
vertex 5 296 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 70 296 138
vertex 5 296 139
vertex 70 296 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 70 214 138
vertex 70 214 139
vertex 5 214 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 70 214 138
vertex 5 214 139
vertex 5 214 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 70 296 138
vertex 70 296 139
vertex 70 214 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 70 296 138
vertex 70 214 139
vertex 70 214 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 5 296 138
vertex 5 214 138
vertex 5 214 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 5 296 138
vertex 5 214 139
vertex 5 296 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 55 214 185
vertex 55 295 185
vertex 121 295 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 55 214 185
vertex 121 295 185
vertex 121 214 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 55 214 186
vertex 121 214 186
vertex 121 295 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 55 214 186
vertex 121 295 186
vertex 55 295 186
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 55 214 185
vertex 121 214 185
vertex 121 214 186
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 55 214 185
vertex 121 214 186
vertex 55 214 186
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 55 295 185
vertex 55 295 186
vertex 121 295 186
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 55 295 185
vertex 121 295 186
vertex 121 295 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 55 214 185
vertex 55 214 186
vertex 55 295 186
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 55 214 185
vertex 55 295 186
vertex 55 295 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 121 214 185
vertex 121 295 185
vertex 121 295 186
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 121 214 185
vertex 121 295 186
vertex 121 214 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 425 240 139
vertex 425 295 139
vertex 459 295 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 425 240 139
vertex 459 295 139
vertex 459 240 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 425 240 180
vertex 459 240 180
vertex 459 295 180
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 425 240 180
vertex 459 295 180
vertex 425 295 180
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 425 240 139
vertex 459 240 139
vertex 459 240 180
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 425 240 139
vertex 459 240 180
vertex 425 240 180
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 425 295 139
vertex 425 295 180
vertex 459 295 180
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 425 295 139
vertex 459 295 180
vertex 459 295 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 425 240 139
vertex 425 240 180
vertex 425 295 180
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 425 240 139
vertex 425 295 180
vertex 425 295 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 459 240 139
vertex 459 295 139
vertex 459 295 180
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 459 240 139
vertex 459 295 180
vertex 459 240 180
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 87 89
vertex 4 150 89
vertex 85 150 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 87 89
vertex 85 150 89
vertex 85 87 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 87 92
vertex 85 87 92
vertex 85 150 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 87 92
vertex 85 150 92
vertex 4 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 87 89
vertex 85 87 89
vertex 85 87 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 87 89
vertex 85 87 92
vertex 4 87 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 150 89
vertex 4 150 92
vertex 85 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 150 89
vertex 85 150 92
vertex 85 150 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 87 89
vertex 4 87 92
vertex 4 150 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 87 89
vertex 4 150 92
vertex 4 150 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 87 89
vertex 85 150 89
vertex 85 150 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 87 89
vertex 85 150 92
vertex 85 87 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 150 89
vertex 4 213 89
vertex 85 213 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 150 89
vertex 85 213 89
vertex 85 150 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 150 92
vertex 85 150 92
vertex 85 213 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 150 92
vertex 85 213 92
vertex 4 213 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 150 89
vertex 85 150 89
vertex 85 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4 150 89
vertex 85 150 92
vertex 4 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 213 89
vertex 4 213 92
vertex 85 213 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4 213 89
vertex 85 213 92
vertex 85 213 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 150 89
vertex 4 150 92
vertex 4 213 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4 150 89
vertex 4 213 92
vertex 4 213 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 150 89
vertex 85 213 89
vertex 85 213 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 150 89
vertex 85 213 92
vertex 85 150 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 6 25 93
vertex 6 85 93
vertex 94 85 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 6 25 93
vertex 94 85 93
vertex 94 25 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 6 25 93
vertex 94 25 93
vertex 94 85 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 6 25 93
vertex 94 85 93
vertex 6 85 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 212 273 186
vertex 212 215 186
vertex 122 215 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 212 273 186
vertex 122 215 186
vertex 122 273 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 212 273 188
vertex 122 273 188
vertex 122 215 188
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 212 273 188
vertex 122 215 188
vertex 212 215 188
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 212 273 186
vertex 122 273 186
vertex 122 273 188
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 212 273 186
vertex 122 273 188
vertex 212 273 188
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 212 215 186
vertex 212 215 188
vertex 122 215 188
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 212 215 186
vertex 122 215 188
vertex 122 215 186
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 212 273 186
vertex 212 273 188
vertex 212 215 188
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 212 273 186
vertex 212 215 188
vertex 212 215 186
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 122 273 186
vertex 122 215 186
vertex 122 215 188
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 122 273 186
vertex 122 215 188
vertex 122 273 188
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 281 32 186
vertex 281 85 186
vertex 323 85 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 281 32 186
vertex 323 85 186
vertex 323 32 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 281 32 219
vertex 323 32 219
vertex 323 85 219
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 281 32 219
vertex 323 85 219
vertex 281 85 219
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 281 32 186
vertex 323 32 186
vertex 323 32 219
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 281 32 186
vertex 323 32 219
vertex 281 32 219
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 281 85 186
vertex 281 85 219
vertex 323 85 219
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 281 85 186
vertex 323 85 219
vertex 323 85 186
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 281 32 186
vertex 281 32 219
vertex 281 85 219
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 281 32 186
vertex 281 85 219
vertex 281 85 186
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 323 32 186
vertex 323 85 186
vertex 323 85 219
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 323 32 186
vertex 323 85 219
vertex 323 32 219
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 334 275 139
vertex 334 215 139
vertex 293 215 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 334 275 139
vertex 293 215 139
vertex 293 275 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 334 275 167
vertex 293 275 167
vertex 293 215 167
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 334 275 167
vertex 293 215 167
vertex 334 215 167
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 334 275 139
vertex 293 275 139
vertex 293 275 167
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 334 275 139
vertex 293 275 167
vertex 334 275 167
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 334 215 139
vertex 334 215 167
vertex 293 215 167
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 334 215 139
vertex 293 215 167
vertex 293 215 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 334 275 139
vertex 334 275 167
vertex 334 215 167
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 334 275 139
vertex 334 215 167
vertex 334 215 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 293 275 139
vertex 293 215 139
vertex 293 215 167
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 293 275 139
vertex 293 215 167
vertex 293 275 167
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 87 89
vertex 85 150 89
vertex 161 150 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 87 89
vertex 161 150 89
vertex 161 87 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 87 92
vertex 161 87 92
vertex 161 150 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 87 92
vertex 161 150 92
vertex 85 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 87 89
vertex 161 87 89
vertex 161 87 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 87 89
vertex 161 87 92
vertex 85 87 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 150 89
vertex 85 150 92
vertex 161 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 150 89
vertex 161 150 92
vertex 161 150 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 87 89
vertex 85 87 92
vertex 85 150 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 87 89
vertex 85 150 92
vertex 85 150 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 161 87 89
vertex 161 150 89
vertex 161 150 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 161 87 89
vertex 161 150 92
vertex 161 87 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 150 89
vertex 85 213 89
vertex 161 213 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 150 89
vertex 161 213 89
vertex 161 150 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 150 92
vertex 161 150 92
vertex 161 213 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 150 92
vertex 161 213 92
vertex 85 213 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 150 89
vertex 161 150 89
vertex 161 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 150 89
vertex 161 150 92
vertex 85 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 213 89
vertex 85 213 92
vertex 161 213 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 213 89
vertex 161 213 92
vertex 161 213 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 150 89
vertex 85 150 92
vertex 85 213 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 150 89
vertex 85 213 92
vertex 85 213 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 161 150 89
vertex 161 213 89
vertex 161 213 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 161 150 89
vertex 161 213 92
vertex 161 150 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 258 27 139
vertex 258 85 139
vertex 302 85 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 258 27 139
vertex 302 85 139
vertex 302 27 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 258 27 163
vertex 302 27 163
vertex 302 85 163
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 258 27 163
vertex 302 85 163
vertex 258 85 163
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 258 27 139
vertex 302 27 139
vertex 302 27 163
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 258 27 139
vertex 302 27 163
vertex 258 27 163
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 258 85 139
vertex 258 85 163
vertex 302 85 163
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 258 85 139
vertex 302 85 163
vertex 302 85 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 258 27 139
vertex 258 27 163
vertex 258 85 163
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 258 27 139
vertex 258 85 163
vertex 258 85 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 302 27 139
vertex 302 85 139
vertex 302 85 163
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 302 27 139
vertex 302 85 163
vertex 302 27 163
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 150 214 232
vertex 150 273 232
vertex 232 273 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 150 214 232
vertex 232 273 232
vertex 232 214 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 150 214 233
vertex 232 214 233
vertex 232 273 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 150 214 233
vertex 232 273 233
vertex 150 273 233
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 150 214 232
vertex 232 214 232
vertex 232 214 233
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 150 214 232
vertex 232 214 233
vertex 150 214 233
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 150 273 232
vertex 150 273 233
vertex 232 273 233
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 150 273 232
vertex 232 273 233
vertex 232 273 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 150 214 232
vertex 150 214 233
vertex 150 273 233
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 150 214 232
vertex 150 273 233
vertex 150 273 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 232 214 232
vertex 232 273 232
vertex 232 273 233
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 232 214 232
vertex 232 273 233
vertex 232 214 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 91 86 138
vertex 152 86 138
vertex 152 9 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 91 86 138
vertex 152 9 138
vertex 91 9 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 91 86 139
vertex 91 9 139
vertex 152 9 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 91 86 139
vertex 152 9 139
vertex 152 86 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 91 86 138
vertex 91 9 138
vertex 91 9 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 91 86 138
vertex 91 9 139
vertex 91 86 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 152 86 138
vertex 152 86 139
vertex 152 9 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 152 86 138
vertex 152 9 139
vertex 152 9 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 91 86 138
vertex 91 86 139
vertex 152 86 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 91 86 138
vertex 152 86 139
vertex 152 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 91 9 138
vertex 152 9 138
vertex 152 9 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 91 9 138
vertex 152 9 139
vertex 91 9 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 150 215 233
vertex 150 272 233
vertex 231 272 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 150 215 233
vertex 231 272 233
vertex 231 215 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 150 215 234
vertex 231 215 234
vertex 231 272 234
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 150 215 234
vertex 231 272 234
vertex 150 272 234
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 150 215 233
vertex 231 215 233
vertex 231 215 234
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 150 215 233
vertex 231 215 234
vertex 150 215 234
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 150 272 233
vertex 150 272 234
vertex 231 272 234
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 150 272 233
vertex 231 272 234
vertex 231 272 233
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 150 215 233
vertex 150 215 234
vertex 150 272 234
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 150 215 233
vertex 150 272 234
vertex 150 272 233
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 231 215 233
vertex 231 272 233
vertex 231 272 234
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 231 215 233
vertex 231 272 234
vertex 231 215 234
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 345 267 186
vertex 345 215 186
vertex 307 215 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 345 267 186
vertex 307 215 186
vertex 307 267 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 345 267 216
vertex 307 267 216
vertex 307 215 216
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 345 267 216
vertex 307 215 216
vertex 345 215 216
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 345 267 186
vertex 307 267 186
vertex 307 267 216
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 345 267 186
vertex 307 267 216
vertex 345 267 216
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 345 215 186
vertex 345 215 216
vertex 307 215 216
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 345 215 186
vertex 307 215 216
vertex 307 215 186
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 345 267 186
vertex 345 267 216
vertex 345 215 216
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 345 267 186
vertex 345 215 216
vertex 345 215 186
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 307 267 186
vertex 307 215 186
vertex 307 215 216
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 307 267 186
vertex 307 215 216
vertex 307 267 216
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 92 85 139
vertex 152 85 139
vertex 152 9 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 92 85 139
vertex 152 9 139
vertex 92 9 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 92 85 140
vertex 92 9 140
vertex 152 9 140
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 92 85 140
vertex 152 9 140
vertex 152 85 140
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 92 85 139
vertex 92 9 139
vertex 92 9 140
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 92 85 139
vertex 92 9 140
vertex 92 85 140
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 152 85 139
vertex 152 85 140
vertex 152 9 140
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 152 85 139
vertex 152 9 140
vertex 152 9 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 92 85 139
vertex 92 85 140
vertex 152 85 140
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 92 85 139
vertex 152 85 140
vertex 152 85 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 92 9 139
vertex 152 9 139
vertex 152 9 140
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 92 9 139
vertex 152 9 140
vertex 92 9 140
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 133 214 138
vertex 71 214 138
vertex 71 284 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 133 214 138
vertex 71 284 138
vertex 133 284 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 133 214 139
vertex 133 284 139
vertex 71 284 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 133 214 139
vertex 71 284 139
vertex 71 214 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 133 214 138
vertex 133 284 138
vertex 133 284 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 133 214 138
vertex 133 284 139
vertex 133 214 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 71 214 138
vertex 71 214 139
vertex 71 284 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 71 214 138
vertex 71 284 139
vertex 71 284 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 133 214 138
vertex 133 214 139
vertex 71 214 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 133 214 138
vertex 71 214 139
vertex 71 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 133 284 138
vertex 71 284 138
vertex 71 284 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 133 284 138
vertex 71 284 139
vertex 133 284 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 346 232 93
vertex 346 285 93
vertex 378 285 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 346 232 93
vertex 378 285 93
vertex 378 232 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 346 232 125
vertex 378 232 125
vertex 378 285 125
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 346 232 125
vertex 378 285 125
vertex 346 285 125
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 346 232 93
vertex 378 232 93
vertex 378 232 125
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 346 232 93
vertex 378 232 125
vertex 346 232 125
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 346 285 93
vertex 346 285 125
vertex 378 285 125
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 346 285 93
vertex 378 285 125
vertex 378 285 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 346 232 93
vertex 346 232 125
vertex 346 285 125
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 346 232 93
vertex 346 285 125
vertex 346 285 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 378 232 93
vertex 378 285 93
vertex 378 285 125
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 378 232 93
vertex 378 285 125
vertex 378 232 125
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 155 14 92
vertex 95 14 92
vertex 95 86 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 155 14 92
vertex 95 86 92
vertex 155 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 155 14 93
vertex 155 86 93
vertex 95 86 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 155 14 93
vertex 95 86 93
vertex 95 14 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 155 14 92
vertex 155 86 92
vertex 155 86 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 155 14 92
vertex 155 86 93
vertex 155 14 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 95 14 92
vertex 95 14 93
vertex 95 86 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 95 14 92
vertex 95 86 93
vertex 95 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 155 14 92
vertex 155 14 93
vertex 95 14 93
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 155 14 92
vertex 95 14 93
vertex 95 14 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 155 86 92
vertex 95 86 92
vertex 95 86 93
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 155 86 92
vertex 95 86 93
vertex 155 86 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 161 87 89
vertex 161 150 89
vertex 226 150 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 161 87 89
vertex 226 150 89
vertex 226 87 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 161 87 92
vertex 226 87 92
vertex 226 150 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 161 87 92
vertex 226 150 92
vertex 161 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 161 87 89
vertex 226 87 89
vertex 226 87 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 161 87 89
vertex 226 87 92
vertex 161 87 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 161 150 89
vertex 161 150 92
vertex 226 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 161 150 89
vertex 226 150 92
vertex 226 150 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 161 87 89
vertex 161 87 92
vertex 161 150 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 161 87 89
vertex 161 150 92
vertex 161 150 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 226 87 89
vertex 226 150 89
vertex 226 150 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 226 87 89
vertex 226 150 92
vertex 226 87 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 161 150 89
vertex 161 213 89
vertex 226 213 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 161 150 89
vertex 226 213 89
vertex 226 150 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 161 150 92
vertex 226 150 92
vertex 226 213 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 161 150 92
vertex 226 213 92
vertex 161 213 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 161 150 89
vertex 226 150 89
vertex 226 150 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 161 150 89
vertex 226 150 92
vertex 161 150 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 161 213 89
vertex 161 213 92
vertex 226 213 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 161 213 89
vertex 226 213 92
vertex 226 213 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 161 150 89
vertex 161 150 92
vertex 161 213 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 161 150 89
vertex 161 213 92
vertex 161 213 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 226 150 89
vertex 226 213 89
vertex 226 213 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 226 150 89
vertex 226 213 92
vertex 226 150 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 36 285 92
vertex 96 285 92
vertex 96 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 36 285 92
vertex 96 214 92
vertex 36 214 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 36 285 93
vertex 36 214 93
vertex 96 214 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 36 285 93
vertex 96 214 93
vertex 96 285 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 36 285 92
vertex 36 214 92
vertex 36 214 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 36 285 92
vertex 36 214 93
vertex 36 285 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 96 285 92
vertex 96 285 93
vertex 96 214 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 96 285 92
vertex 96 214 93
vertex 96 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 36 285 92
vertex 36 285 93
vertex 96 285 93
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 36 285 92
vertex 96 285 93
vertex 96 285 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 36 214 92
vertex 96 214 92
vertex 96 214 93
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 36 214 92
vertex 96 214 93
vertex 36 214 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 156 5 92
vertex 156 86 92
vertex 207 86 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 156 5 92
vertex 207 86 92
vertex 207 5 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 156 5 93
vertex 207 5 93
vertex 207 86 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 156 5 93
vertex 207 86 93
vertex 156 86 93
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 156 5 92
vertex 207 5 92
vertex 207 5 93
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 156 5 92
vertex 207 5 93
vertex 156 5 93
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 156 86 92
vertex 156 86 93
vertex 207 86 93
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 156 86 92
vertex 207 86 93
vertex 207 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 156 5 92
vertex 156 5 93
vertex 156 86 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 156 5 92
vertex 156 86 93
vertex 156 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 207 5 92
vertex 207 86 92
vertex 207 86 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 207 5 92
vertex 207 86 93
vertex 207 5 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 207 214 92
vertex 156 214 92
vertex 156 291 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 207 214 92
vertex 156 291 92
vertex 207 291 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 207 214 93
vertex 207 291 93
vertex 156 291 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 207 214 93
vertex 156 291 93
vertex 156 214 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 207 214 92
vertex 207 291 92
vertex 207 291 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 207 214 92
vertex 207 291 93
vertex 207 214 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 156 214 92
vertex 156 214 93
vertex 156 291 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 156 214 92
vertex 156 291 93
vertex 156 291 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 207 214 92
vertex 207 214 93
vertex 156 214 93
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 207 214 92
vertex 156 214 93
vertex 156 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 207 291 92
vertex 156 291 92
vertex 156 291 93
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 207 291 92
vertex 156 291 93
vertex 207 291 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 394 62 185
vertex 394 86 185
vertex 554 86 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 394 62 185
vertex 554 86 185
vertex 554 62 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 394 62 186
vertex 554 62 186
vertex 554 86 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 394 62 186
vertex 554 86 186
vertex 394 86 186
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 394 62 185
vertex 554 62 185
vertex 554 62 186
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 394 62 185
vertex 554 62 186
vertex 394 62 186
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 394 86 185
vertex 394 86 186
vertex 554 86 186
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 394 86 185
vertex 554 86 186
vertex 554 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 394 62 185
vertex 394 62 186
vertex 394 86 186
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 394 62 185
vertex 394 86 186
vertex 394 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 554 62 185
vertex 554 86 185
vertex 554 86 186
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 554 62 185
vertex 554 86 186
vertex 554 62 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 5 138
vertex 208 86 138
vertex 256 86 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 5 138
vertex 256 86 138
vertex 256 5 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 5 139
vertex 256 5 139
vertex 256 86 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 5 139
vertex 256 86 139
vertex 208 86 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 5 138
vertex 256 5 138
vertex 256 5 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 5 138
vertex 256 5 139
vertex 208 5 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 86 138
vertex 208 86 139
vertex 256 86 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 86 138
vertex 256 86 139
vertex 256 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 5 138
vertex 208 5 139
vertex 208 86 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 5 138
vertex 208 86 139
vertex 208 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 256 5 138
vertex 256 86 138
vertex 256 86 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 256 5 138
vertex 256 86 139
vertex 256 5 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 527 181 16
vertex 517 181 16
vertex 517 187 16
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 527 181 16
vertex 517 187 16
vertex 527 187 16
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 527 181 260
vertex 527 187 260
vertex 517 187 260
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 527 181 260
vertex 517 187 260
vertex 517 181 260
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 527 181 16
vertex 527 187 16
vertex 527 187 260
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 527 181 16
vertex 527 187 260
vertex 527 181 260
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 517 181 16
vertex 517 181 260
vertex 517 187 260
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 517 181 16
vertex 517 187 260
vertex 517 187 16
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 527 181 16
vertex 527 181 260
vertex 517 181 260
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 527 181 16
vertex 517 181 260
vertex 517 181 16
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 527 187 16
vertex 517 187 16
vertex 517 187 260
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 527 187 16
vertex 517 187 260
vertex 527 187 260
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 527 113 16
vertex 517 113 16
vertex 517 119 16
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 527 113 16
vertex 517 119 16
vertex 527 119 16
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 527 113 260
vertex 527 119 260
vertex 517 119 260
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 527 113 260
vertex 517 119 260
vertex 517 113 260
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 527 113 16
vertex 527 119 16
vertex 527 119 260
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 527 113 16
vertex 527 119 260
vertex 527 113 260
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 517 113 16
vertex 517 113 260
vertex 517 119 260
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 517 113 16
vertex 517 119 260
vertex 517 119 16
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 527 113 16
vertex 527 113 260
vertex 517 113 260
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 527 113 16
vertex 517 113 260
vertex 517 113 16
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 527 119 16
vertex 517 119 16
vertex 517 119 260
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 527 119 16
vertex 517 119 260
vertex 527 119 260
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 70 275 139
vertex 70 215 139
vertex 6 215 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 70 275 139
vertex 6 215 139
vertex 6 275 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 70 275 140
vertex 6 275 140
vertex 6 215 140
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 70 275 140
vertex 6 215 140
vertex 70 215 140
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 70 275 139
vertex 6 275 139
vertex 6 275 140
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 70 275 139
vertex 6 275 140
vertex 70 275 140
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 70 215 139
vertex 70 215 140
vertex 6 215 140
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 70 215 139
vertex 6 215 140
vertex 6 215 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 70 275 139
vertex 70 275 140
vertex 70 215 140
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 70 275 139
vertex 70 215 140
vertex 70 215 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 6 275 139
vertex 6 215 139
vertex 6 215 140
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 6 275 139
vertex 6 215 140
vertex 6 275 140
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 304 31 93
vertex 304 85 93
vertex 343 85 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 304 31 93
vertex 343 85 93
vertex 343 31 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 304 31 112
vertex 343 31 112
vertex 343 85 112
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 304 31 112
vertex 343 85 112
vertex 304 85 112
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 304 31 93
vertex 343 31 93
vertex 343 31 112
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 304 31 93
vertex 343 31 112
vertex 304 31 112
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 304 85 93
vertex 304 85 112
vertex 343 85 112
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 304 85 93
vertex 343 85 112
vertex 343 85 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 304 31 93
vertex 304 31 112
vertex 304 85 112
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 304 31 93
vertex 304 85 112
vertex 304 85 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 343 31 93
vertex 343 85 93
vertex 343 85 112
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 343 31 93
vertex 343 85 112
vertex 343 31 112
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 207 215 93
vertex 157 215 93
vertex 157 291 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 207 215 93
vertex 157 291 93
vertex 207 291 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 207 215 93
vertex 207 291 93
vertex 157 291 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 207 215 93
vertex 157 291 93
vertex 157 215 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 156 214 92
vertex 96 214 92
vertex 96 276 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 156 214 92
vertex 96 276 92
vertex 156 276 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 156 214 93
vertex 156 276 93
vertex 96 276 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 156 214 93
vertex 96 276 93
vertex 96 214 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 156 214 92
vertex 156 276 92
vertex 156 276 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 156 214 92
vertex 156 276 93
vertex 156 214 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 96 214 92
vertex 96 214 93
vertex 96 276 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 96 214 92
vertex 96 276 93
vertex 96 276 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 156 214 92
vertex 156 214 93
vertex 96 214 93
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 156 214 92
vertex 96 214 93
vertex 96 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 156 276 92
vertex 96 276 92
vertex 96 276 93
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 156 276 92
vertex 96 276 93
vertex 156 276 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 359 85 233
vertex 395 85 233
vertex 395 43 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 359 85 233
vertex 395 43 233
vertex 359 43 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 359 85 262
vertex 359 43 262
vertex 395 43 262
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 359 85 262
vertex 395 43 262
vertex 395 85 262
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 359 85 233
vertex 359 43 233
vertex 359 43 262
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 359 85 233
vertex 359 43 262
vertex 359 85 262
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 395 85 233
vertex 395 85 262
vertex 395 43 262
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 395 85 233
vertex 395 43 262
vertex 395 43 233
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 359 85 233
vertex 359 85 262
vertex 395 85 262
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 359 85 233
vertex 395 85 262
vertex 395 85 233
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 359 43 233
vertex 395 43 233
vertex 395 43 262
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 359 43 233
vertex 395 43 262
vertex 359 43 262
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 115 100 231
vertex 57 100 231
vertex 57 162 231
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 115 100 231
vertex 57 162 231
vertex 115 162 231
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 115 100 232
vertex 115 162 232
vertex 57 162 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 115 100 232
vertex 57 162 232
vertex 57 100 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 115 100 231
vertex 115 162 231
vertex 115 162 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 115 100 231
vertex 115 162 232
vertex 115 100 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 57 100 231
vertex 57 100 232
vertex 57 162 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 57 100 231
vertex 57 162 232
vertex 57 162 231
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 115 100 231
vertex 115 100 232
vertex 57 100 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 115 100 231
vertex 57 100 232
vertex 57 100 231
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 115 162 231
vertex 57 162 231
vertex 57 162 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 115 162 231
vertex 57 162 232
vertex 115 162 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 4 89
vertex 3 86 89
vertex 44 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 4 89
vertex 44 86 89
vertex 44 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 4 92
vertex 44 4 92
vertex 44 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 4 92
vertex 44 86 92
vertex 3 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 4 89
vertex 44 4 89
vertex 44 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 4 89
vertex 44 4 92
vertex 3 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 86 89
vertex 3 86 92
vertex 44 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 86 89
vertex 44 86 92
vertex 44 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 4 89
vertex 3 4 92
vertex 3 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 4 89
vertex 3 86 92
vertex 3 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 4 89
vertex 44 86 89
vertex 44 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 4 89
vertex 44 86 92
vertex 44 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 4 89
vertex 44 86 89
vertex 85 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 4 89
vertex 85 86 89
vertex 85 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 4 92
vertex 85 4 92
vertex 85 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 4 92
vertex 85 86 92
vertex 44 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 4 89
vertex 85 4 89
vertex 85 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 4 89
vertex 85 4 92
vertex 44 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 86 89
vertex 44 86 92
vertex 85 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 86 89
vertex 85 86 92
vertex 85 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 4 89
vertex 44 4 92
vertex 44 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 4 89
vertex 44 86 92
vertex 44 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 4 89
vertex 85 86 89
vertex 85 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 4 89
vertex 85 86 92
vertex 85 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 4 89
vertex 85 86 89
vertex 126 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 4 89
vertex 126 86 89
vertex 126 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 4 92
vertex 126 4 92
vertex 126 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 4 92
vertex 126 86 92
vertex 85 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 4 89
vertex 126 4 89
vertex 126 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 4 89
vertex 126 4 92
vertex 85 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 86 89
vertex 85 86 92
vertex 126 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 86 89
vertex 126 86 92
vertex 126 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 4 89
vertex 85 4 92
vertex 85 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 4 89
vertex 85 86 92
vertex 85 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 4 89
vertex 126 86 89
vertex 126 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 4 89
vertex 126 86 92
vertex 126 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 4 89
vertex 126 86 89
vertex 167 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 4 89
vertex 167 86 89
vertex 167 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 4 92
vertex 167 4 92
vertex 167 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 4 92
vertex 167 86 92
vertex 126 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 4 89
vertex 167 4 89
vertex 167 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 4 89
vertex 167 4 92
vertex 126 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 86 89
vertex 126 86 92
vertex 167 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 86 89
vertex 167 86 92
vertex 167 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 4 89
vertex 126 4 92
vertex 126 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 4 89
vertex 126 86 92
vertex 126 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 4 89
vertex 167 86 89
vertex 167 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 4 89
vertex 167 86 92
vertex 167 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 4 89
vertex 167 86 89
vertex 208 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 4 89
vertex 208 86 89
vertex 208 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 4 92
vertex 208 4 92
vertex 208 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 4 92
vertex 208 86 92
vertex 167 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 4 89
vertex 208 4 89
vertex 208 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 4 89
vertex 208 4 92
vertex 167 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 86 89
vertex 167 86 92
vertex 208 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 86 89
vertex 208 86 92
vertex 208 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 4 89
vertex 167 4 92
vertex 167 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 4 89
vertex 167 86 92
vertex 167 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 4 89
vertex 208 86 89
vertex 208 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 4 89
vertex 208 86 92
vertex 208 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 4 89
vertex 208 86 89
vertex 249 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 4 89
vertex 249 86 89
vertex 249 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 4 92
vertex 249 4 92
vertex 249 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 4 92
vertex 249 86 92
vertex 208 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 4 89
vertex 249 4 89
vertex 249 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 4 89
vertex 249 4 92
vertex 208 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 86 89
vertex 208 86 92
vertex 249 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 86 89
vertex 249 86 92
vertex 249 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 4 89
vertex 208 4 92
vertex 208 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 4 89
vertex 208 86 92
vertex 208 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 4 89
vertex 249 86 89
vertex 249 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 4 89
vertex 249 86 92
vertex 249 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 4 89
vertex 249 86 89
vertex 290 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 4 89
vertex 290 86 89
vertex 290 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 4 92
vertex 290 4 92
vertex 290 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 4 92
vertex 290 86 92
vertex 249 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 4 89
vertex 290 4 89
vertex 290 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 4 89
vertex 290 4 92
vertex 249 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 86 89
vertex 249 86 92
vertex 290 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 86 89
vertex 290 86 92
vertex 290 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 4 89
vertex 249 4 92
vertex 249 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 4 89
vertex 249 86 92
vertex 249 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 4 89
vertex 290 86 89
vertex 290 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 4 89
vertex 290 86 92
vertex 290 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 4 89
vertex 290 86 89
vertex 331 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 4 89
vertex 331 86 89
vertex 331 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 4 92
vertex 331 4 92
vertex 331 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 4 92
vertex 331 86 92
vertex 290 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 4 89
vertex 331 4 89
vertex 331 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 4 89
vertex 331 4 92
vertex 290 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 86 89
vertex 290 86 92
vertex 331 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 86 89
vertex 331 86 92
vertex 331 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 4 89
vertex 290 4 92
vertex 290 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 4 89
vertex 290 86 92
vertex 290 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 4 89
vertex 331 86 89
vertex 331 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 4 89
vertex 331 86 92
vertex 331 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 4 89
vertex 331 86 89
vertex 372 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 4 89
vertex 372 86 89
vertex 372 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 4 92
vertex 372 4 92
vertex 372 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 4 92
vertex 372 86 92
vertex 331 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 4 89
vertex 372 4 89
vertex 372 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 4 89
vertex 372 4 92
vertex 331 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 86 89
vertex 331 86 92
vertex 372 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 86 89
vertex 372 86 92
vertex 372 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 4 89
vertex 331 4 92
vertex 331 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 4 89
vertex 331 86 92
vertex 331 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 4 89
vertex 372 86 89
vertex 372 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 4 89
vertex 372 86 92
vertex 372 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 4 89
vertex 372 86 89
vertex 413 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 4 89
vertex 413 86 89
vertex 413 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 4 92
vertex 413 4 92
vertex 413 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 4 92
vertex 413 86 92
vertex 372 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 4 89
vertex 413 4 89
vertex 413 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 4 89
vertex 413 4 92
vertex 372 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 86 89
vertex 372 86 92
vertex 413 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 86 89
vertex 413 86 92
vertex 413 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 4 89
vertex 372 4 92
vertex 372 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 4 89
vertex 372 86 92
vertex 372 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 4 89
vertex 413 86 89
vertex 413 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 4 89
vertex 413 86 92
vertex 413 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 4 89
vertex 413 86 89
vertex 454 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 4 89
vertex 454 86 89
vertex 454 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 4 92
vertex 454 4 92
vertex 454 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 4 92
vertex 454 86 92
vertex 413 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 4 89
vertex 454 4 89
vertex 454 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 4 89
vertex 454 4 92
vertex 413 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 86 89
vertex 413 86 92
vertex 454 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 86 89
vertex 454 86 92
vertex 454 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 4 89
vertex 413 4 92
vertex 413 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 4 89
vertex 413 86 92
vertex 413 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 4 89
vertex 454 86 89
vertex 454 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 4 89
vertex 454 86 92
vertex 454 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 4 89
vertex 454 86 89
vertex 495 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 4 89
vertex 495 86 89
vertex 495 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 4 92
vertex 495 4 92
vertex 495 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 4 92
vertex 495 86 92
vertex 454 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 4 89
vertex 495 4 89
vertex 495 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 4 89
vertex 495 4 92
vertex 454 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 86 89
vertex 454 86 92
vertex 495 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 86 89
vertex 495 86 92
vertex 495 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 4 89
vertex 454 4 92
vertex 454 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 4 89
vertex 454 86 92
vertex 454 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 4 89
vertex 495 86 89
vertex 495 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 4 89
vertex 495 86 92
vertex 495 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 4 89
vertex 495 86 89
vertex 536 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 4 89
vertex 536 86 89
vertex 536 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 4 92
vertex 536 4 92
vertex 536 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 4 92
vertex 536 86 92
vertex 495 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 4 89
vertex 536 4 89
vertex 536 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 4 89
vertex 536 4 92
vertex 495 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 86 89
vertex 495 86 92
vertex 536 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 86 89
vertex 536 86 92
vertex 536 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 4 89
vertex 495 4 92
vertex 495 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 4 89
vertex 495 86 92
vertex 495 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 4 89
vertex 536 86 89
vertex 536 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 4 89
vertex 536 86 92
vertex 536 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 4 89
vertex 536 86 89
vertex 577 86 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 4 89
vertex 577 86 89
vertex 577 4 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 4 92
vertex 577 4 92
vertex 577 86 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 4 92
vertex 577 86 92
vertex 536 86 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 4 89
vertex 577 4 89
vertex 577 4 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 4 89
vertex 577 4 92
vertex 536 4 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 86 89
vertex 536 86 92
vertex 577 86 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 86 89
vertex 577 86 92
vertex 577 86 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 4 89
vertex 536 4 92
vertex 536 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 4 89
vertex 536 86 92
vertex 536 86 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 4 89
vertex 577 86 89
vertex 577 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 4 89
vertex 577 86 92
vertex 577 4 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 89
vertex 3 296 89
vertex 44 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 89
vertex 44 296 89
vertex 44 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 92
vertex 44 214 92
vertex 44 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 92
vertex 44 296 92
vertex 3 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 89
vertex 44 214 89
vertex 44 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 89
vertex 44 214 92
vertex 3 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 89
vertex 3 296 92
vertex 44 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 89
vertex 44 296 92
vertex 44 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 89
vertex 3 214 92
vertex 3 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 89
vertex 3 296 92
vertex 3 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 89
vertex 44 296 89
vertex 44 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 89
vertex 44 296 92
vertex 44 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 214 89
vertex 44 296 89
vertex 85 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 214 89
vertex 85 296 89
vertex 85 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 214 92
vertex 85 214 92
vertex 85 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 214 92
vertex 85 296 92
vertex 44 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 214 89
vertex 85 214 89
vertex 85 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 214 89
vertex 85 214 92
vertex 44 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 296 89
vertex 44 296 92
vertex 85 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 296 89
vertex 85 296 92
vertex 85 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 214 89
vertex 44 214 92
vertex 44 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 214 89
vertex 44 296 92
vertex 44 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 214 89
vertex 85 296 89
vertex 85 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 214 89
vertex 85 296 92
vertex 85 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 214 89
vertex 85 296 89
vertex 126 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 214 89
vertex 126 296 89
vertex 126 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 214 92
vertex 126 214 92
vertex 126 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 214 92
vertex 126 296 92
vertex 85 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 214 89
vertex 126 214 89
vertex 126 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 214 89
vertex 126 214 92
vertex 85 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 296 89
vertex 85 296 92
vertex 126 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 296 89
vertex 126 296 92
vertex 126 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 214 89
vertex 85 214 92
vertex 85 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 214 89
vertex 85 296 92
vertex 85 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 214 89
vertex 126 296 89
vertex 126 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 214 89
vertex 126 296 92
vertex 126 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 214 89
vertex 126 296 89
vertex 167 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 214 89
vertex 167 296 89
vertex 167 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 214 92
vertex 167 214 92
vertex 167 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 214 92
vertex 167 296 92
vertex 126 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 214 89
vertex 167 214 89
vertex 167 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 214 89
vertex 167 214 92
vertex 126 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 296 89
vertex 126 296 92
vertex 167 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 296 89
vertex 167 296 92
vertex 167 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 214 89
vertex 126 214 92
vertex 126 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 214 89
vertex 126 296 92
vertex 126 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 214 89
vertex 167 296 89
vertex 167 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 214 89
vertex 167 296 92
vertex 167 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 214 89
vertex 167 296 89
vertex 208 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 214 89
vertex 208 296 89
vertex 208 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 214 92
vertex 208 214 92
vertex 208 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 214 92
vertex 208 296 92
vertex 167 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 214 89
vertex 208 214 89
vertex 208 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 214 89
vertex 208 214 92
vertex 167 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 296 89
vertex 167 296 92
vertex 208 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 296 89
vertex 208 296 92
vertex 208 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 214 89
vertex 167 214 92
vertex 167 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 214 89
vertex 167 296 92
vertex 167 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 214 89
vertex 208 296 89
vertex 208 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 214 89
vertex 208 296 92
vertex 208 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 214 89
vertex 208 296 89
vertex 249 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 214 89
vertex 249 296 89
vertex 249 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 214 92
vertex 249 214 92
vertex 249 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 214 92
vertex 249 296 92
vertex 208 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 214 89
vertex 249 214 89
vertex 249 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 214 89
vertex 249 214 92
vertex 208 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 296 89
vertex 208 296 92
vertex 249 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 296 89
vertex 249 296 92
vertex 249 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 214 89
vertex 208 214 92
vertex 208 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 214 89
vertex 208 296 92
vertex 208 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 214 89
vertex 249 296 89
vertex 249 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 214 89
vertex 249 296 92
vertex 249 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 214 89
vertex 249 296 89
vertex 290 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 214 89
vertex 290 296 89
vertex 290 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 214 92
vertex 290 214 92
vertex 290 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 214 92
vertex 290 296 92
vertex 249 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 214 89
vertex 290 214 89
vertex 290 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 214 89
vertex 290 214 92
vertex 249 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 296 89
vertex 249 296 92
vertex 290 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 296 89
vertex 290 296 92
vertex 290 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 214 89
vertex 249 214 92
vertex 249 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 214 89
vertex 249 296 92
vertex 249 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 214 89
vertex 290 296 89
vertex 290 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 214 89
vertex 290 296 92
vertex 290 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 214 89
vertex 290 296 89
vertex 331 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 214 89
vertex 331 296 89
vertex 331 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 214 92
vertex 331 214 92
vertex 331 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 214 92
vertex 331 296 92
vertex 290 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 214 89
vertex 331 214 89
vertex 331 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 214 89
vertex 331 214 92
vertex 290 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 296 89
vertex 290 296 92
vertex 331 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 296 89
vertex 331 296 92
vertex 331 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 214 89
vertex 290 214 92
vertex 290 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 214 89
vertex 290 296 92
vertex 290 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 214 89
vertex 331 296 89
vertex 331 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 214 89
vertex 331 296 92
vertex 331 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 214 89
vertex 331 296 89
vertex 372 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 214 89
vertex 372 296 89
vertex 372 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 214 92
vertex 372 214 92
vertex 372 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 214 92
vertex 372 296 92
vertex 331 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 214 89
vertex 372 214 89
vertex 372 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 214 89
vertex 372 214 92
vertex 331 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 296 89
vertex 331 296 92
vertex 372 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 296 89
vertex 372 296 92
vertex 372 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 214 89
vertex 331 214 92
vertex 331 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 214 89
vertex 331 296 92
vertex 331 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 214 89
vertex 372 296 89
vertex 372 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 214 89
vertex 372 296 92
vertex 372 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 214 89
vertex 372 296 89
vertex 413 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 214 89
vertex 413 296 89
vertex 413 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 214 92
vertex 413 214 92
vertex 413 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 214 92
vertex 413 296 92
vertex 372 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 214 89
vertex 413 214 89
vertex 413 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 214 89
vertex 413 214 92
vertex 372 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 296 89
vertex 372 296 92
vertex 413 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 296 89
vertex 413 296 92
vertex 413 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 214 89
vertex 372 214 92
vertex 372 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 214 89
vertex 372 296 92
vertex 372 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 214 89
vertex 413 296 89
vertex 413 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 214 89
vertex 413 296 92
vertex 413 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 214 89
vertex 413 296 89
vertex 454 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 214 89
vertex 454 296 89
vertex 454 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 214 92
vertex 454 214 92
vertex 454 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 214 92
vertex 454 296 92
vertex 413 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 214 89
vertex 454 214 89
vertex 454 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 214 89
vertex 454 214 92
vertex 413 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 296 89
vertex 413 296 92
vertex 454 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 296 89
vertex 454 296 92
vertex 454 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 214 89
vertex 413 214 92
vertex 413 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 214 89
vertex 413 296 92
vertex 413 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 214 89
vertex 454 296 89
vertex 454 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 214 89
vertex 454 296 92
vertex 454 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 214 89
vertex 454 296 89
vertex 495 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 214 89
vertex 495 296 89
vertex 495 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 214 92
vertex 495 214 92
vertex 495 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 214 92
vertex 495 296 92
vertex 454 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 214 89
vertex 495 214 89
vertex 495 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 214 89
vertex 495 214 92
vertex 454 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 296 89
vertex 454 296 92
vertex 495 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 296 89
vertex 495 296 92
vertex 495 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 214 89
vertex 454 214 92
vertex 454 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 214 89
vertex 454 296 92
vertex 454 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 214 89
vertex 495 296 89
vertex 495 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 214 89
vertex 495 296 92
vertex 495 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 214 89
vertex 495 296 89
vertex 536 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 214 89
vertex 536 296 89
vertex 536 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 214 92
vertex 536 214 92
vertex 536 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 214 92
vertex 536 296 92
vertex 495 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 214 89
vertex 536 214 89
vertex 536 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 214 89
vertex 536 214 92
vertex 495 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 296 89
vertex 495 296 92
vertex 536 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 296 89
vertex 536 296 92
vertex 536 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 214 89
vertex 495 214 92
vertex 495 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 214 89
vertex 495 296 92
vertex 495 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 214 89
vertex 536 296 89
vertex 536 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 214 89
vertex 536 296 92
vertex 536 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 214 89
vertex 536 296 89
vertex 577 296 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 214 89
vertex 577 296 89
vertex 577 214 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 214 92
vertex 577 214 92
vertex 577 296 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 214 92
vertex 577 296 92
vertex 536 296 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 214 89
vertex 577 214 89
vertex 577 214 92
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 214 89
vertex 577 214 92
vertex 536 214 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 296 89
vertex 536 296 92
vertex 577 296 92
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 296 89
vertex 577 296 92
vertex 577 296 89
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 214 89
vertex 536 214 92
vertex 536 296 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 214 89
vertex 536 296 92
vertex 536 296 89
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 214 89
vertex 577 296 89
vertex 577 296 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 214 89
vertex 577 296 92
vertex 577 214 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 4 136
vertex 3 86 136
vertex 44 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 4 136
vertex 44 86 136
vertex 44 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 4 138
vertex 44 4 138
vertex 44 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 4 138
vertex 44 86 138
vertex 3 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 4 136
vertex 44 4 136
vertex 44 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 4 136
vertex 44 4 138
vertex 3 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 86 136
vertex 3 86 138
vertex 44 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 86 136
vertex 44 86 138
vertex 44 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 4 136
vertex 3 4 138
vertex 3 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 4 136
vertex 3 86 138
vertex 3 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 4 136
vertex 44 86 136
vertex 44 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 4 136
vertex 44 86 138
vertex 44 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 4 136
vertex 44 86 136
vertex 85 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 4 136
vertex 85 86 136
vertex 85 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 4 138
vertex 85 4 138
vertex 85 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 4 138
vertex 85 86 138
vertex 44 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 4 136
vertex 85 4 136
vertex 85 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 4 136
vertex 85 4 138
vertex 44 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 86 136
vertex 44 86 138
vertex 85 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 86 136
vertex 85 86 138
vertex 85 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 4 136
vertex 44 4 138
vertex 44 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 4 136
vertex 44 86 138
vertex 44 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 4 136
vertex 85 86 136
vertex 85 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 4 136
vertex 85 86 138
vertex 85 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 4 136
vertex 85 86 136
vertex 126 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 4 136
vertex 126 86 136
vertex 126 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 4 138
vertex 126 4 138
vertex 126 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 4 138
vertex 126 86 138
vertex 85 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 4 136
vertex 126 4 136
vertex 126 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 4 136
vertex 126 4 138
vertex 85 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 86 136
vertex 85 86 138
vertex 126 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 86 136
vertex 126 86 138
vertex 126 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 4 136
vertex 85 4 138
vertex 85 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 4 136
vertex 85 86 138
vertex 85 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 4 136
vertex 126 86 136
vertex 126 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 4 136
vertex 126 86 138
vertex 126 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 4 136
vertex 126 86 136
vertex 167 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 4 136
vertex 167 86 136
vertex 167 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 4 138
vertex 167 4 138
vertex 167 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 4 138
vertex 167 86 138
vertex 126 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 4 136
vertex 167 4 136
vertex 167 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 4 136
vertex 167 4 138
vertex 126 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 86 136
vertex 126 86 138
vertex 167 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 86 136
vertex 167 86 138
vertex 167 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 4 136
vertex 126 4 138
vertex 126 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 4 136
vertex 126 86 138
vertex 126 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 4 136
vertex 167 86 136
vertex 167 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 4 136
vertex 167 86 138
vertex 167 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 4 136
vertex 167 86 136
vertex 208 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 4 136
vertex 208 86 136
vertex 208 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 4 138
vertex 208 4 138
vertex 208 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 4 138
vertex 208 86 138
vertex 167 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 4 136
vertex 208 4 136
vertex 208 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 4 136
vertex 208 4 138
vertex 167 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 86 136
vertex 167 86 138
vertex 208 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 86 136
vertex 208 86 138
vertex 208 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 4 136
vertex 167 4 138
vertex 167 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 4 136
vertex 167 86 138
vertex 167 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 4 136
vertex 208 86 136
vertex 208 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 4 136
vertex 208 86 138
vertex 208 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 4 136
vertex 208 86 136
vertex 249 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 4 136
vertex 249 86 136
vertex 249 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 4 138
vertex 249 4 138
vertex 249 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 4 138
vertex 249 86 138
vertex 208 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 4 136
vertex 249 4 136
vertex 249 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 4 136
vertex 249 4 138
vertex 208 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 86 136
vertex 208 86 138
vertex 249 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 86 136
vertex 249 86 138
vertex 249 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 4 136
vertex 208 4 138
vertex 208 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 4 136
vertex 208 86 138
vertex 208 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 4 136
vertex 249 86 136
vertex 249 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 4 136
vertex 249 86 138
vertex 249 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 4 136
vertex 249 86 136
vertex 290 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 4 136
vertex 290 86 136
vertex 290 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 4 138
vertex 290 4 138
vertex 290 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 4 138
vertex 290 86 138
vertex 249 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 4 136
vertex 290 4 136
vertex 290 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 4 136
vertex 290 4 138
vertex 249 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 86 136
vertex 249 86 138
vertex 290 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 86 136
vertex 290 86 138
vertex 290 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 4 136
vertex 249 4 138
vertex 249 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 4 136
vertex 249 86 138
vertex 249 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 4 136
vertex 290 86 136
vertex 290 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 4 136
vertex 290 86 138
vertex 290 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 4 136
vertex 290 86 136
vertex 331 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 4 136
vertex 331 86 136
vertex 331 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 4 138
vertex 331 4 138
vertex 331 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 4 138
vertex 331 86 138
vertex 290 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 4 136
vertex 331 4 136
vertex 331 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 4 136
vertex 331 4 138
vertex 290 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 86 136
vertex 290 86 138
vertex 331 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 86 136
vertex 331 86 138
vertex 331 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 4 136
vertex 290 4 138
vertex 290 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 4 136
vertex 290 86 138
vertex 290 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 4 136
vertex 331 86 136
vertex 331 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 4 136
vertex 331 86 138
vertex 331 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 4 136
vertex 331 86 136
vertex 372 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 4 136
vertex 372 86 136
vertex 372 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 4 138
vertex 372 4 138
vertex 372 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 4 138
vertex 372 86 138
vertex 331 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 4 136
vertex 372 4 136
vertex 372 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 4 136
vertex 372 4 138
vertex 331 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 86 136
vertex 331 86 138
vertex 372 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 86 136
vertex 372 86 138
vertex 372 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 4 136
vertex 331 4 138
vertex 331 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 4 136
vertex 331 86 138
vertex 331 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 4 136
vertex 372 86 136
vertex 372 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 4 136
vertex 372 86 138
vertex 372 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 4 136
vertex 372 86 136
vertex 413 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 4 136
vertex 413 86 136
vertex 413 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 4 138
vertex 413 4 138
vertex 413 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 4 138
vertex 413 86 138
vertex 372 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 4 136
vertex 413 4 136
vertex 413 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 4 136
vertex 413 4 138
vertex 372 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 86 136
vertex 372 86 138
vertex 413 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 86 136
vertex 413 86 138
vertex 413 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 4 136
vertex 372 4 138
vertex 372 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 4 136
vertex 372 86 138
vertex 372 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 4 136
vertex 413 86 136
vertex 413 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 4 136
vertex 413 86 138
vertex 413 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 4 136
vertex 413 86 136
vertex 454 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 4 136
vertex 454 86 136
vertex 454 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 4 138
vertex 454 4 138
vertex 454 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 4 138
vertex 454 86 138
vertex 413 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 4 136
vertex 454 4 136
vertex 454 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 4 136
vertex 454 4 138
vertex 413 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 86 136
vertex 413 86 138
vertex 454 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 86 136
vertex 454 86 138
vertex 454 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 4 136
vertex 413 4 138
vertex 413 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 4 136
vertex 413 86 138
vertex 413 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 4 136
vertex 454 86 136
vertex 454 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 4 136
vertex 454 86 138
vertex 454 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 4 136
vertex 454 86 136
vertex 495 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 4 136
vertex 495 86 136
vertex 495 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 4 138
vertex 495 4 138
vertex 495 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 4 138
vertex 495 86 138
vertex 454 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 4 136
vertex 495 4 136
vertex 495 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 4 136
vertex 495 4 138
vertex 454 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 86 136
vertex 454 86 138
vertex 495 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 86 136
vertex 495 86 138
vertex 495 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 4 136
vertex 454 4 138
vertex 454 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 4 136
vertex 454 86 138
vertex 454 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 4 136
vertex 495 86 136
vertex 495 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 4 136
vertex 495 86 138
vertex 495 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 4 136
vertex 495 86 136
vertex 536 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 4 136
vertex 536 86 136
vertex 536 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 4 138
vertex 536 4 138
vertex 536 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 4 138
vertex 536 86 138
vertex 495 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 4 136
vertex 536 4 136
vertex 536 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 4 136
vertex 536 4 138
vertex 495 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 86 136
vertex 495 86 138
vertex 536 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 86 136
vertex 536 86 138
vertex 536 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 4 136
vertex 495 4 138
vertex 495 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 4 136
vertex 495 86 138
vertex 495 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 4 136
vertex 536 86 136
vertex 536 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 4 136
vertex 536 86 138
vertex 536 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 4 136
vertex 536 86 136
vertex 577 86 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 4 136
vertex 577 86 136
vertex 577 4 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 4 138
vertex 577 4 138
vertex 577 86 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 4 138
vertex 577 86 138
vertex 536 86 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 4 136
vertex 577 4 136
vertex 577 4 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 4 136
vertex 577 4 138
vertex 536 4 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 86 136
vertex 536 86 138
vertex 577 86 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 86 136
vertex 577 86 138
vertex 577 86 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 4 136
vertex 536 4 138
vertex 536 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 4 136
vertex 536 86 138
vertex 536 86 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 4 136
vertex 577 86 136
vertex 577 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 4 136
vertex 577 86 138
vertex 577 4 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 136
vertex 3 296 136
vertex 44 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 136
vertex 44 296 136
vertex 44 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 138
vertex 44 214 138
vertex 44 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 138
vertex 44 296 138
vertex 3 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 136
vertex 44 214 136
vertex 44 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 136
vertex 44 214 138
vertex 3 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 136
vertex 3 296 138
vertex 44 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 136
vertex 44 296 138
vertex 44 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 136
vertex 3 214 138
vertex 3 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 136
vertex 3 296 138
vertex 3 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 136
vertex 44 296 136
vertex 44 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 136
vertex 44 296 138
vertex 44 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 214 136
vertex 44 296 136
vertex 85 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 214 136
vertex 85 296 136
vertex 85 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 214 138
vertex 85 214 138
vertex 85 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 214 138
vertex 85 296 138
vertex 44 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 214 136
vertex 85 214 136
vertex 85 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 214 136
vertex 85 214 138
vertex 44 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 296 136
vertex 44 296 138
vertex 85 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 296 136
vertex 85 296 138
vertex 85 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 214 136
vertex 44 214 138
vertex 44 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 214 136
vertex 44 296 138
vertex 44 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 214 136
vertex 85 296 136
vertex 85 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 214 136
vertex 85 296 138
vertex 85 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 214 136
vertex 85 296 136
vertex 126 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 214 136
vertex 126 296 136
vertex 126 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 214 138
vertex 126 214 138
vertex 126 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 214 138
vertex 126 296 138
vertex 85 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 214 136
vertex 126 214 136
vertex 126 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 214 136
vertex 126 214 138
vertex 85 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 296 136
vertex 85 296 138
vertex 126 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 296 136
vertex 126 296 138
vertex 126 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 214 136
vertex 85 214 138
vertex 85 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 214 136
vertex 85 296 138
vertex 85 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 214 136
vertex 126 296 136
vertex 126 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 214 136
vertex 126 296 138
vertex 126 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 214 136
vertex 126 296 136
vertex 167 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 214 136
vertex 167 296 136
vertex 167 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 214 138
vertex 167 214 138
vertex 167 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 214 138
vertex 167 296 138
vertex 126 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 214 136
vertex 167 214 136
vertex 167 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 214 136
vertex 167 214 138
vertex 126 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 296 136
vertex 126 296 138
vertex 167 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 296 136
vertex 167 296 138
vertex 167 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 214 136
vertex 126 214 138
vertex 126 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 214 136
vertex 126 296 138
vertex 126 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 214 136
vertex 167 296 136
vertex 167 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 214 136
vertex 167 296 138
vertex 167 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 214 136
vertex 167 296 136
vertex 208 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 214 136
vertex 208 296 136
vertex 208 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 214 138
vertex 208 214 138
vertex 208 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 214 138
vertex 208 296 138
vertex 167 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 214 136
vertex 208 214 136
vertex 208 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 214 136
vertex 208 214 138
vertex 167 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 296 136
vertex 167 296 138
vertex 208 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 296 136
vertex 208 296 138
vertex 208 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 214 136
vertex 167 214 138
vertex 167 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 214 136
vertex 167 296 138
vertex 167 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 214 136
vertex 208 296 136
vertex 208 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 214 136
vertex 208 296 138
vertex 208 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 214 136
vertex 208 296 136
vertex 249 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 214 136
vertex 249 296 136
vertex 249 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 214 138
vertex 249 214 138
vertex 249 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 214 138
vertex 249 296 138
vertex 208 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 214 136
vertex 249 214 136
vertex 249 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 214 136
vertex 249 214 138
vertex 208 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 296 136
vertex 208 296 138
vertex 249 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 296 136
vertex 249 296 138
vertex 249 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 214 136
vertex 208 214 138
vertex 208 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 214 136
vertex 208 296 138
vertex 208 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 214 136
vertex 249 296 136
vertex 249 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 214 136
vertex 249 296 138
vertex 249 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 214 136
vertex 249 296 136
vertex 290 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 214 136
vertex 290 296 136
vertex 290 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 214 138
vertex 290 214 138
vertex 290 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 214 138
vertex 290 296 138
vertex 249 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 214 136
vertex 290 214 136
vertex 290 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 214 136
vertex 290 214 138
vertex 249 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 296 136
vertex 249 296 138
vertex 290 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 296 136
vertex 290 296 138
vertex 290 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 214 136
vertex 249 214 138
vertex 249 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 214 136
vertex 249 296 138
vertex 249 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 214 136
vertex 290 296 136
vertex 290 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 214 136
vertex 290 296 138
vertex 290 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 214 136
vertex 290 296 136
vertex 331 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 214 136
vertex 331 296 136
vertex 331 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 214 138
vertex 331 214 138
vertex 331 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 214 138
vertex 331 296 138
vertex 290 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 214 136
vertex 331 214 136
vertex 331 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 214 136
vertex 331 214 138
vertex 290 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 296 136
vertex 290 296 138
vertex 331 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 296 136
vertex 331 296 138
vertex 331 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 214 136
vertex 290 214 138
vertex 290 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 214 136
vertex 290 296 138
vertex 290 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 214 136
vertex 331 296 136
vertex 331 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 214 136
vertex 331 296 138
vertex 331 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 214 136
vertex 331 296 136
vertex 372 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 214 136
vertex 372 296 136
vertex 372 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 214 138
vertex 372 214 138
vertex 372 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 214 138
vertex 372 296 138
vertex 331 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 214 136
vertex 372 214 136
vertex 372 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 214 136
vertex 372 214 138
vertex 331 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 296 136
vertex 331 296 138
vertex 372 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 296 136
vertex 372 296 138
vertex 372 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 214 136
vertex 331 214 138
vertex 331 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 214 136
vertex 331 296 138
vertex 331 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 214 136
vertex 372 296 136
vertex 372 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 214 136
vertex 372 296 138
vertex 372 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 214 136
vertex 372 296 136
vertex 413 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 214 136
vertex 413 296 136
vertex 413 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 214 138
vertex 413 214 138
vertex 413 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 214 138
vertex 413 296 138
vertex 372 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 214 136
vertex 413 214 136
vertex 413 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 214 136
vertex 413 214 138
vertex 372 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 296 136
vertex 372 296 138
vertex 413 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 296 136
vertex 413 296 138
vertex 413 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 214 136
vertex 372 214 138
vertex 372 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 214 136
vertex 372 296 138
vertex 372 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 214 136
vertex 413 296 136
vertex 413 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 214 136
vertex 413 296 138
vertex 413 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 214 136
vertex 413 296 136
vertex 454 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 214 136
vertex 454 296 136
vertex 454 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 214 138
vertex 454 214 138
vertex 454 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 214 138
vertex 454 296 138
vertex 413 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 214 136
vertex 454 214 136
vertex 454 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 214 136
vertex 454 214 138
vertex 413 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 296 136
vertex 413 296 138
vertex 454 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 296 136
vertex 454 296 138
vertex 454 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 214 136
vertex 413 214 138
vertex 413 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 214 136
vertex 413 296 138
vertex 413 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 214 136
vertex 454 296 136
vertex 454 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 214 136
vertex 454 296 138
vertex 454 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 214 136
vertex 454 296 136
vertex 495 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 214 136
vertex 495 296 136
vertex 495 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 214 138
vertex 495 214 138
vertex 495 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 214 138
vertex 495 296 138
vertex 454 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 214 136
vertex 495 214 136
vertex 495 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 214 136
vertex 495 214 138
vertex 454 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 296 136
vertex 454 296 138
vertex 495 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 296 136
vertex 495 296 138
vertex 495 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 214 136
vertex 454 214 138
vertex 454 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 214 136
vertex 454 296 138
vertex 454 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 214 136
vertex 495 296 136
vertex 495 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 214 136
vertex 495 296 138
vertex 495 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 214 136
vertex 495 296 136
vertex 536 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 214 136
vertex 536 296 136
vertex 536 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 214 138
vertex 536 214 138
vertex 536 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 214 138
vertex 536 296 138
vertex 495 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 214 136
vertex 536 214 136
vertex 536 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 214 136
vertex 536 214 138
vertex 495 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 296 136
vertex 495 296 138
vertex 536 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 296 136
vertex 536 296 138
vertex 536 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 214 136
vertex 495 214 138
vertex 495 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 214 136
vertex 495 296 138
vertex 495 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 214 136
vertex 536 296 136
vertex 536 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 214 136
vertex 536 296 138
vertex 536 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 214 136
vertex 536 296 136
vertex 577 296 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 214 136
vertex 577 296 136
vertex 577 214 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 214 138
vertex 577 214 138
vertex 577 296 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 214 138
vertex 577 296 138
vertex 536 296 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 214 136
vertex 577 214 136
vertex 577 214 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 214 136
vertex 577 214 138
vertex 536 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 296 136
vertex 536 296 138
vertex 577 296 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 296 136
vertex 577 296 138
vertex 577 296 136
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 214 136
vertex 536 214 138
vertex 536 296 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 214 136
vertex 536 296 138
vertex 536 296 136
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 214 136
vertex 577 296 136
vertex 577 296 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 214 136
vertex 577 296 138
vertex 577 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 228 4 183
vertex 228 86 183
vertex 269 86 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 228 4 183
vertex 269 86 183
vertex 269 4 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 228 4 185
vertex 269 4 185
vertex 269 86 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 228 4 185
vertex 269 86 185
vertex 228 86 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 228 4 183
vertex 269 4 183
vertex 269 4 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 228 4 183
vertex 269 4 185
vertex 228 4 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 228 86 183
vertex 228 86 185
vertex 269 86 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 228 86 183
vertex 269 86 185
vertex 269 86 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 228 4 183
vertex 228 4 185
vertex 228 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 228 4 183
vertex 228 86 185
vertex 228 86 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 269 4 183
vertex 269 86 183
vertex 269 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 269 4 183
vertex 269 86 185
vertex 269 4 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 269 4 183
vertex 269 86 183
vertex 310 86 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 269 4 183
vertex 310 86 183
vertex 310 4 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 269 4 185
vertex 310 4 185
vertex 310 86 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 269 4 185
vertex 310 86 185
vertex 269 86 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 269 4 183
vertex 310 4 183
vertex 310 4 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 269 4 183
vertex 310 4 185
vertex 269 4 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 269 86 183
vertex 269 86 185
vertex 310 86 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 269 86 183
vertex 310 86 185
vertex 310 86 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 269 4 183
vertex 269 4 185
vertex 269 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 269 4 183
vertex 269 86 185
vertex 269 86 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 310 4 183
vertex 310 86 183
vertex 310 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 310 4 183
vertex 310 86 185
vertex 310 4 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 310 4 183
vertex 310 86 183
vertex 351 86 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 310 4 183
vertex 351 86 183
vertex 351 4 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 310 4 185
vertex 351 4 185
vertex 351 86 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 310 4 185
vertex 351 86 185
vertex 310 86 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 310 4 183
vertex 351 4 183
vertex 351 4 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 310 4 183
vertex 351 4 185
vertex 310 4 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 310 86 183
vertex 310 86 185
vertex 351 86 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 310 86 183
vertex 351 86 185
vertex 351 86 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 310 4 183
vertex 310 4 185
vertex 310 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 310 4 183
vertex 310 86 185
vertex 310 86 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 351 4 183
vertex 351 86 183
vertex 351 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 351 4 183
vertex 351 86 185
vertex 351 4 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 351 4 183
vertex 351 86 183
vertex 392 86 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 351 4 183
vertex 392 86 183
vertex 392 4 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 351 4 185
vertex 392 4 185
vertex 392 86 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 351 4 185
vertex 392 86 185
vertex 351 86 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 351 4 183
vertex 392 4 183
vertex 392 4 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 351 4 183
vertex 392 4 185
vertex 351 4 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 351 86 183
vertex 351 86 185
vertex 392 86 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 351 86 183
vertex 392 86 185
vertex 392 86 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 351 4 183
vertex 351 4 185
vertex 351 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 351 4 183
vertex 351 86 185
vertex 351 86 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 392 4 183
vertex 392 86 183
vertex 392 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 392 4 183
vertex 392 86 185
vertex 392 4 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 392 4 183
vertex 392 86 183
vertex 433 86 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 392 4 183
vertex 433 86 183
vertex 433 4 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 392 4 185
vertex 433 4 185
vertex 433 86 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 392 4 185
vertex 433 86 185
vertex 392 86 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 392 4 183
vertex 433 4 183
vertex 433 4 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 392 4 183
vertex 433 4 185
vertex 392 4 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 392 86 183
vertex 392 86 185
vertex 433 86 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 392 86 183
vertex 433 86 185
vertex 433 86 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 392 4 183
vertex 392 4 185
vertex 392 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 392 4 183
vertex 392 86 185
vertex 392 86 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 433 4 183
vertex 433 86 183
vertex 433 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 433 4 183
vertex 433 86 185
vertex 433 4 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 433 4 183
vertex 433 86 183
vertex 474 86 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 433 4 183
vertex 474 86 183
vertex 474 4 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 433 4 185
vertex 474 4 185
vertex 474 86 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 433 4 185
vertex 474 86 185
vertex 433 86 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 433 4 183
vertex 474 4 183
vertex 474 4 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 433 4 183
vertex 474 4 185
vertex 433 4 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 433 86 183
vertex 433 86 185
vertex 474 86 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 433 86 183
vertex 474 86 185
vertex 474 86 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 433 4 183
vertex 433 4 185
vertex 433 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 433 4 183
vertex 433 86 185
vertex 433 86 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 474 4 183
vertex 474 86 183
vertex 474 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 474 4 183
vertex 474 86 185
vertex 474 4 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 474 4 183
vertex 474 86 183
vertex 515 86 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 474 4 183
vertex 515 86 183
vertex 515 4 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 474 4 185
vertex 515 4 185
vertex 515 86 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 474 4 185
vertex 515 86 185
vertex 474 86 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 474 4 183
vertex 515 4 183
vertex 515 4 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 474 4 183
vertex 515 4 185
vertex 474 4 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 474 86 183
vertex 474 86 185
vertex 515 86 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 474 86 183
vertex 515 86 185
vertex 515 86 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 474 4 183
vertex 474 4 185
vertex 474 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 474 4 183
vertex 474 86 185
vertex 474 86 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 515 4 183
vertex 515 86 183
vertex 515 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 515 4 183
vertex 515 86 185
vertex 515 4 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 515 4 183
vertex 515 86 183
vertex 556 86 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 515 4 183
vertex 556 86 183
vertex 556 4 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 515 4 185
vertex 556 4 185
vertex 556 86 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 515 4 185
vertex 556 86 185
vertex 515 86 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 515 4 183
vertex 556 4 183
vertex 556 4 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 515 4 183
vertex 556 4 185
vertex 515 4 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 515 86 183
vertex 515 86 185
vertex 556 86 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 515 86 183
vertex 556 86 185
vertex 556 86 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 515 4 183
vertex 515 4 185
vertex 515 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 515 4 183
vertex 515 86 185
vertex 515 86 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 556 4 183
vertex 556 86 183
vertex 556 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 556 4 183
vertex 556 86 185
vertex 556 4 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 183
vertex 3 296 183
vertex 44 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 183
vertex 44 296 183
vertex 44 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 185
vertex 44 214 185
vertex 44 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 185
vertex 44 296 185
vertex 3 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 183
vertex 44 214 183
vertex 44 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 183
vertex 44 214 185
vertex 3 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 183
vertex 3 296 185
vertex 44 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 183
vertex 44 296 185
vertex 44 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 183
vertex 3 214 185
vertex 3 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 183
vertex 3 296 185
vertex 3 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 183
vertex 44 296 183
vertex 44 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 183
vertex 44 296 185
vertex 44 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 214 183
vertex 44 296 183
vertex 85 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 214 183
vertex 85 296 183
vertex 85 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 214 185
vertex 85 214 185
vertex 85 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 214 185
vertex 85 296 185
vertex 44 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 214 183
vertex 85 214 183
vertex 85 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 214 183
vertex 85 214 185
vertex 44 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 296 183
vertex 44 296 185
vertex 85 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 296 183
vertex 85 296 185
vertex 85 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 214 183
vertex 44 214 185
vertex 44 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 214 183
vertex 44 296 185
vertex 44 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 214 183
vertex 85 296 183
vertex 85 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 214 183
vertex 85 296 185
vertex 85 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 214 183
vertex 85 296 183
vertex 126 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 214 183
vertex 126 296 183
vertex 126 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 214 185
vertex 126 214 185
vertex 126 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 214 185
vertex 126 296 185
vertex 85 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 214 183
vertex 126 214 183
vertex 126 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 214 183
vertex 126 214 185
vertex 85 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 296 183
vertex 85 296 185
vertex 126 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 296 183
vertex 126 296 185
vertex 126 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 214 183
vertex 85 214 185
vertex 85 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 214 183
vertex 85 296 185
vertex 85 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 214 183
vertex 126 296 183
vertex 126 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 214 183
vertex 126 296 185
vertex 126 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 214 183
vertex 126 296 183
vertex 167 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 214 183
vertex 167 296 183
vertex 167 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 214 185
vertex 167 214 185
vertex 167 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 214 185
vertex 167 296 185
vertex 126 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 214 183
vertex 167 214 183
vertex 167 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 214 183
vertex 167 214 185
vertex 126 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 296 183
vertex 126 296 185
vertex 167 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 296 183
vertex 167 296 185
vertex 167 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 214 183
vertex 126 214 185
vertex 126 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 214 183
vertex 126 296 185
vertex 126 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 214 183
vertex 167 296 183
vertex 167 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 214 183
vertex 167 296 185
vertex 167 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 214 183
vertex 167 296 183
vertex 208 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 214 183
vertex 208 296 183
vertex 208 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 214 185
vertex 208 214 185
vertex 208 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 214 185
vertex 208 296 185
vertex 167 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 214 183
vertex 208 214 183
vertex 208 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 214 183
vertex 208 214 185
vertex 167 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 296 183
vertex 167 296 185
vertex 208 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 296 183
vertex 208 296 185
vertex 208 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 214 183
vertex 167 214 185
vertex 167 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 214 183
vertex 167 296 185
vertex 167 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 214 183
vertex 208 296 183
vertex 208 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 214 183
vertex 208 296 185
vertex 208 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 214 183
vertex 208 296 183
vertex 249 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 214 183
vertex 249 296 183
vertex 249 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 214 185
vertex 249 214 185
vertex 249 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 214 185
vertex 249 296 185
vertex 208 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 214 183
vertex 249 214 183
vertex 249 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 214 183
vertex 249 214 185
vertex 208 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 296 183
vertex 208 296 185
vertex 249 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 296 183
vertex 249 296 185
vertex 249 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 214 183
vertex 208 214 185
vertex 208 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 214 183
vertex 208 296 185
vertex 208 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 214 183
vertex 249 296 183
vertex 249 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 214 183
vertex 249 296 185
vertex 249 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 214 183
vertex 249 296 183
vertex 290 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 214 183
vertex 290 296 183
vertex 290 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 214 185
vertex 290 214 185
vertex 290 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 214 185
vertex 290 296 185
vertex 249 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 214 183
vertex 290 214 183
vertex 290 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 214 183
vertex 290 214 185
vertex 249 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 296 183
vertex 249 296 185
vertex 290 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 296 183
vertex 290 296 185
vertex 290 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 214 183
vertex 249 214 185
vertex 249 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 214 183
vertex 249 296 185
vertex 249 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 214 183
vertex 290 296 183
vertex 290 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 214 183
vertex 290 296 185
vertex 290 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 214 183
vertex 290 296 183
vertex 331 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 214 183
vertex 331 296 183
vertex 331 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 214 185
vertex 331 214 185
vertex 331 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 214 185
vertex 331 296 185
vertex 290 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 214 183
vertex 331 214 183
vertex 331 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 214 183
vertex 331 214 185
vertex 290 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 296 183
vertex 290 296 185
vertex 331 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 296 183
vertex 331 296 185
vertex 331 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 214 183
vertex 290 214 185
vertex 290 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 214 183
vertex 290 296 185
vertex 290 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 214 183
vertex 331 296 183
vertex 331 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 214 183
vertex 331 296 185
vertex 331 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 214 183
vertex 331 296 183
vertex 372 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 214 183
vertex 372 296 183
vertex 372 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 214 185
vertex 372 214 185
vertex 372 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 214 185
vertex 372 296 185
vertex 331 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 214 183
vertex 372 214 183
vertex 372 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 214 183
vertex 372 214 185
vertex 331 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 296 183
vertex 331 296 185
vertex 372 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 296 183
vertex 372 296 185
vertex 372 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 214 183
vertex 331 214 185
vertex 331 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 214 183
vertex 331 296 185
vertex 331 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 214 183
vertex 372 296 183
vertex 372 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 214 183
vertex 372 296 185
vertex 372 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 214 183
vertex 372 296 183
vertex 413 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 214 183
vertex 413 296 183
vertex 413 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 214 185
vertex 413 214 185
vertex 413 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 214 185
vertex 413 296 185
vertex 372 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 214 183
vertex 413 214 183
vertex 413 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 214 183
vertex 413 214 185
vertex 372 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 296 183
vertex 372 296 185
vertex 413 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 296 183
vertex 413 296 185
vertex 413 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 214 183
vertex 372 214 185
vertex 372 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 214 183
vertex 372 296 185
vertex 372 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 214 183
vertex 413 296 183
vertex 413 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 214 183
vertex 413 296 185
vertex 413 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 214 183
vertex 413 296 183
vertex 454 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 214 183
vertex 454 296 183
vertex 454 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 214 185
vertex 454 214 185
vertex 454 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 214 185
vertex 454 296 185
vertex 413 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 214 183
vertex 454 214 183
vertex 454 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 214 183
vertex 454 214 185
vertex 413 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 296 183
vertex 413 296 185
vertex 454 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 296 183
vertex 454 296 185
vertex 454 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 214 183
vertex 413 214 185
vertex 413 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 214 183
vertex 413 296 185
vertex 413 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 214 183
vertex 454 296 183
vertex 454 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 214 183
vertex 454 296 185
vertex 454 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 214 183
vertex 454 296 183
vertex 495 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 214 183
vertex 495 296 183
vertex 495 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 214 185
vertex 495 214 185
vertex 495 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 214 185
vertex 495 296 185
vertex 454 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 214 183
vertex 495 214 183
vertex 495 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 214 183
vertex 495 214 185
vertex 454 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 296 183
vertex 454 296 185
vertex 495 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 296 183
vertex 495 296 185
vertex 495 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 214 183
vertex 454 214 185
vertex 454 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 214 183
vertex 454 296 185
vertex 454 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 214 183
vertex 495 296 183
vertex 495 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 214 183
vertex 495 296 185
vertex 495 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 214 183
vertex 495 296 183
vertex 536 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 214 183
vertex 536 296 183
vertex 536 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 214 185
vertex 536 214 185
vertex 536 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 214 185
vertex 536 296 185
vertex 495 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 214 183
vertex 536 214 183
vertex 536 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 214 183
vertex 536 214 185
vertex 495 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 296 183
vertex 495 296 185
vertex 536 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 296 183
vertex 536 296 185
vertex 536 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 214 183
vertex 495 214 185
vertex 495 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 214 183
vertex 495 296 185
vertex 495 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 214 183
vertex 536 296 183
vertex 536 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 214 183
vertex 536 296 185
vertex 536 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 214 183
vertex 536 296 183
vertex 577 296 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 214 183
vertex 577 296 183
vertex 577 214 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 214 185
vertex 577 214 185
vertex 577 296 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 214 185
vertex 577 296 185
vertex 536 296 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 214 183
vertex 577 214 183
vertex 577 214 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 214 183
vertex 577 214 185
vertex 536 214 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 296 183
vertex 536 296 185
vertex 577 296 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 296 183
vertex 577 296 185
vertex 577 296 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 214 183
vertex 536 214 185
vertex 536 296 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 214 183
vertex 536 296 185
vertex 536 296 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 214 183
vertex 577 296 183
vertex 577 296 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 214 183
vertex 577 296 185
vertex 577 214 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 228 4 230
vertex 228 86 230
vertex 269 86 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 228 4 230
vertex 269 86 230
vertex 269 4 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 228 4 232
vertex 269 4 232
vertex 269 86 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 228 4 232
vertex 269 86 232
vertex 228 86 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 228 4 230
vertex 269 4 230
vertex 269 4 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 228 4 230
vertex 269 4 232
vertex 228 4 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 228 86 230
vertex 228 86 232
vertex 269 86 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 228 86 230
vertex 269 86 232
vertex 269 86 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 228 4 230
vertex 228 4 232
vertex 228 86 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 228 4 230
vertex 228 86 232
vertex 228 86 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 269 4 230
vertex 269 86 230
vertex 269 86 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 269 4 230
vertex 269 86 232
vertex 269 4 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 269 4 230
vertex 269 86 230
vertex 310 86 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 269 4 230
vertex 310 86 230
vertex 310 4 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 269 4 232
vertex 310 4 232
vertex 310 86 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 269 4 232
vertex 310 86 232
vertex 269 86 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 269 4 230
vertex 310 4 230
vertex 310 4 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 269 4 230
vertex 310 4 232
vertex 269 4 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 269 86 230
vertex 269 86 232
vertex 310 86 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 269 86 230
vertex 310 86 232
vertex 310 86 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 269 4 230
vertex 269 4 232
vertex 269 86 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 269 4 230
vertex 269 86 232
vertex 269 86 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 310 4 230
vertex 310 86 230
vertex 310 86 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 310 4 230
vertex 310 86 232
vertex 310 4 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 310 4 230
vertex 310 86 230
vertex 351 86 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 310 4 230
vertex 351 86 230
vertex 351 4 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 310 4 232
vertex 351 4 232
vertex 351 86 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 310 4 232
vertex 351 86 232
vertex 310 86 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 310 4 230
vertex 351 4 230
vertex 351 4 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 310 4 230
vertex 351 4 232
vertex 310 4 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 310 86 230
vertex 310 86 232
vertex 351 86 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 310 86 230
vertex 351 86 232
vertex 351 86 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 310 4 230
vertex 310 4 232
vertex 310 86 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 310 4 230
vertex 310 86 232
vertex 310 86 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 351 4 230
vertex 351 86 230
vertex 351 86 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 351 4 230
vertex 351 86 232
vertex 351 4 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 351 4 230
vertex 351 86 230
vertex 392 86 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 351 4 230
vertex 392 86 230
vertex 392 4 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 351 4 232
vertex 392 4 232
vertex 392 86 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 351 4 232
vertex 392 86 232
vertex 351 86 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 351 4 230
vertex 392 4 230
vertex 392 4 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 351 4 230
vertex 392 4 232
vertex 351 4 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 351 86 230
vertex 351 86 232
vertex 392 86 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 351 86 230
vertex 392 86 232
vertex 392 86 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 351 4 230
vertex 351 4 232
vertex 351 86 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 351 4 230
vertex 351 86 232
vertex 351 86 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 392 4 230
vertex 392 86 230
vertex 392 86 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 392 4 230
vertex 392 86 232
vertex 392 4 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 392 4 230
vertex 392 86 230
vertex 433 86 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 392 4 230
vertex 433 86 230
vertex 433 4 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 392 4 232
vertex 433 4 232
vertex 433 86 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 392 4 232
vertex 433 86 232
vertex 392 86 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 392 4 230
vertex 433 4 230
vertex 433 4 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 392 4 230
vertex 433 4 232
vertex 392 4 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 392 86 230
vertex 392 86 232
vertex 433 86 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 392 86 230
vertex 433 86 232
vertex 433 86 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 392 4 230
vertex 392 4 232
vertex 392 86 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 392 4 230
vertex 392 86 232
vertex 392 86 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 433 4 230
vertex 433 86 230
vertex 433 86 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 433 4 230
vertex 433 86 232
vertex 433 4 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 433 4 230
vertex 433 86 230
vertex 474 86 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 433 4 230
vertex 474 86 230
vertex 474 4 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 433 4 232
vertex 474 4 232
vertex 474 86 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 433 4 232
vertex 474 86 232
vertex 433 86 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 433 4 230
vertex 474 4 230
vertex 474 4 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 433 4 230
vertex 474 4 232
vertex 433 4 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 433 86 230
vertex 433 86 232
vertex 474 86 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 433 86 230
vertex 474 86 232
vertex 474 86 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 433 4 230
vertex 433 4 232
vertex 433 86 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 433 4 230
vertex 433 86 232
vertex 433 86 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 474 4 230
vertex 474 86 230
vertex 474 86 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 474 4 230
vertex 474 86 232
vertex 474 4 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 474 4 230
vertex 474 86 230
vertex 515 86 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 474 4 230
vertex 515 86 230
vertex 515 4 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 474 4 232
vertex 515 4 232
vertex 515 86 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 474 4 232
vertex 515 86 232
vertex 474 86 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 474 4 230
vertex 515 4 230
vertex 515 4 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 474 4 230
vertex 515 4 232
vertex 474 4 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 474 86 230
vertex 474 86 232
vertex 515 86 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 474 86 230
vertex 515 86 232
vertex 515 86 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 474 4 230
vertex 474 4 232
vertex 474 86 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 474 4 230
vertex 474 86 232
vertex 474 86 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 515 4 230
vertex 515 86 230
vertex 515 86 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 515 4 230
vertex 515 86 232
vertex 515 4 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 515 4 230
vertex 515 86 230
vertex 556 86 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 515 4 230
vertex 556 86 230
vertex 556 4 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 515 4 232
vertex 556 4 232
vertex 556 86 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 515 4 232
vertex 556 86 232
vertex 515 86 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 515 4 230
vertex 556 4 230
vertex 556 4 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 515 4 230
vertex 556 4 232
vertex 515 4 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 515 86 230
vertex 515 86 232
vertex 556 86 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 515 86 230
vertex 556 86 232
vertex 556 86 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 515 4 230
vertex 515 4 232
vertex 515 86 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 515 4 230
vertex 515 86 232
vertex 515 86 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 556 4 230
vertex 556 86 230
vertex 556 86 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 556 4 230
vertex 556 86 232
vertex 556 4 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 230
vertex 3 296 230
vertex 44 296 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 3 214 230
vertex 44 296 230
vertex 44 214 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 232
vertex 44 214 232
vertex 44 296 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 3 214 232
vertex 44 296 232
vertex 3 296 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 230
vertex 44 214 230
vertex 44 214 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 3 214 230
vertex 44 214 232
vertex 3 214 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 230
vertex 3 296 232
vertex 44 296 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 3 296 230
vertex 44 296 232
vertex 44 296 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 230
vertex 3 214 232
vertex 3 296 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 3 214 230
vertex 3 296 232
vertex 3 296 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 230
vertex 44 296 230
vertex 44 296 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 44 214 230
vertex 44 296 232
vertex 44 214 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 214 230
vertex 44 296 230
vertex 85 296 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 44 214 230
vertex 85 296 230
vertex 85 214 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 214 232
vertex 85 214 232
vertex 85 296 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 44 214 232
vertex 85 296 232
vertex 44 296 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 214 230
vertex 85 214 230
vertex 85 214 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 44 214 230
vertex 85 214 232
vertex 44 214 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 296 230
vertex 44 296 232
vertex 85 296 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 44 296 230
vertex 85 296 232
vertex 85 296 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 214 230
vertex 44 214 232
vertex 44 296 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 44 214 230
vertex 44 296 232
vertex 44 296 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 214 230
vertex 85 296 230
vertex 85 296 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 85 214 230
vertex 85 296 232
vertex 85 214 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 214 230
vertex 85 296 230
vertex 126 296 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 85 214 230
vertex 126 296 230
vertex 126 214 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 214 232
vertex 126 214 232
vertex 126 296 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 85 214 232
vertex 126 296 232
vertex 85 296 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 214 230
vertex 126 214 230
vertex 126 214 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 85 214 230
vertex 126 214 232
vertex 85 214 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 296 230
vertex 85 296 232
vertex 126 296 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 85 296 230
vertex 126 296 232
vertex 126 296 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 214 230
vertex 85 214 232
vertex 85 296 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 85 214 230
vertex 85 296 232
vertex 85 296 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 214 230
vertex 126 296 230
vertex 126 296 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 126 214 230
vertex 126 296 232
vertex 126 214 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 214 230
vertex 126 296 230
vertex 167 296 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 214 230
vertex 167 296 230
vertex 167 214 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 214 232
vertex 167 214 232
vertex 167 296 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 214 232
vertex 167 296 232
vertex 126 296 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 214 230
vertex 167 214 230
vertex 167 214 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 126 214 230
vertex 167 214 232
vertex 126 214 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 296 230
vertex 126 296 232
vertex 167 296 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 126 296 230
vertex 167 296 232
vertex 167 296 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 214 230
vertex 126 214 232
vertex 126 296 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 126 214 230
vertex 126 296 232
vertex 126 296 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 214 230
vertex 167 296 230
vertex 167 296 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 167 214 230
vertex 167 296 232
vertex 167 214 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 214 230
vertex 167 296 230
vertex 208 296 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 214 230
vertex 208 296 230
vertex 208 214 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 214 232
vertex 208 214 232
vertex 208 296 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 214 232
vertex 208 296 232
vertex 167 296 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 214 230
vertex 208 214 230
vertex 208 214 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 167 214 230
vertex 208 214 232
vertex 167 214 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 296 230
vertex 167 296 232
vertex 208 296 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 167 296 230
vertex 208 296 232
vertex 208 296 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 214 230
vertex 167 214 232
vertex 167 296 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 167 214 230
vertex 167 296 232
vertex 167 296 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 214 230
vertex 208 296 230
vertex 208 296 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 208 214 230
vertex 208 296 232
vertex 208 214 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 214 230
vertex 208 296 230
vertex 249 296 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 208 214 230
vertex 249 296 230
vertex 249 214 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 214 232
vertex 249 214 232
vertex 249 296 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 208 214 232
vertex 249 296 232
vertex 208 296 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 214 230
vertex 249 214 230
vertex 249 214 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 208 214 230
vertex 249 214 232
vertex 208 214 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 296 230
vertex 208 296 232
vertex 249 296 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 208 296 230
vertex 249 296 232
vertex 249 296 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 214 230
vertex 208 214 232
vertex 208 296 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 208 214 230
vertex 208 296 232
vertex 208 296 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 214 230
vertex 249 296 230
vertex 249 296 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 249 214 230
vertex 249 296 232
vertex 249 214 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 214 230
vertex 249 296 230
vertex 290 296 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 249 214 230
vertex 290 296 230
vertex 290 214 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 214 232
vertex 290 214 232
vertex 290 296 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 249 214 232
vertex 290 296 232
vertex 249 296 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 214 230
vertex 290 214 230
vertex 290 214 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 249 214 230
vertex 290 214 232
vertex 249 214 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 296 230
vertex 249 296 232
vertex 290 296 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 249 296 230
vertex 290 296 232
vertex 290 296 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 214 230
vertex 249 214 232
vertex 249 296 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 249 214 230
vertex 249 296 232
vertex 249 296 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 214 230
vertex 290 296 230
vertex 290 296 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 290 214 230
vertex 290 296 232
vertex 290 214 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 214 230
vertex 290 296 230
vertex 331 296 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 290 214 230
vertex 331 296 230
vertex 331 214 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 214 232
vertex 331 214 232
vertex 331 296 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 290 214 232
vertex 331 296 232
vertex 290 296 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 214 230
vertex 331 214 230
vertex 331 214 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 290 214 230
vertex 331 214 232
vertex 290 214 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 296 230
vertex 290 296 232
vertex 331 296 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 290 296 230
vertex 331 296 232
vertex 331 296 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 214 230
vertex 290 214 232
vertex 290 296 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 290 214 230
vertex 290 296 232
vertex 290 296 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 214 230
vertex 331 296 230
vertex 331 296 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 331 214 230
vertex 331 296 232
vertex 331 214 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 214 230
vertex 331 296 230
vertex 372 296 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 331 214 230
vertex 372 296 230
vertex 372 214 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 214 232
vertex 372 214 232
vertex 372 296 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 331 214 232
vertex 372 296 232
vertex 331 296 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 214 230
vertex 372 214 230
vertex 372 214 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 331 214 230
vertex 372 214 232
vertex 331 214 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 296 230
vertex 331 296 232
vertex 372 296 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 331 296 230
vertex 372 296 232
vertex 372 296 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 214 230
vertex 331 214 232
vertex 331 296 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 331 214 230
vertex 331 296 232
vertex 331 296 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 214 230
vertex 372 296 230
vertex 372 296 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 372 214 230
vertex 372 296 232
vertex 372 214 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 214 230
vertex 372 296 230
vertex 413 296 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 372 214 230
vertex 413 296 230
vertex 413 214 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 214 232
vertex 413 214 232
vertex 413 296 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 372 214 232
vertex 413 296 232
vertex 372 296 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 214 230
vertex 413 214 230
vertex 413 214 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 372 214 230
vertex 413 214 232
vertex 372 214 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 296 230
vertex 372 296 232
vertex 413 296 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 372 296 230
vertex 413 296 232
vertex 413 296 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 214 230
vertex 372 214 232
vertex 372 296 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 372 214 230
vertex 372 296 232
vertex 372 296 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 214 230
vertex 413 296 230
vertex 413 296 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 413 214 230
vertex 413 296 232
vertex 413 214 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 214 230
vertex 413 296 230
vertex 454 296 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 413 214 230
vertex 454 296 230
vertex 454 214 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 214 232
vertex 454 214 232
vertex 454 296 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 413 214 232
vertex 454 296 232
vertex 413 296 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 214 230
vertex 454 214 230
vertex 454 214 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 413 214 230
vertex 454 214 232
vertex 413 214 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 296 230
vertex 413 296 232
vertex 454 296 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 413 296 230
vertex 454 296 232
vertex 454 296 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 214 230
vertex 413 214 232
vertex 413 296 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 413 214 230
vertex 413 296 232
vertex 413 296 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 214 230
vertex 454 296 230
vertex 454 296 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 454 214 230
vertex 454 296 232
vertex 454 214 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 214 230
vertex 454 296 230
vertex 495 296 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 454 214 230
vertex 495 296 230
vertex 495 214 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 214 232
vertex 495 214 232
vertex 495 296 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 454 214 232
vertex 495 296 232
vertex 454 296 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 214 230
vertex 495 214 230
vertex 495 214 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 454 214 230
vertex 495 214 232
vertex 454 214 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 296 230
vertex 454 296 232
vertex 495 296 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 454 296 230
vertex 495 296 232
vertex 495 296 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 214 230
vertex 454 214 232
vertex 454 296 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 454 214 230
vertex 454 296 232
vertex 454 296 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 214 230
vertex 495 296 230
vertex 495 296 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 495 214 230
vertex 495 296 232
vertex 495 214 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 214 230
vertex 495 296 230
vertex 536 296 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 495 214 230
vertex 536 296 230
vertex 536 214 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 214 232
vertex 536 214 232
vertex 536 296 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 495 214 232
vertex 536 296 232
vertex 495 296 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 214 230
vertex 536 214 230
vertex 536 214 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 495 214 230
vertex 536 214 232
vertex 495 214 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 296 230
vertex 495 296 232
vertex 536 296 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 495 296 230
vertex 536 296 232
vertex 536 296 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 214 230
vertex 495 214 232
vertex 495 296 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 495 214 230
vertex 495 296 232
vertex 495 296 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 214 230
vertex 536 296 230
vertex 536 296 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 536 214 230
vertex 536 296 232
vertex 536 214 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 214 230
vertex 536 296 230
vertex 577 296 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 536 214 230
vertex 577 296 230
vertex 577 214 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 214 232
vertex 577 214 232
vertex 577 296 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 536 214 232
vertex 577 296 232
vertex 536 296 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 214 230
vertex 577 214 230
vertex 577 214 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 536 214 230
vertex 577 214 232
vertex 536 214 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 296 230
vertex 536 296 232
vertex 577 296 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 536 296 230
vertex 577 296 232
vertex 577 296 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 214 230
vertex 536 214 232
vertex 536 296 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 536 214 230
vertex 536 296 232
vertex 536 296 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 214 230
vertex 577 296 230
vertex 577 296 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 577 214 230
vertex 577 296 232
vertex 577 214 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 136 160 199
vertex 30 160 199
vertex 30 162 199
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 136 160 199
vertex 30 162 199
vertex 136 162 199
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 136 160 231
vertex 136 162 231
vertex 30 162 231
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 136 160 231
vertex 30 162 231
vertex 30 160 231
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 136 160 199
vertex 136 162 199
vertex 136 162 231
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 136 160 199
vertex 136 162 231
vertex 136 160 231
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 30 160 199
vertex 30 160 231
vertex 30 162 231
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 30 160 199
vertex 30 162 231
vertex 30 162 199
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 136 160 199
vertex 136 160 231
vertex 30 160 231
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 136 160 199
vertex 30 160 231
vertex 30 160 199
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 136 162 199
vertex 30 162 199
vertex 30 162 231
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 136 162 199
vertex 30 162 231
vertex 136 162 231
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 136 100 199
vertex 30 100 199
vertex 30 102 199
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 136 100 199
vertex 30 102 199
vertex 136 102 199
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 136 100 231
vertex 136 102 231
vertex 30 102 231
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 136 100 231
vertex 30 102 231
vertex 30 100 231
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 136 100 199
vertex 136 102 199
vertex 136 102 231
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 136 100 199
vertex 136 102 231
vertex 136 100 231
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 30 100 199
vertex 30 100 231
vertex 30 102 231
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 30 100 199
vertex 30 102 231
vertex 30 102 199
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 136 100 199
vertex 136 100 231
vertex 30 100 231
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 136 100 199
vertex 30 100 231
vertex 30 100 199
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 136 102 199
vertex 30 102 199
vertex 30 102 231
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 136 102 199
vertex 30 102 231
vertex 136 102 231
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 556 4 183
vertex 556 86 183
vertex 597 86 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 556 4 183
vertex 597 86 183
vertex 597 4 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 556 4 185
vertex 597 4 185
vertex 597 86 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 556 4 185
vertex 597 86 185
vertex 556 86 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 556 4 183
vertex 597 4 183
vertex 597 4 185
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 556 4 183
vertex 597 4 185
vertex 556 4 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 556 86 183
vertex 556 86 185
vertex 597 86 185
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 556 86 183
vertex 597 86 185
vertex 597 86 183
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 556 4 183
vertex 556 4 185
vertex 556 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 556 4 183
vertex 556 86 185
vertex 556 86 183
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 597 4 183
vertex 597 86 183
vertex 597 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 597 4 183
vertex 597 86 185
vertex 597 4 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 556 4 230
vertex 556 86 230
vertex 597 86 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 556 4 230
vertex 597 86 230
vertex 597 4 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 556 4 232
vertex 597 4 232
vertex 597 86 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 556 4 232
vertex 597 86 232
vertex 556 86 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 556 4 230
vertex 597 4 230
vertex 597 4 232
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 556 4 230
vertex 597 4 232
vertex 556 4 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 556 86 230
vertex 556 86 232
vertex 597 86 232
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 556 86 230
vertex 597 86 232
vertex 597 86 230
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 556 4 230
vertex 556 4 232
vertex 556 86 232
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 556 4 230
vertex 556 86 232
vertex 556 86 230
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 597 4 230
vertex 597 86 230
vertex 597 86 232
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 597 4 230
vertex 597 86 232
vertex 597 4 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 394 233 233
vertex 394 281 233
vertex 418 281 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 394 233 233
vertex 418 281 233
vertex 418 233 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 394 233 267
vertex 418 233 267
vertex 418 281 267
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 394 233 267
vertex 418 281 267
vertex 394 281 267
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 394 233 233
vertex 418 233 233
vertex 418 233 267
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 394 233 233
vertex 418 233 267
vertex 394 233 267
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 394 281 233
vertex 394 281 267
vertex 418 281 267
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 394 281 233
vertex 418 281 267
vertex 418 281 233
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 394 233 233
vertex 394 233 267
vertex 394 281 267
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 394 233 233
vertex 394 281 267
vertex 394 281 233
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 418 233 233
vertex 418 281 233
vertex 418 281 267
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 418 233 233
vertex 418 281 267
vertex 418 233 267
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 262 214 185
vertex 262 294 185
vertex 305 294 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 262 214 185
vertex 305 294 185
vertex 305 214 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 262 214 186
vertex 305 214 186
vertex 305 294 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 262 214 186
vertex 305 294 186
vertex 262 294 186
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 262 214 185
vertex 305 214 185
vertex 305 214 186
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 262 214 185
vertex 305 214 186
vertex 262 214 186
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 262 294 185
vertex 262 294 186
vertex 305 294 186
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 262 294 185
vertex 305 294 186
vertex 305 294 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 262 214 185
vertex 262 214 186
vertex 262 294 186
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 262 214 185
vertex 262 294 186
vertex 262 294 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 305 214 185
vertex 305 294 185
vertex 305 294 186
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 305 214 185
vertex 305 294 186
vertex 305 214 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 9 40 174
vertex 9 84 174
vertex 86 84 174
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 9 40 174
vertex 86 84 174
vertex 86 40 174
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 9 40 176
vertex 86 40 176
vertex 86 84 176
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 9 40 176
vertex 86 84 176
vertex 9 84 176
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 9 40 174
vertex 86 40 174
vertex 86 40 176
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 9 40 174
vertex 86 40 176
vertex 9 40 176
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 9 84 174
vertex 9 84 176
vertex 86 84 176
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 9 84 174
vertex 86 84 176
vertex 86 84 174
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 9 40 174
vertex 9 40 176
vertex 9 84 176
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 9 40 174
vertex 9 84 176
vertex 9 84 174
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 86 40 174
vertex 86 84 174
vertex 86 84 176
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 86 40 174
vertex 86 84 176
vertex 86 40 176
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 335 295 138
vertex 335 214 138
vertex 293 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 335 295 138
vertex 293 214 138
vertex 293 295 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 335 295 139
vertex 293 295 139
vertex 293 214 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 335 295 139
vertex 293 214 139
vertex 335 214 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 335 295 138
vertex 293 295 138
vertex 293 295 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 335 295 138
vertex 293 295 139
vertex 335 295 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 335 214 138
vertex 335 214 139
vertex 293 214 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 335 214 138
vertex 293 214 139
vertex 293 214 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 335 295 138
vertex 335 295 139
vertex 335 214 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 335 295 138
vertex 335 214 139
vertex 335 214 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 293 295 138
vertex 293 214 138
vertex 293 214 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 293 295 138
vertex 293 214 139
vertex 293 295 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 198 104 198
vertex 136 104 198
vertex 136 158 198
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 198 104 198
vertex 136 158 198
vertex 198 158 198
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 198 104 199
vertex 198 158 199
vertex 136 158 199
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 198 104 199
vertex 136 158 199
vertex 136 104 199
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 198 104 198
vertex 198 158 198
vertex 198 158 199
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 198 104 198
vertex 198 158 199
vertex 198 104 199
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 136 104 198
vertex 136 104 199
vertex 136 158 199
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 136 104 198
vertex 136 158 199
vertex 136 158 198
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 198 104 198
vertex 198 104 199
vertex 136 104 199
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 198 104 198
vertex 136 104 199
vertex 136 104 198
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 198 158 198
vertex 136 158 198
vertex 136 158 199
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 198 158 198
vertex 136 158 199
vertex 198 158 199
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 381 41 93
vertex 381 85 93
vertex 405 85 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 381 41 93
vertex 405 85 93
vertex 405 41 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 381 41 127
vertex 405 41 127
vertex 405 85 127
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 381 41 127
vertex 405 85 127
vertex 381 85 127
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 381 41 93
vertex 405 41 93
vertex 405 41 127
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 381 41 93
vertex 405 41 127
vertex 381 41 127
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 381 85 93
vertex 381 85 127
vertex 405 85 127
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 381 85 93
vertex 405 85 127
vertex 405 85 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 381 41 93
vertex 381 41 127
vertex 381 85 127
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 381 41 93
vertex 381 85 127
vertex 381 85 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 405 41 93
vertex 405 85 93
vertex 405 85 127
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 405 41 93
vertex 405 85 127
vertex 405 41 127
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 153 24 138
vertex 153 86 138
vertex 207 86 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 153 24 138
vertex 207 86 138
vertex 207 24 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 153 24 139
vertex 207 24 139
vertex 207 86 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 153 24 139
vertex 207 86 139
vertex 153 86 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 153 24 138
vertex 207 24 138
vertex 207 24 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 153 24 138
vertex 207 24 139
vertex 153 24 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 153 86 138
vertex 153 86 139
vertex 207 86 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 153 86 138
vertex 207 86 139
vertex 207 86 138
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 153 24 138
vertex 153 24 139
vertex 153 86 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 153 24 138
vertex 153 86 139
vertex 153 86 138
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 207 24 138
vertex 207 86 138
vertex 207 86 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 207 24 138
vertex 207 86 139
vertex 207 24 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 194 279 138
vertex 244 279 138
vertex 244 214 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 194 279 138
vertex 244 214 138
vertex 194 214 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 194 279 139
vertex 194 214 139
vertex 244 214 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 194 279 139
vertex 244 214 139
vertex 244 279 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 194 279 138
vertex 194 214 138
vertex 194 214 139
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 194 279 138
vertex 194 214 139
vertex 194 279 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 244 279 138
vertex 244 279 139
vertex 244 214 139
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 244 279 138
vertex 244 214 139
vertex 244 214 138
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 194 279 138
vertex 194 279 139
vertex 244 279 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 194 279 138
vertex 244 279 139
vertex 244 279 138
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 194 214 138
vertex 244 214 138
vertex 244 214 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 194 214 138
vertex 244 214 139
vertex 194 214 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 363 233 233
vertex 363 271 233
vertex 392 271 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 363 233 233
vertex 392 271 233
vertex 392 233 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 363 233 266
vertex 392 233 266
vertex 392 271 266
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 363 233 266
vertex 392 271 266
vertex 363 271 266
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 363 233 233
vertex 392 233 233
vertex 392 233 266
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 363 233 233
vertex 392 233 266
vertex 363 233 266
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 363 271 233
vertex 363 271 266
vertex 392 271 266
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 363 271 233
vertex 392 271 266
vertex 392 271 233
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 363 233 233
vertex 363 233 266
vertex 363 271 266
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 363 233 233
vertex 363 271 266
vertex 363 271 233
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 392 233 233
vertex 392 271 233
vertex 392 271 266
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 392 233 233
vertex 392 271 266
vertex 392 233 266
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 326 215 233
vertex 326 259 233
vertex 361 259 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 326 215 233
vertex 361 259 233
vertex 361 215 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 326 215 256
vertex 361 215 256
vertex 361 259 256
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 326 215 256
vertex 361 259 256
vertex 326 259 256
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 326 215 233
vertex 361 215 233
vertex 361 215 256
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 326 215 233
vertex 361 215 256
vertex 326 215 256
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 326 259 233
vertex 326 259 256
vertex 361 259 256
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 326 259 233
vertex 361 259 256
vertex 361 259 233
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 326 215 233
vertex 326 215 256
vertex 326 259 256
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 326 215 233
vertex 326 259 256
vertex 326 259 233
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 361 215 233
vertex 361 259 233
vertex 361 259 256
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 361 215 233
vertex 361 259 256
vertex 361 215 256
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 280 13 185
vertex 280 86 185
vertex 324 86 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 280 13 185
vertex 324 86 185
vertex 324 13 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 280 13 186
vertex 324 13 186
vertex 324 86 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 280 13 186
vertex 324 86 186
vertex 280 86 186
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 280 13 185
vertex 324 13 185
vertex 324 13 186
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 280 13 185
vertex 324 13 186
vertex 280 13 186
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 280 86 185
vertex 280 86 186
vertex 324 86 186
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 280 86 185
vertex 324 86 186
vertex 324 86 185
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 280 13 185
vertex 280 13 186
vertex 280 86 186
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 280 13 185
vertex 280 86 186
vertex 280 86 185
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 324 13 185
vertex 324 86 185
vertex 324 86 186
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 324 13 185
vertex 324 86 186
vertex 324 13 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 195 279 139
vertex 244 279 139
vertex 244 215 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 195 279 139
vertex 244 215 139
vertex 195 215 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 195 279 140
vertex 195 215 140
vertex 244 215 140
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 195 279 140
vertex 244 215 140
vertex 244 279 140
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 195 279 139
vertex 195 215 139
vertex 195 215 140
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 195 279 139
vertex 195 215 140
vertex 195 279 140
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 244 279 139
vertex 244 279 140
vertex 244 215 140
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 244 279 139
vertex 244 215 140
vertex 244 215 139
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 195 279 139
vertex 195 279 140
vertex 244 279 140
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 195 279 139
vertex 244 279 140
vertex 244 279 139
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 195 215 139
vertex 244 215 139
vertex 244 215 140
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 195 215 139
vertex 244 215 140
vertex 195 215 140
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 304 9 92
vertex 304 86 92
vertex 344 86 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 304 9 92
vertex 344 86 92
vertex 344 9 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 304 9 93
vertex 344 9 93
vertex 344 86 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 304 9 93
vertex 344 86 93
vertex 304 86 93
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 304 9 92
vertex 344 9 92
vertex 344 9 93
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 304 9 92
vertex 344 9 93
vertex 304 9 93
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 304 86 92
vertex 304 86 93
vertex 344 86 93
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 304 86 92
vertex 344 86 93
vertex 344 86 92
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 304 9 92
vertex 304 9 93
vertex 304 86 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 304 9 92
vertex 304 86 93
vertex 304 86 92
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 344 9 92
vertex 344 86 92
vertex 344 86 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 344 9 92
vertex 344 86 93
vertex 344 9 93
endloop
endfacet
endsolid assembler
```

<!-- /stl -->

</details>

### Step through the build

| Day 3 | Day 6 | Day 13 | Day 18 | Day 22 |
|---|---|---|---|---|
| [![Parts pile up on the benches](docs/media/parts.jpg)](https://rekursion-co.github.io/assembler/?day=2.6&view=all) | [![Two people put up the frame](docs/media/frame.jpg)](https://rekursion-co.github.io/assembler/?day=6.4&view=all) | [![People assemble and test machines](docs/media/machines.jpg)](https://rekursion-co.github.io/assembler/?day=13&view=floor) | [![Machines go into the line](docs/media/line.jpg)](https://rekursion-co.github.io/assembler/?day=17.6&view=all) | [![The whole line runs](docs/media/run.jpg)](https://rekursion-co.github.io/assembler/?day=21.8&view=line) |
| The workshop makes the parts | The frame goes up. [3D model](docs/media/frame.stl) | Machines are built and tested. [3D model](docs/media/machines.stl) | They move into the line | All run together. [3D model](docs/media/finished.stl) |

A picture opens that day in the live simulation. A 3D model opens in the viewer of GitHub. [What is real in the simulation, and what is made up](simulation/README.md).

## Where it stands

| | Today |
|---|---|
| Design | 56 types of machine on one shared line, drawn to the last screw. <!-- findings -->[90 findings](planning/findings.csv) from reviews: 1 open, 28 solved on paper and waiting for a test, 61 solved. 7 that are not solved could hurt somebody<!-- /findings --> |
| Evidence | Every machine is at level [E1, simulated](evals/README.md#evidence). No part of the line has been tested on a bench |
| Price of the parts | <!-- price -->US$155,511 as a middle estimate with 20 % reserve, limit US$162,075. 33% of all money rests on guesses<!-- /price --> |
| Time to build one | <!-- days -->26.9 days in the middle and 28.7 in the worst of 200 calculated runs with breakdowns, scrap and repeated tests<!-- /days -->, once all parts are on the floor. Seven people, and a workshop that runs round the clock |
| Makes itself? | [Not yet](docs/self-build.md). By size alone, about <!-- fit -->40 %<!-- /fit --> of the made parts would fit into its own machines |

## Start here

| You are | First step | Time |
|---|---|---|
| Curious | Watch the [simulation](https://rekursion-co.github.io/assembler/), read the [vision](VISION.md) and the [guide to the 56 machines](docs/machines.md) | 15 min |
| New to the project | Do a [first task](docs/getting-started.md) that needs no equipment | 1 h |
| An engineer or machinist | Pick a [finding](planning/README.md#findings) in your field and check our numbers | an evening |
| A programmer | Run `python tools/preflight.py`, then read the [map of the code](docs/architecture.md) | 30 min |
| A workshop with tools | Make the [wire guide roller](roller/README.md) or take a [bench trial](planning/README.md#trials) | a day |
| An electrician or safety engineer | Tell us what is wrong with the [circuits](design/Papers/Electrician) and the [hazard list](design/Papers/Risk_assessment.md) | an evening |

Failed attempts are as welcome as good ones. A fault that you find now costs nothing.

## Find your way

| Folder | What it holds |
|---|---|
| [simulation/](simulation/README.md) | The build in 3D, in your browser |
| [design/](design/README.md) | The whole design: machines, frame, electrics, control program, and the scripts that generate them |
| [models/](models/README.md) | Calculations for motion, structure, heat, electrics, safety, tolerances, making and process |
| [evals/](evals/README.md) | The checks, the evidence for each machine and the scorecard of each version |
| [planning/](planning/README.md) | Machines, findings, trials and the self-build list. The project board is made from these tables |
| [attempts/](attempts/README.md) | Reports of real tests, good and bad |
| [docs/](docs/) | Guides, glossary and decisions |
| [roller/](roller/README.md), [tooling/](tooling/README.md) | Small parts to make first |
| [manufacturing-specification/](manufacturing-specification/README.md) | How a workshop records what it made, and a checker for these records |
| [sessions/](sessions/README.md) | Monthly build sessions |

## Check it yourself

```sh
pip install -r requirements.txt
python models/run.py            # engineering models, one second
python tools/preflight.py       # everything a push needs, about a minute
```

You need Python 3.10 or newer. FreeCAD is only needed to regenerate solids.

## Take part

Read [how to contribute](CONTRIBUTING.md), then choose from the [issues](https://github.com/rekursion-co/assembler/issues). Decisions are explained in [governance](GOVERNANCE.md). Report anything dangerous as described in [safety and security](SECURITY.md). Without a GitHub account, write to [contact@rekursion.co](mailto:contact@rekursion.co).

## Licence

Machines and drawings: [CERN-OHL-S-2.0](LICENSES/CERN-OHL-S-2.0.txt). Programs: [Apache-2.0](LICENSES/Apache-2.0.txt). Text, pictures and data: [CC BY 4.0](LICENSES/CC-BY-4.0.txt). [Which one applies where](LICENSING.md). The name and the logo of rekursion are not part of the licence.
