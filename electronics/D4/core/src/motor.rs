//! One step motor with an encoder, driven like a servo: the current stands across the field of the rotor, so the motor cannot lose steps.
//!
//! The encoder only counts. So the motor has to learn four things each time it gets power, in about half a second:
//! 1. Is there a winding, and what is its inductance? Two short pulses of voltage.
//! 2. Which way does the encoder count, and where does the rotor stand? A field pulls the rotor, turns forth until the encoder has seen it, and
//!    back. Friction holds the rotor behind the field once on each side, so the middle is right.
//!    An axis with a brake may hang. When its brake opens, the rotor can stand anywhere, also opposite to the field, and then the load turns
//!    it to the next place where it can rest. There it must not swing on. So the field leans against every fast movement (`lean`).
//! 3. How far does the load pull the rotor away from the field? The same place with less current.
//! 4. How fast does one ampere speed up the axis? A push and a stop, three times.
//!
//! All places are counts of the encoder, all angles of the field are turns of the 50 periods of the motor.

use crate::maths::{abs, sin_cos, sqrt, within};
use crate::{CYCLE, RATE};

pub const POLES: i32 = 50;
const T: f32 = 1.0 / RATE as f32;
/// Largest part of the supply that a winding gets. The lower transistors need the rest to charge the drivers and to let us see the current.
pub const DUTY: f32 = 0.88;
/// Dead time of both drivers of a winding in a period of 40 us, from the data sheet of the EG2104L: 0.58 us each.
const DEAD: f32 = 0.029;
/// Bandwidth of the current control, rad/s.
const FAST: f32 = 7500.0;
/// Largest stiffness of the control, rad/s.
pub const STIFF: f32 = 500.0;
/// A rotor that swings faster than this in the full field is light, rad/s.
const LIGHT: f32 = 180.0;
/// Speed of the slow part of the control as a share of the stiffness.
const SLOW: f32 = 0.05;
/// Fastest target that is still believed, counts/s: 4000 turns a minute.
pub const TOP: f32 = 266_667.0;

/// How the field leans against a rotor that has just been let go, while nobody knows yet where it stands. It stands back by this share of the
/// way that the rotor goes in the time since it began to move in this direction, at most in `LEAN_TIME` s. So a heavy rotor, which swings
/// slowly, gets more of it than a light one. More than `LEAN_MOST` turns of the field would pull the wrong way.
const LEAN: f32 = 0.7;
const LEAN_TIME: f32 = 0.002;
const LEAN_MOST: f32 = 0.3;
/// Slower movements, counts/s, are left alone, or the steps of the encoder would keep a light rotor humming.
const LEAN_FROM: f32 = 1000.0;

const fn ms(t: u32) -> u32 {
    t * RATE / 1000
}

#[derive(Clone, Copy, Debug, Default)]
pub struct Sense {
    /// Current of both windings, A.
    pub a: f32,
    pub b: f32,
    /// Encoder, runs over its end.
    pub count: i32,
    /// Supply of the bridge, V.
    pub bus: f32,
    /// The brake is open, or there is none.
    pub free: bool,
}

/// What the bridges do: part of the supply on each winding, -1 to 1. `on` false: all transistors off.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Power {
    pub a: f32,
    pub b: f32,
    pub on: bool,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Trouble {
    /// No current flows: the plug is out or a wire is broken.
    NoMotor,
    /// The encoder does not count although the field turns.
    Silent,
    /// The encoder counts the wrong way.
    Backwards,
    /// The control program asked for a jump.
    Jump,
    /// The load took the rotor along, past the next place where it could rest in the field. Or the encoder of a hanging axis counts backwards.
    Slipped,
}

#[derive(Clone, Copy, Debug, PartialEq)]
enum Phase {
    Off,
    Coil,
    Catch,
    Round,
    Side,
    Settle,
    Forth,
    Back,
    Full,
    Less,
    Rest,
    Push,
    Stop,
    Run,
    Short,
}

