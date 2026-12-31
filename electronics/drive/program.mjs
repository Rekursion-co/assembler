// The program of the drive boards, line by line the same as core/src/lib.rs: whole numbers of 32 bits, no division in the fast part.
//
// fast() runs 16,000 times a second: currents, Hall sensors, angle, three voltages. slow() runs 1,000 times a second: wanted place or speed, limits, protection.
// Units: mA, mV, um. Angle of the shaft: 32 bits are one turn, whole turns are counted apart. Speed w: 2^-32 turn for each step of fast(); slow() counts in 1,024 of them, 0.0038 turns a second.
// This is JavaScript because Python needs minutes for what takes seconds here, as with the router in tools_r1.

export const FULL = 1000; // steps of the timer for one period of 31.25 us
export const SIN = Int32Array.from({ length: 1024 }, (_, i) => Math.floor(16384 * Math.sin((2 * Math.PI * i) / 1024) + 0.5));
export const [OFF, REST, GO, PAUSE, DEAD] = [0, 1, 2, 3, 4];
export const [FINE, STALL, TRIP, SENSOR, PLACE, SUPPLY, HOT] = [0, 1, 2, 3, 4, 5, 6];
const KP = 33400, KI = 1669; // of the loop that follows the angle
const mul = Math.imul, abs = Math.abs, min = Math.min, max = Math.max;
const clip = (x, a, b) => (x < a ? a : x > b ? b : x);
export const div = (a, b) => Math.trunc(a / b) | 0; // as in Rust: towards zero
const ATAN = Array.from({ length: 16 }, (_, i) => Math.round((Math.atan(2 ** -i) / (2 * Math.PI)) * 2 ** 32));

/** Angle of the vector (c, d) with shifts and sums only, 2^32 for a turn. */
export function angle(c, d) {
  c = (c * 256) | 0; d = (d * 256) | 0;
  let a = 0;
  if (c < 0) { c = -c | 0; d = -d | 0; a = 0x80000000 | 0; }
  for (let i = 0; i < 16; i++) {
    const x = d >> i, y = c >> i;
    if (d > 0) { c = (c + x) | 0; d = (d - y) | 0; a = (a + ATAN[i]) | 0; } else { c = (c - x) | 0; d = (d + y) | 0; a = (a - ATAN[i]) | 0; }
  }
  return a >>> 0;
}

/** What a board learns on the bench. m: from the two Hall sensors to cos and sin. label: um from one label to the next, 0 is the length of settings.csv. tab: what the four sensors of the rod say at the begin of each turn. */
export const plain = () => ({ ha0: 2048, hb0: 2048, m: [1024, 0, 0, 1024], home: 0, turns: 0, swap: 0, label: 0, tab: Array.from({ length: 72 }, () => [0, 0, 0, 0]) });

export class Drive {
  constructor(set, cal = plain(), flaw = {}) {
    this.set = set; this.cal = cal; this.flaw = flaw;
    this.oa = 1489; this.ob = 1489;
    this.est = 0; this.turn = 0; this.w = 0; this.size = 4096;
    this.ud = 0; this.uq = 0; this.idr = 0; this.iqr = 0; this.id = 0; this.iq = 0; this.vd = 0; this.vq = 0;
    this.kv = 0; this.lim = 0; this.on = false; this.forced = false; this.elf = 0;
    this.state = OFF; this.why = FINE; this.timer = 100; this.low = 100; this.blind = 0; this.lost = 0; this.stalled = 0; this.arrived = 0; this.trips = 0;
    this.saved = -1; this.goal = 0; this.order = 0; this.done = 0; this.held = 1; this.begin = 0; this.was = 1; this.iw = 0; this.vref = 0; this.amps = 0; this.pace = 256; this.uin = 0; this.out = 0; this.known = false; this.wanted = 0;
    this.duty = [500, 500, 500];
  }

