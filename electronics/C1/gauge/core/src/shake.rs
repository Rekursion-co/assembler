//! The acceleration sensor ADXL355 beside the probe, on two wires (I2C, address 0x1D). It says how much the shelf shakes.
//!
//! This part decides what to say and what the answer means. The chip only moves the bits.

use crate::{root, shift};

/// Address on the two wires, with the pin MISO/ASEL at 0 V.
pub const ADDRESS: u8 = 0x1D;
/// Most bytes that one question brings.
pub const LONGEST: usize = 13;
const ID: [u8; 3] = [0xAD, 0x1D, 0xED];
/// Register, value, ms of rest: reset; 2 g; 250 values a second with a corner at 62.5 Hz; go. The last one only works after the others.
const SET: [(u8, u8, u32); 4] = [(0x2F, 0x52, 10), (0x2C, 0x01, 0), (0x28, 0x04, 0), (0x2D, 0x00, 0)];
/// The bits of one question take about 2 ms more, and a new value comes every 4 ms.
const READ_MS: u32 = 1;
const GONE_MS: u32 = 100;
const AGAIN_MS: u32 = 500;
/// Values of one block, and blocks of one mean: 1 s.
const BLOCK: i64 = 32;
const BLOCKS: usize = 8;
/// Steps for one g.
const G: u64 = 256_000;

// faults, register 12
pub const SILENT: u16 = 1;
pub const OTHER: u16 = 2;
pub const STUCK: u16 = 4;
pub const TILTED: u16 = 8;
pub const FRESH: u16 = 16;

/// What to say to the sensor.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Talk {
    Write(u8, u8),
    /// first register and number of bytes
    Read(u8, usize),
}

/// Number of values, their sums and the sums of their squares.
#[derive(Clone, Copy, Debug, Default)]
struct Sums {
    n: i64,
    sum: [i64; 3],
    square: [i64; 3],
}

#[derive(Clone, Debug, Default)]
pub struct Shake {
    step: usize,
    wait_until: u32,
    asked: bool,
    other: bool,
    heard: u32,
    blocks: [Sums; BLOCKS],
    /// finished blocks, and the place of the next one
    full: usize,
    at: usize,
    work: Sums,
    last: Option<[i32; 3]>,
    same: u8,
    /// both in steps of the sensor
    amplitude: u64,
    pub gravity: u64,
    /// own noise, square of steps
    pub floor: u16,
}

impl Shake {
    pub fn new(floor: u16) -> Shake {
        Shake { floor, ..Shake::default() }
    }

    pub fn next(&mut self, now: u32) -> Option<Talk> {
        // the difference and not the numbers: the clock runs over after 49 days
        if self.asked || (now.wrapping_sub(self.wait_until) as i32) < 0 {
            return None;
        }
        self.asked = true;
        Some(match SET.get(self.step) {
            Some(&(register, value, _)) => Talk::Write(register, value),
            None if self.step == SET.len() => Talk::Read(0x00, 3),
            None => Talk::Read(0x04, LONGEST),
        })
    }

    /// What came back for the last question. None: nobody has answered.
    pub fn answer(&mut self, now: u32, data: Option<&[u8]>) {
        self.asked = false;
        let Some(d) = data else {
            (self.step, self.wait_until) = (0, now.wrapping_add(AGAIN_MS));
            return;
        };
        if let Some(&(_, _, rest)) = SET.get(self.step) {
            self.wait_until = now.wrapping_add(rest);
            self.step += 1;
        } else if self.step == SET.len() {
            self.other = d.get(..3) != Some(&ID);
            if self.other {
                (self.step, self.wait_until) = (0, now.wrapping_add(AGAIN_MS));
            } else {
                // it has 0.1 s for its first values, or it would be set up again and again
                (self.step, self.wait_until, self.heard) = (self.step + 1, now.wrapping_add(READ_MS), now);
            }
        } else {
            self.wait_until = now.wrapping_add(READ_MS);
            // bit 0 of the first byte: these are new values
            if let (Some(1), Some(b)) = (d.first().map(|s| s & 1), d.get(4..13)) {
                self.heard = now;
                self.sample(core::array::from_fn(|i| {
                    i32::from_be_bytes([b[3 * i], b[3 * i + 1], b[3 * i + 2], 0]) >> 12
                }));
            }
        }
    }

    pub fn tick(&mut self, now: u32) {
        if self.silent(now) {
            (self.full, self.at, self.work, self.last, self.same) = (0, 0, Sums::default(), None, 0);
            (self.amplitude, self.gravity) = (0, 0);
            if self.step > SET.len() {
                // it was reset, or stands still: set it up again
                (self.step, self.wait_until) = (0, now.wrapping_add(AGAIN_MS));
            }
        }
    }

    fn silent(&self, now: u32) -> bool {
        now.wrapping_sub(self.heard) > GONE_MS
    }

    fn sample(&mut self, v: [i32; 3]) {
        self.same = if self.last == Some(v) { self.same.saturating_add(1) } else { 0 };
        self.last = Some(v);
        self.work.n += 1;
        for (i, x) in v.into_iter().map(i64::from).enumerate() {
            self.work.sum[i] += x;
            self.work.square[i] += x * x;
        }
        if self.work.n < BLOCK {
            return;
        }
        self.blocks[self.at] = core::mem::take(&mut self.work);
        self.at = (self.at + 1) % BLOCKS;
        self.full = (self.full + 1).min(BLOCKS);
        if self.full < BLOCKS {
            return;
        }
        let n = BLOCK * BLOCKS as i64;
        let (mut most, mut g) = (0, 0);
        for i in 0..3 {
            let sum: i64 = self.blocks.iter().map(|b| b.sum[i]).sum();
            let square: i64 = self.blocks.iter().map(|b| b.square[i]).sum();
            most = most.max((n * square - sum * sum) / (n * n));
            g += sum.div_euclid(n).pow(2);
        }
        // a sine swings by the root of two times its variance
        self.amplitude = root(2 * (most - i64::from(self.floor)).max(0) as u64);
        self.gravity = root(g as u64);
    }

    /// Swing of the shaking in 0.1 mm/s2, in the direction where it is largest.
    pub fn shown(&self) -> u16 {
        shift(self.amplitude as i64 * 25_105, 16).min(32_767) as u16
    }

    pub fn faults(&self, now: u32) -> u16 {
        let full = self.full == BLOCKS;
        let bit = |on: bool, b: u16| if on { b } else { 0 };
        bit(self.silent(now), SILENT)
            | bit(self.other, OTHER)
            | bit(self.same >= 10, STUCK)
            | bit(full && !(G * 9 / 10..=G * 11 / 10).contains(&self.gravity), TILTED)
            | bit(!full, FRESH)
    }
}