#[derive(Clone, Copy, Debug)]
pub struct Setting {
    /// No encoder: the field turns and the rotor follows.
    pub open: bool,
    /// Largest current, A.
    pub peak: f32,
    /// Counts for one turn.
    pub counts: i32,
    /// There is a brake, so the axis may hang.
    pub brake: bool,
}

#[derive(Clone, Debug)]
pub struct Motor {
    phase: Phase,
    tick: u32,
    /// Inductance, H. 0: not measured yet.
    pub henry: f32,
    /// Angle of the field at count 0, turns.
    offset: f32,
    /// The angle is known. Stays so while the board has power and the encoder counts.
    pub known: bool,
    /// Counts/s2 for one ampere.
    pub kick: f32,
    /// Current that holds the load, A. Learned at the start, then corrected all the time.
    load: f32,
    /// Current that friction takes, A.
    rub: f32,
    // place: base + x
    base: i32,
    x: f32,
    v: f32,
    d: f32,
    // target
    last: f32,
    slope: f32,
    way: f32,
    rv: f32,
    ra: f32,
    missed: u8,
    // current control
    sum_d: f32,
    sum_q: f32,
    weak: f32,
    pub id: f32,
    pub iq: f32,
    pub volts: f32,
    // start-up
    /// The rotor moves up, and for how many periods it has done so.
    up: bool,
    flow: u32,
    begin: [f32; 2],
    seen: [f32; 2],
    from: i32,
    /// How far the rotor rests behind the field on the way back, compared with the way forth: that is friction. Sum over 20 ms.
    behind: f32,
    swing: f32,
    origin: i32,
    clock: u32,
    /// Natural frequency of the rotor in the field, rad/s. 0: not seen yet.
    swings: f32,
    /// It was measured from a known angle.
    sure: bool,
    spot: i32,
    still: u32,
    sum: u32,
    mean: f32,
    first: f32,
    round: u8,
    one: f32,
    two: f32,
    share: f32,
    reach: f32,
    rest: u32,
    pub trouble: Option<Trouble>,
}

impl Default for Motor {
    fn default() -> Self {
        Self::new()
    }
}

/// Angle of the field for a count, turns from 0 to 1, without the offset.
fn field(count: i32, counts: i32) -> f32 {
    ((count.rem_euclid(counts) * POLES) % counts) as f32 / counts as f32
}

/// What the dead time of the drivers takes from the supply, as a share of it.
fn gap(amps: f32) -> f32 {
    DEAD * within(amps * 8.0, 1.0)
}

impl Motor {
    pub const fn new() -> Self {
        Motor {
            phase: Phase::Off,
            tick: 0,
            henry: 0.0,
            offset: 0.0,
            known: false,
            kick: 1e6,
            load: 0.0,
            rub: 0.0,
            base: 0,
            x: 0.0,
            v: 0.0,
            d: 0.0,
            last: 0.0,
            slope: 0.0,
            way: 0.0,
            rv: 0.0,
            ra: 0.0,
            missed: 0,
            sum_d: 0.0,
            sum_q: 0.0,
            weak: 0.0,
            id: 0.0,
            iq: 0.0,
            volts: 0.0,
            up: false,
            flow: 0,
            begin: [0.0; 2],
            seen: [0.0; 2],
            from: 0,
            behind: 0.0,
            swing: 0.0,
            origin: 0,
            clock: 0,
            swings: 0.0,
            sure: false,
            spot: 0,
            still: 0,
            sum: 0,
            mean: 0.0,
            first: 0.0,
            round: 0,
            one: 0.0,
            two: 0.0,
            share: 0.0,
            reach: 0.0,
            rest: 0,
            trouble: None,
        }
    }

