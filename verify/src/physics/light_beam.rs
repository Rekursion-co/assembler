//! The light gate G1 in light: lamp and eye by their data sheets, the way between them, a surface in front of them, other light
//! and noise. The program of the sensor (`g1-core`) decides, and it is set over its wire as the machine N22 does it.
//!
//! Units: mm, µs, nW/mm2, steps of the converter.

use std::f64::consts::{LN_2, PI, TAU};

use g1_core::{Beat, FLASH, Front, G1, Kept, Memory, PERIOD, Variant, WINDOW};
use sense::{Frame, Table, answer};

use super::values::Dice;

/// Vishay VSMB2020X01: 40 mW/sr at 100 mA, at least half of it in a weak piece. Half light at 12 degrees.
pub const LAMP: f64 = 40.0;
pub const LAMP_WEAK: f64 = 0.5;
const LAMP_HALF: f64 = 12.0;
/// Vishay VEMD2020X01: 12 µA for 1 mW/cm2 (10,000 nW/mm2), 8.5 at least taken. Half at 15 degrees.
pub const EYE: f64 = 12e-6 / 10_000.0;
pub const EYE_WEAK: f64 = 0.7;
const EYE_HALF: f64 = 15.0;
/// Outside of the lens some light still leaves and enters: assumed, the sheets draw it as zero.
const SIDE: f64 = 0.02;
/// Current of the lamp: (3.13 V left in the store - 1.35 V lamp - 0.25 V transistor) / 15 ohm.
pub const AMPS: f64 = (3.13 - 1.35 - 0.25) / 15.0;
const LOAD: f64 = 100e3; // ohm
const STEP: f64 = 3.3 / 4096.0;
/// Load x (4 pF of the eye, 5 pF of the converter, 6 pF of the board).
const SLOW: f64 = 1.5; // µs
/// Lamp and eye stand 3.7 mm apart, both 2 mm below the top of the cap.
const APART: f64 = 3.7;
pub const DEEP: f64 = 2.0;

fn bell(deg: f64, half: f64) -> f64 {
    ((-LN_2 * (deg / half).powi(2)).exp()).max(SIDE * (deg.to_radians().cos()).max(0.0))
}

/// Light of a sender at a receiver, nW/mm2. `off`: degrees that each of them looks past the other.
pub fn beam(mm: f64, off: (f64, f64)) -> f64 {
    LAMP * AMPS / 0.1 * 1e6 / (mm * mm) * bell(off.0, LAMP_HALF) * bell(off.1, EYE_HALF)
}

/// Light that a matt surface sends back into the eye beside the lamp, nW/mm2. mm from the top of the cap, surface square to the beam.
/// `side`: half size of the surface.
pub fn echo(mm: f64, white: f64, side: f64) -> f64 {
    let h = mm + DEEP;
    let reach = side.min(3.0 * h * (LAMP_HALF.to_radians()).tan() + 4.0);
    const N: usize = 60;
    let cell = 2.0 * reach / N as f64;
    let mut sum = 0.0;
    for i in 0..N {
        for k in 0..N {
            let (x, y) = ((i as f64 + 0.5) * cell - reach, (k as f64 + 0.5) * cell - reach);
            let to = |at: f64| {
                let r2 = x * x + (y - at) * (y - at) + h * h;
                (r2, h / r2.sqrt())
            };
            let ((a2, ca), (b2, cb)) = (to(APART / 2.0), to(-APART / 2.0));
            let deg = |c: f64| c.clamp(-1.0, 1.0).acos().to_degrees();
            // the wall between lamp and eye reaches to the top of the cap: nothing goes from one to the other below it
            let falls = LAMP * AMPS / 0.1 * 1e6 * bell(deg(ca), LAMP_HALF) * ca / a2;
            sum += falls * white / PI * cb * bell(deg(cb), EYE_HALF) / b2 * cell * cell;
        }
    }
    sum
}

/// Steps of the converter for light at the eye.
pub fn steps(nw: f64) -> f64 {
    nw * EYE * LOAD / STEP
}

/// Lux of the sun that fill the eye: 110 lm/W, 35 % of the power where the eye sees (750 to 1050 nm). For a filament lamp 20 lm/W and 40 %.
pub fn blinding(lm_w: f64, share: f64) -> f64 {
    let full = 3.3 / LOAD / EYE; // nW/mm2
    full * 1e-3 / share * lm_w // nW/mm2 = 1e-3 W/m2
}

