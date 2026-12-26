//! I1, the metal switch.
//!
//! The upper coil lies near the parts, the lower one near the bottom of the board. Metal below makes the lower inductance smaller, metal above the upper one.
//! The raw number goes up for one side and down for the other, by the same amount, because the two coils are alike. The table is taken from one side.
//! The switch looks at the distance from the raw number without metal, so it works on both sides.
//!
//! It never switches on by itself when something is missing: no table, no limits, a coil that does not swing.

use sense::{Sensor, Table};

use crate::{Chip, HOLD, Kept, Last, METAL, VERSION, mean};

/// Measurements in the running mean, one every [`PERIOD`] microseconds.
pub const MEAN: usize = 4;
pub const PERIOD: u32 = 250;
/// The two limits have to lie so far apart: 0.4 % of the inductance, or the noise would let the output chatter.
pub const APART: i32 = 40_000 / 10;
/// Measurements that must agree before the output changes.
const AGREE: u8 = 2;
/// The output is off so long after an overload, in ms.
pub const REST: u32 = 100;
/// Measurements after switching on until the output has to be high.
const RISE: u8 = 2;

pub struct Switch<C: Chip> {
    pub chip: C,
    pub kept: Kept,
    last: Last<MEAN>,
    on: bool,
    agree: u8,
    hold: Option<(u32, bool)>,
    guard: Guard,
}

/// Watches the output: high within 0.5 ms, or it is off for 100 ms. The transistors limit the current to 65 mA until then.
#[derive(Clone, Copy, Debug, Default)]
struct Guard {
    waits: u8,
    rest: Option<u32>,
}

impl Guard {
    fn step(&mut self, now: u32, want: bool, high: bool) -> bool {
        if let Some(t) = self.rest {
            if now.wrapping_sub(t) < REST {
                return false;
            }
            self.rest = None;
            self.waits = 0;
        }
        if !want {
            self.waits = 0;
            return false;
        }
        if high {
            self.waits = RISE; // was high once: from now on every low is an overload
        } else if self.waits >= RISE {
            self.rest = Some(now);
            return false;
        } else {
            self.waits += 1;
        }
        true
    }
}

impl<C: Chip> Switch<C> {
    pub fn new(chip: C, kept: Option<Kept>) -> Self {
        let kept = kept.filter(|k| k.table.sound()).unwrap_or_default();
        Switch { chip, kept, last: Last::new(), on: false, agree: 0, hold: None, guard: Guard::default() }
    }

    /// Raw number without metal: the point of the table that is farthest away.
    pub fn away(&self) -> Option<i32> {
        let t = &self.kept.table;
        let i = (0..t.n).max_by_key(|i| t.value[*i])?;
        t.sound().then(|| t.raw[i])
    }

    /// How far the raw number is from the one without metal, and the same for both limits.
    fn limits(&self) -> Option<(i32, i32, i32)> {
        let (away, (on, off)) = (self.away()?, self.kept.limits?);
        Some((away, on.saturating_sub(away).saturating_abs(), off.saturating_sub(away).saturating_abs()))
    }

    /// Call it every [`PERIOD`] microseconds. `high`: there is voltage at the output. Gives the state that the transistor should have.
    pub fn step(&mut self, high: bool) -> bool {
        let now = self.chip.now();
        let got = self.chip.measure();
        self.decide(got);
        let want = match self.hold {
            Some((t, on)) if now.wrapping_sub(t) < HOLD => on,
            _ => {
                self.hold = None;
                self.on
            }
        };
        self.guard.step(now, want, high)
    }

    fn decide(&mut self, got: Option<i32>) {
        let (Some(raw), Some((away, on, off))) = (got, self.limits()) else {
            self.last.clear();
            (self.on, self.agree) = (false, 0);
            return;
        };
        let Some(raw) = self.last.add(raw) else { return };
        let far = raw.saturating_sub(away).saturating_abs();
        let wants = if self.on { far > off } else { far >= on };
        if wants == self.on {
            self.agree = 0;
            return;
        }
        self.agree += 1;
        if self.agree >= AGREE {
            (self.on, self.agree) = (wants, 0);
        }
    }

    pub fn is_on(&self) -> bool {
        self.on
    }

    /// The output is off because of an overload.
    pub fn overloaded(&self) -> bool {
        self.guard.rest.is_some()
    }

    /// It can work: a table and limits are there.
    pub fn ready(&self) -> bool {
        self.limits().is_some()
    }
}

impl<C: Chip> Sensor for Switch<C> {
    fn who(&self) -> (u8, u8) {
        (METAL, 1)
    }

    fn version(&self) -> u16 {
        VERSION
    }

    fn chip(&self) -> [u8; 12] {
        self.chip.number()
    }

    /// At most 256 measurements of 0.1 ms, so that the answer comes in time.
    fn raw(&mut self, power: u8) -> (i32, u16, i16) {
        let (m, spread) = mean(power.min(8), || self.chip.measure());
        (m, spread, self.chip.warm())
    }

    fn store(&mut self, table: &Table) -> bool {
        let kept = Kept { table: *table, limits: None, warm: self.chip.warm() }; // the old limits belong to the old table
        if !self.chip.keep(&kept) {
            return false;
        }
        self.kept = kept;
        true
    }

    /// Distance as the table has it. A mirror at the raw number without metal gives metal on the other side the same distance.
    fn value(&mut self) -> (Option<i32>, bool) {
        let (raw, spread) = mean(4, || self.chip.measure());
        let value = self.away().filter(|_| spread < u16::MAX).and_then(|away| {
            let t = &self.kept.table;
            let up = (0..t.n).any(|i| t.raw[i] > away);
            let far = raw.saturating_sub(away).saturating_abs();
            t.at(if up { away.saturating_add(far) } else { away.saturating_sub(far) })
        });
        (value, self.on)
    }

    /// Both limits on the same side, "on" farther from the number without metal than "off".
    fn limit(&mut self, on: i32, off: i32) -> bool {
        let Some(away) = self.away() else { return false };
        let kept = Kept { limits: Some((on, off)), ..self.kept };
        let (a, b) = (on.saturating_sub(away), off.saturating_sub(away));
        let sound = a.signum() == b.signum()
            && a.saturating_abs() >= b.saturating_abs().saturating_add(APART)
            && b.saturating_abs() >= APART;
        if !sound || !self.chip.keep(&kept) {
            return false;
        }
        self.kept = kept;
        true
    }

    fn hold(&mut self, value: i32) {
        let now = self.chip.now();
        self.hold = Some((now, value != 0));
    }
}
