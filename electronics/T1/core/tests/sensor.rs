//! The whole program of T1 against a simple camera: a line with the shape of a bell at a place that the test knows.

use sense::{Frame, Table, answer};
use t1_core::line::{FINE, Miss, exposure, find};
use t1_core::{Camera, Kept, Memory, PIXELS, Seen, T1, alarm, code, variant};

struct Bell {
    place: f64,
    bright: f64,
    warm: i16,
    noise: u32,
    second: Option<(f64, f64)>,
    /// One more line of the same height, 0: none.
    third: f64,
    /// Light of the room, steps in a microsecond. A tenth of it swings between the two pictures.
    room: f64,
}

impl Bell {
    fn at(place: f64) -> Bell {
        Bell { place, bright: 5.0, warm: 230, noise: 1, second: None, third: 0.0, room: 0.0 }
    }

    fn random(&mut self) -> f64 {
        self.noise = self.noise.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        f64::from(self.noise >> 16) / 65536.0 - 0.5
    }
}

impl Camera for Bell {
    fn shoot(&mut self, us: u32, picture: &mut [i16; PIXELS]) -> u16 {
        let bell = |i: usize, p: f64| (-((i as f64 - p) / 10.0).powi(2) / 2.0).exp();
        let mut top = 0;
        for (i, v) in picture.iter_mut().enumerate() {
            let mut light = self.bright * bell(i, self.place);
            if let Some((p, b)) = self.second {
                light += self.bright * b * bell(i, p);
            }
            if self.third > 0.0 {
                light += self.bright * bell(i, self.third);
            }
            // a pixel is full at 1365 steps
            let us = f64::from(us);
            let other = (self.room * us).min(1365.0);
            let x = (light * us + 1.1 * other + 2.0 * self.random()).min(1365.0);
            top = top.max(x as u16);
            *v = (x - other).round() as i16;
        }
        top
    }

    fn temperature(&mut self) -> i16 {
        self.warm
    }
}

#[derive(Default)]
struct Page(Option<Kept>, bool);

impl Memory for Page {
    fn chip(&self) -> [u8; 12] {
        *b"T1 on a desk"
    }
    fn read(&self) -> Option<Kept> {
        self.0
    }
    fn write(&mut self, k: &Kept) -> bool {
        if !self.1 {
            self.0 = Some(*k);
        }
        !self.1
    }
}

fn table() -> Table {
    let mut t = Table { n: 2, ..Table::default() };
    (t.raw[0], t.raw[1]) = (100 * FINE, 1400 * FINE);
    (t.value[0], t.value[1]) = (5_000_000, -5_000_000);
    t
}

#[test]
fn the_place_of_a_line_is_right_to_a_fiftieth_of_a_pixel() {
    let mut picture = [0; PIXELS];
    for k in 0..200 {
        let place = 60.0 + 7.0713 * f64::from(k);
        let mut c = Bell::at(place);
        let top = c.shoot(200, &mut picture);
        let l = find(&picture, top).unwrap();
        assert!((f64::from(l.place) / f64::from(FINE) - place).abs() < 0.02, "{place}: {l:?}");
    }
}

#[test]
fn what_is_not_one_clear_line_is_refused() {
    let mut picture = [0; PIXELS];
    let mut look = |c: &mut Bell, us| {
        let top = c.shoot(us, &mut picture);
        find(&picture, top)
    };
    assert_eq!(look(&mut Bell { bright: 0.0, ..Bell::at(700.0) }, 8000), Err(Miss::Dark));
    assert_eq!(look(&mut Bell::at(700.0), 400), Err(Miss::Bright));
    assert_eq!(look(&mut Bell { second: Some((900.0, 0.7)), ..Bell::at(700.0) }, 200), Err(Miss::Two));
    assert_eq!(
        look(&mut Bell { second: Some((735.0, 0.9)), third: 770.0, ..Bell::at(700.0) }, 150),
        Err(Miss::Two).or(Err(Miss::Wide))
    );
    assert_eq!(look(&mut Bell::at(3.0), 200), Err(Miss::Dark), "half of the line is off the chip");
    assert!(look(&mut Bell { second: Some((900.0, 0.3)), ..Bell::at(700.0) }, 200).is_ok());
}

#[test]
fn the_exposure_finds_its_way_from_black_to_white() {
    for bright in [0.12, 1.0, 10.0, 40.0] {
        let mut s = T1::new(Bell { bright, ..Bell::at(800.0) }, Page::default(), variant(30).unwrap(), [0; PIXELS]);
        for _ in 0..12 {
            let _ = s.shoot();
        }
        let h = s.shoot().unwrap().height;
        assert!((550..1050).contains(&h), "{bright}: {h} after {} us", s.exposure);
    }
    assert_eq!(exposure(8000, &Err(Miss::Dark)), 8000);
    assert_eq!(exposure(20, &Err(Miss::Bright)), 20);
}

