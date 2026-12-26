//! The calibrator card C1 in the nest of N22, with the real programs of the card and of the sensor. The machine around them is simulated: reference cells and
//! converters with the errors of their data sheets, a press that never stands quite still, the way of the current through the nest.

use c1_core::bus::{Bus, LONGEST, Then};
use c1_core::card::{Card, FRESH, Got, Seen};
use sense::{FRAME, Frame, Reader, Sensor, Table, answer, crc16};

use super::two_coils::Dice;

/// A sensor in the nest. `ms` runs its program for one millisecond and gives the voltage at contact 3.
pub trait Piece: Sensor {
    fn ms(&mut self, now: u32, nest: f64, force: f64, place: f64) -> f64;
    /// mA out of contact 5.
    fn ring(&self) -> f64 {
        0.0
    }
    /// Does it answer at all?
    fn alive(&self) -> bool {
        true
    }
    /// ms that the last answer took on top of the usual ones.
    fn late(&self) -> u32 {
        0
    }
}

/// Errors of the references. All of them stand in data sheets.
#[derive(Clone, Copy, Debug)]
pub struct Errors {
    /// Reference cells: share of the reading, and share of the range in the middle of the range (a bent line).
    pub gain: [f64; 2],
    pub bow: [f64; 2],
    /// Voltage at contact 3: ppm and uV.
    pub out: (f64, f64),
}

pub const NO_ERRORS: Errors = Errors { gain: [0.0; 2], bow: [0.0; 2], out: (0.0, 0.0) };
/// Phidgets 3138: 0.03 % of 981 N for the line and as much for the hysteresis. Phidgets 3133: 2.5 g each of 5 kg. Added.
/// The gain hangs on a certificate or on a weight, 0.05 % assumed.
pub const BOW: [f64; 2] = [0.0006, 0.001];
pub const GAIN: f64 = 0.0005;
/// Gain of the ADS1220, at most (TI SBAS501C). A weight on a cell takes it off, a certificate does not.
pub const CONVERTER: f64 = 0.001;
pub const RANGE: [f64; 2] = [980.665, 49.033];
/// Noise of the ADS1220 at 330 conversions a second (TI SBAS501, table 7-1): 0.34 uV at gain 128, 19.2 uV at gain 1.
pub const CELL_UV: f64 = 0.34;
pub const OUT_UV: f64 = 19.19;
/// Full scale of the two references in uV for each volt of supply, and the supply.
const CELL_UV_V: [f64; 2] = [2000.0, 1000.0];
const FEED: f64 = 3.3;

pub struct Bench<P: Piece> {
    pub card: Card,
    bus: Bus,
    seen: Seen,
    pub piece: P,
    now: Table,
    new: Table,
    reader: Reader,
    back: Vec<(u32, Vec<u8>)>,
    pub force: f64,
    /// The one cell that the force goes through. None: whichever is asked.
    pub loaded: Option<usize>,
    /// A wire of the chosen bridge is broken.
    pub open: bool,
    /// Inputs X1 and X2: the relays of the lid.
    pub lid: [bool; 2],
    pub place: f64,
    pub out: f64,
    pub errors: Errors,
    dice: Dice,
}

impl<P: Piece> Bench<P> {
    pub fn new(piece: P, errors: Errors) -> Bench<P> {
        let mut b = Bench {
            card: Card::new(Some(FRESH)),
            bus: Bus::default(),
            seen: Seen { feed: 24_000, wire: true, warm: 250, ..Seen::default() },
            piece,
            now: Table::default(),
            new: Table::default(),
            reader: Reader::default(),
            back: vec![],
            force: 0.0,
            loaded: None,
            open: false,
            lid: [false; 2],
            place: 0.0,
            out: 0.0,
            errors,
            dice: Dice(11),
        };
        b.run(20);
        b
    }

    /// Code of a converter with 24 bits for a voltage against its full scale.
    fn code(uv: f64, full: f64) -> i32 {
        (uv / full * 8_388_608.0).round() as i32
    }