  // ------------------------------------------------------------ 16,000 times a second
  /** Counts of the converter in: two currents, two Hall sensors, the supply. Leaves the steps of the timer for the three bridges in duty. */
  fast(ca, cb, ha, hb, cv) {
    const { cal, set } = this;
    const ia = mul(ca - this.oa, 4125) >> 10;
    let ib = mul(cb - this.ob, 4125) >> 10;
    if (cal.swap) ib = (-ia - ib) | 0;
    // the angle: turn the vector back by the angle that we believe in, what is left over is the error
    const x = ha - cal.ha0, y = hb - cal.hb0;
    const c = (mul(cal.m[0], x) + mul(cal.m[1], y)) >> 10, d = (mul(cal.m[2], x) + mul(cal.m[3], y)) >> 10;
    let k = this.est >>> 22, S = SIN[k], C = SIN[(k + 256) & 1023];
    const e = clip((mul(d, C) - mul(c, S)) >> 14, -8192, 8191);
    this.w = (this.w + mul(e, KI)) | 0;
    const total = this.est + this.w + mul(e, KP); // 64 bits
    this.turn += Math.floor(total / 2 ** 32);
    this.est = total >>> 0;
    this.size += (abs(c) + abs(d) - this.size) >> 6;
    // two currents seen from the magnets, two loops, back to three voltages
    let el = (mul(this.est >>> 16, set.pp) + (mul(this.w >> 16, set.pp * 3) >> 1)) & 0xffff;
    if (this.forced) el = this.elf;
    k = el >> 6; S = SIN[k]; C = SIN[(k + 256) & 1023];
    const be = mul(ia + 2 * ib, 9459) >> 14;
    this.id = (mul(ia, C) + mul(be, S)) >> 14;
    this.iq = (mul(be, C) - mul(ia, S)) >> 14;
    // the supply goes away: the capacitors last for 2 ms if the bridges are off at once. The board writes its place into its flash
    if (mul(cv, 17326) >> 10 < set.v_min_mV) {
      this.on = this.on && !!this.forced;
      if (this.known && this.saved < 0 && set.lead_um && this.state !== OFF) this.saved = this.turn * 65536 + (this.est >>> 16);
    }
    if (!this.on) { this.ud = this.uq = this.vd = this.vq = 0; this.duty = [500, 500, 500]; return; }
    const ed = this.idr - this.id, eq = this.iqr - this.iq;
    let m = this.lim;
    this.ud = clip(this.ud + mul(ed, set.ki_i), -m << 8, m << 8);
    this.vd = clip((mul(ed, set.kp_i) + this.ud) >> 8, -m, m);
    m -= abs(this.vd) >> 1;
    this.uq = clip(this.uq + mul(eq, set.ki_i), -m << 8, m << 8);
    this.vq = clip((mul(eq, set.kp_i) + this.uq) >> 8, -m, m);
    const a = (mul(this.vd, C) - mul(this.vq, S)) >> 14;
    const h = mul((mul(this.vd, S) + mul(this.vq, C)) >> 14, 14189) >> 14;
    let b = -(a >> 1) + h, g = -(a >> 1) - h;
    if (cal.swap) [b, g] = [g, b];
    const mid = (max(a, b, g) + min(a, b, g)) >> 1;
    const f = (v) => clip(FULL / 2 + (mul(v - mid, this.kv) >> 16), 20, 900);
    this.duty = [f(a), f(b), f(g)];
  }

  /** um from the place of 4 mA. */
  place() { return this.turn * this.set.lead_um + Math.floor((this.est * this.set.lead_um) / 2 ** 32) - this.cal.home; } // 64 bits

  /** How badly the sensors of the rod fit to what they have to say in turn n: sum of the squares of the differences. The magnets may be up to a seventh stronger or weaker than on the bench. */
  misfit(rods, n) {
    const a = this.cal.tab[n], b = this.cal.tab[n + 1], f = this.est >>> 16, h = [], p = [];
    let hp = 0, pp = 1;
    for (let k = 0; k < 4; k++) if ((this.set.rods >> k) & 1) {
      const u = rods[k] - 2048, v = a[k] + (mul(b[k] - a[k], f) >> 16) - 2048;
      h.push(u); p.push(v); hp += u * v; pp += v * v;
    }
    const g = clip(div((hp >> 4) * 1024, max(pp >> 4, 1)), 880, 1168);
    let sum = 0;
    for (let k = 0; k < h.length; k++) { const q = h[k] - (mul(p[k], g) >> 10); sum += min(q * q, 1 << 24); }
    return sum;
  }

