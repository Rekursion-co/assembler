//! Both programs against a chip that only exists here: a coil that answers with a formula, a clock and a flash.

use coil_core::button::{self, Button, VARIANTS};
use coil_core::metal::{self, Switch};
use coil_core::{Chip, Kept};
use sense::{Frame, Sensor, Table, answer};

#[derive(Clone, Default)]
struct Toy {
    raw: Option<i32>,
    noise: i32,
    seed: u32,
    warm: i16,
    us: u64,
    flash: Option<Kept>,
    torn: bool,
}

impl Chip for Toy {
    fn measure(&mut self) -> Option<i32> {
        self.seed = self.seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        let n = if self.noise > 0 { (self.seed >> 8) as i32 % (2 * self.noise + 1) - self.noise } else { 0 };
        self.raw.map(|r| r + n)
    }
    fn warm(&mut self) -> i16 {
        self.warm
    }
    fn number(&self) -> [u8; 12] {
        *b"twelve bytes"
    }
    fn keep(&mut self, k: &Kept) -> bool {
        if !self.torn {
            self.flash = Some(*k);
        }
        !self.torn
    }
    fn now(&mut self) -> u32 {
        (self.us / 1000) as u32
    }
}

/// Raw number of steel at this distance in um: close to the calculated curve of the coil.
fn steel(um: f64) -> i32 {
    (-4_800_000.0 * (-um / 900.0).exp() - 30_000.0 * (-um / 4000.0).exp()) as i32 + 12_345
}

fn table(points: &[(i32, i32)]) -> Table {
    let mut t = Table { n: points.len(), ..Table::default() };
    for (i, (r, v)) in points.iter().enumerate() {
        (t.raw[i], t.value[i]) = (*r, *v);
    }
    t
}

const PLACES: [f64; 9] = [200.0, 500.0, 1000.0, 1400.0, 1800.0, 2400.0, 3500.0, 6000.0, 20_000.0];

fn switch() -> Switch<Toy> {
    let mut s = Switch::new(Toy { raw: Some(steel(20_000.0)), ..Toy::default() }, None);
    let t = table(&PLACES.map(|um| (steel(um), (um * 1000.0) as i32)));
    assert!(s.store(&t));
    assert!(!s.ready(), "a table alone does not switch");
    assert!(s.limit(steel(1600.0), steel(1760.0)));
    s
}

/// Runs for some measurements, the output follows the transistor.
fn run(s: &mut Switch<Toy>, n: u32) -> bool {
    let mut out = s.is_on() && !s.overloaded();
    for _ in 0..n {
        s.chip.us += u64::from(metal::PERIOD);
        out = s.step(out);
    }
    out
}

#[test]
fn switches_at_its_limits_from_both_sides() {
    let mut s = switch();
    let away = steel(20_000.0);
    for mirror in [false, true] {
        let mut at = |um: f64| {
            s.chip.raw = Some(if mirror { 2 * away - steel(um) } else { steel(um) });
            run(&mut s, 10)
        };
        assert!(!at(5000.0));
        assert!(!at(1650.0));
        assert!(at(1590.0));
        assert!(at(1700.0), "hysteresis");
        assert!(!at(1770.0));
    }
}

#[test]
fn distance_is_the_same_on_both_sides() {
    let mut s = switch();
    let away = steel(20_000.0);
    s.chip.raw = Some(steel(1000.0));
    let a = s.value().0.unwrap();
    s.chip.raw = Some(2 * away - steel(1000.0));
    assert_eq!(s.value().0.unwrap(), a);
    assert!((a - 1_000_000).abs() < 1000);
}

#[test]
fn answers_a_flag_in_time() {
    let mut s = switch();
    run(&mut s, 20);
    s.chip.raw = Some(steel(1000.0));
    let mut n = 0;
    let mut out = false;
    while !out {
        s.chip.us += u64::from(metal::PERIOD);
        out = s.step(out);
        n += 1;
    }
    assert!(n * metal::PERIOD <= 1000, "{n} measurements");
}

#[test]
fn never_on_when_something_is_missing() {
    let near = Some(steel(100.0));
    let mut s = Switch::new(Toy { raw: near, ..Toy::default() }, None);
    assert!(!run(&mut s, 50), "no table");
    assert!(!s.limit(-1_000_000, -500_000), "limits need a table");
    let mut s = switch();
    s.chip.raw = near;
    assert!(run(&mut s, 50));
    s.chip.raw = None;
    assert!(!run(&mut s, 1), "a coil that does not swing switches off at once");
    // a broken table in the flash
    let mut k = s.kept;
    k.table.raw[3] = k.table.raw[2];
    let mut s = Switch::new(Toy { raw: near, ..Toy::default() }, Some(k));
    assert!(!run(&mut s, 50));
    // a new table takes the old limits away
    let mut s = switch();
    let t = s.kept.table;
    assert!(s.store(&t));
    s.chip.raw = near;
    assert!(!run(&mut s, 50));
}

#[test]
fn wrong_limits_are_refused() {
    let mut s = switch();
    let away = steel(20_000.0);
    assert!(!s.limit(steel(1760.0), steel(1600.0)), "off nearer than on");
    assert!(!s.limit(steel(1600.0), steel(1600.0)), "no hysteresis");
    assert!(!s.limit(steel(1600.0), 2 * away - steel(1800.0)), "on both sides");
    assert!(!s.limit(steel(1600.0), away), "would never go off");
    s.chip.torn = true;
    let old = s.kept;
    assert!(!s.limit(steel(1500.0), steel(1760.0)), "flash");
    assert_eq!(s.kept, old);
}

