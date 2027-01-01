<a href="https://rekursion-co.github.io/assembler/"><img src=".github/brand/banner.jpg" width="100%" alt="Assembler, a workshop that builds workshops. Computer rendering of a hall with teal shelves of small machines beside a wall of windows. Nothing has been built yet."></a>

<p align="center"><b><a href="https://rekursion-co.github.io/assembler/">Live simulation</a></b> &nbsp;·&nbsp; <a href="VISION.md">Vision</a> &nbsp;·&nbsp; <a href="docs/getting-started.md">First task</a> &nbsp;·&nbsp; <a href="https://github.com/orgs/rekursion-co/projects/1">Project board</a> &nbsp;·&nbsp; <a href="ROADMAP.md">Roadmap</a> &nbsp;·&nbsp; <a href="CONTRIBUTING.md">Contribute</a></p>

# The open design of a small factory

Assembler puts 87 machines on one line, six by three metres. It is meant to make parts for local jobs, and then to help equip the workshop next door. The drawings, control programs, prices and known faults are in this repository. The milling programs are [held back](design/README.md#files-that-are-not-in-git) until a machinist has reviewed them.

<a href="https://rekursion-co.github.io/assembler/"><img src="docs/media/build.webp" width="100%" alt="Simulation: parts leave the workshop, people assemble 87 machines, the machines go into the line and start to work"></a>

<p align="center">22 days in 15 seconds, drawn from the CAD files and the schedule. <b><a href="https://rekursion-co.github.io/assembler/">Open it live</a></b> to stop on any day, fly through the line and click a machine.</p>

> [!IMPORTANT]
> **Nothing here has been built yet.** The film is a simulation of our plan. Assembler exists as drawings, programs and calculations. Our own reviews found faults, and they are all on the [board](planning/README.md). Do not order parts, make parts or wire anything from these files.
>
> **Use it, build from it or contribute [at your own risk](DISCLAIMER.md).** No engineer, electrician or safety professional has approved it.

## Turn it with your mouse

The build as 3D models, right here on the page. Drag to turn, scroll to zoom, open a day to see it grow. They show the largest parts, without the shelf plates, so that you can look inside. GitHub paints every model in one colour. *Surface Angle* tells the sides apart.

<details>
<summary><b>Day 6</b>: the frame goes up</summary>

<!-- stl 6.4 70 -->

```stl
solid assembler
facet normal 0 0 -1
outer loop
vertex -327 44 79
vertex -164 287 79
vertex -156 282 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -327 44 79
vertex -156 282 79
vertex -319 39 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -327 44 89
vertex -319 39 89
vertex -156 282 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -327 44 89
vertex -156 282 89
vertex -164 287 89
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -327 44 79
vertex -319 39 79
vertex -319 39 89
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -327 44 79
vertex -319 39 89
vertex -327 44 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -164 287 79
vertex -164 287 89
vertex -156 282 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -164 287 79
vertex -156 282 89
vertex -156 282 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -327 44 79
vertex -327 44 89
vertex -164 287 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -327 44 79
vertex -164 287 89
vertex -164 287 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -319 39 79
vertex -156 282 79
vertex -156 282 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -319 39 79
vertex -156 282 89
vertex -319 39 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -264 2 79
vertex -101 244 79
vertex -93 239 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -264 2 79
vertex -93 239 79
vertex -256 -4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -264 2 89
vertex -256 -4 89
vertex -93 239 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -264 2 89
vertex -93 239 89
vertex -101 244 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -264 2 79
vertex -256 -4 79
vertex -256 -4 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -264 2 79
vertex -256 -4 89
vertex -264 2 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -101 244 79
vertex -101 244 89
vertex -93 239 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -101 244 79
vertex -93 239 89
vertex -93 239 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -264 2 79
vertex -264 2 89
vertex -101 244 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -264 2 79
vertex -101 244 89
vertex -101 244 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -256 -4 79
vertex -93 239 79
vertex -93 239 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -256 -4 79
vertex -93 239 89
vertex -256 -4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -201 -41 79
vertex -38 202 79
vertex -30 197 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -201 -41 79
vertex -30 197 79
vertex -193 -46 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -201 -41 89
vertex -193 -46 89
vertex -30 197 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -201 -41 89
vertex -30 197 89
vertex -38 202 89
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -201 -41 79
vertex -193 -46 79
vertex -193 -46 89
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -201 -41 79
vertex -193 -46 89
vertex -201 -41 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -38 202 79
vertex -38 202 89
vertex -30 197 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -38 202 79
vertex -30 197 89
vertex -30 197 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -201 -41 79
vertex -201 -41 89
vertex -38 202 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -201 -41 79
vertex -38 202 89
vertex -38 202 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -193 -46 79
vertex -30 197 79
vertex -30 197 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -193 -46 79
vertex -30 197 89
vertex -193 -46 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -147 -77 79
vertex 16 166 79
vertex 24 160 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -147 -77 79
vertex 24 160 79
vertex -139 -83 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -147 -77 89
vertex -139 -83 89
vertex 24 160 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -147 -77 89
vertex 24 160 89
vertex 16 166 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -147 -77 79
vertex -139 -83 79
vertex -139 -83 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -147 -77 79
vertex -139 -83 89
vertex -147 -77 89
endloop
endfacet
facet normal 0.6 0.8 0
outer loop
vertex 16 166 79
vertex 16 166 89
vertex 24 160 89
endloop
endfacet
facet normal 0.6 0.8 0
outer loop
vertex 16 166 79
vertex 24 160 89
vertex 24 160 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -147 -77 79
vertex -147 -77 89
vertex 16 166 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -147 -77 79
vertex 16 166 89
vertex 16 166 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -139 -83 79
vertex 24 160 79
vertex 24 160 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -139 -83 79
vertex 24 160 89
vertex -139 -83 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -40 -149 79
vertex 123 93 79
vertex 131 88 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -40 -149 79
vertex 131 88 79
vertex -32 -155 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -40 -149 89
vertex -32 -155 89
vertex 131 88 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -40 -149 89
vertex 131 88 89
vertex 123 93 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -40 -149 79
vertex -32 -155 79
vertex -32 -155 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -40 -149 79
vertex -32 -155 89
vertex -40 -149 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 123 93 79
vertex 123 93 89
vertex 131 88 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 123 93 79
vertex 131 88 89
vertex 131 88 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -40 -149 79
vertex -40 -149 89
vertex 123 93 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -40 -149 79
vertex 123 93 89
vertex 123 93 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -32 -155 79
vertex 131 88 79
vertex 131 88 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -32 -155 79
vertex 131 88 89
vertex -32 -155 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 23 -192 79
vertex 187 50 79
vertex 195 45 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 23 -192 79
vertex 195 45 79
vertex 31 -198 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 23 -192 89
vertex 31 -198 89
vertex 195 45 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 23 -192 89
vertex 195 45 89
vertex 187 50 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex 23 -192 79
vertex 31 -198 79
vertex 31 -198 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex 23 -192 79
vertex 31 -198 89
vertex 23 -192 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 187 50 79
vertex 187 50 89
vertex 195 45 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 187 50 79
vertex 195 45 89
vertex 195 45 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 23 -192 79
vertex 23 -192 89
vertex 187 50 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 23 -192 79
vertex 187 50 89
vertex 187 50 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 31 -198 79
vertex 195 45 79
vertex 195 45 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 31 -198 79
vertex 195 45 89
vertex 31 -198 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 59 -216 79
vertex 223 26 79
vertex 231 21 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 59 -216 79
vertex 231 21 79
vertex 67 -222 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 59 -216 89
vertex 67 -222 89
vertex 231 21 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 59 -216 89
vertex 231 21 89
vertex 223 26 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex 59 -216 79
vertex 67 -222 79
vertex 67 -222 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex 59 -216 79
vertex 67 -222 89
vertex 59 -216 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 223 26 79
vertex 223 26 89
vertex 231 21 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 223 26 79
vertex 231 21 89
vertex 231 21 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 59 -216 79
vertex 59 -216 89
vertex 223 26 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 59 -216 79
vertex 223 26 89
vertex 223 26 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 67 -222 79
vertex 231 21 79
vertex 231 21 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 67 -222 79
vertex 231 21 89
vertex 67 -222 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 159 -284 79
vertex 322 -41 79
vertex 330 -46 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 159 -284 79
vertex 330 -46 79
vertex 167 -289 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 159 -284 89
vertex 167 -289 89
vertex 330 -46 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 159 -284 89
vertex 330 -46 89
vertex 322 -41 89
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex 159 -284 79
vertex 167 -289 79
vertex 167 -289 89
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex 159 -284 79
vertex 167 -289 89
vertex 159 -284 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 322 -41 79
vertex 322 -41 89
vertex 330 -46 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 322 -41 79
vertex 330 -46 89
vertex 330 -46 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 159 -284 79
vertex 159 -284 89
vertex 322 -41 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 159 -284 79
vertex 322 -41 89
vertex 322 -41 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 167 -289 79
vertex 330 -46 79
vertex 330 -46 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 167 -289 79
vertex 330 -46 89
vertex 167 -289 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -147 -77 185
vertex -56 58 185
vertex -54 56 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -147 -77 185
vertex -54 56 185
vertex -145 -79 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -147 -77 195
vertex -145 -79 195
vertex -54 56 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -147 -77 195
vertex -54 56 195
vertex -56 58 195
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -147 -77 185
vertex -145 -79 185
vertex -145 -79 195
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -147 -77 185
vertex -145 -79 195
vertex -147 -77 195
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -56 58 185
vertex -56 58 195
vertex -54 56 195
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -56 58 185
vertex -54 56 195
vertex -54 56 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -147 -77 185
vertex -147 -77 195
vertex -56 58 195
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -147 -77 185
vertex -56 58 195
vertex -56 58 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -145 -79 185
vertex -54 56 185
vertex -54 56 195
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -145 -79 185
vertex -54 56 195
vertex -145 -79 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 148 -276 89
vertex 194 -208 89
vertex 210 -219 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 148 -276 89
vertex 210 -219 89
vertex 164 -287 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 148 -276 92
vertex 164 -287 92
vertex 210 -219 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 148 -276 92
vertex 210 -219 92
vertex 194 -208 92
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 148 -276 89
vertex 164 -287 89
vertex 164 -287 92
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 148 -276 89
vertex 164 -287 92
vertex 148 -276 92
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 194 -208 89
vertex 194 -208 92
vertex 210 -219 92
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 194 -208 89
vertex 210 -219 92
vertex 210 -219 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 148 -276 89
vertex 148 -276 92
vertex 194 -208 92
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 148 -276 89
vertex 194 -208 92
vertex 194 -208 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 164 -287 89
vertex 210 -219 89
vertex 210 -219 92
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 164 -287 89
vertex 210 -219 92
vertex 164 -287 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 265 -102 89
vertex 312 -34 89
vertex 328 -45 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 265 -102 89
vertex 328 -45 89
vertex 282 -113 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 265 -102 92
vertex 282 -113 92
vertex 328 -45 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 265 -102 92
vertex 328 -45 92
vertex 312 -34 92
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 265 -102 89
vertex 282 -113 89
vertex 282 -113 92
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 265 -102 89
vertex 282 -113 92
vertex 265 -102 92
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 312 -34 89
vertex 312 -34 92
vertex 328 -45 92
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 312 -34 89
vertex 328 -45 92
vertex 328 -45 89
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 265 -102 89
vertex 265 -102 92
vertex 312 -34 92
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 265 -102 89
vertex 312 -34 92
vertex 312 -34 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 282 -113 89
vertex 328 -45 89
vertex 328 -45 92
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 282 -113 89
vertex 328 -45 92
vertex 282 -113 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -149 -80 0
vertex -147 -77 0
vertex -145 -79 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -149 -80 0
vertex -145 -79 0
vertex -146 -82 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -149 -80 276
vertex -146 -82 276
vertex -145 -79 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -149 -80 276
vertex -145 -79 276
vertex -147 -77 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -149 -80 0
vertex -146 -82 0
vertex -146 -82 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -149 -80 0
vertex -146 -82 276
vertex -149 -80 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -147 -77 0
vertex -147 -77 276
vertex -145 -79 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -147 -77 0
vertex -145 -79 276
vertex -145 -79 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -149 -80 0
vertex -149 -80 276
vertex -147 -77 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -149 -80 0
vertex -147 -77 276
vertex -147 -77 0
endloop
endfacet
facet normal 0.95 -0.32 0
outer loop
vertex -146 -82 0
vertex -145 -79 0
vertex -145 -79 276
endloop
endfacet
facet normal 0.95 -0.32 0
outer loop
vertex -146 -82 0
vertex -145 -79 276
vertex -146 -82 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -139 -83 80
vertex -137 -79 80
vertex -38 -146 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -139 -83 80
vertex -38 -146 80
vertex -40 -149 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -139 -83 89
vertex -40 -149 89
vertex -38 -146 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -139 -83 89
vertex -38 -146 89
vertex -137 -79 89
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -139 -83 80
vertex -40 -149 80
vertex -40 -149 89
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -139 -83 80
vertex -40 -149 89
vertex -139 -83 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -137 -79 80
vertex -137 -79 89
vertex -38 -146 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -137 -79 80
vertex -38 -146 89
vertex -38 -146 80
endloop
endfacet
facet normal -0.89 0.45 0
outer loop
vertex -139 -83 80
vertex -139 -83 89
vertex -137 -79 89
endloop
endfacet
facet normal -0.89 0.45 0
outer loop
vertex -139 -83 80
vertex -137 -79 89
vertex -137 -79 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -40 -149 80
vertex -38 -146 80
vertex -38 -146 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -40 -149 80
vertex -38 -146 89
vertex -40 -149 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -95 -17 80
vertex -93 -14 80
vertex 6 -81 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -95 -17 80
vertex 6 -81 80
vertex 4 -84 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -95 -17 89
vertex 4 -84 89
vertex 6 -81 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -95 -17 89
vertex 6 -81 89
vertex -93 -14 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -95 -17 80
vertex 4 -84 80
vertex 4 -84 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -95 -17 80
vertex 4 -84 89
vertex -95 -17 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -93 -14 80
vertex -93 -14 89
vertex 6 -81 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -93 -14 80
vertex 6 -81 89
vertex 6 -81 80
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -95 -17 80
vertex -95 -17 89
vertex -93 -14 89
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -95 -17 80
vertex -93 -14 89
vertex -93 -14 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 4 -84 80
vertex 6 -81 80
vertex 6 -81 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 4 -84 80
vertex 6 -81 89
vertex 4 -84 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -22 92 80
vertex -20 95 80
vertex 79 28 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -22 92 80
vertex 79 28 80
vertex 77 25 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -22 92 89
vertex 77 25 89
vertex 79 28 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -22 92 89
vertex 79 28 89
vertex -20 95 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -22 92 80
vertex 77 25 80
vertex 77 25 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -22 92 80
vertex 77 25 89
vertex -22 92 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -20 95 80
vertex -20 95 89
vertex 79 28 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -20 95 80
vertex 79 28 89
vertex 79 28 80
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -22 92 80
vertex -22 92 89
vertex -20 95 89
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -22 92 80
vertex -20 95 89
vertex -20 95 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 77 25 80
vertex 79 28 80
vertex 79 28 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 77 25 80
vertex 79 28 89
vertex 77 25 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 22 157 80
vertex 24 160 80
vertex 123 93 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 22 157 80
vertex 123 93 80
vertex 121 90 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 22 157 89
vertex 121 90 89
vertex 123 93 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 22 157 89
vertex 123 93 89
vertex 24 160 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 22 157 80
vertex 121 90 80
vertex 121 90 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 22 157 80
vertex 121 90 89
vertex 22 157 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 24 160 80
vertex 24 160 89
vertex 123 93 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 24 160 80
vertex 123 93 89
vertex 123 93 80
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 22 157 80
vertex 22 157 89
vertex 24 160 89
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 22 157 80
vertex 24 160 89
vertex 24 160 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 121 90 80
vertex 123 93 80
vertex 123 93 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 121 90 80
vertex 123 93 89
vertex 121 90 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 67 -222 80
vertex 69 -218 80
vertex 161 -280 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 67 -222 80
vertex 161 -280 80
vertex 159 -284 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 67 -222 89
vertex 159 -284 89
vertex 161 -280 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 67 -222 89
vertex 161 -280 89
vertex 69 -218 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 67 -222 80
vertex 159 -284 80
vertex 159 -284 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 67 -222 80
vertex 159 -284 89
vertex 67 -222 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 69 -218 80
vertex 69 -218 89
vertex 161 -280 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 69 -218 80
vertex 161 -280 89
vertex 161 -280 80
endloop
endfacet
facet normal -0.89 0.45 0
outer loop
vertex 67 -222 80
vertex 67 -222 89
vertex 69 -218 89
endloop
endfacet
facet normal -0.89 0.45 0
outer loop
vertex 67 -222 80
vertex 69 -218 89
vertex 69 -218 80
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex 159 -284 80
vertex 161 -280 80
vertex 161 -280 89
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex 159 -284 80
vertex 161 -280 89
vertex 159 -284 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 111 -156 80
vertex 113 -153 80
vertex 205 -215 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 111 -156 80
vertex 205 -215 80
vertex 203 -218 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 111 -156 89
vertex 203 -218 89
vertex 205 -215 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 111 -156 89
vertex 205 -215 89
vertex 113 -153 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 111 -156 80
vertex 203 -218 80
vertex 203 -218 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 111 -156 80
vertex 203 -218 89
vertex 111 -156 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 113 -153 80
vertex 113 -153 89
vertex 205 -215 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 113 -153 80
vertex 205 -215 89
vertex 205 -215 80
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 111 -156 80
vertex 111 -156 89
vertex 113 -153 89
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 111 -156 80
vertex 113 -153 89
vertex 113 -153 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 203 -218 80
vertex 205 -215 80
vertex 205 -215 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 203 -218 80
vertex 205 -215 89
vertex 203 -218 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 184 -48 80
vertex 187 -44 80
vertex 278 -106 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 184 -48 80
vertex 278 -106 80
vertex 276 -109 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 184 -48 89
vertex 276 -109 89
vertex 278 -106 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 184 -48 89
vertex 278 -106 89
vertex 187 -44 89
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 184 -48 80
vertex 276 -109 80
vertex 276 -109 89
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 184 -48 80
vertex 276 -109 89
vertex 184 -48 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 187 -44 80
vertex 187 -44 89
vertex 278 -106 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 187 -44 80
vertex 278 -106 89
vertex 278 -106 80
endloop
endfacet
facet normal -0.8 0.6 0
outer loop
vertex 184 -48 80
vertex 184 -48 89
vertex 187 -44 89
endloop
endfacet
facet normal -0.8 0.6 0
outer loop
vertex 184 -48 80
vertex 187 -44 89
vertex 187 -44 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 276 -109 80
vertex 278 -106 80
vertex 278 -106 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 276 -109 80
vertex 278 -106 89
vertex 276 -109 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 229 18 80
vertex 231 21 80
vertex 322 -41 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 229 18 80
vertex 322 -41 80
vertex 320 -44 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 229 18 89
vertex 320 -44 89
vertex 322 -41 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 229 18 89
vertex 322 -41 89
vertex 231 21 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 229 18 80
vertex 320 -44 80
vertex 320 -44 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 229 18 80
vertex 320 -44 89
vertex 229 18 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 231 21 80
vertex 231 21 89
vertex 322 -41 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 231 21 80
vertex 322 -41 89
vertex 322 -41 80
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 229 18 80
vertex 229 18 89
vertex 231 21 89
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 229 18 80
vertex 231 21 89
vertex 231 21 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 320 -44 80
vertex 322 -41 80
vertex 322 -41 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 320 -44 80
vertex 322 -41 89
vertex 320 -44 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 232
vertex -181 260 232
vertex -161 246 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 232
vertex -161 246 232
vertex -189 204 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 233
vertex -189 204 233
vertex -161 246 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 233
vertex -161 246 233
vertex -181 260 233
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 232
vertex -189 204 232
vertex -189 204 233
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 232
vertex -189 204 233
vertex -209 218 233
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 232
vertex -181 260 233
vertex -161 246 233
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 232
vertex -161 246 233
vertex -161 246 232
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 232
vertex -209 218 233
vertex -181 260 233
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 232
vertex -181 260 233
vertex -181 260 232
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 232
vertex -161 246 232
vertex -161 246 233
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 232
vertex -161 246 233
vertex -189 204 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 243
vertex -181 260 243
vertex -161 246 243
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 243
vertex -161 246 243
vertex -189 204 243
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 244
vertex -189 204 244
vertex -161 246 244
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 244
vertex -161 246 244
vertex -181 260 244
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 243
vertex -189 204 243
vertex -189 204 244
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 243
vertex -189 204 244
vertex -209 218 244
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 243
vertex -181 260 244
vertex -161 246 244
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 243
vertex -161 246 244
vertex -161 246 243
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 243
vertex -209 218 244
vertex -181 260 244
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 243
vertex -181 260 244
vertex -181 260 243
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 243
vertex -161 246 243
vertex -161 246 244
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 243
vertex -161 246 244
vertex -189 204 244
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 254
vertex -181 260 254
vertex -161 246 254
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 254
vertex -161 246 254
vertex -189 204 254
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 255
vertex -189 204 255
vertex -161 246 255
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 255
vertex -161 246 255
vertex -181 260 255
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 254
vertex -189 204 254
vertex -189 204 255
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 254
vertex -189 204 255
vertex -209 218 255
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 254
vertex -181 260 255
vertex -161 246 255
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 254
vertex -161 246 255
vertex -161 246 254
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 254
vertex -209 218 255
vertex -181 260 255
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 254
vertex -181 260 255
vertex -181 260 254
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 254
vertex -161 246 254
vertex -161 246 255
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 254
vertex -161 246 255
vertex -189 204 255
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 232
vertex -160 246 232
vertex -140 232 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 232
vertex -140 232 232
vertex -168 190 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 233
vertex -168 190 233
vertex -140 232 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 233
vertex -140 232 233
vertex -160 246 233
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 232
vertex -168 190 232
vertex -168 190 233
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 232
vertex -168 190 233
vertex -188 204 233
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 232
vertex -160 246 233
vertex -140 232 233
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 232
vertex -140 232 233
vertex -140 232 232
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 232
vertex -188 204 233
vertex -160 246 233
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 232
vertex -160 246 233
vertex -160 246 232
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 232
vertex -140 232 232
vertex -140 232 233
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 232
vertex -140 232 233
vertex -168 190 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 243
vertex -160 246 243
vertex -140 232 243
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 243
vertex -140 232 243
vertex -168 190 243
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 244
vertex -168 190 244
vertex -140 232 244
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 244
vertex -140 232 244
vertex -160 246 244
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 243
vertex -168 190 243
vertex -168 190 244
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 243
vertex -168 190 244
vertex -188 204 244
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 243
vertex -160 246 244
vertex -140 232 244
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 243
vertex -140 232 244
vertex -140 232 243
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 243
vertex -188 204 244
vertex -160 246 244
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 243
vertex -160 246 244
vertex -160 246 243
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 243
vertex -140 232 243
vertex -140 232 244
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 243
vertex -140 232 244
vertex -168 190 244
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 254
vertex -160 246 254
vertex -140 232 254
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 254
vertex -140 232 254
vertex -168 190 254
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 255
vertex -168 190 255
vertex -140 232 255
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 255
vertex -140 232 255
vertex -160 246 255
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 254
vertex -168 190 254
vertex -168 190 255
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 254
vertex -168 190 255
vertex -188 204 255
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 254
vertex -160 246 255
vertex -140 232 255
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 254
vertex -140 232 255
vertex -140 232 254
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 254
vertex -188 204 255
vertex -160 246 255
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 254
vertex -160 246 255
vertex -160 246 254
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 254
vertex -140 232 254
vertex -140 232 255
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 254
vertex -140 232 255
vertex -168 190 255
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 185
vertex -181 260 185
vertex -161 246 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 185
vertex -161 246 185
vertex -189 204 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 186
vertex -189 204 186
vertex -161 246 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 186
vertex -161 246 186
vertex -181 260 186
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 185
vertex -189 204 185
vertex -189 204 186
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 185
vertex -189 204 186
vertex -209 218 186
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 185
vertex -181 260 186
vertex -161 246 186
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 185
vertex -161 246 186
vertex -161 246 185
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 185
vertex -209 218 186
vertex -181 260 186
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 185
vertex -181 260 186
vertex -181 260 185
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 185
vertex -161 246 185
vertex -161 246 186
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 185
vertex -161 246 186
vertex -189 204 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 196
vertex -181 260 196
vertex -161 246 196
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 196
vertex -161 246 196
vertex -189 204 196
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 197
vertex -189 204 197
vertex -161 246 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 197
vertex -161 246 197
vertex -181 260 197
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 196
vertex -189 204 196
vertex -189 204 197
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 196
vertex -189 204 197
vertex -209 218 197
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 196
vertex -181 260 197
vertex -161 246 197
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 196
vertex -161 246 197
vertex -161 246 196
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 196
vertex -209 218 197
vertex -181 260 197
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 196
vertex -181 260 197
vertex -181 260 196
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 196
vertex -161 246 196
vertex -161 246 197
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 196
vertex -161 246 197
vertex -189 204 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 207
vertex -181 260 207
vertex -161 246 207
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 207
vertex -161 246 207
vertex -189 204 207
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 208
vertex -189 204 208
vertex -161 246 208
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 208
vertex -161 246 208
vertex -181 260 208
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 207
vertex -189 204 207
vertex -189 204 208
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 207
vertex -189 204 208
vertex -209 218 208
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 207
vertex -181 260 208
vertex -161 246 208
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 207
vertex -161 246 208
vertex -161 246 207
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 207
vertex -209 218 208
vertex -181 260 208
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 207
vertex -181 260 208
vertex -181 260 207
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 207
vertex -161 246 207
vertex -161 246 208
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 207
vertex -161 246 208
vertex -189 204 208
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 185
vertex -160 246 185
vertex -140 232 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 185
vertex -140 232 185
vertex -168 190 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 186
vertex -168 190 186
vertex -140 232 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 186
vertex -140 232 186
vertex -160 246 186
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 185
vertex -168 190 185
vertex -168 190 186
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 185
vertex -168 190 186
vertex -188 204 186
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 185
vertex -160 246 186
vertex -140 232 186
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 185
vertex -140 232 186
vertex -140 232 185
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 185
vertex -188 204 186
vertex -160 246 186
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 185
vertex -160 246 186
vertex -160 246 185
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 185
vertex -140 232 185
vertex -140 232 186
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 185
vertex -140 232 186
vertex -168 190 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 196
vertex -160 246 196
vertex -140 232 196
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 196
vertex -140 232 196
vertex -168 190 196
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 197
vertex -168 190 197
vertex -140 232 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 197
vertex -140 232 197
vertex -160 246 197
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 196
vertex -168 190 196
vertex -168 190 197
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 196
vertex -168 190 197
vertex -188 204 197
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 196
vertex -160 246 197
vertex -140 232 197
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 196
vertex -140 232 197
vertex -140 232 196
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 196
vertex -188 204 197
vertex -160 246 197
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 196
vertex -160 246 197
vertex -160 246 196
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 196
vertex -140 232 196
vertex -140 232 197
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 196
vertex -140 232 197
vertex -168 190 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 207
vertex -160 246 207
vertex -140 232 207
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 207
vertex -140 232 207
vertex -168 190 207
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 208
vertex -168 190 208
vertex -140 232 208
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 208
vertex -140 232 208
vertex -160 246 208
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 207
vertex -168 190 207
vertex -168 190 208
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 207
vertex -168 190 208
vertex -188 204 208
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 207
vertex -160 246 208
vertex -140 232 208
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 207
vertex -140 232 208
vertex -140 232 207
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 207
vertex -188 204 208
vertex -160 246 208
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 207
vertex -160 246 208
vertex -160 246 207
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 207
vertex -140 232 207
vertex -140 232 208
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 207
vertex -140 232 208
vertex -168 190 208
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 232
vertex -94 -14 232
vertex -74 -27 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 232
vertex -74 -27 232
vertex -102 -69 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 233
vertex -102 -69 233
vertex -74 -27 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 233
vertex -74 -27 233
vertex -94 -14 233
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -122 -56 232
vertex -102 -69 232
vertex -102 -69 233
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -122 -56 232
vertex -102 -69 233
vertex -122 -56 233
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex -94 -14 232
vertex -94 -14 233
vertex -74 -27 233
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex -94 -14 232
vertex -74 -27 233
vertex -74 -27 232
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -122 -56 232
vertex -122 -56 233
vertex -94 -14 233
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -122 -56 232
vertex -94 -14 233
vertex -94 -14 232
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -102 -69 232
vertex -74 -27 232
vertex -74 -27 233
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -102 -69 232
vertex -74 -27 233
vertex -102 -69 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 243
vertex -94 -14 243
vertex -74 -27 243
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 243
vertex -74 -27 243
vertex -102 -69 243
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 244
vertex -102 -69 244
vertex -74 -27 244
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 244
vertex -74 -27 244
vertex -94 -14 244
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -122 -56 243
vertex -102 -69 243
vertex -102 -69 244
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -122 -56 243
vertex -102 -69 244
vertex -122 -56 244
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex -94 -14 243
vertex -94 -14 244
vertex -74 -27 244
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex -94 -14 243
vertex -74 -27 244
vertex -74 -27 243
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -122 -56 243
vertex -122 -56 244
vertex -94 -14 244
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -122 -56 243
vertex -94 -14 244
vertex -94 -14 243
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -102 -69 243
vertex -74 -27 243
vertex -74 -27 244
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -102 -69 243
vertex -74 -27 244
vertex -102 -69 244
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 254
vertex -94 -14 254
vertex -74 -27 254
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 254
vertex -74 -27 254
vertex -102 -69 254
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 255
vertex -102 -69 255
vertex -74 -27 255
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 255
vertex -74 -27 255
vertex -94 -14 255
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -122 -56 254
vertex -102 -69 254
vertex -102 -69 255
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -122 -56 254
vertex -102 -69 255
vertex -122 -56 255
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex -94 -14 254
vertex -94 -14 255
vertex -74 -27 255
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex -94 -14 254
vertex -74 -27 255
vertex -74 -27 254
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -122 -56 254
vertex -122 -56 255
vertex -94 -14 255
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -122 -56 254
vertex -94 -14 255
vertex -94 -14 254
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -102 -69 254
vertex -74 -27 254
vertex -74 -27 255
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -102 -69 254
vertex -74 -27 255
vertex -102 -69 255
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 232
vertex -73 -28 232
vertex -53 -42 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 232
vertex -53 -42 232
vertex -81 -83 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 233
vertex -81 -83 233
vertex -53 -42 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 233
vertex -53 -42 233
vertex -73 -28 233
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -101 -70 232
vertex -81 -83 232
vertex -81 -83 233
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -101 -70 232
vertex -81 -83 233
vertex -101 -70 233
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -73 -28 232
vertex -73 -28 233
vertex -53 -42 233
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -73 -28 232
vertex -53 -42 233
vertex -53 -42 232
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -101 -70 232
vertex -101 -70 233
vertex -73 -28 233
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -101 -70 232
vertex -73 -28 233
vertex -73 -28 232
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -81 -83 232
vertex -53 -42 232
vertex -53 -42 233
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -81 -83 232
vertex -53 -42 233
vertex -81 -83 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 243
vertex -73 -28 243
vertex -53 -42 243
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 243
vertex -53 -42 243
vertex -81 -83 243
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 244
vertex -81 -83 244
vertex -53 -42 244
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 244
vertex -53 -42 244
vertex -73 -28 244
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -101 -70 243
vertex -81 -83 243
vertex -81 -83 244
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -101 -70 243
vertex -81 -83 244
vertex -101 -70 244
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -73 -28 243
vertex -73 -28 244
vertex -53 -42 244
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -73 -28 243
vertex -53 -42 244
vertex -53 -42 243
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -101 -70 243
vertex -101 -70 244
vertex -73 -28 244
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -101 -70 243
vertex -73 -28 244
vertex -73 -28 243
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -81 -83 243
vertex -53 -42 243
vertex -53 -42 244
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -81 -83 243
vertex -53 -42 244
vertex -81 -83 244
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 254
vertex -73 -28 254
vertex -53 -42 254
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 254
vertex -53 -42 254
vertex -81 -83 254
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 255
vertex -81 -83 255
vertex -53 -42 255
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 255
vertex -53 -42 255
vertex -73 -28 255
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -101 -70 254
vertex -81 -83 254
vertex -81 -83 255
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -101 -70 254
vertex -81 -83 255
vertex -101 -70 255
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -73 -28 254
vertex -73 -28 255
vertex -53 -42 255
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -73 -28 254
vertex -53 -42 255
vertex -53 -42 254
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -101 -70 254
vertex -101 -70 255
vertex -73 -28 255
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -101 -70 254
vertex -73 -28 255
vertex -73 -28 254
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -81 -83 254
vertex -53 -42 254
vertex -53 -42 255
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -81 -83 254
vertex -53 -42 255
vertex -81 -83 255
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 185
vertex -94 -14 185
vertex -74 -27 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 185
vertex -74 -27 185
vertex -102 -69 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 186
vertex -102 -69 186
vertex -74 -27 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 186
vertex -74 -27 186
vertex -94 -14 186
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -122 -56 185
vertex -102 -69 185
vertex -102 -69 186
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -122 -56 185
vertex -102 -69 186
vertex -122 -56 186
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex -94 -14 185
vertex -94 -14 186
vertex -74 -27 186
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex -94 -14 185
vertex -74 -27 186
vertex -74 -27 185
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -122 -56 185
vertex -122 -56 186
vertex -94 -14 186
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -122 -56 185
vertex -94 -14 186
vertex -94 -14 185
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -102 -69 185
vertex -74 -27 185
vertex -74 -27 186
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -102 -69 185
vertex -74 -27 186
vertex -102 -69 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 196
vertex -94 -14 196
vertex -74 -27 196
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 196
vertex -74 -27 196
vertex -102 -69 196
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 197
vertex -102 -69 197
vertex -74 -27 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 197
vertex -74 -27 197
vertex -94 -14 197
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -122 -56 196
vertex -102 -69 196
vertex -102 -69 197
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -122 -56 196
vertex -102 -69 197
vertex -122 -56 197
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex -94 -14 196
vertex -94 -14 197
vertex -74 -27 197
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex -94 -14 196
vertex -74 -27 197
vertex -74 -27 196
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -122 -56 196
vertex -122 -56 197
vertex -94 -14 197
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -122 -56 196
vertex -94 -14 197
vertex -94 -14 196
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -102 -69 196
vertex -74 -27 196
vertex -74 -27 197
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -102 -69 196
vertex -74 -27 197
vertex -102 -69 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 207
vertex -94 -14 207
vertex -74 -27 207
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 207
vertex -74 -27 207
vertex -102 -69 207
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 208
vertex -102 -69 208
vertex -74 -27 208
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 208
vertex -74 -27 208
vertex -94 -14 208
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -122 -56 207
vertex -102 -69 207
vertex -102 -69 208
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -122 -56 207
vertex -102 -69 208
vertex -122 -56 208
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex -94 -14 207
vertex -94 -14 208
vertex -74 -27 208
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex -94 -14 207
vertex -74 -27 208
vertex -74 -27 207
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -122 -56 207
vertex -122 -56 208
vertex -94 -14 208
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -122 -56 207
vertex -94 -14 208
vertex -94 -14 207
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -102 -69 207
vertex -74 -27 207
vertex -74 -27 208
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -102 -69 207
vertex -74 -27 208
vertex -102 -69 208
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 185
vertex -73 -28 185
vertex -53 -42 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 185
vertex -53 -42 185
vertex -81 -83 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 186
vertex -81 -83 186
vertex -53 -42 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 186
vertex -53 -42 186
vertex -73 -28 186
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -101 -70 185
vertex -81 -83 185
vertex -81 -83 186
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -101 -70 185
vertex -81 -83 186
vertex -101 -70 186
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -73 -28 185
vertex -73 -28 186
vertex -53 -42 186
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -73 -28 185
vertex -53 -42 186
vertex -53 -42 185
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -101 -70 185
vertex -101 -70 186
vertex -73 -28 186
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -101 -70 185
vertex -73 -28 186
vertex -73 -28 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -81 -83 185
vertex -53 -42 185
vertex -53 -42 186
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -81 -83 185
vertex -53 -42 186
vertex -81 -83 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 196
vertex -73 -28 196
vertex -53 -42 196
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 196
vertex -53 -42 196
vertex -81 -83 196
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 197
vertex -81 -83 197
vertex -53 -42 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 197
vertex -53 -42 197
vertex -73 -28 197
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -101 -70 196
vertex -81 -83 196
vertex -81 -83 197
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -101 -70 196
vertex -81 -83 197
vertex -101 -70 197
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -73 -28 196
vertex -73 -28 197
vertex -53 -42 197
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -73 -28 196
vertex -53 -42 197
vertex -53 -42 196
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -101 -70 196
vertex -101 -70 197
vertex -73 -28 197
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -101 -70 196
vertex -73 -28 197
vertex -73 -28 196
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -81 -83 196
vertex -53 -42 196
vertex -53 -42 197
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -81 -83 196
vertex -53 -42 197
vertex -81 -83 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 207
vertex -73 -28 207
vertex -53 -42 207
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 207
vertex -53 -42 207
vertex -81 -83 207
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 208
vertex -81 -83 208
vertex -53 -42 208
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 208
vertex -53 -42 208
vertex -73 -28 208
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -101 -70 207
vertex -81 -83 207
vertex -81 -83 208
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -101 -70 207
vertex -81 -83 208
vertex -101 -70 208
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -73 -28 207
vertex -73 -28 208
vertex -53 -42 208
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -73 -28 207
vertex -53 -42 208
vertex -53 -42 207
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -101 -70 207
vertex -101 -70 208
vertex -73 -28 208
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -101 -70 207
vertex -73 -28 208
vertex -73 -28 207
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -81 -83 207
vertex -53 -42 207
vertex -53 -42 208
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -81 -83 207
vertex -53 -42 208
vertex -81 -83 208
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 243
vertex -181 260 243
vertex -161 246 243
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 243
vertex -161 246 243
vertex -189 204 243
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 243
vertex -189 204 243
vertex -161 246 243
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 243
vertex -161 246 243
vertex -181 260 243
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 254
vertex -181 260 254
vertex -161 246 254
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 254
vertex -161 246 254
vertex -189 204 254
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 254
vertex -189 204 254
vertex -161 246 254
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 254
vertex -161 246 254
vertex -181 260 254
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 243
vertex -160 246 243
vertex -140 232 243
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 243
vertex -140 232 243
vertex -168 190 243
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 243
vertex -168 190 243
vertex -140 232 243
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 243
vertex -140 232 243
vertex -160 246 243
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 254
vertex -160 246 254
vertex -140 232 254
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 254
vertex -140 232 254
vertex -168 190 254
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 254
vertex -168 190 254
vertex -140 232 254
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 254
vertex -140 232 254
vertex -160 246 254
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 196
vertex -181 260 196
vertex -161 246 196
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 196
vertex -161 246 196
vertex -189 204 196
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 196
vertex -189 204 196
vertex -161 246 196
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 196
vertex -161 246 196
vertex -181 260 196
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 207
vertex -181 260 207
vertex -161 246 207
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 207
vertex -161 246 207
vertex -189 204 207
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 207
vertex -189 204 207
vertex -161 246 207
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 207
vertex -161 246 207
vertex -181 260 207
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 196
vertex -160 246 196
vertex -140 232 196
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 196
vertex -140 232 196
vertex -168 190 196
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 196
vertex -168 190 196
vertex -140 232 196
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 196
vertex -140 232 196
vertex -160 246 196
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 207
vertex -160 246 207
vertex -140 232 207
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 207
vertex -140 232 207
vertex -168 190 207
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 207
vertex -168 190 207
vertex -140 232 207
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 207
vertex -140 232 207
vertex -160 246 207
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 243
vertex -94 -14 243
vertex -74 -27 243
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 243
vertex -74 -27 243
vertex -102 -69 243
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 243
vertex -102 -69 243
vertex -74 -27 243
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 243
vertex -74 -27 243
vertex -94 -14 243
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 254
vertex -94 -14 254
vertex -74 -27 254
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 254
vertex -74 -27 254
vertex -102 -69 254
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 254
vertex -102 -69 254
vertex -74 -27 254
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 254
vertex -74 -27 254
vertex -94 -14 254
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 243
vertex -73 -28 243
vertex -53 -42 243
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 243
vertex -53 -42 243
vertex -81 -83 243
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 243
vertex -81 -83 243
vertex -53 -42 243
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 243
vertex -53 -42 243
vertex -73 -28 243
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 254
vertex -73 -28 254
vertex -53 -42 254
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 254
vertex -53 -42 254
vertex -81 -83 254
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 254
vertex -81 -83 254
vertex -53 -42 254
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 254
vertex -53 -42 254
vertex -73 -28 254
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 196
vertex -94 -14 196
vertex -74 -27 196
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 196
vertex -74 -27 196
vertex -102 -69 196
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 196
vertex -102 -69 196
vertex -74 -27 196
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 196
vertex -74 -27 196
vertex -94 -14 196
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 207
vertex -94 -14 207
vertex -74 -27 207
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -122 -56 207
vertex -74 -27 207
vertex -102 -69 207
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 207
vertex -102 -69 207
vertex -74 -27 207
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -122 -56 207
vertex -74 -27 207
vertex -94 -14 207
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 196
vertex -73 -28 196
vertex -53 -42 196
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 196
vertex -53 -42 196
vertex -81 -83 196
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 196
vertex -81 -83 196
vertex -53 -42 196
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 196
vertex -53 -42 196
vertex -73 -28 196
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 207
vertex -73 -28 207
vertex -53 -42 207
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 -70 207
vertex -53 -42 207
vertex -81 -83 207
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 207
vertex -81 -83 207
vertex -53 -42 207
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 -70 207
vertex -53 -42 207
vertex -73 -28 207
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -327 44 0
vertex -325 47 0
vertex -317 42 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -327 44 0
vertex -317 42 0
vertex -319 39 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -327 44 79
vertex -319 39 79
vertex -317 42 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -327 44 79
vertex -317 42 79
vertex -325 47 79
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -327 44 0
vertex -319 39 0
vertex -319 39 79
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -327 44 0
vertex -319 39 79
vertex -327 44 79
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -325 47 0
vertex -325 47 79
vertex -317 42 79
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -325 47 0
vertex -317 42 79
vertex -317 42 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -327 44 0
vertex -327 44 79
vertex -325 47 79
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -327 44 0
vertex -325 47 79
vertex -325 47 0
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -319 39 0
vertex -317 42 0
vertex -317 42 79
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -319 39 0
vertex -317 42 79
vertex -319 39 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -166 284 0
vertex -164 287 0
vertex -156 282 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -166 284 0
vertex -156 282 0
vertex -158 278 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -166 284 79
vertex -158 278 79
vertex -156 282 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -166 284 79
vertex -156 282 79
vertex -164 287 79
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -166 284 0
vertex -158 278 0
vertex -158 278 79
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -166 284 0
vertex -158 278 79
vertex -166 284 79
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -164 287 0
vertex -164 287 79
vertex -156 282 79
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -164 287 0
vertex -156 282 79
vertex -156 282 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -166 284 0
vertex -166 284 79
vertex -164 287 79
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -166 284 0
vertex -164 287 79
vertex -164 287 0
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -158 278 0
vertex -156 282 0
vertex -156 282 79
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -158 278 0
vertex -156 282 79
vertex -158 278 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -264 2 0
vertex -262 5 0
vertex -254 0 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -264 2 0
vertex -254 0 0
vertex -256 -4 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -264 2 79
vertex -256 -4 79
vertex -254 0 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -264 2 79
vertex -254 0 79
vertex -262 5 79
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -264 2 0
vertex -256 -4 0
vertex -256 -4 79
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -264 2 0
vertex -256 -4 79
vertex -264 2 79
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -262 5 0
vertex -262 5 79
vertex -254 0 79
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -262 5 0
vertex -254 0 79
vertex -254 0 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -264 2 0
vertex -264 2 79
vertex -262 5 79
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -264 2 0
vertex -262 5 79
vertex -262 5 0
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -256 -4 0
vertex -254 0 0
vertex -254 0 79
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -256 -4 0
vertex -254 0 79
vertex -256 -4 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -103 241 0
vertex -101 244 0
vertex -93 239 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -103 241 0
vertex -93 239 0
vertex -95 236 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -103 241 79
vertex -95 236 79
vertex -93 239 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -103 241 79
vertex -93 239 79
vertex -101 244 79
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -103 241 0
vertex -95 236 0
vertex -95 236 79
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -103 241 0
vertex -95 236 79
vertex -103 241 79
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -101 244 0
vertex -101 244 79
vertex -93 239 79
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -101 244 0
vertex -93 239 79
vertex -93 239 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -103 241 0
vertex -103 241 79
vertex -101 244 79
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -103 241 0
vertex -101 244 79
vertex -101 244 0
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -95 236 0
vertex -93 239 0
vertex -93 239 79
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -95 236 0
vertex -93 239 79
vertex -95 236 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -201 -41 0
vertex -199 -38 0
vertex -191 -43 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -201 -41 0
vertex -191 -43 0
vertex -193 -46 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -201 -41 79
vertex -193 -46 79
vertex -191 -43 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -201 -41 79
vertex -191 -43 79
vertex -199 -38 79
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -201 -41 0
vertex -193 -46 0
vertex -193 -46 79
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -201 -41 0
vertex -193 -46 79
vertex -201 -41 79
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -199 -38 0
vertex -199 -38 79
vertex -191 -43 79
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -199 -38 0
vertex -191 -43 79
vertex -191 -43 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -201 -41 0
vertex -201 -41 79
vertex -199 -38 79
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -201 -41 0
vertex -199 -38 79
vertex -199 -38 0
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -193 -46 0
vertex -191 -43 0
vertex -191 -43 79
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -193 -46 0
vertex -191 -43 79
vertex -193 -46 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -40 199 0
vertex -38 202 0
vertex -30 197 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -40 199 0
vertex -30 197 0
vertex -32 193 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -40 199 79
vertex -32 193 79
vertex -30 197 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -40 199 79
vertex -30 197 79
vertex -38 202 79
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -40 199 0
vertex -32 193 0
vertex -32 193 79
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -40 199 0
vertex -32 193 79
vertex -40 199 79
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -38 202 0
vertex -38 202 79
vertex -30 197 79
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -38 202 0
vertex -30 197 79
vertex -30 197 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -40 199 0
vertex -40 199 79
vertex -38 202 79
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -40 199 0
vertex -38 202 79
vertex -38 202 0
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -32 193 0
vertex -30 197 0
vertex -30 197 79
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -32 193 0
vertex -30 197 79
vertex -32 193 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -147 -77 0
vertex -145 -74 0
vertex -137 -79 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -147 -77 0
vertex -137 -79 0
vertex -139 -83 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -147 -77 79
vertex -139 -83 79
vertex -137 -79 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -147 -77 79
vertex -137 -79 79
vertex -145 -74 79
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -147 -77 0
vertex -139 -83 0
vertex -139 -83 79
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -147 -77 0
vertex -139 -83 79
vertex -147 -77 79
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -145 -74 0
vertex -145 -74 79
vertex -137 -79 79
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -145 -74 0
vertex -137 -79 79
vertex -137 -79 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -147 -77 0
vertex -147 -77 79
vertex -145 -74 79
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -147 -77 0
vertex -145 -74 79
vertex -145 -74 0
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -139 -83 0
vertex -137 -79 0
vertex -137 -79 79
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -139 -83 0
vertex -137 -79 79
vertex -139 -83 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 14 162 0
vertex 16 166 0
vertex 24 160 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 14 162 0
vertex 24 160 0
vertex 22 157 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 14 162 79
vertex 22 157 79
vertex 24 160 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 14 162 79
vertex 24 160 79
vertex 16 166 79
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex 14 162 0
vertex 22 157 0
vertex 22 157 79
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex 14 162 0
vertex 22 157 79
vertex 14 162 79
endloop
endfacet
facet normal 0.6 0.8 0
outer loop
vertex 16 166 0
vertex 16 166 79
vertex 24 160 79
endloop
endfacet
facet normal 0.6 0.8 0
outer loop
vertex 16 166 0
vertex 24 160 79
vertex 24 160 0
endloop
endfacet
facet normal -0.89 0.45 0
outer loop
vertex 14 162 0
vertex 14 162 79
vertex 16 166 79
endloop
endfacet
facet normal -0.89 0.45 0
outer loop
vertex 14 162 0
vertex 16 166 79
vertex 16 166 0
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 22 157 0
vertex 24 160 0
vertex 24 160 79
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 22 157 0
vertex 24 160 79
vertex 22 157 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -40 -149 0
vertex -38 -146 0
vertex -30 -151 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -40 -149 0
vertex -30 -151 0
vertex -32 -155 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -40 -149 79
vertex -32 -155 79
vertex -30 -151 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -40 -149 79
vertex -30 -151 79
vertex -38 -146 79
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -40 -149 0
vertex -32 -155 0
vertex -32 -155 79
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -40 -149 0
vertex -32 -155 79
vertex -40 -149 79
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -38 -146 0
vertex -38 -146 79
vertex -30 -151 79
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -38 -146 0
vertex -30 -151 79
vertex -30 -151 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -40 -149 0
vertex -40 -149 79
vertex -38 -146 79
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -40 -149 0
vertex -38 -146 79
vertex -38 -146 0
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -32 -155 0
vertex -30 -151 0
vertex -30 -151 79
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -32 -155 0
vertex -30 -151 79
vertex -32 -155 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 121 90 0
vertex 123 93 0
vertex 131 88 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 121 90 0
vertex 131 88 0
vertex 129 85 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 121 90 79
vertex 129 85 79
vertex 131 88 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 121 90 79
vertex 131 88 79
vertex 123 93 79
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex 121 90 0
vertex 129 85 0
vertex 129 85 79
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex 121 90 0
vertex 129 85 79
vertex 121 90 79
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 123 93 0
vertex 123 93 79
vertex 131 88 79
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 123 93 0
vertex 131 88 79
vertex 131 88 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 121 90 0
vertex 121 90 79
vertex 123 93 79
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 121 90 0
vertex 123 93 79
vertex 123 93 0
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 129 85 0
vertex 131 88 0
vertex 131 88 79
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 129 85 0
vertex 131 88 79
vertex 129 85 79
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
vertex 206 -212 5
vertex 115 -151 5
vertex 183 -50 5
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 206 -212 5
vertex 183 -50 5
vertex 274 -112 5
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 206 -212 6
vertex 274 -112 6
vertex 183 -50 6
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 206 -212 6
vertex 183 -50 6
vertex 115 -151 6
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 206 -212 5
vertex 274 -112 5
vertex 274 -112 6
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 206 -212 5
vertex 274 -112 6
vertex 206 -212 6
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 115 -151 5
vertex 115 -151 6
vertex 183 -50 6
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 115 -151 5
vertex 183 -50 6
vertex 183 -50 5
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 206 -212 5
vertex 206 -212 6
vertex 115 -151 6
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 206 -212 5
vertex 115 -151 6
vertex 115 -151 5
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 274 -112 5
vertex 183 -50 5
vertex 183 -50 6
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 274 -112 5
vertex 183 -50 6
vertex 274 -112 6
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -313 62 139
vertex -280 111 139
vertex -211 64 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -313 62 139
vertex -211 64 139
vertex -244 15 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -313 62 174
vertex -244 15 174
vertex -211 64 174
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -313 62 174
vertex -211 64 174
vertex -280 111 174
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -313 62 139
vertex -244 15 139
vertex -244 15 174
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -313 62 139
vertex -244 15 174
vertex -313 62 174
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -280 111 139
vertex -280 111 174
vertex -211 64 174
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -280 111 139
vertex -211 64 174
vertex -211 64 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -313 62 139
vertex -313 62 174
vertex -280 111 174
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -313 62 139
vertex -280 111 174
vertex -280 111 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -244 15 139
vertex -211 64 139
vertex -211 64 174
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -244 15 139
vertex -211 64 174
vertex -244 15 174
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -103 148 139
vertex -153 181 139
vertex -114 238 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -103 148 139
vertex -114 238 139
vertex -65 205 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -103 148 177
vertex -65 205 177
vertex -114 238 177
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -103 148 177
vertex -114 238 177
vertex -153 181 177
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -103 148 139
vertex -65 205 139
vertex -65 205 177
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -103 148 139
vertex -65 205 177
vertex -103 148 177
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -153 181 139
vertex -153 181 177
vertex -114 238 177
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -153 181 139
vertex -114 238 177
vertex -114 238 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -103 148 139
vertex -103 148 177
vertex -153 181 177
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -103 148 139
vertex -153 181 177
vertex -153 181 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -65 205 139
vertex -114 238 139
vertex -114 238 177
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -65 205 139
vertex -114 238 177
vertex -65 205 177
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -155 207 186
vertex -121 257 186
vertex -68 221 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -155 207 186
vertex -68 221 186
vertex -102 171 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -155 207 220
vertex -102 171 220
vertex -68 221 220
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -155 207 220
vertex -68 221 220
vertex -121 257 220
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -155 207 186
vertex -102 171 186
vertex -102 171 220
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -155 207 186
vertex -102 171 220
vertex -155 207 220
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -121 257 186
vertex -121 257 220
vertex -68 221 220
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -121 257 186
vertex -68 221 220
vertex -68 221 186
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -155 207 186
vertex -155 207 220
vertex -121 257 220
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -155 207 186
vertex -121 257 220
vertex -121 257 186
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -102 171 186
vertex -68 221 186
vertex -68 221 220
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -102 171 186
vertex -68 221 220
vertex -102 171 220
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -326 44 92
vertex -280 112 92
vertex -206 62 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -326 44 92
vertex -206 62 92
vertex -252 -6 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -326 44 93
vertex -252 -6 93
vertex -206 62 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -326 44 93
vertex -206 62 93
vertex -280 112 93
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -326 44 92
vertex -252 -6 92
vertex -252 -6 93
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -326 44 92
vertex -252 -6 93
vertex -326 44 93
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -280 112 92
vertex -280 112 93
vertex -206 62 93
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -280 112 92
vertex -206 62 93
vertex -206 62 92
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -326 44 92
vertex -326 44 93
vertex -280 112 93
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -326 44 92
vertex -280 112 93
vertex -280 112 92
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -252 -6 92
vertex -206 62 92
vertex -206 62 93
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -252 -6 92
vertex -206 62 93
vertex -252 -6 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 253 3 232
vertex 208 -64 232
vertex 134 -14 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 253 3 232
vertex 134 -14 232
vertex 179 53 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 253 3 233
vertex 179 53 233
vertex 134 -14 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 253 3 233
vertex 134 -14 233
vertex 208 -64 233
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 253 3 232
vertex 179 53 232
vertex 179 53 233
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 253 3 232
vertex 179 53 233
vertex 253 3 233
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 208 -64 232
vertex 208 -64 233
vertex 134 -14 233
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 208 -64 232
vertex 134 -14 233
vertex 134 -14 232
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 253 3 232
vertex 253 3 233
vertex 208 -64 233
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 253 3 232
vertex 208 -64 233
vertex 208 -64 232
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 179 53 232
vertex 134 -14 232
vertex 134 -14 233
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 179 53 232
vertex 134 -14 233
vertex 179 53 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 195 -179 11
vertex 128 -135 11
vertex 173 -68 11
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 195 -179 11
vertex 173 -68 11
vertex 239 -113 11
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 195 -179 16
vertex 239 -113 16
vertex 173 -68 16
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 195 -179 16
vertex 173 -68 16
vertex 128 -135 16
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 195 -179 11
vertex 239 -113 11
vertex 239 -113 16
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 195 -179 11
vertex 239 -113 16
vertex 195 -179 16
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 128 -135 11
vertex 128 -135 16
vertex 173 -68 16
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 128 -135 11
vertex 173 -68 16
vertex 173 -68 11
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 195 -179 11
vertex 195 -179 16
vertex 128 -135 16
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 195 -179 11
vertex 128 -135 16
vertex 128 -135 11
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 239 -113 11
vertex 173 -68 11
vertex 173 -68 16
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 239 -113 11
vertex 173 -68 16
vertex 239 -113 16
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -326 44 138
vertex -280 112 138
vertex -210 64 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -326 44 138
vertex -210 64 138
vertex -255 -3 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -326 44 139
vertex -255 -3 139
vertex -210 64 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -326 44 139
vertex -210 64 139
vertex -280 112 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -326 44 138
vertex -255 -3 138
vertex -255 -3 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -326 44 138
vertex -255 -3 139
vertex -326 44 139
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -280 112 138
vertex -280 112 139
vertex -210 64 139
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -280 112 138
vertex -210 64 139
vertex -210 64 138
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -326 44 138
vertex -326 44 139
vertex -280 112 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -326 44 138
vertex -280 112 139
vertex -280 112 138
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -255 -3 138
vertex -210 64 138
vertex -210 64 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -255 -3 138
vertex -210 64 139
vertex -255 -3 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -9 84 139
vertex 25 134 139
vertex 62 108 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -9 84 139
vertex 62 108 139
vertex 29 59 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -9 84 171
vertex 29 59 171
vertex 62 108 171
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -9 84 171
vertex 62 108 171
vertex 25 134 171
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex -9 84 139
vertex 29 59 139
vertex 29 59 171
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex -9 84 139
vertex 29 59 171
vertex -9 84 171
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 25 134 139
vertex 25 134 171
vertex 62 108 171
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 25 134 139
vertex 62 108 171
vertex 62 108 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -9 84 139
vertex -9 84 171
vertex 25 134 171
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -9 84 139
vertex 25 134 171
vertex 25 134 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 29 59 139
vertex 62 108 139
vertex 62 108 171
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 29 59 139
vertex 62 108 171
vertex 29 59 171
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 12 69 250
vertex 45 117 250
vertex 80 93 250
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 12 69 250
vertex 80 93 250
vertex 47 45 250
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 12 69 285
vertex 47 45 285
vertex 80 93 285
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 12 69 285
vertex 80 93 285
vertex 45 117 285
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 12 69 250
vertex 47 45 250
vertex 47 45 285
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 12 69 250
vertex 47 45 285
vertex 12 69 285
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 45 117 250
vertex 45 117 285
vertex 80 93 285
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 45 117 250
vertex 80 93 285
vertex 80 93 250
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 12 69 250
vertex 12 69 285
vertex 45 117 285
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 12 69 250
vertex 45 117 285
vertex 45 117 250
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 47 45 250
vertex 80 93 250
vertex 80 93 285
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 47 45 250
vertex 80 93 285
vertex 47 45 285
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 39 51 93
vertex 71 98 93
vertex 104 75 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 39 51 93
vertex 104 75 93
vertex 73 29 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 39 51 130
vertex 73 29 130
vertex 104 75 130
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 39 51 130
vertex 104 75 130
vertex 71 98 130
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 39 51 93
vertex 73 29 93
vertex 73 29 130
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 39 51 93
vertex 73 29 130
vertex 39 51 130
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 71 98 93
vertex 71 98 130
vertex 104 75 130
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 71 98 93
vertex 104 75 130
vertex 104 75 93
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 39 51 93
vertex 39 51 130
vertex 71 98 130
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 39 51 93
vertex 71 98 130
vertex 71 98 93
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 73 29 93
vertex 104 75 93
vertex 104 75 130
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 73 29 93
vertex 104 75 130
vertex 73 29 130
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -327 44 79
vertex -164 287 79
vertex -156 282 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -327 44 79
vertex -156 282 79
vertex -319 39 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -327 44 89
vertex -319 39 89
vertex -156 282 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -327 44 89
vertex -156 282 89
vertex -164 287 89
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -327 44 79
vertex -319 39 79
vertex -319 39 89
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -327 44 79
vertex -319 39 89
vertex -327 44 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -164 287 79
vertex -164 287 89
vertex -156 282 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -164 287 79
vertex -156 282 89
vertex -156 282 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -327 44 79
vertex -327 44 89
vertex -164 287 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -327 44 79
vertex -164 287 89
vertex -164 287 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -319 39 79
vertex -156 282 79
vertex -156 282 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -319 39 79
vertex -156 282 89
vertex -319 39 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -264 2 79
vertex -101 244 79
vertex -93 239 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -264 2 79
vertex -93 239 79
vertex -256 -4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -264 2 89
vertex -256 -4 89
vertex -93 239 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -264 2 89
vertex -93 239 89
vertex -101 244 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -264 2 79
vertex -256 -4 79
vertex -256 -4 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -264 2 79
vertex -256 -4 89
vertex -264 2 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -101 244 79
vertex -101 244 89
vertex -93 239 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -101 244 79
vertex -93 239 89
vertex -93 239 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -264 2 79
vertex -264 2 89
vertex -101 244 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -264 2 79
vertex -101 244 89
vertex -101 244 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -256 -4 79
vertex -93 239 79
vertex -93 239 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -256 -4 79
vertex -93 239 89
vertex -256 -4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -201 -41 79
vertex -38 202 79
vertex -30 197 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -201 -41 79
vertex -30 197 79
vertex -193 -46 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -201 -41 89
vertex -193 -46 89
vertex -30 197 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -201 -41 89
vertex -30 197 89
vertex -38 202 89
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -201 -41 79
vertex -193 -46 79
vertex -193 -46 89
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -201 -41 79
vertex -193 -46 89
vertex -201 -41 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -38 202 79
vertex -38 202 89
vertex -30 197 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -38 202 79
vertex -30 197 89
vertex -30 197 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -201 -41 79
vertex -201 -41 89
vertex -38 202 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -201 -41 79
vertex -38 202 89
vertex -38 202 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -193 -46 79
vertex -30 197 79
vertex -30 197 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -193 -46 79
vertex -30 197 89
vertex -193 -46 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -147 -77 79
vertex 16 166 79
vertex 24 160 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -147 -77 79
vertex 24 160 79
vertex -139 -83 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -147 -77 89
vertex -139 -83 89
vertex 24 160 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -147 -77 89
vertex 24 160 89
vertex 16 166 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -147 -77 79
vertex -139 -83 79
vertex -139 -83 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -147 -77 79
vertex -139 -83 89
vertex -147 -77 89
endloop
endfacet
facet normal 0.6 0.8 0
outer loop
vertex 16 166 79
vertex 16 166 89
vertex 24 160 89
endloop
endfacet
facet normal 0.6 0.8 0
outer loop
vertex 16 166 79
vertex 24 160 89
vertex 24 160 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -147 -77 79
vertex -147 -77 89
vertex 16 166 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -147 -77 79
vertex 16 166 89
vertex 16 166 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -139 -83 79
vertex 24 160 79
vertex 24 160 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -139 -83 79
vertex 24 160 89
vertex -139 -83 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -40 -149 79
vertex 123 93 79
vertex 131 88 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -40 -149 79
vertex 131 88 79
vertex -32 -155 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -40 -149 89
vertex -32 -155 89
vertex 131 88 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -40 -149 89
vertex 131 88 89
vertex 123 93 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -40 -149 79
vertex -32 -155 79
vertex -32 -155 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -40 -149 79
vertex -32 -155 89
vertex -40 -149 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 123 93 79
vertex 123 93 89
vertex 131 88 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 123 93 79
vertex 131 88 89
vertex 131 88 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -40 -149 79
vertex -40 -149 89
vertex 123 93 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -40 -149 79
vertex 123 93 89
vertex 123 93 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -32 -155 79
vertex 131 88 79
vertex 131 88 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -32 -155 79
vertex 131 88 89
vertex -32 -155 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 23 -192 79
vertex 187 50 79
vertex 195 45 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 23 -192 79
vertex 195 45 79
vertex 31 -198 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 23 -192 89
vertex 31 -198 89
vertex 195 45 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 23 -192 89
vertex 195 45 89
vertex 187 50 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex 23 -192 79
vertex 31 -198 79
vertex 31 -198 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex 23 -192 79
vertex 31 -198 89
vertex 23 -192 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 187 50 79
vertex 187 50 89
vertex 195 45 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 187 50 79
vertex 195 45 89
vertex 195 45 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 23 -192 79
vertex 23 -192 89
vertex 187 50 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 23 -192 79
vertex 187 50 89
vertex 187 50 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 31 -198 79
vertex 195 45 79
vertex 195 45 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 31 -198 79
vertex 195 45 89
vertex 31 -198 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 59 -216 79
vertex 223 26 79
vertex 231 21 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 59 -216 79
vertex 231 21 79
vertex 67 -222 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 59 -216 89
vertex 67 -222 89
vertex 231 21 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 59 -216 89
vertex 231 21 89
vertex 223 26 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex 59 -216 79
vertex 67 -222 79
vertex 67 -222 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex 59 -216 79
vertex 67 -222 89
vertex 59 -216 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 223 26 79
vertex 223 26 89
vertex 231 21 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 223 26 79
vertex 231 21 89
vertex 231 21 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 59 -216 79
vertex 59 -216 89
vertex 223 26 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 59 -216 79
vertex 223 26 89
vertex 223 26 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 67 -222 79
vertex 231 21 79
vertex 231 21 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 67 -222 79
vertex 231 21 89
vertex 67 -222 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 159 -284 79
vertex 322 -41 79
vertex 330 -46 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 159 -284 79
vertex 330 -46 79
vertex 167 -289 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 159 -284 89
vertex 167 -289 89
vertex 330 -46 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 159 -284 89
vertex 330 -46 89
vertex 322 -41 89
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex 159 -284 79
vertex 167 -289 79
vertex 167 -289 89
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex 159 -284 79
vertex 167 -289 89
vertex 159 -284 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 322 -41 79
vertex 322 -41 89
vertex 330 -46 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 322 -41 79
vertex 330 -46 89
vertex 330 -46 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 159 -284 79
vertex 159 -284 89
vertex 322 -41 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 159 -284 79
vertex 322 -41 89
vertex 322 -41 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 167 -289 79
vertex 330 -46 79
vertex 330 -46 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 167 -289 79
vertex 330 -46 89
vertex 167 -289 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -10 -96 139
vertex -44 -145 139
vertex -78 -122 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -10 -96 139
vertex -78 -122 139
vertex -45 -72 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -10 -96 169
vertex -45 -72 169
vertex -78 -122 169
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -10 -96 169
vertex -78 -122 169
vertex -44 -145 169
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -10 -96 139
vertex -45 -72 139
vertex -45 -72 169
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -10 -96 139
vertex -45 -72 169
vertex -10 -96 169
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -44 -145 139
vertex -44 -145 169
vertex -78 -122 169
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -44 -145 139
vertex -78 -122 169
vertex -78 -122 139
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -10 -96 139
vertex -10 -96 169
vertex -44 -145 169
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -10 -96 139
vertex -44 -145 169
vertex -44 -145 139
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -45 -72 139
vertex -78 -122 139
vertex -78 -122 169
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -45 -72 139
vertex -78 -122 169
vertex -45 -72 169
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -167 189 185
vertex -121 257 185
vertex -67 221 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -167 189 185
vertex -67 221 185
vertex -113 153 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -167 189 186
vertex -113 153 186
vertex -67 221 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -167 189 186
vertex -67 221 186
vertex -121 257 186
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -167 189 185
vertex -113 153 185
vertex -113 153 186
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -167 189 185
vertex -113 153 186
vertex -167 189 186
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -121 257 185
vertex -121 257 186
vertex -67 221 186
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -121 257 185
vertex -67 221 186
vertex -67 221 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -167 189 185
vertex -167 189 186
vertex -121 257 186
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -167 189 185
vertex -121 257 186
vertex -121 257 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -113 153 185
vertex -67 221 185
vertex -67 221 186
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -113 153 185
vertex -67 221 186
vertex -113 153 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 154 4 139
vertex 185 50 139
vertex 213 31 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 154 4 139
vertex 213 31 139
vertex 182 -15 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 154 4 180
vertex 182 -15 180
vertex 213 31 180
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 154 4 180
vertex 213 31 180
vertex 185 50 180
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 154 4 139
vertex 182 -15 139
vertex 182 -15 180
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 154 4 139
vertex 182 -15 180
vertex 154 4 180
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 185 50 139
vertex 185 50 180
vertex 213 31 180
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 185 50 139
vertex 213 31 180
vertex 213 31 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 154 4 139
vertex 154 4 180
vertex 185 50 180
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 154 4 139
vertex 185 50 180
vertex 185 50 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 182 -15 139
vertex 213 31 139
vertex 213 31 180
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 182 -15 139
vertex 213 31 180
vertex 182 -15 180
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -314 61 93
vertex -280 111 93
vertex -207 62 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -314 61 93
vertex -207 62 93
vertex -241 12 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -314 61 93
vertex -241 12 93
vertex -207 62 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -314 61 93
vertex -207 62 93
vertex -280 111 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -104 -78 139
vertex -71 -30 139
vertex -35 -55 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -104 -78 139
vertex -35 -55 139
vertex -67 -103 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -104 -78 163
vertex -67 -103 163
vertex -35 -55 163
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -104 -78 163
vertex -35 -55 163
vertex -71 -30 163
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -104 -78 139
vertex -67 -103 139
vertex -67 -103 163
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -104 -78 139
vertex -67 -103 163
vertex -104 -78 163
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -71 -30 139
vertex -71 -30 163
vertex -35 -55 163
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -71 -30 139
vertex -35 -55 163
vertex -35 -55 139
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -104 -78 139
vertex -104 -78 163
vertex -71 -30 163
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -104 -78 139
vertex -71 -30 163
vertex -71 -30 139
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -67 -103 139
vertex -35 -55 139
vertex -35 -55 163
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -67 -103 139
vertex -35 -55 163
vertex -67 -103 163
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -89 137 232
vertex -56 186 232
vertex 12 140 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -89 137 232
vertex 12 140 232
vertex -21 91 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -89 137 233
vertex -21 91 233
vertex 12 140 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -89 137 233
vertex 12 140 233
vertex -56 186 233
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -89 137 232
vertex -21 91 232
vertex -21 91 233
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -89 137 232
vertex -21 91 233
vertex -89 137 233
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -56 186 232
vertex -56 186 233
vertex 12 140 233
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -56 186 232
vertex 12 140 233
vertex 12 140 232
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -89 137 232
vertex -89 137 233
vertex -56 186 233
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -89 137 232
vertex -56 186 233
vertex -56 186 232
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -21 91 232
vertex 12 140 232
vertex 12 140 233
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -21 91 232
vertex 12 140 233
vertex -21 91 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 64 138
vertex -158 29 138
vertex -201 -35 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 64 138
vertex -201 -35 138
vertex -252 0 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 64 139
vertex -252 0 139
vertex -201 -35 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 64 139
vertex -201 -35 139
vertex -158 29 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -209 64 138
vertex -252 0 138
vertex -252 0 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -209 64 138
vertex -252 0 139
vertex -209 64 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -158 29 138
vertex -158 29 139
vertex -201 -35 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -158 29 138
vertex -201 -35 139
vertex -201 -35 138
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -209 64 138
vertex -209 64 139
vertex -158 29 139
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -209 64 138
vertex -158 29 139
vertex -158 29 138
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -252 0 138
vertex -201 -35 138
vertex -201 -35 139
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -252 0 138
vertex -201 -35 139
vertex -252 0 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -88 138 233
vertex -56 185 233
vertex 11 140 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -88 138 233
vertex 11 140 233
vertex -21 92 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -88 138 234
vertex -21 92 234
vertex 11 140 234
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -88 138 234
vertex 11 140 234
vertex -56 185 234
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -88 138 233
vertex -21 92 233
vertex -21 92 234
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -88 138 233
vertex -21 92 234
vertex -88 138 234
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -56 185 233
vertex -56 185 234
vertex 11 140 234
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -56 185 233
vertex 11 140 234
vertex 11 140 233
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -88 138 233
vertex -88 138 234
vertex -56 185 234
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -88 138 233
vertex -56 185 234
vertex -56 185 233
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -21 92 233
vertex 11 140 233
vertex 11 140 234
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -21 92 233
vertex 11 140 234
vertex -21 92 234
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 63 139
vertex -159 29 139
vertex -201 -34 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 63 139
vertex -201 -34 139
vertex -251 0 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 63 140
vertex -251 0 140
vertex -201 -34 140
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 63 140
vertex -201 -34 140
vertex -159 29 140
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 63 139
vertex -251 0 139
vertex -251 0 140
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 63 139
vertex -251 0 140
vertex -209 63 140
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -159 29 139
vertex -159 29 140
vertex -201 -34 140
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -159 29 139
vertex -201 -34 140
vertex -201 -34 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -209 63 139
vertex -209 63 140
vertex -159 29 140
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -209 63 139
vertex -159 29 140
vertex -159 29 139
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -251 0 139
vertex -201 -34 139
vertex -201 -34 140
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -251 0 139
vertex -201 -34 140
vertex -251 0 140
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -103 146 138
vertex -154 181 138
vertex -115 239 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -103 146 138
vertex -115 239 138
vertex -63 205 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -103 146 139
vertex -63 205 139
vertex -115 239 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -103 146 139
vertex -115 239 139
vertex -154 181 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -103 146 138
vertex -63 205 138
vertex -63 205 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -103 146 138
vertex -63 205 139
vertex -103 146 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -154 181 138
vertex -154 181 139
vertex -115 239 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -154 181 138
vertex -115 239 139
vertex -115 239 138
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -103 146 138
vertex -103 146 139
vertex -154 181 139
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -103 146 138
vertex -154 181 139
vertex -154 181 138
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex -63 205 138
vertex -115 239 138
vertex -115 239 139
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex -63 205 138
vertex -115 239 139
vertex -63 205 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -41 105 92
vertex -84 134 92
vertex -40 198 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -41 105 92
vertex -40 198 92
vertex 2 169 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -41 105 93
vertex 2 169 93
vertex -40 198 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -41 105 93
vertex -40 198 93
vertex -84 134 93
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -41 105 92
vertex 2 169 92
vertex 2 169 93
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -41 105 92
vertex 2 169 93
vertex -41 105 93
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -84 134 92
vertex -84 134 93
vertex -40 198 93
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -84 134 92
vertex -40 198 93
vertex -40 198 92
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -41 105 92
vertex -41 105 93
vertex -84 134 93
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -41 105 92
vertex -84 134 93
vertex -84 134 92
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 2 169 92
vertex -40 198 92
vertex -40 198 93
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 2 169 92
vertex -40 198 93
vertex 2 169 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 29 -126 185
vertex 42 -106 185
vertex 175 -195 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 29 -126 185
vertex 175 -195 185
vertex 161 -215 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 29 -126 186
vertex 161 -215 186
vertex 175 -195 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 29 -126 186
vertex 175 -195 186
vertex 42 -106 186
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 29 -126 185
vertex 161 -215 185
vertex 161 -215 186
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 29 -126 185
vertex 161 -215 186
vertex 29 -126 186
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 42 -106 185
vertex 42 -106 186
vertex 175 -195 186
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 42 -106 185
vertex 175 -195 186
vertex 175 -195 185
endloop
endfacet
facet normal -0.84 0.54 0
outer loop
vertex 29 -126 185
vertex 29 -126 186
vertex 42 -106 186
endloop
endfacet
facet normal -0.84 0.54 0
outer loop
vertex 29 -126 185
vertex 42 -106 186
vertex 42 -106 185
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 161 -215 185
vertex 175 -195 185
vertex 175 -195 186
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 161 -215 185
vertex 175 -195 186
vertex 161 -215 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -157 -69 138
vertex -112 -2 138
vertex -72 -29 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -157 -69 138
vertex -72 -29 138
vertex -117 -95 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -157 -69 139
vertex -117 -95 139
vertex -72 -29 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -157 -69 139
vertex -72 -29 139
vertex -112 -2 139
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -157 -69 138
vertex -117 -95 138
vertex -117 -95 139
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -157 -69 138
vertex -117 -95 139
vertex -157 -69 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -112 -2 138
vertex -112 -2 139
vertex -72 -29 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -112 -2 138
vertex -72 -29 139
vertex -72 -29 138
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -157 -69 138
vertex -157 -69 139
vertex -112 -2 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -157 -69 138
vertex -112 -2 139
vertex -112 -2 138
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -117 -95 138
vertex -72 -29 138
vertex -72 -29 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -117 -95 138
vertex -72 -29 139
vertex -117 -95 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 205 -101 16
vertex 197 -95 16
vertex 200 -90 16
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 205 -101 16
vertex 200 -90 16
vertex 209 -96 16
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 205 -101 260
vertex 209 -96 260
vertex 200 -90 260
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 205 -101 260
vertex 200 -90 260
vertex 197 -95 260
endloop
endfacet
facet normal 0.78 -0.62 0
outer loop
vertex 205 -101 16
vertex 209 -96 16
vertex 209 -96 260
endloop
endfacet
facet normal 0.78 -0.62 0
outer loop
vertex 205 -101 16
vertex 209 -96 260
vertex 205 -101 260
endloop
endfacet
facet normal -0.86 0.51 0
outer loop
vertex 197 -95 16
vertex 197 -95 260
vertex 200 -90 260
endloop
endfacet
facet normal -0.86 0.51 0
outer loop
vertex 197 -95 16
vertex 200 -90 260
vertex 200 -90 16
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex 205 -101 16
vertex 205 -101 260
vertex 197 -95 260
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex 205 -101 16
vertex 197 -95 260
vertex 197 -95 16
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 209 -96 16
vertex 200 -90 16
vertex 200 -90 260
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 209 -96 16
vertex 200 -90 260
vertex 209 -96 260
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 -157 16
vertex 159 -152 16
vertex 162 -147 16
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 -157 16
vertex 162 -147 16
vertex 171 -152 16
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 -157 260
vertex 171 -152 260
vertex 162 -147 260
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 -157 260
vertex 162 -147 260
vertex 159 -152 260
endloop
endfacet
facet normal 0.78 -0.62 0
outer loop
vertex 167 -157 16
vertex 171 -152 16
vertex 171 -152 260
endloop
endfacet
facet normal 0.78 -0.62 0
outer loop
vertex 167 -157 16
vertex 171 -152 260
vertex 167 -157 260
endloop
endfacet
facet normal -0.86 0.51 0
outer loop
vertex 159 -152 16
vertex 159 -152 260
vertex 162 -147 260
endloop
endfacet
facet normal -0.86 0.51 0
outer loop
vertex 159 -152 16
vertex 162 -147 260
vertex 162 -147 16
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex 167 -157 16
vertex 167 -157 260
vertex 159 -152 260
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex 167 -157 16
vertex 159 -152 260
vertex 159 -152 16
endloop
endfacet
facet normal 0.49 0.87 0
outer loop
vertex 171 -152 16
vertex 162 -147 16
vertex 162 -147 260
endloop
endfacet
facet normal 0.49 0.87 0
outer loop
vertex 171 -152 16
vertex 162 -147 260
vertex 171 -152 260
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -41 106 93
vertex -83 134 93
vertex -40 197 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -41 106 93
vertex -40 197 93
vertex 1 169 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -41 106 93
vertex 1 169 93
vertex -40 197 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -41 106 93
vertex -40 197 93
vertex -83 134 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 2 54 249
vertex 46 120 249
vertex 82 96 249
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 2 54 249
vertex 82 96 249
vertex 37 30 249
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 2 54 250
vertex 37 30 250
vertex 82 96 250
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 2 54 250
vertex 82 96 250
vertex 46 120 250
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 2 54 249
vertex 37 30 249
vertex 37 30 250
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 2 54 249
vertex 37 30 250
vertex 2 54 250
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 46 120 249
vertex 46 120 250
vertex 82 96 250
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 46 120 249
vertex 82 96 250
vertex 82 96 249
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 2 54 249
vertex 2 54 250
vertex 46 120 250
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 2 54 249
vertex 46 120 250
vertex 46 120 249
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 37 30 249
vertex 82 96 249
vertex 82 96 250
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 37 30 249
vertex 82 96 250
vertex 37 30 250
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -302 72 174
vertex -278 108 174
vertex -214 65 174
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -302 72 174
vertex -214 65 174
vertex -239 29 174
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -302 72 176
vertex -239 29 176
vertex -214 65 176
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -302 72 176
vertex -214 65 176
vertex -278 108 176
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -302 72 174
vertex -239 29 174
vertex -239 29 176
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -302 72 174
vertex -239 29 176
vertex -302 72 176
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -278 108 174
vertex -278 108 176
vertex -214 65 176
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -278 108 174
vertex -214 65 176
vertex -214 65 174
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -302 72 174
vertex -302 72 176
vertex -278 108 176
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -302 72 174
vertex -278 108 176
vertex -278 108 174
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -239 29 174
vertex -214 65 174
vertex -214 65 176
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -239 29 174
vertex -214 65 176
vertex -239 29 176
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -192 -22 138
vertex -157 29 138
vertex -113 -1 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -192 -22 138
vertex -113 -1 138
vertex -147 -52 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -192 -22 139
vertex -147 -52 139
vertex -113 -1 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -192 -22 139
vertex -113 -1 139
vertex -157 29 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -192 -22 138
vertex -147 -52 138
vertex -147 -52 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -192 -22 138
vertex -147 -52 139
vertex -192 -22 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -157 29 138
vertex -157 29 139
vertex -113 -1 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -157 29 138
vertex -113 -1 139
vertex -113 -1 138
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -192 -22 138
vertex -192 -22 139
vertex -157 29 139
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -192 -22 138
vertex -157 29 139
vertex -157 29 138
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -147 -52 138
vertex -113 -1 138
vertex -113 -1 139
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -147 -52 138
vertex -113 -1 139
vertex -147 -52 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 116 29 93
vertex 117 29 93
vertex 187 -18 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 116 29 93
vertex 187 -18 93
vertex 187 -19 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 116 29 130
vertex 187 -19 130
vertex 187 -18 130
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 116 29 130
vertex 187 -18 130
vertex 117 29 130
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 116 29 93
vertex 187 -19 93
vertex 187 -19 130
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 116 29 93
vertex 187 -19 130
vertex 116 29 130
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 117 29 93
vertex 117 29 130
vertex 187 -18 130
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 117 29 93
vertex 187 -18 130
vertex 187 -18 93
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 116 29 93
vertex 116 29 130
vertex 117 29 130
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 116 29 93
vertex 117 29 130
vertex 117 29 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 187 -19 93
vertex 187 -18 93
vertex 187 -18 130
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 187 -19 93
vertex 187 -18 130
vertex 187 -19 130
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 103 9 93
vertex 174 -39 93
vertex 173 -39 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 103 9 130
vertex 173 -39 130
vertex 174 -39 130
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 103 9 93
vertex 173 -39 93
vertex 173 -39 130
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 103 9 93
vertex 173 -39 130
vertex 103 9 130
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 103 9 93
vertex 103 9 130
vertex 174 -39 130
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 103 9 93
vertex 174 -39 130
vertex 174 -39 93
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 173 -39 93
vertex 174 -39 93
vertex 174 -39 130
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 173 -39 93
vertex 174 -39 130
vertex 173 -39 130
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 123 -5 186
vertex 102 9 186
vertex 129 49 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 123 -5 186
vertex 129 49 186
vertex 150 35 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 123 -5 211
vertex 150 35 211
vertex 129 49 211
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 123 -5 211
vertex 129 49 211
vertex 102 9 211
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 123 -5 186
vertex 150 35 186
vertex 150 35 211
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 123 -5 186
vertex 150 35 211
vertex 123 -5 211
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 102 9 186
vertex 102 9 211
vertex 129 49 211
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 102 9 186
vertex 129 49 211
vertex 129 49 186
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 123 -5 186
vertex 123 -5 211
vertex 102 9 211
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 123 -5 186
vertex 102 9 211
vertex 102 9 186
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 150 35 186
vertex 129 49 186
vertex 129 49 211
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 150 35 186
vertex 129 49 211
vertex 150 35 211
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 105 -180 315
vertex 129 -143 315
vertex 148 -156 315
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 105 -180 315
vertex 148 -156 315
vertex 123 -192 315
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 105 -180 345
vertex 123 -192 345
vertex 148 -156 345
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 105 -180 345
vertex 148 -156 345
vertex 129 -143 345
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 105 -180 315
vertex 123 -192 315
vertex 123 -192 345
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 105 -180 315
vertex 123 -192 345
vertex 105 -180 345
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 129 -143 315
vertex 129 -143 345
vertex 148 -156 345
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 129 -143 315
vertex 148 -156 345
vertex 148 -156 315
endloop
endfacet
facet normal -0.84 0.54 0
outer loop
vertex 105 -180 315
vertex 105 -180 345
vertex 129 -143 345
endloop
endfacet
facet normal -0.84 0.54 0
outer loop
vertex 105 -180 315
vertex 129 -143 345
vertex 129 -143 315
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 123 -192 315
vertex 148 -156 315
vertex 148 -156 345
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 123 -192 315
vertex 148 -156 345
vertex 123 -192 345
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -10 84 138
vertex 25 134 138
vertex 63 109 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -10 84 138
vertex 63 109 138
vertex 29 58 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -10 84 139
vertex 29 58 139
vertex 63 109 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -10 84 139
vertex 63 109 139
vertex 25 134 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -10 84 138
vertex 29 58 138
vertex 29 58 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -10 84 138
vertex 29 58 139
vertex -10 84 139
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex 25 134 138
vertex 25 134 139
vertex 63 109 139
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex 25 134 138
vertex 63 109 139
vertex 63 109 138
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -10 84 138
vertex -10 84 139
vertex 25 134 139
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -10 84 138
vertex 25 134 139
vertex 25 134 138
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 29 58 138
vertex 63 109 138
vertex 63 109 139
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 29 58 138
vertex 63 109 139
vertex 29 58 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 140 -15 138
vertex 185 51 138
vertex 214 31 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 140 -15 138
vertex 214 31 138
vertex 169 -35 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 140 -15 139
vertex 169 -35 139
vertex 214 31 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 140 -15 139
vertex 214 31 139
vertex 185 51 139
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 140 -15 138
vertex 169 -35 138
vertex 169 -35 139
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 140 -15 138
vertex 169 -35 139
vertex 140 -15 139
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 185 51 138
vertex 185 51 139
vertex 214 31 139
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 185 51 138
vertex 214 31 139
vertex 214 31 138
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 140 -15 138
vertex 140 -15 139
vertex 185 51 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 140 -15 138
vertex 185 51 139
vertex 185 51 138
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 169 -35 138
vertex 214 31 138
vertex 214 31 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 169 -35 138
vertex 214 31 139
vertex 169 -35 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -145 -52 139
vertex -112 -2 139
vertex -73 -29 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -145 -52 139
vertex -73 -29 139
vertex -106 -78 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -145 -52 140
vertex -106 -78 140
vertex -73 -29 140
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -145 -52 140
vertex -73 -29 140
vertex -112 -2 140
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -145 -52 139
vertex -106 -78 139
vertex -106 -78 140
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -145 -52 139
vertex -106 -78 140
vertex -145 -52 140
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -112 -2 139
vertex -112 -2 140
vertex -73 -29 140
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -112 -2 139
vertex -73 -29 140
vertex -73 -29 139
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -145 -52 139
vertex -145 -52 140
vertex -112 -2 140
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -145 -52 139
vertex -112 -2 140
vertex -112 -2 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -106 -78 139
vertex -73 -29 139
vertex -73 -29 140
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -106 -78 139
vertex -73 -29 140
vertex -106 -78 140
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 64 -149 186
vertex 77 -130 186
vertex 174 -195 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 64 -149 186
vertex 174 -195 186
vertex 161 -214 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 64 -149 188
vertex 161 -214 188
vertex 174 -195 188
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 64 -149 188
vertex 174 -195 188
vertex 77 -130 188
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 64 -149 186
vertex 161 -214 186
vertex 161 -214 188
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 64 -149 186
vertex 161 -214 188
vertex 64 -149 188
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 77 -130 186
vertex 77 -130 188
vertex 174 -195 188
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 77 -130 186
vertex 174 -195 188
vertex 174 -195 186
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 64 -149 186
vertex 64 -149 188
vertex 77 -130 188
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 64 -149 186
vertex 77 -130 188
vertex 77 -130 186
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 161 -214 186
vertex 174 -195 186
vertex 174 -195 188
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 161 -214 186
vertex 174 -195 188
vertex 161 -214 188
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -37 108 92
vertex -5 156 92
vertex 34 130 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -37 108 92
vertex 34 130 92
vertex 2 82 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -37 108 93
vertex 2 82 93
vertex 34 130 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -37 108 93
vertex 34 130 93
vertex -5 156 93
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -37 108 92
vertex 2 82 92
vertex 2 82 93
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -37 108 92
vertex 2 82 93
vertex -37 108 93
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -5 156 92
vertex -5 156 93
vertex 34 130 93
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -5 156 92
vertex 34 130 93
vertex 34 130 92
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -37 108 92
vertex -37 108 93
vertex -5 156 93
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -37 108 92
vertex -5 156 93
vertex -5 156 92
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 2 82 92
vertex 34 130 92
vertex 34 130 93
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 2 82 92
vertex 34 130 93
vertex 2 82 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -104 -78 138
vertex -71 -29 138
vertex -34 -54 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -104 -78 138
vertex -34 -54 138
vertex -67 -103 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -104 -78 139
vertex -67 -103 139
vertex -34 -54 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -104 -78 139
vertex -34 -54 139
vertex -71 -29 139
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -104 -78 138
vertex -67 -103 138
vertex -67 -103 139
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -104 -78 138
vertex -67 -103 139
vertex -104 -78 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -71 -29 138
vertex -71 -29 139
vertex -34 -54 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -71 -29 138
vertex -34 -54 139
vertex -34 -54 138
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -104 -78 138
vertex -104 -78 139
vertex -71 -29 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -104 -78 138
vertex -71 -29 139
vertex -71 -29 138
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -67 -103 138
vertex -34 -54 138
vertex -34 -54 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -67 -103 138
vertex -34 -54 139
vertex -67 -103 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -15 -105 138
vertex 3 -79 138
vertex 73 -126 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -15 -105 138
vertex 73 -126 138
vertex 55 -152 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -15 -105 139
vertex 55 -152 139
vertex 73 -126 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -15 -105 139
vertex 73 -126 139
vertex 3 -79 139
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -15 -105 138
vertex 55 -152 138
vertex 55 -152 139
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -15 -105 138
vertex 55 -152 139
vertex -15 -105 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 3 -79 138
vertex 3 -79 139
vertex 73 -126 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 3 -79 138
vertex 73 -126 139
vertex 73 -126 138
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -15 -105 138
vertex -15 -105 139
vertex 3 -79 139
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -15 -105 138
vertex 3 -79 139
vertex 3 -79 138
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 55 -152 138
vertex 73 -126 138
vertex 73 -126 139
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 55 -152 138
vertex 73 -126 139
vertex 55 -152 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -9 -95 138
vertex -43 -146 138
vertex -79 -122 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -9 -95 138
vertex -79 -122 138
vertex -45 -71 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -9 -95 139
vertex -45 -71 139
vertex -79 -122 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -9 -95 139
vertex -79 -122 139
vertex -43 -146 139
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -9 -95 138
vertex -45 -71 138
vertex -45 -71 139
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -9 -95 138
vertex -45 -71 139
vertex -9 -95 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -43 -146 138
vertex -43 -146 139
vertex -79 -122 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -43 -146 138
vertex -79 -122 139
vertex -79 -122 138
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -9 -95 138
vertex -9 -95 139
vertex -43 -146 139
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -9 -95 138
vertex -43 -146 139
vertex -43 -146 138
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -45 -71 138
vertex -79 -122 138
vertex -79 -122 139
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -45 -71 138
vertex -79 -122 139
vertex -45 -71 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 39 51 92
vertex 73 102 92
vertex 107 79 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 39 51 92
vertex 107 79 92
vertex 73 28 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 39 51 93
vertex 73 28 93
vertex 107 79 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 39 51 93
vertex 107 79 93
vertex 73 102 93
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 39 51 92
vertex 73 28 92
vertex 73 28 93
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 39 51 92
vertex 73 28 93
vertex 39 51 93
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 73 102 92
vertex 73 102 93
vertex 107 79 93
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 73 102 92
vertex 107 79 93
vertex 107 79 92
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 39 51 92
vertex 39 51 93
vertex 73 102 93
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 39 51 92
vertex 73 102 93
vertex 73 102 92
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 73 28 92
vertex 107 79 92
vertex 107 79 93
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 73 28 92
vertex 107 79 93
vertex 73 28 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 20 64 232
vertex 52 111 232
vertex 88 87 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 20 64 232
vertex 88 87 232
vertex 56 40 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 20 64 233
vertex 56 40 233
vertex 88 87 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 20 64 233
vertex 88 87 233
vertex 52 111 233
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 20 64 232
vertex 56 40 232
vertex 56 40 233
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 20 64 232
vertex 56 40 233
vertex 20 64 233
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 52 111 232
vertex 52 111 233
vertex 88 87 233
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 52 111 232
vertex 88 87 233
vertex 88 87 232
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 20 64 232
vertex 20 64 233
vertex 52 111 233
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 20 64 232
vertex 52 111 233
vertex 52 111 232
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 56 40 232
vertex 88 87 232
vertex 88 87 233
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 56 40 232
vertex 88 87 233
vertex 56 40 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 22 -141 233
vertex 44 -108 233
vertex 63 -120 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 22 -141 233
vertex 63 -120 233
vertex 40 -153 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 22 -141 258
vertex 40 -153 258
vertex 63 -120 258
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 22 -141 258
vertex 63 -120 258
vertex 44 -108 258
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 22 -141 233
vertex 40 -153 233
vertex 40 -153 258
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 22 -141 233
vertex 40 -153 258
vertex 22 -141 258
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 44 -108 233
vertex 44 -108 258
vertex 63 -120 258
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 44 -108 233
vertex 63 -120 258
vertex 63 -120 233
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 22 -141 233
vertex 22 -141 258
vertex 44 -108 258
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 22 -141 233
vertex 44 -108 258
vertex 44 -108 233
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 40 -153 233
vertex 63 -120 233
vertex 63 -120 258
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 40 -153 233
vertex 63 -120 258
vertex 40 -153 258
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 102 8 92
vertex 117 30 92
vertex 188 -18 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 102 8 92
vertex 188 -18 92
vertex 173 -40 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 102 8 93
vertex 173 -40 93
vertex 188 -18 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 102 8 93
vertex 188 -18 93
vertex 117 30 93
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 102 8 92
vertex 173 -40 92
vertex 173 -40 93
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 102 8 92
vertex 173 -40 93
vertex 102 8 93
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 117 30 92
vertex 117 30 93
vertex 188 -18 93
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 117 30 92
vertex 188 -18 93
vertex 188 -18 92
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 102 8 92
vertex 102 8 93
vertex 117 30 93
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 102 8 92
vertex 117 30 93
vertex 117 30 92
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 173 -40 92
vertex 188 -18 92
vertex 188 -18 93
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 173 -40 92
vertex 188 -18 93
vertex 173 -40 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -14 -105 139
vertex 3 -80 139
vertex 66 -122 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -14 -105 139
vertex 66 -122 139
vertex 49 -147 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -14 -105 140
vertex 49 -147 140
vertex 66 -122 140
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -14 -105 140
vertex 66 -122 140
vertex 3 -80 140
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -14 -105 139
vertex 49 -147 139
vertex 49 -147 140
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -14 -105 139
vertex 49 -147 140
vertex -14 -105 140
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 3 -80 139
vertex 3 -80 140
vertex 66 -122 140
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 3 -80 139
vertex 66 -122 140
vertex 66 -122 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -14 -105 139
vertex -14 -105 140
vertex 3 -80 140
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -14 -105 139
vertex 3 -80 140
vertex 3 -80 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 49 -147 139
vertex 66 -122 139
vertex 66 -122 140
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 49 -147 139
vertex 66 -122 140
vertex 49 -147 140
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -325 43 185
vertex -234 178 185
vertex -231 176 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -325 43 185
vertex -231 176 185
vertex -322 41 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -325 43 195
vertex -322 41 195
vertex -231 176 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -325 43 195
vertex -231 176 195
vertex -234 178 195
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -325 43 185
vertex -322 41 185
vertex -322 41 195
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -325 43 185
vertex -322 41 195
vertex -325 43 195
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -234 178 185
vertex -234 178 195
vertex -231 176 195
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -234 178 185
vertex -231 176 195
vertex -231 176 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -325 43 185
vertex -325 43 195
vertex -234 178 195
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -325 43 185
vertex -234 178 195
vertex -234 178 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -322 41 185
vertex -231 176 185
vertex -231 176 195
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -322 41 185
vertex -231 176 195
vertex -322 41 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -262 0 185
vertex -171 135 185
vertex -168 133 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -262 0 185
vertex -168 133 185
vertex -259 -2 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -262 0 195
vertex -259 -2 195
vertex -168 133 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -262 0 195
vertex -168 133 195
vertex -171 135 195
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -262 0 185
vertex -259 -2 185
vertex -259 -2 195
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -262 0 185
vertex -259 -2 195
vertex -262 0 195
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -171 135 185
vertex -171 135 195
vertex -168 133 195
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -171 135 185
vertex -168 133 195
vertex -168 133 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -262 0 185
vertex -262 0 195
vertex -171 135 195
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -262 0 185
vertex -171 135 195
vertex -171 135 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -259 -2 185
vertex -168 133 185
vertex -168 133 195
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -259 -2 185
vertex -168 133 195
vertex -259 -2 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -199 -42 185
vertex -108 93 185
vertex -105 91 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -199 -42 185
vertex -105 91 185
vertex -196 -44 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -199 -42 195
vertex -196 -44 195
vertex -105 91 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -199 -42 195
vertex -105 91 195
vertex -108 93 195
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -199 -42 185
vertex -196 -44 185
vertex -196 -44 195
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -199 -42 185
vertex -196 -44 195
vertex -199 -42 195
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -108 93 185
vertex -108 93 195
vertex -105 91 195
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -108 93 185
vertex -105 91 195
vertex -105 91 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -199 -42 185
vertex -199 -42 195
vertex -108 93 195
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -199 -42 185
vertex -108 93 195
vertex -108 93 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -196 -44 185
vertex -105 91 185
vertex -105 91 195
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -196 -44 185
vertex -105 91 195
vertex -196 -44 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -145 -79 185
vertex -54 56 185
vertex -51 54 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -145 -79 185
vertex -51 54 185
vertex -142 -81 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -145 -79 195
vertex -142 -81 195
vertex -51 54 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -145 -79 195
vertex -51 54 195
vertex -54 56 195
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -145 -79 185
vertex -142 -81 185
vertex -142 -81 195
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -145 -79 185
vertex -142 -81 195
vertex -145 -79 195
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -54 56 185
vertex -54 56 195
vertex -51 54 195
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -54 56 185
vertex -51 54 195
vertex -51 54 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -145 -79 185
vertex -145 -79 195
vertex -54 56 195
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -145 -79 185
vertex -54 56 195
vertex -54 56 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -142 -81 185
vertex -51 54 185
vertex -51 54 195
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -142 -81 185
vertex -51 54 195
vertex -142 -81 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -51 116 128
vertex -70 129 128
vertex -31 187 128
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -51 116 128
vertex -31 187 128
vertex -12 174 128
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -51 116 134
vertex -12 174 134
vertex -31 187 134
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -51 116 134
vertex -31 187 134
vertex -70 129 134
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -51 116 128
vertex -12 174 128
vertex -12 174 134
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -51 116 128
vertex -12 174 134
vertex -51 116 134
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -70 129 128
vertex -70 129 134
vertex -31 187 134
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -70 129 128
vertex -31 187 134
vertex -31 187 128
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -51 116 128
vertex -51 116 134
vertex -70 129 134
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -51 116 128
vertex -70 129 134
vertex -70 129 128
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -12 174 128
vertex -31 187 128
vertex -31 187 134
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -12 174 128
vertex -31 187 134
vertex -12 174 134
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 103 9 93
vertex 117 29 93
vertex 187 -18 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 103 9 93
vertex 187 -18 93
vertex 173 -39 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 103 9 93
vertex 173 -39 93
vertex 187 -18 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 103 9 93
vertex 187 -18 93
vertex 117 29 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 103 9 130
vertex 117 29 130
vertex 187 -18 130
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 103 9 130
vertex 187 -18 130
vertex 173 -39 130
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 103 9 131
vertex 173 -39 131
vertex 187 -18 131
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 103 9 131
vertex 187 -18 131
vertex 117 29 131
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 103 9 130
vertex 173 -39 130
vertex 173 -39 131
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 103 9 130
vertex 173 -39 131
vertex 103 9 131
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 117 29 130
vertex 117 29 131
vertex 187 -18 131
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 117 29 130
vertex 187 -18 131
vertex 187 -18 130
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 103 9 130
vertex 103 9 131
vertex 117 29 131
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 103 9 130
vertex 117 29 131
vertex 117 29 130
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 173 -39 130
vertex 187 -18 130
vertex 187 -18 131
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 173 -39 130
vertex 187 -18 131
vertex 173 -39 131
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -329 41 276
vertex -162 290 276
vertex -159 288 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -329 41 276
vertex -159 288 276
vertex -326 40 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -329 41 280
vertex -326 40 280
vertex -159 288 280
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -329 41 280
vertex -159 288 280
vertex -162 290 280
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -329 41 276
vertex -326 40 276
vertex -326 40 280
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -329 41 276
vertex -326 40 280
vertex -329 41 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -162 290 276
vertex -162 290 280
vertex -159 288 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -162 290 276
vertex -159 288 280
vertex -159 288 276
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -329 41 276
vertex -329 41 280
vertex -162 290 280
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -329 41 276
vertex -162 290 280
vertex -162 290 276
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -326 40 276
vertex -159 288 276
vertex -159 288 280
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -326 40 276
vertex -159 288 280
vertex -326 40 280
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -266 -1 276
vertex -99 247 276
vertex -96 245 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -266 -1 276
vertex -96 245 276
vertex -263 -3 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -266 -1 280
vertex -263 -3 280
vertex -96 245 280
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -266 -1 280
vertex -96 245 280
vertex -99 247 280
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -266 -1 276
vertex -263 -3 276
vertex -263 -3 280
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -266 -1 276
vertex -263 -3 280
vertex -266 -1 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -99 247 276
vertex -99 247 280
vertex -96 245 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -99 247 276
vertex -96 245 280
vertex -96 245 276
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -266 -1 276
vertex -266 -1 280
vertex -99 247 280
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -266 -1 276
vertex -99 247 280
vertex -99 247 276
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -263 -3 276
vertex -96 245 276
vertex -96 245 280
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -263 -3 276
vertex -96 245 280
vertex -263 -3 280
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -203 -44 276
vertex -36 205 276
vertex -33 203 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -203 -44 276
vertex -33 203 276
vertex -200 -45 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -203 -44 280
vertex -200 -45 280
vertex -33 203 280
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -203 -44 280
vertex -33 203 280
vertex -36 205 280
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -203 -44 276
vertex -200 -45 276
vertex -200 -45 280
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -203 -44 276
vertex -200 -45 280
vertex -203 -44 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -36 205 276
vertex -36 205 280
vertex -33 203 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -36 205 276
vertex -33 203 280
vertex -33 203 276
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -203 -44 276
vertex -203 -44 280
vertex -36 205 280
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -203 -44 276
vertex -36 205 280
vertex -36 205 276
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -200 -45 276
vertex -33 203 276
vertex -33 203 280
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -200 -45 276
vertex -33 203 280
vertex -200 -45 280
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -149 -80 276
vertex 18 168 276
vertex 21 166 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -149 -80 276
vertex 21 166 276
vertex -146 -82 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -149 -80 280
vertex -146 -82 280
vertex 21 166 280
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -149 -80 280
vertex 21 166 280
vertex 18 168 280
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -149 -80 276
vertex -146 -82 276
vertex -146 -82 280
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -149 -80 276
vertex -146 -82 280
vertex -149 -80 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 18 168 276
vertex 18 168 280
vertex 21 166 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 18 168 276
vertex 21 166 280
vertex 21 166 276
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -149 -80 276
vertex -149 -80 280
vertex 18 168 280
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -149 -80 276
vertex 18 168 280
vertex 18 168 276
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -146 -82 276
vertex 21 166 276
vertex 21 166 280
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -146 -82 276
vertex 21 166 280
vertex -146 -82 280
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -42 -152 276
vertex 125 96 276
vertex 128 94 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -42 -152 276
vertex 128 94 276
vertex -40 -154 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -42 -152 280
vertex -40 -154 280
vertex 128 94 280
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -42 -152 280
vertex 128 94 280
vertex 125 96 280
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -42 -152 276
vertex -40 -154 276
vertex -40 -154 280
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -42 -152 276
vertex -40 -154 280
vertex -42 -152 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 125 96 276
vertex 125 96 280
vertex 128 94 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 125 96 276
vertex 128 94 280
vertex 128 94 276
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -42 -152 276
vertex -42 -152 280
vertex 125 96 280
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -42 -152 276
vertex 125 96 280
vertex 125 96 276
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -40 -154 276
vertex 128 94 276
vertex 128 94 280
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -40 -154 276
vertex 128 94 280
vertex -40 -154 280
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 22 -195 276
vertex 189 53 276
vertex 192 51 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 22 -195 276
vertex 192 51 276
vertex 24 -197 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 22 -195 280
vertex 24 -197 280
vertex 192 51 280
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 22 -195 280
vertex 192 51 280
vertex 189 53 280
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex 22 -195 276
vertex 24 -197 276
vertex 24 -197 280
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex 22 -195 276
vertex 24 -197 280
vertex 22 -195 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 189 53 276
vertex 189 53 280
vertex 192 51 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 189 53 276
vertex 192 51 280
vertex 192 51 276
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 22 -195 276
vertex 22 -195 280
vertex 189 53 280
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 22 -195 276
vertex 189 53 280
vertex 189 53 276
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 24 -197 276
vertex 192 51 276
vertex 192 51 280
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 24 -197 276
vertex 192 51 280
vertex 24 -197 280
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 57 -219 276
vertex 225 29 276
vertex 227 27 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 57 -219 276
vertex 227 27 276
vertex 60 -221 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 57 -219 280
vertex 60 -221 280
vertex 227 27 280
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 57 -219 280
vertex 227 27 280
vertex 225 29 280
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 57 -219 276
vertex 60 -221 276
vertex 60 -221 280
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 57 -219 276
vertex 60 -221 280
vertex 57 -219 280
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex 225 29 276
vertex 225 29 280
vertex 227 27 280
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex 225 29 276
vertex 227 27 280
vertex 227 27 276
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 57 -219 276
vertex 57 -219 280
vertex 225 29 280
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 57 -219 276
vertex 225 29 280
vertex 225 29 276
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 60 -221 276
vertex 227 27 276
vertex 227 27 280
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 60 -221 276
vertex 227 27 280
vertex 60 -221 280
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 108 -254 276
vertex 276 -5 276
vertex 278 -7 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 108 -254 276
vertex 278 -7 276
vertex 111 -255 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 108 -254 280
vertex 111 -255 280
vertex 278 -7 280
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 108 -254 280
vertex 278 -7 280
vertex 276 -5 280
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex 108 -254 276
vertex 111 -255 276
vertex 111 -255 280
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex 108 -254 276
vertex 111 -255 280
vertex 108 -254 280
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex 276 -5 276
vertex 276 -5 280
vertex 278 -7 280
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex 276 -5 276
vertex 278 -7 280
vertex 278 -7 276
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 108 -254 276
vertex 108 -254 280
vertex 276 -5 280
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 108 -254 276
vertex 276 -5 280
vertex 276 -5 276
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 111 -255 276
vertex 278 -7 276
vertex 278 -7 280
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 111 -255 276
vertex 278 -7 280
vertex 111 -255 280
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 160 -288 276
vertex 327 -40 276
vertex 330 -42 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 160 -288 276
vertex 330 -42 276
vertex 163 -290 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 160 -288 280
vertex 163 -290 280
vertex 330 -42 280
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 160 -288 280
vertex 330 -42 280
vertex 327 -40 280
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 160 -288 276
vertex 163 -290 276
vertex 163 -290 280
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 160 -288 276
vertex 163 -290 280
vertex 160 -288 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 327 -40 276
vertex 327 -40 280
vertex 330 -42 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 327 -40 276
vertex 330 -42 280
vertex 330 -42 276
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 160 -288 276
vertex 160 -288 280
vertex 327 -40 280
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 160 -288 276
vertex 327 -40 280
vertex 327 -40 276
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 163 -290 276
vertex 330 -42 276
vertex 330 -42 280
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 163 -290 276
vertex 330 -42 280
vertex 163 -290 280
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -44 -110 185
vertex -15 -67 185
vertex 17 -89 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -44 -110 185
vertex 17 -89 185
vertex -12 -132 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -44 -110 186
vertex -12 -132 186
vertex 17 -89 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -44 -110 186
vertex 17 -89 186
vertex -15 -67 186
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -44 -110 185
vertex -12 -132 185
vertex -12 -132 186
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -44 -110 185
vertex -12 -132 186
vertex -44 -110 186
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -15 -67 185
vertex -15 -67 186
vertex 17 -89 186
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -15 -67 185
vertex 17 -89 186
vertex 17 -89 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -44 -110 185
vertex -44 -110 186
vertex -15 -67 186
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -44 -110 185
vertex -15 -67 186
vertex -15 -67 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -12 -132 185
vertex 17 -89 185
vertex 17 -89 186
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -12 -132 185
vertex 17 -89 186
vertex -12 -132 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -327 44 185
vertex -236 179 185
vertex -234 178 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -327 44 185
vertex -234 178 185
vertex -325 43 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -327 44 195
vertex -325 43 195
vertex -234 178 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -327 44 195
vertex -234 178 195
vertex -236 179 195
endloop
endfacet
facet normal -0.45 -0.89 0
outer loop
vertex -327 44 185
vertex -325 43 185
vertex -325 43 195
endloop
endfacet
facet normal -0.45 -0.89 0
outer loop
vertex -327 44 185
vertex -325 43 195
vertex -327 44 195
endloop
endfacet
facet normal 0.45 0.89 0
outer loop
vertex -236 179 185
vertex -236 179 195
vertex -234 178 195
endloop
endfacet
facet normal 0.45 0.89 0
outer loop
vertex -236 179 185
vertex -234 178 195
vertex -234 178 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -327 44 185
vertex -327 44 195
vertex -236 179 195
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -327 44 185
vertex -236 179 195
vertex -236 179 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -325 43 185
vertex -234 178 185
vertex -234 178 195
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -325 43 185
vertex -234 178 195
vertex -325 43 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -264 2 185
vertex -173 137 185
vertex -171 135 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -264 2 185
vertex -171 135 185
vertex -262 0 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -264 2 195
vertex -262 0 195
vertex -171 135 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -264 2 195
vertex -171 135 195
vertex -173 137 195
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -264 2 185
vertex -262 0 185
vertex -262 0 195
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -264 2 185
vertex -262 0 195
vertex -264 2 195
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -173 137 185
vertex -173 137 195
vertex -171 135 195
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -173 137 185
vertex -171 135 195
vertex -171 135 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -264 2 185
vertex -264 2 195
vertex -173 137 195
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -264 2 185
vertex -173 137 195
vertex -173 137 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -262 0 185
vertex -171 135 185
vertex -171 135 195
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -262 0 185
vertex -171 135 195
vertex -262 0 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -201 -41 185
vertex -110 94 185
vertex -108 93 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -201 -41 185
vertex -108 93 185
vertex -199 -42 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -201 -41 195
vertex -199 -42 195
vertex -108 93 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -201 -41 195
vertex -108 93 195
vertex -110 94 195
endloop
endfacet
facet normal -0.45 -0.89 0
outer loop
vertex -201 -41 185
vertex -199 -42 185
vertex -199 -42 195
endloop
endfacet
facet normal -0.45 -0.89 0
outer loop
vertex -201 -41 185
vertex -199 -42 195
vertex -201 -41 195
endloop
endfacet
facet normal 0.45 0.89 0
outer loop
vertex -110 94 185
vertex -110 94 195
vertex -108 93 195
endloop
endfacet
facet normal 0.45 0.89 0
outer loop
vertex -110 94 185
vertex -108 93 195
vertex -108 93 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -201 -41 185
vertex -201 -41 195
vertex -110 94 195
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -201 -41 185
vertex -110 94 195
vertex -110 94 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -199 -42 185
vertex -108 93 185
vertex -108 93 195
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -199 -42 185
vertex -108 93 195
vertex -199 -42 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -147 -77 185
vertex -56 58 185
vertex -54 56 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -147 -77 185
vertex -54 56 185
vertex -145 -79 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -147 -77 195
vertex -145 -79 195
vertex -54 56 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -147 -77 195
vertex -54 56 195
vertex -56 58 195
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -147 -77 185
vertex -145 -79 185
vertex -145 -79 195
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -147 -77 185
vertex -145 -79 195
vertex -147 -77 195
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -56 58 185
vertex -56 58 195
vertex -54 56 195
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -56 58 185
vertex -54 56 195
vertex -54 56 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -147 -77 185
vertex -147 -77 195
vertex -56 58 195
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -147 -77 185
vertex -56 58 195
vertex -56 58 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -145 -79 185
vertex -54 56 185
vertex -54 56 195
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -145 -79 185
vertex -54 56 195
vertex -145 -79 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -43 -110 186
vertex -15 -68 186
vertex 16 -89 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -43 -110 186
vertex 16 -89 186
vertex -12 -131 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -43 -110 188
vertex -12 -131 188
vertex 16 -89 188
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -43 -110 188
vertex 16 -89 188
vertex -15 -68 188
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -43 -110 186
vertex -12 -131 186
vertex -12 -131 188
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -43 -110 186
vertex -12 -131 188
vertex -43 -110 188
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -15 -68 186
vertex -15 -68 188
vertex 16 -89 188
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -15 -68 186
vertex 16 -89 188
vertex 16 -89 186
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -43 -110 186
vertex -43 -110 188
vertex -15 -68 188
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -43 -110 186
vertex -15 -68 188
vertex -15 -68 186
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -12 -131 186
vertex 16 -89 186
vertex 16 -89 188
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -12 -131 186
vertex 16 -89 188
vertex -12 -131 188
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 92 -198 314
vertex 134 -135 314
vertex 153 -148 314
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 92 -198 314
vertex 153 -148 314
vertex 111 -211 314
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 92 -198 315
vertex 111 -211 315
vertex 153 -148 315
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 92 -198 315
vertex 153 -148 315
vertex 134 -135 315
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 92 -198 314
vertex 111 -211 314
vertex 111 -211 315
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 92 -198 314
vertex 111 -211 315
vertex 92 -198 315
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 134 -135 314
vertex 134 -135 315
vertex 153 -148 315
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 134 -135 314
vertex 153 -148 315
vertex 153 -148 314
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 92 -198 314
vertex 92 -198 315
vertex 134 -135 315
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 92 -198 314
vertex 134 -135 315
vertex 134 -135 314
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 111 -211 314
vertex 153 -148 314
vertex 153 -148 315
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 111 -211 314
vertex 153 -148 315
vertex 111 -211 315
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 148 -276 89
vertex 194 -208 89
vertex 210 -219 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 148 -276 89
vertex 210 -219 89
vertex 164 -287 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 148 -276 92
vertex 164 -287 92
vertex 210 -219 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 148 -276 92
vertex 210 -219 92
vertex 194 -208 92
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 148 -276 89
vertex 164 -287 89
vertex 164 -287 92
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 148 -276 89
vertex 164 -287 92
vertex 148 -276 92
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 194 -208 89
vertex 194 -208 92
vertex 210 -219 92
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 194 -208 89
vertex 210 -219 92
vertex 210 -219 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 148 -276 89
vertex 148 -276 92
vertex 194 -208 92
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 148 -276 89
vertex 194 -208 92
vertex 194 -208 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 164 -287 89
vertex 210 -219 89
vertex 210 -219 92
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 164 -287 89
vertex 210 -219 92
vertex 164 -287 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 265 -102 89
vertex 312 -34 89
vertex 328 -45 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 265 -102 89
vertex 328 -45 89
vertex 282 -113 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 265 -102 92
vertex 282 -113 92
vertex 328 -45 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 265 -102 92
vertex 328 -45 92
vertex 312 -34 92
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 265 -102 89
vertex 282 -113 89
vertex 282 -113 92
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 265 -102 89
vertex 282 -113 92
vertex 265 -102 92
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 312 -34 89
vertex 312 -34 92
vertex 328 -45 92
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 312 -34 89
vertex 328 -45 92
vertex 328 -45 89
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 265 -102 89
vertex 265 -102 92
vertex 312 -34 92
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 265 -102 89
vertex 312 -34 92
vertex 312 -34 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 282 -113 89
vertex 328 -45 89
vertex 328 -45 92
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 282 -113 89
vertex 328 -45 92
vertex 282 -113 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 148 -276 136
vertex 194 -208 136
vertex 210 -219 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 148 -276 136
vertex 210 -219 136
vertex 164 -287 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 148 -276 138
vertex 164 -287 138
vertex 210 -219 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 148 -276 138
vertex 210 -219 138
vertex 194 -208 138
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 148 -276 136
vertex 164 -287 136
vertex 164 -287 138
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 148 -276 136
vertex 164 -287 138
vertex 148 -276 138
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 194 -208 136
vertex 194 -208 138
vertex 210 -219 138
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 194 -208 136
vertex 210 -219 138
vertex 210 -219 136
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 148 -276 136
vertex 148 -276 138
vertex 194 -208 138
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 148 -276 136
vertex 194 -208 138
vertex 194 -208 136
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 164 -287 136
vertex 210 -219 136
vertex 210 -219 138
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 164 -287 136
vertex 210 -219 138
vertex 164 -287 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 265 -102 136
vertex 312 -34 136
vertex 328 -45 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 265 -102 136
vertex 328 -45 136
vertex 282 -113 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 265 -102 138
vertex 282 -113 138
vertex 328 -45 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 265 -102 138
vertex 328 -45 138
vertex 312 -34 138
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 265 -102 136
vertex 282 -113 136
vertex 282 -113 138
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 265 -102 136
vertex 282 -113 138
vertex 265 -102 138
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 312 -34 136
vertex 312 -34 138
vertex 328 -45 138
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 312 -34 136
vertex 328 -45 138
vertex 328 -45 136
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 265 -102 136
vertex 265 -102 138
vertex 312 -34 138
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 265 -102 136
vertex 312 -34 138
vertex 312 -34 136
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 282 -113 136
vertex 328 -45 136
vertex 328 -45 138
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 282 -113 136
vertex 328 -45 138
vertex 282 -113 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 265 -102 183
vertex 312 -34 183
vertex 328 -45 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 265 -102 183
vertex 328 -45 183
vertex 282 -113 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 265 -102 185
vertex 282 -113 185
vertex 328 -45 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 265 -102 185
vertex 328 -45 185
vertex 312 -34 185
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 265 -102 183
vertex 282 -113 183
vertex 282 -113 185
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 265 -102 183
vertex 282 -113 185
vertex 265 -102 185
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 312 -34 183
vertex 312 -34 185
vertex 328 -45 185
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 312 -34 183
vertex 328 -45 185
vertex 328 -45 183
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 265 -102 183
vertex 265 -102 185
vertex 312 -34 185
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 265 -102 183
vertex 312 -34 185
vertex 312 -34 183
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 282 -113 183
vertex 328 -45 183
vertex 328 -45 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 282 -113 183
vertex 328 -45 185
vertex 282 -113 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 265 -102 230
vertex 312 -34 230
vertex 328 -45 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 265 -102 230
vertex 328 -45 230
vertex 282 -113 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 265 -102 232
vertex 282 -113 232
vertex 328 -45 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 265 -102 232
vertex 328 -45 232
vertex 312 -34 232
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 265 -102 230
vertex 282 -113 230
vertex 282 -113 232
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 265 -102 230
vertex 282 -113 232
vertex 265 -102 232
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 312 -34 230
vertex 312 -34 232
vertex 328 -45 232
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 312 -34 230
vertex 328 -45 232
vertex 328 -45 230
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 265 -102 230
vertex 265 -102 232
vertex 312 -34 232
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 265 -102 230
vertex 312 -34 232
vertex 312 -34 230
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 282 -113 230
vertex 328 -45 230
vertex 328 -45 232
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 282 -113 230
vertex 328 -45 232
vertex 282 -113 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -290 50 143
vertex -260 95 143
vertex -233 77 143
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -290 50 143
vertex -233 77 143
vertex -264 32 143
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -290 50 144
vertex -264 32 144
vertex -233 77 144
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -290 50 144
vertex -233 77 144
vertex -260 95 144
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -290 50 143
vertex -264 32 143
vertex -264 32 144
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -290 50 143
vertex -264 32 144
vertex -290 50 144
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -260 95 143
vertex -260 95 144
vertex -233 77 144
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -260 95 143
vertex -233 77 144
vertex -233 77 143
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -290 50 143
vertex -290 50 144
vertex -260 95 144
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -290 50 143
vertex -260 95 144
vertex -260 95 143
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -264 32 143
vertex -233 77 143
vertex -233 77 144
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -264 32 143
vertex -233 77 144
vertex -264 32 144
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -329 41 0
vertex -327 44 0
vertex -325 42 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -329 41 0
vertex -325 42 0
vertex -326 40 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -329 41 276
vertex -326 40 276
vertex -325 42 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -329 41 276
vertex -325 42 276
vertex -327 44 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -329 41 0
vertex -326 40 0
vertex -326 40 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -329 41 0
vertex -326 40 276
vertex -329 41 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -327 44 0
vertex -327 44 276
vertex -325 42 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -327 44 0
vertex -325 42 276
vertex -325 42 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -329 41 0
vertex -329 41 276
vertex -327 44 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -329 41 0
vertex -327 44 276
vertex -327 44 0
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -326 40 0
vertex -325 42 0
vertex -325 42 276
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -326 40 0
vertex -325 42 276
vertex -326 40 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -266 -1 0
vertex -264 2 0
vertex -262 0 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -266 -1 0
vertex -262 0 0
vertex -263 -3 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -266 -1 276
vertex -263 -3 276
vertex -262 0 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -266 -1 276
vertex -262 0 276
vertex -264 2 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -266 -1 0
vertex -263 -3 0
vertex -263 -3 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -266 -1 0
vertex -263 -3 276
vertex -266 -1 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -264 2 0
vertex -264 2 276
vertex -262 0 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -264 2 0
vertex -262 0 276
vertex -262 0 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -266 -1 0
vertex -266 -1 276
vertex -264 2 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -266 -1 0
vertex -264 2 276
vertex -264 2 0
endloop
endfacet
facet normal 0.95 -0.32 0
outer loop
vertex -263 -3 0
vertex -262 0 0
vertex -262 0 276
endloop
endfacet
facet normal 0.95 -0.32 0
outer loop
vertex -263 -3 0
vertex -262 0 276
vertex -263 -3 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -203 -44 0
vertex -201 -41 0
vertex -199 -43 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -203 -44 0
vertex -199 -43 0
vertex -200 -45 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -203 -44 276
vertex -200 -45 276
vertex -199 -43 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -203 -44 276
vertex -199 -43 276
vertex -201 -41 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -203 -44 0
vertex -200 -45 0
vertex -200 -45 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -203 -44 0
vertex -200 -45 276
vertex -203 -44 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -201 -41 0
vertex -201 -41 276
vertex -199 -43 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -201 -41 0
vertex -199 -43 276
vertex -199 -43 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -203 -44 0
vertex -203 -44 276
vertex -201 -41 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -203 -44 0
vertex -201 -41 276
vertex -201 -41 0
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -200 -45 0
vertex -199 -43 0
vertex -199 -43 276
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -200 -45 0
vertex -199 -43 276
vertex -200 -45 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -149 -80 0
vertex -147 -77 0
vertex -145 -79 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -149 -80 0
vertex -145 -79 0
vertex -146 -82 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -149 -80 276
vertex -146 -82 276
vertex -145 -79 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -149 -80 276
vertex -145 -79 276
vertex -147 -77 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -149 -80 0
vertex -146 -82 0
vertex -146 -82 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -149 -80 0
vertex -146 -82 276
vertex -149 -80 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -147 -77 0
vertex -147 -77 276
vertex -145 -79 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -147 -77 0
vertex -145 -79 276
vertex -145 -79 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -149 -80 0
vertex -149 -80 276
vertex -147 -77 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -149 -80 0
vertex -147 -77 276
vertex -147 -77 0
endloop
endfacet
facet normal 0.95 -0.32 0
outer loop
vertex -146 -82 0
vertex -145 -79 0
vertex -145 -79 276
endloop
endfacet
facet normal 0.95 -0.32 0
outer loop
vertex -146 -82 0
vertex -145 -79 276
vertex -146 -82 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -42 -152 0
vertex -40 -149 0
vertex -38 -151 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -42 -152 0
vertex -38 -151 0
vertex -40 -154 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -42 -152 276
vertex -40 -154 276
vertex -38 -151 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -42 -152 276
vertex -38 -151 276
vertex -40 -149 276
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -42 -152 0
vertex -40 -154 0
vertex -40 -154 276
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -42 -152 0
vertex -40 -154 276
vertex -42 -152 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -40 -149 0
vertex -40 -149 276
vertex -38 -151 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -40 -149 0
vertex -38 -151 276
vertex -38 -151 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -42 -152 0
vertex -42 -152 276
vertex -40 -149 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -42 -152 0
vertex -40 -149 276
vertex -40 -149 0
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -40 -154 0
vertex -38 -151 0
vertex -38 -151 276
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -40 -154 0
vertex -38 -151 276
vertex -40 -154 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 22 -195 0
vertex 23 -192 0
vertex 26 -194 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 22 -195 0
vertex 26 -194 0
vertex 24 -197 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 22 -195 276
vertex 24 -197 276
vertex 26 -194 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 22 -195 276
vertex 26 -194 276
vertex 23 -192 276
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex 22 -195 0
vertex 24 -197 0
vertex 24 -197 276
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex 22 -195 0
vertex 24 -197 276
vertex 22 -195 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 23 -192 0
vertex 23 -192 276
vertex 26 -194 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 23 -192 0
vertex 26 -194 276
vertex 26 -194 0
endloop
endfacet
facet normal -0.95 0.32 0
outer loop
vertex 22 -195 0
vertex 22 -195 276
vertex 23 -192 276
endloop
endfacet
facet normal -0.95 0.32 0
outer loop
vertex 22 -195 0
vertex 23 -192 276
vertex 23 -192 0
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 24 -197 0
vertex 26 -194 0
vertex 26 -194 276
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 24 -197 0
vertex 26 -194 276
vertex 24 -197 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 57 -219 0
vertex 59 -216 0
vertex 62 -218 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 57 -219 0
vertex 62 -218 0
vertex 60 -221 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 57 -219 276
vertex 60 -221 276
vertex 62 -218 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 57 -219 276
vertex 62 -218 276
vertex 59 -216 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 57 -219 0
vertex 60 -221 0
vertex 60 -221 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 57 -219 0
vertex 60 -221 276
vertex 57 -219 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 59 -216 0
vertex 59 -216 276
vertex 62 -218 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 59 -216 0
vertex 62 -218 276
vertex 62 -218 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 57 -219 0
vertex 57 -219 276
vertex 59 -216 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 57 -219 0
vertex 59 -216 276
vertex 59 -216 0
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 60 -221 0
vertex 62 -218 0
vertex 62 -218 276
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 60 -221 0
vertex 62 -218 276
vertex 60 -221 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 108 -254 0
vertex 110 -251 0
vertex 113 -253 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 108 -254 0
vertex 113 -253 0
vertex 111 -255 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 108 -254 276
vertex 111 -255 276
vertex 113 -253 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 108 -254 276
vertex 113 -253 276
vertex 110 -251 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex 108 -254 0
vertex 111 -255 0
vertex 111 -255 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex 108 -254 0
vertex 111 -255 276
vertex 108 -254 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 110 -251 0
vertex 110 -251 276
vertex 113 -253 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 110 -251 0
vertex 113 -253 276
vertex 113 -253 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 108 -254 0
vertex 108 -254 276
vertex 110 -251 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 108 -254 0
vertex 110 -251 276
vertex 110 -251 0
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 111 -255 0
vertex 113 -253 0
vertex 113 -253 276
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 111 -255 0
vertex 113 -253 276
vertex 111 -255 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 160 -288 0
vertex 162 -286 0
vertex 165 -288 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 160 -288 0
vertex 165 -288 0
vertex 163 -290 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 160 -288 276
vertex 163 -290 276
vertex 165 -288 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 160 -288 276
vertex 165 -288 276
vertex 162 -286 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 160 -288 0
vertex 163 -290 0
vertex 163 -290 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 160 -288 0
vertex 163 -290 276
vertex 160 -288 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 162 -286 0
vertex 162 -286 276
vertex 165 -288 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 162 -286 0
vertex 165 -288 276
vertex 165 -288 0
endloop
endfacet
facet normal -0.71 0.71 0
outer loop
vertex 160 -288 0
vertex 160 -288 276
vertex 162 -286 276
endloop
endfacet
facet normal -0.71 0.71 0
outer loop
vertex 160 -288 0
vertex 162 -286 276
vertex 162 -286 0
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 163 -290 0
vertex 165 -288 0
vertex 165 -288 276
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 163 -290 0
vertex 165 -288 276
vertex 163 -290 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -164 287 0
vertex -162 290 0
vertex -159 288 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -164 287 0
vertex -159 288 0
vertex -161 285 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -164 287 276
vertex -161 285 276
vertex -159 288 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -164 287 276
vertex -159 288 276
vertex -162 290 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -164 287 0
vertex -161 285 0
vertex -161 285 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -164 287 0
vertex -161 285 276
vertex -164 287 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -162 290 0
vertex -162 290 276
vertex -159 288 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -162 290 0
vertex -159 288 276
vertex -159 288 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -164 287 0
vertex -164 287 276
vertex -162 290 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -164 287 0
vertex -162 290 276
vertex -162 290 0
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -161 285 0
vertex -159 288 0
vertex -159 288 276
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -161 285 0
vertex -159 288 276
vertex -161 285 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 244 0
vertex -99 247 0
vertex -96 245 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 244 0
vertex -96 245 0
vertex -98 243 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 244 276
vertex -98 243 276
vertex -96 245 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 244 276
vertex -96 245 276
vertex -99 247 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -101 244 0
vertex -98 243 0
vertex -98 243 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -101 244 0
vertex -98 243 276
vertex -101 244 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -99 247 0
vertex -99 247 276
vertex -96 245 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -99 247 0
vertex -96 245 276
vertex -96 245 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -101 244 0
vertex -101 244 276
vertex -99 247 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -101 244 0
vertex -99 247 276
vertex -99 247 0
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex -98 243 0
vertex -96 245 0
vertex -96 245 276
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex -98 243 0
vertex -96 245 276
vertex -98 243 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -38 202 0
vertex -36 205 0
vertex -33 203 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -38 202 0
vertex -33 203 0
vertex -35 200 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -38 202 276
vertex -35 200 276
vertex -33 203 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -38 202 276
vertex -33 203 276
vertex -36 205 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -38 202 0
vertex -35 200 0
vertex -35 200 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -38 202 0
vertex -35 200 276
vertex -38 202 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -36 205 0
vertex -36 205 276
vertex -33 203 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -36 205 0
vertex -33 203 276
vertex -33 203 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -38 202 0
vertex -38 202 276
vertex -36 205 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -38 202 0
vertex -36 205 276
vertex -36 205 0
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -35 200 0
vertex -33 203 0
vertex -33 203 276
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -35 200 0
vertex -33 203 276
vertex -35 200 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 16 166 0
vertex 18 168 0
vertex 21 166 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 16 166 0
vertex 21 166 0
vertex 19 164 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 16 166 276
vertex 19 164 276
vertex 21 166 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 16 166 276
vertex 21 166 276
vertex 18 168 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 16 166 0
vertex 19 164 0
vertex 19 164 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 16 166 0
vertex 19 164 276
vertex 16 166 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 18 168 0
vertex 18 168 276
vertex 21 166 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 18 168 0
vertex 21 166 276
vertex 21 166 0
endloop
endfacet
facet normal -0.71 0.71 0
outer loop
vertex 16 166 0
vertex 16 166 276
vertex 18 168 276
endloop
endfacet
facet normal -0.71 0.71 0
outer loop
vertex 16 166 0
vertex 18 168 276
vertex 18 168 0
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 19 164 0
vertex 21 166 0
vertex 21 166 276
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 19 164 0
vertex 21 166 276
vertex 19 164 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 123 93 0
vertex 125 96 0
vertex 128 94 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 123 93 0
vertex 128 94 0
vertex 126 92 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 123 93 276
vertex 126 92 276
vertex 128 94 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 123 93 276
vertex 128 94 276
vertex 125 96 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex 123 93 0
vertex 126 92 0
vertex 126 92 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex 123 93 0
vertex 126 92 276
vertex 123 93 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 125 96 0
vertex 125 96 276
vertex 128 94 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 125 96 0
vertex 128 94 276
vertex 128 94 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 123 93 0
vertex 123 93 276
vertex 125 96 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 123 93 0
vertex 125 96 276
vertex 125 96 0
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 126 92 0
vertex 128 94 0
vertex 128 94 276
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 126 92 0
vertex 128 94 276
vertex 126 92 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 187 50 0
vertex 189 53 0
vertex 192 51 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 187 50 0
vertex 192 51 0
vertex 190 49 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 187 50 276
vertex 190 49 276
vertex 192 51 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 187 50 276
vertex 192 51 276
vertex 189 53 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex 187 50 0
vertex 190 49 0
vertex 190 49 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex 187 50 0
vertex 190 49 276
vertex 187 50 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 189 53 0
vertex 189 53 276
vertex 192 51 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 189 53 0
vertex 192 51 276
vertex 192 51 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 187 50 0
vertex 187 50 276
vertex 189 53 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 187 50 0
vertex 189 53 276
vertex 189 53 0
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 190 49 0
vertex 192 51 0
vertex 192 51 276
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 190 49 0
vertex 192 51 276
vertex 190 49 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 223 26 0
vertex 225 29 0
vertex 227 27 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 223 26 0
vertex 227 27 0
vertex 225 25 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 223 26 276
vertex 225 25 276
vertex 227 27 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 223 26 276
vertex 227 27 276
vertex 225 29 276
endloop
endfacet
facet normal -0.45 -0.89 0
outer loop
vertex 223 26 0
vertex 225 25 0
vertex 225 25 276
endloop
endfacet
facet normal -0.45 -0.89 0
outer loop
vertex 223 26 0
vertex 225 25 276
vertex 223 26 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex 225 29 0
vertex 225 29 276
vertex 227 27 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex 225 29 0
vertex 227 27 276
vertex 227 27 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 223 26 0
vertex 223 26 276
vertex 225 29 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 223 26 0
vertex 225 29 276
vertex 225 29 0
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 225 25 0
vertex 227 27 0
vertex 227 27 276
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 225 25 0
vertex 227 27 276
vertex 225 25 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 274 -8 0
vertex 276 -5 0
vertex 278 -7 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 274 -8 0
vertex 278 -7 0
vertex 277 -10 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 274 -8 276
vertex 277 -10 276
vertex 278 -7 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 274 -8 276
vertex 278 -7 276
vertex 276 -5 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 274 -8 0
vertex 277 -10 0
vertex 277 -10 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 274 -8 0
vertex 277 -10 276
vertex 274 -8 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex 276 -5 0
vertex 276 -5 276
vertex 278 -7 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex 276 -5 0
vertex 278 -7 276
vertex 278 -7 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 274 -8 0
vertex 274 -8 276
vertex 276 -5 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 274 -8 0
vertex 276 -5 276
vertex 276 -5 0
endloop
endfacet
facet normal 0.95 -0.32 0
outer loop
vertex 277 -10 0
vertex 278 -7 0
vertex 278 -7 276
endloop
endfacet
facet normal 0.95 -0.32 0
outer loop
vertex 277 -10 0
vertex 278 -7 276
vertex 277 -10 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 326 -43 0
vertex 327 -40 0
vertex 330 -42 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 326 -43 0
vertex 330 -42 0
vertex 328 -45 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 326 -43 276
vertex 328 -45 276
vertex 330 -42 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 326 -43 276
vertex 330 -42 276
vertex 327 -40 276
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex 326 -43 0
vertex 328 -45 0
vertex 328 -45 276
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex 326 -43 0
vertex 328 -45 276
vertex 326 -43 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 327 -40 0
vertex 327 -40 276
vertex 330 -42 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 327 -40 0
vertex 330 -42 276
vertex 330 -42 0
endloop
endfacet
facet normal -0.95 0.32 0
outer loop
vertex 326 -43 0
vertex 326 -43 276
vertex 327 -40 276
endloop
endfacet
facet normal -0.95 0.32 0
outer loop
vertex 326 -43 0
vertex 327 -40 276
vertex 327 -40 0
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 328 -45 0
vertex 330 -42 0
vertex 330 -42 276
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 328 -45 0
vertex 330 -42 276
vertex 328 -45 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -25 125 93
vertex -5 155 93
vertex 33 130 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -25 125 93
vertex 33 130 93
vertex 13 100 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -25 125 93
vertex 13 100 93
vertex 33 130 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -25 125 93
vertex 33 130 93
vertex -5 155 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -139 -83 80
vertex -137 -79 80
vertex -38 -146 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -139 -83 80
vertex -38 -146 80
vertex -40 -149 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -139 -83 89
vertex -40 -149 89
vertex -38 -146 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -139 -83 89
vertex -38 -146 89
vertex -137 -79 89
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -139 -83 80
vertex -40 -149 80
vertex -40 -149 89
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -139 -83 80
vertex -40 -149 89
vertex -139 -83 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -137 -79 80
vertex -137 -79 89
vertex -38 -146 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -137 -79 80
vertex -38 -146 89
vertex -38 -146 80
endloop
endfacet
facet normal -0.89 0.45 0
outer loop
vertex -139 -83 80
vertex -139 -83 89
vertex -137 -79 89
endloop
endfacet
facet normal -0.89 0.45 0
outer loop
vertex -139 -83 80
vertex -137 -79 89
vertex -137 -79 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -40 -149 80
vertex -38 -146 80
vertex -38 -146 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -40 -149 80
vertex -38 -146 89
vertex -40 -149 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -95 -17 80
vertex -93 -14 80
vertex 6 -81 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -95 -17 80
vertex 6 -81 80
vertex 4 -84 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -95 -17 89
vertex 4 -84 89
vertex 6 -81 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -95 -17 89
vertex 6 -81 89
vertex -93 -14 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -95 -17 80
vertex 4 -84 80
vertex 4 -84 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -95 -17 80
vertex 4 -84 89
vertex -95 -17 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -93 -14 80
vertex -93 -14 89
vertex 6 -81 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -93 -14 80
vertex 6 -81 89
vertex 6 -81 80
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -95 -17 80
vertex -95 -17 89
vertex -93 -14 89
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -95 -17 80
vertex -93 -14 89
vertex -93 -14 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 4 -84 80
vertex 6 -81 80
vertex 6 -81 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 4 -84 80
vertex 6 -81 89
vertex 4 -84 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -22 92 80
vertex -20 95 80
vertex 79 28 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -22 92 80
vertex 79 28 80
vertex 77 25 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -22 92 89
vertex 77 25 89
vertex 79 28 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -22 92 89
vertex 79 28 89
vertex -20 95 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -22 92 80
vertex 77 25 80
vertex 77 25 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -22 92 80
vertex 77 25 89
vertex -22 92 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -20 95 80
vertex -20 95 89
vertex 79 28 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -20 95 80
vertex 79 28 89
vertex 79 28 80
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -22 92 80
vertex -22 92 89
vertex -20 95 89
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -22 92 80
vertex -20 95 89
vertex -20 95 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 77 25 80
vertex 79 28 80
vertex 79 28 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 77 25 80
vertex 79 28 89
vertex 77 25 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 22 157 80
vertex 24 160 80
vertex 123 93 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 22 157 80
vertex 123 93 80
vertex 121 90 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 22 157 89
vertex 121 90 89
vertex 123 93 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 22 157 89
vertex 123 93 89
vertex 24 160 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 22 157 80
vertex 121 90 80
vertex 121 90 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 22 157 80
vertex 121 90 89
vertex 22 157 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 24 160 80
vertex 24 160 89
vertex 123 93 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 24 160 80
vertex 123 93 89
vertex 123 93 80
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 22 157 80
vertex 22 157 89
vertex 24 160 89
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 22 157 80
vertex 24 160 89
vertex 24 160 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 121 90 80
vertex 123 93 80
vertex 123 93 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 121 90 80
vertex 123 93 89
vertex 121 90 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 9 -159 232
vertex 44 -107 232
vertex 64 -120 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 9 -159 232
vertex 64 -120 232
vertex 28 -173 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 9 -159 233
vertex 28 -173 233
vertex 64 -120 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 9 -159 233
vertex 64 -120 233
vertex 44 -107 233
endloop
endfacet
facet normal -0.59 -0.81 0
outer loop
vertex 9 -159 232
vertex 28 -173 232
vertex 28 -173 233
endloop
endfacet
facet normal -0.59 -0.81 0
outer loop
vertex 9 -159 232
vertex 28 -173 233
vertex 9 -159 233
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex 44 -107 232
vertex 44 -107 233
vertex 64 -120 233
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex 44 -107 232
vertex 64 -120 233
vertex 64 -120 232
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 9 -159 232
vertex 9 -159 233
vertex 44 -107 233
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 9 -159 232
vertex 44 -107 233
vertex 44 -107 232
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 28 -173 232
vertex 64 -120 232
vertex 64 -120 233
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 28 -173 232
vertex 64 -120 233
vertex 28 -173 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 67 -222 80
vertex 69 -218 80
vertex 161 -280 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 67 -222 80
vertex 161 -280 80
vertex 159 -284 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 67 -222 89
vertex 159 -284 89
vertex 161 -280 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 67 -222 89
vertex 161 -280 89
vertex 69 -218 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 67 -222 80
vertex 159 -284 80
vertex 159 -284 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 67 -222 80
vertex 159 -284 89
vertex 67 -222 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 69 -218 80
vertex 69 -218 89
vertex 161 -280 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 69 -218 80
vertex 161 -280 89
vertex 161 -280 80
endloop
endfacet
facet normal -0.89 0.45 0
outer loop
vertex 67 -222 80
vertex 67 -222 89
vertex 69 -218 89
endloop
endfacet
facet normal -0.89 0.45 0
outer loop
vertex 67 -222 80
vertex 69 -218 89
vertex 69 -218 80
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex 159 -284 80
vertex 161 -280 80
vertex 161 -280 89
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex 159 -284 80
vertex 161 -280 89
vertex 159 -284 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 111 -156 80
vertex 113 -153 80
vertex 205 -215 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 111 -156 80
vertex 205 -215 80
vertex 203 -218 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 111 -156 89
vertex 203 -218 89
vertex 205 -215 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 111 -156 89
vertex 205 -215 89
vertex 113 -153 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 111 -156 80
vertex 203 -218 80
vertex 203 -218 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 111 -156 80
vertex 203 -218 89
vertex 111 -156 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 113 -153 80
vertex 113 -153 89
vertex 205 -215 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 113 -153 80
vertex 205 -215 89
vertex 205 -215 80
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 111 -156 80
vertex 111 -156 89
vertex 113 -153 89
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 111 -156 80
vertex 113 -153 89
vertex 113 -153 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 203 -218 80
vertex 205 -215 80
vertex 205 -215 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 203 -218 80
vertex 205 -215 89
vertex 203 -218 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 184 -48 80
vertex 187 -44 80
vertex 278 -106 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 184 -48 80
vertex 278 -106 80
vertex 276 -109 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 184 -48 89
vertex 276 -109 89
vertex 278 -106 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 184 -48 89
vertex 278 -106 89
vertex 187 -44 89
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 184 -48 80
vertex 276 -109 80
vertex 276 -109 89
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 184 -48 80
vertex 276 -109 89
vertex 184 -48 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 187 -44 80
vertex 187 -44 89
vertex 278 -106 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 187 -44 80
vertex 278 -106 89
vertex 278 -106 80
endloop
endfacet
facet normal -0.8 0.6 0
outer loop
vertex 184 -48 80
vertex 184 -48 89
vertex 187 -44 89
endloop
endfacet
facet normal -0.8 0.6 0
outer loop
vertex 184 -48 80
vertex 187 -44 89
vertex 187 -44 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 276 -109 80
vertex 278 -106 80
vertex 278 -106 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 276 -109 80
vertex 278 -106 89
vertex 276 -109 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 229 18 80
vertex 231 21 80
vertex 322 -41 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 229 18 80
vertex 322 -41 80
vertex 320 -44 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 229 18 89
vertex 320 -44 89
vertex 322 -41 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 229 18 89
vertex 322 -41 89
vertex 231 21 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 229 18 80
vertex 320 -44 80
vertex 320 -44 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 229 18 80
vertex 320 -44 89
vertex 229 18 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 231 21 80
vertex 231 21 89
vertex 322 -41 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 231 21 80
vertex 322 -41 89
vertex 322 -41 80
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 229 18 80
vertex 229 18 89
vertex 231 21 89
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 229 18 80
vertex 231 21 89
vertex 231 21 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 320 -44 80
vertex 322 -41 80
vertex 322 -41 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 320 -44 80
vertex 322 -41 89
vertex 320 -44 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 33 82 233
vertex 52 110 233
vertex 87 87 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 33 82 233
vertex 87 87 233
vertex 68 59 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 33 82 234
vertex 68 59 234
vertex 87 87 234
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 33 82 234
vertex 87 87 234
vertex 52 110 234
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 33 82 233
vertex 68 59 233
vertex 68 59 234
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 33 82 233
vertex 68 59 234
vertex 33 82 234
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex 52 110 233
vertex 52 110 234
vertex 87 87 234
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex 52 110 233
vertex 87 87 234
vertex 87 87 233
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 33 82 233
vertex 33 82 234
vertex 52 110 234
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 33 82 233
vertex 52 110 234
vertex 52 110 233
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 68 59 233
vertex 87 87 233
vertex 87 87 234
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 68 59 233
vertex 87 87 234
vertex 68 59 234
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -3 -103 160
vertex 5 -91 160
vertex 55 -124 160
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -3 -103 160
vertex 55 -124 160
vertex 47 -137 160
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -3 -103 168
vertex 47 -137 168
vertex 55 -124 168
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -3 -103 168
vertex 55 -124 168
vertex 5 -91 168
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -3 -103 160
vertex 47 -137 160
vertex 47 -137 168
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -3 -103 160
vertex 47 -137 168
vertex -3 -103 168
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 5 -91 160
vertex 5 -91 168
vertex 55 -124 168
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 5 -91 160
vertex 55 -124 168
vertex 55 -124 160
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -3 -103 160
vertex -3 -103 168
vertex 5 -91 168
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -3 -103 160
vertex 5 -91 168
vertex 5 -91 160
endloop
endfacet
facet normal 0.85 -0.52 0
outer loop
vertex 47 -137 160
vertex 55 -124 160
vertex 55 -124 168
endloop
endfacet
facet normal 0.85 -0.52 0
outer loop
vertex 47 -137 160
vertex 55 -124 168
vertex 47 -137 168
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -137 199 190
vertex -106 244 190
vertex -86 230 190
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -137 199 190
vertex -86 230 190
vertex -116 185 190
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -137 199 191
vertex -116 185 191
vertex -86 230 191
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -137 199 191
vertex -86 230 191
vertex -106 244 191
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -137 199 190
vertex -116 185 190
vertex -116 185 191
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -137 199 190
vertex -116 185 191
vertex -137 199 191
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -106 244 190
vertex -106 244 191
vertex -86 230 191
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -106 244 190
vertex -86 230 191
vertex -86 230 190
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -137 199 190
vertex -137 199 191
vertex -106 244 191
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -137 199 190
vertex -106 244 191
vertex -106 244 190
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -116 185 190
vertex -86 230 190
vertex -86 230 191
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -116 185 190
vertex -86 230 191
vertex -116 185 191
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 -158 260
vertex 153 -149 260
vertex 195 -86 260
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 -158 260
vertex 195 -86 260
vertex 209 -96 260
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 -158 261
vertex 209 -96 261
vertex 195 -86 261
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 -158 261
vertex 195 -86 261
vertex 153 -149 261
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 167 -158 260
vertex 209 -96 260
vertex 209 -96 261
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 167 -158 260
vertex 209 -96 261
vertex 167 -158 261
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 153 -149 260
vertex 153 -149 261
vertex 195 -86 261
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 153 -149 260
vertex 195 -86 261
vertex 195 -86 260
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 167 -158 260
vertex 167 -158 261
vertex 153 -149 261
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 167 -158 260
vertex 153 -149 261
vertex 153 -149 260
endloop
endfacet
facet normal 0.58 0.81 0
outer loop
vertex 209 -96 260
vertex 195 -86 260
vertex 195 -86 261
endloop
endfacet
facet normal 0.58 0.81 0
outer loop
vertex 209 -96 260
vertex 195 -86 261
vertex 209 -96 261
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 124 -6 185
vertex 101 9 185
vertex 128 50 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 124 -6 185
vertex 128 50 185
vertex 151 35 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 124 -6 186
vertex 151 35 186
vertex 128 50 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 124 -6 186
vertex 128 50 186
vertex 101 9 186
endloop
endfacet
facet normal 0.84 -0.55 0
outer loop
vertex 124 -6 185
vertex 151 35 185
vertex 151 35 186
endloop
endfacet
facet normal 0.84 -0.55 0
outer loop
vertex 124 -6 185
vertex 151 35 186
vertex 124 -6 186
endloop
endfacet
facet normal -0.84 0.55 0
outer loop
vertex 101 9 185
vertex 101 9 186
vertex 128 50 186
endloop
endfacet
facet normal -0.84 0.55 0
outer loop
vertex 101 9 185
vertex 128 50 186
vertex 128 50 185
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 124 -6 185
vertex 124 -6 186
vertex 101 9 186
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 124 -6 185
vertex 101 9 186
vertex 101 9 185
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex 151 35 185
vertex 128 50 185
vertex 128 50 186
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex 151 35 185
vertex 128 50 186
vertex 151 35 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -286 47 145
vertex -256 92 145
vertex -237 79 145
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -286 47 145
vertex -237 79 145
vertex -267 34 145
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -286 47 146
vertex -267 34 146
vertex -237 79 146
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -286 47 146
vertex -237 79 146
vertex -256 92 146
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -286 47 145
vertex -267 34 145
vertex -267 34 146
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -286 47 145
vertex -267 34 146
vertex -286 47 146
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -256 92 145
vertex -256 92 146
vertex -237 79 146
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -256 92 145
vertex -237 79 146
vertex -237 79 145
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -286 47 145
vertex -286 47 146
vertex -256 92 146
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -286 47 145
vertex -256 92 146
vertex -256 92 145
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -267 34 145
vertex -237 79 145
vertex -237 79 146
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -267 34 145
vertex -237 79 146
vertex -267 34 146
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -286 47 142
vertex -256 92 142
vertex -237 79 142
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -286 47 142
vertex -237 79 142
vertex -267 34 142
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -286 47 143
vertex -267 34 143
vertex -237 79 143
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -286 47 143
vertex -237 79 143
vertex -256 92 143
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -286 47 142
vertex -267 34 142
vertex -267 34 143
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -286 47 142
vertex -267 34 143
vertex -286 47 143
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -256 92 142
vertex -256 92 143
vertex -237 79 143
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -256 92 142
vertex -237 79 143
vertex -237 79 142
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -286 47 142
vertex -286 47 143
vertex -256 92 143
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -286 47 142
vertex -256 92 143
vertex -256 92 142
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -267 34 142
vertex -237 79 142
vertex -237 79 143
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -267 34 142
vertex -237 79 143
vertex -267 34 143
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 232
vertex -181 260 232
vertex -161 246 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 232
vertex -161 246 232
vertex -189 204 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 233
vertex -189 204 233
vertex -161 246 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 233
vertex -161 246 233
vertex -181 260 233
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 232
vertex -189 204 232
vertex -189 204 233
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 232
vertex -189 204 233
vertex -209 218 233
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 232
vertex -181 260 233
vertex -161 246 233
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 232
vertex -161 246 233
vertex -161 246 232
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 232
vertex -209 218 233
vertex -181 260 233
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 232
vertex -181 260 233
vertex -181 260 232
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 232
vertex -161 246 232
vertex -161 246 233
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 232
vertex -161 246 233
vertex -189 204 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 243
vertex -181 260 243
vertex -161 246 243
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 243
vertex -161 246 243
vertex -189 204 243
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 244
vertex -189 204 244
vertex -161 246 244
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 244
vertex -161 246 244
vertex -181 260 244
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 243
vertex -189 204 243
vertex -189 204 244
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 243
vertex -189 204 244
vertex -209 218 244
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 243
vertex -181 260 244
vertex -161 246 244
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 243
vertex -161 246 244
vertex -161 246 243
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 243
vertex -209 218 244
vertex -181 260 244
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 243
vertex -181 260 244
vertex -181 260 243
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 243
vertex -161 246 243
vertex -161 246 244
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 243
vertex -161 246 244
vertex -189 204 244
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 254
vertex -181 260 254
vertex -161 246 254
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 254
vertex -161 246 254
vertex -189 204 254
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 255
vertex -189 204 255
vertex -161 246 255
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 255
vertex -161 246 255
vertex -181 260 255
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 254
vertex -189 204 254
vertex -189 204 255
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 254
vertex -189 204 255
vertex -209 218 255
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 254
vertex -181 260 255
vertex -161 246 255
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 254
vertex -161 246 255
vertex -161 246 254
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 254
vertex -209 218 255
vertex -181 260 255
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 254
vertex -181 260 255
vertex -181 260 254
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 254
vertex -161 246 254
vertex -161 246 255
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 254
vertex -161 246 255
vertex -189 204 255
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 232
vertex -160 246 232
vertex -140 232 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 232
vertex -140 232 232
vertex -168 190 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 233
vertex -168 190 233
vertex -140 232 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 233
vertex -140 232 233
vertex -160 246 233
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 232
vertex -168 190 232
vertex -168 190 233
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 232
vertex -168 190 233
vertex -188 204 233
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 232
vertex -160 246 233
vertex -140 232 233
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 232
vertex -140 232 233
vertex -140 232 232
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 232
vertex -188 204 233
vertex -160 246 233
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 232
vertex -160 246 233
vertex -160 246 232
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 232
vertex -140 232 232
vertex -140 232 233
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 232
vertex -140 232 233
vertex -168 190 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 243
vertex -160 246 243
vertex -140 232 243
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 243
vertex -140 232 243
vertex -168 190 243
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 244
vertex -168 190 244
vertex -140 232 244
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 244
vertex -140 232 244
vertex -160 246 244
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 243
vertex -168 190 243
vertex -168 190 244
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 243
vertex -168 190 244
vertex -188 204 244
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 243
vertex -160 246 244
vertex -140 232 244
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 243
vertex -140 232 244
vertex -140 232 243
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 243
vertex -188 204 244
vertex -160 246 244
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 243
vertex -160 246 244
vertex -160 246 243
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 243
vertex -140 232 243
vertex -140 232 244
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 243
vertex -140 232 244
vertex -168 190 244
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
vertex -147 -76 197
vertex -325 44 197
vertex -235 177 197
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -147 -76 197
vertex -235 177 197
vertex -57 57 197
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -147 -76 198
vertex -57 57 198
vertex -235 177 198
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -147 -76 198
vertex -235 177 198
vertex -325 44 198
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -147 -76 197
vertex -57 57 197
vertex -57 57 198
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -147 -76 197
vertex -57 57 198
vertex -147 -76 198
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -325 44 197
vertex -325 44 198
vertex -235 177 198
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -325 44 197
vertex -235 177 198
vertex -235 177 197
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -147 -76 197
vertex -147 -76 198
vertex -325 44 198
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -147 -76 197
vertex -325 44 198
vertex -325 44 197
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -57 57 197
vertex -235 177 197
vertex -235 177 198
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -57 57 197
vertex -235 177 198
vertex -57 57 198
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 206 -212 5
vertex 115 -151 5
vertex 183 -50 5
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 206 -212 5
vertex 183 -50 5
vertex 274 -112 5
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 206 -212 6
vertex 274 -112 6
vertex 183 -50 6
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 206 -212 6
vertex 183 -50 6
vertex 115 -151 6
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 206 -212 5
vertex 274 -112 5
vertex 274 -112 6
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 206 -212 5
vertex 274 -112 6
vertex 206 -212 6
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 115 -151 5
vertex 115 -151 6
vertex 183 -50 6
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 115 -151 5
vertex 183 -50 6
vertex 183 -50 5
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 206 -212 5
vertex 206 -212 6
vertex 115 -151 6
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 206 -212 5
vertex 115 -151 6
vertex 115 -151 5
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 274 -112 5
vertex 183 -50 5
vertex 183 -50 6
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 274 -112 5
vertex 183 -50 6
vertex 274 -112 6
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -313 62 139
vertex -280 111 139
vertex -211 64 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -313 62 139
vertex -211 64 139
vertex -244 15 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -313 62 174
vertex -244 15 174
vertex -211 64 174
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -313 62 174
vertex -211 64 174
vertex -280 111 174
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -313 62 139
vertex -244 15 139
vertex -244 15 174
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -313 62 139
vertex -244 15 174
vertex -313 62 174
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -280 111 139
vertex -280 111 174
vertex -211 64 174
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -280 111 139
vertex -211 64 174
vertex -211 64 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -313 62 139
vertex -313 62 174
vertex -280 111 174
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -313 62 139
vertex -280 111 174
vertex -280 111 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -244 15 139
vertex -211 64 139
vertex -211 64 174
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -244 15 139
vertex -211 64 174
vertex -244 15 174
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -103 148 139
vertex -153 181 139
vertex -114 238 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -103 148 139
vertex -114 238 139
vertex -65 205 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -103 148 177
vertex -65 205 177
vertex -114 238 177
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -103 148 177
vertex -114 238 177
vertex -153 181 177
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -103 148 139
vertex -65 205 139
vertex -65 205 177
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -103 148 139
vertex -65 205 177
vertex -103 148 177
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -153 181 139
vertex -153 181 177
vertex -114 238 177
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -153 181 139
vertex -114 238 177
vertex -114 238 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -103 148 139
vertex -103 148 177
vertex -153 181 177
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -103 148 139
vertex -153 181 177
vertex -153 181 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -65 205 139
vertex -114 238 139
vertex -114 238 177
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -65 205 139
vertex -114 238 177
vertex -65 205 177
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -84 135 93
vertex -132 167 93
vertex -98 218 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -84 135 93
vertex -98 218 93
vertex -50 185 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -84 135 132
vertex -50 185 132
vertex -98 218 132
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -84 135 132
vertex -98 218 132
vertex -132 167 132
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -84 135 93
vertex -50 185 93
vertex -50 185 132
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -84 135 93
vertex -50 185 132
vertex -84 135 132
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -132 167 93
vertex -132 167 132
vertex -98 218 132
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -132 167 93
vertex -98 218 132
vertex -98 218 93
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -84 135 93
vertex -84 135 132
vertex -132 167 132
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -84 135 93
vertex -132 167 132
vertex -132 167 93
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -50 185 93
vertex -98 218 93
vertex -98 218 132
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -50 185 93
vertex -98 218 132
vertex -50 185 132
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -155 207 186
vertex -121 257 186
vertex -68 221 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -155 207 186
vertex -68 221 186
vertex -102 171 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -155 207 220
vertex -102 171 220
vertex -68 221 220
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -155 207 220
vertex -68 221 220
vertex -121 257 220
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -155 207 186
vertex -102 171 186
vertex -102 171 220
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -155 207 186
vertex -102 171 220
vertex -155 207 220
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -121 257 186
vertex -121 257 220
vertex -68 221 220
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -121 257 186
vertex -68 221 220
vertex -68 221 186
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -155 207 186
vertex -155 207 220
vertex -121 257 220
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -155 207 186
vertex -121 257 220
vertex -121 257 186
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -102 171 186
vertex -68 221 186
vertex -68 221 220
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -102 171 186
vertex -68 221 220
vertex -102 171 220
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -326 44 92
vertex -280 112 92
vertex -206 62 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -326 44 92
vertex -206 62 92
vertex -252 -6 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -326 44 93
vertex -252 -6 93
vertex -206 62 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -326 44 93
vertex -206 62 93
vertex -280 112 93
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -326 44 92
vertex -252 -6 92
vertex -252 -6 93
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -326 44 92
vertex -252 -6 93
vertex -326 44 93
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -280 112 92
vertex -280 112 93
vertex -206 62 93
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -280 112 92
vertex -206 62 93
vertex -206 62 92
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -326 44 92
vertex -326 44 93
vertex -280 112 93
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -326 44 92
vertex -280 112 93
vertex -280 112 92
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -252 -6 92
vertex -206 62 92
vertex -206 62 93
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -252 -6 92
vertex -206 62 93
vertex -252 -6 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 253 3 232
vertex 208 -64 232
vertex 134 -14 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 253 3 232
vertex 134 -14 232
vertex 179 53 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 253 3 233
vertex 179 53 233
vertex 134 -14 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 253 3 233
vertex 134 -14 233
vertex 208 -64 233
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 253 3 232
vertex 179 53 232
vertex 179 53 233
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 253 3 232
vertex 179 53 233
vertex 253 3 233
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 208 -64 232
vertex 208 -64 233
vertex 134 -14 233
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 208 -64 232
vertex 134 -14 233
vertex 134 -14 232
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 253 3 232
vertex 253 3 233
vertex 208 -64 233
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 253 3 232
vertex 208 -64 233
vertex 208 -64 232
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 179 53 232
vertex 134 -14 232
vertex 134 -14 233
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 179 53 232
vertex 134 -14 233
vertex 179 53 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 195 -179 11
vertex 128 -135 11
vertex 173 -68 11
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 195 -179 11
vertex 173 -68 11
vertex 239 -113 11
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 195 -179 16
vertex 239 -113 16
vertex 173 -68 16
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 195 -179 16
vertex 173 -68 16
vertex 128 -135 16
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 195 -179 11
vertex 239 -113 11
vertex 239 -113 16
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 195 -179 11
vertex 239 -113 16
vertex 195 -179 16
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 128 -135 11
vertex 128 -135 16
vertex 173 -68 16
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 128 -135 11
vertex 173 -68 16
vertex 173 -68 11
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 195 -179 11
vertex 195 -179 16
vertex 128 -135 16
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 195 -179 11
vertex 128 -135 16
vertex 128 -135 11
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 239 -113 11
vertex 173 -68 11
vertex 173 -68 16
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 239 -113 11
vertex 173 -68 16
vertex 239 -113 16
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -326 44 138
vertex -280 112 138
vertex -210 64 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -326 44 138
vertex -210 64 138
vertex -255 -3 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -326 44 139
vertex -255 -3 139
vertex -210 64 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -326 44 139
vertex -210 64 139
vertex -280 112 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -326 44 138
vertex -255 -3 138
vertex -255 -3 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -326 44 138
vertex -255 -3 139
vertex -326 44 139
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -280 112 138
vertex -280 112 139
vertex -210 64 139
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -280 112 138
vertex -210 64 139
vertex -210 64 138
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -326 44 138
vertex -326 44 139
vertex -280 112 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -326 44 138
vertex -280 112 139
vertex -280 112 138
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -255 -3 138
vertex -210 64 138
vertex -210 64 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -255 -3 138
vertex -210 64 139
vertex -255 -3 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -164 50 198
vertex -252 109 198
vertex -217 161 198
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -164 50 198
vertex -217 161 198
vertex -130 102 198
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -164 50 199
vertex -130 102 199
vertex -217 161 199
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -164 50 199
vertex -217 161 199
vertex -252 109 199
endloop
endfacet
facet normal 0.84 -0.55 0
outer loop
vertex -164 50 198
vertex -130 102 198
vertex -130 102 199
endloop
endfacet
facet normal 0.84 -0.55 0
outer loop
vertex -164 50 198
vertex -130 102 199
vertex -164 50 199
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -252 109 198
vertex -252 109 199
vertex -217 161 199
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -252 109 198
vertex -217 161 199
vertex -217 161 198
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -164 50 198
vertex -164 50 199
vertex -252 109 199
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -164 50 198
vertex -252 109 199
vertex -252 109 198
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -130 102 198
vertex -217 161 198
vertex -217 161 199
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -130 102 198
vertex -217 161 199
vertex -130 102 199
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -143 259 93
vertex -101 230 93
vertex -140 172 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -143 259 93
vertex -140 172 93
vertex -182 201 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -143 259 118
vertex -182 201 118
vertex -140 172 118
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -143 259 118
vertex -140 172 118
vertex -101 230 118
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -143 259 93
vertex -182 201 93
vertex -182 201 118
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -143 259 93
vertex -182 201 118
vertex -143 259 118
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -101 230 93
vertex -101 230 118
vertex -140 172 118
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -101 230 93
vertex -140 172 118
vertex -140 172 93
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -143 259 93
vertex -143 259 118
vertex -101 230 118
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -143 259 93
vertex -101 230 118
vertex -101 230 93
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -182 201 93
vertex -140 172 93
vertex -140 172 118
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -182 201 93
vertex -140 172 118
vertex -182 201 118
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -167 190 232
vertex -132 242 232
vertex -54 190 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -167 190 232
vertex -54 190 232
vertex -90 138 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -167 190 233
vertex -90 138 233
vertex -54 190 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -167 190 233
vertex -54 190 233
vertex -132 242 233
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -167 190 232
vertex -90 138 232
vertex -90 138 233
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -167 190 232
vertex -90 138 233
vertex -167 190 233
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -132 242 232
vertex -132 242 233
vertex -54 190 233
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -132 242 232
vertex -54 190 233
vertex -54 190 232
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -167 190 232
vertex -167 190 233
vertex -132 242 233
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -167 190 232
vertex -132 242 233
vertex -132 242 232
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -90 138 232
vertex -54 190 232
vertex -54 190 233
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -90 138 232
vertex -54 190 233
vertex -90 138 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 -21 93
vertex -155 27 93
vertex -114 -1 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 -21 93
vertex -114 -1 93
vertex -146 -49 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 -21 121
vertex -146 -49 121
vertex -114 -1 121
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 -21 121
vertex -114 -1 121
vertex -155 27 121
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -188 -21 93
vertex -146 -49 93
vertex -146 -49 121
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -188 -21 93
vertex -146 -49 121
vertex -188 -21 121
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -155 27 93
vertex -155 27 121
vertex -114 -1 121
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -155 27 93
vertex -114 -1 121
vertex -114 -1 93
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -188 -21 93
vertex -188 -21 121
vertex -155 27 121
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -188 -21 93
vertex -155 27 121
vertex -155 27 93
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -146 -49 93
vertex -114 -1 93
vertex -114 -1 121
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -146 -49 93
vertex -114 -1 121
vertex -146 -49 121
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -9 84 139
vertex 25 134 139
vertex 62 108 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -9 84 139
vertex 62 108 139
vertex 29 59 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -9 84 171
vertex 29 59 171
vertex 62 108 171
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -9 84 171
vertex 62 108 171
vertex 25 134 171
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex -9 84 139
vertex 29 59 139
vertex 29 59 171
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex -9 84 139
vertex 29 59 171
vertex -9 84 171
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 25 134 139
vertex 25 134 171
vertex 62 108 171
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 25 134 139
vertex 62 108 171
vertex 62 108 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -9 84 139
vertex -9 84 171
vertex 25 134 171
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -9 84 139
vertex 25 134 171
vertex 25 134 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 29 59 139
vertex 62 108 139
vertex 62 108 171
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 29 59 139
vertex 62 108 171
vertex 29 59 171
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 15 89 186
vertex 47 137 186
vertex 82 114 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 15 89 186
vertex 82 114 186
vertex 50 66 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 15 89 221
vertex 50 66 221
vertex 82 114 221
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 15 89 221
vertex 82 114 221
vertex 47 137 221
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 15 89 186
vertex 50 66 186
vertex 50 66 221
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 15 89 186
vertex 50 66 221
vertex 15 89 221
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex 47 137 186
vertex 47 137 221
vertex 82 114 221
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex 47 137 186
vertex 82 114 221
vertex 82 114 186
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 15 89 186
vertex 15 89 221
vertex 47 137 221
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 15 89 186
vertex 47 137 221
vertex 47 137 186
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 50 66 186
vertex 82 114 186
vertex 82 114 221
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 50 66 186
vertex 82 114 221
vertex 50 66 221
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -166 190 233
vertex -131 241 233
vertex -55 190 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -166 190 233
vertex -55 190 233
vertex -90 139 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -166 190 234
vertex -90 139 234
vertex -55 190 234
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -166 190 234
vertex -55 190 234
vertex -131 241 234
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -166 190 233
vertex -90 139 233
vertex -90 139 234
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -166 190 233
vertex -90 139 234
vertex -166 190 234
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -131 241 233
vertex -131 241 234
vertex -55 190 234
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -131 241 233
vertex -55 190 234
vertex -55 190 233
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -166 190 233
vertex -166 190 234
vertex -131 241 234
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -166 190 233
vertex -131 241 234
vertex -131 241 233
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -90 139 233
vertex -55 190 233
vertex -55 190 234
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -90 139 233
vertex -55 190 234
vertex -90 139 234
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 39 51 93
vertex 71 98 93
vertex 104 75 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 39 51 93
vertex 104 75 93
vertex 73 29 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 39 51 130
vertex 73 29 130
vertex 104 75 130
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 39 51 130
vertex 104 75 130
vertex 71 98 130
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 39 51 93
vertex 73 29 93
vertex 73 29 130
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 39 51 93
vertex 73 29 130
vertex 39 51 130
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 71 98 93
vertex 71 98 130
vertex 104 75 130
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 71 98 93
vertex 104 75 130
vertex 104 75 93
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 39 51 93
vertex 39 51 130
vertex 71 98 130
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 39 51 93
vertex 71 98 130
vertex 71 98 93
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 73 29 93
vertex 104 75 93
vertex 104 75 130
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 73 29 93
vertex 104 75 130
vertex 73 29 130
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -327 44 79
vertex -164 287 79
vertex -156 282 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -327 44 79
vertex -156 282 79
vertex -319 39 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -327 44 89
vertex -319 39 89
vertex -156 282 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -327 44 89
vertex -156 282 89
vertex -164 287 89
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -327 44 79
vertex -319 39 79
vertex -319 39 89
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -327 44 79
vertex -319 39 89
vertex -327 44 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -164 287 79
vertex -164 287 89
vertex -156 282 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -164 287 79
vertex -156 282 89
vertex -156 282 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -327 44 79
vertex -327 44 89
vertex -164 287 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -327 44 79
vertex -164 287 89
vertex -164 287 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -319 39 79
vertex -156 282 79
vertex -156 282 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -319 39 79
vertex -156 282 89
vertex -319 39 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -264 2 79
vertex -101 244 79
vertex -93 239 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -264 2 79
vertex -93 239 79
vertex -256 -4 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -264 2 89
vertex -256 -4 89
vertex -93 239 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -264 2 89
vertex -93 239 89
vertex -101 244 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -264 2 79
vertex -256 -4 79
vertex -256 -4 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -264 2 79
vertex -256 -4 89
vertex -264 2 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -101 244 79
vertex -101 244 89
vertex -93 239 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -101 244 79
vertex -93 239 89
vertex -93 239 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -264 2 79
vertex -264 2 89
vertex -101 244 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -264 2 79
vertex -101 244 89
vertex -101 244 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -256 -4 79
vertex -93 239 79
vertex -93 239 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -256 -4 79
vertex -93 239 89
vertex -256 -4 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -201 -41 79
vertex -38 202 79
vertex -30 197 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -201 -41 79
vertex -30 197 79
vertex -193 -46 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -201 -41 89
vertex -193 -46 89
vertex -30 197 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -201 -41 89
vertex -30 197 89
vertex -38 202 89
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -201 -41 79
vertex -193 -46 79
vertex -193 -46 89
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -201 -41 79
vertex -193 -46 89
vertex -201 -41 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -38 202 79
vertex -38 202 89
vertex -30 197 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex -38 202 79
vertex -30 197 89
vertex -30 197 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -201 -41 79
vertex -201 -41 89
vertex -38 202 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -201 -41 79
vertex -38 202 89
vertex -38 202 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -193 -46 79
vertex -30 197 79
vertex -30 197 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -193 -46 79
vertex -30 197 89
vertex -193 -46 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -147 -77 79
vertex 16 166 79
vertex 24 160 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -147 -77 79
vertex 24 160 79
vertex -139 -83 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -147 -77 89
vertex -139 -83 89
vertex 24 160 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -147 -77 89
vertex 24 160 89
vertex 16 166 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -147 -77 79
vertex -139 -83 79
vertex -139 -83 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -147 -77 79
vertex -139 -83 89
vertex -147 -77 89
endloop
endfacet
facet normal 0.6 0.8 0
outer loop
vertex 16 166 79
vertex 16 166 89
vertex 24 160 89
endloop
endfacet
facet normal 0.6 0.8 0
outer loop
vertex 16 166 79
vertex 24 160 89
vertex 24 160 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -147 -77 79
vertex -147 -77 89
vertex 16 166 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -147 -77 79
vertex 16 166 89
vertex 16 166 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -139 -83 79
vertex 24 160 79
vertex 24 160 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -139 -83 79
vertex 24 160 89
vertex -139 -83 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -40 -149 79
vertex 123 93 79
vertex 131 88 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -40 -149 79
vertex 131 88 79
vertex -32 -155 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -40 -149 89
vertex -32 -155 89
vertex 131 88 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -40 -149 89
vertex 131 88 89
vertex 123 93 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -40 -149 79
vertex -32 -155 79
vertex -32 -155 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex -40 -149 79
vertex -32 -155 89
vertex -40 -149 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 123 93 79
vertex 123 93 89
vertex 131 88 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 123 93 79
vertex 131 88 89
vertex 131 88 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -40 -149 79
vertex -40 -149 89
vertex 123 93 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -40 -149 79
vertex 123 93 89
vertex 123 93 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -32 -155 79
vertex 131 88 79
vertex 131 88 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -32 -155 79
vertex 131 88 89
vertex -32 -155 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 23 -192 79
vertex 187 50 79
vertex 195 45 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 23 -192 79
vertex 195 45 79
vertex 31 -198 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 23 -192 89
vertex 31 -198 89
vertex 195 45 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 23 -192 89
vertex 195 45 89
vertex 187 50 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex 23 -192 79
vertex 31 -198 79
vertex 31 -198 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex 23 -192 79
vertex 31 -198 89
vertex 23 -192 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 187 50 79
vertex 187 50 89
vertex 195 45 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 187 50 79
vertex 195 45 89
vertex 195 45 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 23 -192 79
vertex 23 -192 89
vertex 187 50 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 23 -192 79
vertex 187 50 89
vertex 187 50 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 31 -198 79
vertex 195 45 79
vertex 195 45 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 31 -198 79
vertex 195 45 89
vertex 31 -198 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 59 -216 79
vertex 223 26 79
vertex 231 21 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 59 -216 79
vertex 231 21 79
vertex 67 -222 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 59 -216 89
vertex 67 -222 89
vertex 231 21 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 59 -216 89
vertex 231 21 89
vertex 223 26 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex 59 -216 79
vertex 67 -222 79
vertex 67 -222 89
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex 59 -216 79
vertex 67 -222 89
vertex 59 -216 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 223 26 79
vertex 223 26 89
vertex 231 21 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 223 26 79
vertex 231 21 89
vertex 231 21 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 59 -216 79
vertex 59 -216 89
vertex 223 26 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 59 -216 79
vertex 223 26 89
vertex 223 26 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 67 -222 79
vertex 231 21 79
vertex 231 21 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 67 -222 79
vertex 231 21 89
vertex 67 -222 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 159 -284 79
vertex 322 -41 79
vertex 330 -46 79
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 159 -284 79
vertex 330 -46 79
vertex 167 -289 79
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 159 -284 89
vertex 167 -289 89
vertex 330 -46 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 159 -284 89
vertex 330 -46 89
vertex 322 -41 89
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex 159 -284 79
vertex 167 -289 79
vertex 167 -289 89
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex 159 -284 79
vertex 167 -289 89
vertex 159 -284 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 322 -41 79
vertex 322 -41 89
vertex 330 -46 89
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 322 -41 79
vertex 330 -46 89
vertex 330 -46 79
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 159 -284 79
vertex 159 -284 89
vertex 322 -41 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 159 -284 79
vertex 322 -41 89
vertex 322 -41 79
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 167 -289 79
vertex 330 -46 79
vertex 330 -46 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 167 -289 79
vertex 330 -46 89
vertex 167 -289 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -29 -58 233
vertex 8 -83 233
vertex -21 -126 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -29 -58 233
vertex -21 -126 233
vertex -58 -101 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -29 -58 269
vertex -58 -101 269
vertex -21 -126 269
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -29 -58 269
vertex -21 -126 269
vertex 8 -83 269
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -29 -58 233
vertex -58 -101 233
vertex -58 -101 269
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -29 -58 233
vertex -58 -101 269
vertex -29 -58 269
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 8 -83 233
vertex 8 -83 269
vertex -21 -126 269
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 8 -83 233
vertex -21 -126 269
vertex -21 -126 233
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -29 -58 233
vertex -29 -58 269
vertex 8 -83 269
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -29 -58 233
vertex 8 -83 269
vertex 8 -83 233
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -58 -101 233
vertex -21 -126 233
vertex -21 -126 269
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -58 -101 233
vertex -21 -126 269
vertex -58 -101 269
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -10 -96 139
vertex -44 -145 139
vertex -78 -122 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -10 -96 139
vertex -78 -122 139
vertex -45 -72 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -10 -96 169
vertex -45 -72 169
vertex -78 -122 169
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -10 -96 169
vertex -78 -122 169
vertex -44 -145 169
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -10 -96 139
vertex -45 -72 139
vertex -45 -72 169
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -10 -96 139
vertex -45 -72 169
vertex -10 -96 169
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -44 -145 139
vertex -44 -145 169
vertex -78 -122 169
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -44 -145 139
vertex -78 -122 169
vertex -78 -122 139
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -10 -96 139
vertex -10 -96 169
vertex -44 -145 169
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -10 -96 139
vertex -44 -145 169
vertex -44 -145 139
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -45 -72 139
vertex -78 -122 139
vertex -78 -122 169
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -45 -72 139
vertex -78 -122 169
vertex -45 -72 169
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -3 151 185
vertex -37 102 185
vertex -112 153 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -3 151 185
vertex -112 153 185
vertex -79 202 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -3 151 186
vertex -79 202 186
vertex -112 153 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -3 151 186
vertex -112 153 186
vertex -37 102 186
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -3 151 185
vertex -79 202 185
vertex -79 202 186
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -3 151 185
vertex -79 202 186
vertex -3 151 186
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -37 102 185
vertex -37 102 186
vertex -112 153 186
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -37 102 185
vertex -112 153 186
vertex -112 153 185
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -3 151 185
vertex -3 151 186
vertex -37 102 186
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -3 151 185
vertex -37 102 186
vertex -37 102 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -79 202 185
vertex -112 153 185
vertex -112 153 186
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -79 202 185
vertex -112 153 186
vertex -79 202 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -109 250 138
vertex -155 182 138
vertex -209 218 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -109 250 138
vertex -209 218 138
vertex -163 286 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -109 250 139
vertex -163 286 139
vertex -209 218 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -109 250 139
vertex -209 218 139
vertex -155 182 139
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -109 250 138
vertex -163 286 138
vertex -163 286 139
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -109 250 138
vertex -163 286 139
vertex -109 250 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -155 182 138
vertex -155 182 139
vertex -209 218 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -155 182 138
vertex -209 218 139
vertex -209 218 138
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -109 250 138
vertex -109 250 139
vertex -155 182 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -109 250 138
vertex -155 182 139
vertex -155 182 138
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -163 286 138
vertex -209 218 138
vertex -209 218 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -163 286 138
vertex -209 218 139
vertex -163 286 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -167 189 185
vertex -121 257 185
vertex -67 221 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -167 189 185
vertex -67 221 185
vertex -113 153 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -167 189 186
vertex -113 153 186
vertex -67 221 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -167 189 186
vertex -67 221 186
vertex -121 257 186
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -167 189 185
vertex -113 153 185
vertex -113 153 186
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -167 189 185
vertex -113 153 186
vertex -167 189 186
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -121 257 185
vertex -121 257 186
vertex -67 221 186
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -121 257 185
vertex -67 221 186
vertex -67 221 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -167 189 185
vertex -167 189 186
vertex -121 257 186
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -167 189 185
vertex -121 257 186
vertex -121 257 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -113 153 185
vertex -67 221 185
vertex -67 221 186
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -113 153 185
vertex -67 221 186
vertex -113 153 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 154 4 139
vertex 185 50 139
vertex 213 31 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 154 4 139
vertex 213 31 139
vertex 182 -15 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 154 4 180
vertex 182 -15 180
vertex 213 31 180
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 154 4 180
vertex 213 31 180
vertex 185 50 180
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 154 4 139
vertex 182 -15 139
vertex 182 -15 180
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 154 4 139
vertex 182 -15 180
vertex 154 4 180
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 185 50 139
vertex 185 50 180
vertex 213 31 180
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 185 50 139
vertex 213 31 180
vertex 213 31 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 154 4 139
vertex 154 4 180
vertex 185 50 180
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 154 4 139
vertex 185 50 180
vertex 185 50 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 182 -15 139
vertex 213 31 139
vertex 213 31 180
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 182 -15 139
vertex 213 31 180
vertex 182 -15 180
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -314 61 93
vertex -280 111 93
vertex -207 62 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -314 61 93
vertex -207 62 93
vertex -241 12 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -314 61 93
vertex -241 12 93
vertex -207 62 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -314 61 93
vertex -207 62 93
vertex -280 111 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -4 151 186
vertex -37 103 186
vertex -111 153 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -4 151 186
vertex -111 153 186
vertex -79 201 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -4 151 188
vertex -79 201 188
vertex -111 153 188
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -4 151 188
vertex -111 153 188
vertex -37 103 188
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -4 151 186
vertex -79 201 186
vertex -79 201 188
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -4 151 186
vertex -79 201 188
vertex -4 151 188
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -37 103 186
vertex -37 103 188
vertex -111 153 188
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -37 103 186
vertex -111 153 188
vertex -111 153 186
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -4 151 186
vertex -4 151 188
vertex -37 103 188
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -4 151 186
vertex -37 103 188
vertex -37 103 186
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -79 201 186
vertex -111 153 186
vertex -111 153 188
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -79 201 186
vertex -111 153 188
vertex -79 201 188
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -82 -87 186
vertex -52 -43 186
vertex -17 -66 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -82 -87 186
vertex -17 -66 186
vertex -47 -110 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -82 -87 219
vertex -47 -110 219
vertex -17 -66 219
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -82 -87 219
vertex -17 -66 219
vertex -52 -43 219
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex -82 -87 186
vertex -47 -110 186
vertex -47 -110 219
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex -82 -87 186
vertex -47 -110 219
vertex -82 -87 219
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex -52 -43 186
vertex -52 -43 219
vertex -17 -66 219
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex -52 -43 186
vertex -17 -66 219
vertex -17 -66 186
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -82 -87 186
vertex -82 -87 219
vertex -52 -43 219
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -82 -87 186
vertex -52 -43 219
vertex -52 -43 186
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -47 -110 186
vertex -17 -66 186
vertex -17 -66 219
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -47 -110 186
vertex -17 -66 219
vertex -47 -110 219
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 98 84 139
vertex 64 34 139
vertex 30 57 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 98 84 139
vertex 30 57 139
vertex 64 107 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 98 84 167
vertex 64 107 167
vertex 30 57 167
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 98 84 167
vertex 30 57 167
vertex 64 34 167
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 98 84 139
vertex 64 107 139
vertex 64 107 167
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 98 84 139
vertex 64 107 167
vertex 98 84 167
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 64 34 139
vertex 64 34 167
vertex 30 57 167
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 64 34 139
vertex 30 57 167
vertex 30 57 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 98 84 139
vertex 98 84 167
vertex 64 34 167
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 98 84 139
vertex 64 34 167
vertex 64 34 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 64 107 139
vertex 30 57 139
vertex 30 57 167
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 64 107 139
vertex 30 57 167
vertex 64 107 167
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -104 -78 139
vertex -71 -30 139
vertex -35 -55 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -104 -78 139
vertex -35 -55 139
vertex -67 -103 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -104 -78 163
vertex -67 -103 163
vertex -35 -55 163
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -104 -78 163
vertex -35 -55 163
vertex -71 -30 163
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -104 -78 139
vertex -67 -103 139
vertex -67 -103 163
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -104 -78 139
vertex -67 -103 163
vertex -104 -78 163
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -71 -30 139
vertex -71 -30 163
vertex -35 -55 163
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -71 -30 139
vertex -35 -55 163
vertex -35 -55 139
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -104 -78 139
vertex -104 -78 163
vertex -71 -30 163
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -104 -78 139
vertex -71 -30 163
vertex -71 -30 139
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -67 -103 139
vertex -35 -55 139
vertex -35 -55 163
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -67 -103 139
vertex -35 -55 163
vertex -67 -103 163
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -89 137 232
vertex -56 186 232
vertex 12 140 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -89 137 232
vertex 12 140 232
vertex -21 91 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -89 137 233
vertex -21 91 233
vertex 12 140 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -89 137 233
vertex 12 140 233
vertex -56 186 233
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -89 137 232
vertex -21 91 232
vertex -21 91 233
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -89 137 232
vertex -21 91 233
vertex -89 137 233
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -56 186 232
vertex -56 186 233
vertex 12 140 233
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -56 186 232
vertex 12 140 233
vertex 12 140 232
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -89 137 232
vertex -89 137 233
vertex -56 186 233
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -89 137 232
vertex -56 186 233
vertex -56 186 232
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -21 91 232
vertex 12 140 232
vertex 12 140 233
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -21 91 232
vertex 12 140 233
vertex -21 91 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 64 138
vertex -158 29 138
vertex -201 -35 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 64 138
vertex -201 -35 138
vertex -252 0 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 64 139
vertex -252 0 139
vertex -201 -35 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 64 139
vertex -201 -35 139
vertex -158 29 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -209 64 138
vertex -252 0 138
vertex -252 0 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -209 64 138
vertex -252 0 139
vertex -209 64 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -158 29 138
vertex -158 29 139
vertex -201 -35 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -158 29 138
vertex -201 -35 139
vertex -201 -35 138
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -209 64 138
vertex -209 64 139
vertex -158 29 139
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -209 64 138
vertex -158 29 139
vertex -158 29 138
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -252 0 138
vertex -201 -35 138
vertex -201 -35 139
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -252 0 138
vertex -201 -35 139
vertex -252 0 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -88 138 233
vertex -56 185 233
vertex 11 140 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -88 138 233
vertex 11 140 233
vertex -21 92 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -88 138 234
vertex -21 92 234
vertex 11 140 234
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -88 138 234
vertex 11 140 234
vertex -56 185 234
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -88 138 233
vertex -21 92 233
vertex -21 92 234
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -88 138 233
vertex -21 92 234
vertex -88 138 234
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -56 185 233
vertex -56 185 234
vertex 11 140 234
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -56 185 233
vertex 11 140 234
vertex 11 140 233
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -88 138 233
vertex -88 138 234
vertex -56 185 234
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -88 138 233
vertex -56 185 234
vertex -56 185 233
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -21 92 233
vertex 11 140 233
vertex 11 140 234
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -21 92 233
vertex 11 140 234
vertex -21 92 234
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 102 72 186
vertex 73 29 186
vertex 42 50 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 102 72 186
vertex 42 50 186
vertex 71 93 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 102 72 216
vertex 71 93 216
vertex 42 50 216
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 102 72 216
vertex 42 50 216
vertex 73 29 216
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 102 72 186
vertex 71 93 186
vertex 71 93 216
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 102 72 186
vertex 71 93 216
vertex 102 72 216
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 73 29 186
vertex 73 29 216
vertex 42 50 216
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 73 29 186
vertex 42 50 216
vertex 42 50 186
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 102 72 186
vertex 102 72 216
vertex 73 29 216
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 102 72 186
vertex 73 29 216
vertex 73 29 186
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 71 93 186
vertex 42 50 186
vertex 42 50 216
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 71 93 186
vertex 42 50 216
vertex 71 93 216
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 63 139
vertex -159 29 139
vertex -201 -34 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 63 139
vertex -201 -34 139
vertex -251 0 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 63 140
vertex -251 0 140
vertex -201 -34 140
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 63 140
vertex -201 -34 140
vertex -159 29 140
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 63 139
vertex -251 0 139
vertex -251 0 140
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 63 139
vertex -251 0 140
vertex -209 63 140
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -159 29 139
vertex -159 29 140
vertex -201 -34 140
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -159 29 139
vertex -201 -34 140
vertex -201 -34 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -209 63 139
vertex -209 63 140
vertex -159 29 140
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -209 63 139
vertex -159 29 140
vertex -159 29 139
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -251 0 139
vertex -201 -34 139
vertex -201 -34 140
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -251 0 139
vertex -201 -34 140
vertex -251 0 140
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -103 146 138
vertex -154 181 138
vertex -115 239 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -103 146 138
vertex -115 239 138
vertex -63 205 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -103 146 139
vertex -63 205 139
vertex -115 239 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -103 146 139
vertex -115 239 139
vertex -154 181 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -103 146 138
vertex -63 205 138
vertex -63 205 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -103 146 138
vertex -63 205 139
vertex -103 146 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -154 181 138
vertex -154 181 139
vertex -115 239 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -154 181 138
vertex -115 239 139
vertex -115 239 138
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -103 146 138
vertex -103 146 139
vertex -154 181 139
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -103 146 138
vertex -154 181 139
vertex -154 181 138
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex -63 205 138
vertex -115 239 138
vertex -115 239 139
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex -63 205 138
vertex -115 239 139
vertex -63 205 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 84 42 93
vertex 114 86 93
vertex 140 68 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 84 42 93
vertex 140 68 93
vertex 110 24 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 84 42 125
vertex 110 24 125
vertex 140 68 125
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 84 42 125
vertex 140 68 125
vertex 114 86 125
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 84 42 93
vertex 110 24 93
vertex 110 24 125
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 84 42 93
vertex 110 24 125
vertex 84 42 125
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 114 86 93
vertex 114 86 125
vertex 140 68 125
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 114 86 93
vertex 140 68 125
vertex 140 68 93
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 84 42 93
vertex 84 42 125
vertex 114 86 125
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 84 42 93
vertex 114 86 125
vertex 114 86 93
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 110 24 93
vertex 140 68 93
vertex 140 68 125
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 110 24 93
vertex 140 68 125
vertex 110 24 125
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -196 -32 92
vertex -246 2 92
vertex -206 61 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -196 -32 92
vertex -206 61 92
vertex -156 28 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -196 -32 93
vertex -156 28 93
vertex -206 61 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -196 -32 93
vertex -206 61 93
vertex -246 2 93
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -196 -32 92
vertex -156 28 92
vertex -156 28 93
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -196 -32 92
vertex -156 28 93
vertex -196 -32 93
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -246 2 92
vertex -246 2 93
vertex -206 61 93
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -246 2 92
vertex -206 61 93
vertex -206 61 92
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -196 -32 92
vertex -196 -32 93
vertex -246 2 93
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -196 -32 92
vertex -246 2 93
vertex -246 2 92
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -156 28 92
vertex -206 61 92
vertex -206 61 93
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -156 28 92
vertex -206 61 93
vertex -156 28 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -143 260 92
vertex -94 226 92
vertex -133 167 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -143 260 92
vertex -133 167 92
vertex -183 201 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -143 260 93
vertex -183 201 93
vertex -133 167 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -143 260 93
vertex -133 167 93
vertex -94 226 93
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -143 260 92
vertex -183 201 92
vertex -183 201 93
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -143 260 92
vertex -183 201 93
vertex -143 260 93
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -94 226 92
vertex -94 226 93
vertex -133 167 93
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -94 226 92
vertex -133 167 93
vertex -133 167 92
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -143 260 92
vertex -143 260 93
vertex -94 226 93
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -143 260 92
vertex -94 226 93
vertex -94 226 92
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -183 201 92
vertex -133 167 92
vertex -133 167 93
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -183 201 92
vertex -133 167 93
vertex -183 201 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -201 -40 92
vertex -155 28 92
vertex -113 -1 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -201 -40 92
vertex -113 -1 92
vertex -158 -68 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -201 -40 93
vertex -158 -68 93
vertex -113 -1 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -201 -40 93
vertex -113 -1 93
vertex -155 28 93
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex -201 -40 92
vertex -158 -68 92
vertex -158 -68 93
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex -201 -40 92
vertex -158 -68 93
vertex -201 -40 93
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -155 28 92
vertex -155 28 93
vertex -113 -1 93
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -155 28 92
vertex -113 -1 93
vertex -113 -1 92
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -201 -40 92
vertex -201 -40 93
vertex -155 28 93
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -201 -40 92
vertex -155 28 93
vertex -155 28 92
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -158 -68 92
vertex -113 -1 92
vertex -113 -1 93
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -158 -68 92
vertex -113 -1 93
vertex -158 -68 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -41 105 92
vertex -84 134 92
vertex -40 198 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -41 105 92
vertex -40 198 92
vertex 2 169 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -41 105 93
vertex 2 169 93
vertex -40 198 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -41 105 93
vertex -40 198 93
vertex -84 134 93
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -41 105 92
vertex 2 169 92
vertex 2 169 93
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -41 105 92
vertex 2 169 93
vertex -41 105 93
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -84 134 92
vertex -84 134 93
vertex -40 198 93
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -84 134 92
vertex -40 198 93
vertex -40 198 92
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -41 105 92
vertex -41 105 93
vertex -84 134 93
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -41 105 92
vertex -84 134 93
vertex -84 134 92
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 2 169 92
vertex -40 198 92
vertex -40 198 93
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 2 169 92
vertex -40 198 93
vertex 2 169 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 29 -126 185
vertex 42 -106 185
vertex 175 -195 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 29 -126 185
vertex 175 -195 185
vertex 161 -215 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 29 -126 186
vertex 161 -215 186
vertex 175 -195 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 29 -126 186
vertex 175 -195 186
vertex 42 -106 186
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 29 -126 185
vertex 161 -215 185
vertex 161 -215 186
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 29 -126 185
vertex 161 -215 186
vertex 29 -126 186
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 42 -106 185
vertex 42 -106 186
vertex 175 -195 186
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 42 -106 185
vertex 175 -195 186
vertex 175 -195 185
endloop
endfacet
facet normal -0.84 0.54 0
outer loop
vertex 29 -126 185
vertex 29 -126 186
vertex 42 -106 186
endloop
endfacet
facet normal -0.84 0.54 0
outer loop
vertex 29 -126 185
vertex 42 -106 186
vertex 42 -106 185
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 161 -215 185
vertex 175 -195 185
vertex 175 -195 186
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 161 -215 185
vertex 175 -195 186
vertex 161 -215 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -157 -69 138
vertex -112 -2 138
vertex -72 -29 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -157 -69 138
vertex -72 -29 138
vertex -117 -95 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -157 -69 139
vertex -117 -95 139
vertex -72 -29 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -157 -69 139
vertex -72 -29 139
vertex -112 -2 139
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -157 -69 138
vertex -117 -95 138
vertex -117 -95 139
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex -157 -69 138
vertex -117 -95 139
vertex -157 -69 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -112 -2 138
vertex -112 -2 139
vertex -72 -29 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -112 -2 138
vertex -72 -29 139
vertex -72 -29 138
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -157 -69 138
vertex -157 -69 139
vertex -112 -2 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -157 -69 138
vertex -112 -2 139
vertex -112 -2 138
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -117 -95 138
vertex -72 -29 138
vertex -72 -29 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -117 -95 138
vertex -72 -29 139
vertex -117 -95 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 205 -101 16
vertex 197 -95 16
vertex 200 -90 16
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 205 -101 16
vertex 200 -90 16
vertex 209 -96 16
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 205 -101 260
vertex 209 -96 260
vertex 200 -90 260
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 205 -101 260
vertex 200 -90 260
vertex 197 -95 260
endloop
endfacet
facet normal 0.78 -0.62 0
outer loop
vertex 205 -101 16
vertex 209 -96 16
vertex 209 -96 260
endloop
endfacet
facet normal 0.78 -0.62 0
outer loop
vertex 205 -101 16
vertex 209 -96 260
vertex 205 -101 260
endloop
endfacet
facet normal -0.86 0.51 0
outer loop
vertex 197 -95 16
vertex 197 -95 260
vertex 200 -90 260
endloop
endfacet
facet normal -0.86 0.51 0
outer loop
vertex 197 -95 16
vertex 200 -90 260
vertex 200 -90 16
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex 205 -101 16
vertex 205 -101 260
vertex 197 -95 260
endloop
endfacet
facet normal -0.6 -0.8 0
outer loop
vertex 205 -101 16
vertex 197 -95 260
vertex 197 -95 16
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 209 -96 16
vertex 200 -90 16
vertex 200 -90 260
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 209 -96 16
vertex 200 -90 260
vertex 209 -96 260
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 -157 16
vertex 159 -152 16
vertex 162 -147 16
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 -157 16
vertex 162 -147 16
vertex 171 -152 16
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 -157 260
vertex 171 -152 260
vertex 162 -147 260
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 -157 260
vertex 162 -147 260
vertex 159 -152 260
endloop
endfacet
facet normal 0.78 -0.62 0
outer loop
vertex 167 -157 16
vertex 171 -152 16
vertex 171 -152 260
endloop
endfacet
facet normal 0.78 -0.62 0
outer loop
vertex 167 -157 16
vertex 171 -152 260
vertex 167 -157 260
endloop
endfacet
facet normal -0.86 0.51 0
outer loop
vertex 159 -152 16
vertex 159 -152 260
vertex 162 -147 260
endloop
endfacet
facet normal -0.86 0.51 0
outer loop
vertex 159 -152 16
vertex 162 -147 260
vertex 162 -147 16
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex 167 -157 16
vertex 167 -157 260
vertex 159 -152 260
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex 167 -157 16
vertex 159 -152 260
vertex 159 -152 16
endloop
endfacet
facet normal 0.49 0.87 0
outer loop
vertex 171 -152 16
vertex 162 -147 16
vertex 162 -147 260
endloop
endfacet
facet normal 0.49 0.87 0
outer loop
vertex 171 -152 16
vertex 162 -147 260
vertex 171 -152 260
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -121 232 139
vertex -155 182 139
vertex -208 218 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -121 232 139
vertex -208 218 139
vertex -174 268 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -121 232 140
vertex -174 268 140
vertex -208 218 140
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -121 232 140
vertex -208 218 140
vertex -155 182 140
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -121 232 139
vertex -174 268 139
vertex -174 268 140
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -121 232 139
vertex -174 268 140
vertex -121 232 140
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -155 182 139
vertex -155 182 140
vertex -208 218 140
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -155 182 139
vertex -208 218 140
vertex -208 218 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -121 232 139
vertex -121 232 140
vertex -155 182 140
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -121 232 139
vertex -155 182 140
vertex -155 182 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -174 268 139
vertex -208 218 139
vertex -208 218 140
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -174 268 139
vertex -208 218 140
vertex -174 268 140
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -63 -101 93
vertex -33 -56 93
vertex 0 -78 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -63 -101 93
vertex 0 -78 93
vertex -31 -122 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -63 -101 112
vertex -31 -122 112
vertex 0 -78 112
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -63 -101 112
vertex 0 -78 112
vertex -33 -56 112
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex -63 -101 93
vertex -31 -122 93
vertex -31 -122 112
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex -63 -101 93
vertex -31 -122 112
vertex -63 -101 112
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -33 -56 93
vertex -33 -56 112
vertex 0 -78 112
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -33 -56 93
vertex 0 -78 112
vertex 0 -78 93
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -63 -101 93
vertex -63 -101 112
vertex -33 -56 112
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -63 -101 93
vertex -33 -56 112
vertex -33 -56 93
endloop
endfacet
facet normal 0.82 -0.58 0
outer loop
vertex -31 -122 93
vertex 0 -78 93
vertex 0 -78 112
endloop
endfacet
facet normal 0.82 -0.58 0
outer loop
vertex -31 -122 93
vertex 0 -78 112
vertex -31 -122 112
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -41 106 93
vertex -83 134 93
vertex -40 197 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -41 106 93
vertex -40 197 93
vertex 1 169 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -41 106 93
vertex 1 169 93
vertex -40 197 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -41 106 93
vertex -40 197 93
vertex -83 134 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -84 134 92
vertex -133 167 92
vertex -98 218 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -84 134 92
vertex -98 218 92
vertex -49 185 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -84 134 93
vertex -49 185 93
vertex -98 218 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -84 134 93
vertex -98 218 93
vertex -133 167 93
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -84 134 92
vertex -49 185 92
vertex -49 185 93
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -84 134 92
vertex -49 185 93
vertex -84 134 93
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -133 167 92
vertex -133 167 93
vertex -98 218 93
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -133 167 92
vertex -98 218 93
vertex -98 218 92
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -84 134 92
vertex -84 134 93
vertex -133 167 93
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -84 134 92
vertex -133 167 93
vertex -133 167 92
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -49 185 92
vertex -98 218 92
vertex -98 218 93
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -49 185 92
vertex -98 218 93
vertex -49 185 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 13 -87 233
vertex 43 -107 233
vertex 19 -142 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 13 -87 233
vertex 19 -142 233
vertex -11 -121 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 13 -87 262
vertex -11 -121 262
vertex 19 -142 262
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 13 -87 262
vertex 19 -142 262
vertex 43 -107 262
endloop
endfacet
facet normal -0.82 0.58 0
outer loop
vertex 13 -87 233
vertex -11 -121 233
vertex -11 -121 262
endloop
endfacet
facet normal -0.82 0.58 0
outer loop
vertex 13 -87 233
vertex -11 -121 262
vertex 13 -87 262
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 43 -107 233
vertex 43 -107 262
vertex 19 -142 262
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 43 -107 233
vertex 19 -142 262
vertex 19 -142 233
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 13 -87 233
vertex 13 -87 262
vertex 43 -107 262
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 13 -87 233
vertex 43 -107 262
vertex 43 -107 233
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -11 -121 233
vertex 19 -142 233
vertex 19 -142 262
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -11 -121 233
vertex 19 -142 262
vertex -11 -121 262
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -182 62 231
vertex -230 95 231
vertex -195 146 231
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -182 62 231
vertex -195 146 231
vertex -147 114 231
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -182 62 232
vertex -147 114 232
vertex -195 146 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -182 62 232
vertex -195 146 232
vertex -230 95 232
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -182 62 231
vertex -147 114 231
vertex -147 114 232
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -182 62 231
vertex -147 114 232
vertex -182 62 232
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -230 95 231
vertex -230 95 232
vertex -195 146 232
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -230 95 231
vertex -195 146 232
vertex -195 146 231
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -182 62 231
vertex -182 62 232
vertex -230 95 232
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -182 62 231
vertex -230 95 232
vertex -230 95 231
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -147 114 231
vertex -195 146 231
vertex -195 146 232
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -147 114 231
vertex -195 146 232
vertex -147 114 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -131 100 199
vertex -218 159 199
vertex -217 161 199
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -131 100 199
vertex -217 161 199
vertex -130 102 199
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -131 100 231
vertex -130 102 231
vertex -217 161 231
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -131 100 231
vertex -217 161 231
vertex -218 159 231
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -131 100 199
vertex -130 102 199
vertex -130 102 231
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -131 100 199
vertex -130 102 231
vertex -131 100 231
endloop
endfacet
facet normal -0.89 0.45 0
outer loop
vertex -218 159 199
vertex -218 159 231
vertex -217 161 231
endloop
endfacet
facet normal -0.89 0.45 0
outer loop
vertex -218 159 199
vertex -217 161 231
vertex -217 161 199
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -131 100 199
vertex -131 100 231
vertex -218 159 231
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -131 100 199
vertex -218 159 231
vertex -218 159 199
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -130 102 199
vertex -217 161 199
vertex -217 161 231
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -130 102 199
vertex -217 161 231
vertex -130 102 231
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -164 50 199
vertex -252 109 199
vertex -251 111 199
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -164 50 199
vertex -251 111 199
vertex -163 52 199
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -164 50 231
vertex -163 52 231
vertex -251 111 231
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -164 50 231
vertex -251 111 231
vertex -252 109 231
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -164 50 199
vertex -163 52 199
vertex -163 52 231
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -164 50 199
vertex -163 52 231
vertex -164 50 231
endloop
endfacet
facet normal -0.89 0.45 0
outer loop
vertex -252 109 199
vertex -252 109 231
vertex -251 111 231
endloop
endfacet
facet normal -0.89 0.45 0
outer loop
vertex -252 109 199
vertex -251 111 231
vertex -251 111 199
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -164 50 199
vertex -164 50 231
vertex -252 109 231
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -164 50 199
vertex -252 109 231
vertex -252 109 199
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -163 52 199
vertex -251 111 199
vertex -251 111 231
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -163 52 199
vertex -251 111 231
vertex -163 52 231
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 125 16 233
vertex 152 56 233
vertex 171 43 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 125 16 233
vertex 171 43 233
vertex 145 3 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 125 16 267
vertex 145 3 267
vertex 171 43 267
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 125 16 267
vertex 171 43 267
vertex 152 56 267
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 125 16 233
vertex 145 3 233
vertex 145 3 267
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 125 16 233
vertex 145 3 267
vertex 125 16 267
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 152 56 233
vertex 152 56 267
vertex 171 43 267
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 152 56 233
vertex 171 43 267
vertex 171 43 233
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 125 16 233
vertex 125 16 267
vertex 152 56 267
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 125 16 233
vertex 152 56 267
vertex 152 56 233
endloop
endfacet
facet normal 0.84 -0.54 0
outer loop
vertex 145 3 233
vertex 171 43 233
vertex 171 43 267
endloop
endfacet
facet normal 0.84 -0.54 0
outer loop
vertex 145 3 233
vertex 171 43 267
vertex 145 3 267
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 74 185
vertex 49 141 185
vertex 85 116 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4 74 185
vertex 85 116 185
vertex 40 50 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 74 186
vertex 40 50 186
vertex 85 116 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4 74 186
vertex 85 116 186
vertex 49 141 186
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 4 74 185
vertex 40 50 185
vertex 40 50 186
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 4 74 185
vertex 40 50 186
vertex 4 74 186
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 49 141 185
vertex 49 141 186
vertex 85 116 186
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 49 141 185
vertex 85 116 186
vertex 85 116 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 4 74 185
vertex 4 74 186
vertex 49 141 186
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 4 74 185
vertex 49 141 186
vertex 49 141 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 40 50 185
vertex 85 116 185
vertex 85 116 186
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 40 50 185
vertex 85 116 186
vertex 40 50 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -302 72 174
vertex -278 108 174
vertex -214 65 174
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -302 72 174
vertex -214 65 174
vertex -239 29 174
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -302 72 176
vertex -239 29 176
vertex -214 65 176
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -302 72 176
vertex -214 65 176
vertex -278 108 176
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -302 72 174
vertex -239 29 174
vertex -239 29 176
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -302 72 174
vertex -239 29 176
vertex -302 72 176
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -278 108 174
vertex -278 108 176
vertex -214 65 176
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -278 108 174
vertex -214 65 176
vertex -214 65 174
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -302 72 174
vertex -302 72 176
vertex -278 108 176
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -302 72 174
vertex -278 108 176
vertex -278 108 174
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -239 29 174
vertex -214 65 174
vertex -214 65 176
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -239 29 174
vertex -214 65 176
vertex -239 29 176
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 110 101 138
vertex 65 34 138
vertex 30 57 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 110 101 138
vertex 30 57 138
vertex 75 125 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 110 101 139
vertex 75 125 139
vertex 30 57 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 110 101 139
vertex 30 57 139
vertex 65 34 139
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 110 101 138
vertex 75 125 138
vertex 75 125 139
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 110 101 138
vertex 75 125 139
vertex 110 101 139
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 65 34 138
vertex 65 34 139
vertex 30 57 139
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 65 34 138
vertex 30 57 139
vertex 30 57 138
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 110 101 138
vertex 110 101 139
vertex 65 34 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 110 101 138
vertex 65 34 139
vertex 65 34 138
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 75 125 138
vertex 30 57 138
vertex 30 57 139
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 75 125 138
vertex 30 57 139
vertex 75 125 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -111 19 198
vertex -162 54 198
vertex -132 98 198
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -111 19 198
vertex -132 98 198
vertex -80 64 198
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -111 19 199
vertex -80 64 199
vertex -132 98 199
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -111 19 199
vertex -132 98 199
vertex -162 54 199
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -111 19 198
vertex -80 64 198
vertex -80 64 199
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -111 19 198
vertex -80 64 199
vertex -111 19 199
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -162 54 198
vertex -162 54 199
vertex -132 98 199
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -162 54 198
vertex -132 98 199
vertex -132 98 198
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -111 19 198
vertex -111 19 199
vertex -162 54 199
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -111 19 198
vertex -162 54 199
vertex -162 54 198
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex -80 64 198
vertex -132 98 198
vertex -132 98 199
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex -80 64 198
vertex -132 98 199
vertex -80 64 199
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 6 -135 93
vertex 31 -99 93
vertex 51 -112 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 6 -135 93
vertex 51 -112 93
vertex 27 -149 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 6 -135 127
vertex 27 -149 127
vertex 51 -112 127
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 6 -135 127
vertex 51 -112 127
vertex 31 -99 127
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 6 -135 93
vertex 27 -149 93
vertex 27 -149 127
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 6 -135 93
vertex 27 -149 127
vertex 6 -135 127
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex 31 -99 93
vertex 31 -99 127
vertex 51 -112 127
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex 31 -99 93
vertex 51 -112 127
vertex 51 -112 93
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 6 -135 93
vertex 6 -135 127
vertex 31 -99 127
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 6 -135 93
vertex 31 -99 127
vertex 31 -99 93
endloop
endfacet
facet normal 0.84 -0.54 0
outer loop
vertex 27 -149 93
vertex 51 -112 93
vertex 51 -112 127
endloop
endfacet
facet normal 0.84 -0.54 0
outer loop
vertex 27 -149 93
vertex 51 -112 127
vertex 27 -149 127
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -192 -22 138
vertex -157 29 138
vertex -113 -1 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -192 -22 138
vertex -113 -1 138
vertex -147 -52 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -192 -22 139
vertex -147 -52 139
vertex -113 -1 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -192 -22 139
vertex -113 -1 139
vertex -157 29 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -192 -22 138
vertex -147 -52 138
vertex -147 -52 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -192 -22 138
vertex -147 -52 139
vertex -192 -22 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -157 29 138
vertex -157 29 139
vertex -113 -1 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -157 29 138
vertex -113 -1 139
vertex -113 -1 138
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -192 -22 138
vertex -192 -22 139
vertex -157 29 139
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -192 -22 138
vertex -157 29 139
vertex -157 29 138
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -147 -52 138
vertex -113 -1 138
vertex -113 -1 139
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -147 -52 138
vertex -113 -1 139
vertex -147 -52 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -16 166 138
vertex 26 138 138
vertex -10 84 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -16 166 138
vertex -10 84 138
vertex -52 112 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -16 166 139
vertex -52 112 139
vertex -10 84 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -16 166 139
vertex -10 84 139
vertex 26 138 139
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -16 166 138
vertex -52 112 138
vertex -52 112 139
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -16 166 138
vertex -52 112 139
vertex -16 166 139
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 26 138 138
vertex 26 138 139
vertex -10 84 139
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 26 138 138
vertex -10 84 139
vertex -10 84 138
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -16 166 138
vertex -16 166 139
vertex 26 138 139
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -16 166 138
vertex 26 138 139
vertex 26 138 138
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -52 112 138
vertex -10 84 138
vertex -10 84 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -52 112 138
vertex -10 84 139
vertex -52 112 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 99 33 233
vertex 120 65 233
vertex 144 49 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 99 33 233
vertex 144 49 233
vertex 123 17 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 99 33 266
vertex 123 17 266
vertex 144 49 266
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 99 33 266
vertex 144 49 266
vertex 120 65 266
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 99 33 233
vertex 123 17 233
vertex 123 17 266
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 99 33 233
vertex 123 17 266
vertex 99 33 266
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 120 65 233
vertex 120 65 266
vertex 144 49 266
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 120 65 233
vertex 144 49 266
vertex 144 49 233
endloop
endfacet
facet normal -0.84 0.55 0
outer loop
vertex 99 33 233
vertex 99 33 266
vertex 120 65 266
endloop
endfacet
facet normal -0.84 0.55 0
outer loop
vertex 99 33 233
vertex 120 65 266
vertex 120 65 233
endloop
endfacet
facet normal 0.84 -0.55 0
outer loop
vertex 123 17 233
vertex 144 49 233
vertex 144 49 266
endloop
endfacet
facet normal 0.84 -0.55 0
outer loop
vertex 123 17 233
vertex 144 49 266
vertex 123 17 266
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 58 39 233
vertex 82 76 233
vertex 111 56 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 58 39 233
vertex 111 56 233
vertex 87 20 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 58 39 256
vertex 87 20 256
vertex 111 56 256
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 58 39 256
vertex 111 56 256
vertex 82 76 256
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 58 39 233
vertex 87 20 233
vertex 87 20 256
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 58 39 233
vertex 87 20 256
vertex 58 39 256
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 82 76 233
vertex 82 76 256
vertex 111 56 256
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 82 76 233
vertex 111 56 256
vertex 111 56 233
endloop
endfacet
facet normal -0.84 0.54 0
outer loop
vertex 58 39 233
vertex 58 39 256
vertex 82 76 256
endloop
endfacet
facet normal -0.84 0.54 0
outer loop
vertex 58 39 233
vertex 82 76 256
vertex 82 76 233
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 87 20 233
vertex 111 56 233
vertex 111 56 256
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 87 20 233
vertex 111 56 256
vertex 87 20 256
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -93 -103 185
vertex -52 -42 185
vertex -16 -66 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -93 -103 185
vertex -16 -66 185
vertex -57 -127 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -93 -103 186
vertex -57 -127 186
vertex -16 -66 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -93 -103 186
vertex -16 -66 186
vertex -52 -42 186
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -93 -103 185
vertex -57 -127 185
vertex -57 -127 186
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -93 -103 185
vertex -57 -127 186
vertex -93 -103 186
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -52 -42 185
vertex -52 -42 186
vertex -16 -66 186
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -52 -42 185
vertex -16 -66 186
vertex -16 -66 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -93 -103 185
vertex -93 -103 186
vertex -52 -42 186
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -93 -103 185
vertex -52 -42 186
vertex -52 -42 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -57 -127 185
vertex -16 -66 185
vertex -16 -66 186
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -57 -127 185
vertex -16 -66 186
vertex -57 -127 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -15 165 139
vertex 25 138 139
vertex -11 85 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -15 165 139
vertex -11 85 139
vertex -51 112 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -15 165 140
vertex -51 112 140
vertex -11 85 140
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -15 165 140
vertex -11 85 140
vertex 25 138 140
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -15 165 139
vertex -51 112 139
vertex -51 112 140
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -15 165 139
vertex -51 112 140
vertex -15 165 140
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 25 138 139
vertex 25 138 140
vertex -11 85 140
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 25 138 139
vertex -11 85 140
vertex -11 85 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -15 165 139
vertex -15 165 140
vertex 25 138 140
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -15 165 139
vertex 25 138 140
vertex 25 138 139
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -51 112 139
vertex -11 85 139
vertex -11 85 140
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -51 112 139
vertex -11 85 140
vertex -51 112 140
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -76 -119 92
vertex -33 -55 92
vertex 0 -77 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -76 -119 92
vertex 0 -77 92
vertex -43 -141 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -76 -119 93
vertex -43 -141 93
vertex 0 -77 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -76 -119 93
vertex 0 -77 93
vertex -33 -55 93
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -76 -119 92
vertex -43 -141 92
vertex -43 -141 93
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -76 -119 92
vertex -43 -141 93
vertex -76 -119 93
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -33 -55 92
vertex -33 -55 93
vertex 0 -77 93
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -33 -55 92
vertex 0 -77 93
vertex 0 -77 92
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -76 -119 92
vertex -76 -119 93
vertex -33 -55 93
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -76 -119 92
vertex -33 -55 93
vertex -33 -55 92
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -43 -141 92
vertex 0 -77 92
vertex 0 -77 93
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -43 -141 92
vertex 0 -77 93
vertex -43 -141 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 18 -90 186
vertex 40 -105 186
vertex 21 -134 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 18 -90 186
vertex 21 -134 186
vertex -1 -119 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 18 -90 223
vertex -1 -119 223
vertex 21 -134 223
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 18 -90 223
vertex 21 -134 223
vertex 40 -105 223
endloop
endfacet
facet normal -0.84 0.55 0
outer loop
vertex 18 -90 186
vertex -1 -119 186
vertex -1 -119 223
endloop
endfacet
facet normal -0.84 0.55 0
outer loop
vertex 18 -90 186
vertex -1 -119 223
vertex 18 -90 223
endloop
endfacet
facet normal 0.84 -0.55 0
outer loop
vertex 40 -105 186
vertex 40 -105 223
vertex 21 -134 223
endloop
endfacet
facet normal 0.84 -0.55 0
outer loop
vertex 40 -105 186
vertex 21 -134 223
vertex 21 -134 186
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 18 -90 186
vertex 18 -90 223
vertex 40 -105 223
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 18 -90 186
vertex 40 -105 223
vertex 40 -105 186
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -1 -119 186
vertex 21 -134 186
vertex 21 -134 223
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -1 -119 186
vertex 21 -134 223
vertex -1 -119 223
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 116 29 93
vertex 117 29 93
vertex 187 -18 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 116 29 93
vertex 187 -18 93
vertex 187 -19 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 116 29 130
vertex 187 -19 130
vertex 187 -18 130
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 116 29 130
vertex 187 -18 130
vertex 117 29 130
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 116 29 93
vertex 187 -19 93
vertex 187 -19 130
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 116 29 93
vertex 187 -19 130
vertex 116 29 130
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 117 29 93
vertex 117 29 130
vertex 187 -18 130
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 117 29 93
vertex 187 -18 130
vertex 187 -18 93
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 116 29 93
vertex 116 29 130
vertex 117 29 130
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 116 29 93
vertex 117 29 130
vertex 117 29 93
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 187 -19 93
vertex 187 -18 93
vertex 187 -18 130
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 187 -19 93
vertex 187 -18 130
vertex 187 -19 130
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 103 9 93
vertex 174 -39 93
vertex 173 -39 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 103 9 130
vertex 173 -39 130
vertex 174 -39 130
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 103 9 93
vertex 173 -39 93
vertex 173 -39 130
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 103 9 93
vertex 173 -39 130
vertex 103 9 130
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 103 9 93
vertex 103 9 130
vertex 174 -39 130
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 103 9 93
vertex 174 -39 130
vertex 174 -39 93
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 173 -39 93
vertex 174 -39 93
vertex 174 -39 130
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 173 -39 93
vertex 174 -39 130
vertex 173 -39 130
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 123 -5 186
vertex 102 9 186
vertex 129 49 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 123 -5 186
vertex 129 49 186
vertex 150 35 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 123 -5 211
vertex 150 35 211
vertex 129 49 211
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 123 -5 211
vertex 129 49 211
vertex 102 9 211
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 123 -5 186
vertex 150 35 186
vertex 150 35 211
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 123 -5 186
vertex 150 35 211
vertex 123 -5 211
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 102 9 186
vertex 102 9 211
vertex 129 49 211
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 102 9 186
vertex 129 49 211
vertex 129 49 186
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 123 -5 186
vertex 123 -5 211
vertex 102 9 211
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 123 -5 186
vertex 102 9 211
vertex 102 9 186
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 150 35 186
vertex 129 49 186
vertex 129 49 211
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 150 35 186
vertex 129 49 211
vertex 150 35 211
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 133 15 139
vertex 157 51 139
vertex 176 39 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 133 15 139
vertex 176 39 139
vertex 151 3 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 133 15 170
vertex 151 3 170
vertex 176 39 170
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 133 15 170
vertex 176 39 170
vertex 157 51 170
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 133 15 139
vertex 151 3 139
vertex 151 3 170
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 133 15 139
vertex 151 3 170
vertex 133 15 170
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 157 51 139
vertex 157 51 170
vertex 176 39 170
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 157 51 139
vertex 176 39 170
vertex 176 39 139
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 133 15 139
vertex 133 15 170
vertex 157 51 170
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 133 15 139
vertex 157 51 170
vertex 157 51 139
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 151 3 139
vertex 176 39 139
vertex 176 39 170
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 151 3 139
vertex 176 39 170
vertex 151 3 170
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -10 84 138
vertex 25 134 138
vertex 63 109 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -10 84 138
vertex 63 109 138
vertex 29 58 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -10 84 139
vertex 29 58 139
vertex 63 109 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -10 84 139
vertex 63 109 139
vertex 25 134 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -10 84 138
vertex 29 58 138
vertex 29 58 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -10 84 138
vertex 29 58 139
vertex -10 84 139
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex 25 134 138
vertex 25 134 139
vertex 63 109 139
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex 25 134 138
vertex 63 109 139
vertex 63 109 138
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -10 84 138
vertex -10 84 139
vertex 25 134 139
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -10 84 138
vertex 25 134 139
vertex 25 134 138
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 29 58 138
vertex 63 109 138
vertex 63 109 139
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 29 58 138
vertex 63 109 139
vertex 29 58 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 140 -15 138
vertex 185 51 138
vertex 214 31 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 140 -15 138
vertex 214 31 138
vertex 169 -35 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 140 -15 139
vertex 169 -35 139
vertex 214 31 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 140 -15 139
vertex 214 31 139
vertex 185 51 139
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 140 -15 138
vertex 169 -35 138
vertex 169 -35 139
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 140 -15 138
vertex 169 -35 139
vertex 140 -15 139
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 185 51 138
vertex 185 51 139
vertex 214 31 139
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 185 51 138
vertex 214 31 139
vertex 214 31 138
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 140 -15 138
vertex 140 -15 139
vertex 185 51 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 140 -15 138
vertex 185 51 139
vertex 185 51 138
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 169 -35 138
vertex 214 31 138
vertex 214 31 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 169 -35 138
vertex 214 31 139
vertex 169 -35 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -145 -52 139
vertex -112 -2 139
vertex -73 -29 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -145 -52 139
vertex -73 -29 139
vertex -106 -78 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -145 -52 140
vertex -106 -78 140
vertex -73 -29 140
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -145 -52 140
vertex -73 -29 140
vertex -112 -2 140
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -145 -52 139
vertex -106 -78 139
vertex -106 -78 140
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -145 -52 139
vertex -106 -78 140
vertex -145 -52 140
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -112 -2 139
vertex -112 -2 140
vertex -73 -29 140
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -112 -2 139
vertex -73 -29 140
vertex -73 -29 139
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -145 -52 139
vertex -145 -52 140
vertex -112 -2 140
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -145 -52 139
vertex -112 -2 140
vertex -112 -2 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -106 -78 139
vertex -73 -29 139
vertex -73 -29 140
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -106 -78 139
vertex -73 -29 140
vertex -106 -78 140
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 64 -149 186
vertex 77 -130 186
vertex 174 -195 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 64 -149 186
vertex 174 -195 186
vertex 161 -214 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 64 -149 188
vertex 161 -214 188
vertex 174 -195 188
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 64 -149 188
vertex 174 -195 188
vertex 77 -130 188
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 64 -149 186
vertex 161 -214 186
vertex 161 -214 188
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 64 -149 186
vertex 161 -214 188
vertex 64 -149 188
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 77 -130 186
vertex 77 -130 188
vertex 174 -195 188
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 77 -130 186
vertex 174 -195 188
vertex 174 -195 186
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 64 -149 186
vertex 64 -149 188
vertex 77 -130 188
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 64 -149 186
vertex 77 -130 188
vertex 77 -130 186
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 161 -214 186
vertex 174 -195 186
vertex 174 -195 188
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 161 -214 186
vertex 174 -195 188
vertex 161 -214 188
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -37 108 92
vertex -5 156 92
vertex 34 130 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -37 108 92
vertex 34 130 92
vertex 2 82 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -37 108 93
vertex 2 82 93
vertex 34 130 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -37 108 93
vertex 34 130 93
vertex -5 156 93
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -37 108 92
vertex 2 82 92
vertex 2 82 93
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -37 108 92
vertex 2 82 93
vertex -37 108 93
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -5 156 92
vertex -5 156 93
vertex 34 130 93
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -5 156 92
vertex 34 130 93
vertex 34 130 92
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -37 108 92
vertex -37 108 93
vertex -5 156 93
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -37 108 92
vertex -5 156 93
vertex -5 156 92
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 2 82 92
vertex 34 130 92
vertex 34 130 93
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 2 82 92
vertex 34 130 93
vertex 2 82 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -4 149 185
vertex 35 122 185
vertex 3 75 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -4 149 185
vertex 3 75 185
vertex -36 101 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -4 149 186
vertex -36 101 186
vertex 3 75 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -4 149 186
vertex 3 75 186
vertex 35 122 186
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -4 149 185
vertex -36 101 185
vertex -36 101 186
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -4 149 185
vertex -36 101 186
vertex -4 149 186
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 35 122 185
vertex 35 122 186
vertex 3 75 186
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 35 122 185
vertex 3 75 186
vertex 3 75 185
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -4 149 185
vertex -4 149 186
vertex 35 122 186
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -4 149 185
vertex 35 122 186
vertex 35 122 185
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -36 101 185
vertex 3 75 185
vertex 3 75 186
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -36 101 185
vertex 3 75 186
vertex -36 101 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -104 -78 138
vertex -71 -29 138
vertex -34 -54 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -104 -78 138
vertex -34 -54 138
vertex -67 -103 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -104 -78 139
vertex -67 -103 139
vertex -34 -54 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -104 -78 139
vertex -34 -54 139
vertex -71 -29 139
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -104 -78 138
vertex -67 -103 138
vertex -67 -103 139
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -104 -78 138
vertex -67 -103 139
vertex -104 -78 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -71 -29 138
vertex -71 -29 139
vertex -34 -54 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -71 -29 138
vertex -34 -54 139
vertex -34 -54 138
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -104 -78 138
vertex -104 -78 139
vertex -71 -29 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -104 -78 138
vertex -71 -29 139
vertex -71 -29 138
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -67 -103 138
vertex -34 -54 138
vertex -34 -54 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -67 -103 138
vertex -34 -54 139
vertex -67 -103 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -15 -105 138
vertex 3 -79 138
vertex 73 -126 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -15 -105 138
vertex 73 -126 138
vertex 55 -152 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -15 -105 139
vertex 55 -152 139
vertex 73 -126 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -15 -105 139
vertex 73 -126 139
vertex 3 -79 139
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -15 -105 138
vertex 55 -152 138
vertex 55 -152 139
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -15 -105 138
vertex 55 -152 139
vertex -15 -105 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 3 -79 138
vertex 3 -79 139
vertex 73 -126 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 3 -79 138
vertex 73 -126 139
vertex 73 -126 138
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -15 -105 138
vertex -15 -105 139
vertex 3 -79 139
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -15 -105 138
vertex 3 -79 139
vertex 3 -79 138
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 55 -152 138
vertex 73 -126 138
vertex 73 -126 139
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 55 -152 138
vertex 73 -126 139
vertex 55 -152 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -9 -95 138
vertex -43 -146 138
vertex -79 -122 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -9 -95 138
vertex -79 -122 138
vertex -45 -71 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -9 -95 139
vertex -45 -71 139
vertex -79 -122 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -9 -95 139
vertex -79 -122 139
vertex -43 -146 139
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -9 -95 138
vertex -45 -71 138
vertex -45 -71 139
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -9 -95 138
vertex -45 -71 139
vertex -9 -95 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -43 -146 138
vertex -43 -146 139
vertex -79 -122 139
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -43 -146 138
vertex -79 -122 139
vertex -79 -122 138
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -9 -95 138
vertex -9 -95 139
vertex -43 -146 139
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -9 -95 138
vertex -43 -146 139
vertex -43 -146 138
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -45 -71 138
vertex -79 -122 138
vertex -79 -122 139
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -45 -71 138
vertex -79 -122 139
vertex -45 -71 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -4 148 186
vertex 35 122 186
vertex 3 76 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -4 148 186
vertex 3 76 186
vertex -35 101 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -4 148 187
vertex -35 101 187
vertex 3 76 187
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -4 148 187
vertex 3 76 187
vertex 35 122 187
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -4 148 186
vertex -35 101 186
vertex -35 101 187
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -4 148 186
vertex -35 101 187
vertex -4 148 187
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 35 122 186
vertex 35 122 187
vertex 3 76 187
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 35 122 186
vertex 3 76 187
vertex 3 76 186
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -4 148 186
vertex -4 148 187
vertex 35 122 187
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -4 148 186
vertex 35 122 187
vertex 35 122 186
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex -35 101 186
vertex 3 76 186
vertex 3 76 187
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex -35 101 186
vertex 3 76 187
vertex -35 101 187
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -31 -56 232
vertex 9 -83 232
vertex -21 -127 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -31 -56 232
vertex -21 -127 232
vertex -61 -100 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -31 -56 233
vertex -61 -100 233
vertex -21 -127 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -31 -56 233
vertex -21 -127 233
vertex 9 -83 233
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -31 -56 232
vertex -61 -100 232
vertex -61 -100 233
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -31 -56 232
vertex -61 -100 233
vertex -31 -56 233
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 9 -83 232
vertex 9 -83 233
vertex -21 -127 233
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 9 -83 232
vertex -21 -127 233
vertex -21 -127 232
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -31 -56 232
vertex -31 -56 233
vertex 9 -83 233
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -31 -56 232
vertex 9 -83 233
vertex 9 -83 232
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -61 -100 232
vertex -21 -127 232
vertex -21 -127 233
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -61 -100 232
vertex -21 -127 233
vertex -61 -100 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 116 34 186
vertex 100 10 186
vertex 75 27 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 116 34 186
vertex 75 27 186
vertex 91 50 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 116 34 217
vertex 91 50 217
vertex 75 27 217
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 116 34 217
vertex 75 27 217
vertex 100 10 217
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex 116 34 186
vertex 91 50 186
vertex 91 50 217
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex 116 34 186
vertex 91 50 217
vertex 116 34 217
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 100 10 186
vertex 100 10 217
vertex 75 27 217
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 100 10 186
vertex 75 27 217
vertex 75 27 186
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 116 34 186
vertex 116 34 217
vertex 100 10 217
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 116 34 186
vertex 100 10 217
vertex 100 10 186
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 91 50 186
vertex 75 27 186
vertex 75 27 217
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 91 50 186
vertex 75 27 217
vertex 91 50 217
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 39 51 92
vertex 73 102 92
vertex 107 79 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 39 51 92
vertex 107 79 92
vertex 73 28 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 39 51 93
vertex 73 28 93
vertex 107 79 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 39 51 93
vertex 107 79 93
vertex 73 102 93
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 39 51 92
vertex 73 28 92
vertex 73 28 93
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 39 51 92
vertex 73 28 93
vertex 39 51 93
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 73 102 92
vertex 73 102 93
vertex 107 79 93
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 73 102 92
vertex 107 79 93
vertex 107 79 92
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 39 51 92
vertex 39 51 93
vertex 73 102 93
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 39 51 92
vertex 73 102 93
vertex 73 102 92
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 73 28 92
vertex 107 79 92
vertex 107 79 93
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 73 28 92
vertex 107 79 93
vertex 73 28 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 20 64 232
vertex 52 111 232
vertex 88 87 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 20 64 232
vertex 88 87 232
vertex 56 40 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 20 64 233
vertex 56 40 233
vertex 88 87 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 20 64 233
vertex 88 87 233
vertex 52 111 233
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 20 64 232
vertex 56 40 232
vertex 56 40 233
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 20 64 232
vertex 56 40 233
vertex 20 64 233
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 52 111 232
vertex 52 111 233
vertex 88 87 233
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 52 111 232
vertex 88 87 233
vertex 88 87 232
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 20 64 232
vertex 20 64 233
vertex 52 111 233
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 20 64 232
vertex 52 111 233
vertex 52 111 232
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 56 40 232
vertex 88 87 232
vertex 88 87 233
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 56 40 232
vertex 88 87 233
vertex 56 40 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -20 91 232
vertex 9 133 232
vertex 48 107 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -20 91 232
vertex 48 107 232
vertex 19 64 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -20 91 233
vertex 19 64 233
vertex 48 107 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -20 91 233
vertex 48 107 233
vertex 9 133 233
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -20 91 232
vertex 19 64 232
vertex 19 64 233
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -20 91 232
vertex 19 64 233
vertex -20 91 233
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 9 133 232
vertex 9 133 233
vertex 48 107 233
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 9 133 232
vertex 48 107 233
vertex 48 107 232
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -20 91 232
vertex -20 91 233
vertex 9 133 233
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -20 91 232
vertex 9 133 233
vertex 9 133 232
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 19 64 232
vertex 48 107 232
vertex 48 107 233
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 19 64 232
vertex 48 107 233
vertex 19 64 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 74 28 92
vertex 113 87 92
vertex 141 68 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 74 28 92
vertex 141 68 92
vertex 101 9 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 74 28 93
vertex 101 9 93
vertex 141 68 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 74 28 93
vertex 141 68 93
vertex 113 87 93
endloop
endfacet
facet normal -0.58 -0.82 0
outer loop
vertex 74 28 92
vertex 101 9 92
vertex 101 9 93
endloop
endfacet
facet normal -0.58 -0.82 0
outer loop
vertex 74 28 92
vertex 101 9 93
vertex 74 28 93
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 113 87 92
vertex 113 87 93
vertex 141 68 93
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 113 87 92
vertex 141 68 93
vertex 141 68 92
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 74 28 92
vertex 74 28 93
vertex 113 87 93
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 74 28 92
vertex 113 87 93
vertex 113 87 92
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 101 9 92
vertex 141 68 92
vertex 141 68 93
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 101 9 92
vertex 141 68 93
vertex 101 9 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -100 -72 92
vertex -71 -29 92
vertex -34 -54 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -100 -72 92
vertex -34 -54 92
vertex -63 -97 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -100 -72 93
vertex -63 -97 93
vertex -34 -54 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -100 -72 93
vertex -34 -54 93
vertex -71 -29 93
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -100 -72 92
vertex -63 -97 92
vertex -63 -97 93
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -100 -72 92
vertex -63 -97 93
vertex -100 -72 93
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -71 -29 92
vertex -71 -29 93
vertex -34 -54 93
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -71 -29 92
vertex -34 -54 93
vertex -34 -54 92
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -100 -72 92
vertex -100 -72 93
vertex -71 -29 93
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -100 -72 92
vertex -71 -29 93
vertex -71 -29 92
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -63 -97 92
vertex -34 -54 92
vertex -34 -54 93
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -63 -97 92
vertex -34 -54 93
vertex -63 -97 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 22 -141 233
vertex 44 -108 233
vertex 63 -120 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 22 -141 233
vertex 63 -120 233
vertex 40 -153 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 22 -141 258
vertex 40 -153 258
vertex 63 -120 258
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 22 -141 258
vertex 63 -120 258
vertex 44 -108 258
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 22 -141 233
vertex 40 -153 233
vertex 40 -153 258
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 22 -141 233
vertex 40 -153 258
vertex 22 -141 258
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 44 -108 233
vertex 44 -108 258
vertex 63 -120 258
endloop
endfacet
facet normal 0.53 0.85 0
outer loop
vertex 44 -108 233
vertex 63 -120 258
vertex 63 -120 233
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 22 -141 233
vertex 22 -141 258
vertex 44 -108 258
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 22 -141 233
vertex 44 -108 258
vertex 44 -108 233
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 40 -153 233
vertex 63 -120 233
vertex 63 -120 258
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex 40 -153 233
vertex 63 -120 258
vertex 40 -153 258
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -19 91 233
vertex 9 132 233
vertex 47 107 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -19 91 233
vertex 47 107 233
vertex 19 65 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -19 91 234
vertex 19 65 234
vertex 47 107 234
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -19 91 234
vertex 47 107 234
vertex 9 132 234
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -19 91 233
vertex 19 65 233
vertex 19 65 234
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -19 91 233
vertex 19 65 234
vertex -19 91 234
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex 9 132 233
vertex 9 132 234
vertex 47 107 234
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex 9 132 233
vertex 47 107 234
vertex 47 107 233
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -19 91 233
vertex -19 91 234
vertex 9 132 234
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -19 91 233
vertex 9 132 234
vertex 9 132 233
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 19 65 233
vertex 47 107 233
vertex 47 107 234
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 19 65 233
vertex 47 107 234
vertex 19 65 234
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 102 8 92
vertex 117 30 92
vertex 188 -18 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 102 8 92
vertex 188 -18 92
vertex 173 -40 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 102 8 93
vertex 173 -40 93
vertex 188 -18 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 102 8 93
vertex 188 -18 93
vertex 117 30 93
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 102 8 92
vertex 173 -40 92
vertex 173 -40 93
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 102 8 92
vertex 173 -40 93
vertex 102 8 93
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 117 30 92
vertex 117 30 93
vertex 188 -18 93
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 117 30 92
vertex 188 -18 93
vertex 188 -18 92
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 102 8 92
vertex 102 8 93
vertex 117 30 93
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 102 8 92
vertex 117 30 93
vertex 117 30 92
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 173 -40 92
vertex 188 -18 92
vertex 188 -18 93
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 173 -40 92
vertex 188 -18 93
vertex 173 -40 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -14 -105 139
vertex 3 -80 139
vertex 66 -122 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -14 -105 139
vertex 66 -122 139
vertex 49 -147 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -14 -105 140
vertex 49 -147 140
vertex 66 -122 140
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -14 -105 140
vertex 66 -122 140
vertex 3 -80 140
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -14 -105 139
vertex 49 -147 139
vertex 49 -147 140
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -14 -105 139
vertex 49 -147 140
vertex -14 -105 140
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 3 -80 139
vertex 3 -80 140
vertex 66 -122 140
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 3 -80 139
vertex 66 -122 140
vertex 66 -122 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -14 -105 139
vertex -14 -105 140
vertex 3 -80 140
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -14 -105 139
vertex 3 -80 140
vertex 3 -80 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 49 -147 139
vertex 66 -122 139
vertex 66 -122 140
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 49 -147 139
vertex 66 -122 140
vertex 49 -147 140
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -325 43 185
vertex -234 178 185
vertex -231 176 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -325 43 185
vertex -231 176 185
vertex -322 41 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -325 43 195
vertex -322 41 195
vertex -231 176 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -325 43 195
vertex -231 176 195
vertex -234 178 195
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -325 43 185
vertex -322 41 185
vertex -322 41 195
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -325 43 185
vertex -322 41 195
vertex -325 43 195
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -234 178 185
vertex -234 178 195
vertex -231 176 195
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -234 178 185
vertex -231 176 195
vertex -231 176 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -325 43 185
vertex -325 43 195
vertex -234 178 195
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -325 43 185
vertex -234 178 195
vertex -234 178 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -322 41 185
vertex -231 176 185
vertex -231 176 195
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -322 41 185
vertex -231 176 195
vertex -322 41 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -262 0 185
vertex -171 135 185
vertex -168 133 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -262 0 185
vertex -168 133 185
vertex -259 -2 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -262 0 195
vertex -259 -2 195
vertex -168 133 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -262 0 195
vertex -168 133 195
vertex -171 135 195
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -262 0 185
vertex -259 -2 185
vertex -259 -2 195
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -262 0 185
vertex -259 -2 195
vertex -262 0 195
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -171 135 185
vertex -171 135 195
vertex -168 133 195
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -171 135 185
vertex -168 133 195
vertex -168 133 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -262 0 185
vertex -262 0 195
vertex -171 135 195
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -262 0 185
vertex -171 135 195
vertex -171 135 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -259 -2 185
vertex -168 133 185
vertex -168 133 195
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -259 -2 185
vertex -168 133 195
vertex -259 -2 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -199 -42 185
vertex -108 93 185
vertex -105 91 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -199 -42 185
vertex -105 91 185
vertex -196 -44 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -199 -42 195
vertex -196 -44 195
vertex -105 91 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -199 -42 195
vertex -105 91 195
vertex -108 93 195
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -199 -42 185
vertex -196 -44 185
vertex -196 -44 195
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -199 -42 185
vertex -196 -44 195
vertex -199 -42 195
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -108 93 185
vertex -108 93 195
vertex -105 91 195
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -108 93 185
vertex -105 91 195
vertex -105 91 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -199 -42 185
vertex -199 -42 195
vertex -108 93 195
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -199 -42 185
vertex -108 93 195
vertex -108 93 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -196 -44 185
vertex -105 91 185
vertex -105 91 195
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -196 -44 185
vertex -105 91 195
vertex -196 -44 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -145 -79 185
vertex -54 56 185
vertex -51 54 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -145 -79 185
vertex -51 54 185
vertex -142 -81 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -145 -79 195
vertex -142 -81 195
vertex -51 54 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -145 -79 195
vertex -51 54 195
vertex -54 56 195
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -145 -79 185
vertex -142 -81 185
vertex -142 -81 195
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -145 -79 185
vertex -142 -81 195
vertex -145 -79 195
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -54 56 185
vertex -54 56 195
vertex -51 54 195
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -54 56 185
vertex -51 54 195
vertex -51 54 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -145 -79 185
vertex -145 -79 195
vertex -54 56 195
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -145 -79 185
vertex -54 56 195
vertex -54 56 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -142 -81 185
vertex -51 54 185
vertex -51 54 195
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -142 -81 185
vertex -51 54 195
vertex -142 -81 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 112 36 139
vertex 134 21 139
vertex 119 -2 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 112 36 139
vertex 119 -2 139
vertex 96 13 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 112 36 166
vertex 96 13 166
vertex 119 -2 166
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 112 36 166
vertex 119 -2 166
vertex 134 21 166
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 112 36 139
vertex 96 13 139
vertex 96 13 166
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 112 36 139
vertex 96 13 166
vertex 112 36 166
endloop
endfacet
facet normal 0.84 -0.55 0
outer loop
vertex 134 21 139
vertex 134 21 166
vertex 119 -2 166
endloop
endfacet
facet normal 0.84 -0.55 0
outer loop
vertex 134 21 139
vertex 119 -2 166
vertex 119 -2 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 112 36 139
vertex 112 36 166
vertex 134 21 166
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 112 36 139
vertex 134 21 166
vertex 134 21 139
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 96 13 139
vertex 119 -2 139
vertex 119 -2 166
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 96 13 139
vertex 119 -2 166
vertex 96 13 166
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -51 116 128
vertex -70 129 128
vertex -31 187 128
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -51 116 128
vertex -31 187 128
vertex -12 174 128
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -51 116 134
vertex -12 174 134
vertex -31 187 134
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -51 116 134
vertex -31 187 134
vertex -70 129 134
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -51 116 128
vertex -12 174 128
vertex -12 174 134
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -51 116 128
vertex -12 174 134
vertex -51 116 134
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -70 129 128
vertex -70 129 134
vertex -31 187 134
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -70 129 128
vertex -31 187 134
vertex -31 187 128
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -51 116 128
vertex -51 116 134
vertex -70 129 134
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -51 116 128
vertex -70 129 134
vertex -70 129 128
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -12 174 128
vertex -31 187 128
vertex -31 187 134
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -12 174 128
vertex -31 187 134
vertex -12 174 134
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 103 9 93
vertex 117 29 93
vertex 187 -18 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 103 9 93
vertex 187 -18 93
vertex 173 -39 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 103 9 93
vertex 173 -39 93
vertex 187 -18 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 103 9 93
vertex 187 -18 93
vertex 117 29 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 103 9 130
vertex 117 29 130
vertex 187 -18 130
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 103 9 130
vertex 187 -18 130
vertex 173 -39 130
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 103 9 131
vertex 173 -39 131
vertex 187 -18 131
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 103 9 131
vertex 187 -18 131
vertex 117 29 131
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 103 9 130
vertex 173 -39 130
vertex 173 -39 131
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 103 9 130
vertex 173 -39 131
vertex 103 9 131
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 117 29 130
vertex 117 29 131
vertex 187 -18 131
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 117 29 130
vertex 187 -18 131
vertex 187 -18 130
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 103 9 130
vertex 103 9 131
vertex 117 29 131
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 103 9 130
vertex 117 29 131
vertex 117 29 130
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 173 -39 130
vertex 187 -18 130
vertex 187 -18 131
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 173 -39 130
vertex 187 -18 131
vertex 173 -39 131
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 103 72 185
vertex 73 28 185
vertex 41 50 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 103 72 185
vertex 41 50 185
vertex 71 94 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 103 72 186
vertex 71 94 186
vertex 41 50 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 103 72 186
vertex 41 50 186
vertex 73 28 186
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 103 72 185
vertex 71 94 185
vertex 71 94 186
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 103 72 185
vertex 71 94 186
vertex 103 72 186
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 73 28 185
vertex 73 28 186
vertex 41 50 186
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 73 28 185
vertex 41 50 186
vertex 41 50 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 103 72 185
vertex 103 72 186
vertex 73 28 186
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 103 72 185
vertex 73 28 186
vertex 73 28 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 71 94 185
vertex 41 50 185
vertex 41 50 186
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 71 94 185
vertex 41 50 186
vertex 71 94 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -329 41 276
vertex -162 290 276
vertex -159 288 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -329 41 276
vertex -159 288 276
vertex -326 40 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -329 41 280
vertex -326 40 280
vertex -159 288 280
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -329 41 280
vertex -159 288 280
vertex -162 290 280
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -329 41 276
vertex -326 40 276
vertex -326 40 280
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -329 41 276
vertex -326 40 280
vertex -329 41 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -162 290 276
vertex -162 290 280
vertex -159 288 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -162 290 276
vertex -159 288 280
vertex -159 288 276
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -329 41 276
vertex -329 41 280
vertex -162 290 280
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -329 41 276
vertex -162 290 280
vertex -162 290 276
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -326 40 276
vertex -159 288 276
vertex -159 288 280
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -326 40 276
vertex -159 288 280
vertex -326 40 280
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -266 -1 276
vertex -99 247 276
vertex -96 245 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -266 -1 276
vertex -96 245 276
vertex -263 -3 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -266 -1 280
vertex -263 -3 280
vertex -96 245 280
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -266 -1 280
vertex -96 245 280
vertex -99 247 280
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -266 -1 276
vertex -263 -3 276
vertex -263 -3 280
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -266 -1 276
vertex -263 -3 280
vertex -266 -1 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -99 247 276
vertex -99 247 280
vertex -96 245 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -99 247 276
vertex -96 245 280
vertex -96 245 276
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -266 -1 276
vertex -266 -1 280
vertex -99 247 280
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -266 -1 276
vertex -99 247 280
vertex -99 247 276
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -263 -3 276
vertex -96 245 276
vertex -96 245 280
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -263 -3 276
vertex -96 245 280
vertex -263 -3 280
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -203 -44 276
vertex -36 205 276
vertex -33 203 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -203 -44 276
vertex -33 203 276
vertex -200 -45 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -203 -44 280
vertex -200 -45 280
vertex -33 203 280
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -203 -44 280
vertex -33 203 280
vertex -36 205 280
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -203 -44 276
vertex -200 -45 276
vertex -200 -45 280
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -203 -44 276
vertex -200 -45 280
vertex -203 -44 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -36 205 276
vertex -36 205 280
vertex -33 203 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -36 205 276
vertex -33 203 280
vertex -33 203 276
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -203 -44 276
vertex -203 -44 280
vertex -36 205 280
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -203 -44 276
vertex -36 205 280
vertex -36 205 276
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -200 -45 276
vertex -33 203 276
vertex -33 203 280
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -200 -45 276
vertex -33 203 280
vertex -200 -45 280
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -149 -80 276
vertex 18 168 276
vertex 21 166 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -149 -80 276
vertex 21 166 276
vertex -146 -82 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -149 -80 280
vertex -146 -82 280
vertex 21 166 280
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -149 -80 280
vertex 21 166 280
vertex 18 168 280
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -149 -80 276
vertex -146 -82 276
vertex -146 -82 280
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -149 -80 276
vertex -146 -82 280
vertex -149 -80 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 18 168 276
vertex 18 168 280
vertex 21 166 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 18 168 276
vertex 21 166 280
vertex 21 166 276
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -149 -80 276
vertex -149 -80 280
vertex 18 168 280
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -149 -80 276
vertex 18 168 280
vertex 18 168 276
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -146 -82 276
vertex 21 166 276
vertex 21 166 280
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -146 -82 276
vertex 21 166 280
vertex -146 -82 280
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -42 -152 276
vertex 125 96 276
vertex 128 94 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -42 -152 276
vertex 128 94 276
vertex -40 -154 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -42 -152 280
vertex -40 -154 280
vertex 128 94 280
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -42 -152 280
vertex 128 94 280
vertex 125 96 280
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -42 -152 276
vertex -40 -154 276
vertex -40 -154 280
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -42 -152 276
vertex -40 -154 280
vertex -42 -152 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 125 96 276
vertex 125 96 280
vertex 128 94 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 125 96 276
vertex 128 94 280
vertex 128 94 276
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -42 -152 276
vertex -42 -152 280
vertex 125 96 280
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -42 -152 276
vertex 125 96 280
vertex 125 96 276
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -40 -154 276
vertex 128 94 276
vertex 128 94 280
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -40 -154 276
vertex 128 94 280
vertex -40 -154 280
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 22 -195 276
vertex 189 53 276
vertex 192 51 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 22 -195 276
vertex 192 51 276
vertex 24 -197 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 22 -195 280
vertex 24 -197 280
vertex 192 51 280
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 22 -195 280
vertex 192 51 280
vertex 189 53 280
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex 22 -195 276
vertex 24 -197 276
vertex 24 -197 280
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex 22 -195 276
vertex 24 -197 280
vertex 22 -195 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 189 53 276
vertex 189 53 280
vertex 192 51 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 189 53 276
vertex 192 51 280
vertex 192 51 276
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 22 -195 276
vertex 22 -195 280
vertex 189 53 280
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 22 -195 276
vertex 189 53 280
vertex 189 53 276
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 24 -197 276
vertex 192 51 276
vertex 192 51 280
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 24 -197 276
vertex 192 51 280
vertex 24 -197 280
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 57 -219 276
vertex 225 29 276
vertex 227 27 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 57 -219 276
vertex 227 27 276
vertex 60 -221 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 57 -219 280
vertex 60 -221 280
vertex 227 27 280
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 57 -219 280
vertex 227 27 280
vertex 225 29 280
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 57 -219 276
vertex 60 -221 276
vertex 60 -221 280
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 57 -219 276
vertex 60 -221 280
vertex 57 -219 280
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex 225 29 276
vertex 225 29 280
vertex 227 27 280
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex 225 29 276
vertex 227 27 280
vertex 227 27 276
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 57 -219 276
vertex 57 -219 280
vertex 225 29 280
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 57 -219 276
vertex 225 29 280
vertex 225 29 276
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 60 -221 276
vertex 227 27 276
vertex 227 27 280
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 60 -221 276
vertex 227 27 280
vertex 60 -221 280
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 108 -254 276
vertex 276 -5 276
vertex 278 -7 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 108 -254 276
vertex 278 -7 276
vertex 111 -255 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 108 -254 280
vertex 111 -255 280
vertex 278 -7 280
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 108 -254 280
vertex 278 -7 280
vertex 276 -5 280
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex 108 -254 276
vertex 111 -255 276
vertex 111 -255 280
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex 108 -254 276
vertex 111 -255 280
vertex 108 -254 280
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex 276 -5 276
vertex 276 -5 280
vertex 278 -7 280
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex 276 -5 276
vertex 278 -7 280
vertex 278 -7 276
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 108 -254 276
vertex 108 -254 280
vertex 276 -5 280
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 108 -254 276
vertex 276 -5 280
vertex 276 -5 276
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 111 -255 276
vertex 278 -7 276
vertex 278 -7 280
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 111 -255 276
vertex 278 -7 280
vertex 111 -255 280
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 160 -288 276
vertex 327 -40 276
vertex 330 -42 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 160 -288 276
vertex 330 -42 276
vertex 163 -290 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 160 -288 280
vertex 163 -290 280
vertex 330 -42 280
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 160 -288 280
vertex 330 -42 280
vertex 327 -40 280
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 160 -288 276
vertex 163 -290 276
vertex 163 -290 280
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 160 -288 276
vertex 163 -290 280
vertex 160 -288 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 327 -40 276
vertex 327 -40 280
vertex 330 -42 280
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 327 -40 276
vertex 330 -42 280
vertex 330 -42 276
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 160 -288 276
vertex 160 -288 280
vertex 327 -40 280
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 160 -288 276
vertex 327 -40 280
vertex 327 -40 276
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 163 -290 276
vertex 330 -42 276
vertex 330 -42 280
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 163 -290 276
vertex 330 -42 280
vertex 163 -290 280
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -77 145 132
vertex -125 177 132
vertex -105 207 132
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -77 145 132
vertex -105 207 132
vertex -57 175 132
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -77 145 133
vertex -57 175 133
vertex -105 207 133
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -77 145 133
vertex -105 207 133
vertex -125 177 133
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -77 145 132
vertex -57 175 132
vertex -57 175 133
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -77 145 132
vertex -57 175 133
vertex -77 145 133
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -125 177 132
vertex -125 177 133
vertex -105 207 133
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -125 177 132
vertex -105 207 133
vertex -105 207 132
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -77 145 132
vertex -77 145 133
vertex -125 177 133
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -77 145 132
vertex -125 177 133
vertex -125 177 132
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -57 175 132
vertex -105 207 132
vertex -105 207 133
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -57 175 132
vertex -105 207 133
vertex -57 175 133
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -44 -110 185
vertex -15 -67 185
vertex 17 -89 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -44 -110 185
vertex 17 -89 185
vertex -12 -132 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -44 -110 186
vertex -12 -132 186
vertex 17 -89 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -44 -110 186
vertex 17 -89 186
vertex -15 -67 186
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -44 -110 185
vertex -12 -132 185
vertex -12 -132 186
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -44 -110 185
vertex -12 -132 186
vertex -44 -110 186
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -15 -67 185
vertex -15 -67 186
vertex 17 -89 186
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -15 -67 185
vertex 17 -89 186
vertex 17 -89 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -44 -110 185
vertex -44 -110 186
vertex -15 -67 186
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -44 -110 185
vertex -15 -67 186
vertex -15 -67 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -12 -132 185
vertex 17 -89 185
vertex 17 -89 186
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -12 -132 185
vertex 17 -89 186
vertex -12 -132 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -27 154 188
vertex -48 123 188
vertex -88 150 188
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -27 154 188
vertex -88 150 188
vertex -67 181 188
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -27 154 191
vertex -67 181 191
vertex -88 150 191
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -27 154 191
vertex -88 150 191
vertex -48 123 191
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -27 154 188
vertex -67 181 188
vertex -67 181 191
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -27 154 188
vertex -67 181 191
vertex -27 154 191
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -48 123 188
vertex -48 123 191
vertex -88 150 191
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -48 123 188
vertex -88 150 191
vertex -88 150 188
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -27 154 188
vertex -27 154 191
vertex -48 123 191
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -27 154 188
vertex -48 123 191
vertex -48 123 188
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -67 181 188
vertex -88 150 188
vertex -88 150 191
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -67 181 188
vertex -88 150 191
vertex -67 181 191
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -327 44 185
vertex -236 179 185
vertex -234 178 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -327 44 185
vertex -234 178 185
vertex -325 43 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -327 44 195
vertex -325 43 195
vertex -234 178 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -327 44 195
vertex -234 178 195
vertex -236 179 195
endloop
endfacet
facet normal -0.45 -0.89 0
outer loop
vertex -327 44 185
vertex -325 43 185
vertex -325 43 195
endloop
endfacet
facet normal -0.45 -0.89 0
outer loop
vertex -327 44 185
vertex -325 43 195
vertex -327 44 195
endloop
endfacet
facet normal 0.45 0.89 0
outer loop
vertex -236 179 185
vertex -236 179 195
vertex -234 178 195
endloop
endfacet
facet normal 0.45 0.89 0
outer loop
vertex -236 179 185
vertex -234 178 195
vertex -234 178 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -327 44 185
vertex -327 44 195
vertex -236 179 195
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -327 44 185
vertex -236 179 195
vertex -236 179 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -325 43 185
vertex -234 178 185
vertex -234 178 195
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -325 43 185
vertex -234 178 195
vertex -325 43 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -264 2 185
vertex -173 137 185
vertex -171 135 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -264 2 185
vertex -171 135 185
vertex -262 0 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -264 2 195
vertex -262 0 195
vertex -171 135 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -264 2 195
vertex -171 135 195
vertex -173 137 195
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -264 2 185
vertex -262 0 185
vertex -262 0 195
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -264 2 185
vertex -262 0 195
vertex -264 2 195
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -173 137 185
vertex -173 137 195
vertex -171 135 195
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -173 137 185
vertex -171 135 195
vertex -171 135 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -264 2 185
vertex -264 2 195
vertex -173 137 195
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -264 2 185
vertex -173 137 195
vertex -173 137 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -262 0 185
vertex -171 135 185
vertex -171 135 195
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -262 0 185
vertex -171 135 195
vertex -262 0 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -201 -41 185
vertex -110 94 185
vertex -108 93 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -201 -41 185
vertex -108 93 185
vertex -199 -42 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -201 -41 195
vertex -199 -42 195
vertex -108 93 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -201 -41 195
vertex -108 93 195
vertex -110 94 195
endloop
endfacet
facet normal -0.45 -0.89 0
outer loop
vertex -201 -41 185
vertex -199 -42 185
vertex -199 -42 195
endloop
endfacet
facet normal -0.45 -0.89 0
outer loop
vertex -201 -41 185
vertex -199 -42 195
vertex -201 -41 195
endloop
endfacet
facet normal 0.45 0.89 0
outer loop
vertex -110 94 185
vertex -110 94 195
vertex -108 93 195
endloop
endfacet
facet normal 0.45 0.89 0
outer loop
vertex -110 94 185
vertex -108 93 195
vertex -108 93 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -201 -41 185
vertex -201 -41 195
vertex -110 94 195
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -201 -41 185
vertex -110 94 195
vertex -110 94 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -199 -42 185
vertex -108 93 185
vertex -108 93 195
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -199 -42 185
vertex -108 93 195
vertex -199 -42 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -147 -77 185
vertex -56 58 185
vertex -54 56 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -147 -77 185
vertex -54 56 185
vertex -145 -79 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -147 -77 195
vertex -145 -79 195
vertex -54 56 195
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -147 -77 195
vertex -54 56 195
vertex -56 58 195
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -147 -77 185
vertex -145 -79 185
vertex -145 -79 195
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -147 -77 185
vertex -145 -79 195
vertex -147 -77 195
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -56 58 185
vertex -56 58 195
vertex -54 56 195
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -56 58 185
vertex -54 56 195
vertex -54 56 185
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -147 -77 185
vertex -147 -77 195
vertex -56 58 195
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -147 -77 185
vertex -56 58 195
vertex -56 58 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -145 -79 185
vertex -54 56 185
vertex -54 56 195
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -145 -79 185
vertex -54 56 195
vertex -145 -79 195
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -43 -110 186
vertex -15 -68 186
vertex 16 -89 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -43 -110 186
vertex 16 -89 186
vertex -12 -131 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -43 -110 188
vertex -12 -131 188
vertex 16 -89 188
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -43 -110 188
vertex 16 -89 188
vertex -15 -68 188
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -43 -110 186
vertex -12 -131 186
vertex -12 -131 188
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -43 -110 186
vertex -12 -131 188
vertex -43 -110 188
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -15 -68 186
vertex -15 -68 188
vertex 16 -89 188
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -15 -68 186
vertex 16 -89 188
vertex 16 -89 186
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -43 -110 186
vertex -43 -110 188
vertex -15 -68 188
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -43 -110 186
vertex -15 -68 188
vertex -15 -68 186
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -12 -131 186
vertex 16 -89 186
vertex 16 -89 188
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -12 -131 186
vertex 16 -89 188
vertex -12 -131 188
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 137 11 186
vertex 156 39 186
vertex 171 29 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 137 11 186
vertex 171 29 186
vertex 152 1 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 137 11 211
vertex 152 1 211
vertex 171 29 211
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 137 11 211
vertex 171 29 211
vertex 156 39 211
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 137 11 186
vertex 152 1 186
vertex 152 1 211
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 137 11 186
vertex 152 1 211
vertex 137 11 211
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 156 39 186
vertex 156 39 211
vertex 171 29 211
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 156 39 186
vertex 171 29 211
vertex 171 29 186
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 137 11 186
vertex 137 11 211
vertex 156 39 211
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 137 11 186
vertex 156 39 211
vertex 156 39 186
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 152 1 186
vertex 171 29 186
vertex 171 29 211
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 152 1 186
vertex 171 29 211
vertex 152 1 211
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 120 -3 138
vertex 162 59 138
vertex 181 46 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 120 -3 138
vertex 181 46 138
vertex 139 -16 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 120 -3 139
vertex 139 -16 139
vertex 181 46 139
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 120 -3 139
vertex 181 46 139
vertex 162 59 139
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 120 -3 138
vertex 139 -16 138
vertex 139 -16 139
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 120 -3 138
vertex 139 -16 139
vertex 120 -3 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 162 59 138
vertex 162 59 139
vertex 181 46 139
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 162 59 138
vertex 181 46 139
vertex 181 46 138
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 120 -3 138
vertex 120 -3 139
vertex 162 59 139
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 120 -3 138
vertex 162 59 139
vertex 162 59 138
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 139 -16 138
vertex 181 46 138
vertex 181 46 139
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 139 -16 138
vertex 181 46 139
vertex 139 -16 139
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 148 -276 89
vertex 194 -208 89
vertex 210 -219 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 148 -276 89
vertex 210 -219 89
vertex 164 -287 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 148 -276 92
vertex 164 -287 92
vertex 210 -219 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 148 -276 92
vertex 210 -219 92
vertex 194 -208 92
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 148 -276 89
vertex 164 -287 89
vertex 164 -287 92
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 148 -276 89
vertex 164 -287 92
vertex 148 -276 92
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 194 -208 89
vertex 194 -208 92
vertex 210 -219 92
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 194 -208 89
vertex 210 -219 92
vertex 210 -219 89
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 148 -276 89
vertex 148 -276 92
vertex 194 -208 92
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 148 -276 89
vertex 194 -208 92
vertex 194 -208 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 164 -287 89
vertex 210 -219 89
vertex 210 -219 92
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 164 -287 89
vertex 210 -219 92
vertex 164 -287 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 265 -102 89
vertex 312 -34 89
vertex 328 -45 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 265 -102 89
vertex 328 -45 89
vertex 282 -113 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 265 -102 92
vertex 282 -113 92
vertex 328 -45 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 265 -102 92
vertex 328 -45 92
vertex 312 -34 92
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 265 -102 89
vertex 282 -113 89
vertex 282 -113 92
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 265 -102 89
vertex 282 -113 92
vertex 265 -102 92
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 312 -34 89
vertex 312 -34 92
vertex 328 -45 92
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 312 -34 89
vertex 328 -45 92
vertex 328 -45 89
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 265 -102 89
vertex 265 -102 92
vertex 312 -34 92
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 265 -102 89
vertex 312 -34 92
vertex 312 -34 89
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 282 -113 89
vertex 328 -45 89
vertex 328 -45 92
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 282 -113 89
vertex 328 -45 92
vertex 282 -113 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 148 -276 136
vertex 194 -208 136
vertex 210 -219 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 148 -276 136
vertex 210 -219 136
vertex 164 -287 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 148 -276 138
vertex 164 -287 138
vertex 210 -219 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 148 -276 138
vertex 210 -219 138
vertex 194 -208 138
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 148 -276 136
vertex 164 -287 136
vertex 164 -287 138
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex 148 -276 136
vertex 164 -287 138
vertex 148 -276 138
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 194 -208 136
vertex 194 -208 138
vertex 210 -219 138
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 194 -208 136
vertex 210 -219 138
vertex 210 -219 136
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 148 -276 136
vertex 148 -276 138
vertex 194 -208 138
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 148 -276 136
vertex 194 -208 138
vertex 194 -208 136
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 164 -287 136
vertex 210 -219 136
vertex 210 -219 138
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 164 -287 136
vertex 210 -219 138
vertex 164 -287 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 265 -102 136
vertex 312 -34 136
vertex 328 -45 136
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 265 -102 136
vertex 328 -45 136
vertex 282 -113 136
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 265 -102 138
vertex 282 -113 138
vertex 328 -45 138
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 265 -102 138
vertex 328 -45 138
vertex 312 -34 138
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 265 -102 136
vertex 282 -113 136
vertex 282 -113 138
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 265 -102 136
vertex 282 -113 138
vertex 265 -102 138
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 312 -34 136
vertex 312 -34 138
vertex 328 -45 138
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 312 -34 136
vertex 328 -45 138
vertex 328 -45 136
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 265 -102 136
vertex 265 -102 138
vertex 312 -34 138
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 265 -102 136
vertex 312 -34 138
vertex 312 -34 136
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 282 -113 136
vertex 328 -45 136
vertex 328 -45 138
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 282 -113 136
vertex 328 -45 138
vertex 282 -113 138
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 265 -102 183
vertex 312 -34 183
vertex 328 -45 183
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 265 -102 183
vertex 328 -45 183
vertex 282 -113 183
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 265 -102 185
vertex 282 -113 185
vertex 328 -45 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 265 -102 185
vertex 328 -45 185
vertex 312 -34 185
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 265 -102 183
vertex 282 -113 183
vertex 282 -113 185
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 265 -102 183
vertex 282 -113 185
vertex 265 -102 185
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 312 -34 183
vertex 312 -34 185
vertex 328 -45 185
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 312 -34 183
vertex 328 -45 185
vertex 328 -45 183
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 265 -102 183
vertex 265 -102 185
vertex 312 -34 185
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 265 -102 183
vertex 312 -34 185
vertex 312 -34 183
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 282 -113 183
vertex 328 -45 183
vertex 328 -45 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 282 -113 183
vertex 328 -45 185
vertex 282 -113 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 265 -102 230
vertex 312 -34 230
vertex 328 -45 230
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 265 -102 230
vertex 328 -45 230
vertex 282 -113 230
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 265 -102 232
vertex 282 -113 232
vertex 328 -45 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 265 -102 232
vertex 328 -45 232
vertex 312 -34 232
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 265 -102 230
vertex 282 -113 230
vertex 282 -113 232
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 265 -102 230
vertex 282 -113 232
vertex 265 -102 232
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 312 -34 230
vertex 312 -34 232
vertex 328 -45 232
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 312 -34 230
vertex 328 -45 232
vertex 328 -45 230
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 265 -102 230
vertex 265 -102 232
vertex 312 -34 232
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 265 -102 230
vertex 312 -34 232
vertex 312 -34 230
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 282 -113 230
vertex 328 -45 230
vertex 328 -45 232
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 282 -113 230
vertex 328 -45 232
vertex 282 -113 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 88 18 232
vertex 120 66 232
vertex 145 49 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 88 18 232
vertex 145 49 232
vertex 113 1 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 88 18 233
vertex 113 1 233
vertex 145 49 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 88 18 233
vertex 145 49 233
vertex 120 66 233
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 88 18 232
vertex 113 1 232
vertex 113 1 233
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 88 18 232
vertex 113 1 233
vertex 88 18 233
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 120 66 232
vertex 120 66 233
vertex 145 49 233
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 120 66 232
vertex 145 49 233
vertex 145 49 232
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 88 18 232
vertex 88 18 233
vertex 120 66 233
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 88 18 232
vertex 120 66 233
vertex 120 66 232
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 113 1 232
vertex 145 49 232
vertex 145 49 233
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 113 1 232
vertex 145 49 233
vertex 113 1 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 113 1 232
vertex 151 57 232
vertex 172 43 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 113 1 232
vertex 172 43 232
vertex 134 -13 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 113 1 233
vertex 134 -13 233
vertex 172 43 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 113 1 233
vertex 172 43 233
vertex 151 57 233
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 113 1 232
vertex 134 -13 232
vertex 134 -13 233
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 113 1 232
vertex 134 -13 233
vertex 113 1 233
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 151 57 232
vertex 151 57 233
vertex 172 43 233
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 151 57 232
vertex 172 43 233
vertex 172 43 232
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 113 1 232
vertex 113 1 233
vertex 151 57 233
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 113 1 232
vertex 151 57 233
vertex 151 57 232
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 134 -13 232
vertex 172 43 232
vertex 172 43 233
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 134 -13 232
vertex 172 43 233
vertex 134 -13 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -290 50 143
vertex -260 95 143
vertex -233 77 143
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -290 50 143
vertex -233 77 143
vertex -264 32 143
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -290 50 144
vertex -264 32 144
vertex -233 77 144
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -290 50 144
vertex -233 77 144
vertex -260 95 144
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -290 50 143
vertex -264 32 143
vertex -264 32 144
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -290 50 143
vertex -264 32 144
vertex -290 50 144
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -260 95 143
vertex -260 95 144
vertex -233 77 144
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -260 95 143
vertex -233 77 144
vertex -233 77 143
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -290 50 143
vertex -290 50 144
vertex -260 95 144
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -290 50 143
vertex -260 95 144
vertex -260 95 143
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -264 32 143
vertex -233 77 143
vertex -233 77 144
endloop
endfacet
facet normal 0.82 -0.57 0
outer loop
vertex -264 32 143
vertex -233 77 144
vertex -264 32 144
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -329 41 0
vertex -327 44 0
vertex -325 42 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -329 41 0
vertex -325 42 0
vertex -326 40 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -329 41 276
vertex -326 40 276
vertex -325 42 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -329 41 276
vertex -325 42 276
vertex -327 44 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -329 41 0
vertex -326 40 0
vertex -326 40 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -329 41 0
vertex -326 40 276
vertex -329 41 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -327 44 0
vertex -327 44 276
vertex -325 42 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -327 44 0
vertex -325 42 276
vertex -325 42 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -329 41 0
vertex -329 41 276
vertex -327 44 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -329 41 0
vertex -327 44 276
vertex -327 44 0
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -326 40 0
vertex -325 42 0
vertex -325 42 276
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -326 40 0
vertex -325 42 276
vertex -326 40 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -266 -1 0
vertex -264 2 0
vertex -262 0 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -266 -1 0
vertex -262 0 0
vertex -263 -3 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -266 -1 276
vertex -263 -3 276
vertex -262 0 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -266 -1 276
vertex -262 0 276
vertex -264 2 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -266 -1 0
vertex -263 -3 0
vertex -263 -3 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -266 -1 0
vertex -263 -3 276
vertex -266 -1 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -264 2 0
vertex -264 2 276
vertex -262 0 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -264 2 0
vertex -262 0 276
vertex -262 0 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -266 -1 0
vertex -266 -1 276
vertex -264 2 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -266 -1 0
vertex -264 2 276
vertex -264 2 0
endloop
endfacet
facet normal 0.95 -0.32 0
outer loop
vertex -263 -3 0
vertex -262 0 0
vertex -262 0 276
endloop
endfacet
facet normal 0.95 -0.32 0
outer loop
vertex -263 -3 0
vertex -262 0 276
vertex -263 -3 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -203 -44 0
vertex -201 -41 0
vertex -199 -43 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -203 -44 0
vertex -199 -43 0
vertex -200 -45 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -203 -44 276
vertex -200 -45 276
vertex -199 -43 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -203 -44 276
vertex -199 -43 276
vertex -201 -41 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -203 -44 0
vertex -200 -45 0
vertex -200 -45 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -203 -44 0
vertex -200 -45 276
vertex -203 -44 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -201 -41 0
vertex -201 -41 276
vertex -199 -43 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -201 -41 0
vertex -199 -43 276
vertex -199 -43 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -203 -44 0
vertex -203 -44 276
vertex -201 -41 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -203 -44 0
vertex -201 -41 276
vertex -201 -41 0
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -200 -45 0
vertex -199 -43 0
vertex -199 -43 276
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -200 -45 0
vertex -199 -43 276
vertex -200 -45 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -149 -80 0
vertex -147 -77 0
vertex -145 -79 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -149 -80 0
vertex -145 -79 0
vertex -146 -82 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -149 -80 276
vertex -146 -82 276
vertex -145 -79 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -149 -80 276
vertex -145 -79 276
vertex -147 -77 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -149 -80 0
vertex -146 -82 0
vertex -146 -82 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -149 -80 0
vertex -146 -82 276
vertex -149 -80 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -147 -77 0
vertex -147 -77 276
vertex -145 -79 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -147 -77 0
vertex -145 -79 276
vertex -145 -79 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -149 -80 0
vertex -149 -80 276
vertex -147 -77 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -149 -80 0
vertex -147 -77 276
vertex -147 -77 0
endloop
endfacet
facet normal 0.95 -0.32 0
outer loop
vertex -146 -82 0
vertex -145 -79 0
vertex -145 -79 276
endloop
endfacet
facet normal 0.95 -0.32 0
outer loop
vertex -146 -82 0
vertex -145 -79 276
vertex -146 -82 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -42 -152 0
vertex -40 -149 0
vertex -38 -151 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -42 -152 0
vertex -38 -151 0
vertex -40 -154 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -42 -152 276
vertex -40 -154 276
vertex -38 -151 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -42 -152 276
vertex -38 -151 276
vertex -40 -149 276
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -42 -152 0
vertex -40 -154 0
vertex -40 -154 276
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -42 -152 0
vertex -40 -154 276
vertex -42 -152 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -40 -149 0
vertex -40 -149 276
vertex -38 -151 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -40 -149 0
vertex -38 -151 276
vertex -38 -151 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -42 -152 0
vertex -42 -152 276
vertex -40 -149 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -42 -152 0
vertex -40 -149 276
vertex -40 -149 0
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -40 -154 0
vertex -38 -151 0
vertex -38 -151 276
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -40 -154 0
vertex -38 -151 276
vertex -40 -154 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 22 -195 0
vertex 23 -192 0
vertex 26 -194 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 22 -195 0
vertex 26 -194 0
vertex 24 -197 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 22 -195 276
vertex 24 -197 276
vertex 26 -194 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 22 -195 276
vertex 26 -194 276
vertex 23 -192 276
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex 22 -195 0
vertex 24 -197 0
vertex 24 -197 276
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex 22 -195 0
vertex 24 -197 276
vertex 22 -195 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 23 -192 0
vertex 23 -192 276
vertex 26 -194 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 23 -192 0
vertex 26 -194 276
vertex 26 -194 0
endloop
endfacet
facet normal -0.95 0.32 0
outer loop
vertex 22 -195 0
vertex 22 -195 276
vertex 23 -192 276
endloop
endfacet
facet normal -0.95 0.32 0
outer loop
vertex 22 -195 0
vertex 23 -192 276
vertex 23 -192 0
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 24 -197 0
vertex 26 -194 0
vertex 26 -194 276
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 24 -197 0
vertex 26 -194 276
vertex 24 -197 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 57 -219 0
vertex 59 -216 0
vertex 62 -218 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 57 -219 0
vertex 62 -218 0
vertex 60 -221 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 57 -219 276
vertex 60 -221 276
vertex 62 -218 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 57 -219 276
vertex 62 -218 276
vertex 59 -216 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 57 -219 0
vertex 60 -221 0
vertex 60 -221 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 57 -219 0
vertex 60 -221 276
vertex 57 -219 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 59 -216 0
vertex 59 -216 276
vertex 62 -218 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 59 -216 0
vertex 62 -218 276
vertex 62 -218 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 57 -219 0
vertex 57 -219 276
vertex 59 -216 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 57 -219 0
vertex 59 -216 276
vertex 59 -216 0
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 60 -221 0
vertex 62 -218 0
vertex 62 -218 276
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 60 -221 0
vertex 62 -218 276
vertex 60 -221 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 108 -254 0
vertex 110 -251 0
vertex 113 -253 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 108 -254 0
vertex 113 -253 0
vertex 111 -255 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 108 -254 276
vertex 111 -255 276
vertex 113 -253 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 108 -254 276
vertex 113 -253 276
vertex 110 -251 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex 108 -254 0
vertex 111 -255 0
vertex 111 -255 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex 108 -254 0
vertex 111 -255 276
vertex 108 -254 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 110 -251 0
vertex 110 -251 276
vertex 113 -253 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 110 -251 0
vertex 113 -253 276
vertex 113 -253 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 108 -254 0
vertex 108 -254 276
vertex 110 -251 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 108 -254 0
vertex 110 -251 276
vertex 110 -251 0
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 111 -255 0
vertex 113 -253 0
vertex 113 -253 276
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 111 -255 0
vertex 113 -253 276
vertex 111 -255 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 160 -288 0
vertex 162 -286 0
vertex 165 -288 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 160 -288 0
vertex 165 -288 0
vertex 163 -290 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 160 -288 276
vertex 163 -290 276
vertex 165 -288 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 160 -288 276
vertex 165 -288 276
vertex 162 -286 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 160 -288 0
vertex 163 -290 0
vertex 163 -290 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 160 -288 0
vertex 163 -290 276
vertex 160 -288 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 162 -286 0
vertex 162 -286 276
vertex 165 -288 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 162 -286 0
vertex 165 -288 276
vertex 165 -288 0
endloop
endfacet
facet normal -0.71 0.71 0
outer loop
vertex 160 -288 0
vertex 160 -288 276
vertex 162 -286 276
endloop
endfacet
facet normal -0.71 0.71 0
outer loop
vertex 160 -288 0
vertex 162 -286 276
vertex 162 -286 0
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 163 -290 0
vertex 165 -288 0
vertex 165 -288 276
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 163 -290 0
vertex 165 -288 276
vertex 163 -290 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -164 287 0
vertex -162 290 0
vertex -159 288 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -164 287 0
vertex -159 288 0
vertex -161 285 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -164 287 276
vertex -161 285 276
vertex -159 288 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -164 287 276
vertex -159 288 276
vertex -162 290 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -164 287 0
vertex -161 285 0
vertex -161 285 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -164 287 0
vertex -161 285 276
vertex -164 287 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -162 290 0
vertex -162 290 276
vertex -159 288 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -162 290 0
vertex -159 288 276
vertex -159 288 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -164 287 0
vertex -164 287 276
vertex -162 290 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -164 287 0
vertex -162 290 276
vertex -162 290 0
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -161 285 0
vertex -159 288 0
vertex -159 288 276
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -161 285 0
vertex -159 288 276
vertex -161 285 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 244 0
vertex -99 247 0
vertex -96 245 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -101 244 0
vertex -96 245 0
vertex -98 243 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 244 276
vertex -98 243 276
vertex -96 245 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -101 244 276
vertex -96 245 276
vertex -99 247 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -101 244 0
vertex -98 243 0
vertex -98 243 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex -101 244 0
vertex -98 243 276
vertex -101 244 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -99 247 0
vertex -99 247 276
vertex -96 245 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -99 247 0
vertex -96 245 276
vertex -96 245 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -101 244 0
vertex -101 244 276
vertex -99 247 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -101 244 0
vertex -99 247 276
vertex -99 247 0
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex -98 243 0
vertex -96 245 0
vertex -96 245 276
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex -98 243 0
vertex -96 245 276
vertex -98 243 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -38 202 0
vertex -36 205 0
vertex -33 203 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -38 202 0
vertex -33 203 0
vertex -35 200 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -38 202 276
vertex -35 200 276
vertex -33 203 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -38 202 276
vertex -33 203 276
vertex -36 205 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -38 202 0
vertex -35 200 0
vertex -35 200 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -38 202 0
vertex -35 200 276
vertex -38 202 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -36 205 0
vertex -36 205 276
vertex -33 203 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex -36 205 0
vertex -33 203 276
vertex -33 203 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -38 202 0
vertex -38 202 276
vertex -36 205 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -38 202 0
vertex -36 205 276
vertex -36 205 0
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -35 200 0
vertex -33 203 0
vertex -33 203 276
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -35 200 0
vertex -33 203 276
vertex -35 200 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 16 166 0
vertex 18 168 0
vertex 21 166 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 16 166 0
vertex 21 166 0
vertex 19 164 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 16 166 276
vertex 19 164 276
vertex 21 166 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 16 166 276
vertex 21 166 276
vertex 18 168 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 16 166 0
vertex 19 164 0
vertex 19 164 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 16 166 0
vertex 19 164 276
vertex 16 166 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 18 168 0
vertex 18 168 276
vertex 21 166 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 18 168 0
vertex 21 166 276
vertex 21 166 0
endloop
endfacet
facet normal -0.71 0.71 0
outer loop
vertex 16 166 0
vertex 16 166 276
vertex 18 168 276
endloop
endfacet
facet normal -0.71 0.71 0
outer loop
vertex 16 166 0
vertex 18 168 276
vertex 18 168 0
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 19 164 0
vertex 21 166 0
vertex 21 166 276
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 19 164 0
vertex 21 166 276
vertex 19 164 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 123 93 0
vertex 125 96 0
vertex 128 94 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 123 93 0
vertex 128 94 0
vertex 126 92 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 123 93 276
vertex 126 92 276
vertex 128 94 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 123 93 276
vertex 128 94 276
vertex 125 96 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex 123 93 0
vertex 126 92 0
vertex 126 92 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex 123 93 0
vertex 126 92 276
vertex 123 93 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 125 96 0
vertex 125 96 276
vertex 128 94 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 125 96 0
vertex 128 94 276
vertex 128 94 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 123 93 0
vertex 123 93 276
vertex 125 96 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 123 93 0
vertex 125 96 276
vertex 125 96 0
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 126 92 0
vertex 128 94 0
vertex 128 94 276
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 126 92 0
vertex 128 94 276
vertex 126 92 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 187 50 0
vertex 189 53 0
vertex 192 51 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 187 50 0
vertex 192 51 0
vertex 190 49 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 187 50 276
vertex 190 49 276
vertex 192 51 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 187 50 276
vertex 192 51 276
vertex 189 53 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex 187 50 0
vertex 190 49 0
vertex 190 49 276
endloop
endfacet
facet normal -0.32 -0.95 0
outer loop
vertex 187 50 0
vertex 190 49 276
vertex 187 50 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 189 53 0
vertex 189 53 276
vertex 192 51 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 189 53 0
vertex 192 51 276
vertex 192 51 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 187 50 0
vertex 187 50 276
vertex 189 53 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 187 50 0
vertex 189 53 276
vertex 189 53 0
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 190 49 0
vertex 192 51 0
vertex 192 51 276
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 190 49 0
vertex 192 51 276
vertex 190 49 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 223 26 0
vertex 225 29 0
vertex 227 27 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 223 26 0
vertex 227 27 0
vertex 225 25 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 223 26 276
vertex 225 25 276
vertex 227 27 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 223 26 276
vertex 227 27 276
vertex 225 29 276
endloop
endfacet
facet normal -0.45 -0.89 0
outer loop
vertex 223 26 0
vertex 225 25 0
vertex 225 25 276
endloop
endfacet
facet normal -0.45 -0.89 0
outer loop
vertex 223 26 0
vertex 225 25 276
vertex 223 26 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex 225 29 0
vertex 225 29 276
vertex 227 27 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex 225 29 0
vertex 227 27 276
vertex 227 27 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 223 26 0
vertex 223 26 276
vertex 225 29 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 223 26 0
vertex 225 29 276
vertex 225 29 0
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 225 25 0
vertex 227 27 0
vertex 227 27 276
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex 225 25 0
vertex 227 27 276
vertex 225 25 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 274 -8 0
vertex 276 -5 0
vertex 278 -7 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 274 -8 0
vertex 278 -7 0
vertex 277 -10 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 274 -8 276
vertex 277 -10 276
vertex 278 -7 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 274 -8 276
vertex 278 -7 276
vertex 276 -5 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 274 -8 0
vertex 277 -10 0
vertex 277 -10 276
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 274 -8 0
vertex 277 -10 276
vertex 274 -8 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex 276 -5 0
vertex 276 -5 276
vertex 278 -7 276
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex 276 -5 0
vertex 278 -7 276
vertex 278 -7 0
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 274 -8 0
vertex 274 -8 276
vertex 276 -5 276
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 274 -8 0
vertex 276 -5 276
vertex 276 -5 0
endloop
endfacet
facet normal 0.95 -0.32 0
outer loop
vertex 277 -10 0
vertex 278 -7 0
vertex 278 -7 276
endloop
endfacet
facet normal 0.95 -0.32 0
outer loop
vertex 277 -10 0
vertex 278 -7 276
vertex 277 -10 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 326 -43 0
vertex 327 -40 0
vertex 330 -42 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 326 -43 0
vertex 330 -42 0
vertex 328 -45 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 326 -43 276
vertex 328 -45 276
vertex 330 -42 276
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 326 -43 276
vertex 330 -42 276
vertex 327 -40 276
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex 326 -43 0
vertex 328 -45 0
vertex 328 -45 276
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex 326 -43 0
vertex 328 -45 276
vertex 326 -43 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 327 -40 0
vertex 327 -40 276
vertex 330 -42 276
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 327 -40 0
vertex 330 -42 276
vertex 330 -42 0
endloop
endfacet
facet normal -0.95 0.32 0
outer loop
vertex 326 -43 0
vertex 326 -43 276
vertex 327 -40 276
endloop
endfacet
facet normal -0.95 0.32 0
outer loop
vertex 326 -43 0
vertex 327 -40 276
vertex 327 -40 0
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 328 -45 0
vertex 330 -42 0
vertex 330 -42 276
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 328 -45 0
vertex 330 -42 276
vertex 328 -45 276
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -5 -151 92
vertex 30 -98 92
vertex 52 -112 92
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -5 -151 92
vertex 52 -112 92
vertex 16 -165 92
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -5 -151 93
vertex 16 -165 93
vertex 52 -112 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -5 -151 93
vertex 52 -112 93
vertex 30 -98 93
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -5 -151 92
vertex 16 -165 92
vertex 16 -165 93
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -5 -151 92
vertex 16 -165 93
vertex -5 -151 93
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex 30 -98 92
vertex 30 -98 93
vertex 52 -112 93
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex 30 -98 92
vertex 52 -112 93
vertex 52 -112 92
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -5 -151 92
vertex -5 -151 93
vertex 30 -98 93
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -5 -151 92
vertex 30 -98 93
vertex 30 -98 92
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 16 -165 92
vertex 52 -112 92
vertex 52 -112 93
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 16 -165 92
vertex 52 -112 93
vertex 16 -165 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 57 39 232
vertex 82 76 232
vertex 112 56 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 57 39 232
vertex 112 56 232
vertex 87 19 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 57 39 233
vertex 87 19 233
vertex 112 56 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 57 39 233
vertex 112 56 233
vertex 82 76 233
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 57 39 232
vertex 87 19 232
vertex 87 19 233
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 57 39 232
vertex 87 19 233
vertex 57 39 233
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 82 76 232
vertex 82 76 233
vertex 112 56 233
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 82 76 232
vertex 112 56 233
vertex 112 56 232
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 57 39 232
vertex 57 39 233
vertex 82 76 233
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 57 39 232
vertex 82 76 233
vertex 82 76 232
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 87 19 232
vertex 112 56 232
vertex 112 56 233
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 87 19 232
vertex 112 56 233
vertex 87 19 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -25 125 93
vertex -5 155 93
vertex 33 130 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -25 125 93
vertex 33 130 93
vertex 13 100 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -25 125 93
vertex 13 100 93
vertex 33 130 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -25 125 93
vertex 33 130 93
vertex -5 155 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 12 -86 232
vertex 44 -107 232
vertex 19 -142 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 12 -86 232
vertex 19 -142 232
vertex -12 -121 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 12 -86 233
vertex -12 -121 233
vertex 19 -142 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 12 -86 233
vertex 19 -142 233
vertex 44 -107 233
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 12 -86 232
vertex -12 -121 232
vertex -12 -121 233
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex 12 -86 232
vertex -12 -121 233
vertex 12 -86 233
endloop
endfacet
facet normal 0.81 -0.58 0
outer loop
vertex 44 -107 232
vertex 44 -107 233
vertex 19 -142 233
endloop
endfacet
facet normal 0.81 -0.58 0
outer loop
vertex 44 -107 232
vertex 19 -142 233
vertex 19 -142 232
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex 12 -86 232
vertex 12 -86 233
vertex 44 -107 233
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex 12 -86 232
vertex 44 -107 233
vertex 44 -107 232
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -12 -121 232
vertex 19 -142 232
vertex 19 -142 233
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -12 -121 232
vertex 19 -142 233
vertex -12 -121 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -139 -83 80
vertex -137 -79 80
vertex -38 -146 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -139 -83 80
vertex -38 -146 80
vertex -40 -149 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -139 -83 89
vertex -40 -149 89
vertex -38 -146 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -139 -83 89
vertex -38 -146 89
vertex -137 -79 89
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -139 -83 80
vertex -40 -149 80
vertex -40 -149 89
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -139 -83 80
vertex -40 -149 89
vertex -139 -83 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -137 -79 80
vertex -137 -79 89
vertex -38 -146 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -137 -79 80
vertex -38 -146 89
vertex -38 -146 80
endloop
endfacet
facet normal -0.89 0.45 0
outer loop
vertex -139 -83 80
vertex -139 -83 89
vertex -137 -79 89
endloop
endfacet
facet normal -0.89 0.45 0
outer loop
vertex -139 -83 80
vertex -137 -79 89
vertex -137 -79 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -40 -149 80
vertex -38 -146 80
vertex -38 -146 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -40 -149 80
vertex -38 -146 89
vertex -40 -149 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -95 -17 80
vertex -93 -14 80
vertex 6 -81 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -95 -17 80
vertex 6 -81 80
vertex 4 -84 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -95 -17 89
vertex 4 -84 89
vertex 6 -81 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -95 -17 89
vertex 6 -81 89
vertex -93 -14 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -95 -17 80
vertex 4 -84 80
vertex 4 -84 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -95 -17 80
vertex 4 -84 89
vertex -95 -17 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -93 -14 80
vertex -93 -14 89
vertex 6 -81 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -93 -14 80
vertex 6 -81 89
vertex 6 -81 80
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -95 -17 80
vertex -95 -17 89
vertex -93 -14 89
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -95 -17 80
vertex -93 -14 89
vertex -93 -14 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 4 -84 80
vertex 6 -81 80
vertex 6 -81 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 4 -84 80
vertex 6 -81 89
vertex 4 -84 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -22 92 80
vertex -20 95 80
vertex 79 28 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -22 92 80
vertex 79 28 80
vertex 77 25 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -22 92 89
vertex 77 25 89
vertex 79 28 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -22 92 89
vertex 79 28 89
vertex -20 95 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -22 92 80
vertex 77 25 80
vertex 77 25 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -22 92 80
vertex 77 25 89
vertex -22 92 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -20 95 80
vertex -20 95 89
vertex 79 28 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -20 95 80
vertex 79 28 89
vertex 79 28 80
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -22 92 80
vertex -22 92 89
vertex -20 95 89
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -22 92 80
vertex -20 95 89
vertex -20 95 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 77 25 80
vertex 79 28 80
vertex 79 28 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 77 25 80
vertex 79 28 89
vertex 77 25 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 22 157 80
vertex 24 160 80
vertex 123 93 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 22 157 80
vertex 123 93 80
vertex 121 90 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 22 157 89
vertex 121 90 89
vertex 123 93 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 22 157 89
vertex 123 93 89
vertex 24 160 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 22 157 80
vertex 121 90 80
vertex 121 90 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 22 157 80
vertex 121 90 89
vertex 22 157 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 24 160 80
vertex 24 160 89
vertex 123 93 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 24 160 80
vertex 123 93 89
vertex 123 93 80
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 22 157 80
vertex 22 157 89
vertex 24 160 89
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 22 157 80
vertex 24 160 89
vertex 24 160 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 121 90 80
vertex 123 93 80
vertex 123 93 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 121 90 80
vertex 123 93 89
vertex 121 90 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -217 -18 132
vertex -234 -6 132
vertex -194 53 132
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -217 -18 132
vertex -194 53 132
vertex -177 41 132
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -217 -18 133
vertex -177 41 133
vertex -194 53 133
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -217 -18 133
vertex -194 53 133
vertex -234 -6 133
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -217 -18 132
vertex -177 41 132
vertex -177 41 133
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -217 -18 132
vertex -177 41 133
vertex -217 -18 133
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -234 -6 132
vertex -234 -6 133
vertex -194 53 133
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -234 -6 132
vertex -194 53 133
vertex -194 53 132
endloop
endfacet
facet normal -0.58 -0.82 0
outer loop
vertex -217 -18 132
vertex -217 -18 133
vertex -234 -6 133
endloop
endfacet
facet normal -0.58 -0.82 0
outer loop
vertex -217 -18 132
vertex -234 -6 133
vertex -234 -6 132
endloop
endfacet
facet normal 0.58 0.82 0
outer loop
vertex -177 41 132
vertex -194 53 132
vertex -194 53 133
endloop
endfacet
facet normal 0.58 0.82 0
outer loop
vertex -177 41 132
vertex -194 53 133
vertex -177 41 133
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -231 96 231
vertex -252 109 231
vertex -217 161 231
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -231 96 231
vertex -217 161 231
vertex -197 147 231
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -231 96 232
vertex -197 147 232
vertex -217 161 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -231 96 232
vertex -217 161 232
vertex -252 109 232
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -231 96 231
vertex -197 147 231
vertex -197 147 232
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -231 96 231
vertex -197 147 232
vertex -231 96 232
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -252 109 231
vertex -252 109 232
vertex -217 161 232
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -252 109 231
vertex -217 161 232
vertex -217 161 231
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -231 96 231
vertex -231 96 232
vertex -252 109 232
endloop
endfacet
facet normal -0.53 -0.85 0
outer loop
vertex -231 96 231
vertex -252 109 232
vertex -252 109 231
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -197 147 231
vertex -217 161 231
vertex -217 161 232
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -197 147 231
vertex -217 161 232
vertex -197 147 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 9 -159 232
vertex 44 -107 232
vertex 64 -120 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 9 -159 232
vertex 64 -120 232
vertex 28 -173 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 9 -159 233
vertex 28 -173 233
vertex 64 -120 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 9 -159 233
vertex 64 -120 233
vertex 44 -107 233
endloop
endfacet
facet normal -0.59 -0.81 0
outer loop
vertex 9 -159 232
vertex 28 -173 232
vertex 28 -173 233
endloop
endfacet
facet normal -0.59 -0.81 0
outer loop
vertex 9 -159 232
vertex 28 -173 233
vertex 9 -159 233
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex 44 -107 232
vertex 44 -107 233
vertex 64 -120 233
endloop
endfacet
facet normal 0.54 0.84 0
outer loop
vertex 44 -107 232
vertex 64 -120 233
vertex 64 -120 232
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 9 -159 232
vertex 9 -159 233
vertex 44 -107 233
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 9 -159 232
vertex 44 -107 233
vertex 44 -107 232
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 28 -173 232
vertex 64 -120 232
vertex 64 -120 233
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 28 -173 232
vertex 64 -120 233
vertex 28 -173 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -90 -58 93
vertex -71 -30 93
vertex -35 -55 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -90 -58 93
vertex -35 -55 93
vertex -54 -83 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -90 -58 94
vertex -54 -83 94
vertex -35 -55 94
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -90 -58 94
vertex -35 -55 94
vertex -71 -30 94
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -90 -58 93
vertex -54 -83 93
vertex -54 -83 94
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -90 -58 93
vertex -54 -83 94
vertex -90 -58 94
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -71 -30 93
vertex -71 -30 94
vertex -35 -55 94
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -71 -30 93
vertex -35 -55 94
vertex -35 -55 93
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -90 -58 93
vertex -90 -58 94
vertex -71 -30 94
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex -90 -58 93
vertex -71 -30 94
vertex -71 -30 93
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -54 -83 93
vertex -35 -55 93
vertex -35 -55 94
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -54 -83 93
vertex -35 -55 94
vertex -54 -83 94
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 48 185
vertex 100 10 185
vertex 74 27 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 126 48 185
vertex 74 27 185
vertex 100 66 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 48 186
vertex 100 66 186
vertex 74 27 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 126 48 186
vertex 74 27 186
vertex 100 10 186
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 126 48 185
vertex 100 66 185
vertex 100 66 186
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex 126 48 185
vertex 100 66 186
vertex 126 48 186
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 100 10 185
vertex 100 10 186
vertex 74 27 186
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 100 10 185
vertex 74 27 186
vertex 74 27 185
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 126 48 185
vertex 126 48 186
vertex 100 10 186
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 126 48 185
vertex 100 10 186
vertex 100 10 185
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 100 66 185
vertex 74 27 185
vertex 74 27 186
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 100 66 185
vertex 74 27 186
vertex 100 66 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 67 -222 80
vertex 69 -218 80
vertex 161 -280 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 67 -222 80
vertex 161 -280 80
vertex 159 -284 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 67 -222 89
vertex 159 -284 89
vertex 161 -280 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 67 -222 89
vertex 161 -280 89
vertex 69 -218 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 67 -222 80
vertex 159 -284 80
vertex 159 -284 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 67 -222 80
vertex 159 -284 89
vertex 67 -222 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 69 -218 80
vertex 69 -218 89
vertex 161 -280 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 69 -218 80
vertex 161 -280 89
vertex 161 -280 80
endloop
endfacet
facet normal -0.89 0.45 0
outer loop
vertex 67 -222 80
vertex 67 -222 89
vertex 69 -218 89
endloop
endfacet
facet normal -0.89 0.45 0
outer loop
vertex 67 -222 80
vertex 69 -218 89
vertex 69 -218 80
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex 159 -284 80
vertex 161 -280 80
vertex 161 -280 89
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex 159 -284 80
vertex 161 -280 89
vertex 159 -284 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 111 -156 80
vertex 113 -153 80
vertex 205 -215 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 111 -156 80
vertex 205 -215 80
vertex 203 -218 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 111 -156 89
vertex 203 -218 89
vertex 205 -215 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 111 -156 89
vertex 205 -215 89
vertex 113 -153 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 111 -156 80
vertex 203 -218 80
vertex 203 -218 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 111 -156 80
vertex 203 -218 89
vertex 111 -156 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 113 -153 80
vertex 113 -153 89
vertex 205 -215 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 113 -153 80
vertex 205 -215 89
vertex 205 -215 80
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 111 -156 80
vertex 111 -156 89
vertex 113 -153 89
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 111 -156 80
vertex 113 -153 89
vertex 113 -153 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 203 -218 80
vertex 205 -215 80
vertex 205 -215 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 203 -218 80
vertex 205 -215 89
vertex 203 -218 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 184 -48 80
vertex 187 -44 80
vertex 278 -106 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 184 -48 80
vertex 278 -106 80
vertex 276 -109 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 184 -48 89
vertex 276 -109 89
vertex 278 -106 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 184 -48 89
vertex 278 -106 89
vertex 187 -44 89
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 184 -48 80
vertex 276 -109 80
vertex 276 -109 89
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex 184 -48 80
vertex 276 -109 89
vertex 184 -48 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 187 -44 80
vertex 187 -44 89
vertex 278 -106 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 187 -44 80
vertex 278 -106 89
vertex 278 -106 80
endloop
endfacet
facet normal -0.8 0.6 0
outer loop
vertex 184 -48 80
vertex 184 -48 89
vertex 187 -44 89
endloop
endfacet
facet normal -0.8 0.6 0
outer loop
vertex 184 -48 80
vertex 187 -44 89
vertex 187 -44 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 276 -109 80
vertex 278 -106 80
vertex 278 -106 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 276 -109 80
vertex 278 -106 89
vertex 276 -109 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 229 18 80
vertex 231 21 80
vertex 322 -41 80
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 229 18 80
vertex 322 -41 80
vertex 320 -44 80
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 229 18 89
vertex 320 -44 89
vertex 322 -41 89
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 229 18 89
vertex 322 -41 89
vertex 231 21 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 229 18 80
vertex 320 -44 80
vertex 320 -44 89
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex 229 18 80
vertex 320 -44 89
vertex 229 18 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 231 21 80
vertex 231 21 89
vertex 322 -41 89
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex 231 21 80
vertex 322 -41 89
vertex 322 -41 80
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 229 18 80
vertex 229 18 89
vertex 231 21 89
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 229 18 80
vertex 231 21 89
vertex 231 21 80
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 320 -44 80
vertex 322 -41 80
vertex 322 -41 89
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex 320 -44 80
vertex 322 -41 89
vertex 320 -44 89
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -229 96 206
vertex -230 97 206
vertex -198 145 206
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -229 96 206
vertex -198 145 206
vertex -197 145 206
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -229 96 231
vertex -197 145 231
vertex -198 145 231
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -229 96 231
vertex -198 145 231
vertex -230 97 231
endloop
endfacet
facet normal 0.84 -0.55 0
outer loop
vertex -229 96 206
vertex -197 145 206
vertex -197 145 231
endloop
endfacet
facet normal 0.84 -0.55 0
outer loop
vertex -229 96 206
vertex -197 145 231
vertex -229 96 231
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -230 97 206
vertex -230 97 231
vertex -198 145 231
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -230 97 206
vertex -198 145 231
vertex -198 145 206
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -229 96 206
vertex -229 96 231
vertex -230 97 231
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -229 96 206
vertex -230 97 231
vertex -230 97 206
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -197 145 206
vertex -198 145 206
vertex -198 145 231
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -197 145 206
vertex -198 145 231
vertex -197 145 231
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -179 63 206
vertex -180 64 206
vertex -148 112 206
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -179 63 206
vertex -148 112 206
vertex -147 111 206
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -179 63 231
vertex -147 111 231
vertex -148 112 231
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -179 63 231
vertex -148 112 231
vertex -180 64 231
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -179 63 206
vertex -147 111 206
vertex -147 111 231
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -179 63 206
vertex -147 111 231
vertex -179 63 231
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -180 64 206
vertex -180 64 231
vertex -148 112 231
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -180 64 206
vertex -148 112 231
vertex -148 112 206
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -179 63 206
vertex -179 63 231
vertex -180 64 231
endloop
endfacet
facet normal -0.71 -0.71 0
outer loop
vertex -179 63 206
vertex -180 64 231
vertex -180 64 206
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -147 111 206
vertex -148 112 206
vertex -148 112 231
endloop
endfacet
facet normal 0.71 0.71 0
outer loop
vertex -147 111 206
vertex -148 112 231
vertex -147 111 231
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 33 82 233
vertex 52 110 233
vertex 87 87 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 33 82 233
vertex 87 87 233
vertex 68 59 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 33 82 234
vertex 68 59 234
vertex 87 87 234
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 33 82 234
vertex 87 87 234
vertex 52 110 234
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 33 82 233
vertex 68 59 233
vertex 68 59 234
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 33 82 233
vertex 68 59 234
vertex 33 82 234
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex 52 110 233
vertex 52 110 234
vertex 87 87 234
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex 52 110 233
vertex 87 87 234
vertex 87 87 233
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 33 82 233
vertex 33 82 234
vertex 52 110 234
endloop
endfacet
facet normal -0.83 0.56 0
outer loop
vertex 33 82 233
vertex 52 110 234
vertex 52 110 233
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 68 59 233
vertex 87 87 233
vertex 87 87 234
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 68 59 233
vertex 87 87 234
vertex 68 59 234
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -3 -103 160
vertex 5 -91 160
vertex 55 -124 160
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -3 -103 160
vertex 55 -124 160
vertex 47 -137 160
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -3 -103 168
vertex 47 -137 168
vertex 55 -124 168
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -3 -103 168
vertex 55 -124 168
vertex 5 -91 168
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -3 -103 160
vertex 47 -137 160
vertex 47 -137 168
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -3 -103 160
vertex 47 -137 168
vertex -3 -103 168
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 5 -91 160
vertex 5 -91 168
vertex 55 -124 168
endloop
endfacet
facet normal 0.55 0.83 0
outer loop
vertex 5 -91 160
vertex 55 -124 168
vertex 55 -124 160
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -3 -103 160
vertex -3 -103 168
vertex 5 -91 168
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -3 -103 160
vertex 5 -91 168
vertex 5 -91 160
endloop
endfacet
facet normal 0.85 -0.52 0
outer loop
vertex 47 -137 160
vertex 55 -124 160
vertex 55 -124 168
endloop
endfacet
facet normal 0.85 -0.52 0
outer loop
vertex 47 -137 160
vertex 55 -124 168
vertex 47 -137 168
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -216 -18 93
vertex -245 2 93
vertex -243 5 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -216 -18 93
vertex -243 5 93
vertex -214 -14 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -216 -18 127
vertex -214 -14 127
vertex -243 5 127
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -216 -18 127
vertex -243 5 127
vertex -245 2 127
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -216 -18 93
vertex -214 -14 93
vertex -214 -14 127
endloop
endfacet
facet normal 0.89 -0.45 0
outer loop
vertex -216 -18 93
vertex -214 -14 127
vertex -216 -18 127
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -245 2 93
vertex -245 2 127
vertex -243 5 127
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -245 2 93
vertex -243 5 127
vertex -243 5 93
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -216 -18 93
vertex -216 -18 127
vertex -245 2 127
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -216 -18 93
vertex -245 2 127
vertex -245 2 93
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex -214 -14 93
vertex -243 5 93
vertex -243 5 127
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex -214 -14 93
vertex -243 5 127
vertex -214 -14 127
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -179 38 93
vertex -208 57 93
vertex -205 61 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -179 38 93
vertex -205 61 93
vertex -176 41 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -179 38 127
vertex -176 41 127
vertex -205 61 127
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -179 38 127
vertex -205 61 127
vertex -208 57 127
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex -179 38 93
vertex -176 41 93
vertex -176 41 127
endloop
endfacet
facet normal 0.71 -0.71 0
outer loop
vertex -179 38 93
vertex -176 41 127
vertex -179 38 127
endloop
endfacet
facet normal -0.8 0.6 0
outer loop
vertex -208 57 93
vertex -208 57 127
vertex -205 61 127
endloop
endfacet
facet normal -0.8 0.6 0
outer loop
vertex -208 57 93
vertex -205 61 127
vertex -205 61 93
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex -179 38 93
vertex -179 38 127
vertex -208 57 127
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex -179 38 93
vertex -208 57 127
vertex -208 57 93
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -176 41 93
vertex -205 61 93
vertex -205 61 127
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -176 41 93
vertex -205 61 127
vertex -176 41 127
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -137 199 190
vertex -106 244 190
vertex -86 230 190
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -137 199 190
vertex -86 230 190
vertex -116 185 190
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -137 199 191
vertex -116 185 191
vertex -86 230 191
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -137 199 191
vertex -86 230 191
vertex -106 244 191
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -137 199 190
vertex -116 185 190
vertex -116 185 191
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -137 199 190
vertex -116 185 191
vertex -137 199 191
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -106 244 190
vertex -106 244 191
vertex -86 230 191
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -106 244 190
vertex -86 230 191
vertex -86 230 190
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -137 199 190
vertex -137 199 191
vertex -106 244 191
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -137 199 190
vertex -106 244 191
vertex -106 244 190
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -116 185 190
vertex -86 230 190
vertex -86 230 191
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -116 185 190
vertex -86 230 191
vertex -116 185 191
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 -158 260
vertex 153 -149 260
vertex 195 -86 260
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 167 -158 260
vertex 195 -86 260
vertex 209 -96 260
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 -158 261
vertex 209 -96 261
vertex 195 -86 261
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 167 -158 261
vertex 195 -86 261
vertex 153 -149 261
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 167 -158 260
vertex 209 -96 260
vertex 209 -96 261
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex 167 -158 260
vertex 209 -96 261
vertex 167 -158 261
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 153 -149 260
vertex 153 -149 261
vertex 195 -86 261
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex 153 -149 260
vertex 195 -86 261
vertex 195 -86 260
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 167 -158 260
vertex 167 -158 261
vertex 153 -149 261
endloop
endfacet
facet normal -0.54 -0.84 0
outer loop
vertex 167 -158 260
vertex 153 -149 261
vertex 153 -149 260
endloop
endfacet
facet normal 0.58 0.81 0
outer loop
vertex 209 -96 260
vertex 195 -86 260
vertex 195 -86 261
endloop
endfacet
facet normal 0.58 0.81 0
outer loop
vertex 209 -96 260
vertex 195 -86 261
vertex 209 -96 261
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -125 177 93
vertex -125 178 93
vertex -105 207 93
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -125 177 132
vertex -105 207 132
vertex -125 178 132
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -125 177 93
vertex -105 207 93
vertex -105 207 132
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -125 177 93
vertex -105 207 132
vertex -125 177 132
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -125 178 93
vertex -125 178 132
vertex -105 207 132
endloop
endfacet
facet normal -0.82 0.57 0
outer loop
vertex -125 178 93
vertex -105 207 132
vertex -105 207 93
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -125 177 93
vertex -125 177 132
vertex -125 178 132
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -125 177 93
vertex -125 178 132
vertex -125 178 93
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 124 -6 185
vertex 101 9 185
vertex 128 50 185
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 124 -6 185
vertex 128 50 185
vertex 151 35 185
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 124 -6 186
vertex 151 35 186
vertex 128 50 186
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 124 -6 186
vertex 128 50 186
vertex 101 9 186
endloop
endfacet
facet normal 0.84 -0.55 0
outer loop
vertex 124 -6 185
vertex 151 35 185
vertex 151 35 186
endloop
endfacet
facet normal 0.84 -0.55 0
outer loop
vertex 124 -6 185
vertex 151 35 186
vertex 124 -6 186
endloop
endfacet
facet normal -0.84 0.55 0
outer loop
vertex 101 9 185
vertex 101 9 186
vertex 128 50 186
endloop
endfacet
facet normal -0.84 0.55 0
outer loop
vertex 101 9 185
vertex 128 50 186
vertex 128 50 185
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 124 -6 185
vertex 124 -6 186
vertex 101 9 186
endloop
endfacet
facet normal -0.55 -0.84 0
outer loop
vertex 124 -6 185
vertex 101 9 186
vertex 101 9 185
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex 151 35 185
vertex 128 50 185
vertex 128 50 186
endloop
endfacet
facet normal 0.55 0.84 0
outer loop
vertex 151 35 185
vertex 128 50 186
vertex 151 35 186
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -286 47 145
vertex -256 92 145
vertex -237 79 145
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -286 47 145
vertex -237 79 145
vertex -267 34 145
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -286 47 146
vertex -267 34 146
vertex -237 79 146
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -286 47 146
vertex -237 79 146
vertex -256 92 146
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -286 47 145
vertex -267 34 145
vertex -267 34 146
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -286 47 145
vertex -267 34 146
vertex -286 47 146
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -256 92 145
vertex -256 92 146
vertex -237 79 146
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -256 92 145
vertex -237 79 146
vertex -237 79 145
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -286 47 145
vertex -286 47 146
vertex -256 92 146
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -286 47 145
vertex -256 92 146
vertex -256 92 145
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -267 34 145
vertex -237 79 145
vertex -237 79 146
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -267 34 145
vertex -237 79 146
vertex -267 34 146
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -286 47 142
vertex -256 92 142
vertex -237 79 142
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -286 47 142
vertex -237 79 142
vertex -267 34 142
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -286 47 143
vertex -267 34 143
vertex -237 79 143
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -286 47 143
vertex -237 79 143
vertex -256 92 143
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -286 47 142
vertex -267 34 142
vertex -267 34 143
endloop
endfacet
facet normal -0.56 -0.83 0
outer loop
vertex -286 47 142
vertex -267 34 143
vertex -286 47 143
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -256 92 142
vertex -256 92 143
vertex -237 79 143
endloop
endfacet
facet normal 0.56 0.83 0
outer loop
vertex -256 92 142
vertex -237 79 143
vertex -237 79 142
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -286 47 142
vertex -286 47 143
vertex -256 92 143
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -286 47 142
vertex -256 92 143
vertex -256 92 142
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -267 34 142
vertex -237 79 142
vertex -237 79 143
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -267 34 142
vertex -237 79 143
vertex -267 34 143
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -251 114 201
vertex -269 126 201
vertex -239 171 201
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -251 114 201
vertex -239 171 201
vertex -221 158 201
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -251 114 203
vertex -221 158 203
vertex -239 171 203
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -251 114 203
vertex -239 171 203
vertex -269 126 203
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -251 114 201
vertex -221 158 201
vertex -221 158 203
endloop
endfacet
facet normal 0.83 -0.56 0
outer loop
vertex -251 114 201
vertex -221 158 203
vertex -251 114 203
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -269 126 201
vertex -269 126 203
vertex -239 171 203
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -269 126 201
vertex -239 171 203
vertex -239 171 201
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -251 114 201
vertex -251 114 203
vertex -269 126 203
endloop
endfacet
facet normal -0.55 -0.83 0
outer loop
vertex -251 114 201
vertex -269 126 203
vertex -269 126 201
endloop
endfacet
facet normal 0.59 0.81 0
outer loop
vertex -221 158 201
vertex -239 171 201
vertex -239 171 203
endloop
endfacet
facet normal 0.59 0.81 0
outer loop
vertex -221 158 201
vertex -239 171 203
vertex -221 158 203
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 232
vertex -181 260 232
vertex -161 246 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 232
vertex -161 246 232
vertex -189 204 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 233
vertex -189 204 233
vertex -161 246 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 233
vertex -161 246 233
vertex -181 260 233
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 232
vertex -189 204 232
vertex -189 204 233
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 232
vertex -189 204 233
vertex -209 218 233
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 232
vertex -181 260 233
vertex -161 246 233
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 232
vertex -161 246 233
vertex -161 246 232
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 232
vertex -209 218 233
vertex -181 260 233
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 232
vertex -181 260 233
vertex -181 260 232
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 232
vertex -161 246 232
vertex -161 246 233
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 232
vertex -161 246 233
vertex -189 204 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 243
vertex -181 260 243
vertex -161 246 243
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 243
vertex -161 246 243
vertex -189 204 243
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 244
vertex -189 204 244
vertex -161 246 244
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 244
vertex -161 246 244
vertex -181 260 244
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 243
vertex -189 204 243
vertex -189 204 244
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 243
vertex -189 204 244
vertex -209 218 244
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 243
vertex -181 260 244
vertex -161 246 244
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 243
vertex -161 246 244
vertex -161 246 243
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 243
vertex -209 218 244
vertex -181 260 244
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 243
vertex -181 260 244
vertex -181 260 243
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 243
vertex -161 246 243
vertex -161 246 244
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 243
vertex -161 246 244
vertex -189 204 244
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 254
vertex -181 260 254
vertex -161 246 254
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -209 218 254
vertex -161 246 254
vertex -189 204 254
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 255
vertex -189 204 255
vertex -161 246 255
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -209 218 255
vertex -161 246 255
vertex -181 260 255
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 254
vertex -189 204 254
vertex -189 204 255
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -209 218 254
vertex -189 204 255
vertex -209 218 255
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 254
vertex -181 260 255
vertex -161 246 255
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -181 260 254
vertex -161 246 255
vertex -161 246 254
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 254
vertex -209 218 255
vertex -181 260 255
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -209 218 254
vertex -181 260 255
vertex -181 260 254
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 254
vertex -161 246 254
vertex -161 246 255
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -189 204 254
vertex -161 246 255
vertex -189 204 255
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 232
vertex -160 246 232
vertex -140 232 232
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 232
vertex -140 232 232
vertex -168 190 232
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 233
vertex -168 190 233
vertex -140 232 233
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 233
vertex -140 232 233
vertex -160 246 233
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 232
vertex -168 190 232
vertex -168 190 233
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 232
vertex -168 190 233
vertex -188 204 233
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 232
vertex -160 246 233
vertex -140 232 233
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 232
vertex -140 232 233
vertex -140 232 232
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 232
vertex -188 204 233
vertex -160 246 233
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 232
vertex -160 246 233
vertex -160 246 232
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 232
vertex -140 232 232
vertex -140 232 233
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 232
vertex -140 232 233
vertex -168 190 233
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 243
vertex -160 246 243
vertex -140 232 243
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 243
vertex -140 232 243
vertex -168 190 243
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 244
vertex -168 190 244
vertex -140 232 244
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 244
vertex -140 232 244
vertex -160 246 244
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 243
vertex -168 190 243
vertex -168 190 244
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 243
vertex -168 190 244
vertex -188 204 244
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 243
vertex -160 246 244
vertex -140 232 244
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 243
vertex -140 232 244
vertex -140 232 243
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 243
vertex -188 204 244
vertex -160 246 244
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 243
vertex -160 246 244
vertex -160 246 243
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 243
vertex -140 232 243
vertex -140 232 244
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 243
vertex -140 232 244
vertex -168 190 244
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 254
vertex -160 246 254
vertex -140 232 254
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -188 204 254
vertex -140 232 254
vertex -168 190 254
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 255
vertex -168 190 255
vertex -140 232 255
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -188 204 255
vertex -140 232 255
vertex -160 246 255
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 254
vertex -168 190 254
vertex -168 190 255
endloop
endfacet
facet normal -0.57 -0.82 0
outer loop
vertex -188 204 254
vertex -168 190 255
vertex -188 204 255
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 254
vertex -160 246 255
vertex -140 232 255
endloop
endfacet
facet normal 0.57 0.82 0
outer loop
vertex -160 246 254
vertex -140 232 255
vertex -140 232 254
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 254
vertex -188 204 255
vertex -160 246 255
endloop
endfacet
facet normal -0.83 0.55 0
outer loop
vertex -188 204 254
vertex -160 246 255
vertex -160 246 254
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 254
vertex -140 232 254
vertex -140 232 255
endloop
endfacet
facet normal 0.83 -0.55 0
outer loop
vertex -168 190 254
vertex -140 232 255
vertex -168 190 255
endloop
endfacet
endsolid assembler
```

<!-- /stl -->

</details>

## Step through the build

| Day 3 | Day 6 | Day 13 |
|---|---|---|
| <a href="https://rekursion-co.github.io/assembler/?day=2.6"><img src="docs/media/parts.jpg" alt="Machines of the workshop make parts, which land on the benches"></a> | <a href="https://rekursion-co.github.io/assembler/?day=6.4"><img src="docs/media/frame.jpg" alt="Two people put up the frame"></a> | <a href="https://rekursion-co.github.io/assembler/?day=13"><img src="docs/media/machines.jpg" alt="People assemble and test machines on benches"></a> |
| The workshop makes the parts | The frame goes up. [3D model](docs/media/frame.stl) | Machines are built and tested. [3D model](docs/media/machines.stl) |

| Day 18 | Day 22 | Any day |
|---|---|---|
| <a href="https://rekursion-co.github.io/assembler/?day=17.6"><img src="docs/media/line.jpg" alt="The benches are empty, nearly all machines stand in the line"></a> | <a href="https://rekursion-co.github.io/assembler/?day=21.8"><img src="docs/media/run.jpg" alt="The finished line runs"></a> | **[Open the live simulation](https://rekursion-co.github.io/assembler/)**<br><br>No installation. It also starts from your copy with a double click on `simulation/index.html` |
| They move into the line | All run together. [3D model](docs/media/finished.stl) | [What is real in it, and what is made up](simulation/README.md) |

## Where it stands

| | Today |
|---|---|
| Design | 56 types of machine on one shared line, drawn to the last screw. <!-- findings -->[354 findings](planning/findings.csv) from reviews: 58 open, 124 solved on paper and waiting for a test, 172 solved. 30 that are not solved could hurt somebody<!-- /findings --> |
| Evidence | Every machine is at level [E1, simulated](evals/README.md#evidence). No part of the line has been tested on a bench |
| Price of the parts | <!-- price -->About US$150,000 for the first line with the boards that our findings allow today, with freight and 20 % reserve. The limit is US$150,000. US$147,000 once our step drive may also move axes that can fall. [Every step](planning/price_plan.csv). With all machines and everything bought it would be US$162,918. Less than 1 % of the money for parts rests on guesses, the rest on prices from shops. Nobody has quoted<!-- /price --> |
| Our own electronics | <!-- boards -->With our own boards and sensors the parts of a line without our cells cost US$145,791, 10 % less. [How that is worked out](planning/price_with_boards.csv)<!-- /boards -->. Drawn and calculated, not built |
| Time to build one | <!-- days -->27.9 days in the middle and 29.8 in the worst of 200 calculated runs with breakdowns, scrap and repeated tests<!-- /days -->, once all parts are on the floor. Seven people, and a workshop that runs round the clock |
| Makes itself? | [Not yet](docs/self-build.md). By size alone, about <!-- fit -->97 %<!-- /fit --> of the made parts would fit into its own machines |

## It begins to make its own electronics and sensors

<img src="design/Modules/N21/module.png" alt="The module N21: a gantry with a nozzle and probes over a circuit board, six reels beside it" width="420" align="right">

The dearest things that we still buy are small boxes: motor drives, inputs and outputs, converters. Two circuit boards and one added machine are drawn to replace them.

- **[N21](design/Modules/N21/README.md)** places parts that are too big for the other machines, loads the program and tests the finished board under load.
- **[R1](electronics/R1/README.md)** takes the place of all small boxes on a machine rail.
- **[D4](electronics/D4/README.md)** drives four step motors and speaks the same language on the network as the drive that we buy.

With N21 the line can finish 15 of [22 useful kinds of boards](planning/projects.csv) alone, and not 3: from a soil sensor to a drive for a robot joint. A person still changes the reels and carries trays between most machines.

<br clear="right">

<img src="design/Modules/N22/module.png" alt="The module N22: a small press over a sled, with a nest for one sensor" width="300" align="right">

A line also buys 127 calibrated sensors. The electronics in them are cheap, the calibration is not. So the second added machine is one that calibrates.

- **[N22](design/Modules/N22/README.md)** moves a sensor in front of a target or presses on it, reads a reference at the same moment and writes the table into the sensor. Its parts cost US$649. It works alone on a bench, or inside N21.
- **[T1](electronics/T1/README.md)**, **[F1](electronics/F1/README.md)**, **[I1](electronics/I1/README.md)** and **[G1](electronics/G1/README.md)** measure distance and force, and see metal and light. They take the place of 115 of the 127.

In the simulation the real programs of the line, of the card and of the sensors calibrate every kind. New holders for our sensors [still have to be drawn](planning/findings.csv).

<br clear="right">

<img src="docs/media/long-mill.jpg" alt="The long mill: a bridge with a small milling head over a bed of 2.4 metres" width="300" align="right">

Most made parts begin at a mill. Today that means used mills of several tonnes from outside, and a machinist day and night. Two light mills of our own are drawn to take their place.

- The **[mill cell](design/Mill/README.md)** stands inside the line and mills parts up to 468 x 236 x 100 mm.
- The **[long mill](design/LongMill/README.md)** stands beside it. It has the same head on a bridge, for parts up to 2.4 m and bars up to 3 m.

In the simulation the two make 80 % of the milled and drilled pieces. The mill cell saves one of three used mills. The long mill does not pay for itself: the cheapest mixture is the mill cell with two used mills. Neither has been built. Nobody who may judge it has signed the [safety circuit](SECURITY.md) of the mill cell or of the long mill.

The first line does not need every machine. [17 of the 56 kinds wait](planning/first_line.csv) for the second line, because a cell or another machine does their job, or because nothing uses them yet. Six more are [options](docs/options.md): each does a job that only other products need, and you can add it to your line with one command.

[design/FirstLine](design/FirstLine/README.md) has every list for that first line: what to order and when, what to make, how to wire it, and the way from an empty hall to a running line, step by step. Four cells inside it make motors, milled parts, shafts and measurements. They have drawings, wiring and a safety circuit of their own. All of it is calculated, and people still have to test and sign it.

<br clear="right">

## Start here

| You are | First step | Time |
|---|---|---|
| Curious | Watch the [simulation](https://rekursion-co.github.io/assembler/), read the [vision](VISION.md) and the [guide to the 56 machines](docs/machines.md) | 15 min |
| New to the project | Do a [first task](docs/getting-started.md) that needs no equipment | 1 h |
| A build partner | Read [what v1 is, what may start when, and who closes each open concern](docs/build-partner.md), then the [lists of the first line](design/FirstLine/README.md) | 2 h |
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
| [electronics/](electronics/README.md) | Our own boards: circuits, files for the board maker, programs, prices |
| [verify/](verify/README.md) | The checks, in Rust: engineering models, planted faults and the program that runs everything |
| [physics/](physics/README.md) | The simulated factory. The real control program runs all machines against motors, supplies, heat and vacuum |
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
cargo run --release -- models   # engineering models, some seconds
cargo run --release -- scenes   # the control program runs the simulated factory, about a minute
python tools/preflight.py       # everything a push needs, about two minutes
```

You need [Rust](https://rustup.rs) and Python 3.10 or newer. FreeCAD is only needed to regenerate solids.

## Take part

Read [how to contribute](CONTRIBUTING.md), then choose from the [issues](https://github.com/rekursion-co/assembler/issues). Decisions are explained in [governance](GOVERNANCE.md). Report anything dangerous as described in [safety and security](SECURITY.md). Without a GitHub account, write to [contact@rekursion.co](mailto:contact@rekursion.co).

## Licence

Machines and drawings: [CERN-OHL-S-2.0](LICENSES/CERN-OHL-S-2.0.txt). Programs: [Apache-2.0](LICENSES/Apache-2.0.txt). Text, pictures and data: [CC BY 4.0](LICENSES/CC-BY-4.0.txt). [Which one applies where](LICENSING.md). The name and the logo of rekursion are not part of the licence.
