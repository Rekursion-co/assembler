//! The drive boards A15 and M36 without their chip: three currents that follow the magnets of the motor, speed, place, and what protects motor, board and supply.
//!
//! Whole numbers of 32 bits. `Fast::step` runs 16,000 times a second and never divides, `Slow::step` 1,000 times a second. Units: mA, mV, um.
//! Angle of the shaft: 32 bits are one turn, whole turns are counted apart. Speed `w`: 2^-32 turn for each step of `Fast`. `Slow` counts in 1,024 of them, 0.0038 turns a second.
//!
//! `../program.mjs` is the same program for the simulation. `tests/same.rs` compares both, number by number.
#![cfg_attr(not(test), no_std)]

mod learn;
mod sets;

pub use learn::{Bench, Fault, learn};
pub use sets::*;

/// Steps of the timer for one period of 31.25 us.
pub const FULL: i32 = 1000;
/// Of the loop that follows the angle.
const KP: i32 = 33_400;
const KI: i32 = 1_669;
/// Turns of the longest screw, with one more at each end.
pub const TURNS: usize = 84;

/// What a board drives. The lines come from settings.csv, written by `python ../sim.py`.
#[derive(Clone, Copy, Debug)]
pub struct Set {
    /// 0 goes to a place, 1 turns with a speed, 2 is the gripper, 3 the label roller.
    pub kind: i32,
    pub run_wire: bool,
    pub brake: bool,
    pub hold: bool,
    /// Bits: which of the four sensors of the rod are there.
    pub rods: i32,
    pub pp: i32,
    pub lead_um: i32,
    pub stroke_um: i32,
    pub near_um: i32,
    pub again_um: i32,
    pub speed: i32,
    pub ramp: i32,
    #[allow(non_snake_case)]
    pub i_max_mA: i32,
    #[allow(non_snake_case)]
    pub i_shut_mA: i32,
    #[allow(non_snake_case)]
    pub i_in_mA: i32,
    #[allow(non_snake_case)]
    pub v_min_mV: i32,
    pub kp_i: i32,
    pub ki_i: i32,
    pub kp_w: i32,
    pub ki_w: i32,
    pub stall_ms: i32,
    pub pause_ms: i32,
    #[allow(non_snake_case)]
    pub i_learn_mA: i32,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
#[repr(u8)]
pub enum State {
    #[default]
    Off = 0,
    Rest = 1,
    Go = 2,
    /// After a fault. Then it tries again.
    Pause = 3,
    /// It does not know its place and never moves again without a new power on.
    Dead = 4,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
#[repr(u8)]
pub enum Why {
    #[default]
    Fine = 0,
    Stall = 1,
    Trip = 2,
    Sensor = 3,
    Place = 4,
    Supply = 5,
    Hot = 6,
}

/// What a board learns on the test bench, once.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Cal {
    pub ha0: i32,
    pub hb0: i32,
    /// From the two Hall sensors to cos and sin, times 1,024.
    pub m: [i32; 4],
    pub home: i32,
    pub turns: i32,
    /// Two wires of the motor are changed over.
    pub swap: bool,
    /// um from one label to the next. 0: the length of the settings.
    pub label: i32,
    /// What the four sensors of the rod say at the begin of each turn.
    pub tab: [[i16; 4]; TURNS],
}

impl Cal {
    pub const PLAIN: Cal = Cal {
        ha0: 2048,
        hb0: 2048,
        m: [1024, 0, 0, 1024],
        home: 0,
        turns: 0,
        swap: false,
        label: 0,
        tab: [[0; 4]; TURNS],
    };

    fn vector(&self, ha: i32, hb: i32) -> (i32, i32) {
        let (x, y) = (ha - self.ha0, hb - self.hb0);
        ((self.m[0] * x + self.m[1] * y) >> 10, (self.m[2] * x + self.m[3] * y) >> 10)
    }

    /// um from the place of 4 mA.
    pub fn place(&self, set: &Set, turn: i32, est: u32) -> i32 {
        turn * set.lead_um + ((i64::from(est) * i64::from(set.lead_um)) >> 32) as i32 - self.home
    }

