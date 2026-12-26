//! The whole card, driven over its Modbus registers as the control program does it, against sensors that run the real program with an invented coil.

use c1_core::bus::{Bus, KEEP, LONGEST, Then};
use c1_core::card::{Card, FRESH, Got, Seen, fault};
use c1_core::job::why;
use coil_core::button::{self, Button, VARIANTS};
use coil_core::metal::{self, Switch};
use coil_core::{Chip, Kept};
use sense::{FRAME, Frame, Reader, Table, answer, crc16};

#[derive(Default)]
struct Toy {
    raw: Option<i32>,
    ms: u32,
}

impl Chip for Toy {
    fn measure(&mut self) -> Option<i32> {
        self.raw
    }
    fn warm(&mut self) -> i16 {
        251
    }
    fn number(&self) -> [u8; 12] {
        *b"number 00012"
    }
    fn keep(&mut self, _: &Kept) -> bool {
        true
    }
    fn now(&mut self) -> u32 {
        self.ms
    }
}

enum Sensor {
    None,
    Force(Button<Toy>),
    Metal(Switch<Toy>),
}

/// Bench with one sensor in the nest.
struct Bench {
    card: Card,
    bus: Bus,
    seen: Seen,
    sensor: Sensor,
    now: Table,
    new: Table,
    reader: Reader,
    /// answers on their way: due time and bytes
    back: Vec<(u32, Vec<u8>)>,
    /// N on the button, mm of the scale
    force: f64,
    place: f64,
    /// what the electronics of the sensor make of 1 V
    gain: f64,
    zero: f64,
    out: f64,
    current: f64,
    broken: bool,
    lies: bool,
    kept: bool,
}

fn code(volts: f64, full: f64) -> i32 {
    (volts / full * 8_388_608.0).round() as i32
}

impl Bench {
    fn new(sensor: Sensor) -> Bench {
        let mut b = Bench {
            card: Card::new(Some(FRESH)),
            bus: Bus::default(),
            seen: Seen { feed: 24_000, wire: true, warm: 230, ..Seen::default() },
            sensor,
            now: Table::default(),
            new: Table::default(),
            reader: Reader::default(),
            back: vec![],
            force: 0.0,
            place: 0.0,
            gain: 1.0,
            zero: 0.0,
            out: 0.0,
            current: 0.012,
            broken: false,
            lies: false,
            kept: false,
        };
        b.run(20);
        b
    }

    fn ms(&mut self) {
        self.seen.now += 1;
        let now = self.seen.now;
        let on = self.card.want.nest > 0;
        self.seen.nest =
            if on && self.current < 0.064 { [0, 5000, 24_000][usize::from(self.card.want.nest)] } else { 0 };
        self.seen.power = if self.card.want.output { 24_000 } else { 0 };
        match &mut self.sensor {
            Sensor::None => {}
            Sensor::Force(s) => {
                s.chip.ms = now;
                s.chip.raw = Some(-90_000 + (self.force * 4800.0 + self.force * self.force * 5.0) as i32);
                self.out = (f64::from(s.step()) * 1e-6 * self.gain + self.zero) * if on { 1.0 } else { 0.0 };
            }
            Sensor::Metal(s) => {
                s.chip.ms = now;
                s.chip.raw = Some((-4_000_000.0 * (-self.place / 0.9).exp()) as i32 + 777);
                for _ in 0..1000 / metal::PERIOD {
                    let high = self.out > 10.0;
                    self.out = if s.step(high) && on { 23.5 } else { 0.0 };
                }
            }
        }
        self.seen.out = (self.out * 1000.0) as u32;
        self.seen.count = (self.place * 1000.0).round() as i32;
        self.card.tick(self.seen);
        if now % 9 == 0 {
            self.card.converted(Got::Out(code(self.out.min(5.1) * 47.0 / 97.0, 2.5)));
            self.card.converted(Got::Ring(code(0.0, 2.5)));
            self.card.converted(Got::Shunt(code(if on { self.current * 0.1 } else { 0.0 }, 0.625)));
        }
        if now % 3 == 0 {
            // cell 1: 2 mV/V at 980.665 N, cell 2: 1 mV/V at 49.033 N
            let (i, v) = if now % 30 == 0 { (1 - self.card.want.cell, 0.0) } else { (self.card.want.cell, 1.0) };
            let full = [980.665 / 2.0e-3, 49.033 / 1.0e-3][i];
            self.card.converted(Got::Cell(i, code(self.force * v / full + 7e-6, 1.0 / 128.0)));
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
            let Some(q) = self.reader.byte(*x) else { continue };
            let (now_t, new_t) = (&mut self.now, &mut self.new);
            let a = match &mut self.sensor {
                Sensor::None => return,
                Sensor::Force(s) => answer(s, now_t, new_t, &q),
                Sensor::Metal(s) => answer(s, now_t, new_t, &q),
            };
            let mut out = [0; FRAME];
            let n = a.send(&mut out);
            let mut out = out[..n].to_vec();
            if self.broken {
                out[2] ^= 1;
            }
            if self.lies && a.command == 0x88 {
                let mut f = Frame::new(0x88, &[0; 8]);
                f.data[0] = 1;
                let mut b = [0; FRAME];
                let n = f.send(&mut b);
                out = b[..n].to_vec();
            }
            self.back.push((now + 12, out));
        }
    }