  /** After power on: the angle from the two Hall sensors. The turn is the one that was kept when the supply went off, if the sensors of the rod agree. If not, or if none was kept, the one that they alone find, if it is clearly the best.
   *  Between two turns that look alike the board takes the better one and is not sure: find() looks again while the rod moves, half a mm is enough. kept: turns x 65,536, -1 if there is none. */
  wake(ha, hb, rods, kept = -1) {
    const { cal, set } = this, x = ha - cal.ha0, y = hb - cal.hb0;
    const c = (mul(cal.m[0], x) + mul(cal.m[1], y)) >> 10, d = (mul(cal.m[2], x) + mul(cal.m[3], y)) >> 10;
    this.est = angle(c, d); this.size = abs(c) + abs(d); this.turn = 0;
    this.known = true;
    const was = (kept - (this.est >>> 16) + 32768) >> 16;
    const near = abs(kept - (was * 65536 + (this.est >>> 16))) < 16384; // the motor stops within an eighth of a turn, and the screw does not turn by itself
    if (set.kind === 3) this.done = 1; // nothing is asked for yet
    else if (set.kind === 2) { // the gripper has no sensors along its nut: without a kept place it learns the place when it opens
      this.known = kept >= 0 && near;
      if (this.known) this.turn = was;
    } else if (set.rods) {
      const best = this.find(rods);
      if (best > 20000 && !this.flaw.guess) { this.state = DEAD; this.why = PLACE; }
      else if (kept >= 0 && near && was >= 0 && was <= cal.turns && this.misfit(rods, was) < 6 * best + 5000) { this.turn = was; this.known = true; }
    } else if (this.place() > (set.stroke_um + set.lead_um) >> 1) this.turn = -1;
    this.goal = this.place();
  }

  /** The turn that fits the sensors of the rod best. It is known when no other one fits nearly as well. */
  find(rods) {
    let best = 1 << 30, second = 1 << 30;
    for (let n = 0; n <= this.cal.turns; n++) {
      const q = this.misfit(rods, n);
      if (q < best) { second = best; best = q; this.turn = n; } else if (q < second) second = q;
    }
    this.known = best < 20000 && second > 5 * best + 3000;
    return best;
  }