    fn ms(&mut self) {
        self.seen.now += 1;
        let now = self.seen.now;
        let nest = [0.0, 5.0, 24.0][usize::from(self.card.want.nest)];
        self.out = if nest > 0.0 { self.piece.ms(now, nest, self.force, self.place) } else { 0.0 };
        self.seen.nest = (nest * 1000.0) as u32;
        self.seen.out = (self.out * 1000.0) as u32;
        self.seen.count = (self.place * 1000.0).round() as i32;
        self.seen.power = if self.card.want.output { self.seen.feed } else { 0 };
        [self.seen.x1, self.seen.x2] = self.lid;
        self.card.tick(self.seen);
        if now % 7 == 0 {
            // two of four conversions at 330 in a second
            let uv = (self.out.min(5.1) * 1e6 * (1.0 + self.errors.out.0 * 1e-6) + self.errors.out.1) * 47.0 / 97.0;
            self.card.converted(Got::Out(Self::code(uv + self.dice.bell() * OUT_UV, 2.5e6)));
            // 100 ohm
            let uv = if nest > 0.0 || self.card.want.output { self.piece.ring() * 1e5 } else { 0.0 };
            self.card.converted(Got::Ring(Self::code(uv, 2.5e6)));
            self.card.converted(Got::Shunt(Self::code(1000.0, 0.625e6))); // 10 mA
        }
        if now % 3 == 0 {
            let i = self.card.want.cell;
            let i = if now % 30 == 0 { 1 - i } else { i };
            let x = if self.loaded.is_none_or(|k| k == i) { self.force / RANGE[i] } else { 0.0 };
            let shown = x * (1.0 + self.errors.gain[i]) + self.errors.bow[i] * 4.0 * x * (1.0 - x);
            let full = CELL_UV_V[i] * FEED;
            let uv = shown * full + 23.0 + self.dice.bell() * CELL_UV; // 23 uV: a bridge without load is never at zero
            let code = if self.open { i32::MAX >> 8 } else { Self::code(uv, FEED * 1e6 / 128.0) };
            self.card.converted(Got::Cell(i, code));
        }
        self.card.work();
        if let Some(f) = self.card.job.say() {
            self.speak(now, &f);
        }
        while self.back.first().is_some_and(|(t, _)| *t <= now) {
            let (_, bytes) = self.back.remove(0);
            bytes.iter().for_each(|b| self.card.job.heard(*b));
        }
    }

    fn speak(&mut self, now: u32, f: &Frame) {
        let mut b = [0; FRAME];
        let n = f.send(&mut b);
        for x in &b[..n] {
            let Some(q) = self.reader.byte(*x).filter(|_| self.piece.alive()) else { continue };
            let a = answer(&mut self.piece, &mut self.now, &mut self.new, &q);
            let mut out = [0; FRAME];
            let n = a.send(&mut out);
            // both frames on the wire at 57,600 baud, and up to 64 measurements of 0.55 ms
            self.back.push((now + 12 + self.piece.late() + (n as u32 + 10) * 10 / 57, out[..n].to_vec()));
        }
    }

    pub fn run(&mut self, ms: u32) {
        (0..ms).for_each(|_| self.ms());
    }

    /// A whole frame from the line, as the control computer sends it, and the answer.
    pub fn frame(&mut self, q: &[u8]) -> Option<Vec<u8>> {
        let mut out = [0; LONGEST];
        match self.bus.frame(&mut self.card, q, &mut out) {
            Then::Nothing => None,
            Then::Answer(n) | Then::Keep(n) => Some(out[..n].to_vec()),
        }
    }

    fn talk(&mut self, q: &[u8]) -> Option<Vec<u8>> {
        let mut q = q.to_vec();
        q.extend(crc16(&q).to_le_bytes());
        let mut out = self.frame(&q)?;
        (crc16(&out) == 0 && out[1] < 0x80).then(|| {
            out.truncate(out.len() - 2);
            out
        })
    }

    /// None: the card refuses the register.
    pub fn get(&mut self, at: u16) -> Option<u16> {
        let [a, b] = at.to_be_bytes();
        let r = self.talk(&[247, 3, a, b, 0, 1])?;
        Some(u16::from_be_bytes([r[3], r[4]]))
    }

    pub fn long(&mut self, at: u16) -> i32 {
        i32::from(self.get(at).unwrap()) << 16 | i32::from(self.get(at + 1).unwrap())
    }

    pub fn put(&mut self, at: u16, v: u16) -> bool {
        self.talk(&[&[247, 6][..], &at.to_be_bytes(), &v.to_be_bytes()].concat()).is_some()
    }

    pub fn put_long(&mut self, at: u16, v: i32) -> bool {
        self.talk(&[&[247, 16][..], &at.to_be_bytes(), &[0, 2, 4], &v.to_be_bytes()].concat()).is_some()
    }

    /// Runs a job to its end: the reason of its failure, 0 when it is done.
    pub fn job(&mut self, n: u16) -> u16 {
        self.put(0x200, n);
        for _ in 0..30_000 {
            if self.get(0x201) != Some(1) {
                break;
            }
            self.ms();
        }
        self.get(0x202).unwrap()
    }

    pub fn clock(&self) -> u32 {
        self.seen.now
    }
}
