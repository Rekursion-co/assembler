//! What all our own sensors share: the frames on the wire CAL and the table that turns raw numbers into values. See electronics/sensors.md.
//!
//! No chip and no memory manager in here, so the same lines run in the sensor, in the calibrator and in the tests.
#![cfg_attr(not(test), no_std)]

pub const START: u8 = 0xA5;
/// Longest data of a frame, and the frame around it.
pub const DATA: usize = 24;
pub const FRAME: usize = DATA + 5;
/// Points of a table.
pub const POINTS: usize = 32;

/// Why a question was refused. Goes back as the one byte of the answer FF.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum Refused {
    Command = 1,
    Length = 2,
    /// An index that does not exist, fewer than two points, or raw numbers that do not rise or fall all the way.
    Point = 3,
    /// The check number of all points is another one.
    Sum = 4,
    /// The flash does not read back what was written.
    Flash = 5,
}

/// CRC-16/MODBUS, sent low byte first.
pub fn crc16(b: &[u8]) -> u16 {
    b.iter().fold(0xFFFF, |c, x| (0..8).fold(c ^ *x as u16, |c, _| if c & 1 == 1 { c >> 1 ^ 0xA001 } else { c >> 1 }))
}

/// CRC-32 as in Ethernet and zip.
pub fn crc32(b: &[u8]) -> u32 {
    !b.iter().fold(!0, |c, x| (0..8).fold(c ^ *x as u32, |c, _| if c & 1 == 1 { c >> 1 ^ 0xEDB8_8320 } else { c >> 1 }))
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Frame {
    pub command: u8,
    pub len: usize,
    pub data: [u8; DATA],
}

impl Frame {
    pub fn new(command: u8, data: &[u8]) -> Frame {
        let mut f = Frame { command, len: data.len().min(DATA), data: [0; DATA] };
        f.data[..f.len].copy_from_slice(&data[..f.len]);
        f
    }

    pub fn body(&self) -> &[u8] {
        &self.data[..self.len]
    }

    /// Writes the bytes for the wire and gives their number.
    pub fn send(&self, out: &mut [u8; FRAME]) -> usize {
        out[..3].copy_from_slice(&[START, self.command, self.len as u8]);
        out[3..3 + self.len].copy_from_slice(self.body());
        let sum = crc16(&out[..3 + self.len]);
        out[3 + self.len..5 + self.len].copy_from_slice(&sum.to_le_bytes());
        5 + self.len
    }
}

/// Collects bytes until a whole frame with the right check number is there.
#[derive(Clone, Debug)]
pub struct Reader {
    got: [u8; FRAME],
    n: usize,
}

impl Default for Reader {
    fn default() -> Self {
        Reader { got: [0; FRAME], n: 0 }
    }
}

impl Reader {
    /// The wire was silent for 5 ms: what came so far is not a frame.
    pub fn quiet(&mut self) {
        self.n = 0;
    }

    pub fn byte(&mut self, b: u8) -> Option<Frame> {
        self.got[self.n] = b;
        self.n += 1;
        self.look()
    }

    fn look(&mut self) -> Option<Frame> {
        loop {
            // a frame begins with START and has a length that exists. Everything else is thrown away, one byte at a time
            while self.n > 0 && (self.got[0] != START || self.n > 2 && self.got[2] as usize > DATA) {
                self.drop(1);
            }
            let len = self.got[2] as usize;
            if self.n < 3 || self.n < 5 + len {
                return None;
            }
            if crc16(&self.got[..3 + len]).to_le_bytes() == self.got[3 + len..5 + len] {
                let f = Frame::new(self.got[1], &self.got[3..3 + len]);
                self.drop(5 + len);
                return Some(f);
            }
            self.drop(1);
        }
    }

    fn drop(&mut self, k: usize) {
        self.got.copy_within(k..self.n, 0);
        self.n -= k;
    }
}

/// Points from raw number to value, straight lines between them.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Table {
    pub n: usize,
    pub raw: [i32; POINTS],
    pub value: [i32; POINTS],
}

impl Default for Table {
    fn default() -> Self {
        Table { n: 0, raw: [0; POINTS], value: [0; POINTS] }
    }
}

