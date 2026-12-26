//! Jobs: they ask the sensor over the wire CAL and pair its answers with scale, force or a given value. See `../jobs.csv`.

use sense::{Frame, POINTS, Reader, Table};

use crate::card::{Card, Set, fault};
use crate::{OUTPUTS, Output, part};

/// Longest time for question and answer in ms: 50 ms to think, 10 ms for the bytes, and some more.
const PATIENCE: u32 = 80;
const TRIES: u8 = 3;
/// After a new value the output of a sensor needs this long to settle, in ms.
const SETTLE: u32 = 300;

/// Reasons, register 0x0202.
pub mod why {
    pub const NO_ANSWER: u16 = 10;
    pub const BAD_ANSWER: u16 = 11;
    pub const REFUSED: u16 = 12;
    pub const NOT_STILL: u16 = 13;
    pub const NOISY: u16 = 14;
    pub const NOT_RISING: u16 = 15;
    pub const NOT_KEPT: u16 = 16;
    pub const NO_SUPPLY: u16 = 17;
    pub const NO_REFERENCE: u16 = 18;
    pub const OUT_OF_RANGE: u16 = 19;
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Point {
    pub raw: i32,
    pub value: i32,
    /// Error of the mean, in raw numbers.
    pub spread: u16,
    /// 0.1 °C
    pub warm: i16,
    /// Voltage at contact 3 in 0.1 mV.
    pub out: u16,
    pub taken: bool,
}

/// One question on the wire.
#[derive(Clone, Copy, Debug)]
enum Talk {
    Quiet,
    /// question, since when, tries left, something came that was not a frame
    Asked(Frame, u32, u8, bool),
    Heard(Frame),
    Failed(u16),
}

pub struct Job {
    pub number: u16,
    /// 0 idle, 1 at work, 2 done, 3 failed
    pub state: u16,
    pub why: u16,
    /// What the program of the line gives, registers 0x0203 to 0x020A.
    pub index: u16,
    pub given: (i32, i32),
    pub source: u16,
    pub points: u16,
    pub means: u16,
    // answers
    pub who: (u8, u8, u16, [u8; 12]),
    pub raw: i32,
    pub raw_spread: u16,
    pub raw_warm: i16,
    pub paired: i32,
    pub value: i32,
    pub switched: bool,
    pub error: i32,
    pub out: i32,
    pub ring: i32,
    pub table: [Point; POINTS],
    /// The values already stand for the voltages that the sensor really gives.
    trimmed: bool,
    /// Free frames.
    pub free: Option<Frame>,
    pub answer: Option<Frame>,
    /// Readings since the job began to average.
    pub set: Set,
    phase: u8,
    step: usize,
    since: u32,
    sum: (i64, i64),
    first: i32,
    ends: [i32; 2],
    talk: Talk,
    reader: Reader,
    say: Option<Frame>,
}

/// What a step of a job says.
enum Next {
    Wait,
    Done,
    Fail(u16),
}

impl Job {
    pub fn new() -> Job {
        Job {
            number: 0,
            state: 0,
            why: 0,
            index: 0,
            given: (0, 0),
            source: 0,
            points: 2,
            means: 6,
            who: (0, 0, 0, [0; 12]),
            raw: 0,
            raw_spread: 0,
            raw_warm: 0,
            paired: 0,
            value: 0,
            switched: false,
            error: 0,
            out: 0,
            ring: 0,
            table: [Point::default(); POINTS],
            trimmed: false,
            free: None,
            answer: None,
            set: Set::NONE,
            phase: 0,
            step: 0,
            since: 0,
            sum: (0, 0),
            first: 0,
            ends: [0; 2],
            talk: Talk::Quiet,
            reader: Reader::default(),
            say: None,
        }
    }

    /// The frame that the chip has to send now.
    pub fn say(&mut self) -> Option<Frame> {
        self.say.take()
    }

    /// A byte from the wire.
    pub fn heard(&mut self, b: u8) {
        let Talk::Asked(q, _, _, noise) = &mut self.talk else { return };
        *noise = true;
        let Some(f) = self.reader.byte(b) else { return };
        if f.command == q.command | 0x80 {
            self.talk = Talk::Heard(f);
        } else if f.command == 0xFF {
            self.talk = Talk::Failed(why::REFUSED);
        }
    }

    pub fn output(&self) -> Option<Output> {
        OUTPUTS.into_iter().find(|o| (o.kind, o.variant) == (self.who.0, self.who.1))
    }

    pub fn write_point(&mut self, i: usize, p: Point) {
        self.table[i] = p;
        self.trimmed = false;
    }