/// What the eye sees: flashes of a lamp with a clock of its own, steady light, light that swings.
pub struct Eye {
    pub flash: f64, // steps
    pub ground: f64,
    pub swing: (f64, f64), // steps, µs
    pub clock: f64,
    now: f64,
    /// Time inside of the period, where the flash of the lamp starts.
    pub shift: f64,
    dice: Dice,
}

impl Eye {
    pub fn new(flash: f64, seed: u64) -> Eye {
        Eye { flash, ground: 30.0, swing: (0.0, 100.0), clock: 1.0, now: 0.0, shift: 40.0, dice: Dice::new(seed) }
    }
}

impl Front for Eye {
    fn window(&mut self) -> [u16; WINDOW] {
        // noise: 1 step of the converter, and the light itself: sqrt(2 q I B), B = 1 / (4 R C)
        let amps = |s: f64| s * STEP / LOAD;
        let grain = |s: f64| (2.0 * 1.6e-19 * amps(s) * 1e6 / (4.0 * SLOW)).sqrt() * LOAD / STEP;
        core::array::from_fn(|_| {
            self.now += 2.0;
            let t = (self.now * self.clock + self.shift) % f64::from(PERIOD);
            let on = f64::from(FLASH);
            let up = |t: f64| 1.0 - (-t / SLOW).exp();
            let f = if t < on { up(t) } else { up(on) * (-(t - on) / SLOW).exp() };
            let swing = self.swing.0 * (1.0 + (TAU * self.now / self.swing.1).sin()) / 2.0;
            let light = self.ground + swing;
            let noise = self.dice.normal() * 1f64.hypot(grain(light));
            (light + self.flash * f + noise).round().clamp(0.0, 4095.0) as u16
        })
    }

    fn temperature(&mut self) -> i16 {
        230
    }
}

#[derive(Default)]
pub struct Page(Option<Kept>);

impl Memory for Page {
    fn chip(&self) -> [u8; 12] {
        *b"simulated G1"
    }
    fn read(&self) -> Option<Kept> {
        self.0
    }
    fn write(&mut self, k: &Kept) -> bool {
        self.0 = Some(*k);
        true
    }
}

pub type Gate = G1<Eye, Page>;

/// Limits that N22 sets, in thousandths of the unit. A beam: 37 and 27 nW/mm2, 5.5 and 4 steps of an average piece.
pub const BEAM: (i32, i32) = (370, 270);
/// A surface: 1000 is white paper at 15 mm. On at 470: white paper from 2 to 25 mm, the range that the EX-14A promises.
pub const NEAR: (i32, i32) = (470, 400);

/// N22 sets a gate over its wire: `dark` and `known` are the steps of a flash with nothing and with the reference in front of it.
/// The reference is worth `worth` thousandths.
pub fn set(variant: Variant, known: f64, worth: i32, limits: (i32, i32), seed: u64) -> Option<Gate> {
    let mut g = G1::new(Eye::new(0.0, seed), Page::default(), variant);
    let (mut now, mut new) = (Table::default(), Table::default());
    let long = |f: &Frame| i32::from_le_bytes(f.data[..4].try_into().unwrap());
    let mut raw = [0; 2];
    for (r, light) in raw.iter_mut().zip([0.0, known]) {
        g.front.flash = light;
        let got = answer(&mut g, &mut now, &mut new, &Frame::new(2, &[9]));
        *r = (got.command == 0x82).then(|| long(&got))?;
    }
    // the third point lies on the same line, near the end of the converter
    let per = f64::from(raw[1] - raw[0]) / f64::from(worth);
    let far = 200_000;
    let points = [(raw[0], 0), (raw[1], worth), (raw[0] + (per * f64::from(far)) as i32, far)];
    for (i, (r, v)) in points.iter().enumerate() {
        let d = [&[i as u8][..], &r.to_le_bytes(), &v.to_le_bytes()].concat();
        answer(&mut g, &mut now, &mut new, &Frame::new(3, &d));
    }
    let sum = [&[3u8][..], &new_sum(&points).to_le_bytes()].concat();
    let stored = answer(&mut g, &mut now, &mut new, &Frame::new(4, &sum)).command == 0x84;
    let both = [limits.0.to_le_bytes(), limits.1.to_le_bytes()].concat();
    (stored && answer(&mut g, &mut now, &mut new, &Frame::new(6, &both)).command == 0x86).then_some(g)
}

