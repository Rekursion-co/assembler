//! One step motor with an encoder, driven like a servo: the current stands across the field of the rotor, so the motor cannot lose steps.
//!
//! The encoder only counts. So the motor has to learn four things each time it gets power, in one to two seconds:
//! 1. Is there a winding, and what is its inductance? Two short pulses of voltage.
//! 2. Which way does the encoder count, and where does the rotor stand? A field pulls the rotor, turns forth until the encoder has seen it, and
//!    back. Friction holds the rotor behind the field once on each side, so the middle is right.
//!    An axis with a brake may hang, so its brake opens only when the encoder is proved (`prove`). A shut brake leaves the rotor a little
//!    play. The motor pushes shortly at eight angles of the field, again and again, and the encoder has to count forth at one half of them
//!    and back at the other. This also shows the angle of the rotor. When the brake opens, the field already stands where the rotor is, and
//!    leans against every fast movement (`lean`).
//! 3. How far does the load pull the rotor away from the field? The same place with less current.
//! 4. How fast does one ampere speed up the axis? A push and a stop, three times.
//!
//! All places are counts of the encoder, all angles of the field are turns of the 50 periods of the motor.

use crate::maths::{abs, atan2, sin_cos, sqrt, within, wrap};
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

/// What protects the load and the board. The same numbers stand in ../../guards.csv, from where the simulation takes them. So a test can take
/// one away and see that this is noticed. No object of the network reaches them.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Guards {
    /// Counts by which a push has to move the rotor inside of the play of its shut brake before the brake may open. 0: it opens without that.
    /// Less than 2 proves nothing: an encoder with one dead signal goes one forth and back.
    pub proof: f32,
    /// Periods that the rotor may go away from the field, or ahead of it, before the encoder is taken for one that counts backwards.
    pub astray: f32,
    /// Above 0: the drive learns in peace. A stop after a push has a shortest time, an axis that hums first gets softer, and the current that holds
    /// it then corrects the weight that it has learned.
    pub calm: f32,
    /// Ripple of the current, as a share of the largest current, above which the control gets softer.
    pub hum: f32,
    /// Supply at which a motor gives back 80 W at most, V. Above that it is less.
    pub soft: f32,
    /// Largest current across the rotor, A. The channel carries it for one second.
    pub most: f32,
    /// Pushes that have to move the rotor the right way, one after the other, once its angle is known. Then the brake opens.
    pub sure: f32,
}

pub const GUARDS: Guards = Guards { proof: 2.0, astray: 0.25, calm: 1.0, hum: 0.25, soft: 50.0, most: 5.6, sure: 6.0 };