  // ------------------------------------------------------------ 1,000 times a second
  /** vm in mV. ua: current at IN in uA, or the voltage at RUN in mV. warm: degrees of the chip. trip: the comparator has switched the bridges off. rods: counts of the four sensors of the rod. flip: the two wires of the supply are changed over, or at the gripper: direction is shut. */
  slow(vm, ua, warm, trip, rods, flip) {
    const { set, flaw, cal } = this;
    this.kv = div(FULL * 65536, max(vm, 4000));
    this.lim = mul(vm, 118) >> 8; // 0.46 of the supply: the lower transistors of the bridges then stay on long enough to measure the currents
    if (!this.known && this.state === GO && set.rods) this.find(rods);
    this.uin += (ua * 256 - this.uin) >> 4;
    const raw = ua;
    ua = this.uin >> 8;
    const w = this.w >> 10, place = this.place(); // um
    // ---- what forbids to go on
    this.low = vm < set.v_min_mV ? 100 : max(this.low - 1, 0);
    this.blind = this.size < 2600 || this.size > 9000 ? this.blind + 1 : 0;
    const inside = this.turn >= 0 && this.turn <= this.cal.turns;
    this.lost = set.rods && this.known && inside && this.misfit(rods, this.turn) > 60000 ? this.lost + 1 : 0;
    let stop = FINE;
    if (this.stalled > set.stall_ms && !flaw.stall) stop = STALL;
    if (this.lost > 5 && !flaw.lost) stop = PLACE;
    if (this.blind > 5 && !flaw.blind) stop = SENSOR;
    if (warm > 105) stop = HOT;
    if (trip) stop = TRIP;
    if (vm < set.v_min_mV) stop = SUPPLY;
    if (stop === FINE) this.saved = -1;
    this.timer = max(this.timer - 1, 0);
    if (this.state === DEAD) { this.rest(); return; }
    if ((this.state === REST || this.state === GO) && stop !== FINE) {
      this.state = PAUSE; this.why = stop; this.stalled = 0; this.trips += stop === TRIP ? 1 : 0;
      this.timer = flaw.pause ? 20 : stop === SUPPLY ? 100 : set.pause_ms;
    } else if ((this.state === PAUSE || this.state === OFF) && this.timer === 0 && this.low === 0 && stop === FINE) {
      if (this.why === PLACE) this.find(rods);
      if (set.kind !== 3 || this.state === OFF || this.why === SENSOR) this.goal = this.place(); // the label roller goes on with the label that it has begun
      if (set.kind === 3 && this.why === SENSOR && !this.done) { this.done = 1; this.held = 0; } // nobody knows how far this one is out
      this.state = REST; this.why = FINE;
    }
    // ---- where to, or how fast
    let want, per = 1000, go, cap = set.i_max_mA;
    if (set.kind === 0) {
      const hears = (raw >= 3900 && abs(raw - ua) < 250) || flaw.deaf; // a wire that falls to 0 mA is no order to go to 0 mm
      if (hears) { const to = clip(div((ua - 4000) * set.stroke_um, 16000), 0, set.stroke_um); if (abs(to - this.goal) > set.again_um - 5) this.goal = to; }
      const err = this.goal - place;
      per = set.lead_um;
      want = clip(clip(err, -60000, 60000) * 40, -set.speed, set.speed);
      go = abs(err) > set.again_um;
      this.arrived = this.state === GO && abs(err) <= set.near_um ? this.arrived + 1 : 0;
      if (this.arrived >= 20 && !set.hold) this.state = REST;
    } else if (set.kind === 3) { // one label for each pulse at start, as long as the kept length. It is added to the place that was wanted before, so what one label misses the next one makes good
      const start = ua > 12000 ? 1 : 0;
      if (start && !this.was && (this.done || flaw.twice) && this.state !== OFF) { // with 24 V at direction it is a step only, to put the next label right
        this.goal = (flaw.adds ? place : this.goal) + (flip ? set.again_um : cal.label || set.stroke_um); this.done = 0; this.held = 1; this.stalled = 0; this.arrived = 0;
      }
      this.was = start;
      const err = this.goal - place;
      per = set.lead_um;
      want = clip(clip(err, -60000, 60000) * 40, -set.speed, set.speed);
      this.arrived = this.state === GO && abs(err) <= set.near_um ? this.arrived + 1 : 0;
      if (this.arrived >= 20 || flaw.early && this.state === GO) { this.state = REST; this.done = 1; }
      go = !this.done;
      if (this.done && this.turn >= 64 && !flaw.turns) { this.turn -= 64; this.goal -= 64 * set.lead_um; } // a roll never ends, 32 bits do
    } else if (set.kind === 2) { // an order comes when start gets 24 V. After power on nothing moves: it stays shut
      const start = ua > 12000 ? 1 : 0;
      if (start && !this.was) { this.order = flip ? -1 : 1; this.done = 0; this.begin = place; this.stalled = 0; if (this.state === GO) this.vref = 0; }
      this.was = start;
      per = set.lead_um;
      want = this.order * set.speed;
      if (this.order < 0) cap = set.i_shut_mA;
      else if (place - this.begin > set.lead_um || flaw.gentle) cap = set.i_max_mA >> 2; // full force only to come loose, a quarter against the end of the slots
      if (this.state === GO && this.stalled > 40 && !flaw.stall) { // it stands: at the end of its way, or on a lead
        const miss = set.stroke_um - place;
        if (this.order < 0) { this.held = this.known && place < set.near_um && !flaw.empty ? 0 : 1; this.done = 1; }
        else if (!this.known || abs(miss) < set.near_um) { this.turn += div(miss + (miss < 0 ? -1 : 1) * (set.lead_um >> 1), set.lead_um); this.known = true; this.held = 1; this.done = 1; }
        if (this.done) this.state = REST;
      }
      go = this.order !== 0 && !this.done;
    } else {
      const run = !set.run_wire || ua > 400;
      const level = set.run_wire && ua < 8000 ? div(set.speed * ua, 5000) : set.speed; // 0 to 5 V set the speed, 24 V are full speed
      want = run ? (flip && !flaw.flip ? -level : level) : 0;
      want = clip(want, -set.speed, set.speed);
      go = run;
      if (this.state === GO && !run) this.state = REST; // it runs out by itself
    }
    if (this.state === REST && go) { this.state = GO; this.vref = 0; this.iw = 0; this.stalled = 0; this.arrived = 0; }
    if (this.state !== GO) { this.rest(); return; }
    want = mul(want, this.pace) >> 8;
    // ---- the speed grows and falls evenly. Near the goal it may fall faster
    const down = (set.kind === 0 || set.kind === 3) && abs(want) < abs(this.vref) ? 8 * set.ramp : set.ramp;
    this.vref = clip(want, this.vref - down, this.vref + down);
    const wref = Math.trunc((this.vref * 262144) / (per * 1000)) | 0; // 64 bits
    // ---- current from the supply: when it gets too high, the board goes slower and keeps its force
    this.amps += (div(3 * (this.vd * this.id + this.vq * this.iq), 2 * max(vm, 4000)) - this.amps) >> 3;
    this.pace = this.amps > set.i_in_mA && !flaw.limit ? max(this.pace - 4, 32) : min(this.pace + 1, 256);
    // ---- a pump or a fan is never braked: its energy would have nowhere to go
    const brake = set.brake || flaw.brake, lo = brake || this.vref < 0 ? -cap : 0, hi = brake || this.vref >= 0 ? cap : 0;
    const ew = clip(wref - w, -60000, 60000);
    this.iw = clip(this.iw + mul(ew, set.ki_w), lo << 8, hi << 8);
    this.iqr = clip((mul(ew, set.kp_w) + this.iw) >> 8, lo, hi);
    this.idr = 0; this.on = true;
    // ---- much current and no way
    const slowly = abs(w) * 20 < max(div(set.speed * 256, per), 4000); // a twentieth of its speed, or 0.8 turns a second: below that the Hall sensors make too much noise
    this.stalled = abs(this.iqr) * 10 >= cap * 8 && slowly ? this.stalled + 1 : max(this.stalled - 2, 0);
    this.tell(place);
  }