    pub fn start(&mut self, s: &Sense) {
        self.trouble = None;
        (self.sum_d, self.sum_q, self.weak, self.v, self.d) = (0.0, 0.0, 0.0, 0.0, 0.0);
        self.here(s.count);
        self.origin = s.count;
        self.spot = s.count;
        (self.clock, self.swings, self.sure, self.still) = (0, 0.0, false, 0);
        self.go(Phase::Coil);
    }

    pub fn stop(&mut self) {
        self.go(Phase::Off);
        (self.id, self.iq, self.volts) = (0.0, 0.0, 0.0);
    }

    /// Both windings shorted: the rotor turns against its own current. That holds nothing, but a load goes down slowly until its brake has shut.
    pub fn short(&mut self) {
        self.go(Phase::Short);
        self.trouble = None;
    }

    /// Follows the targets of the control program.
    pub fn running(&self) -> bool {
        self.phase == Phase::Run
    }

    /// The motor holds the axis with a field, so the brake may open.
    pub fn holds(&self) -> bool {
        !matches!(self.phase, Phase::Off | Phase::Coil | Phase::Short)
            && !(matches!(self.phase, Phase::Side | Phase::Catch) && self.tick < ms(20))
    }

    /// Place in counts.
    pub fn place(&self, set: &Setting) -> i32 {
        let x = if set.open { self.way + 0.5 * CYCLE * self.rv } else { self.x };
        self.base.wrapping_add(crate::maths::floor(x + 0.5) as i32)
    }

    /// What it has learned of the load: weight and friction, A.
    pub fn learned(&self) -> (f32, f32) {
        (self.load, self.rub)
    }

    pub fn speed(&self) -> f32 {
        self.v
    }

    /// How far the axis is behind its target, counts.
    pub fn lag(&self) -> f32 {
        self.way + 0.5 * CYCLE * self.rv - self.x
    }

    /// The next target. It is reached one cycle later. `None`: the cycle passed without one, so the last speed goes on.
    pub fn target(&mut self, to: Option<i32>) {
        if self.phase != Phase::Run {
            return;
        }
        let Some(to) = to else {
            self.missed = self.missed.saturating_add(1);
            self.ra = if self.missed > 3 { -self.rv * 25.0 } else { 0.0 };
            return;
        };
        let p = to.wrapping_sub(self.base) as f32;
        let v = (p - self.last) / CYCLE / (1.0 + self.missed as f32);
        self.missed = 0;
        if abs(v) > TOP {
            self.trouble = Some(Trouble::Jump);
            return;
        }
        // a curve through the middles between the targets: no step in the speed. Half a cycle of the speed is added in `run`, which takes the delay out
        self.way = self.last - 0.5 * CYCLE * self.slope;
        self.rv = self.slope;
        self.ra = (v - self.slope) / CYCLE;
        self.slope = v;
        self.last = p;
    }

    /// Slows down to rest by itself: the control program is gone.
    pub fn brake_down(&mut self) {
        self.missed = 200;
        self.ra = -self.rv * 25.0;
    }

    fn go(&mut self, p: Phase) {
        self.phase = p;
        self.tick = 0;
        self.mean = 0.0;
        self.sum = 0;
    }

    fn here(&mut self, count: i32) {
        self.base = count;
        (self.x, self.v) = (0.0, 0.0);
        (self.last, self.slope, self.way, self.rv, self.ra) = (0.0, 0.0, 0.0, 0.0, 0.0);
    }

    /// Place, speed and foreign force from the counts. A place inside of the width of a count is no error.
    fn watch(&mut self, count: i32, w: f32) {
        let a = self.kick * self.iq + self.d;
        self.x += self.v * T + 0.5 * a * T * T;
        self.v += a * T;
        let far = count.wrapping_sub(self.base) as f32 + 0.5 - self.x;
        let e = if abs(far) <= 0.5 {
            0.0
        } else if far > 0.0 {
            far - 0.5
        } else {
            far + 0.5
        };
        self.x += 3.0 * w * T * e;
        self.v += 3.0 * w * w * T * e;
        self.d += w * w * w * T * e;
        if abs(self.x) > 4096.0 {
            let by = self.x as i32;
            self.base = self.base.wrapping_add(by);
            self.x -= by as f32;
            self.last -= by as f32;
            self.way -= by as f32;
        }
    }

