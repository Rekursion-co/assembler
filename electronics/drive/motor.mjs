// The machine around the program: motor, screw, load, magnets with their Hall sensors, supply and converter. One step is 1/16,000 s.
// node motor.mjs cases.json results.json. The cases come from sim.py.
import { readFileSync, writeFileSync } from 'node:fs';
import { Drive, GO, learn } from './program.mjs';

const DT = 1 / 16000, VOLT = 3.3 / 4096;
const AMP = 0.2 / VOLT; // counts for 1 A: 20 mOhm, ten times
const BRIDGE = 0.054; // Ohm: one transistor of a pair (16 and 38 mOhm, the mean, warm x 1.3) and the shunt on two of three
const DEADTIME = 0.3e-6 * 32000; // share of a period in which both transistors are off (EG3033: 300 ns)
const TAU = 2 * Math.PI;

class Plant {
  constructor(k, seed) {
    Object.assign(this, { cable: 0.5, store: 20e-6, diode: 0.4, fric: 0, push: 0, fan: 0, crank: 0, lead: 0, low: -1e9, high: 1e9, drift_a: 0, drift_b: 0, noise: 2, dead_a: 0, swap: 0, theta: 0, rod_gain: 1, rod_off: 0, rod_dead: 0, second: 0, rod0: 33.75, rods_: 15, rests: 0.03, touch: null, springy: 10 }, k);
    this.id = 0; this.iq = 0; this.om = 0; this.vm = Math.max(0, this.V - this.diode); this.heat = 0; this.supply = 0; this.supply_max = 0; this.over = 0; this.top = 0; this.seed = seed; this.moved = 0;
  }
  rnd() { this.seed = (Math.imul(this.seed, 1664525) + 1013904223) >>> 0; return this.seed / 2 ** 32; }
  n(k = 1) { return (this.rnd() + this.rnd() + this.rnd() + this.rnd() - 2) * 1.73 * this.noise * k; }
  place() { return (this.theta / TAU) * this.lead; }
  step(duty, on) {
    const el = this.pp * this.theta, C = Math.cos(el), S = Math.sin(el);
    const al = this.id * C - this.iq * S, be = this.id * S + this.iq * C;
    const i = [al, -al / 2 + be * 0.8660254, -al / 2 - be * 0.8660254];
    const d = this.swap ? [duty[0], duty[2], duty[1]] : duty;
    const v = d.map((q, k) => (q / 1000) * this.vm - Math.tanh(i[k] / 0.05) * DEADTIME * this.vm);
    const va = (2 * v[0] - v[1] - v[2]) / 3, vb = (v[1] - v[2]) * 0.57735, om = this.pp * this.om;
    const e2 = el + (om * DT) / 2, C2 = Math.cos(e2), S2 = Math.sin(e2), vd = va * C2 + vb * S2, vq = vb * C2 - va * S2;
    const R = this.R + BRIDGE, f = Math.exp((-R / this.L) * DT);
    let im = this.rests;
    if (on) {
      const a = f * this.id + ((1 - f) * (vd + om * this.L * this.iq)) / R;
      this.iq = f * this.iq + ((1 - f) * (vq - om * this.L * this.id - om * this.psi)) / R;
      this.id = a;
      im += (1.5 * (vd * this.id + vq * this.iq)) / Math.max(this.vm, 3);
      this.heat += 1.5 * (this.id ** 2 + this.iq ** 2) * this.R * DT;
      this.top = Math.max(this.top, Math.hypot(this.id, this.iq));
    } else { this.id = 0; this.iq = 0; } // the diodes of the bridges bring the current back to the store at once
    const src = this.V - this.diode;
    let taken = 0, vm;
    if (src > this.vm) { vm = ((this.vm * this.store) / DT + src / this.cable - im) / (this.store / DT + 1 / this.cable); taken = Math.max(src - vm, 0) / this.cable; } else vm = this.vm - (im * DT) / this.store;
    this.vm = Math.min(33, Math.max(0, vm)); // the diode D3 holds it there
    this.supply += ((taken - this.supply) * DT) / 0.02; // as a fuse feels it
    this.supply_max = Math.max(this.supply_max, this.supply); this.over = Math.max(this.over, this.vm);
    this.press = this.touch === null ? 0 : Math.max(0, this.touch - this.place()) * this.springy; // N at each finger
    const load = this.push - this.press * 0.5e-3 + this.fan * this.om * Math.abs(this.om);
    const w = this.om + ((1.5 * this.pp * this.psi * this.iq - load) * DT) / this.J;
    const hold = ((this.fric + this.press * 1.04e-3 + this.crank * Math.max(Math.sin(this.theta), 0)) * DT) / this.J;
    this.om = Math.abs(w) <= hold ? 0 : w - Math.sign(w) * hold;
    this.theta += this.om * DT; this.moved += Math.abs(this.om) * DT;
    if (this.locked) { this.om = 0; this.theta = this.theta0; } else if (this.lead) {
      const x = this.place(), end = x > this.high && this.om > 0 ? this.high : x < this.low && this.om < 0 ? this.low : null;
      if (end !== null) { this.om = 0; this.theta = (end / this.lead) * TAU; }
    }
  }
  count(v) { return Math.min(4095, Math.max(0, Math.round(v))); }
  volt() { return this.count((this.vm * 1000) / 16.919); } // 20 and 1 kOhm
  amps() {
    const el = this.pp * this.theta, C = Math.cos(el), S = Math.sin(el), al = this.id * C - this.iq * S, be = this.id * S + this.iq * C;
    return [this.count(1489 + al * AMP + this.n()), this.count(1489 + (-al / 2 + be * 0.8660254 * (this.swap ? -1 : 1)) * AMP + this.n())];
  }
  halls() {
    const C = Math.cos(this.theta), S = Math.sin(this.theta), q = this.second * Math.cos(this.pp * this.theta + 0.7);
    return [this.dead_a ? 0 : this.count(2048 + this.ha0 + this.a1 * C + this.a2 * S + q + this.drift_a + this.n()), this.count(2048 + this.hb0 + this.b1 * C + this.b2 * S + q + this.drift_b + this.n())];
  }
  rods() { // the middle of the two magnets stands at rod0 on the board with the rod in, and at less when it goes out
    return [31, 23, 15, 7].map((x, k) => {
      if (!((this.rods_ >> k) & 1)) return Math.floor(this.rnd() * 4096); // an open pin
      const s = (this.rod0 - this.place() - x + 45) / 0.02, j = Math.min(Math.max(Math.floor(s), 0), FIELD.length - 2);
      const B = (FIELD[j] + (FIELD[j + 1] - FIELD[j]) * (s - j)) * this.rod_gain; // mT
      return this.rod_dead === k + 1 ? 0 : this.count(2048 + ((B * 10 + this.rod_off * (k % 2 ? 1 : -1)) * 1e-3) / VOLT + this.n(0.5));
    });
  }
}

