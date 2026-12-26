//! The two parts that the processor works by hand: the memory of the network chip, bit by bit, and the numbers of the converters.

use step_drive::board::Board;
use step_drive::bus::{MAIL, PLACE};
use step_drive::memory::{self, Memory, SIZE, Silent, Two};
use step_drive::sense::{Raw, Sensor, celsius, longer};

/// A memory of 2 KB as its data sheet describes it: starts and stops are edges of the data line while the clock is high.
struct Fake {
    cells: [u8; 2048],
    there: bool,
    clock: bool,
    master: bool,
    chip: bool,
    bits: u32,
    n: u8,
    mode: Mode,
    at: usize,
    page: Vec<u8>,
    burns: u32,
    written: u32,
    now: u32,
}

#[derive(Clone, Copy, PartialEq, Debug)]
enum Mode {
    Rest,
    Address,
    Place,
    Take,
    Give,
}

impl Fake {
    fn new(cells: [u8; 2048]) -> Self {
        Fake {
            cells,
            there: true,
            clock: true,
            master: true,
            chip: true,
            bits: 0,
            n: 0,
            mode: Mode::Rest,
            at: 0,
            page: vec![],
            burns: 0,
            written: 0,
            now: 0,
        }
    }

    fn line(&self) -> bool {
        self.master && self.chip
    }

    fn fall(&mut self) {
        if self.mode == Mode::Rest {
            return;
        }
        if self.n < 8 {
            if self.mode == Mode::Give {
                self.chip = self.cells[self.at] >> (7 - self.n) & 1 != 0;
            }
            return;
        }
        if self.n == 8 {
            // the ninth bit: who listened, answers
            if self.mode == Mode::Give {
                self.chip = true;
                return;
            }
            let b = self.bits as u8;
            let known = match self.mode {
                Mode::Address => b >> 4 == 0xA && self.now >= self.burns && self.there,
                _ => true,
            };
            self.chip = !known;
            if !known {
                self.mode = Mode::Rest;
                return;
            }
            match self.mode {
                Mode::Address => self.at = self.at & 0xFF | ((b as usize & 0x0E) << 7),
                Mode::Place => self.at = self.at & 0x700 | b as usize,
                _ => self.page.push(b),
            }
            return;
        }
        // after the ninth bit
        self.chip = true;
        self.n = 0;
        self.mode = match self.mode {
            Mode::Address if self.bits >> 1 & 1 != 0 => Mode::Give,
            Mode::Address => Mode::Place,
            Mode::Place | Mode::Take => Mode::Take,
            Mode::Give => {
                self.at = (self.at + 1) % 2048;
                if self.bits & 1 != 0 { Mode::Rest } else { Mode::Give }
            }
            Mode::Rest => Mode::Rest,
        };
        if self.mode == Mode::Give {
            self.chip = self.cells[self.at] >> 7 != 0;
        }
    }
}

impl Two for Fake {
    fn clock(&mut self, high: bool) {
        if high && !self.clock && self.mode != Mode::Rest {
            self.bits = self.bits << 1 | self.line() as u32;
            self.n += 1;
        }
        let fell = self.clock && !high;
        self.clock = high;
        if fell {
            self.fall();
        }
    }

    fn data(&mut self, high: bool) {
        let was = self.line();
        self.master = high;
        if self.clock && was != self.line() {
            if high {
                // stop: burn the page
                if self.mode == Mode::Take && !self.page.is_empty() {
                    for (k, b) in std::mem::take(&mut self.page).into_iter().enumerate() {
                        self.cells[self.at & !15 | (self.at + k) & 15] = b;
                    }
                    self.written += 1;
                    self.burns = self.now + 2000; // 5 ms
                }
                self.mode = Mode::Rest;
            } else {
                (self.mode, self.n, self.bits) = (Mode::Address, 0, 0);
                self.page.clear();
            }
        }
    }

    fn sees(&mut self) -> bool {
        self.line()
    }

    fn wait(&mut self) {
        self.now += 1;
    }
}

#[test]
fn a_new_memory_gets_its_content() {
    let mut m = Memory { wire: Fake::new([0xFF; 2048]) };
    assert_eq!(m.set(0x1234_5678), Ok(true));
    assert_eq!(m.wire.cells[..SIZE], memory::image(0x1234_5678, &[0xFF; SIZE]));
    assert_eq!(m.wire.cells[28..32], [0x78, 0x56, 0x34, 0x12]);
    let pages = m.wire.written;
    assert_eq!(m.set(0x1234_5678), Ok(false), "written twice");
    assert_eq!(m.wire.written, pages);
    // one wrong byte costs one page
    m.wire.cells[300] ^= 1;
    assert_eq!(m.set(0x1234_5678), Ok(true));
    assert_eq!(m.wire.written, pages + 1);
    // an address that somebody gave to the drive stays
    m.wire.cells[8] = 42;
    let sum = memory::crc(&m.wire.cells[..14]);
    m.wire.cells[14] = sum;
    assert_eq!(m.set(0x1234_5678), Ok(false));
    m.wire.there = false;
    assert_eq!(m.set(1), Err(Silent));
}