    fn run(&mut self, ms: u32) {
        (0..ms).for_each(|_| self.ms());
    }

    fn talk(&mut self, q: &[u8]) -> Vec<u8> {
        let mut q = q.to_vec();
        q.extend(crc16(&q).to_le_bytes());
        let mut out = [0; LONGEST];
        let n = match self.bus.frame(&mut self.card, &q, &mut out) {
            Then::Nothing => return vec![],
            Then::Answer(n) => n,
            Then::Keep(n) => {
                self.kept = true;
                n
            }
        };
        assert_eq!(crc16(&out[..n]), 0, "a frame with its check number gives 0");
        out[..n - 2].to_vec()
    }

    fn get(&mut self, at: u16) -> u16 {
        let [a, b] = at.to_be_bytes();
        let r = self.talk(&[247, 3, a, b, 0, 1]);
        assert_eq!(r[..3], [247, 3, 2], "register {at:#x}");
        u16::from_be_bytes([r[3], r[4]])
    }

    fn long(&mut self, at: u16) -> i32 {
        i32::from(self.get(at)) << 16 | i32::from(self.get(at + 1))
    }

    fn put(&mut self, at: u16, v: u16) {
        let r = self.talk(&[&[247, 6][..], &at.to_be_bytes(), &v.to_be_bytes()].concat());
        assert_eq!(r.len(), 6, "register {at:#x} {v}");
        assert_eq!(r[1], 6, "register {at:#x} {v}");
    }

    fn put_long(&mut self, at: u16, v: i32) {
        let r = self.talk(&[&[247, 16][..], &at.to_be_bytes(), &[0, 2, 4], &v.to_be_bytes()].concat());
        assert_eq!(r[1], 16, "register {at:#x} {v}");
    }

    /// Runs a job to its end and gives state, reason and time.
    fn job(&mut self, n: u16) -> (u16, u16, u32) {
        self.put(0x200, n);
        let start = self.seen.now;
        while self.get(0x201) == 1 {
            self.ms();
            assert!(self.seen.now - start < 20_000, "job {n} never ends");
        }
        (self.get(0x201), self.get(0x202), self.seen.now - start)
    }

    fn done(&mut self, n: u16) -> u32 {
        let (state, why, ms) = self.job(n);
        assert_eq!((state, why), (2, 0), "job {n}");
        ms
    }
}

fn button() -> Bench {
    let mut b = Bench::new(Sensor::Force(Button::new(Toy::default(), VARIANTS[0], None)));
    b.put(0x100, 1);
    b.put(0x102, 2);
    b.run(200);
    b
}

/// The way of N22: tare, points over the force, trim, store, check.
fn calibrate(b: &mut Bench) -> u32 {
    let start = b.seen.now;
    b.done(1);
    b.run(250);
    b.put(0x106, 1);
    b.put(0x208, 2);
    for i in 0..9u16 {
        b.force = 5.5 * f64::from(i);
        b.run(50);
        b.put(0x203, i);
        b.done(2);
    }
    b.put(0x209, 9);
    b.done(4);
    b.done(3);
    b.seen.now - start
}