let FIELD = [];

/** One case. todo: list of [ms, name, value] changes something at that time. */
function work(c, cal) {
  const p = new Plant(c.plant, c.seed ?? 7), set = c.set;
  p.theta0 = p.theta;
  let q = new Drive(set, cal, c.flaw ?? {}), awake = false, kept = c.kept === undefined ? Math.round((p.place() * 1000 + cal.home) / set.lead_um * 65536) + (c.off ?? 0) * 65536 : c.kept, t0 = null;
  const inp = { ua: 0, flip: 0, warm: 40, trip: 0 }, todo = [...(c.todo ?? [])], out = { log: [], marks: [] };
  let first = null, went = 0, turn = 0, speed = 0;
  for (let ms = 0; ms < c.ms; ms++) {
    while (todo.length && todo[0][0] <= ms) {
      const [, name, v] = todo.shift();
      if (name === 'mark') out.marks.push({ ms, x: p.lead ? p.place() : p.theta / TAU, out: (q.out / 4095) * set.stroke_um / 1000, state: q.state, io: q.out, moved: p.theta / TAU, went, press: p.press, heat: p.heat });
      else if (name in inp) inp[name] = v; else { p[name] = v; if (name === 'locked') p.theta0 = p.theta; }
    }
    if (awake) for (let k = 0; k < 16 && awake; k++) {
      p.step(q.duty, q.on && !inp.trip); q.fast(...p.amps(), ...p.halls(), p.volt());
      if (inp.trip) q.on = false;
      if (q.saved >= 0 && t0 === null) t0 = ms + k / 16;
      if (p.vm < 5) { awake = false; kept = q.saved; if (t0 !== null) out.time_to_save = ms + k / 16 - t0; } // the processor has lost its supply
    }
    else {
      for (let k = 0; k < 16; k++) p.step([500, 500, 500], false);
      if (p.vm > 7) { q = new Drive(set, cal, c.flaw ?? {}); q.wake(...p.halls(), p.rods(), kept ?? -1); kept = -1; out.found = q.place(); out.true = p.lead ? p.place() : p.theta / TAU; awake = true; }
    }
    if (awake && c.open) { // without any sensor: the field turns by itself, faster and faster
      speed = Math.min(speed + set.ramp / 1000, set.speed / 1000); turn += speed / 1000;
      q.slow(24000, 0, 40, 0, p.rods(), 0);
      q.forced = true; q.on = true; q.idr = set.i_max_mA; q.iqr = 0; q.elf = Math.floor(turn * set.pp * 65536) & 0xffff;
    } else if (awake) q.slow((p.volt() * 17326) >> 10, inp.ua, inp.warm, inp.trip, p.rods(), inp.flip);
    if (first === null && q.why !== 0 && ms > 20) { first = { ms, why: q.why, heat: p.heat, x: p.place(), timer: q.timer }; }
    if (q.state === GO) went = ms;
    if (ms >= (c.quiet ?? 1e9)) out.quiet = Math.max(out.quiet ?? 0, Math.hypot(p.id, p.iq));
    if (c.log && ms % c.log === 0) out.log.push([ms, +(p.lead ? p.place() : (p.om / TAU)).toFixed(4), q.state, q.why, q.iqr, +p.vm.toFixed(2), +p.supply.toFixed(3), q.place(), q.vref]);
  }
  return { ...out, first, x: p.lead ? p.place() : p.theta / TAU, om: p.om, state: q.state, why: q.why, known: q.known, heat: p.heat, supply_max: p.supply_max, over: p.over, top: p.top, pace: q.pace, turn: q.turn };
}

