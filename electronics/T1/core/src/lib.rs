//! The distance sensor T1 without its chip: place of the line, exposure, temperature, table and output.
//!
//! The same lines run in the sensor and in the simulation, which puts a ray traced picture where the camera is.
#![cfg_attr(not(test), no_std)]

pub mod line;

use core::borrow::BorrowMut;

use line::{Line, Miss, find};
use sense::{Sensor, Table};

/// Pixels of the image chip S13131-1536.
pub const PIXELS: usize = 1536;
pub const VERSION: u16 = 1;
/// Exposure in microseconds: the lamp shines that long, the chip collects a little longer.
pub const EXPOSURE: (u32, u32) = (20, 8000);
/// The converter for the output: 65536 steps to 3.000 V.
const STEP_PV: i64 = 3_000_000_000_000 / 65536;

/// One program for each cell. Half of the range in nanometres, the part of the output and the drift that the cell has by its design.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Variant {
    pub number: u8,
    /// nm from the middle to each end.
    pub half: i32,
    /// True: 0 to 5 V like the HG-C1000. False: 4 to 20 mA like the ILD1220.
    pub volts: bool,
    /// nm for 1 °C: what the value rises by itself when the sensor gets warmer. Taken off again.
    pub drift: i32,
}

/// The drift comes from `thermal` in verify/src/physics/triangulation.rs. It is calculated, not measured.
pub const VARIANTS: [Variant; 4] = [
    Variant { number: 30, half: 5_000_000, volts: true, drift: -734 },
    Variant { number: 25, half: 5_000_000, volts: false, drift: -610 },
    Variant { number: 60, half: 25_000_000, volts: false, drift: -1714 },
    Variant { number: 100, half: 35_000_000, volts: true, drift: -4266 },
];

pub fn variant(number: u8) -> Option<Variant> {
    VARIANTS.into_iter().find(|v| v.number == number)
}

/// Steps of the converter for -10 to 70 °C in steps of 5 °C: 10 kOhm to 3.3 V above, NTC of 10 kOhm at 25 °C with B = 3380 K below.
const WARM: [u16; 17] =
    [3354, 3197, 3024, 2839, 2645, 2446, 2245, 2048, 1857, 1675, 1505, 1348, 1203, 1073, 955, 849, 755];

/// Steps of the converter to 0.1 °C.
pub fn warmth(steps: u16) -> i16 {
    let i = WARM.iter().skip(1).take(15).take_while(|w| **w > steps).count();
    let (a, b) = (i32::from(WARM[i]), i32::from(WARM[i + 1]));
    (-100 + 50 * i as i32 + (a - i32::from(steps)) * 50 / (a - b)).clamp(-300, 1200) as i16
}

/// Lamp, image chip and thermometer.
pub trait Camera {
    /// Two pictures, one with the lamp for so many microseconds and one without. Writes the difference and gives the brightest pixel before the subtraction, counted from the zero of the chip.
    fn shoot(&mut self, exposure: u32, picture: &mut [i16; PIXELS]) -> u16;
    /// In 0.1 °C.
    fn temperature(&mut self) -> i16;
}

/// The last page of the program memory and the number of the chip.
pub trait Memory {
    fn chip(&self) -> [u8; 12];
    fn read(&self) -> Option<Kept>;
    /// True when it reads back right.
    fn write(&mut self, kept: &Kept) -> bool;
}

/// What stays when the supply goes.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Kept {
    pub table: Table,
    /// Temperature at the calibration in 0.1 °C.
    pub temperature: i16,
}

/// What the sensor sees now.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Seen {
    /// nm from the middle of the range.
    Value(i32),
    /// Nothing there, or too much light, or not one clear line.
    Lost(Miss),
    /// Outside of the table.
    Outside,
    /// Never calibrated.
    Bare,
}

/// `B` holds the picture. The chip has 8 kB of memory, so it gives a fixed place for these 3 kB and never copies them.
pub struct T1<C, M, B> {
    pub camera: C,
    pub memory: M,
    pub variant: Variant,
    pub kept: Kept,
    pub exposure: u32,
    picture: B,
    /// The last places of the line. The output shows their mean.
    last: [i32; MEAN],
    n: usize,
    hold: Option<i32>,
}

/// Pictures in the running mean of the output.
pub const MEAN: usize = 12;

impl<C: Camera, M: Memory, B: BorrowMut<[i16; PIXELS]>> T1<C, M, B> {
    pub fn new(camera: C, memory: M, variant: Variant, picture: B) -> Self {
        let kept = memory.read().filter(|k| k.table.sound()).unwrap_or_default();
        T1 { camera, memory, variant, kept, exposure: 200, picture, last: [0; MEAN], n: 0, hold: None }
    }

    /// One picture. Sets the exposure for the next one.
    pub fn shoot(&mut self) -> Result<Line, Miss> {
        let picture = self.picture.borrow_mut();
        let top = self.camera.shoot(self.exposure, picture);
        let got = find(picture, top);
        self.exposure = line::exposure(self.exposure, &got);
        got
    }

    /// One picture that counts: up to eight tries until the exposure fits.
    fn good(&mut self) -> Result<Line, Miss> {
        let mut got = self.shoot();
        for _ in 0..7 {
            if matches!(got, Ok(l) if l.height > 500) || matches!(got, Err(Miss::Two | Miss::Wide)) {
                break;
            }
            got = self.shoot();
        }
        got
    }

