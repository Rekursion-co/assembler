// Writes numbers with which the tests of core/ find out whether the program for the chip does the same as program.mjs: node same.mjs settings.json same.txt
// The inputs are made up, with a shaft that turns, a rod, noise and faults, so that every state comes up. Two steps of fast() for each step of slow() are enough here.
import { readFileSync, writeFileSync } from 'node:fs';
import { Drive, SIN, angle, plain } from './program.mjs';

const sets = JSON.parse(readFileSync(process.argv[2], 'utf8')), out = [];
let seed = 1;
const rnd = (n) => { seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0; return Math.floor((seed / 2 ** 32) * n); };
const count = (v) => Math.min(4095, Math.max(0, Math.round(v)));
for (const [c, d] of [[4000, 0], [0, 4000], [-3999, 1], [-3000, -3000], [123, -4001], [4096, 4095]]) out.push(`a ${c} ${d} ${angle(c, d)}`);

export const KEYS = 'kind run_wire brake hold rods pp lead_um stroke_um near_um again_um speed ramp i_max_mA i_shut_mA i_in_mA v_min_mV kp_i ki_i kp_w ki_w stall_ms pause_ms i_learn_mA'.split(' ');
for (const name of ['a15', 'a15g', 'm20g', 'm36_water', 'm20f']) {
  const set = { ...sets[name], pause_ms: 20, stall_ms: 30 }; // short, so that much happens
  out.push(`n ${name} ${KEYS.map((k) => set[k]).join(' ')}`);
  const cal = plain();
  Object.assign(cal, { ha0: 2050, hb0: 2041, m: [8700, 20, -19, 8705], home: 749, label: set.kind === 3 ? 21000 : 0, turns: set.lead_um ? Math.floor(set.stroke_um / set.lead_um) + 1 : 0, swap: set.pp === 2 ? 1 : 0 });
  cal.tab = cal.tab.map((_, n) => [31, 23, 15, 7].map((x) => { const s = 34 - n / 2 - x; return Math.round(2048 + 9000 * s * Math.exp(-s * s / 12) / 6); }));
  out.push(`s ${[cal.ha0, cal.hb0, ...cal.m, cal.home, cal.turns, cal.swap, cal.label].join(' ')}`);
  cal.tab.forEach((t) => out.push(`t ${t.join(' ')}`));
  let q = new Drive(set, cal), at = 5.3, speed = 0, vm = set.v_min_mV + 3000;
  const halls = () => { const k = Math.floor((((at % 1) + 1) % 1) * 1024); return [count(2050 + (4096 * 1024 / 8700 / 16384) * SIN[(k + 256) & 1023] + rnd(5) - 2), count(2041 + (4096 * 1024 / 8700 / 16384) * SIN[k] + rnd(5) - 2)]; };
  const rods = () => { const n = Math.min(Math.max(Math.floor(at), 0), 70), f = at - n; return cal.tab[n].map((v, i) => count(v + (cal.tab[n + 1][i] - v) * f + rnd(7) - 3)); };
  for (const kept of [-1, Math.round(at * 65536)]) {
    const h = halls(), r = rods();
    q = new Drive(set, cal);
    q.wake(...h, r, kept);
    out.push(`w ${h.join(' ')} ${r.join(' ')} ${kept} ${q.turn} ${q.est} ${q.known ? 1 : 0} ${q.state} ${q.why} ${q.goal}`);
  }
  let ua = 0, flip = 0;
  for (let ms = 0; ms < 500; ms++) {
    if (ms % 50 === 0) { ua = set.kind === 0 ? [4000, 8000, 12000, 19000, 3500][rnd(5)] : [0, 2500, 24000, 24000][rnd(4)]; flip = rnd(2); }
    const cut = ms > 340 && ms < 348, warm = ms > 480 && ms < 486 ? 108 : 45, trip = ms === 300 ? 1 : 0, stuck = ms > 220 && ms < 290;
    // the shaft follows what the program wants, slowly
    speed += (stuck ? -speed : Math.sign(q.iqr) * 0.02 - speed * 0.01);
    const line = [];
    for (let k = 0; k < 2; k++) {
      at += speed / 64;
      if (set.lead_um && set.kind !== 3) at = Math.min(Math.max(at, 0.1), cal.turns);
      const [ha, hb] = ms > 390 && ms < 470 ? [0, 2041] : halls();
      const ca = count(1489 + q.iqr * 0.2 + rnd(9) - 4), cb = count(1489 - q.iqr * 0.1 + rnd(9) - 4), cv = count((cut ? 6000 : vm) / 16.919);
      q.fast(ca, cb, ha, hb, cv);
      line.push(ca, cb, ha, hb, cv);
    }
    const r = rods().map((x) => (ms > 140 && ms < 152 ? x >> 1 : x)), v = cut ? 6000 : vm + rnd(20);
    q.slow(v, ua, warm, trip, r, flip);
    line.push(v, ua, warm, trip, ...r, flip);
    out.push(`f ${line.join(' ')} ${[...q.duty, q.est, q.turn, q.w, q.state, q.why, q.out, q.iqr, q.saved, q.goal].join(' ')}`);
  }
}
writeFileSync(process.argv[3], out.join('\n') + '\n');