#[test]
fn description_fits_the_firmware() {
    let m = memory::IMAGE;
    let word = |at: usize| u16::from_le_bytes([m[2 * at], m[2 * at + 1]]);
    assert_eq!(m[14], memory::crc(&m[..14]));
    // the rest of the division over settings and sum together is 0
    assert_eq!(memory::crc(&m[..15]), 0);
    assert_eq!((word(8), word(9)), (0, 0), "a vendor ID that nobody gave to us");
    assert_eq!(
        [word(0x18), word(0x19), word(0x1A), word(0x1B), word(0x1C)],
        [PLACE[0], MAIL as u16, PLACE[1], MAIL as u16, 4]
    );
    let board = Board::default();
    let (mut at, mut kinds, mut entries) = (0x40, vec![], vec![vec![], vec![]]);
    while word(at) != 0xFFFF {
        let (kind, n) = (word(at), word(at + 1) as usize);
        let body = &m[2 * at + 4..2 * at + 4 + 2 * n];
        kinds.push(kind);
        match kind {
            41 => {
                let want = [
                    (PLACE[0], MAIL),
                    (PLACE[1], MAIL),
                    (PLACE[2], board.map.bytes(0)),
                    (PLACE[3], board.map.bytes(1)),
                ];
                for (s, (place, size)) in body.chunks(8).zip(want) {
                    assert_eq!(
                        (u16::from_le_bytes([s[0], s[1]]), u16::from_le_bytes([s[2], s[3]]) as usize),
                        (place, size)
                    );
                }
            }
            50 | 51 => {
                for e in body[8..].chunks(8).take(body[2] as usize) {
                    entries[(kind == 50) as usize]
                        .push((e[1] as u32) << 24 | (e[0] as u32) << 16 | (e[2] as u32) << 8 | e[5] as u32);
                }
            }
            _ => {}
        }
        at += 2 + n;
    }
    assert_eq!(kinds, [10, 30, 40, 41, 51, 50, 50, 60]);
    for (way, listed) in entries.iter().enumerate() {
        assert_eq!(*listed, board.map.entries(way).collect::<Vec<_>>());
    }
}

/// The amplifier worked out by hand with the laws of Kirchhoff, not with the formula of the firmware.
fn amplifier(amps: f64) -> u16 {
    let (shunt, ground) = (-0.05 * amps, 0.0); // the current comes up out of 0 V
    let plus = (shunt / 1e3 + 3.3 / 10e3) / (1.0 / 1e3 + 2.0 / 10e3);
    let out = plus + (plus - ground) / 1e3 * 5.1e3;
    (out / 3.3 * 4096.0).round() as u16
}

#[test]
fn amperes() {
    let mut s = Sensor::new();
    let mut raw = Raw { amp: [[amplifier(0.0) + 25; 2]; 4], ..Default::default() };
    for _ in 0..5000 {
        s.inputs(&raw, [true; 4]);
    }
    for amps in [-6.0, -2.5, -0.1, 0.0, 0.7, 4.0, 6.2] {
        raw.amp[2] = [amplifier(amps) + 25, amplifier(-amps) + 25];
        let i = s.inputs(&raw, [false; 4]);
        assert!((i.amp[2][0] as f64 - amps).abs() < 0.01 + 0.01 * amps.abs(), "{amps}: {:?}", i.amp[2]);
        assert!((i.amp[2][1] as f64 + amps).abs() < 0.01 + 0.01 * amps.abs());
    }
}

#[test]
fn volts_and_degrees() {
    let code = |v: f64| (v / 3.3 * 4096.0).round() as u16;
    let raw = Raw {
        bus: code(48.0 * 5.1 / 105.1),
        aux: code(24.0 / 11.0),
        home: [code(24.0 / 11.0); 4],
        brakes: code(0.05),
        ..Default::default()
    };
    let i = Sensor::new().inputs(&raw, [true; 4]);
    assert!(
        (i.bus - 48.0).abs() < 0.1
            && (i.aux - 24.0).abs() < 0.05
            && (i.home[3] - 24.0).abs() < 0.05
            && (i.brakes - 1.0).abs() < 0.02
    );
    for t in -15..118 {
        let r = 10e3 * (3987.0 * (1.0 / (t as f64 + 273.15) - 1.0 / 298.15)).exp();
        let got = celsius(code(3.3 * r / (r + 10e3)));
        assert!((got as f64 - t as f64).abs() < 1.5, "{t}: {got}");
    }
    assert!(celsius(0) > 100.0 && celsius(4095) > 100.0);
    assert_eq!(longer(65530, 4), 65540);
    assert_eq!(longer(-3, 2), 2);
    assert_eq!(longer(4, 65535), -1);
}