#[test]
fn a_short_circuit_rests() {
    let mut s = switch();
    s.chip.raw = Some(steel(500.0));
    let mut on = 0;
    for _ in 0..40_000 {
        s.chip.us += u64::from(metal::PERIOD);
        on += u32::from(s.step(false)); // the output never gets high
    }
    let share = f64::from(on) / 40_000.0;
    assert!(share > 0.0 && share < 0.01, "on for {share} of the time");
    assert!(s.is_on() && s.overloaded());
    let ok = run(&mut s, 800);
    assert!(ok, "comes back when the short is gone");
}

fn force(n: i32) -> i32 {
    // raw number over force: a line that bends by some per cent, 1 per N x 5000
    let x = f64::from(n) / 1000.0;
    (-60_000.0 + 5000.0 * x + 6.0 * x * x) as i32
}

fn cell() -> Button<Toy> {
    let mut s = Button::new(Toy { raw: Some(force(0)), warm: button::CALM, ..Toy::default() }, VARIANTS[0], None);
    let points: Vec<_> = (0..=11).map(|i| (force(4000 * i), 4000 * i)).collect();
    assert!(s.store(&table(&points)));
    s
}

fn settle(s: &mut Button<Toy>, n: u32) -> i32 {
    (0..n)
        .map(|_| {
            s.chip.us += u64::from(button::PERIOD);
            s.step()
        })
        .last()
        .unwrap()
}

#[test]
fn shows_the_force() {
    let mut s = cell();
    for n in [0, 1000, 10_000, 30_500, 44_000] {
        s.chip.raw = Some(force(n));
        let uv = settle(&mut s, 10);
        let want = 500_000 + (4_000_000i64 * i64::from(n) / 44_000) as i32;
        assert!((uv - want).abs() < 2500, "{n} mN: {uv} uV, not {want}");
        assert!((s.value().0.unwrap() - n).abs() < 30);
    }
}

#[test]
fn warmth_is_taken_off() {
    let mut s = cell();
    let v = VARIANTS[0];
    for warmer in [-10, 10] {
        s.chip.warm = button::CALM + 10 * warmer;
        for n in [0, 20_000, 44_000] {
            // the zero moves and the plate gets softer
            let bend = f64::from(force(n) - force(0)) * (1.0 + f64::from(v.slope) * 1e-6 * f64::from(warmer));
            s.chip.raw = Some(force(0) + bend as i32 + v.zero * i32::from(warmer));
            settle(&mut s, 10);
            let got = s.value().0.unwrap();
            assert!((got - n).abs() < 40, "{warmer} K: {got} mN, not {n}");
        }
    }
}

#[test]
fn too_much_does_not_read_as_nothing() {
    let mut s = cell();
    s.chip.raw = Some(force(90_000));
    assert_eq!(settle(&mut s, 10), 4_800_000);
    s.chip.raw = Some(force(-9000));
    assert_eq!(settle(&mut s, 10), 300_000);
    s.chip.raw = None;
    assert_eq!(settle(&mut s, 1), 0, "a dead coil shows 0 V at once");
}

#[test]
fn without_a_table_there_is_no_voltage() {
    let mut s = Button::new(Toy { raw: Some(1000), ..Toy::default() }, VARIANTS[1], None);
    assert_eq!(settle(&mut s, 30), 0);
    s.hold(111_000);
    assert_eq!(settle(&mut s, 30), 2_500_000, "but it can be asked for one");
    s.chip.us += 10_000_000;
    assert_eq!(settle(&mut s, 1), 0, "for ten seconds");
}

#[test]
fn pulse_fits_the_supply() {
    let v = |uv, supply| f64::from(button::pulse(uv, supply, 4096)) / 4096.0 * f64::from(supply) * 1510.0;
    for supply in [3200, 3300, 3400] {
        assert!((v(2_500_000, supply) - 2.5e6).abs() < 800.0);
    }
    assert_eq!(button::pulse(6_000_000, 3300, 4096), 4096);
    assert_eq!(button::pulse(-5, 3300, 4096), 0);
}

#[test]
fn over_the_wire() {
    let mut s = switch();
    s.chip.noise = 300;
    let (mut now, mut new) = (s.kept.table, Table::default());
    let mut ask = |c: u8, d: &[u8]| answer(&mut s, &mut now, &mut new, &Frame::new(c, d));
    assert_eq!(&ask(1, &[]).body()[..4], &[3, 1, 100, 0]);
    let raw = ask(2, &[6]);
    assert_eq!(raw.len, 8);
    let spread = u16::from_le_bytes([raw.data[4], raw.data[5]]);
    assert!((100..300).contains(&spread), "{spread}");
    assert_eq!(ask(7, &1i32.to_le_bytes()).command, 0x87);
    let mut b = cell();
    let (mut now, mut new) = (b.kept.table, Table::default());
    let e = answer(&mut b, &mut now, &mut new, &Frame::new(6, &[0; 8]));
    assert_eq!(e.command, 0xFF, "a force button has no limits");
}