impl Table {
    /// At least two points, and raw numbers that only rise or only fall. Otherwise one raw number would have two values.
    /// No step may be longer than half of all numbers, so that at() cannot run over.
    pub fn sound(&self) -> bool {
        let n = self.n.min(POINTS);
        let (r, v) = (&self.raw[..n], &self.value[..n]);
        let short = |w: &[i32]| w[1].checked_sub(w[0]).is_some_and(|d| d > i32::MIN);
        (2..=POINTS).contains(&self.n)
            && (r.windows(2).all(|w| w[0] < w[1]) || r.windows(2).all(|w| w[0] > w[1]))
            && r.windows(2).chain(v.windows(2)).all(short)
    }

    /// None without a sound table, or when the raw number lies more than a tenth of the last step outside of it.
    pub fn at(&self, raw: i32) -> Option<i32> {
        if !self.sound() {
            return None;
        }
        let up = self.raw[1] > self.raw[0];
        let beyond = |i: usize| if up { raw < self.raw[i] } else { raw > self.raw[i] };
        let i = (1..self.n - 1).find(|i| beyond(*i)).unwrap_or(self.n - 1);
        let (r0, r1) = (self.raw[i - 1] as i64, self.raw[i] as i64);
        let (v0, v1) = (self.value[i - 1] as i64, self.value[i] as i64);
        let (part, whole) = ((raw as i64 - r0) * (r1 - r0).signum(), (r1 - r0).abs());
        if part * 10 < -whole || part * 10 > whole * 11 {
            return None;
        }
        // rounded to the nearest, also below zero. sound() keeps the product inside 64 bits
        let product = (v1 - v0) * part;
        let v = v0 + (product + whole / 2 * product.signum()) / whole;
        i32::try_from(v).ok()
    }

    /// Check number of all points: raw and value of the first, raw and value of the second...
    pub fn sum(&self) -> u32 {
        let mut c = !0u32;
        for i in 0..self.n.min(POINTS) {
            for b in self.raw[i].to_le_bytes().into_iter().chain(self.value[i].to_le_bytes()) {
                c = (0..8).fold(c ^ b as u32, |c, _| if c & 1 == 1 { c >> 1 ^ 0xEDB8_8320 } else { c >> 1 });
            }
        }
        !c
    }
}

/// What the program of a sensor has to give.
pub trait Sensor {
    /// Kind and variant, see the table in sensors.md: T1 = 1, G1 = 2, I1 = 3, F1 = 4.
    fn who(&self) -> (u8, u8);
    fn version(&self) -> u16;
    fn chip(&self) -> [u8; 12];
    /// Mean of 2^`power` measurements, their spread, and the temperature in 0.1 °C.
    fn raw(&mut self, power: u8) -> (i32, u16, i16);
    /// Writes to the flash. True when it reads back right.
    fn store(&mut self, table: &Table) -> bool;
    /// The value now, None without a table, and the state of a switch.
    fn value(&mut self) -> (Option<i32>, bool);
    /// Both limits of a switch. False if this kind has none.
    fn limit(&mut self, on: i32, off: i32) -> bool;
    fn hold(&mut self, value: i32);
}

/// Answers one question. `new` collects the points until they are stored, `now` is the table in use.
pub fn answer(s: &mut impl Sensor, now: &mut Table, new: &mut Table, q: &Frame) -> Frame {
    match reply(s, now, new, q) {
        Ok(f) => f,
        Err(e) => Frame::new(0xFF, &[e as u8]),
    }
}