    /// Current control in a frame that turns with `angle` (turns) at `we` (rad/s of the field).
    fn current(&mut self, s: &Sense, angle: f32, we: f32, id: f32, iq: f32) -> Power {
        let (sn, cs) = sin_cos(angle);
        self.id = s.a * cs + s.b * sn;
        self.iq = s.b * cs - s.a * sn;
        let l = self.henry;
        let (kp, ki) = (l * FAST, l * FAST * FAST * 0.125);
        let (ed, eq) = (id - self.id, iq - self.iq);
        let vd = kp * ed + self.sum_d - we * l * self.iq;
        let vq = kp * eq + self.sum_q + we * l * self.id;
        let most = DUTY * s.bus;
        let size = sqrt(vd * vd + vq * vq);
        self.volts = size;
        let k = if size > most { most / size } else { 1.0 };
        // what the bridge cannot give does not pile up
        self.sum_d = within(self.sum_d + T * (ki * ed) + 0.2 * (k - 1.0) * vd, 1.3 * s.bus);
        self.sum_q = within(self.sum_q + T * (ki * eq) + 0.2 * (k - 1.0) * vq, 1.3 * s.bus);
        // current against the magnets when the supply gets short
        self.weak = (self.weak + 30.0 * T * (most - 1.5 - size)).clamp(-3.0, 0.0);
        let (sn, cs) = sin_cos(angle + we * 1.5 * T * core::f32::consts::FRAC_1_PI * 0.5);
        let (va, vb) = (k * (vd * cs - vq * sn), k * (vd * sn + vq * cs));
        let u = 1.0 / s.bus.max(10.0);
        Power { a: within(va * u + gap(s.a), DUTY + 0.02), b: within(vb * u + gap(s.b), DUTY + 0.02), on: true }
    }

    /// This cannot go on. A bridge that is off lets a load fall freely, so an axis with a brake shorts its motor until the brake has shut.
    fn refuse(&mut self, why: Trouble, s: &Sense, set: &Setting) -> Power {
        self.stop();
        if set.brake {
            self.short();
        }
        self.trouble = Some(why);
        self.shorted(s, set)
    }

    fn shorted(&self, s: &Sense, set: &Setting) -> Power {
        if set.brake { Power { a: gap(s.a), b: gap(s.b), on: true } } else { Power::default() }
    }

    /// Stiffness of the control in rad/s, its damping (2 would do for a rigid load), and the speed of the observer.
    ///
    /// One step of the encoder may not call for more than a small part of the current, or the motor hisses.
    /// What was learned in the first push is the rotor and what is firmly joined to it. A load behind a belt comes on top and may be
    /// twenty times as heavy. So a light rotor gets twice the damping that it needs, and the slow part has a tenth of the speed:
    /// then the axis stays calm with both.
    fn stiff(&self, set: &Setting) -> (f32, f32, f32) {
        let share = if self.kick < 5e4 { 0.15 } else { 0.05 }; // a heavy table takes the hissing away by itself
        let c = sqrt(share * set.peak * self.kick);
        let light = (c / (2.5 * STIFF)).min(1.0);
        let c = c.clamp(25.0, STIFF);
        (c, 2.4 + 1.6 * light, (4.5 + 1.5 * light) * c)
    }