    /// The value without the running mean: from a place of the line and the temperature.
    pub fn nanometres(&mut self, place: i32) -> Option<i32> {
        let warmer = i32::from(self.camera.temperature()) - i32::from(self.kept.temperature);
        // a broken thermometer must not move the value far
        let warmer = warmer.clamp(-300, 300);
        Some(self.kept.table.at(place)? - (i64::from(self.variant.drift) * i64::from(warmer) / 10) as i32)
    }

    /// Call it all the time: one picture, and what the output has to show.
    pub fn step(&mut self) -> Seen {
        if !self.kept.table.sound() {
            let _ = self.shoot();
            return Seen::Bare;
        }
        match self.shoot() {
            Err(m) => {
                self.n = 0;
                Seen::Lost(m)
            }
            Ok(l) => {
                // after a jump the mean starts anew, so that an edge is not smeared over all pictures
                if self.n > 0 && (l.place - self.last[(self.n - 1) % MEAN]).abs() > 2 * line::FINE {
                    self.n = 0;
                }
                self.last[self.n % MEAN] = l.place;
                self.n = if self.n + 1 >= 2 * MEAN { MEAN } else { self.n + 1 };
                let k = self.n.min(MEAN);
                let sum: i64 = self.last[..k].iter().map(|v| i64::from(*v)).sum();
                self.nanometres((sum / k as i64) as i32).map_or(Seen::Outside, Seen::Value)
            }
        }
    }

    /// Steps of the converter for what was seen.
    pub fn code(&self, seen: Seen) -> u16 {
        match (self.hold, seen) {
            (Some(v), _) => code(&self.variant, v),
            (_, Seen::Bare) => 0,
            (_, Seen::Value(v)) => code(&self.variant, v),
            (_, Seen::Lost(_) | Seen::Outside) => alarm(&self.variant),
        }
    }

    /// The chip calls it when the ten seconds are over.
    pub fn release(&mut self) {
        self.hold = None;
    }

    pub fn held(&self) -> bool {
        self.hold.is_some()
    }
}

/// Voltage of the converter in microvolts to steps.
fn steps(uv: i64) -> u16 {
    ((uv * 1_000_000 + STEP_PV / 2) / STEP_PV).clamp(0, 65535) as u16
}

/// Volts: the amplifier makes 1.75 times the converter. Milliamperes: 10 mA for each volt.
pub fn code(v: &Variant, nm: i32) -> u16 {
    let (nm, half) = (i64::from(nm), i64::from(v.half));
    // 2 % more on each side, then it stays there. Below zero volts nothing can be shown
    let part = (nm + half).clamp(-half / 25, half * 2 + half / 25);
    if v.volts {
        steps((5_000_000 * part / (2 * half)) * 4 / 7)
    } else {
        steps(400_000 + 1_600_000 * part / (2 * half))
    }
}

/// Nothing seen: 5.2 V as the HG-C1000 does, or 3 mA. A control program that checks its limits takes both for an error.
pub fn alarm(v: &Variant) -> u16 {
    steps(if v.volts { 5_200_000 * 4 / 7 } else { 300_000 })
}

impl<C: Camera, M: Memory, B: BorrowMut<[i16; PIXELS]>> Sensor for T1<C, M, B> {
    fn who(&self) -> (u8, u8) {
        (1, self.variant.number)
    }

    fn version(&self) -> u16 {
        VERSION
    }

    fn chip(&self) -> [u8; 12] {
        self.memory.chip()
    }

    /// Mean and spread (standard deviation) of the place of the line in 1/4096 pixel. Without a line: the smallest number and the highest spread.
    /// 2^6 pictures take 0.2 s and more, longer than the 50 ms of the contract. The calibrator waits up to 2 s.
    fn raw(&mut self, power: u8) -> (i32, u16, i16) {
        let warm = self.camera.temperature();
        let Ok(first) = self.good() else {
            return (i32::MIN, u16::MAX, warm);
        };
        let (mut sum, mut square) = (0i64, 0i64);
        let n = 1i64 << power.min(8);
        for _ in 0..n {
            let Ok(l) = self.shoot() else {
                return (i32::MIN, u16::MAX, warm);
            };
            let d = i64::from(l.place - first.place);
            sum += d;
            square += d * d;
        }
        let spread = ((square - sum * sum / n) / n).max(0) as u64;
        (first.place + (sum / n) as i32, spread.isqrt().min(65535) as u16, warm)
    }

    /// Ends a hold too: the next thing that N22 reads is the real value.
    fn store(&mut self, table: &Table) -> bool {
        self.hold = None;
        let kept = Kept { table: *table, temperature: self.camera.temperature() };
        let fine = self.memory.write(&kept) && self.memory.read() == Some(kept);
        if fine {
            self.kept = kept;
        }
        fine
    }

    fn value(&mut self) -> (Option<i32>, bool) {
        let place = self.good().ok().map(|l| l.place);
        (place.and_then(|p| self.nanometres(p)), false)
    }

    fn limit(&mut self, _: i32, _: i32) -> bool {
        false
    }

    fn hold(&mut self, value: i32) {
        self.hold = Some(value);
    }
}
