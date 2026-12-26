//! Everything that C1 measures and switches.

use crate::job::Job;

/// Constants that stay in the flash, as they stand in the registers from 0x0600 on, and the address.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Constants {
    /// Range of both references in mN and their reading there in nV/V.
    pub cell: [(i32, i32); 2],
    /// ppm and uV
    pub out: (i32, i32),
    /// ppm and nA
    pub ring: (i32, i32),
    /// ppm
    pub bridge: [i32; 2],
    pub address: u16,
}

/// The references as their pages describe them: Phidgets 3138 with 100 kg and an assumed 2 mV/V, Phidgets 3133 with 5 kg and 1 mV/V. The certificates replace them.
pub const FRESH: Constants = Constants {
    cell: [(980_665, 2_000_000), (49_033, 1_000_000)],
    out: (0, 0),
    ring: (0, 0),
    bridge: [0, 0],
    address: 247,
};

/// A finished conversion.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Got {
    /// bridge 0 or 1, amplified 128 times, measured against its own supply
    Cell(usize, i32),
    /// contact 3 behind 50 kOhm over 47 kOhm, against 2.5 V
    Out(i32),
    /// 100 Ohm at contact 5, against 2.5 V
    Ring(i32),
    /// 0.1 Ohm in the 0 V of the nest, amplified 4 times, against 2.5 V
    Shunt(i32),
}

/// What the chip sees every millisecond.
#[derive(Clone, Copy, Debug, Default)]
pub struct Seen {
    pub now: u32,
    /// Counts of the scale, 1 um each.
    pub count: i32,
    /// Count at the last mark Z, if one has passed.
    pub mark: Option<i32>,
    /// mV
    pub nest: u32,
    pub out: u32,
    pub feed: u32,
    /// Voltage at the general output, mV.
    pub power: u32,
    pub x1: bool,
    pub x2: bool,
    pub wire: bool,
    /// 0.1 °C
    pub warm: i16,
}

/// What the chip has to switch.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Do {
    /// 0 off, 1 is 5 V, 2 is 24 V
    pub nest: u16,
    pub output: bool,
    /// Bridge that is measured most of the time.
    pub cell: usize,
}

/// Faults, bits of register 0x0013.
pub mod fault {
    pub const NEST: u16 = 1;
    pub const SCALE: u16 = 1 << 1;
    pub const SILENT: u16 = 1 << 2;
    pub const OPEN: u16 = 1 << 3;
    pub const FEED: u16 = 1 << 4;
    pub const CONSTANTS: u16 = 1 << 5;
    pub const OUTPUT: u16 = 1 << 6;
}

/// Highest current into the nest in 10 uA.
pub const NEST_MOST: u16 = 6000;
/// The two transistors hold the current at about 65 mA. A sensor may take this long to fill its capacitors, in ms.
pub const NEST_FILLS: u32 = 10;
/// OUT counts as high above the first and as low below the second, in mV.
const HIGH: u32 = 11_000;
const LOW: u32 = 5_000;

/// Sum, number, lowest and highest of one quantity.
#[derive(Clone, Copy, Debug)]
pub struct Sum {
    all: i64,
    pub n: i32,
    low: i32,
    high: i32,
}

impl Sum {
    pub const NONE: Sum = Sum { all: 0, n: 0, low: i32::MAX, high: i32::MIN };

    pub fn add(&mut self, x: i32) {
        self.all += i64::from(x);
        self.n += 1;
        self.low = self.low.min(x);
        self.high = self.high.max(x);
    }

    pub fn mean(&self) -> Option<i32> {
        (self.n > 0).then(|| crate::part(self.all, 1, i64::from(self.n)) as i32)
    }

    pub fn spread(&self) -> i32 {
        if self.n > 0 { self.high.saturating_sub(self.low) } else { 0 }
    }
}

/// One set of readings over the same time.
#[derive(Clone, Copy, Debug)]
pub struct Set {
    pub cell: [Sum; 2],
    pub out: Sum,
    pub ring: Sum,
    pub shunt: Sum,
    pub scale: Sum,
}

impl Set {
    pub const NONE: Set =
        Set { cell: [Sum::NONE; 2], out: Sum::NONE, ring: Sum::NONE, shunt: Sum::NONE, scale: Sum::NONE };
}