    /// How badly the sensors of the rod fit to what they have to say in turn n: sum of the squares of the differences. The magnets may be up to a seventh stronger or weaker than on the bench.
    pub fn misfit(&self, set: &Set, rods: &[i32; 4], n: i32, est: u32) -> i32 {
        let (a, b, f) = (&self.tab[n as usize], &self.tab[n as usize + 1], (est >> 16) as i32);
        let (mut h, mut p) = ([0; 4], [0; 4]);
        let (mut hp, mut pp) = (0, 1);
        for k in 0..4 {
            if set.rods >> k & 1 == 1 {
                let (x, y) = (i32::from(a[k]), i32::from(b[k]));
                h[k] = rods[k] - 2048;
                p[k] = x + (((y - x) * f) >> 16) - 2048;
                hp += h[k] * p[k];
                pp += p[k] * p[k];
            }
        }
        let g = ((hp >> 4) * 1024 / (pp >> 4).max(1)).clamp(880, 1168);
        // a missing sensor has zeros on both sides
        (0..4)
            .map(|k| {
                let q = h[k] - ((p[k] * g) >> 10);
                (q * q).min(1 << 24)
            })
            .sum()
    }

    /// The turn that fits the sensors of the rod best, and how badly it does. It is known when no other one fits nearly as well.
    pub fn find(&self, set: &Set, rods: &[i32; 4], est: u32) -> (i32, i32, bool) {
        let (mut best, mut second, mut turn) = (1 << 30, 1 << 30, 0);
        for n in 0..=self.turns {
            let q = self.misfit(set, rods, n, est);
            if q < best {
                (second, best, turn) = (best, q, n);
            } else if q < second {
                second = q;
            }
        }
        (turn, best, best < 20_000 && second > 5 * best + 3_000)
    }
}

/// Sine times 16,384. `k`: 1,024 are one turn.
pub fn sin(k: u32) -> i32 {
    i32::from(SIN[(k & 1023) as usize])
}

/// Angle of the vector (c, d) with shifts and sums only, 2^32 for a turn.
pub fn angle(c: i32, d: i32) -> u32 {
    let (mut c, mut d, mut a) = (c * 256, d * 256, 0u32);
    if c < 0 {
        (c, d, a) = (-c, -d, 1 << 31);
    }
    for (i, step) in ATAN.iter().enumerate() {
        let (x, y) = (d >> i, c >> i);
        if d > 0 {
            (c, d, a) = (c + x, d - y, a.wrapping_add(*step));
        } else {
            (c, d, a) = (c - x, d + y, a.wrapping_sub(*step));
        }
    }
    a
}

/// The part that runs 16,000 times a second.
#[derive(Clone, Copy, Debug)]
pub struct Fast {
    /// Zero of both current amplifiers in counts, measured at power on.
    pub oa: i32,
    pub ob: i32,
    pub est: u32,
    pub turn: i32,
    pub w: i32,
    pub size: i32,
    ud: i32,
    uq: i32,
    pub idr: i32,
    pub iqr: i32,
    pub id: i32,
    pub iq: i32,
    pub vd: i32,
    pub vq: i32,
    pub kv: i32,
    pub lim: i32,
    pub on: bool,
    /// On the bench the field turns by itself: `elf` is its angle, 65,536 for a turn.
    pub forced: bool,
    pub elf: i32,
    /// The place when the supply went away, turns times 65,536. The main program writes it into the flash at once.
    pub saved: Option<i32>,
    pub known: bool,
    pub live: bool,
}

impl Default for Fast {
    fn default() -> Fast {
        Fast {
            oa: 1489,
            ob: 1489,
            est: 0,
            turn: 0,
            w: 0,
            size: 4096,
            ud: 0,
            uq: 0,
            idr: 0,
            iqr: 0,
            id: 0,
            iq: 0,
            vd: 0,
            vq: 0,
            kv: 0,
            lim: 0,
            on: false,
            forced: false,
            elf: 0,
            saved: None,
            known: false,
            live: false,
        } // fmt: skip
    }
}

/// Counts of the converter.
#[derive(Clone, Copy, Debug, Default)]
pub struct Counts {
    pub ia: i32,
    pub ib: i32,
    pub ha: i32,
    pub hb: i32,
    pub supply: i32,
}

impl Fast {
    /// Gives the steps of the timer for the three bridges.
    #[inline]
    pub fn step(&mut self, cal: &Cal, set: &Set, c: &Counts) -> [i32; 3] {
        let ia = ((c.ia - self.oa) * 4125) >> 10;
        let mut ib = ((c.ib - self.ob) * 4125) >> 10;
        if cal.swap {
            ib = -ia - ib;
        }
        // the angle: turn the vector back by the angle that we believe in, what is left over is the error
        let (x, y) = cal.vector(c.ha, c.hb);
        let k = self.est >> 22;
        let e = ((y * sin(k + 256) - x * sin(k)) >> 14).clamp(-8192, 8191);
        self.w = self.w.wrapping_add(e * KI);
        let total = i64::from(self.est) + i64::from(self.w) + i64::from(e * KP);
        self.turn += (total >> 32) as i32;
        self.est = total as u32;
        self.size += (x.abs() + y.abs() - self.size) >> 6;
        // two currents seen from the magnets, two loops, back to three voltages
        let mut el = ((self.est >> 16) as i32 * set.pp + (((self.w >> 16) * set.pp * 3) >> 1)) & 0xFFFF;
        if self.forced {
            el = self.elf;
        }
        let k = (el >> 6) as u32;
        let (s, c_) = (sin(k), sin(k + 256));
        let be = ((ia + 2 * ib) * 9459) >> 14;
        self.id = (ia * c_ + be * s) >> 14;
        self.iq = (be * c_ - ia * s) >> 14;
        // the supply goes away: the capacitors last for 2 ms if the bridges are off at once
        if (c.supply * 17326) >> 10 < set.v_min_mV {
            self.on &= self.forced;
            if self.known && self.live && set.lead_um != 0 && self.saved.is_none() {
                self.saved = Some(self.turn * 65_536 + (self.est >> 16) as i32);
            }
        }
        if !self.on {
            (self.ud, self.uq, self.vd, self.vq) = (0, 0, 0, 0);
            return [FULL / 2; 3];
        }
        let (ed, eq) = (self.idr - self.id, self.iqr - self.iq);
        let mut m = self.lim;
        self.ud = (self.ud + ed * set.ki_i).clamp(-m << 8, m << 8);
        self.vd = ((ed * set.kp_i + self.ud) >> 8).clamp(-m, m);
        m -= self.vd.abs() >> 1;
        self.uq = (self.uq + eq * set.ki_i).clamp(-m << 8, m << 8);
        self.vq = ((eq * set.kp_i + self.uq) >> 8).clamp(-m, m);
        let a = (self.vd * c_ - self.vq * s) >> 14;
        let h = (((self.vd * s + self.vq * c_) >> 14) * 14_189) >> 14;
        let (mut b, mut g) = (-(a >> 1) + h, -(a >> 1) - h);
        if cal.swap {
            (b, g) = (g, b);
        }
        let mid = (a.max(b).max(g) + a.min(b).min(g)) >> 1;
        [a, b, g].map(|v| (FULL / 2 + (((v - mid) * self.kv) >> 16)).clamp(20, 900))
    }

