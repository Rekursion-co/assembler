//! F1, the force button.
//!
//! The force bends a plate over the coil in the middle by some hundredths of a millimetre. The coil at the rim sees nearly the same warmth and nearly none of the
//! bending. The raw number rises with the force. What warmth still does to it is taken off with two fixed numbers for each variant. They come from the calculation
//! in `verify/src/models/force_button.rs`, nobody has measured them.

use sense::{Sensor, Table};

use crate::{Chip, FORCE, HOLD, Kept, Last, VERSION, mean};

/// Measurements in the running mean, one every [`PERIOD`] microseconds.
pub const MEAN: usize = 8;
pub const PERIOD: u32 = 1000;
/// The output is made for this supply and stays in these limits, all in uV. FX29: 0.5 V without a force, 4.5 V at the full force.
pub const ZERO_UV: i32 = 500_000;
pub const SPAN_UV: i32 = 4_000_000;
const LEAST_UV: i32 = 300_000;
const MOST_UV: i32 = 4_800_000;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Variant {
    pub number: u8,
    /// Force at 4.5 V, in mN.
    pub range: i32,
    /// Raw number for 1 °C: what it rises by itself without a force.
    pub zero: i32,
    /// ppm for 1 °C: what the slope rises.
    pub slope: i32,
}

/// Zero and slope are calculated in `verify/src/models/force_button.rs`: the middle between boards that grow by 12 and by 18 ppm for 1 °C.
pub const VARIANTS: [Variant; 3] = [
    Variant { number: 1, range: 44_000, zero: -254, slope: 167 },
    Variant { number: 2, range: 222_000, zero: -206, slope: 193 },
    Variant { number: 3, range: 890_000, zero: -157, slope: 220 },
];

/// Warmth of the chip at which nothing is taken off, in 0.1 °C.
pub const CALM: i16 = 300;

pub struct Button<C: Chip> {
    pub chip: C,
    pub variant: Variant,
    pub kept: Kept,
    last: Last<MEAN>,
    warm: i16,
    now: Option<i32>,
    hold: Option<(u32, i32)>,
}

impl<C: Chip> Button<C> {
    pub fn new(mut chip: C, variant: Variant, kept: Option<Kept>) -> Self {
        let kept = kept.filter(|k| k.table.sound()).unwrap_or_default();
        let warm = chip.warm();
        Button { chip, variant, kept, last: Last::new(), warm, now: None, hold: None }
    }

    /// Takes off what the raw number rises by itself.
    fn calm(&self, raw: i32) -> i32 {
        (i64::from(raw) - i64::from(self.variant.zero) * i64::from(self.warm - CALM) / 10) as i32
    }

    /// Outside of the table it shows its end, up to the limits of the output: a press that goes too far must not read as nothing.
    fn force(&self, raw: i32) -> Option<i32> {
        let t = &self.kept.table;
        if !t.sound() {
            return None;
        }
        if let Some(v) = t.at(raw) {
            // the plate is softer when it is warm. The table is right for the warmth in which it was taken
            let warmer = i64::from(self.warm - self.kept.warm);
            return Some((i64::from(v) - i64::from(v) * i64::from(self.variant.slope) * warmer / 10_000_000) as i32);
        }
        let (a, b) = ((t.raw[0], t.value[0]), (t.raw[t.n - 1], t.value[t.n - 1]));
        let near = if raw.abs_diff(a.0) < raw.abs_diff(b.0) { a } else { b };
        let beyond = self.variant.range / 8; // 5.0 V or 0 V, the limits of the output cut it
        Some(if near.1 > self.variant.range / 2 { self.variant.range + beyond } else { -beyond })
    }

    /// One measurement. Gives the voltage that the output has to show, in uV.
    pub fn step(&mut self) -> i32 {
        let now = self.chip.now();
        self.warm = self.chip.warm();
        let got = self.chip.measure();
        self.now = match got {
            Some(raw) => {
                let raw = self.calm(raw);
                self.last.add(raw).and_then(|m| self.force(m))
            }
            None => {
                self.last.clear();
                None
            }
        };
        match self.hold {
            Some((t, v)) if now.wrapping_sub(t) < HOLD => volts(&self.variant, v),
            _ => {
                self.hold = None;
                self.now.map_or(0, |v| volts(&self.variant, v))
            }
        }
    }

    pub fn ready(&self) -> bool {
        self.kept.table.sound()
    }
}

pub fn volts(v: &Variant, force: i32) -> i32 {
    let uv = i64::from(ZERO_UV) + i64::from(force) * i64::from(SPAN_UV) / i64::from(v.range);
    uv.clamp(i64::from(LEAST_UV), i64::from(MOST_UV)) as i32
}

/// Steps of the pulse for a voltage at the output: `full` steps give the supply of the chip, and the amplifier makes 1.51 times of it.
pub fn pulse(uv: i32, supply_mv: u32, full: u32) -> u32 {
    let whole = u64::from(supply_mv.max(1)) * 1510;
    ((uv.max(0) as u64 * u64::from(full) + whole / 2) / whole).min(u64::from(full)) as u32
}

impl<C: Chip> Sensor for Button<C> {
    fn who(&self) -> (u8, u8) {
        (FORCE, self.variant.number)
    }

    fn version(&self) -> u16 {
        VERSION
    }

    fn chip(&self) -> [u8; 12] {
        self.chip.number()
    }

    /// At most 64 measurements of 0.55 ms, so that the answer comes in time.
    fn raw(&mut self, power: u8) -> (i32, u16, i16) {
        self.warm = self.chip.warm();
        let (m, spread) = mean(power.min(6), || self.chip.measure());
        (if spread == u16::MAX { m } else { self.calm(m) }, spread, self.warm)
    }

    fn store(&mut self, table: &Table) -> bool {
        let kept = Kept { table: *table, limits: None, warm: self.warm };
        if !self.chip.keep(&kept) {
            return false;
        }
        self.kept = kept;
        self.hold = None; // whoever stores a table wants to see it work
        self.last.clear();
        true
    }

    fn value(&mut self) -> (Option<i32>, bool) {
        (self.now, false)
    }

    fn limit(&mut self, _: i32, _: i32) -> bool {
        false
    }

    fn hold(&mut self, value: i32) {
        let now = self.chip.now();
        self.hold = Some((now, value));
    }
}
