//! The light gate G1 without its chip: finds the beat of the lamp in the light, decides, and looks after the output.
//!
//! The lamp flashes 5 us every 120 us. The converter takes a number every 2 us, so 60 numbers hold one flash. Sender and
//! receiver have no common clock, therefore the receiver looks for a flash that comes back at the same place in each window.
#![cfg_attr(not(test), no_std)]

use sense::{Sensor, Table};

pub const VERSION: u16 = 1;
/// Numbers of one period of the lamp.
pub const WINDOW: usize = 60;
/// Period of the lamp and length of a flash in microseconds.
pub const PERIOD: u32 = 120;
pub const FLASH: u32 = 5;
/// Windows that one decision looks at. With the one in which the light changes and the time for the answer: 0.42 ms at most.
pub const WINDOWS: usize = 2;
/// Parts of a step of the converter in the raw number.
pub const FINE: i32 = 64;
/// A number above this means that the eye is full of other light.
pub const FULL: u16 = 3900;
/// The table calls it 1000 when so much light arrives: 100 nW on each square millimetre through a beam, white card at 15 mm for a surface.
pub const UNIT: i32 = 1000;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum Variant {
    /// Only sends. Its output says that it is tested and sends.
    Sender = 1,
    /// Takes the beam of a sender. Output on when the beam is broken: dark-ON, as EX-19B.
    Receiver = 2,
    /// Lamp and eye side by side. Output on when a surface is near: light-ON, as EX-14A.
    Surface = 3,
}

/// Place in a window. The processor cannot divide, and this runs 57 times in 120 us.
fn round(i: usize) -> usize {
    if i >= WINDOW { i - WINDOW } else { i }
}

/// Numbers from the flash to the light before and after it, which is taken off: 10 us.
const SIDE: usize = 5;

/// Finds the flash in windows of 60 numbers.
#[derive(Clone, Debug, Default)]
pub struct Beat {
    /// The end of the window before.
    tail: [u16; 2 * SIDE],
    place: usize,
    run: u8,
    heights: [i32; WINDOWS],
    /// Height of a flash that came at a new place. It counts as soon as the next one comes there too.
    first: i32,
    at: usize,
    /// True while the eye is full of other light.
    pub blind: bool,
}

impl Beat {
    /// Takes one window and gives the height of the flash above the light 10 us before and after it, mean of the last two windows, in
    /// 1/64 step. So a lamp that swings slowly comes off by itself, whatever its height.
    pub fn feed(&mut self, w: &[u16; WINDOW]) -> i32 {
        let mut all = [0i32; WINDOW + 2 * SIDE];
        for (a, v) in all.iter_mut().zip(self.tail.iter().chain(w)) {
            *a = i32::from(*v);
        }
        self.tail.copy_from_slice(&w[WINDOW - 2 * SIDE..]);
        // twice the height at each place
        let high = |k: usize| 2 * all[k + SIDE] - all[k] - all[k + 2 * SIDE];
        let (mut top, mut place) = (i32::MIN, 0);
        for k in 0..WINDOW {
            let h = high(k);
            if h > top {
                (top, place) = (h, k);
            }
        }
        self.blind = all[2 * SIDE..].iter().sum::<i32>() > i32::from(FULL) * WINDOW as i32;
        // a lamp that swings fast has more than one top in a window, and so has noise. A flash has one
        let other = (4..WINDOW - 3).map(|k| high(round(place + k))).max().unwrap_or(0);
        let alone = other * 3 <= top * 2;
        // the clocks of two sensors differ by 2 % at most: 1.3 places in one period
        let far = round(place + WINDOW - self.place);
        self.run = if far <= 2 || far >= WINDOW - 2 { (self.run + 1).min(8) } else { 0 };
        self.place = place;
        let height = if alone && !self.blind { top * FINE / 2 } else { 0 };
        if self.run > 0 && height > 0 {
            self.heights[self.at] = height;
            if self.first > 0 {
                self.heights[if self.at == 0 { WINDOWS - 1 } else { self.at - 1 }] = self.first;
            }
            self.first = 0;
        } else {
            self.heights[self.at] = 0;
            self.first = height;
        }
        self.at = if self.at + 1 == WINDOWS { 0 } else { self.at + 1 };
        self.heights.iter().sum::<i32>() / WINDOWS as i32
    }
}

/// Lamp, eye, thermometer and output.
pub trait Front {
    /// The next 60 numbers of the converter, one every 2 us.
    fn window(&mut self) -> [u16; WINDOW];
    /// In 0.1 °C.
    fn temperature(&mut self) -> i16;
}

