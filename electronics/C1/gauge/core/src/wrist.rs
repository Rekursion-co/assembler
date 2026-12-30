//! The angle sensor AS5048A of the wrist: one pulse every millisecond, and its length is the angle.
//!
//! A period has 4119 parts: 12 high, 4 that are high when the sensor trusts itself, 4095 for the angle, 8 low (ams DS000298).

use crate::shift;

/// Pulses in one mean.
const MEAN: i32 = 64;
/// Ticks of 1/32 us in one period: 1 ms, 10 % off by the sensor and a little by the clock of the card.
const PERIOD: core::ops::RangeInclusive<u32> = 28_000..=37_000;
const GONE_MS: u32 = 20;

// faults, register 13
pub const SILENT: u16 = 1;
pub const ERROR: u16 = 2;
pub const LENGTH: u16 = 4;
pub const FRESH: u16 = 8;

#[derive(Clone, Debug)]
pub struct Wrist {
    first: i32,
    sum: i32,
    n: i32,
    heard: u32,
    bad: u16,
    /// 0.01 degree
    pub angle: u16,
}

impl Default for Wrist {
    fn default() -> Self {
        Wrist { first: 0, sum: 0, n: 0, heard: 0, bad: FRESH, angle: 0 }
    }
}

impl Wrist {
    /// One period and the time in it during which the wire was high, both in ticks of 1/32 us.
    pub fn pulse(&mut self, now: u32, period: u32, high: u32) {
        self.heard = now;
        if !PERIOD.contains(&period) || high >= period {
            (self.bad, self.n) = (LENGTH, 0);
            return;
        }
        let parts = high * 4119 * 16 / period; // 1/16 of a part
        if parts < 14 * 16 {
            (self.bad, self.n) = (ERROR, 0);
            return;
        }
        let at = (parts as i32 - 256).clamp(0, 65_535);
        if self.n == 0 {
            (self.first, self.sum) = (at, 0);
        }
        self.sum += i32::from((at - self.first) as i16); // past the zero the short way counts
        self.n += 1;
        if self.n == MEAN {
            let at = i64::from((self.first + self.sum.div_euclid(MEAN)).rem_euclid(65_536));
            self.angle = (shift(at * 36_000, 16) % 36_000) as u16;
            (self.n, self.bad) = (0, 0);
        }
    }

    pub fn faults(&self, now: u32) -> u16 {
        self.bad | if now.wrapping_sub(self.heard) > GONE_MS { SILENT } else { 0 }
    }
}