    /// Asks and waits. None: not yet.
    fn ask(&mut self, now: u32, command: u8, data: &[u8]) -> Option<Result<Frame, u16>> {
        match self.talk {
            Talk::Quiet => {
                let f = Frame::new(command, data);
                self.reader.quiet();
                (self.talk, self.say) = (Talk::Asked(f, now, TRIES - 1, false), Some(f));
                None
            }
            Talk::Asked(_, t, _, _) if now.wrapping_sub(t) < PATIENCE => None,
            Talk::Asked(f, _, left, noise) => {
                self.reader.quiet();
                if left > 0 {
                    (self.talk, self.say) = (Talk::Asked(f, now, left - 1, noise), Some(f));
                    return None;
                }
                self.talk = Talk::Quiet;
                Some(Err(if noise { why::BAD_ANSWER } else { why::NO_ANSWER }))
            }
            Talk::Heard(f) => {
                self.talk = Talk::Quiet;
                Some(Ok(f))
            }
            Talk::Failed(w) => {
                self.talk = Talk::Quiet;
                Some(Err(w))
            }
        }
    }
}

impl Default for Job {
    fn default() -> Self {
        Job::new()
    }
}

fn long(f: &Frame, i: usize) -> i32 {
    i32::from_le_bytes([f.data[i], f.data[i + 1], f.data[i + 2], f.data[i + 3]])
}

fn short(f: &Frame, i: usize) -> u16 {
    u16::from_le_bytes([f.data[i], f.data[i + 1]])
}

macro_rules! ask {
    ($c:expr, $command:expr, $data:expr) => {
        match $c.job.ask($c.seen.now, $command, $data) {
            None => return Next::Wait,
            Some(Err(w)) => return Next::Fail(w),
            Some(Ok(f)) => f,
        }
    };
}

impl Card {
    /// Starts a job. 0 stops the one of now.
    pub fn start(&mut self, number: u16) {
        let j = &mut self.job;
        (j.number, j.why, j.phase, j.step) = (number, 0, 0, 0);
        (j.talk, j.say, j.free) = (Talk::Quiet, None, None);
        j.state = if number == 0 { 0 } else { 1 };
    }

    /// Once every millisecond, after [`Card::tick`].
    pub fn work(&mut self) {
        if self.job.state != 1 {
            self.free();
            return;
        }
        let supplied = self.want.nest != 0;
        let next = match self.job.number {
            n if n != 9 && !supplied => {
                let _ = n;
                Next::Fail(why::NO_SUPPLY)
            }
            1 => self.who(),
            2 => self.point(),
            3 => self.store(),
            4 => self.trim(),
            5 => self.hold(),
            6 => self.limit(),
            7 => self.value(),
            8 => self.raw(),
            9 => {
                let from = usize::from(self.job.index).min(POINTS);
                self.job.table[from..].fill(Point::default());
                self.job.trimmed = false;
                Next::Done
            }
            _ => Next::Fail(why::REFUSED),
        };
        match next {
            Next::Wait => {}
            Next::Done => self.job.state = 2,
            Next::Fail(w) => (self.job.state, self.job.why) = (3, w),
        }
    }

    fn free(&mut self) {
        let Some(f) = self.job.free else { return };
        if let Some(got) = self.job.ask(self.seen.now, f.command, f.body()) {
            self.job.free = None;
            self.job.answer = got.ok();
        }
    }

    fn who(&mut self) -> Next {
        let f = ask!(self, 1, &[]);
        if f.len != 16 {
            return Next::Fail(why::BAD_ANSWER);
        }
        let mut chip = [0; 12];
        chip.copy_from_slice(&f.data[4..16]);
        self.job.who = (f.data[0], f.data[1], short(&f, 2), chip);
        Next::Done
    }

    /// Reads the raw number again and again until the averaging time is over. The reference is averaged over the same time.
    fn gather(&mut self) -> Result<bool, u16> {
        let now = self.seen.now;
        let j = &mut self.job;
        if j.phase == 0 {
            (j.set, j.since, j.sum, j.step, j.phase) = (Set::NONE, now, (0, 0), 0, 1);
        }
        let means = j.means as u8;
        match j.ask(now, 2, &[means]) {
            None => return Ok(false),
            Some(Err(w)) => return Err(w),
            Some(Ok(f)) => {
                let (raw, spread) = (long(&f, 0), short(&f, 4));
                if raw == i32::MIN || spread == u16::MAX {
                    return Err(why::NOISY); // the sensor sees nothing
                }
                if j.step == 0 {
                    j.first = raw;
                }
                j.sum.0 += i64::from(raw) - i64::from(j.first);
                j.sum.1 += i64::from(spread);
                j.step += 1;
                j.raw_warm = short(&f, 6) as i16;
            }
        }
        if now.wrapping_sub(j.since) < u32::from(self.time) || j.set.out.n == 0 {
            return Ok(false);
        }
        let n = j.step as i64;
        j.raw = (i64::from(j.first) + part(j.sum.0, 1, n)) as i32;
        j.raw_spread = (j.sum.1 / n) as u16;
        (j.out, j.ring) = (j.set.out.mean().unwrap_or(0), j.set.ring.mean().unwrap_or(0));
        Ok(true)
    }