/// Angles of the field at which the proof pushes. Every eight pushes use each angle once, in an order from the dice.
const PUSHES: usize = 8;
/// In a push the current grows for so long to its full value, stays there, and then the rotor may fall back until it has been at rest for
/// `CALM`, at most until `LAST`.
const GROWS: u32 = ms(8);
const STAYS: u32 = ms(6);
const FALLS: u32 = ms(6);
const CALM: u32 = ms(4);
const LAST: u32 = ms(30);
/// These pushes are short, so they may take more than the set current: a sheet gives the torque of a motor with its rated current in both
/// windings, which is 1.41 times the rated current across the rotor. That moves an axis with much friction too.
const HARDER: f32 = 1.4;
/// Every push that moves the rotor is an arrow in the direction of the field, turned round if the rotor went back. The arrows of the own motor
/// point to one side, those of a foreign one anywhere. The square of their sum over the sum of their squares stays below 9 by chance, but
/// for 1 of some thousand proofs in which another motor moves this encoder at the same moment. `Guards::sure` takes care of these.
const CLEAR: f32 = 9.0;
/// Not before so many arrows, and no more pushes than this.
const ARROWS: u8 = 8;
const TRIES: u8 = 56;
/// Without a single arrow it ends here: no encoder counts, and a brake that slips shall not let the load down push by push.
const NOTHING: u8 = 16;
/// A stop after a learning push lasts at least this share of the time of the push, or a springy belt looks like a light load.
const STOP: f32 = 0.4;
/// It lasts until the axis rests, at most so many times as long as the push. A weight of more than half the torque of
/// the motor speeds up a push downwards and slows down its stop, so the stop takes three times as long.
const STOPS: f32 = 4.0;
/// With a weight above this share of the current, the stop ends as soon as the rotor turns round.
const HANGS: f32 = 0.2;
/// A brake that slips lets the rotor go this far, periods. Then it is no brake.
const SLIPS: f32 = 0.75;
/// The rotor has to go along when the field turns further than the place where it was first seen to move, periods.
const FURTHER: f32 = 0.2;
const FOLLOWS: f32 = 0.05;
/// An axis that one ampere speeds up by less, counts/s2, is a heavy table.
const HEAVY: f32 = 5e4;
/// Softest control of an axis that hums, and the time in which it gets there, s.
const SOFTEST: f32 = 0.38;
const SOFTER: f32 = 0.05;
/// A hum lasts. One swing after a move does not count.
const LOUD: u32 = ms(100);
/// While it learns, a push is no hum, ms.
const CALMS: u32 = ms(12);
/// What one motor may give back to the supply at `soft`, and `RISES` V higher, W. Four times the smaller figure is less than the braking
/// resistor takes. Below `soft` it is more, in the same measure.
const GIVES: f32 = 80.0;
const GIVES_LEAST: f32 = 15.0;
const RISES: f32 = 5.0;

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
    /// No other motor of this board proves its encoder now. So two encoders in the wrong plugs do not pass for each other.
    pub turn: bool,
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
    /// The encoder does not count although the field turns, or it counts something else.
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
    Wait,
    Prove,
    Catch,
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
    Grab,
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
    /// Supply in the period before.
    bus: f32,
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
    rest: u32,
    // sums for the fit of push and stop: the upper half of a table of 4 x 4, and its right side
    sums: [f32; 10],
    side: [f32; 4],
    // proof of the encoder
    pub guards: Guards,
    /// Eighths of a turn of the field in the order of the next pushes, and how many pushes are done.
    order: [u8; PUSHES],
    done: u8,
    /// Place at the start of the push, and whether it is over. Then: the last count, and since when it has not changed.
    stood: Option<f32>,
    over: bool,
    seen_at: i32,
    quiet: u32,
    /// Current at which the last push moved the rotor, below 0 if it went back. 0: it did not move.
    moved: f32,
    /// Sum of the arrows, sum of their squares, their number.
    arrow: [f32; 2],
    squares: f32,
    arrows: u8,
    /// More arrows forth than back.
    forth: i8,
    /// Angle of the rotor at the start of the proof, once the arrows show it. Then: right pushes in a row, and the way of the next one.
    rotor: Option<f32>,
    right: u8,
    toward: f32,
    /// Pushes after which the rotor fell back: angle of the field seen from its place at the start of the proof, and current.
    fell: [(f32, f32); PUSHES],
    /// Angle of the field in which the rotor stood when its brake opened, turns.
    zero: f32,
    /// How far the field stands ahead of it, so that the current already carries the weight.
    ahead: f32,
    /// Numbers that differ from board to board and from start to start.
    pub dice: u32,
    /// Swing of the field and place of the rotor when it was first seen to go along.
    took: Option<(f32, f32)>,
    /// Place of the rotor when it was found that its encoder counts backwards, periods.
    mark: f32,
    // hum: softness, mean current of 3 ms and of 33 ms, square of what is above it, and since when it is too much
    ease: f32,
    mid: f32,
    slow: f32,
    hum: f32,
    loud: u32,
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
            bus: 50.0,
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
            rest: 0,
            sums: [0.0; 10],
            side: [0.0; 4],
            guards: GUARDS,
            order: [0; PUSHES],
            done: 0,
            stood: None,
            over: false,
            seen_at: 0,
            quiet: 0,
            moved: 0.0,
            arrow: [0.0; 2],
            squares: 0.0,
            arrows: 0,
            forth: 0,
            rotor: None,
            right: 0,
            toward: 1.0,
            fell: [(0.0, 0.0); PUSHES],
            zero: 0.0,
            ahead: 0.0,
            dice: 1,
            took: None,
            mark: 0.0,
            ease: 1.0,
            mid: 0.0,
            slow: 0.0,
            hum: 0.0,
            loud: 0,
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
        (self.ease, self.zero, self.ahead) = (1.0, 0.0, 0.0);
        // the noise of the converters, so that two boards do not go in step
        self.dice = (self.dice ^ s.bus.to_bits() ^ s.a.to_bits().rotate_left(11)).wrapping_mul(0x9E37_79B1);
        self.go(Phase::Coil);
    }

    pub fn stop(&mut self) {
        self.go(Phase::Off);
        (self.id, self.iq, self.volts) = (0.0, 0.0, 0.0);
    }

    /// Both windings shorted: the rotor turns against its own current. That holds nothing, but a load goes down slowly until its brake has shut.
    /// A rotor that the field holds although its encoder counts backwards stays in the field.
    pub fn short(&mut self) {
        if self.phase != Phase::Grab {
            self.go(Phase::Short);
        }
        self.trouble = None;
    }

    /// Follows the targets of the control program.
    pub fn running(&self) -> bool {
        self.phase == Phase::Run
    }

    /// The motor holds the axis with a field, so the brake may open.
    pub fn holds(&self) -> bool {
        !matches!(self.phase, Phase::Off | Phase::Coil | Phase::Wait | Phase::Prove | Phase::Short | Phase::Grab)
            && !(matches!(self.phase, Phase::Side | Phase::Catch) && self.tick < ms(20))
    }

    /// The shut brake still holds the axis while the motor waits for the proof of its encoder, or has it: (waits, has it).
    pub fn proving(&self) -> (bool, bool) {
        (self.phase == Phase::Wait, self.phase == Phase::Prove)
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

    /// The encoder counts backwards, so the rotor stood opposite to the field, and it is `n` periods on the other side of where it seems to be.
    /// The field goes there and holds it until the brake has shut.
    fn grab(&mut self, s: &Sense, n: f32, full: f32) -> Power {
        self.go(Phase::Grab);
        self.trouble = Some(Trouble::Backwards);
        self.mark = n;
        self.current(s, self.zero + 0.5 - n, 0.0, full, 0.0)
    }

    /// Starts the proof of the encoder. Only the simulation of chance calls this from outside.
    pub fn look(&mut self, s: &Sense) {
        self.go(Phase::Prove);
        self.from = s.count;
        (self.sum_d, self.sum_q) = (0.0, 0.0);
        (self.done, self.stood, self.over) = (0, None, false);
        self.forget();
        self.fell = [(0.0, 0.0); PUSHES];
        self.shuffle();
    }

    fn forget(&mut self) {
        (self.arrow, self.squares, self.arrows, self.forth, self.rotor) = ([0.0; 2], 0.0, 0, 0, None);
    }

    fn roll(&mut self, sides: usize) -> usize {
        self.dice = self.dice.wrapping_mul(1_103_515_245).wrapping_add(12_345);
        (self.dice >> 16) as usize % sides
    }

    /// The next eight pushes come in another order.
    fn shuffle(&mut self) {
        self.order = core::array::from_fn(|k| k as u8);
        for k in (1..PUSHES).rev() {
            let other = self.roll(k + 1);
            self.order.swap(k, other);
        }
    }

    /// The brake is shut and stays shut until this has passed. It leaves the rotor a little play.
    ///
    /// The field stands at one of eight angles and the current grows until the counts move by two. Then it is gone at once, so a brake that slips
    /// lets a load down by a hair only. The rotor goes forth where the field is ahead of it and back where the field is behind. So the sum of all
    /// pushes shows where the rotor stands. A plug that is out, a broken wire, two wires that touch or a dead encoder give no count, or one forth
    /// and back. An encoder of a motor that is not in its own proof stands still. One that is in its proof too moves without any order. It passes
    /// the sum once in a while (`CLEAR`), but then every single push has to go where the field pulls, too.
    /// What this cannot see is whether the encoder counts backwards: that looks like a rotor half a period further.
    fn prove(&mut self, s: &Sense, set: &Setting, full: f32, turns: f32) -> Power {
        let hard = (HARDER * set.peak).min(self.guards.most);
        let x = s.count.wrapping_sub(self.from) as f32;
        if abs(x) * turns > SLIPS {
            return self.refuse(Trouble::Slipped, s, set);
        }
        let stood = *self.stood.get_or_insert(x);
        let at = match self.rotor {
            Some(r) => r + stood * turns + 0.25 * self.toward, // where the field pulls most
            None => self.order[self.done as usize % PUSHES] as f32 / PUSHES as f32,
        };
        let mut i = 0.0;
        if !self.over {
            i = hard * (self.tick as f32 / GROWS as f32).min(1.0);
            let went = abs(x - stood) >= self.guards.proof;
            if went || self.tick >= GROWS + STAYS {
                self.moved = if !went {
                    0.0
                } else if x > stood {
                    i
                } else {
                    -i
                };
                (self.over, self.tick, i) = (true, 0, 0.0);
                (self.seen_at, self.quiet) = (s.count, 0);
            }
        } else {
            self.quiet = if s.count == self.seen_at { self.quiet + 1 } else { 0 };
            self.seen_at = s.count;
            if self.tick >= FALLS && self.quiet >= CALM || self.tick >= LAST {
                let back = abs(x - stood) < 1.5;
                self.arrow(at - stood * turns, hard, back);
                (self.over, self.stood, self.tick) = (false, None, 0);
                self.done += 1;
                if self.rotor.is_some() {
                    if self.moved * self.toward < 0.0 {
                        self.forget(); // wrong way
                    } else if self.moved != 0.0 {
                        self.right += 1;
                    }
                    // a weight brings the rotor back. Without one it stays at this end of its play
                    if !back || self.moved == 0.0 {
                        self.toward = -self.toward;
                    }
                }
                let [c, d] = self.arrow;
                if self.rotor.is_none() && self.arrows >= ARROWS && c * c + d * d >= CLEAR * self.squares {
                    self.rotor = Some(atan2(d, c) - 0.25);
                    (self.right, self.toward) = (0, if self.forth >= 0 { 1.0 } else { -1.0 });
                }
                if let Some(rotor) = self.rotor.filter(|_| self.right as f32 >= self.guards.sure) {
                    self.ahead = self.weight(rotor, full);
                    self.zero = wrap(rotor + x * turns);
                    return self.proved(s, set, full, turns);
                }
                if self.done >= TRIES || self.done == NOTHING && self.arrows == 0 && self.rotor.is_none() {
                    return self.refuse(Trouble::Silent, s, set);
                }
                if self.done as usize % PUSHES == 0 {
                    self.shuffle();
                }
            }
        }
        self.current(s, at, 0.0, i, 0.0)
    }

    /// Adds the push that is over. The less current it took, the more it counts, up to three times.
    fn arrow(&mut self, at: f32, hard: f32, back: bool) {
        if self.moved == 0.0 {
            return;
        }
        let long = (hard / abs(self.moved)).min(3.0);
        let way = if self.moved > 0.0 { long } else { -long };
        if self.rotor.is_none() {
            let (sn, cs) = sin_cos(at);
            self.arrow = [self.arrow[0] + way * cs, self.arrow[1] + way * sn];
            self.squares += long * long;
            self.arrows += 1;
            self.forth += if way > 0.0 { 1 } else { -1 };
        }
        if back {
            // the ones with the least current stay
            let weakest = |f: &(f32, f32)| if f.1 == 0.0 { f32::MAX } else { abs(f.1) };
            let mut worst = 0;
            for k in 1..PUSHES {
                if weakest(&self.fell[k]) > weakest(&self.fell[worst]) {
                    worst = k;
                }
            }
            if abs(self.moved) < weakest(&self.fell[worst]) {
                self.fell[worst] = (at, self.moved);
            }
        }
    }

    /// How far the field has to stand ahead of the rotor to carry the weight, turns. A weight shows where the rotor falls back after a push.
    fn weight(&self, rotor: f32, full: f32) -> f32 {
        let (mut least, mut way) = (f32::MAX, 0.0);
        for &(at, amps) in self.fell.iter().filter(|f| f.1 != 0.0) {
            let takes = abs(amps * sin_cos(at - rotor).0);
            if takes < least {
                (least, way) = (takes, if amps > 0.0 { 1.0 } else { -1.0 });
            }
        }
        let r = (least / full).min(0.7);
        // the push had to overcome friction and inertia too, so half of it counts
        0.5 * way * (r + r * r * r / 6.0) * core::f32::consts::FRAC_1_PI * 0.5
    }

    /// The encoder is proved and the rotor stands at `zero`. The brake may open.
    fn proved(&mut self, s: &Sense, set: &Setting, full: f32, turns: f32) -> Power {
        (self.sum_d, self.sum_q) = (0.0, 0.0);
        self.here(s.count);
        // counts that were lost since the last time show here: then it learns its angle again
        if self.known && abs(wrap(self.zero - self.offset - field(s.count, set.counts))) < 0.2 {
            self.d = -self.load * self.kick;
            self.go(Phase::Run);
            return self.torque(s, set, turns, self.load);
        }
        self.known = false;
        self.from = s.count;
        // all axes with a brake swing fast. The simulation catches them with ten times the inertia too
        (self.x, self.d, self.flow, self.swings, self.still) = (0.5, 0.0, 0, 2.0 * LIGHT, 0);
        self.go(Phase::Catch);
        self.current(s, self.zero + self.ahead, 0.0, full, 0.0)
    }

    fn shorted(&self, s: &Sense, set: &Setting) -> Power {
        if set.brake { Power { a: gap(s.a), b: gap(s.b), on: true } } else { Power::default() }
    }

    /// Stiffness of the control in rad/s, its damping (2 would do for a rigid load), and the speed of the observer.
    ///
    /// One step of the encoder may not call for more than a small part of the current, or the motor hisses.
    /// What was learned in the first push is the rotor and what is firmly joined to it. A load behind a belt comes on top and may be
    /// twenty times as heavy. So a light rotor gets twice the damping that it needs, and the slow part has a tenth of the speed:
    /// then the axis stays calm with both. If it hums all the same, `ease` makes it softer.
    fn stiff(&self, set: &Setting) -> (f32, f32, f32) {
        let share = if self.kick < HEAVY { 0.15 } else { 0.05 }; // a heavy table takes the hissing away by itself
        let c = sqrt(share * set.peak * self.kick);
        let light = (c / (2.5 * STIFF)).min(1.0);
        let c = c.clamp(25.0, STIFF) * self.ease;
        (c, 2.4 + 1.6 * light, (4.5 + 1.5 * light) * c)
    }

    pub fn fast(&mut self, s: &Sense, set: &Setting) -> Power {
        let turns = POLES as f32 / set.counts as f32; // of the field for one count
        self.tick += 1;
        let t = self.tick;
        // while it looks for its place the motor may take half a second, and the channel stands 4 A for ever
        let full = if self.phase == Phase::Run { set.peak } else { set.peak.min(crate::axis::STEADY) };
        if !matches!(self.phase, Phase::Off | Phase::Coil | Phase::Wait | Phase::Prove | Phase::Grab) && !set.open {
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
            Phase::Side | Phase::Settle | Phase::Catch => true,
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
            Phase::Wait => {
                if s.turn {
                    self.look(s);
                }
                self.shorted(s, set)
            }
            Phase::Prove => self.prove(s, set, full, turns),
            Phase::Grab => {
                let n = s.count.wrapping_sub(self.from) as f32 * turns;
                if abs(n - self.mark) > 0.5 {
                    self.go(Phase::Short);
                    return self.shorted(s, set);
                }
                self.current(s, self.zero + 0.5 - self.mark, 0.0, full, 0.0)
            }
            Phase::Side | Phase::Settle if set.open => {
                if t >= ms(80) && s.free {
                    self.go(Phase::Run);
                    self.here(s.count);
                }
                self.current(s, field(self.base, set.counts), 0.0, full, 0.0)
            }
            // the brake opens. The field already stands where the rotor is, so only the load moves it a little
            Phase::Catch => {
                let n = s.count.wrapping_sub(self.from) as f32 * turns;
                if abs(n) > self.guards.astray {
                    return self.grab(s, n, full);
                }
                let lean = self.lean(s.count, turns, set);
                if !s.free {
                    self.tick = t.min(ms(25)); // the brake is still shut
                    self.still = 0;
                } else if self.rests(ms(30)) {
                    self.from = s.count;
                    self.behind = 0.0;
                    self.go(Phase::Forth);
                }
                self.current(s, self.zero + self.ahead - lean, 0.0, full, 0.0)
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
                    self.behind -= (n - self.ahead) / ms(20) as f32;
                }
                if set.brake {
                    // the proof cannot tell an encoder that counts backwards from a rotor that stands opposite to the field. Such a rotor
                    // jumps ahead of the field, or it goes back while the field goes on
                    if n - self.swing > self.guards.astray || n < -0.12 {
                        return self.grab(s, n, full);
                    }
                    match self.took {
                        None if n > 0.3 => self.took = Some((self.swing, n)),
                        None if t >= ms(300) => return self.refuse(Trouble::Silent, s, set),
                        Some((swing, place)) if self.swing >= (swing + FURTHER).min(1.0) => {
                            if n - place < FOLLOWS && swing < 0.9 {
                                return self.grab(s, n, full);
                            }
                            self.go(Phase::Back);
                        }
                        _ => {}
                    }
                } else if n > 0.3 {
                    self.go(Phase::Back);
                } else if n < -0.12 || t >= ms(300) {
                    return self.refuse(if n < -0.12 { Trouble::Backwards } else { Trouble::Silent }, s, set);
                }
                self.current(s, self.zero + self.ahead + self.swing - lean, 0.0, full, 0.0)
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
                            self.offset = e + self.zero - (field(self.from, set.counts) + middle * turns);
                            self.load = -full * sin_cos(e).0;
                            self.known = true;
                            self.kick = 0.0;
                            self.round = 0;
                            self.push(s);
                        }
                    }
                }
                self.current(s, self.zero + u - lean, 0.0, i, 0.0)
            }
            Phase::Rest => {
                self.calm(s.count, turns);
                // a push that starts while the axis still hums would see a weight that is not there
                let calm = self.loud == 0 || self.guards.calm <= 0.0;
                if t >= ms(30) && self.still >= ms(15) || t >= ms(150) && calm || t >= ms(400) {
                    if self.round < 3 {
                        self.push(s);
                    } else {
                        // the axis stands, so the current that holds it now is the weight, but for the friction. A push on a springy belt can tell
                        // something else
                        if self.guards.calm > 0.0 {
                            let holds = if self.still >= ms(15) { self.mid } else { self.slow };
                            self.load = holds + within(self.load - holds, self.rub);
                        }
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
                    // a control that was made softer (`ease`) still learns the load as fast as before
                    let more = T * SLOW * c * c * c * e / (self.kick * self.ease * self.ease);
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
        if matches!(self.phase, Phase::Run | Phase::Rest) {
            self.listen(set);
        }
        let mut iq = iq;
        // four heavy axes that brake together can lift the supply by 5 V in one period, before the braking resistor takes their work. What is
        // measured now acts one period later, so it looks one period ahead
        let soon = 2.0 * s.bus - self.bus;
        self.bus = s.bus;
        if iq * self.v < 0.0 {
            let most = (GIVES + (GIVES_LEAST - GIVES) / RISES * (soon - self.guards.soft)).max(GIVES_LEAST);
            iq = within(iq, most / self.volts.max(5.0));
        }
        let id = self.weak.max(-0.9 * set.peak);
        let most = sqrt(set.peak * set.peak - id * id);
        let we = self.v * turns * core::f32::consts::TAU;
        let angle = field(self.base, set.counts) + self.x * turns + self.offset;
        self.current(s, angle, we, id, within(iq, most))
    }

    /// Does the axis hum? A rotor on a soft belt can swing against its load with the control in between. Softer control ends that.
    fn listen(&mut self, set: &Setting) {
        if self.phase == Phase::Rest && self.tick < CALMS {
            (self.mid, self.hum, self.slow) = (self.iq, 0.0, self.load);
        }
        self.slow += (self.iq - self.slow) * T * 30.0;
        self.mid += (self.iq - self.mid) * T * 300.0;
        let z = self.iq - self.mid;
        self.hum += (z * z - self.hum) * T * 100.0;
        // once it has begun, it goes on until half of it is left. A heavy table trembles a little between two steps of its encoder, and softer
        // control would only make it fall behind
        let heavy = if self.kick < HEAVY { 2.0 } else { 1.0 };
        let most = self.guards.hum * set.peak * heavy * if self.loud > LOUD { 0.5 } else { 1.0 };
        // speeding up a heavy axis looks like a hum, so only an axis that should stand is heard
        let stands = self.phase == Phase::Rest || abs(self.rv) < 1.0;
        self.loud = if stands && self.hum > most * most { self.loud + 1 } else { 0 };
        if self.loud > LOUD {
            self.ease = (self.ease * (1.0 - T / SOFTER)).max(SOFTEST);
        }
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
                self.from = s.count;
                if set.brake && !set.open {
                    if self.guards.proof <= 0.0 {
                        return self.proved(
                            s,
                            set,
                            set.peak.min(crate::axis::STEADY),
                            POLES as f32 / set.counts as f32,
                        );
                    }
                    self.go(Phase::Wait);
                } else if self.known && !set.open {
                    self.here(s.count);
                    self.d = -self.load * self.kick;
                    self.go(Phase::Run);
                } else {
                    self.go(Phase::Side);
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
        (self.sums, self.side) = ([0.0; 10], [0.0; 4]);
        // what hummed with the figures of the last push may be calm with the next ones
        (self.ease, self.loud) = (1.0, 0);
        self.go(Phase::Push);
    }

    /// Push until 16 counts have passed, then the same current backwards until the axis rests.
    ///
    /// The way of a rigid axis is b B - b f t2/2, where B is the current summed twice over the time, b is what one ampere does, and f is the
    /// current that friction and weight take. A rotor on a soft belt springs forward and back on top of that: it follows the current, so a
    /// part of the way goes with the current itself. The four figures come from a fit to all counts of push and stop, by the smallest sum of
    /// squares. One look at the end, as before, took the rotor alone for the whole axis when it just sprang back.
    fn kicking(&mut self, s: &Sense, set: &Setting, turns: f32) -> Power {
        let way = if self.round == 1 { -1.0 } else { 1.0 };
        let i = way * 0.95 * set.peak;
        let gone = way * s.count.wrapping_sub(self.from) as f32;
        let amps = way * self.iq;
        self.one += T * amps;
        self.two += T * self.one;
        let before = if self.phase == Phase::Push { 0.0 } else { self.swing };
        let t = (before + self.tick as f32 * T) * 1e3;
        let g = [self.two * 1e6, 0.5 * t * t, amps, 1.0];
        let mut k = 0;
        for r in 0..4 {
            for c in r..4 {
                self.sums[k] += g[r] * g[c];
                k += 1;
            }
            self.side[r] += g[r] * gone;
        }
        if self.phase == Phase::Push {
            if gone >= 16.0 || self.tick >= ms(100) {
                self.swing = self.tick as f32 * T;
                self.go(Phase::Stop);
            }
            return self.torque(s, set, turns, i);
        }
        let stop = self.tick as f32 * T;
        // a weight that hangs turns the rotor by itself, and more current that way would only speed it up
        let least = if self.guards.calm > 0.0 { STOP } else { 0.0 };
        let long = stop >= least * self.swing || abs(self.load) > HANGS * set.peak;
        if way * self.v <= 0.0 && long || stop >= STOPS * self.swing || self.tick >= ms(100) {
            let [b, w] = fit(&self.sums, &self.side);
            let b = if b > 0.0 { (b * 1e6).clamp(3e3, 3e7) } else { 1e5 };
            // the first push only serves to see the speed better in the next two
            self.share = if self.round == 1 { b } else { 0.5 * (self.share + b) };
            self.kick = if self.round == 0 { b } else { self.share };
            // friction and weight in A. Upwards they add, downwards they do not
            let f = -w * 1e6 / b;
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

/// The first two of four figures x that make the sum of squares smallest: table x = side. The table is the same on both sides of its diagonal, and
/// `sums` is its upper half, row by row. 0 and 0 if the rotor has not moved enough to tell them apart.
fn fit(sums: &[f32; 10], side: &[f32; 4]) -> [f32; 2] {
    let at = |r: usize, c: usize| sums[[0, 4, 7, 9][r.min(c)] + r.max(c) - r.min(c)];
    let scale: [f32; 4] = core::array::from_fn(|r| 1.0 / sqrt(at(r, r).max(1e-12)));
    let mut a = [[0.0f32; 5]; 4];
    for r in 0..4 {
        for c in 0..4 {
            a[r][c] = at(r, c) * scale[r] * scale[c];
        }
        a[r][4] = side[r] * scale[r];
    }
    for r in 0..4 {
        if a[r][r] < 1e-5 {
            return [0.0; 2];
        }
        for low in r + 1..4 {
            let q = a[low][r] / a[r][r];
            for c in r..5 {
                a[low][c] -= q * a[r][c];
            }
        }
    }
    let mut x = [0.0f32; 4];
    for r in (0..4).rev() {
        let rest: f32 = (r + 1..4).map(|c| a[r][c] * x[c]).sum();
        x[r] = (a[r][4] - rest) / a[r][r];
    }
    [x[0] * scale[0], x[1] * scale[1]]
}
