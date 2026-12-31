// Lays the tracks of a board of four layers: node route.mjs board.json tracks.json [seconds] [ways.json] [tidy]
//
// Signals run on the top and the bottom, and thin ones also through the area of 3.3 V on the inner layer of the supplies, which carries little current.
// A pin on a plane gets a short track to a hole of its own.
// A search on a grid of 0.25 mm. What finds no way pushes others aside, and those look for a new way. Places that were fought over become dear.
// What it has found stays in ways.json. The next run starts from there and only lays again what no longer fits.
// This is JavaScript and not Python because the search is about fifty times quicker so: minutes instead of hours.
import { existsSync, readFileSync, writeFileSync } from 'node:fs';

const [, , inFile, outFile, seconds = '900', waysFile, tidy] = process.argv;
const B = JSON.parse(readFileSync(inFile, 'utf8'));
const { STEP, GAP, EDGE, VIA } = B;
const NX = Math.round(B.W / STEP) + 1, NY = Math.round(B.D / STEP) + 1, N = NX * NY;
const X = (i) => i * STEP - B.W / 2, Y = (j) => j * STEP - B.D / 2;
const ring = VIA / 2;

// shapes: r x y half-width half-height, or s x0 y0 x1 y1 radius
function each(shape, r, f) {
  let x0, y0, x1, y1;
  if (shape[0] === 'r') { const [, x, y, a, b] = shape; [x0, y0, x1, y1] = [x - a, y - b, x + a, y + b]; }
  else { r += shape[5]; x0 = Math.min(shape[1], shape[3]); x1 = Math.max(shape[1], shape[3]); y0 = Math.min(shape[2], shape[4]); y1 = Math.max(shape[2], shape[4]); }
  const i0 = Math.max(0, Math.floor((x0 - r + B.W / 2) / STEP)), i1 = Math.min(NX - 1, Math.ceil((x1 + r + B.W / 2) / STEP));
  const j0 = Math.max(0, Math.floor((y0 - r + B.D / 2) / STEP)), j1 = Math.min(NY - 1, Math.ceil((y1 + r + B.D / 2) / STEP));
  const lim = r - 1e-6;
  if (shape[0] === 'r') {
    for (let i = i0; i <= i1; i++) { const dx = Math.max(x0 - X(i), 0, X(i) - x1);
      for (let j = j0; j <= j1; j++) { const dy = Math.max(y0 - Y(j), 0, Y(j) - y1); if (dx * dx + dy * dy < lim * lim || (r <= 0 && dx === 0 && dy === 0)) f(i * NY + j); } }
  } else {
    const [, a, b, c, d] = shape, ux = c - a, uy = d - b, q = ux * ux + uy * uy;
    for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) {
      const px = X(i) - a, py = Y(j) - b, t = q ? Math.min(1, Math.max(0, (px * ux + py * uy) / q)) : 0;
      const ex = px - t * ux, ey = py - t * uy; if (ex * ex + ey * ey < lim * lim) f(i * NY + j); }
  }
}
function dist(a, b) { // between two strokes with round ends
  const d = (px, py, q) => { const vx = q[3] - q[1], vy = q[4] - q[2], m = vx * vx + vy * vy; const t = m ? Math.min(1, Math.max(0, ((px - q[1]) * vx + (py - q[2]) * vy) / m)) : 0; return Math.hypot(px - q[1] - t * vx, py - q[2] - t * vy); };
  const side = (ax, ay, bx, by, cx, cy) => (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
  if (side(a[1], a[2], a[3], a[4], b[1], b[2]) * side(a[1], a[2], a[3], a[4], b[3], b[4]) < 0 && side(b[1], b[2], b[3], b[4], a[1], a[2]) * side(b[1], b[2], b[3], b[4], a[3], a[4]) < 0) return -1;
  return Math.min(d(a[1], a[2], b), d(a[3], a[4], b), d(b[1], b[2], a), d(b[3], b[4], a)) - a[5] - b[5];
}

// layers here: 0 top, 1 bottom, 2 inside between the supplies
const pads = B.pads.map((p) => ({ ...p, layers: p.layers })); // {id, net, layers, shape, heavy}
const hardItems = [...pads.map((p) => [p.net, p.layers, p.shape]), ...B.fixed.map((f) => [f.net, f.layers, f.shape, f.lane])];
const inPad = new Uint8Array(N); // no hole in any pad: the solder would run away
for (const p of pads) if (p.layers.includes(0)) each(p.shape, ring + 0.05, (k) => { inPad[k] = 1; });
const rim = (h, a) => { const e = EDGE + h; for (let i = 0; i < NX; i++) for (let j = 0; j < NY; j++) if (Math.abs(X(i)) > B.W / 2 - e || Math.abs(Y(j)) > B.D / 2 - e) a[i * NY + j] = 1; };
const zones = {};
for (const [net, poly] of Object.entries(B.zones)) {
  const m = (zones[net] = new Uint8Array(N)), g = ring + 0.1;
  const inside = (x, y) => { let c = false; for (let a = 0, b = poly.length - 1; a < poly.length; b = a++) { const [xa, ya] = poly[a], [xb, yb] = poly[b]; if (ya > y !== yb > y && x < ((xb - xa) * (y - ya)) / (yb - ya) + xa) c = !c; } return c; };
  for (let i = 0; i < NX; i++) for (let j = 0; j < NY; j++) if ([[g, g], [-g, g], [g, -g], [-g, -g]].every(([u, v]) => inside(X(i) + u, Y(j) + v))) m[i * NY + j] = 1;
}

const tracks = new Map(); // item -> set of ways
const L = 3, ALL = [0, 1, 2], ints = () => ALL.map(() => new Int16Array(N)), bytes = () => ALL.map(() => new Uint8Array(N));
const old = ALL.map(() => new Float32Array(N));
const items = new Map();
for (const it of B.items) items.set(it.id, it);

// For every width of track: how many foreign shapes forbid a cell. Kept up to date when a track comes or goes.
const halves = [...new Set(B.items.flatMap((i) => [...i.widths, ...(i.thin ?? [])]).map((w) => w / 2))];
const mk = () => ({ no: new Map(halves.map((h) => [h, ints()])), hole: new Int16Array(N) });
const hard = mk(), loose = mk();
function count(into, layers, shape, by, room = GAP) {
  for (const h of halves) { const m = into.no.get(h); for (const q of layers) { const a = m[q]; each(shape, room + h, (k) => { a[k] += by; }); } }
  each(shape, room + ring, (k) => { into.hole[k] += by; });
}
for (const h of halves) for (const a of hard.no.get(h)) { const e = EDGE + h; for (let i = 0; i < NX; i++) for (let j = 0; j < NY; j++) if (Math.abs(X(i)) > B.W / 2 - e || Math.abs(Y(j)) > B.D / 2 - e) a[i * NY + j] = 999; }
for (let i = 0; i < NX; i++) for (let j = 0; j < NY; j++) { const e = EDGE + ring, k = i * NY + j; if (Math.abs(X(i)) > B.W / 2 - e || Math.abs(Y(j)) > B.D / 2 - e || inPad[k]) hard.hole[k] = 999; }
{ // inside only thin tracks, and only where the area for them is
  const poly = B.inner, inside = (x, y) => { let c = false; for (let a = 0, b = poly.length - 1; a < poly.length; b = a++) { const [xa, ya] = poly[a], [xb, yb] = poly[b]; if (ya > y !== yb > y && x < ((xb - xa) * (y - ya)) / (yb - ya) + xa) c = !c; } return c; };
  for (const h of halves) { const a = hard.no.get(h)[2], g = h + 0.3; for (let i = 0; i < NX; i++) for (let j = 0; j < NY; j++) if (h > 0.11 || ![[g, g], [-g, g], [g, -g], [-g, -g]].every(([u, v]) => inside(X(i) + u, Y(j) + v))) a[i * NY + j] = 999; }
}
const hardOf = new Map();
for (const [n, layers, shape, lane] of hardItems) { const room = n === '#' ? 0.25 : GAP; count(hard, layers, shape, 1, room); if (lane) each(shape, room + ring, (k) => { hard.hole[k]--; }); // a lane is closed for tracks and open for holes
  if (n && n !== '#') { if (!hardOf.has(n)) hardOf.set(n, []); hardOf.get(n).push([layers, shape]); } }
const no = bytes(), hole = new Uint8Array(N), sno = bytes(), shole = new Uint8Array(N);
// An item keeps its ways. A way is {cells, shapes}. Only the ways that are in the way of a new one are taken out, the rest of the net stays.
function drop(id, ways) { const t = tracks.get(id); for (const w of ways) { t.delete(w); for (const { layers, shape } of w.shapes) count(loose, layers, shape, -1); } }
function give(id, cells, shapes) { const w = { cells, shapes }; tracks.get(id).add(w); for (const x of shapes) count(loose, x.layers, x.shape, 1); return w; }

function walls(net, half, soft) {
  const h = hard.no.get(half), l = loose.no.get(half), mine = [];
  for (const [id, t] of tracks) if (items.get(id).net === net) for (const w of t) mine.push(...w.shapes);
  for (const [layers, shape] of hardOf.get(net) ?? []) { for (const q of layers) each(shape, GAP + half, (k) => { h[q][k]--; }); each(shape, GAP + ring, (k) => { hard.hole[k]--; }); }
  for (const { layers, shape } of mine) { for (const q of layers) each(shape, GAP + half, (k) => { l[q][k]--; }); each(shape, GAP + ring, (k) => { loose.hole[k]--; }); }
  for (let q = 0; q < L; q++) for (let k = 0; k < N; k++) { const a = h[q][k] > 0, b = l[q][k] > 0; no[q][k] = a || (!soft && b) ? 1 : 0; sno[q][k] = b ? 1 : 0; }
  for (let k = 0; k < N; k++) { const a = hard.hole[k] > 0, b = loose.hole[k] > 0; hole[k] = a || (!soft && b) ? 1 : 0; shole[k] = b ? 1 : 0; }
  for (const [layers, shape] of hardOf.get(net) ?? []) { for (const q of layers) each(shape, GAP + half, (k) => { h[q][k]++; }); each(shape, GAP + ring, (k) => { hard.hole[k]++; }); }
  for (const { layers, shape } of mine) { for (const q of layers) each(shape, GAP + half, (k) => { l[q][k]++; }); each(shape, GAP + ring, (k) => { loose.hole[k]++; }); if (layers.length > 1) each(shape, ring + 0.25, (k) => { hole[k] = 1; }); } // holes stay apart
  return { no, hole, soft: soft ? { no: sno, hole: shole } : null };
}

const G = new Float32Array(L * N), from = new Int32Array(L * N), seen = new Int32Array(L * N), done = new Int32Array(L * N);
let stamp = 0;
let hk = new Float64Array(1 << 20), hv = new Int32Array(1 << 20), hn = 0;
function push(k, v) { if (hn >= hk.length) { const a = new Float64Array(hk.length * 2); a.set(hk); hk = a; const b = new Int32Array(hv.length * 2); b.set(hv); hv = b; }
  let i = hn++; while (i) { const p = (i - 1) >> 1; if (hk[p] <= k) break; hk[i] = hk[p]; hv[i] = hv[p]; i = p; } hk[i] = k; hv[i] = v; }
function pop() { const v = hv[0]; const k = hk[--hn], w = hv[hn]; let i = 0; for (;;) { let c = 2 * i + 1; if (c >= hn) break; if (c + 1 < hn && hk[c + 1] < hk[c]) c++; if (hk[c] >= k) break; hk[i] = hk[c]; hv[i] = hv[c]; i = c; } hk[i] = k; hv[i] = w; return v; }

// goal: a mask of cells for both layers, or 'drop' with a mask of places for a hole
function way(starts, goal, box, w, drop, flat) {
  stamp++; hn = 0;
  const { no, hole, soft } = w;
  const guess = drop ? () => 0 : (i, j) => { const dx = Math.max(box[0] - i, 0, i - box[2]), dy = Math.max(box[1] - j, 0, j - box[3]); return 1.1 * (Math.max(dx, dy) + 0.41 * Math.min(dx, dy)); };
  for (const c of starts) { if (no[(c / N) | 0][c % N]) continue; G[c] = 0; seen[c] = stamp; from[c] = -1; const k = c % N; push(guess((k / NY) | 0, k % NY), c); }
  const D8 = [[1, 0, 1], [-1, 0, 1], [0, 1, 1], [0, -1, 1], [1, 1, 1.41], [1, -1, 1.41], [-1, 1, 1.41], [-1, -1, 1.41]];
  while (hn) {
    const c = pop(); if (done[c] === stamp) continue; done[c] = stamp;
    const q = (c / N) | 0, k = c - q * N, i = (k / NY) | 0, j = k % NY;
    const hit = drop ? (goal[k] && !hole[k] && (!soft || !soft.hole[k])) : goal[c];
    if (hit) { const p = []; for (let x = c; x !== -1; x = from[x]) p.push(x); return p.reverse(); }
    for (const [di, dj, m] of D8) {
      const a = i + di, b = j + dj; if (a < 0 || b < 0 || a >= NX || b >= NY) continue;
      const e = a * NY + b, n = q * N + e; if (done[n] === stamp) continue;
      if (no[q][e]) continue; // also at the end: a thick track may start and stop only where it has room
      const lean = q !== 1 ? (dj === 0 ? 1 : 1.12) : dj !== 0 && di === 0 ? 1 : 1.12; // the top and the inside like to run along the board, the bottom across
      const g = G[c] + m * lean + old[q][e] + (soft && soft.no[q][e] ? dear : 0);
      if (seen[n] !== stamp || g < G[n]) { G[n] = g; seen[n] = stamp; from[n] = c; push(g + guess(a, b), n); }
    }
    if (!drop && !flat && !hole[k]) for (const o of ALL) { const n = o * N + k; if (o !== q && done[n] !== stamp && !no[o][k]) { const g = G[c] + 8 + (soft && soft.hole[k] ? (B.fair ? 4 * dear : 25) : 0) + (B.fair ? old[o][k] : 0); if (seen[n] !== stamp || g < G[n]) { G[n] = g; seen[n] = stamp; from[n] = c; push(g + guess(i, j), n); } } }
  }
  return null;
}
function shapes(path, half) {
  const out = []; let k = 0; const at = (c) => { const e = c % N; return [round(X((e / NY) | 0)), round(Y(e % NY))]; };
  while (k < path.length - 1) {
    const a = path[k], b = path[k + 1], qa = (a / N) | 0, qb = (b / N) | 0;
    if (qa !== qb) { out.push({ layers: ALL, shape: ['s', ...at(a), ...at(a), ring] }); k++; continue; }
    let e = k + 1; const step = b - a; while (e + 1 < path.length && path[e + 1] - path[e] === step) e++;
    out.push({ layers: [qa], shape: ['s', ...at(a), ...at(path[e]), half] }); k = e;
  }
  return out;
}
const round = (v) => Math.round(v * 1000) / 1000;
function cells(layers, shape) { // grid points of a pad or a track
  const out = []; for (const q of layers) each(shape, shape[0] === 'r' ? -0.0 : 0, (k) => out.push(q * N + k));
  if (!out.length) { const i = Math.round((shape[1] + B.W / 2) / STEP), j = Math.round((shape[2] + B.D / 2) / STEP); for (const q of layers) out.push(q * N + i * NY + j); }
  return out;
}
const padOf = new Map(pads.map((p) => [p.id, p]));
const narrow = {};
let tiesLeft = 0, dear = 6;

// Takes out all ways of other nets that are too near to the new shapes. Says whom to call again.
function clear(net, fresh, away) {
  for (const [o, t] of tracks) {
    if (items.get(o).net === net) continue;
    const out = [...t].filter((w) => w.shapes.some((x) => fresh.some((y) => x.layers.some((l) => y.layers.includes(l)) && dist(x.shape, y.shape) < GAP - 1e-6)));
    if (!out.length) continue;
    const wide = Math.min(...items.get(o).widths) / 2 - 1e-6; // when a thick piece goes, the thin ones go too. Otherwise the current would stay on them
    if (items.get(o).kind === 'tree' && out.some((w) => thick(w) >= wide)) out.push(...[...t].filter((w) => !out.includes(w) && thick(w) < wide));
    drop(o, out); away.add(o);
  }
}
const thick = (w) => Math.max(0, ...w.shapes.filter((x) => x.layers.length === 1).map((x) => x.shape[5]));
const viaAt = (c) => { const e = c % N, x = round(X((e / NY) | 0)), y = round(Y(e % NY)); return { layers: ALL, shape: ['s', x, y, x, y, ring] }; };
const turns = new Map();
let calm = false; // true: only ways that push nobody aside
function lay(it) {
  const away = new Set(), turn = turns.get(it.id) ?? 0; turns.set(it.id, turn + 1);
  if (!tracks.has(it.id)) tracks.set(it.id, new Set());
  const find = (starts, goal, box, widths, drop) => {
    const flat = it.flat && widths === it.widths; // stays on its side: one hole carries too little
    if (turn < 2 || calm) for (const w of widths) { const p = way(starts, goal, box, walls(it.net, w / 2, false), drop, flat); if (p) return [p, w]; }
    if (!calm) for (let k = Math.min(widths.length - 1, Math.floor(turn / 3)); k < widths.length; k++) { const p = way(starts, goal, box, walls(it.net, widths[k] / 2, true), drop, flat); if (p) return [p, widths[k]]; }
    return null;
  };
  const accept = (p, w, want, more = []) => {
    const fresh = [...shapes(p, w / 2), ...more]; if (w < want) narrow[it.net] = Math.min(w, narrow[it.net] ?? 9);
    const before = away.size; clear(it.net, fresh, away);
    if (away.size > before) for (const c of p) if (!B.fair || sno[(c / N) | 0][c % N] || shole[c % N]) old[(c / N) | 0][c % N] += 1.0; // fair: only the cells that were fought over, for crowded boards
    give(it.id, p, fresh);
  };
  if (it.kind === 'drop') {
    drop(it.id, [...tracks.get(it.id)]);
    const p = padOf.get(it.pad), r = find(cells(p.layers, p.shape), zones[it.net], null, it.widths, true);
    if (!r) return null;
    accept(r[0], r[1], it.widths[0], [viaAt(r[0][r[0].length - 1])]);
    return away;
  }
  for (;;) {
    // which pads hang together already
    const group = [], own = new Map();
    const join = (cs, pad, w) => {
      const hit = new Set(); for (const c of cs) if (own.has(c)) { let g = own.get(c); while (g.to) g = g.to; hit.add(g); }
      const g = { cells: [...cs], pads: pad ? [pad] : [], ways: w ? [w] : [], to: null };
      for (const h of hit) { h.to = g; g.cells.push(...h.cells); g.pads.push(...h.pads); g.ways.push(...h.ways); }
      for (const c of cs) own.set(c, g); group.push(g);
    };
    for (const id of it.pads) { const p = padOf.get(id); join(cells(p.layers, p.shape), p, null); }
    for (const w of tracks.get(it.id)) join(w.cells, null, w);
    const live = group.filter((g) => !g.to);
    drop(it.id, live.filter((g) => !g.pads.length).flatMap((g) => g.ways)); // loose ends
    const part = live.filter((g) => g.pads.length); if (part.length === 1) break;
    const heavy = (g) => g.pads.some((p) => p.heavy);
    part.sort((a, b) => heavy(b) - heavy(a) || b.pads.length - a.pads.length);
    const root = part[0]; let best = null, far = Infinity;
    const spot = root.cells.filter((_, i) => i % 3 === 0 || root.cells.length < 60).map((c) => [((c % N) / NY) | 0, (c % N) % NY]);
    for (const g of part.slice(1)) {
      let m = Infinity; for (const c of g.cells.length > 40 ? g.cells.filter((_, i) => i % 7 === 0) : g.cells) { const i = ((c % N) / NY) | 0, j = (c % N) % NY; for (const [a, b] of spot) { const d = Math.abs(a - i) + Math.abs(b - j); if (d < m) m = d; } }
      if (!heavy(g)) m += 10000; if (m < far) { far = m; best = g; }
    }
    const goal = new Uint8Array(L * N), box = [1e9, 1e9, -1e9, -1e9];
    for (const c of best.cells) { goal[c] = 1; const e = c % N, i = (e / NY) | 0, j = e % NY; box[0] = Math.min(box[0], i); box[1] = Math.min(box[1], j); box[2] = Math.max(box[2], i); box[3] = Math.max(box[3], j); }
    const widths = heavy(best) && heavy(root) ? it.widths : it.thin, got = find(root.cells, goal, box, widths, false);
    if (!got) return null;
    accept(got[0], got[1], widths[0]);
  }
  return away;
}

const seenOld = ALL.map(() => new Float32Array(N));
function hot() { // where nets have pushed each other aside since the last time
  const c = [], S = 12;
  for (let i = 0; i < NX; i += S) for (let j = 0; j < NY; j += S) { let m = 0; for (let a = 0; a < S; a++) for (let b = 0; b < S; b++) { const k = Math.min(NX - 1, i + a) * NY + Math.min(NY - 1, j + b); for (const q of ALL) { m += old[q][k] - seenOld[q][k]; seenOld[q][k] = old[q][k]; } } c.push([Math.round(m), X(i + S / 2), Y(j + S / 2)]); }
  c.sort((p, q) => q[0] - p[0]); console.log('fought over:', c.slice(0, 14).map((p) => p.join(',')).join(' '));
}
const t0 = Date.now(); let todo = [...items.keys()], tries = 0;
if (waysFile && existsSync(waysFile)) {
  const kept = JSON.parse(readFileSync(waysFile, 'utf8')), fine = [];
  if (kept.grid === `${NX} ${NY} ${GAP}`) for (const [id, ways] of Object.entries(kept.ways)) {
    const it = items.get(id); if (!it) continue;
    for (const w of ways) { // still clear of all pads?
      const m = walls(it.net, thick(w) || 0.1, true), vias = w.shapes.filter((x) => x.layers.length > 1).map((x) => Math.round((x.shape[1] + B.W / 2) / STEP) * NY + Math.round((x.shape[2] + B.D / 2) / STEP));
      if (w.cells.every((c) => !m.no[(c / N) | 0][c % N]) && vias.every((k) => !m.hole[k])) fine.push([id, w]);
    }
  }
  for (const [id, w] of fine) { if (!tracks.has(id)) tracks.set(id, new Set()); give(id, w.cells, w.shapes); }
  todo = todo.filter((id) => items.get(id).kind === 'tree' || !tracks.get(id)?.size);
  console.log(fine.length, 'ways kept');
}
while (todo.length) {
  if (Date.now() - t0 > Number(seconds) * 1000) break;
  const id = todo.shift(); tries++;
  dear = 6 + tries / 100;
  const got = lay(items.get(id));
  if (got === null) { console.log('no way for', id); drop(id, [...tracks.get(id)]); process.exitCode = 1; tiesLeft++; continue; }
  for (const g of got) if (!todo.includes(g)) todo.push(g);
  if (tries % 500 === 0) hot();
  if (tries % 100 === 0) console.log(tries, 'tries,', todo.length, 'left,', Math.round((Date.now() - t0) / 1000), 's');
}
if (tidy && !todo.length) { // every net once more, alone on the finished board: shorter ways, fewer holes
  calm = true; for (const o of old) o.fill(0);
  const cost = (ways) => ways.reduce((a, w) => a + w.shapes.reduce((b, x) => b + (x.layers.length > 1 ? 8 * STEP : Math.hypot(x.shape[3] - x.shape[1], x.shape[4] - x.shape[2])), 0), 0);
  const thin = (ways) => Math.min(...ways.map((w) => thick(w) || 9));
  let before = 0, after = 0;
  for (const id of [...items.keys()].sort((a, b) => cost([...tracks.get(b)]) - cost([...tracks.get(a)]))) {
    const had = [...tracks.get(id)], c0 = cost(had); drop(id, had);
    const got = lay(items.get(id)), now = [...tracks.get(id)], c1 = cost(now);
    if (got === null || c1 > c0 - 1e-6 || thin(now) < thin(had) - 1e-6) { drop(id, now); for (const w of had) give(id, w.cells, w.shapes); after += c0; } else after += c1;
    before += c0;
  }
  console.log('tidied:', Math.round(before), 'mm of tracks and holes became', Math.round(after), 'mm,', Math.round((Date.now() - t0) / 1000), 's');
}
console.log(items.size, 'items,', tries, 'tries,', todo.length + tiesLeft, 'without a way', todo.slice(0, 20).join(' '), Math.round((Date.now() - t0) / 1000), 's');
hot();
console.log('narrower than asked:', JSON.stringify(narrow));
if (todo.length) process.exitCode = 1;
const out = {}; for (const [id, t] of tracks) (out[items.get(id).net] ??= []).push(...[...t].flatMap((w) => w.shapes).map((x) => [x.layers.length > 1 ? 'via' : ['top', 'bottom', 'supply'][x.layers[0]], ...x.shape.slice(1)]));
writeFileSync(outFile, JSON.stringify(out));
if (waysFile) writeFileSync(waysFile, JSON.stringify({ grid: `${NX} ${NY} ${GAP}`, ways: Object.fromEntries([...tracks].map(([id, t]) => [id, [...t]])) }));