    /// Mean of what the reading is paired with.
    fn pair(&self) -> Result<i32, u16> {
        let j = &self.job;
        match j.source {
            1 => {
                if j.set.scale.spread() > 2000 {
                    return Err(why::NOT_STILL);
                }
                j.set.scale.mean().ok_or(why::NO_REFERENCE)
            }
            2 => {
                let c = self.want.cell;
                let (range, full) = self.fixed.cell[c];
                if self.faults() & (fault::OPEN | fault::SILENT | fault::CONSTANTS) != 0 {
                    return Err(why::NO_REFERENCE);
                }
                let nv = j.set.cell[c].mean().ok_or(why::NO_REFERENCE)?;
                if nv.abs() > full {
                    return Err(why::OUT_OF_RANGE);
                }
                if i64::from(j.set.cell[c].spread()) * 500 > i64::from(full) {
                    return Err(why::NOT_STILL);
                }
                let _ = range;
                Ok(self.force(c, nv))
            }
            _ => Ok(j.given.0),
        }
    }

    fn point(&mut self) -> Next {
        match self.gather() {
            Err(w) => return Next::Fail(w),
            Ok(false) => return Next::Wait,
            Ok(true) => {}
        }
        let paired = match self.pair() {
            Ok(v) => v,
            Err(w) => return Next::Fail(w),
        };
        let j = &mut self.job;
        j.paired = paired;
        let many = (1u64 << j.means) * j.step as u64;
        let p = Point {
            raw: j.raw,
            value: paired,
            spread: (u64::from(j.raw_spread) / many.isqrt().max(1)) as u16,
            warm: j.raw_warm,
            out: (j.out / 100).clamp(0, 65535) as u16,
            taken: true,
        };
        let i = usize::from(j.index).min(POINTS - 1);
        j.write_point(i, p);
        Next::Done
    }

    fn raw(&mut self) -> Next {
        match self.gather() {
            Err(w) => Next::Fail(w),
            Ok(false) => Next::Wait,
            Ok(true) => Next::Done,
        }
    }

    /// The points as a table for the sensor, raw numbers rising.
    fn sorted(&mut self) -> Result<Table, u16> {
        let n = usize::from(self.job.points).min(POINTS);
        let p = &mut self.job.table[..n];
        if p.iter().any(|p| !p.taken) {
            return Err(why::NOT_RISING);
        }
        p.sort_unstable_by_key(|p| p.raw);
        let mut t = Table { n, ..Table::default() };
        for (i, p) in p.iter().enumerate() {
            (t.raw[i], t.value[i]) = (p.raw, p.value);
        }
        let up = p.windows(2).all(|w| w[0].value < w[1].value);
        let down = p.windows(2).all(|w| w[0].value > w[1].value);
        if !t.sound() || !(up || down) {
            return Err(why::NOT_RISING);
        }
        let noisy =
            |w: &[Point]| i64::from(w[0].spread.max(w[1].spread)) * 100 > i64::from(w[1].raw) - i64::from(w[0].raw);
        if p.windows(2).any(noisy) {
            return Err(why::NOISY);
        }
        Ok(t)
    }

    fn store(&mut self) -> Next {
        let t = match self.sorted() {
            Ok(t) => t,
            Err(w) => return Next::Fail(w),
        };
        let i = self.job.step;
        let mut d = [i as u8; 9];
        match self.job.phase {
            0 => {
                d[1..5].copy_from_slice(&t.raw[i].to_le_bytes());
                d[5..9].copy_from_slice(&t.value[i].to_le_bytes());
                ask!(self, 3, &d);
            }
            1 => {
                d[0] = t.n as u8;
                d[1..5].copy_from_slice(&t.sum().to_le_bytes());
                ask!(self, 4, &d[..5]);
                (self.job.phase, self.job.step) = (2, 0);
                return Next::Wait;
            }
            _ => {
                let f = ask!(self, 8, &d[..1]);
                if (long(&f, 0), long(&f, 4)) != (t.raw[i], t.value[i]) {
                    return Next::Fail(why::NOT_KEPT);
                }
            }
        }
        self.job.step += 1;
        if self.job.step < t.n {
            return Next::Wait;
        }
        (self.job.phase, self.job.step) = (self.job.phase + 1, 0);
        if self.job.phase > 2 { Next::Done } else { Next::Wait }
    }