pub trait Memory {
    fn chip(&self) -> [u8; 12];
    fn read(&self) -> Option<Kept>;
    fn write(&mut self, kept: &Kept) -> bool;
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Kept {
    pub table: Table,
    /// Light becomes "there" above `on` and "gone" below `off`, in thousandths of the unit.
    pub on: i32,
    pub off: i32,
}

/// The output with its guard: a short takes it off for 20 ms.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Guard {
    low: u8,
    rest: u16,
}

/// Windows of rest after a short.
pub const REST: u16 = 167;

impl Guard {
    /// `want`: the output has to be on. `high`: the wire was above 5 V in the last window. Gives what the transistor has to do.
    pub fn step(&mut self, want: bool, high: bool) -> bool {
        if self.rest > 0 {
            self.rest -= 1;
            return false;
        }
        self.low = if want && !high { self.low + 1 } else { 0 };
        if self.low > 2 {
            *self = Guard { low: 0, rest: REST };
            return false;
        }
        want
    }
}

pub struct G1<F, M> {
    pub front: F,
    pub memory: M,
    pub variant: Variant,
    pub kept: Kept,
    beat: Beat,
    /// Light is there.
    pub light: bool,
    pub raw: i32,
}

impl<F: Front, M: Memory> G1<F, M> {
    pub fn new(front: F, memory: M, variant: Variant) -> Self {
        let kept = memory.read().filter(|k| k.table.sound()).unwrap_or_default();
        G1 { front, memory, variant, kept, beat: Beat::default(), light: false, raw: 0 }
    }

    /// One window of 120 us. True when the output has to be on.
    pub fn step(&mut self) -> bool {
        if self.variant == Variant::Sender {
            return self.kept.table.sound();
        }
        let w = self.front.window();
        self.raw = self.beat.feed(&w);
        let Some(v) = self.level() else {
            return false; // never calibrated: never on
        };
        self.light = v > if self.light { self.kept.off } else { self.kept.on };
        match self.variant {
            Variant::Surface => self.light,
            _ => !self.light,
        }
    }

    /// Light in thousandths of the unit. More light than the table knows is still a lot of light.
    fn level(&self) -> Option<i32> {
        let t = &self.kept.table;
        if !t.sound() {
            return None;
        }
        let last = t.n - 1;
        let brighter = if t.raw[last] > t.raw[0] { last } else { 0 };
        Some(t.at(self.raw).unwrap_or(if self.raw > t.raw[brighter] { t.value[brighter] } else { 0 }))
    }
}

impl<F: Front, M: Memory> Sensor for G1<F, M> {
    fn who(&self) -> (u8, u8) {
        (2, self.variant as u8)
    }

    fn version(&self) -> u16 {
        VERSION
    }

    fn chip(&self) -> [u8; 12] {
        self.memory.chip()
    }

    fn raw(&mut self, power: u8) -> (i32, u16, i16) {
        let warm = self.front.temperature();
        if self.variant == Variant::Sender {
            return (0, 0, warm);
        }
        let mut beat = Beat::default();
        for _ in 0..WINDOWS + 2 {
            beat.feed(&self.front.window());
        }
        let n = 1i64 << power.min(12);
        let (mut sum, mut square) = (0i64, 0i64);
        for _ in 0..n {
            let v = i64::from(beat.feed(&self.front.window()));
            sum += v;
            square += v * v;
        }
        let mean = sum / n;
        let spread = (square / n - mean * mean).max(0) as u64;
        ((mean as i32).max(0), spread.isqrt().min(65535) as u16, warm)
    }

    fn store(&mut self, table: &Table) -> bool {
        let kept = Kept { table: *table, ..self.kept };
        self.write(kept)
    }

    fn value(&mut self) -> (Option<i32>, bool) {
        let mut on = false;
        for _ in 0..WINDOWS + 2 {
            on = self.step();
        }
        (if self.variant == Variant::Sender { None } else { self.level() }, on)
    }

    /// Both in thousandths of the unit. `on` has to be the larger one.
    fn limit(&mut self, on: i32, off: i32) -> bool {
        self.variant != Variant::Sender && on > off && off > 0 && self.write(Kept { on, off, ..self.kept })
    }

    /// The output of a switch is tested with the lamp and the flag, not with a number.
    fn hold(&mut self, _: i32) {}
}

impl<F: Front, M: Memory> G1<F, M> {
    fn write(&mut self, kept: Kept) -> bool {
        let fine = self.memory.write(&kept) && self.memory.read() == Some(kept);
        if fine {
            self.kept = kept;
        }
        fine
    }
}