#[test]
fn force_button_from_start_to_end() {
    let mut b = button();
    (b.gain, b.zero) = (1.013, -0.009); // resistors and amplifier of the sensor
    let ms = calibrate(&mut b);
    assert!(ms < 15_000, "{ms} ms");
    assert_eq!((b.get(0x210), b.get(0x211)), (4, 1));
    for n in [0.0, 3.0, 17.0, 30.0, 43.0] {
        b.force = n;
        b.run(100);
        b.done(7);
        let (paired, error) = (b.long(0x224), b.long(0x22A));
        assert!((paired - (n * 1000.0) as i32).abs() < 3, "{paired}");
        assert!(error.abs() < 44, "{n} N: {error} mN off, seen at the output");
        let uv = b.long(0x22C);
        assert!((uv - 500_000 - (n / 44.0 * 4e6) as i32).abs() < 4000, "{n} N: {uv} uV");
    }
}

#[test]
fn trimming_twice_changes_nothing() {
    let mut b = button();
    b.gain = 1.013;
    calibrate(&mut b);
    let before: Vec<_> = (0..9).map(|i| b.long(0x302 + 8 * i)).collect();
    assert!((before[8] as f64 / 44_000.0 * 1.013 - 1.0).abs() < 2e-3, "{before:?}");
    b.done(4);
    let after: Vec<_> = (0..9).map(|i| b.long(0x302 + 8 * i)).collect();
    assert_eq!(before, after);
}

fn switch() -> Bench {
    let mut b = Bench::new(Sensor::Metal(Switch::new(Toy::default(), None)));
    b.put(0x100, 2);
    b.put(0x208, 0);
    b.run(200);
    b
}

#[test]
fn metal_switch_from_start_to_end() {
    let mut b = switch();
    b.done(1);
    let places = [0.2, 0.6, 1.0, 1.4, 1.6, 1.76, 2.2, 3.0, 20.0];
    for (i, mm) in places.into_iter().enumerate() {
        b.place = mm;
        b.put_long(0x204, (mm * 1e6) as i32);
        b.put(0x203, i as u16);
        b.done(2);
    }
    let on = b.long(0x300 + 8 * 4);
    let off = b.long(0x300 + 8 * 5);
    b.put(0x209, 9);
    assert_eq!(b.job(4).1, why::REFUSED, "a switch has nothing to trim");
    b.done(3);
    b.put_long(0x204, on);
    b.put_long(0x206, off);
    b.done(6);
    // the steel comes nearer by 1 mm in 1 s and goes back. The card notes the place on its scale
    b.put(0x24, 0);
    for k in 0..2000 {
        b.place = 2.2 - 1.0 * if k < 1000 { f64::from(k) } else { f64::from(2000 - k) } / 1000.0;
        b.ms();
    }
    b.run(5);
    assert_eq!(b.get(0x24), 2, "once on, once off");
    let (rise, fall) = (b.long(0x20), b.long(0x22));
    assert!((rise - 1_600_000).abs() < 5000 && (fall - 1_760_000).abs() < 5000, "on at {rise} nm, off at {fall} nm");
}

#[test]
fn failures_have_their_names() {
    let mut b = Bench::new(Sensor::None);
    assert_eq!(b.job(1).1, why::NO_SUPPLY);
    b.put(0x100, 1);
    b.run(50);
    let (state, why_, ms) = b.job(1);
    assert_eq!((state, why_), (3, why::NO_ANSWER));
    assert!((200..400).contains(&ms));

    let mut b = button();
    b.broken = true;
    assert_eq!(b.job(1).1, why::BAD_ANSWER);
    b.broken = false;
    b.put(0x209, 5);
    assert_eq!(b.job(3).1, why::NOT_RISING, "no points");
    assert_eq!(b.job(6).1, why::REFUSED, "a force button has no limits");

    // points that go up and down
    b.put(0x208, 0);
    for (i, (n, v)) in [(0.0, 0), (10.0, 5000), (20.0, 4000)].into_iter().enumerate() {
        b.force = n;
        b.put_long(0x204, v);
        b.put(0x203, i as u16);
        b.done(2);
    }
    b.put(0x209, 3);
    assert_eq!(b.job(3).1, why::NOT_RISING);

    // the flash of the sensor gives something else back
    let mut b = button();
    b.lies = true;
    b.put(0x208, 2);
    for i in 0..3u16 {
        b.force = 10.0 * f64::from(i);
        b.put(0x203, i);
        b.run(20);
        b.done(2);
    }
    b.put(0x209, 3);
    assert_eq!(b.job(3).1, why::NOT_KEPT);

    // force and scale that move during the reading, and a force above the reference
    let mut b = button();
    b.put(0x208, 2);
    b.put(0x200, 2);
    for _ in 0..400 {
        b.force += 0.005;
        b.ms();
    }
    assert_eq!((b.get(0x201), b.get(0x202)), (3, why::NOT_STILL));
    b.force = 55.0;
    b.run(50);
    assert_eq!(b.job(2).1, why::OUT_OF_RANGE);
    b.put(0x208, 1);
    b.put(0x200, 2);
    for _ in 0..400 {
        b.place += 0.0001;
        b.ms();
    }
    assert_eq!((b.get(0x201), b.get(0x202)), (3, why::NOT_STILL));

    // without constants no force is believed
    b.force = 5.0;
    b.card.known = false;
    b.put(0x208, 2);
    b.run(50);
    assert_eq!(b.job(2).1, why::NO_REFERENCE);
}