    /// Shows a value, waits, and gives the mean of what is measured then: the voltage or the current.
    fn show(&mut self, value: i32) -> Result<Option<(i32, i32)>, u16> {
        let now = self.seen.now;
        if self.job.step == 0 {
            match self.job.ask(now, 7, &value.to_le_bytes()) {
                None => return Ok(None),
                Some(Err(w)) => return Err(w),
                Some(Ok(_)) => (self.job.step, self.job.since) = (1, now),
            }
        }
        let past = now.wrapping_sub(self.job.since);
        if past < SETTLE {
            self.job.set = Set::NONE;
            return Ok(None);
        }
        let set = self.job.set;
        if past < SETTLE + u32::from(self.time) {
            return Ok(None);
        }
        let (Some(uv), Some(na)) = (set.out.mean(), set.ring.mean()) else { return Err(why::NO_REFERENCE) };
        self.job.step = 0;
        (self.job.out, self.job.ring) = (uv, na);
        Ok(Some((uv, na)))
    }

    fn hold(&mut self) -> Next {
        match self.show(self.job.given.0) {
            Err(w) => Next::Fail(w),
            Ok(None) => Next::Wait,
            Ok(Some(_)) => Next::Done,
        }
    }

    /// Divider, reference and amplifier of a sensor have errors of up to 2 %. The table takes them in: its values become those for which the output is right.
    fn trim(&mut self) -> Next {
        let Some(o) = self.job.output() else { return Next::Fail(why::REFUSED) };
        if self.job.trimmed {
            return Next::Done;
        }
        let all = i64::from(o.value.1) - i64::from(o.value.0);
        let at = [1, 9].map(|k| (i64::from(o.value.0) + all * k / 10) as i32);
        let i = usize::from(self.job.phase);
        match self.show(at[i]) {
            Err(w) => return Next::Fail(w),
            Ok(None) => return Next::Wait,
            Ok(Some((uv, na))) => self.job.ends[i] = if o.loops { na } else { uv },
        }
        self.job.phase += 1;
        if self.job.phase < 2 {
            return Next::Wait;
        }
        // what the sensor would have to be told to show the ends
        let seen = self.job.ends.map(i64::from);
        let want = at.map(|v| i64::from(o.shown_for(v)));
        let slope = part(seen[1] - seen[0], 1_000_000, want[1] - want[0]);
        if !(950_000..=1_050_000).contains(&slope) || (seen[0] - want[0]).abs() > (want[1] - want[0]) / 20 {
            return Next::Fail(why::OUT_OF_RANGE);
        }
        let n = usize::from(self.job.points).min(POINTS);
        for p in self.job.table[..n].iter_mut().filter(|p| p.taken) {
            let shown = i64::from(o.shown_for(p.value));
            p.value = (i64::from(at[0]) + part(shown - seen[0], i64::from(at[1]) - i64::from(at[0]), seen[1] - seen[0]))
                as i32;
        }
        self.job.trimmed = true;
        Next::Done
    }

    fn limit(&mut self) -> Next {
        let mut d = [0; 8];
        d[..4].copy_from_slice(&self.job.given.0.to_le_bytes());
        d[4..].copy_from_slice(&self.job.given.1.to_le_bytes());
        ask!(self, 6, &d);
        Next::Done
    }

    fn value(&mut self) -> Next {
        let now = self.seen.now;
        if self.job.phase == 0 {
            (self.job.set, self.job.since, self.job.phase) = (Set::NONE, now, 1);
        }
        if self.job.phase == 1 {
            let f = ask!(self, 5, &[]);
            (self.job.value, self.job.switched, self.job.phase) = (long(&f, 0), f.data[4] != 0, 2);
        }
        if now.wrapping_sub(self.job.since) < u32::from(self.time) || self.job.set.out.n == 0 {
            return Next::Wait;
        }
        let set = self.job.set;
        (self.job.out, self.job.ring) = (set.out.mean().unwrap_or(0), set.ring.mean().unwrap_or(0));
        let paired = match self.pair() {
            Ok(v) => v,
            Err(w) => return Next::Fail(w),
        };
        self.job.paired = paired;
        // what counts is what the line sees: the output, where there is one
        let shown = match self.job.output() {
            Some(o) => o.value_of(if o.loops { self.job.ring } else { self.job.out }),
            None => self.job.value,
        };
        self.job.error = shown.saturating_sub(paired);
        Next::Done
    }
}