pub struct Card {
    pub fixed: Constants,
    pub seen: Seen,
    pub want: Do,
    /// Constants from the flash were sound.
    pub known: bool,
    faults: u16,
    /// Averaging time in ms.
    pub time: u16,
    /// Set that grows, and when it began.
    grows: (Set, u32),
    /// Last finished values, in the units of the registers.
    pub bridge: [i32; 2],
    pub out: i32,
    pub ring: i32,
    pub shunt: i32,
    pub force_spread: i32,
    pub readings: u16,
    pub zero: [i32; 2],
    /// Scale: register minus counts, in nm.
    shift: i32,
    pub index: Option<i32>,
    marks: [Option<i32>; 4],
    pub moved: bool,
    start: Option<i32>,
    pub rise_at: i32,
    pub fall_at: i32,
    pub edges: u16,
    pub high: bool,
    /// When nest and output came under suspicion.
    weak: Option<u32>,
    sags: Option<u32>,
    heard: [u32; 2],
    pub job: Job,
}

impl Card {
    pub fn new(kept: Option<Constants>) -> Card {
        Card {
            fixed: kept.unwrap_or(FRESH),
            seen: Seen::default(),
            want: Do::default(),
            known: kept.is_some(),
            faults: 0,
            time: 200,
            grows: (Set::NONE, 0),
            bridge: [0; 2],
            out: 0,
            ring: 0,
            shunt: 0,
            force_spread: 0,
            readings: 0,
            zero: [0; 2],
            shift: 0,
            index: None,
            marks: [None; 4],
            moved: false,
            start: None,
            rise_at: 0,
            fall_at: 0,
            edges: 0,
            high: false,
            weak: None,
            sags: None,
            heard: [0; 2],
            job: Job::new(),
        }
    }

    /// nV/V of a bridge: the full scale of the converter is 1 V/V / 128.
    fn nv(&self, i: usize, code: i32) -> i32 {
        let raw = crate::part(i64::from(code), 1_000_000_000, 1 << 30);
        (raw + crate::part(raw, i64::from(self.fixed.bridge[i]), 1_000_000)) as i32
    }

    fn uv(&self, code: i32) -> i32 {
        // 2.5 V are 2^23 steps, and OUT is divided by (50 + 47) / 47
        let raw = crate::part(i64::from(code), 2_500_000 * 97, 47 << 23);
        (raw + crate::part(raw, i64::from(self.fixed.out.0), 1_000_000)) as i32 + self.fixed.out.1
    }

    fn na(&self, code: i32) -> i32 {
        // 100 Ohm: 1 uV is 10 nA
        let raw = crate::part(i64::from(code), 25_000_000, 1 << 23);
        (raw + crate::part(raw, i64::from(self.fixed.ring.0), 1_000_000)) as i32 + self.fixed.ring.1
    }

    /// Current into the nest in 10 uA: 1 uV at 0.1 Ohm.
    fn tens(code: i32) -> i32 {
        crate::part(i64::from(code), 625_000, 1 << 23) as i32
    }

    /// Force in mN without its zero.
    pub fn force(&self, i: usize, nv: i32) -> i32 {
        let (mn, full) = self.fixed.cell[i];
        crate::part(i64::from(nv), i64::from(mn), i64::from(full.max(1))) as i32 - self.zero[i]
    }

    /// The force that the registers show.
    pub fn force_now(&self) -> i32 {
        self.force(self.want.cell, self.bridge[self.want.cell])
    }

    pub fn tare(&mut self) {
        let i = self.want.cell;
        self.zero[i] += self.force_now();
    }

    /// Place on the scale in nm.
    pub fn place(&self) -> i32 {
        self.seen.count.wrapping_mul(1000).wrapping_add(self.shift)
    }

    pub fn set_place(&mut self, nm: i32) {
        self.shift = nm.wrapping_sub(self.seen.count.wrapping_mul(1000));
    }

    pub fn converted(&mut self, g: Got) {
        // the converter shows its highest number when a wire of the bridge is open
        let full = |c: i32| !(-8_388_600..=8_388_600).contains(&c);
        let now = self.seen.now;
        match g {
            Got::Cell(i, c) => {
                self.heard[0] = now;
                self.mark(fault::OPEN, i == self.want.cell && full(c));
                let nv = self.nv(i, c);
                self.grows.0.cell[i].add(nv);
                self.job.set.cell[i].add(nv);
            }
            Got::Out(c) => {
                self.heard[1] = now;
                let uv = self.uv(c);
                self.grows.0.out.add(uv);
                self.job.set.out.add(uv);
            }
            Got::Ring(c) => {
                let na = self.na(c);
                self.grows.0.ring.add(na);
                self.job.set.ring.add(na);
            }
            Got::Shunt(c) => {
                let i = Card::tens(c);
                self.grows.0.shunt.add(i);
                // one single high reading may be the filling of a capacitor
                if i > i32::from(NEST_MOST) && self.want.nest != 0 && self.shunt > i32::from(NEST_MOST) {
                    self.trip();
                }
                self.shunt = i;
            }
        }
    }

