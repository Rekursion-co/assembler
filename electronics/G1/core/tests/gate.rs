//! The whole program of G1 against a simple eye.

use g1_core::{Beat, FINE, Front, G1, Guard, Kept, Memory, REST, Variant, WINDOW};
use sense::{Frame, Sensor, Table, answer};

/// Flashes of a sender with a clock of its own, other light and noise.
struct Eye {
    flash: f64,
    ground: f64,
    /// Another light that swings: height and period in microseconds.
    lamp: (f64, f64),
    clock: f64,
    noise: u32,
    now: f64,
}

impl Eye {
    fn new(flash: f64) -> Eye {
        Eye { flash, ground: 40.0, lamp: (0.0, 25.0), clock: 1.01, noise: 7, now: 0.0 }
    }
}

impl Front for Eye {
    fn window(&mut self) -> [u16; WINDOW] {
        core::array::from_fn(|_| {
            self.now += 2.0;
            self.noise = self.noise.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
            let noise = 3.0 * (f64::from(self.noise >> 16) / 65536.0 - 0.5);
            let on = (self.now * self.clock) % 120.0 < 5.0;
            let swing = self.lamp.0 * (1.0 + (self.now / self.lamp.1 * std::f64::consts::TAU).sin()) / 2.0;
            (self.ground + swing + noise + if on { self.flash } else { 0.0 }).clamp(0.0, 4095.0) as u16
        })
    }
    fn temperature(&mut self) -> i16 {
        231
    }
}

#[derive(Default)]
struct Page(Option<Kept>);

impl Memory for Page {
    fn chip(&self) -> [u8; 12] {
        *b"G1 on a desk"
    }
    fn read(&self) -> Option<Kept> {
        self.0
    }
    fn write(&mut self, k: &Kept) -> bool {
        self.0 = Some(*k);
        true
    }
}

fn kept() -> Kept {
    let mut table = Table { n: 2, ..Table::default() };
    (table.raw[1], table.value[1]) = (100 * FINE, 1000);
    Kept { table, on: 60, off: 40 }
}

fn gate(flash: f64, variant: Variant) -> G1<Eye, Page> {
    G1::new(Eye::new(flash), Page(Some(kept())), variant)
}

fn run(g: &mut G1<Eye, Page>, n: usize) -> usize {
    (0..n).filter(|_| g.step()).count()
}

#[test]
fn a_beam_keeps_the_receiver_off_and_a_broken_beam_switches_it_on() {
    let mut g = gate(30.0, Variant::Receiver);
    run(&mut g, 10);
    assert_eq!(run(&mut g, 5000), 0);
    g.front.flash = 0.0;
    let first = (1..).find(|_| g.step()).unwrap();
    assert!(first <= 4, "{first} windows of 120 us");
    assert_eq!(run(&mut g, 5000), 5000);
    g.front.flash = 30.0;
    let back = (1..).find(|_| !g.step()).unwrap();
    assert!(back <= 4, "{back}");
}

#[test]
fn a_surface_switches_the_other_way() {
    let mut g = gate(30.0, Variant::Surface);
    run(&mut g, 10);
    assert_eq!(run(&mut g, 1000), 1000);
    g.front.flash = 0.0;
    run(&mut g, 10);
    assert_eq!(run(&mut g, 1000), 0);
}

#[test]
fn without_a_table_nothing_ever_switches() {
    for v in [Variant::Sender, Variant::Receiver, Variant::Surface] {
        let mut g = G1::new(Eye::new(0.0), Page(None), v);
        assert_eq!(run(&mut g, 1000), 0);
    }
    assert!(gate(0.0, Variant::Sender).step(), "a tested sender says so");
}

#[test]
fn lamps_that_swing_are_not_taken_for_the_beam() {
    for period in [20.0, 23.7, 33.3, 50.0, 1000.0, 10_000.0] {
        let mut g = gate(0.0, Variant::Receiver);
        g.front.lamp = (60.0, period);
        run(&mut g, 20);
        assert_eq!(run(&mut g, 4000), 4000, "{period} us");
    }
}

#[test]
fn steady_light_does_not_change_the_height_of_the_flash_until_the_eye_is_full() {
    let height = |ground: f64| {
        let (mut b, mut e) = (Beat::default(), Eye { ground, ..Eye::new(200.0) });
        let last = (0..40).map(|_| b.feed(&e.window())).last().unwrap();
        (last, b.blind)
    };
    let dark = height(10.0).0;
    assert!((height(3000.0).0 - dark).abs() < 3 * FINE);
    assert_eq!(height(4095.0), (0, true));
}

#[test]
fn the_guard_takes_a_short_off_and_tries_again() {
    let mut g = Guard::default();
    assert!((0..100).all(|_| g.step(true, true)));
    let on = (0..10_000).filter(|_| g.step(true, false)).count();
    assert!(on * 60 < 10_000, "on in {on} of 10000 windows");
    let mut g = Guard::default();
    (0..3).for_each(|_| _ = g.step(true, false));
    assert_eq!((0..).position(|_| g.step(true, true)).unwrap(), REST as usize);
    assert!(!g.step(false, false));
}

#[test]
fn the_calibrator_can_do_its_work_over_the_wire() {
    let mut g = G1::new(Eye::new(80.0), Page(None), Variant::Receiver);
    let (mut now, mut new) = (Table::default(), Table::default());
    let mut ask = |g: &mut G1<Eye, Page>, c: u8, d: &[u8]| answer(g, &mut now, &mut new, &Frame::new(c, d));
    assert_eq!(ask(&mut g, 1, &[]).body()[..2], [2, 2]);
    let raw = |f: Frame| i32::from_le_bytes(f.data[..4].try_into().unwrap());
    let bright = raw(ask(&mut g, 2, &[6]));
    assert!((bright - 80 * FINE).abs() < 3 * FINE, "{bright}");
    let mut t = Table { n: 2, ..Table::default() };
    (t.raw[1], t.value[1]) = (bright, 800);
    for i in 0..2 {
        let d = [&[i as u8][..], &t.raw[i].to_le_bytes(), &t.value[i].to_le_bytes()].concat();
        ask(&mut g, 3, &d);
    }
    assert_eq!(ask(&mut g, 4, &[&[2u8][..], &t.sum().to_le_bytes()].concat()).command, 0x84);
    let limits = |on: i32, off: i32| [on.to_le_bytes(), off.to_le_bytes()].concat();
    assert_eq!(ask(&mut g, 6, &limits(60, 80)), Frame::new(0xFF, &[1]), "on has to lie above off");
    assert_eq!(ask(&mut g, 6, &limits(60, 40)).command, 0x86);
    assert_eq!(g.kept, Kept { table: t, on: 60, off: 40 });
    let v = ask(&mut g, 5, &[]);
    assert!((raw(v) - 800).abs() < 60 && v.data[4] == 0);
    assert!(!g.limit(0, 0));
}