fn reply(s: &mut impl Sensor, now: &mut Table, new: &mut Table, q: &Frame) -> Result<Frame, Refused> {
    let need = [0, 1, 9, 5, 0, 8, 4, 1];
    let k = (q.command as usize).wrapping_sub(1);
    let want = *need.get(k).ok_or(Refused::Command)?;
    if q.len != want {
        return Err(Refused::Length);
    }
    let long = |i: usize| i32::from_le_bytes([q.data[i], q.data[i + 1], q.data[i + 2], q.data[i + 3]]);
    let mut out = [0u8; DATA];
    let mut n = 0;
    let mut put = |b: &[u8]| {
        out[n..n + b.len()].copy_from_slice(b);
        n += b.len();
    };
    match q.command {
        1 => {
            let (kind, variant) = s.who();
            put(&[kind, variant]);
            put(&s.version().to_le_bytes());
            put(&s.chip());
        }
        2 => {
            let (raw, spread, temperature) = s.raw(q.data[0].min(12));
            put(&raw.to_le_bytes());
            put(&spread.to_le_bytes());
            put(&temperature.to_le_bytes());
        }
        3 => {
            let i = q.data[0] as usize;
            if i >= POINTS {
                return Err(Refused::Point);
            }
            (new.raw[i], new.value[i]) = (long(1), long(5));
            put(&[q.data[0]]);
        }
        4 => {
            new.n = q.data[0] as usize;
            if !new.sound() {
                return Err(Refused::Point);
            }
            if new.sum() != long(1) as u32 {
                return Err(Refused::Sum);
            }
            if !s.store(new) {
                return Err(Refused::Flash);
            }
            *now = *new;
            put(&[0]);
        }
        5 => {
            let (value, on) = s.value();
            put(&value.unwrap_or(i32::MIN).to_le_bytes());
            put(&[on as u8]);
        }
        6 => {
            if !s.limit(long(0), long(4)) {
                return Err(Refused::Command);
            }
            put(&[0]);
        }
        7 => {
            s.hold(long(0));
            put(&[0]);
        }
        _ => {
            let i = q.data[0] as usize;
            if i >= now.n {
                return Err(Refused::Point);
            }
            put(&now.raw[i].to_le_bytes());
            put(&now.value[i].to_le_bytes());
        }
    }
    Ok(Frame::new(q.command | 0x80, &out[..n]))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[derive(Default)]
    struct Fake {
        kept: Option<Table>,
        broken: bool,
    }

    impl Sensor for Fake {
        fn who(&self) -> (u8, u8) {
            (4, 2)
        }
        fn version(&self) -> u16 {
            7
        }
        fn chip(&self) -> [u8; 12] {
            *b"twelve bytes"
        }
        fn raw(&mut self, _: u8) -> (i32, u16, i16) {
            (-5000, 3, 215)
        }
        fn store(&mut self, t: &Table) -> bool {
            self.kept = Some(*t);
            !self.broken
        }
        fn value(&mut self) -> (Option<i32>, bool) {
            (self.kept.and_then(|t| t.at(-5000)), false)
        }
        fn limit(&mut self, _: i32, _: i32) -> bool {
            false
        }
        fn hold(&mut self, _: i32) {}
    }

    fn table(p: &[(i32, i32)]) -> Table {
        let mut t = Table { n: p.len(), ..Table::default() };
        p.iter().enumerate().for_each(|(i, q)| (t.raw[i], t.value[i]) = *q);
        t
    }

    #[test]
    fn check_numbers_are_the_published_ones() {
        assert_eq!(crc16(b"123456789"), 0x4B37);
        assert_eq!(crc32(b"123456789"), 0xCBF4_3926);
        let t = table(&[(1, 2), (3, 4)]);
        let bytes: Vec<u8> = [1i32, 2, 3, 4].iter().flat_map(|v| v.to_le_bytes()).collect();
        assert_eq!(t.sum(), crc32(&bytes));
    }

    #[test]
    fn frames_survive_noise_before_them_and_wrong_bytes_are_dropped() {
        let f = Frame::new(3, &[9, 8, 7, 0xA5, 1]);
        let mut wire = [0; FRAME];
        let n = f.send(&mut wire);
        let mut r = Reader::default();
        let noise = [0xA5, 0x00, 0xFF, 0xA5, 3, 5, 9];
        let got: Vec<_> = noise.iter().chain(&wire[..n]).filter_map(|b| r.byte(*b)).collect();
        assert_eq!(got, [f]);
        for i in 0..n {
            for bit in 0..8 {
                let mut bad = wire;
                bad[i] ^= 1 << bit;
                let mut r = Reader::default();
                assert!(bad[..n].iter().all(|b| r.byte(*b).is_none()), "byte {i} bit {bit}");
            }
        }
    }

    #[test]
    fn the_longest_frame_fits() {
        let f = Frame::new(2, &[0xA5; DATA]);
        let mut wire = [0; FRAME];
        assert_eq!(f.send(&mut wire), FRAME);
        let mut r = Reader::default();
        assert_eq!(wire.iter().filter_map(|b| r.byte(*b)).count(), 1);
    }

    #[test]
    fn tables_give_straight_lines_both_ways_and_nothing_outside() {
        let up = table(&[(0, -100), (100, 0), (300, 1000)]);
        let down = table(&[(300, 1000), (100, 0), (0, -100)]);
        for (raw, v) in [(0, -100), (50, -50), (100, 0), (200, 500), (300, 1000), (-10, -110), (320, 1100)] {
            assert_eq!((up.at(raw), down.at(raw)), (Some(v), Some(v)), "{raw}");
        }
        assert_eq!((up.at(-11), up.at(321), down.at(321), down.at(-11)), (None, None, None, None));
        assert_eq!(table(&[(0, 0), (3, -1)]).at(2), Some(-1), "rounded to the nearest below zero too");
        let far = table(&[(i32::MIN, i32::MAX), (-1, 0), (i32::MAX - 1, i32::MIN + 1)]);
        assert_eq!((far.at(12_344), far.at(-12_346), far.at(i32::MAX)), (Some(-12_345), Some(12_345), Some(i32::MIN)));
        assert!(!table(&[(i32::MIN, 0), (i32::MAX, 1)]).sound());
        assert!(!table(&[(0, 0), (5, 1), (5, 2)]).sound() && !table(&[(0, 0)]).sound() && !Table::default().sound());
    }

    #[test]
    fn a_table_is_only_used_after_it_was_stored() {
        let (mut s, mut now, mut new) = (Fake::default(), Table::default(), Table::default());
        let mut ask = |s: &mut Fake, now: &mut Table, c: u8, d: &[u8]| answer(s, now, &mut new, &Frame::new(c, d));
        assert_eq!(ask(&mut s, &mut now, 1, &[]).body(), b"\x04\x02\x07\x00twelve bytes");
        assert_eq!(ask(&mut s, &mut now, 5, &[]).body()[..4], i32::MIN.to_le_bytes());
        let t = table(&[(-10_000, 0), (0, 44_000)]);
        for i in 0..2 {
            let mut d = vec![i as u8];
            d.extend(t.raw[i].to_le_bytes());
            d.extend(t.value[i].to_le_bytes());
            assert_eq!(ask(&mut s, &mut now, 3, &d).command, 0x83);
        }
        assert_eq!(now, Table::default());
        let store = |sum: u32| [&[2u8][..], &sum.to_le_bytes()].concat();
        assert_eq!(ask(&mut s, &mut now, 4, &store(t.sum() ^ 1)), Frame::new(0xFF, &[Refused::Sum as u8]));
        s.broken = true;
        assert_eq!(ask(&mut s, &mut now, 4, &store(t.sum())), Frame::new(0xFF, &[Refused::Flash as u8]));
        assert_eq!(now, Table::default());
        s.broken = false;
        assert_eq!(ask(&mut s, &mut now, 4, &store(t.sum())), Frame::new(0x84, &[0]));
        assert_eq!(now, t);
        assert_eq!(ask(&mut s, &mut now, 5, &[]).body()[..4], 22_000i32.to_le_bytes());
        assert_eq!(ask(&mut s, &mut now, 8, &[1]).body()[4..], 44_000i32.to_le_bytes());
        for (c, d, why) in [
            (0, &[][..], Refused::Command),
            (9, &[], Refused::Command),
            (2, &[], Refused::Length),
            (3, &[32, 0, 0, 0, 0, 0, 0, 0, 0], Refused::Point),
            (8, &[2], Refused::Point),
            (6, &[0; 8], Refused::Command),
        ] {
            assert_eq!(ask(&mut s, &mut now, c, d), Frame::new(0xFF, &[why as u8]), "command {c}");
        }
    }
}