  rest() { this.on = false; this.iqr = 0; this.idr = 0; this.iw = 0; this.vref = 0; this.stalled = 0; this.amps = 0; this.pace = 256; this.tell(this.place()); }

  /** Steps of 4,095 at the wire OUT. At the gripper and at the label roller 1 is ready (no fault, and not shut without a lead) and 2 is in position. */
  tell(place) { this.out = this.set.kind >= 2 ? (this.why === FINE && this.state !== OFF && this.held ? 1 : 0) + (this.done ? 2 : 0) : this.set.kind === 0 ? clip(div(place * 4095, this.set.stroke_um), 0, 4095) : 0; }
}

// ---------------------------------------------------------------- once, on the test bench
/** The board turns the field of its motor by itself, four turns each way: that says how the Hall sensors stand to the magnet. An actuator then goes to both of its stops and looks at the sensors of the rod in every turn.
 *  bench: {tick(drive), halls(), rods(), vm()}. Gives what it learned and what went wrong. */
export function learn(set, bench, swap = 0) {
  const cal = plain(); cal.swap = swap;
  let q = new Drive(set, cal);
  const power = () => { const vm = bench.vm(); q.kv = div(FULL * 65536, max(vm, 4000)); q.lim = mul(vm, 118) >> 8; };
  power();
  q.forced = true; q.on = true;
  const sums = [0, 0, 0, 0, 0, 0], step = div(4 * 2 ** 28, 1000) ; // 4 turns a second, 16 steps in a ms
  let e = 0, count = 0;
  for (let i = 0; i < 2250; i++) {
    const way = i < 200 ? 0 : i < 1200 ? 1 : i < 1250 ? 0 : -1;
    q.idr = div(set.i_learn_mA * min(i, 200), 200);
    for (let k = 0; k < 16; k++) { e = (e + way * step) >>> 0; q.elf = mul(e >>> 16, set.pp) & 0xffff; bench.tick(q); }
    if (!way) continue;
    const [ha, hb] = bench.halls(), k = e >>> 22, S = SIN[k], C = SIN[(k + 256) & 1023];
    [ha * 64, hb * 64, mul(ha, C) >> 8, mul(ha, S) >> 8, mul(hb, C) >> 8, mul(hb, S) >> 8].forEach((v, j) => { sums[j] += v; }); // 32 bits are enough for 2,000 of them
    count++;
  }
  cal.ha0 = div(sums[0], count * 64); cal.hb0 = div(sums[1], count * 64);
  const [a1, a2, b1, b2] = sums.slice(2).map((v) => div(v, count) << 1); // 64 times the counts of the converter
  const det = a1 * b2 - a2 * b1; // 64 bits
  if (abs(det) < 4096 * 2500) return [cal, 'sensor'];
  cal.m = [b2, -a2, -b1, a1].map((v) => Math.trunc((v * 4096 * 1024 * 64) / det) | 0); // 64 bits
  if (!set.lead_um || set.kind === 3 || set.kind === 0 && !set.rods) return [cal, ''];
  // in to the stop, then out to the other one, with a part of the current
  q = new Drive(set, cal);
  q.wake(...bench.halls(), bench.rods());
  const cap = (set.i_learn_mA * 5) >> 3, seen = cal.tab.map((r) => [...r]);
  let first = 0, begin = 0, start, last;
  for (const way of [-1, 1]) {
    let still = 0, iw = 0;
    last = q.turn;
    for (let t = 0; still < 200; t++) {
      if (t > 6000) return [cal, 'stroke'];
      power();
      const ew = way * 6000 - (q.w >> 10);
      iw = clip(iw + mul(ew, set.ki_w), -cap << 8, cap << 8);
      q.iqr = clip((mul(ew, set.kp_w) + iw) >> 8, -cap, cap); q.on = true;
      for (let k = 0; k < 16; k++) {
        bench.tick(q);
        if (way > 0 && q.turn !== last) { const n = q.turn - first; if (n >= 0 && n < 72) seen[n] = bench.rods(); last = q.turn; }
      }
      still = abs(q.w >> 10) < 250 ? still + 1 : 0;
    }
    q.on = false; q.iqr = 0;
    for (let k = 0; k < 800; k++) bench.tick(q);
    if (way < 0) { first = q.turn; cal.home = q.turn * set.lead_um + Math.floor((q.est * set.lead_um) / 2 ** 32); start = bench.rods(); begin = q.est; }
  }
  const long = q.place(), end = bench.rods();
  cal.turns = q.turn - first;
  cal.home += div(long - set.stroke_um, 2) - first * set.lead_um;
  cal.long = long;
  // with the rod in, its two magnets stand beside the first sensor. If not, two wires of the motor are changed over
  const k0 = set.rods & 1 ? 0 : 2, a = abs(start[k0] - 2048), b = abs(end[k0] - 2048);
  if (!set.rods) return [cal, long < set.stroke_um - 300 || long > set.stroke_um + 300 ? 'stroke' : ''];
  if (max(a, b) < 300) return [cal, 'magnets'];
  if (a < b) return [cal, 'wires'];
  if (long < set.stroke_um + 200 || cal.turns > 69) return [cal, 'stroke'];
  // the rod sees only a part of the first turn and of the last one: the table goes on in a straight line from what was seen at the stops
  const line = (a, stop, part) => a.map((v, k) => v + clip(div((stop[k] - v) * 256, max(part, 32)), -2000, 2000));
  seen[0] = line(seen[1], start, 256 - (begin >>> 24));
  seen[cal.turns + 1] = line(seen[cal.turns], end, q.est >>> 24);
  cal.tab = seen;
  return [cal, ''];
}