const { field, bench, cases, finds } = JSON.parse(readFileSync(process.argv[2], 'utf8'));
FIELD = field;
const cals = {}, taught = [];
for (const b of bench) {
  const p = new Plant(b.plant, 3), idle = [500, 500, 500];
  let ticks = 0;
  const on = { tick: (q) => { p.step(q.duty ?? idle, q.on); q.fast(...p.amps(), ...p.halls(), p.volt()); ticks++; }, halls: () => p.halls(), rods: () => p.rods(), vm: () => Math.round(p.vm * 1000) };
  const [cal, bad] = learn(b.set, on, b.swap ?? 0);
  taught.push({ name: b.name, bad, seconds: ticks * DT, long: cal.long ?? 0, turns: cal.turns, m: cal.m, ha0: cal.ha0, hb0: cal.hb0, home: cal.home, top: p.top });
  if (b.jig) { // a jig holds the shaft at its zero
    p.theta = 0;
    const q = new Drive(b.set, cal);
    q.wake(...p.halls(), p.rods());
    cal.home = q.place();
  }
  if (b.name) cals[b.name] = cal;
}
/** Places all along the stroke, sensors that have drifted: how often does the board find the wrong turn, how often none? */
function lost(c, cal) {
  const p = new Plant(c.plant, 9), n = { all: 0, unsure: 0, far: 0, wrong: 0, none: 0, kept_wrong: 0, kept_none: 0 };
  for (let x = 0; x <= c.set.stroke_um / 1000; x += 0.05) for (let j = 0; j < 6; j++) {
    const s = (v) => (p.rnd() * 2 - 1) * v;
    p.theta = (x / p.lead) * TAU; p.rod_gain = 1 + s(c.gain); p.rod_off = s(c.off); p.drift_a = s(c.shaft); p.drift_b = s(c.shaft);
    n.all++;
    for (const [name, kept] of [['', -1], ['kept_', Math.round(((x * 1000 + cal.home) / c.set.lead_um) * 65536)]]) {
      const q = new Drive(c.set, cal, {});
      q.wake(...p.halls(), p.rods(), kept);
      const miss = Math.abs(q.place() / 1000 - x);
      if (q.why) n[name + 'none']++; else if (!q.known) { n.unsure++; n.far = Math.max(n.far, miss); } else if (miss > 0.2) n[name + 'wrong']++;
    }
  }
  return n;
}
const results = cases.map((c) => ({ name: c.name, group: c.group, ...work(c, structuredClone(c.cal ? { ...cals[c.uses], ...c.cal } : cals[c.uses])) }));
writeFileSync(process.argv[3], JSON.stringify({ taught, results, lost: finds.map((c) => ({ name: c.name, ...lost(c, cals[c.uses]) })) }));