    pub fn fast(&mut self, s: &Sense, set: &Setting) -> Power {
        let turns = POLES as f32 / set.counts as f32; // of the field for one count
        self.tick += 1;
        let t = self.tick;
        // while it looks for its place the motor may take half a second, and the channel stands 4 A for ever
        let full = if self.phase == Phase::Run { set.peak } else { set.peak.min(crate::axis::STEADY) };
        if !matches!(self.phase, Phase::Off | Phase::Coil) && !set.open {
            let w = match self.phase {
                Phase::Run | Phase::Rest => self.stiff(set).2,
                Phase::Push => (12.0 / (t as f32 * T)).min(1500.0), // a heavy axis moves slowly, and its speed drowns in the steps of the encoder
                Phase::Stop => (12.0 / self.swing).min(1500.0),
                _ if set.brake => 2500.0,
                _ if self.swings > 0.0 => 10.0 * self.swings,
                _ => 1500.0,
            }
            .clamp(100.0, 3000.0);
            if !matches!(self.phase, Phase::Run | Phase::Rest | Phase::Push | Phase::Stop) {
                self.iq = 0.0; // the field is not across the rotor yet
            }
            self.watch(s.count, w);
        }
        // from any place it is half a period to the field, and a swing never carries a rotor to the next one. Only a load that falls does
        let looks = match self.phase {
            Phase::Side | Phase::Settle | Phase::Catch | Phase::Round => true,
            Phase::Forth | Phase::Back | Phase::Full | Phase::Less => set.brake,
            _ => false,
        };
        if looks && !set.open && abs(s.count.wrapping_sub(self.from) as f32 * turns) > 1.0 {
            return self.refuse(Trouble::Slipped, s, set);
        }
        match self.phase {
            Phase::Off => Power::default(),
            Phase::Coil => self.coil(s, set),
            Phase::Short => self.shorted(s, set),
            Phase::Side | Phase::Settle if set.open => {
                if t >= ms(80) && s.free {
                    self.go(Phase::Run);
                    self.here(s.count);
                }
                self.current(s, field(self.base, set.counts), 0.0, full, 0.0)
            }
            // the brake opens. The rotor goes to where the field and the load let it rest
            Phase::Catch => {
                let lean = self.lean(s.count, turns, set);
                if !s.free {
                    self.tick = t.min(ms(25)); // the brake is still shut
                    self.still = 0;
                } else if self.rests(ms(30)) {
                    self.go(Phase::Round);
                    (self.from, self.still) = (s.count, 0);
                }
                self.current(s, -0.25 - lean, 0.0, full, 0.0)
            }
            // a quarter of a period further, so that the rotor cannot rest opposite to the field
            Phase::Round => {
                let lean = self.lean(s.count, turns, set);
                let to = 0.25 * (t as f32 / ms(40) as f32 - 1.0).min(0.0);
                if self.rests(ms(50)) {
                    self.from = s.count;
                    self.behind = 0.0;
                    self.go(Phase::Forth);
                }
                self.current(s, to - lean, 0.0, full, 0.0)
            }
            // from the side to the start, so that the rotor cannot rest opposite to the field
            Phase::Side => {
                let calm = self.calm(s.count, turns);
                if !s.free {
                    self.tick = t.min(ms(25)); // the brake is still shut
                    self.still = 0;
                } else if self.rests(ms(30)) {
                    self.go(Phase::Settle);
                    self.from = s.count;
                    (self.origin, self.clock, self.still) = (s.count, 0, 0);
                }
                self.current(s, -0.25 - calm, 0.0, full, 0.0)
            }
            Phase::Settle => {
                let calm = self.calm(s.count, turns);
                // the way from here says nothing about the wires: a rotor that friction held opposite to the side comes from the front
                if self.rests(ms(10)) {
                    self.from = s.count;
                    self.behind = 0.0;
                    self.go(Phase::Forth);
                }
                self.current(s, -calm, 0.0, full, 0.0)
            }
            Phase::Forth => {
                self.swing = (t as f32 / ms(200) as f32).min(1.0);
                let n = s.count.wrapping_sub(self.from) as f32 * turns;
                let lean = self.lean(s.count, turns, set);
                if self.swing > 0.1 && self.swing <= 0.2 {
                    self.behind -= n / ms(20) as f32;
                }
                if n > 0.3 {
                    self.go(Phase::Back);
                } else if n < -0.12 || t >= ms(300) {
                    return self.refuse(if n < -0.12 { Trouble::Backwards } else { Trouble::Silent }, s, set);
                }
                self.current(s, self.swing - lean, 0.0, full, 0.0)
            }
            Phase::Back | Phase::Full | Phase::Less => {
                let (phase, i) = (self.phase, if self.phase == Phase::Less { 0.7 * full } else { full });
                let u = if phase == Phase::Back { (self.swing - t as f32 / ms(200) as f32).max(0.0) } else { 0.0 };
                let place = s.count.wrapping_sub(self.from) as f32;
                let lean = self.lean(s.count, turns, set);
                if phase == Phase::Back {
                    if u > 0.1 && u <= 0.2 {
                        self.behind += place * turns / ms(20) as f32;
                    }
                    if u == 0.0 {
                        self.go(Phase::Full);
                    }
                } else {
                    if self.sum > 0 || self.rests(ms(10)) {
                        self.sum += 1;
                        self.mean += place;
                    }
                    if self.sum as f32 * T >= (3.0 / self.swings.max(1.0)).clamp(0.02, 0.09) {
                        let mean = self.mean / self.sum as f32 + 0.5;
                        if phase == Phase::Full {
                            self.first = mean;
                            self.go(Phase::Less);
                        } else {
                            // sin(e + d) = sin(e) / 0.7: the angle e by which the load pulls the rotor out of the full field
                            let d = within((mean - self.first) * turns, 0.12);
                            let (sn, cs) = sin_cos(d);
                            let r = sn / (1.0 / 0.7 - cs);
                            let e = r / (1.0 + 0.28 * r * r) * core::f32::consts::FRAC_1_PI * 0.5;
                            // the middle between the place reached from behind and the place reached from the front
                            let middle = 0.5 * (self.first + 0.5);
                            self.offset = e - (field(self.from, set.counts) + middle * turns);
                            self.load = -full * sin_cos(e).0;
                            self.known = true;
                            self.kick = 0.0;
                            self.round = 0;
                            self.push(s);
                        }
                    }
                }
                self.current(s, u - lean, 0.0, i, 0.0)
            }
            Phase::Rest => {
                self.calm(s.count, turns);
                if t >= ms(30) && self.still >= ms(15) || t >= ms(150) {
                    if self.round < 3 {
                        self.push(s);
                    } else {
                        self.here(s.count);
                        self.d = -self.load * self.kick;
                        self.go(Phase::Run);
                    }
                }
                let (c, damp, _) = self.stiff(set);
                self.torque(s, set, turns, self.load - (damp * c * self.v + c * c * self.x) / self.kick)
            }
            Phase::Push | Phase::Stop => self.kicking(s, set, turns),
            Phase::Run if set.open => {
                self.advance();
                self.rest = if abs(self.rv) > 1.0 { 0 } else { self.rest.saturating_add(1) };
                let i = if self.rest > ms(300) { 0.6 * full } else { full };
                let at = self.way + 0.5 * CYCLE * self.rv;
                let we = self.rv * turns * core::f32::consts::TAU;
                self.current(s, field(self.base, set.counts) + at * turns, we, i, 0.0)
            }
            Phase::Run => {
                self.advance();
                let (c, damp, _) = self.stiff(set);
                let (e, ev) = (self.lag(), self.rv + 0.5 * CYCLE * self.ra - self.v);
                let a = self.ra + damp * c * ev + c * c * e;
                let way = within(0.01 * self.rv, 1.0);
                let ask = a / self.kick + self.load + self.rub * way;
                let most = sqrt(full * full - self.weak * self.weak);
                if abs(ask) < most || ask * e < 0.0 {
                    // half of it goes to the weight, half to the friction. Forth and back sort out which is which
                    let more = T * SLOW * c * c * c * e / self.kick;
                    self.load = within(self.load + more * (1.0 - 0.5 * abs(way)), full);
                    self.rub = (self.rub + 0.5 * more * way).clamp(0.0, full);
                }
                self.torque(s, set, turns, ask)
            }
        }
    }