    fn mark(&mut self, bit: u16, on: bool) {
        self.faults = if on { self.faults | bit } else { self.faults & !bit };
    }

    fn trip(&mut self) {
        self.want.nest = 0;
        self.faults |= fault::NEST;
    }

    pub fn faults(&self) -> u16 {
        self.faults
    }

    /// Switches the nest. Takes an old fault away.
    pub fn feed(&mut self, nest: u16) {
        self.mark(fault::NEST, false);
        (self.want.nest, self.weak, self.shunt) = (nest, None, 0);
    }

    pub fn output(&mut self, on: bool) {
        self.mark(fault::OUTPUT, false);
        (self.want.output, self.sags) = (on, None);
    }

    /// Once every millisecond.
    pub fn tick(&mut self, s: Seen) {
        self.seen = s;
        let first = *self.start.get_or_insert(s.count);
        self.moved |= first != s.count;
        let place = self.place();
        self.job.set.scale.add(place);
        self.grows.0.scale.add(place);
        self.marks_of(s.mark);
        if self.high != if self.high { s.out > LOW } else { s.out > HIGH } {
            self.high = !self.high;
            *(if self.high { &mut self.rise_at } else { &mut self.fall_at }) = place;
            self.edges = self.edges.wrapping_add(1);
        }
        self.guard();
        let (set, since) = self.grows;
        if s.now.wrapping_sub(since) >= u32::from(self.time) && set.out.n > 0 {
            for i in 0..2 {
                self.bridge[i] = set.cell[i].mean().unwrap_or(self.bridge[i]);
            }
            self.out = set.out.mean().unwrap_or(self.out);
            self.ring = set.ring.mean().unwrap_or(self.ring);
            let c = self.want.cell;
            let (mn, full) = self.fixed.cell[c];
            self.force_spread =
                crate::part(i64::from(set.cell[c].spread()), i64::from(mn), i64::from(full.max(1))) as i32;
            self.readings = self.readings.wrapping_add(1);
            self.grows = (Set::NONE, s.now);
        }
    }

    /// A mark has to come at the same count every time, or the scale has lost some.
    fn marks_of(&mut self, mark: Option<i32>) {
        let Some(m) = mark else { return };
        self.index = Some(m.wrapping_mul(1000).wrapping_add(self.shift));
        let near = self.marks.iter().flatten().find(|k| (*k - m).abs() < 200);
        match near {
            Some(k) => {
                let lost = (k - m).abs() > 2;
                self.faults |= if lost { fault::SCALE } else { 0 };
            }
            None => {
                if let Some(free) = self.marks.iter_mut().find(|k| k.is_none()) {
                    *free = Some(m);
                }
            }
        }
    }

    fn guard(&mut self) {
        let s = self.seen;
        self.mark(fault::FEED, s.feed < 20_000);
        self.mark(fault::CONSTANTS, !self.known);
        self.mark(fault::SILENT, self.heard.iter().any(|t| s.now.wrapping_sub(*t) > 200));
        // the nest: its voltage breaks down when the transistors hold the current
        let least = match self.want.nest {
            1 => 4000,
            2 => s.feed * 3 / 4,
            _ => 0,
        };
        if s.nest >= least {
            self.weak = None;
        } else if s.now.wrapping_sub(*self.weak.get_or_insert(s.now)) >= NEST_FILLS {
            self.trip();
        }
        if !self.want.output || s.power > s.feed / 2 {
            self.sags = None;
        } else if s.now.wrapping_sub(*self.sags.get_or_insert(s.now)) >= 20 {
            self.want.output = false;
            self.faults |= fault::OUTPUT;
        }
    }

    /// Register 0x0010.
    pub fn inputs(&self) -> u16 {
        let s = &self.seen;
        [self.high, self.moved, self.index.is_some(), s.x1, s.x2, s.wire]
            .into_iter()
            .enumerate()
            .fold(0, |w, (i, on)| w | u16::from(on) << i)
    }
}
