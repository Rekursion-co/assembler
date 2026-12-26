//! What the metal switch I1 and the force button F1 decide, without any register of a chip. The program for the chip is in `../chip`.
//!
//! Both sensors have two coils, one amplifier and one processor. The amplifier swings with one coil after the other, and a timer counts how long a fixed
//! number of swings takes. The raw number is the difference of both times, so whatever changes both coils alike falls out: the capacitors, the supply, the warmth.
#![cfg_attr(not(test), no_std)]

pub mod button;
pub mod metal;
pub mod swing;

use sense::Table;

/// Version of both programs in hundredths.
pub const VERSION: u16 = 100;
/// What the wire CAL calls the two kinds.
pub const METAL: u8 = 3;
pub const FORCE: u8 = 4;
/// Longest time in ms that the output shows a value that was asked for.
pub const HOLD: u32 = 10_000;

/// What a program needs from the chip.
pub trait Chip {
    /// Lets both coils swing one after the other. None: one of them does not.
    fn measure(&mut self) -> Option<i32>;
    /// Warmth of the chip in 0.1 °C.
    fn warm(&mut self) -> i16;
    fn number(&self) -> [u8; 12];
    /// Writes to the flash and reads it back.
    fn keep(&mut self, kept: &Kept) -> bool;
    /// Milliseconds since the start.
    fn now(&mut self) -> u32;
}

/// What stays in the flash.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Kept {
    pub table: Table,
    /// Raw limits of a switch, on and off.
    pub limits: Option<(i32, i32)>,
    /// Warmth of the chip when the table was taken, 0.1 °C.
    pub warm: i16,
}

/// Mean and standard deviation of 2^`power` measurements. A single lost one spoils all: then the spread is the highest number.
pub(crate) fn mean(power: u8, mut one: impl FnMut() -> Option<i32>) -> (i32, u16) {
    let n = 1i64 << power;
    let Some(first) = one() else { return (i32::MIN, u16::MAX) };
    let (mut sum, mut square) = (0i64, 0i64);
    for _ in 1..n {
        let Some(x) = one() else { return (i32::MIN, u16::MAX) };
        let d = i64::from(x) - i64::from(first);
        sum += d;
        square += d * d;
    }
    let spread = ((square - sum * sum / n) / n).max(0) as u64;
    let middle = (sum + n / 2 * sum.signum()) / n;
    (first + middle as i32, spread.isqrt().min(65535) as u16)
}

/// The last N numbers and their mean.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Last<const N: usize> {
    got: [i32; N],
    n: usize,
    at: usize,
}

impl<const N: usize> Last<N> {
    pub fn new() -> Self {
        Last { got: [0; N], n: 0, at: 0 }
    }

    pub fn clear(&mut self) {
        self.n = 0;
    }

    /// None until N numbers are there.
    pub fn add(&mut self, x: i32) -> Option<i32> {
        self.got[self.at] = x;
        self.at = (self.at + 1) % N;
        self.n = (self.n + 1).min(N);
        (self.n == N).then(|| (self.got.iter().map(|v| i64::from(*v)).sum::<i64>() / N as i64) as i32)
    }
}