    fn advance(&mut self) {
        self.way += self.rv * T + 0.5 * self.ra * T * T;
        self.rv += self.ra * T;
    }

    /// Current across the rotor, as much as current and supply allow.
    fn torque(&mut self, s: &Sense, set: &Setting, turns: f32, iq: f32) -> Power {
        let id = self.weak.max(-0.9 * set.peak);
        let most = sqrt(set.peak * set.peak - id * id);
        let we = self.v * turns * core::f32::consts::TAU;
        let angle = field(self.base, set.counts) + self.x * turns + self.offset;
        self.current(s, angle, we, id, within(iq, most))
    }

    /// Voltage on both windings for 0.16 ms, then the same the other way: the current that grows shows the inductance.
    fn coil(&mut self, s: &Sense, set: &Setting) -> Power {
        const N: u32 = 4;
        let u = 0.25;
        match self.tick {
            1 => self.begin = [s.a, s.b],
            n if n == N + 2 => {
                self.seen = [abs(s.a - self.begin[0]), abs(s.b - self.begin[1])];
            }
            n if n >= ms(2) => {
                let push = (u - DEAD) * s.bus * (N as f32 * T);
                if self.seen[0].min(self.seen[1]) < 0.02 {
                    self.trouble = Some(Trouble::NoMotor);
                    self.stop();
                    return Power::default();
                }
                self.henry = (push / (0.5 * (self.seen[0] + self.seen[1]))).clamp(2e-4, 3e-2);
                (self.sum_d, self.sum_q, self.weak) = (0.0, 0.0, 0.0);
                if self.known && !set.open {
                    self.here(s.count);
                    self.d = -self.load * self.kick;
                    self.go(Phase::Run);
                } else {
                    self.from = s.count;
                    if set.brake && !set.open {
                        // all axes with a brake swing fast. The simulation catches them with ten times the inertia too
                        (self.x, self.d, self.flow, self.swings) = (0.5, 0.0, 0, 2.0 * LIGHT);
                        self.go(Phase::Catch);
                    } else {
                        self.go(Phase::Side);
                    }
                }
            }
            _ => {}
        }
        let v = if self.tick <= N {
            u
        } else if self.tick <= 2 * N {
            -u
        } else {
            0.0
        };
        Power { a: v, b: v, on: true }
    }