fn new_sum(points: &[(i32, i32)]) -> u32 {
    let mut t = Table { n: points.len(), ..Table::default() };
    for (i, p) in points.iter().enumerate() {
        (t.raw[i], t.value[i]) = *p;
    }
    t.sum()
}

/// Longest time from a change of the light to the output, µs, over all places of the change inside of a window.
pub fn slowest(g: &mut Gate, bright: f64) -> f64 {
    let mut worst: f64 = 0.0;
    for (from, to) in [(bright, 0.0), (0.0, bright)] {
        for place in 0..12 {
            g.front.flash = from;
            g.front.shift = 10.0 * f64::from(place);
            (0..12).for_each(|_| _ = g.step());
            let was = g.step();
            g.front.flash = to;
            let n = (1..100).find(|_| g.step() != was).unwrap_or(1000);
            // the change may come right after a flash, and the processor needs up to half a window for its answer
            worst = worst.max(f64::from(n * PERIOD) + f64::from(PERIOD) / 2.0);
        }
    }
    worst
}

/// How often the output is wrong in so many windows.
pub fn wrong(g: &mut Gate, flash: f64, want: bool, windows: usize) -> usize {
    g.front.flash = flash;
    (0..12).for_each(|_| _ = g.step());
    (0..windows).filter(|_| g.step() != want).count()
}

/// Height that the program finds for a flash, without a table, in steps.
pub fn seen(flash: f64, seed: u64) -> f64 {
    let (mut b, mut e) = (Beat::default(), Eye::new(flash, seed));
    (0..200).map(|_| f64::from(b.feed(&e.window())) / 64.0).skip(20).sum::<f64>() / 180.0
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_far_surface_follows_the_formula_for_a_small_lamp() {
        // far away the spot is small against the way back: E = I / h2 x ... with the light spread over the lobe
        let (a, b) = (echo(200.0, 0.9, 1e3), echo(400.0, 0.9, 1e3));
        assert!((a / b - (402.0f64 / 202.0).powi(2)).abs() < 0.1, "{}", a / b);
        // all light of the lamp in its bell: I x 2 pi x integral of the bell
        let all: f64 = (0..900)
            .map(|i| (f64::from(i) + 0.5) / 10.0)
            .map(|d| bell(d, LAMP_HALF) * d.to_radians().sin() * 0.1f64.to_radians() * TAU)
            .sum();
        let most = LAMP * AMPS / 0.1 * 1e6 * all * 0.9 / PI / (202.0 * 202.0);
        assert!(a < most && a > 0.4 * most, "{a} of {most}");
    }

    #[test]
    fn the_program_finds_the_height_of_a_flash_and_no_flash_in_noise() {
        // the converter sees a flash of 5 us through a filter of 1.5 us: 96 % of its height
        for flash in [20.0, 100.0, 1000.0] {
            let got = seen(flash, 3) / flash;
            assert!((0.8..1.05).contains(&got), "{flash}: {got}");
        }
        assert!(seen(0.0, 4) < 1.5, "{}", seen(0.0, 4));
    }

    #[test]
    #[ignore = "prints numbers for README.md"]
    fn numbers_for_people() {
        println!(
            "lamp {AMPS:.3} A, eye full at {:.0} lx of sun, {:.0} lx of a filament",
            blinding(110.0, 0.35),
            blinding(20.0, 0.4)
        );
        for mm in [100.0, 226.0, 288.0, 300.0, 600.0, 1000.0] {
            let e = beam(mm, (0.0, 0.0));
            println!("{mm} mm: {e:.0} nW/mm2, {:.1} steps", steps(e));
        }
        let unit = echo(15.0, 0.85, 25.0);
        println!("white at 15 mm: {:.0} steps", steps(unit));
        for mm in [1.0, 2.0, 5.0, 10.0, 12.0, 15.0, 20.0, 25.0, 27.0, 30.0, 40.0, 60.0, 100.0] {
            println!(
                "{mm} mm: white {:.0}, needs {:.2}",
                1000.0 * echo(mm, 0.85, 25.0) / unit,
                0.47 * unit / echo(mm, 1.0, 25.0)
            );
        }
    }
}