    /// Takes what `Slow` has decided. On the chip without an interrupt in between.
    pub fn take(&mut self, o: &Order) {
        (self.on, self.iqr, self.idr, self.kv, self.lim) = (o.on, o.iqr, 0, o.kv, o.lim);
        (self.known, self.live) = (o.known, o.live);
        self.turn += o.shift;
        if o.forget {
            self.saved = None;
        }
    }
}

/// What the slow part asks of the fast one.
#[derive(Clone, Copy, Debug, Default)]
pub struct Order {
    pub on: bool,
    pub iqr: i32,
    pub kv: i32,
    pub lim: i32,
    pub known: bool,
    pub live: bool,
    /// Turns by which the count was wrong.
    pub shift: i32,
    /// The supply is back, or never went.
    pub forget: bool,
}

/// What the board feels, once in a ms.
#[derive(Clone, Copy, Debug, Default)]
pub struct Input {
    pub vm: i32,
    /// Current at IN in uA, or the voltage at RUN, or at start of the gripper, in mV.
    pub ua: i32,
    /// Degrees of the chip.
    pub warm: i32,
    /// The comparator has switched the bridges off.
    pub trip: bool,
    pub rods: [i32; 4],
    /// The two wires of the supply are changed over, or at the gripper: direction is shut.
    pub flip: bool,
}

/// The part that runs 1,000 times a second.
#[derive(Clone, Copy, Debug)]
pub struct Slow {
    pub state: State,
    pub why: Why,
    /// Wire OUT: 4,095 is the whole stroke. At the gripper and at the label roller 1 is ready (no fault, and not shut without a lead) and 2 is in position.
    pub out: i32,
    pub goal: i32,
    pub known: bool,
    timer: i32,
    low: i32,
    blind: i32,
    lost: i32,
    stalled: i32,
    arrived: i32,
    order: i32,
    done: bool,
    held: bool,
    begin: i32,
    was: bool,
    iw: i32,
    vref: i32,
    amps: i32,
    pace: i32,
    uin: i32,
}

impl Default for Slow {
    fn default() -> Slow {
        Slow {
            state: State::Off,
            why: Why::Fine,
            out: 0,
            goal: 0,
            known: false,
            timer: 100,
            low: 100,
            blind: 0,
            lost: 0,
            stalled: 0,
            arrived: 0,
            order: 0,
            done: false,
            held: true,
            begin: 0,
            was: true,
            iw: 0,
            vref: 0,
            amps: 0,
            pace: 256,
            uin: 0,
        } // fmt: skip
    }
}

/// Division towards zero, as the processor does it, for the few places where the sum behind it is too long for 32 bits.
fn div(a: i64, b: i64) -> i32 {
    (a / b) as i32
}

impl Slow {
    /// After power on: the angle from the two Hall sensors. The turn is the one that was kept when the supply went off, if the sensors of the rod agree.
    /// If not, or if none was kept, the one that they alone find. Between two turns that look alike the board takes the better one and is not sure: it looks again
    /// while the rod moves, half a mm is enough. `kept`: turns x 65,536.
    #[allow(clippy::too_many_arguments)]
    pub fn wake(&mut self, f: &mut Fast, cal: &Cal, set: &Set, ha: i32, hb: i32, rods: &[i32; 4], kept: Option<i32>) {
        let (c, d) = cal.vector(ha, hb);
        f.est = angle(c, d);
        f.size = c.abs() + d.abs();
        f.turn = 0;
        self.known = true;
        // the motor stops within an eighth of a turn, and the screw does not turn by itself
        let low = (f.est >> 16) as i32;
        let was = kept
            .map(|k| (k, (k - low + 32_768) >> 16))
            .filter(|(k, was)| (k - (was * 65_536 + low)).abs() < 16_384)
            .map(|q| q.1);
        if set.kind == 3 {
            self.done = true; // nothing is asked for yet
        } else if set.kind == 2 {
            // the gripper has no sensors along its nut: without a kept place it learns the place when it opens
            self.known = was.is_some();
            f.turn = was.unwrap_or(0);
        } else if set.rods != 0 {
            let (turn, best, sure) = cal.find(set, rods, f.est);
            (f.turn, self.known) = (turn, sure);
            if best > 20_000 {
                (self.state, self.why) = (State::Dead, Why::Place);
            } else if let Some(n) =
                was.filter(|n| (0..=cal.turns).contains(n) && cal.misfit(set, rods, *n, f.est) < 6 * best + 5_000)
            {
                (f.turn, self.known) = (n, true);
            }
        } else if cal.place(set, 0, f.est) > (set.stroke_um + set.lead_um) >> 1 {
            f.turn = -1;
        }
        f.known = self.known;
        self.goal = cal.place(set, f.turn, f.est);
    }

