//! The touch probe: three thin arms carry its stem, each with one strain gauge on top and one below. Three such pairs are compared with a fourth one that nothing bends.
//!
//! One converter looks at one arm after the other, 600 times a second. The mean over the last 0.2 s is what the control program reads.
//! When the ball moves, the mean begins again, so a touch shows after two rounds and not after 0.2 s.

use crate::{Constants, shift};

/// Rounds of the three arms in one mean: 0.2 s, ten periods of 50 Hz.
pub const ROUNDS: usize = 32;
/// Rounds from one look at a wire to the next.
const BETWEEN: usize = 8;
const BLOCK: usize = 3 * BETWEEN + 1;
/// nm: two rounds in a row so far from the mean, and the mean begins again.
const JUMP: i32 = 5_000;
/// nm between the older and the newer half of the rounds.
const STILL: i32 = 500;
const TOUCH: i32 = 50_000;
/// nm along x, y and z. Straight down the star breaks earlier.
pub const FAR: [i32; 3] = [1_200_000, 1_200_000, 900_000];
/// nm: so near to zero ends "too far".
const BACK: i32 = 20_000;
/// nm: closer to zero than this the ball counts as free and the zero may follow.
const FREE: i32 = 10_000;
/// nm that the zero may lie away from the one that was kept.
const WANDER: i32 = 60_000;
/// 1/256 of a step of the converter that the zero follows in one round, about 0.5 um a minute. A light touch of some seconds must not become the zero.
const TRACK: i64 = 16;
/// ms before the zero follows. The cell rests the ball for less.
const QUIET: u32 = 3_000;
const SILENT_MS: u32 = 50;
/// Rounds with the same three numbers. The noise alone changes them every time.
const SAME: u8 = 20;
const FULL: i32 = 8_380_000;
/// Of 10000: where an input rests while the current of 10 uA looks for a broken wire, and how far off it may be.
const MIDDLE: i32 = 5_036;
const AWAY: i32 = 150;
/// nm: no number gets larger, or the third power would run over.
const MOST: i64 = 5_000_000;

/// Register 0 of the converter ADS1220: arm against the pair at rest, gain 128.
const ARMS: [u8; 3] = [0x2E, 0x4E, 0x5E];
/// One input against 0 V, without the amplifier.
const LOOKS: [u8; 4] = [0x81, 0x91, 0xA1, 0xB1];
/// Register 1: 600 conversions a second, one at a time. The lowest bit switches the current on that finds a broken wire.
const RATE: u8 = 0xA0;
const BURN: u8 = 0xA1;

// faults, register 9
pub const OPEN: u16 = 1;
pub const TOO_FAR: u16 = 2;
pub const SILENT: u16 = 4;
pub const STUCK: u16 = 8;
pub const WANDERED: u16 = 16;
pub const BLANK: u16 = 32;
pub const NO_ZERO: u16 = 64;

/// The next conversion.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Ask {
    pub registers: [u8; 2],
    /// us between the choice of the input and the start, for the capacitors in front of the converter
    pub rest: u16,
}

#[derive(Clone, Debug)]
pub struct Probe {
    /// place in the round of all conversions
    step: usize,
    /// steps of the three arms
    pub now: [i32; 3],
    last: [i32; 3],
    held: [i32; 3],
    ring: [[i32; 3]; ROUNDS],
    at: usize,
    /// rounds in the mean
    pub n: usize,
    jumps: u8,
    calm: u8,
    same: u8,
    far: u8,
    /// finished rounds. The control program looks whether it goes on
    pub count: u16,
    /// zero of each arm in 1/256 of a step
    pub zero: [i64; 3],
    /// a zero was taken since the start
    pub taken: bool,
    /// inputs that rest where no sound pair of gauges can
    pub wires: u8,
    too_far: bool,
    heard: u32,
    free_since: u32,
    /// place of the ball in nm: from the last round, and from the mean
    fast: [i32; 3],
    pub value: [i32; 3],
    /// nm between the two halves of the mean
    pub spread: i32,
}