#[test]
fn a_bright_room_does_not_move_the_line_or_hide_it() {
    // up to five times as much as the lamp gives
    for room in [0.0, 1.0, 5.0, 25.0] {
        let mut s = T1::new(Bell { room, ..Bell::at(800.3) }, Page::default(), variant(30).unwrap(), [0; PIXELS]);
        s.exposure = 8000;
        for _ in 0..12 {
            let _ = s.shoot();
        }
        let l = s.shoot().unwrap();
        assert!((f64::from(l.place) / f64::from(FINE) - 800.3).abs() < 0.05, "{room}: {l:?}");
    }
}

#[test]
fn without_a_table_the_output_stays_at_zero_and_after_storing_it_follows() {
    let mut s = T1::new(Bell::at(750.0), Page::default(), variant(30).unwrap(), [0; PIXELS]);
    let seen = s.step();
    assert_eq!((seen, s.code(seen)), (Seen::Bare, 0));
    let (mut now, mut new) = (Table::default(), Table::default());
    let t = table();
    for i in 0..2 {
        let mut d = vec![i as u8];
        d.extend(t.raw[i].to_le_bytes());
        d.extend(t.value[i].to_le_bytes());
        answer(&mut s, &mut now, &mut new, &Frame::new(3, &d));
    }
    let store = [&[2u8][..], &t.sum().to_le_bytes()].concat();
    assert_eq!(answer(&mut s, &mut now, &mut new, &Frame::new(4, &store)), Frame::new(0x84, &[0]));
    for _ in 0..20 {
        s.step();
    }
    let Seen::Value(v) = s.step() else { panic!("{:?}", s.step()) };
    assert!(v.abs() < 300, "{v} nm");
    // the middle of the range is 2.5 V: 1.42857 V at the converter
    assert_eq!(s.code(Seen::Value(0)), (1.428571f64 / 3.0 * 65536.0).round() as u16);
    // after switching off and on the table is still there
    let again = T1::new(Bell::at(750.0), Page(s.memory.0, false), variant(30).unwrap(), [0; PIXELS]);
    assert_eq!(again.kept.table, t);
    // a page that cannot be written
    let mut worn = T1::new(Bell::at(750.0), Page(None, true), variant(30).unwrap(), [0; PIXELS]);
    let (mut now, mut new) = (Table::default(), t);
    assert_eq!(answer(&mut worn, &mut now, &mut new, &Frame::new(4, &store)), Frame::new(0xFF, &[5]));
    assert_eq!(worn.step(), Seen::Bare);
}

#[test]
fn both_outputs_and_their_alarms() {
    let (v, ma) = (variant(30).unwrap(), variant(25).unwrap());
    let volts = |c: u16| f64::from(c) * 3.0 / 65536.0 * 1.75;
    let amps = |c: u16| f64::from(c) * 3.0 / 65536.0 * 10.0;
    for (nm, u, i) in [(-5_000_000, 0.0, 4.0), (0, 2.5, 12.0), (5_000_000, 5.0, 20.0), (i32::MAX, 5.1, 20.32)] {
        assert!((volts(code(&v, nm)) - u).abs() < 1e-3, "{nm}: {} V", volts(code(&v, nm)));
        assert!((amps(code(&ma, nm)) - i).abs() < 1e-2, "{nm}: {} mA", amps(code(&ma, nm)));
    }
    assert_eq!(code(&v, i32::MIN), 0);
    assert!((volts(alarm(&v)) - 5.2).abs() < 1e-3 && (amps(alarm(&ma)) - 3.0).abs() < 1e-3);
}

#[test]
fn a_lost_line_raises_the_alarm_and_hold_wins_over_all() {
    use sense::Sensor;
    let kept = Kept { table: table(), temperature: 230 };
    let mut s =
        T1::new(Bell { bright: 0.0, ..Bell::at(700.0) }, Page(Some(kept), false), variant(30).unwrap(), [0; PIXELS]);
    let seen = s.step();
    assert_eq!((seen, s.code(seen)), (Seen::Lost(Miss::Dark), alarm(&s.variant)));
    s.hold(0);
    assert_eq!(s.code(seen), code(&s.variant, 0));
    s.release();
    assert_eq!(s.code(seen), alarm(&s.variant));
    assert_eq!(s.raw(4), (i32::MIN, u16::MAX, 230));
}

#[test]
fn a_jump_of_the_target_is_not_smeared() {
    let kept = Kept { table: table(), temperature: 230 };
    let mut s = T1::new(Bell::at(700.0), Page(Some(kept), false), variant(30).unwrap(), [0; PIXELS]);
    (0..20).for_each(|_| _ = s.step());
    s.camera.place = 900.0;
    let Seen::Value(v) = s.step() else { panic!() };
    assert!((v - s.kept.table.at(900 * FINE).unwrap()).abs() < 1000, "{v}");
}

#[test]
fn the_thermometer_follows_the_formula_of_the_ntc() {
    for t in -5..60 {
        let r = (3380.0 * (1.0 / (273.15 + f64::from(t)) - 1.0 / 298.15)).exp();
        let got = f64::from(t1_core::warmth((4096.0 * r / (1.0 + r)).round() as u16)) / 10.0;
        assert!((got - f64::from(t)).abs() < 0.25, "{t}: {got}");
    }
    assert!(t1_core::warmth(4095) < -200 && t1_core::warmth(0) > 1000, "open and shorted: outside of all real values");
}