    /// `f`: a copy of the fast part, taken without an interrupt in between.
    pub fn step(&mut self, f: &Fast, cal: &Cal, set: &Set, i: &Input) -> Order {
        let strong = i.vm.max(4000);
        let mut o = Order { kv: FULL * 65_536 / strong, lim: (i.vm * 118) >> 8, ..Order::default() }; // 0.46 of the supply: the lower transistors then stay on long enough to measure the currents
        let mut turn = f.turn;
        if !self.known && self.state == State::Go && set.rods != 0 {
            let (n, _, sure) = cal.find(set, &i.rods, f.est);
            (turn, self.known) = (n, sure);
        }
        self.uin += (i.ua * 256 - self.uin) >> 4;
        let ua = self.uin >> 8;
        let w = f.w >> 10;
        let place = cal.place(set, turn, f.est);
        // ---- what forbids to go on
        self.low = if i.vm < set.v_min_mV { 100 } else { (self.low - 1).max(0) };
        self.blind = if f.size < 2600 || f.size > 7500 { self.blind + 1 } else { 0 };
        let inside = (0..=cal.turns).contains(&turn);
        let odd = set.rods != 0 && self.known && inside && cal.misfit(set, &i.rods, turn, f.est) > 60_000;
        self.lost = if odd { self.lost + 1 } else { 0 };
        let stop = if i.vm < set.v_min_mV {
            Why::Supply
        } else if i.trip {
            Why::Trip
        } else if i.warm > 105 {
            Why::Hot
        } else if self.blind > 5 {
            Why::Sensor
        } else if self.lost > 5 {
            Why::Place
        } else if self.stalled > set.stall_ms {
            Why::Stall
        } else {
            Why::Fine
        };
        o.forget = stop == Why::Fine;
        self.timer = (self.timer - 1).max(0);
        if matches!(self.state, State::Rest | State::Go) && stop != Why::Fine {
            (self.state, self.why, self.stalled) = (State::Pause, stop, 0);
            self.timer = if stop == Why::Supply { 100 } else { set.pause_ms };
        } else if matches!(self.state, State::Pause | State::Off)
            && self.timer == 0
            && self.low == 0
            && stop == Why::Fine
        {
            if self.why == Why::Place {
                let (n, _, sure) = cal.find(set, &i.rods, f.est);
                (turn, self.known) = (n, sure);
            }
            let blind = self.why == Why::Sensor;
            if set.kind != 3 || self.state == State::Off || blind {
                self.goal = cal.place(set, turn, f.est); // the label roller goes on with the label that it has begun
            }
            if set.kind == 3 && blind && !self.done {
                (self.done, self.held) = (true, false); // nobody knows how far this one is out
            }
            (self.state, self.why) = (State::Rest, Why::Fine);
        }
        if self.state != State::Dead {
            let label = if cal.label > 0 { cal.label } else { set.stroke_um };
            self.drive(f, set, i, ua, w, place, label, &mut turn, &mut o);
        }
        if !o.on {
            // it rests
            (self.iw, self.vref, self.stalled, self.amps, self.pace) = (0, 0, 0, 0, 256);
            self.tell(set, cal.place(set, turn, f.est));
        } else {
            self.tell(set, place);
        }
        (o.known, o.live, o.shift) = (self.known, self.state != State::Off, turn - f.turn);
        o
    }

