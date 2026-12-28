//! What the card C1 decides when it reads the own probe of the gauge cell, without any register of a chip. The program for the chip is in `../../chip`.
//!
//! [`probe`] makes a place in nm out of three arms with strain gauges, [`shake`] talks to the acceleration sensor and says how much the shelf shakes,
//! [`wrist`] measures the pulses of the angle sensor, [`bus`] answers the control computer. All registers stand in `../registers.csv`.
//! `../program.py` is the same program a second time. `tests/same.rs` compares both, number for number, so change them together.
#![cfg_attr(not(test), no_std)]

pub mod bus;
pub mod probe;
pub mod shake;
pub mod wrist;

use probe::Probe;
use shake::Shake;
use wrist::Wrist;

/// First two registers: this program, and the version of its registers. The control program asks for exactly these.
pub const MARK: u16 = 0x4942;
pub const VERSION: u16 = 1;
/// Version of the program in hundredths.
pub const PROGRAM: u16 = 100;
/// Address on the line of the gauge cell.
pub const ADDRESS: u16 = 3;
/// Registers that [`Card::words`] gives.
pub const WORDS: usize = 22;

/// What the person who sets up the probe has measured. It lies in the flash.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Constants {
    /// nm along x, y and z for 65536 steps of each arm
    pub slope: [[i32; 3]; 3],
    /// how the line bends, nm3 / 2^64
    pub cubic: [i32; 3],
    /// steps of each arm with a free ball
    pub zero: [i32; 3],
    /// own noise of the shake sensor, square of its steps
    pub floor: u16,
    pub address: u16,
    /// false: the flash was empty and these are the calculated ones
    pub known: bool,
}

impl Default for Constants {
    /// As calculated for the probe on paper, `../constants.csv`. Good enough to see it move, and register 2 says that it is not sound.
    fn default() -> Self {
        Constants {
            slope: [[49547, -104468, 54921], [92024, -3103, -88921], [-16536, -16536, -16536]],
            cubic: [-215663, -214711, -4947817],
            zero: [0; 3],
            floor: 2560,
            address: ADDRESS,
            known: false,
        }
    }
}

/// v / 2^n, rounded.
pub(crate) fn shift(v: i64, n: u32) -> i64 {
    (v + (1 << (n - 1))) >> n
}

/// Whole square root, bit by bit: this processor cannot divide.
pub fn root(mut v: u64) -> u64 {
    let (mut r, mut bit) = (0, 1 << 62);
    while bit > v {
        bit >>= 2;
    }
    while bit != 0 {
        if v >= r + bit {
            v -= r + bit;
            r = (r >> 1) + bit;
        } else {
            r >>= 1;
        }
        bit >>= 2;
    }
    r
}

/// Everything on one card.
#[derive(Clone, Debug)]
pub struct Card {
    pub fixed: Constants,
    pub probe: Probe,
    pub shake: Shake,
    pub wrist: Wrist,
    pub now: u32,
}

impl Card {
    pub fn new(kept: Option<Constants>) -> Card {
        let fixed = kept.unwrap_or_default();
        Card { fixed, probe: Probe::new(&fixed), shake: Shake::new(fixed.floor), wrist: Wrist::default(), now: 0 }
    }

    /// Once every millisecond.
    pub fn tick(&mut self, now: u32) {
        self.now = now;
        self.probe.tick(now);
        self.shake.tick(now);
    }

    pub fn converted(&mut self, now: u32, code: i32) {
        self.probe.converted(&self.fixed, now, code);
    }

    /// Registers 0 to 21. The control program reads the first nine.
    pub fn words(&self) -> [u16; WORDS] {
        let (p, now) = (&self.probe, self.now);
        let f = [p.faults(&self.fixed, now), self.shake.faults(now), self.wrist.faults(now)];
        let mut state = u16::from(p.still()) << 3 | u16::from(p.touched()) << 4 | u16::from(p.taken) << 5;
        (0..3).for_each(|i| state |= u16::from(f[i] == 0) << i);
        let place = p.value.map(|v| (v + 50).div_euclid(100).clamp(-32768, 32767) as i16 as u16);
        let mut w = [0; WORDS];
        w[..9].copy_from_slice(&[
            MARK,
            VERSION,
            state,
            place[0],
            place[1],
            place[2],
            self.shake.shown(),
            self.wrist.angle,
            p.count,
        ]);
        w[9..14].copy_from_slice(&[f[0], u16::from(p.wires), p.spread.min(65535) as u16, f[1], f[2]]);
        for (i, v) in p.now.into_iter().enumerate() {
            (w[14 + 2 * i], w[15 + 2 * i]) = ((v >> 16) as u16, v as u16);
        }
        w[20] = p.n as u16;
        w[21] = ((self.shake.gravity * 2510) >> 16) as u16; // mm/s2
        w
    }
}
