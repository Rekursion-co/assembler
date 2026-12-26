//! From the numbers of the converters to amperes, volts and degrees.

use crate::board::{AXES, Inputs};

/// Volts of one step of a converter: 3.3 V over 12 bits.
pub const STEP: f32 = 3.3 / 4096.0;
/// Shunt of a winding and gain of its amplifier: 5.1 k over 1 k, and the way in through 1 k into two times 10 k.
pub const SHUNT: f32 = 0.05;
pub const GAIN: f32 = 5.09;
/// Rest of the amplifier without current: the supply halved by two times 10 k. Used until it has been measured.
pub const REST: f32 = 0.508 * 4096.0;
const AMP: f32 = STEP / (SHUNT * GAIN);
/// 100 k over 5.1 k.
const BUS: f32 = STEP * (100.0 + 5.1) / 5.1;
/// 10 k over 1 k.
const DIVIDED: f32 = STEP * 11.0;
/// The brakes share one shunt of 50 milliohm, without amplifier.
const BRAKES: f32 = STEP / 0.05;

/// Numbers as the converters give them.
#[derive(Clone, Copy, Debug, Default)]
pub struct Raw {
    pub amp: [[u16; 2]; AXES],
    pub bus: u16,
    pub aux: u16,
    pub brakes: u16,
    pub home: [u16; AXES],
    pub hot: [u16; 2],
    pub count: [i32; AXES],
    pub trip: [bool; AXES],
}

/// Remembers the rest of each amplifier.
pub struct Sensor {
    pub rest: [[f32; 2]; AXES],
}

impl Default for Sensor {
    fn default() -> Self {
        Self::new()
    }
}

impl Sensor {
    pub const fn new() -> Self {
        Sensor { rest: [[REST; 2]; AXES] }
    }

    /// off: no transistor of this motor has been on for a while, so its windings carry nothing and the amplifiers show their rest.
    pub fn inputs(&mut self, r: &Raw, off: [bool; AXES]) -> Inputs {
        for k in 0..AXES {
            for (rest, v) in self.rest[k].iter_mut().zip(r.amp[k]) {
                // a wrong part may not be learned away: 5 % of the scale is the most
                if off[k] && crate::maths::abs(v as f32 - REST) < 205.0 {
                    *rest += (v as f32 - *rest) * 0.002;
                }
            }
        }
        Inputs {
            // current that leaves the board through A+ or B+ flows up through the shunt, so the amplifier falls
            amp: core::array::from_fn(|k| core::array::from_fn(|w| (self.rest[k][w] - r.amp[k][w] as f32) * AMP)),
            count: r.count,
            trip: r.trip,
            bus: r.bus as f32 * BUS,
            aux: r.aux as f32 * DIVIDED,
            home: r.home.map(|v| v as f32 * DIVIDED),
            hot: r.hot.map(celsius),
            brakes: r.brakes as f32 * BRAKES,
        }
    }
}

/// NTC of 10 k with B = 3987 K to 0 V, under 10 k to 3.3 V. An open or a shorted sensor reads as hot.
const HEAT: [(u16, f32); 14] = [
    (3748, -20.0),
    (3504, -10.0),
    (3165, 0.0),
    (2515, 15.0),
    (2048, 25.0),
    (1610, 35.0),
    (1235, 45.0),
    (932, 55.0),
    (699, 65.0),
    (523, 75.0),
    (394, 85.0),
    (299, 95.0),
    (228, 105.0),
    (156, 120.0),
];

pub fn celsius(v: u16) -> f32 {
    if v > 4040 || v < HEAT[HEAT.len() - 1].0 {
        return 150.0;
    }
    for p in HEAT.windows(2) {
        let ((a, ta), (b, tb)) = (p[0], p[1]);
        if v >= b {
            return if v >= a { ta } else { ta + (tb - ta) * (a - v) as f32 / (a - b) as f32 };
        }
    }
    150.0
}

/// A counter of 16 bits goes on in 32 bits, as long as it is read at least every 32767 counts.
pub fn longer(last: i32, now: u16) -> i32 {
    last.wrapping_add(now.wrapping_sub(last as u16) as i16 as i32)
}