impl Probe {
    pub fn new(c: &Constants) -> Probe {
        Probe {
            step: 0,
            now: [0; 3],
            last: [i32::MAX; 3],
            held: [0; 3],
            ring: [[0; 3]; ROUNDS],
            at: 0,
            n: 0,
            jumps: 0,
            calm: 0,
            same: 0,
            far: 0,
            count: 0,
            zero: fine(c.zero),
            taken: false,
            wires: 15, // no wire has been looked at yet
            too_far: false,
            heard: 0,
            free_since: 0,
            fast: [0; 3],
            value: [0; 3],
            spread: 0,
        }
    }

    pub fn ask(&self) -> Ask {
        let (block, k) = (self.step / BLOCK, self.step % BLOCK);
        if k == BLOCK - 1 {
            return Ask { registers: [LOOKS[block], BURN], rest: 2_000 };
        }
        Ask { registers: [ARMS[k % 3], RATE], rest: if k == 0 { 3_500 } else { 0 } }
    }

    /// Hands over the result of the conversion that [`Probe::ask`] wanted.
    pub fn converted(&mut self, c: &Constants, now: u32, code: i32) {
        self.heard = now;
        let (block, k) = (self.step / BLOCK, self.step % BLOCK);
        self.step = (self.step + 1) % (4 * BLOCK);
        if k == BLOCK - 1 {
            let rests = ((i64::from(code) * 10_000) >> 23) as i32;
            let bad = (rests - MIDDLE).abs() > AWAY;
            self.wires = self.wires & !(1 << block) | u8::from(bad) << block;
            return;
        }
        self.now[k % 3] = code;
        if k % 3 == 2 {
            self.round(c, now);
        }
    }

    pub fn tick(&mut self, now: u32) {
        if self.silent(now) {
            self.again(now);
        }
    }

    pub fn silent(&self, now: u32) -> bool {
        now.wrapping_sub(self.heard) > SILENT_MS
    }

    fn again(&mut self, now: u32) {
        (self.n, self.at, self.jumps, self.calm) = (0, 0, 0, 0);
        self.free_since = now;
    }

    fn push(&mut self, c: [i32; 3]) {
        self.ring[self.at] = c;
        self.at = (self.at + 1) % ROUNDS;
        self.n = (self.n + 1).min(ROUNDS);
    }

    /// Mean of so many rounds in 1/256 of a step, `first` counted from the oldest.
    fn mean(&self, first: usize, many: usize) -> [i64; 3] {
        let mut t = [0i32; 3]; // 32 numbers of 24 bits
        for i in first..first + many {
            let c = &self.ring[(self.at + ROUNDS - self.n + i) % ROUNDS];
            t.iter_mut().zip(c).for_each(|(t, c)| *t += c);
        }
        t.map(|t| {
            let t = i64::from(t) << 8;
            // the same number, but this processor needs a long time to divide
            if many.is_power_of_two() { t >> many.trailing_zeros() } else { t.div_euclid(many.max(1) as i64) }
        })
    }

    fn round(&mut self, c: &Constants, now: u32) {
        self.count = self.count.wrapping_add(1);
        let new = self.now;
        self.same = if new == self.last { self.same.saturating_add(1) } else { 0 };
        self.last = new;
        self.fast = place(c, fine(new), self.zero);
        let jumped = self.n > 0 && apart(self.fast, place(c, self.mean(0, self.n), self.zero)) > JUMP;
        if !jumped {
            self.jumps = 0;
            self.calm = (self.calm + 1).min(ROUNDS as u8);
            self.push(new);
        } else if self.jumps == 0 {
            // one wild round alone is left out
            (self.jumps, self.calm, self.held) = (1, 0, new);
        } else {
            self.again(now);
            self.push(self.held);
            self.push(new);
        }
        let mean = self.mean(0, self.n);
        self.value = place(c, mean, self.zero);
        self.spread = MOST as i32;
        if self.n == ROUNDS {
            let half = |first| place(c, self.mean(first, ROUNDS / 2), self.zero);
            self.spread = apart(half(0), half(ROUNDS / 2));
        }
        let far = self.fast.iter().zip(FAR).any(|(v, far)| v.abs() > far) || new.iter().any(|v| v.abs() >= FULL);
        self.far = if far { (self.far + 1).min(2) } else { 0 };
        if self.far == 2 {
            self.too_far = true;
        } else if !far && self.value.iter().all(|v| v.abs() < BACK) {
            self.too_far = false;
        }
        self.follow(c, now, mean);
    }