    /// Turns the field a little against the movement: that takes the swing out of a heavy rotor.
    ///
    /// How fast it swings shows in the time for six counts. From rest at a quarter of a period beside the field the angle grows with
    /// w2 t2 / 2, so the way from 2 to 8 counts of 80 takes 0.56 / w. Before that the angle is not known, and the fastest six counts give
    /// a rough value. A light rotor comes to rest by its friction. For it the encoder would answer too late and keep it swinging.
    fn calm(&mut self, count: i32, turns: f32) -> f32 {
        let gone = count.wrapping_sub(self.origin).unsigned_abs();
        self.clock = if gone < 2 { 0 } else { self.clock + 1 };
        if gone >= 8 {
            let w = RATE as f32 / self.clock as f32;
            if self.phase == Phase::Side {
                self.swings = self.swings.max((0.3 * w).clamp(10.0, 2000.0));
            } else if self.phase == Phase::Settle && !self.sure {
                self.swings = (0.56 * w).clamp(10.0, 2000.0);
                self.sure = true;
            }
            (self.origin, self.clock) = (count, 0);
        }
        if count.wrapping_sub(self.spot).unsigned_abs() > 1 {
            self.spot = count;
            self.still = 0;
        } else {
            self.still += 1;
        }
        if self.swings == 0.0 || self.swings > LIGHT { 0.0 } else { within(1.4 * self.v * turns / self.swings, 0.12) }
    }