    /// Where to, how fast and with what current.
    #[allow(clippy::too_many_arguments)]
    fn drive(
        &mut self,
        f: &Fast,
        set: &Set,
        i: &Input,
        ua: i32,
        w: i32,
        place: i32,
        label: i32,
        turn: &mut i32,
        o: &mut Order,
    ) {
        let (mut per, mut cap) = (1000, set.i_max_mA);
        let (mut want, go);
        match set.kind {
            0 => {
                // a wire that falls to 0 mA is no order to go to 0 mm
                if i.ua >= 3900 && (i.ua - ua).abs() < 250 {
                    let to = div(i64::from(ua - 4000) * i64::from(set.stroke_um), 16_000).clamp(0, set.stroke_um);
                    if (to - self.goal).abs() > set.again_um - 5 {
                        self.goal = to;
                    }
                }
                let err = self.goal - place;
                per = set.lead_um;
                want = (err.clamp(-60_000, 60_000) * 40).clamp(-set.speed, set.speed);
                go = err.abs() > set.again_um;
                self.arrived = if self.state == State::Go && err.abs() <= set.near_um { self.arrived + 1 } else { 0 };
                if self.arrived >= 20 && !set.hold {
                    self.state = State::Rest;
                }
            }
            2 => {
                // an order comes when start gets 24 V. After power on nothing moves: it stays shut
                let start = ua > 12_000;
                if start && !self.was {
                    self.order = if i.flip { -1 } else { 1 };
                    (self.done, self.begin, self.stalled) = (false, place, 0);
                    if self.state == State::Go {
                        self.vref = 0;
                    }
                }
                self.was = start;
                per = set.lead_um;
                want = self.order * set.speed;
                if self.order < 0 {
                    cap = set.i_shut_mA;
                } else if place - self.begin > set.lead_um {
                    cap = set.i_max_mA >> 2; // full force only to come loose, a quarter against the end of the slots
                }
                if self.state == State::Go && self.stalled > 40 {
                    // it stands: at the end of its way, or on a lead
                    let miss = set.stroke_um - place;
                    if self.order < 0 {
                        self.held = !(self.known && place < set.near_um);
                        self.done = true;
                    } else if !self.known || miss.abs() < set.near_um {
                        *turn += (miss + if miss < 0 { -(set.lead_um >> 1) } else { set.lead_um >> 1 }) / set.lead_um;
                        (self.known, self.held, self.done) = (true, true, true);
                    }
                    if self.done {
                        self.state = State::Rest;
                    }
                }
                go = self.order != 0 && !self.done;
            }
            3 => {
                // one label for each pulse at start, as long as the kept length. It is added to the place that was wanted before, so what one label misses the next one makes good
                let start = ua > 12_000;
                if start && !self.was && self.done && self.state != State::Off {
                    // with 24 V at direction it is a step only, to put the next label right
                    self.goal += if i.flip { set.again_um } else { label };
                    (self.done, self.held, self.stalled, self.arrived) = (false, true, 0, 0);
                }
                self.was = start;
                let err = self.goal - place;
                per = set.lead_um;
                want = (err.clamp(-60_000, 60_000) * 40).clamp(-set.speed, set.speed);
                self.arrived = if self.state == State::Go && err.abs() <= set.near_um { self.arrived + 1 } else { 0 };
                if self.arrived >= 20 {
                    (self.state, self.done) = (State::Rest, true);
                }
                go = !self.done;
                if self.done && *turn >= 64 {
                    *turn -= 64; // a roll never ends, 32 bits do
                    self.goal -= 64 * set.lead_um;
                }
            }
            _ => {
                let run = !set.run_wire || ua > 400;
                // 0 to 5 V set the speed, 24 V are full speed
                let level =
                    if set.run_wire && ua < 8000 { div(i64::from(set.speed) * i64::from(ua), 5000) } else { set.speed };
                want = if !run {
                    0
                } else if i.flip {
                    -level
                } else {
                    level
                };
                want = want.clamp(-set.speed, set.speed);
                go = run;
                if self.state == State::Go && !run {
                    self.state = State::Rest; // it runs out by itself
                }
            }
        }
        if self.state == State::Rest && go {
            self.state = State::Go;
            (self.vref, self.iw, self.stalled, self.arrived) = (0, 0, 0, 0);
        }
        if self.state != State::Go {
            return;
        }
        want = (want * self.pace) >> 8;
        // the speed grows and falls evenly. Near the goal it may fall faster
        let down = if matches!(set.kind, 0 | 3) && want.abs() < self.vref.abs() { 8 * set.ramp } else { set.ramp };
        self.vref = want.clamp(self.vref - down, self.vref + down);
        let wref = div(i64::from(self.vref) * 262_144, i64::from(per) * 1000);
        // current from the supply: when it gets too high, the board goes slower and keeps its force
        self.amps += (3 * (f.vd * f.id + f.vq * f.iq) / (2 * i.vm.max(4000)) - self.amps) >> 3;
        self.pace = if self.amps > set.i_in_mA { (self.pace - 4).max(32) } else { (self.pace + 1).min(256) };
        // a pump or a fan is never braked: its energy would have nowhere to go
        let lo = if set.brake || self.vref < 0 { -cap } else { 0 };
        let hi = if set.brake || self.vref >= 0 { cap } else { 0 };
        let ew = (wref - w).clamp(-60_000, 60_000);
        self.iw = (self.iw + ew * set.ki_w).clamp(lo << 8, hi << 8);
        o.iqr = ((ew * set.kp_w + self.iw) >> 8).clamp(lo, hi);
        o.on = true;
        // much current and no way
        // a twentieth of its speed, or 0.8 turns a second: below that the Hall sensors make too much noise
        let slowly = w.abs() * 20 < (set.speed * 256 / per).max(4000);
        self.stalled = if o.iqr.abs() * 10 >= cap * 8 && slowly { self.stalled + 1 } else { (self.stalled - 2).max(0) };
    }

    fn tell(&mut self, set: &Set, place: i32) {
        self.out = match set.kind {
            0 => (place * 4095 / set.stroke_um).clamp(0, 4095),
            2 | 3 => {
                i32::from(self.why == Why::Fine && self.state != State::Off && self.held) + 2 * i32::from(self.done)
            }
            _ => 0,
        };
    }
}