#[test]
fn a_short_in_the_nest_switches_off() {
    let mut b = button();
    assert_eq!(b.get(0x13), 0);
    assert_eq!(b.get(0x0F), 1200, "12 mA");
    b.current = 0.065;
    b.run(15);
    assert_eq!((b.get(0x100), b.get(0x13)), (0, fault::NEST));
    b.current = 0.012;
    b.put(0x100, 1);
    b.run(50);
    assert_eq!((b.get(0x100), b.get(0x13)), (1, 0));
}

#[test]
fn lost_counts_are_noticed() {
    let mut b = button();
    let pass = |b: &mut Bench, count: i32| {
        b.seen.mark = Some(count);
        b.ms();
        b.seen.mark = None;
        b.get(0x13) & fault::SCALE != 0
    };
    assert!(!pass(&mut b, 50_000));
    assert!(!pass(&mut b, 50_001), "one step is the width of the mark");
    assert!(!pass(&mut b, 100_000), "another mark");
    assert!(pass(&mut b, 50_007));
}

#[test]
fn bus_refuses_what_is_wrong() {
    let mut b = button();
    assert_eq!(b.talk(&[247, 3, 0x70, 0, 0, 1]), [247, 0x83, 2], "no such register");
    assert_eq!(b.talk(&[247, 6, 1, 0, 0, 3]), [247, 0x86, 3], "no such supply");
    assert_eq!(b.talk(&[247, 6, 2, 4, 0, 3]), [247, 0x86, 3], "half a number");
    assert_eq!(b.talk(&[247, 5, 0, 0, 0, 0]), [247, 0x85, 1]);
    assert_eq!(b.talk(&[247, 3, 0, 0, 0, 200]), [247, 0x83, 3]);
    assert_eq!(b.talk(&[12, 3, 0, 0, 0, 1]), [0u8; 0], "another address");
    assert_eq!(b.talk(&[247, 6, 0, 0, 0, 1]), [247, 0x86, 2], "a reading cannot be written");
    let mut out = [0; LONGEST];
    assert_eq!(b.bus.frame(&mut b.card, &[247, 3, 0, 0, 0, 1, 0, 0], &mut out), Then::Nothing, "wrong check number");
    b.put_long(0x602, 2_003_140);
    b.put(0x4000, 31);
    assert_eq!(b.talk(&[247, 3, 0, 0, 0, 1]), [0u8; 0], "it has a new address");
    assert!(!b.kept);
    b.talk(&[&[31, 6, 0x50, 0][..], &KEEP.to_be_bytes()].concat());
    assert!(b.kept && b.card.fixed.cell[0].1 == 2_003_140);
}

#[test]
fn every_register_of_the_list_answers() {
    let list = include_str!("../../registers.csv");
    let mut b = button();
    for line in list.lines().skip(1) {
        let mut c = line.split(',');
        let at = u16::from_str_radix(c.next().unwrap().trim_start_matches("0x"), 16).unwrap();
        let words: u16 = c.next().unwrap().parse().unwrap();
        for k in 0..words {
            b.get(at + k);
        }
    }
}

#[test]
fn free_frames() {
    let mut b = button();
    b.put(0x501, 0x0100);
    b.put(0x500, 1);
    b.run(30);
    assert_eq!(b.get(0x520), 17);
    assert_eq!(b.get(0x521), 0x8104, "answer to who, kind 4");
    // an odd number of bytes: raw with 2^3 means
    b.put(0x501, 0x0203);
    b.put(0x500, 2);
    b.run(30);
    assert_eq!(b.get(0x521) >> 8, 0x82);
}

#[test]
fn the_period_of_the_button_is_one_millisecond() {
    assert_eq!(button::PERIOD, 1000, "the bench steps it once in 1 ms");
}