    /// How far the field has to stand back from its place against the movement of the rotor, turns.
    ///
    /// A rotor that stood opposite to the field arrives at its place with the work of the field and of the load. Without `lean` only friction
    /// takes that out, and a heavy load goes on to the next place, and the next.
    fn lean(&mut self, count: i32, turns: f32, set: &Setting) -> f32 {
        let calm = self.calm(count, turns);
        if !set.brake {
            return calm;
        }
        let up = self.v > 0.0;
        self.flow = if up == self.up { self.flow + 1 } else { 0 };
        self.up = up;
        let fast = self.v - within(self.v, LEAN_FROM);
        within(LEAN * (self.flow as f32 * T).min(LEAN_TIME) * fast * turns, LEAN_MOST)
    }

    /// The rotor has come to rest, or it never will.
    fn rests(&self, from: u32) -> bool {
        // 40 ms: a heavy load behind a belt goes on swinging slowly while the rotor hardly moves
        self.tick >= from && self.still >= ms(40).max((2.0 * RATE as f32 / self.swings.max(1.0)).min(1e6) as u32)
            || self.tick >= from + ms(400)
    }

    fn push(&mut self, s: &Sense) {
        self.here(s.count);
        self.x = 0.5;
        self.d = -self.load * self.kick;
        self.from = s.count;
        (self.one, self.two) = (0.0, 0.0);
        self.go(Phase::Push);
    }

    /// Push until 16 counts have passed, then the same current backwards until the axis rests.
    ///
    /// Until it rests its speed is b A - f t, where A is the current summed over the time and f comes from friction and weight.
    /// At rest that is zero, which gives f. The way of the push is b B - f t2/2, where B is A summed over the time, which gives b.
    fn kicking(&mut self, s: &Sense, set: &Setting, turns: f32) -> Power {
        let way = if self.round == 1 { -1.0 } else { 1.0 };
        let i = way * 0.95 * set.peak;
        let gone = way * s.count.wrapping_sub(self.from) as f32;
        self.one += T * way * self.iq;
        if self.phase == Phase::Push {
            self.two += T * self.one;
            if gone >= 16.0 || self.tick >= ms(100) {
                self.reach = gone - 0.5;
                self.swing = self.tick as f32 * T;
                self.go(Phase::Stop);
            }
            return self.torque(s, set, turns, i);
        }
        if way * self.v <= 0.0 || self.tick >= ms(100) {
            let (t1, t2) = (self.swing, self.swing + self.tick as f32 * T);
            let under = self.two - 0.5 * self.one * t1 * t1 / t2;
            let b = if self.reach >= 3.0 && under > 0.0 { (self.reach / under).clamp(3e3, 3e7) } else { 1e5 };
            // the first push only serves to see the speed better in the next two
            self.share = if self.round == 1 { b } else { 0.5 * (self.share + b) };
            self.kick = if self.round == 0 { b } else { self.share };
            // friction and weight in A. Upwards they add, downwards they do not
            let f = self.one / t2;
            match self.round {
                1 => self.first = f,
                2 => {
                    self.load = within(0.5 * (f - self.first), set.peak);
                    // a load behind a belt pushes back like a spring, and that is no friction. The slow turn of the field knows better
                    let slow = set.peak * sin_cos(self.behind.clamp(0.0, 0.4) * 0.5).0;
                    self.rub =
                        if self.swings > LIGHT { slow } else { 0.5 * (f + self.first) }.clamp(0.0, 0.7 * set.peak);
                }
                _ => {}
            }
            self.round += 1;
            let v = self.v;
            self.here(s.count);
            (self.v, self.still) = (v, 0);
            self.go(Phase::Rest);
        }
        self.torque(s, set, turns, -i)
    }
}