    fn follow(&mut self, c: &Constants, now: u32, mean: [i64; 3]) {
        if self.wires != 0 || self.same >= SAME || !self.still() || self.too_far {
            self.free_since = now;
            return;
        }
        if !self.taken {
            self.tare(c);
            return;
        }
        if self.value.iter().any(|v| v.abs() >= FREE) {
            self.free_since = now;
        }
        if now.wrapping_sub(self.free_since) >= QUIET {
            self.zero.iter_mut().zip(mean).for_each(|(z, m)| *z += (m - *z).clamp(-TRACK, TRACK));
        }
    }

    pub fn still(&self) -> bool {
        usize::from(self.calm) >= ROUNDS && self.spread < STILL
    }

    /// The ball is free: what is measured now becomes 0. Refused when it moves or when it lies too far from the zero that was kept.
    pub fn tare(&mut self, c: &Constants) -> bool {
        let at = self.mean(0, self.n);
        if !self.still() || self.wires != 0 || !near(c, at) {
            return false;
        }
        (self.zero, self.taken) = (at, true);
        true
    }

    /// For the person who sets the probe up: the zero to keep, wherever it lies.
    pub fn new_zero(&mut self, c: &mut Constants) -> bool {
        if !self.still() || self.wires != 0 {
            return false;
        }
        c.zero = self.mean(0, self.n).map(|v| shift(v, 8) as i32);
        (self.zero, self.taken) = (fine(c.zero), true);
        true
    }

    pub fn faults(&self, c: &Constants, now: u32) -> u16 {
        let bit = |on: bool, b: u16| if on { b } else { 0 };
        bit(self.wires != 0, OPEN)
            | bit(self.too_far, TOO_FAR)
            | bit(self.silent(now), SILENT)
            | bit(self.same >= SAME, STUCK)
            | bit(!near(c, if self.taken { self.zero } else { self.mean(0, self.n) }), WANDERED)
            | bit(!c.known, BLANK)
            | bit(!self.taken, NO_ZERO)
    }

    /// The last round alone lies 0.05 mm or more from zero.
    pub fn touched(&self) -> bool {
        self.fast.iter().any(|v| v.abs() >= TOUCH)
    }
}

fn fine(c: [i32; 3]) -> [i64; 3] {
    c.map(|v| i64::from(v) << 8)
}

fn apart(a: [i32; 3], b: [i32; 3]) -> i32 {
    a.iter().zip(b).map(|(a, b)| (a - b).abs()).max().unwrap_or(0)
}

fn near(c: &Constants, at: [i64; 3]) -> bool {
    place(c, at, fine(c.zero)).iter().all(|v| v.abs() <= WANDER)
}

/// Place of the ball in nm. Steps and zero in 1/256 of a step of the converter.
pub fn place(c: &Constants, steps: [i64; 3], zero: [i64; 3]) -> [i32; 3] {
    core::array::from_fn(|axis| {
        let sum: i64 = (0..3).map(|k| i64::from(c.slope[axis][k]) * (steps[k] - zero[k])).sum();
        let v = shift(sum, 24).clamp(-MOST, MOST);
        let q = v >> 6;
        let bend = (((q * q) >> 12) * i64::from(c.cubic[axis])) >> 20; // two steps, or the third power would run over
        (v - ((bend * v) >> 20)) as i32
    })
}
