//! The distance sensor T1 in light: rays from the slit through the first lens to the target, back through the second lens and
//! two mirrors to the image chip, with noise, speckle, tilt, colour, other light, heat and the errors of all parts. The program
//! of the sensor (`t1-core`) takes the pictures, and the calibration goes over its wire as the machine N22 does it.
//!
//! Units: mm, µs, electrons. Frame of electronics/T1/optics.py: x along the board, y to the target, z up; here z = 0 is the plane of the beam.
//! The mirrors at 45 degrees are unfolded. Moving one of them only shifts light across the line of pixels.

use std::f64::consts::PI;
use std::sync::OnceLock;

use sense::{Frame, Table, answer};
use t1_core::line::FINE;
use t1_core::{Camera, Kept, Memory, PIXELS, T1, Variant, variant};

use super::values::Dice;
use crate::table::Design;

type V3 = [f64; 3];

fn dot(a: V3, b: V3) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

fn go(p: V3, d: V3, t: f64) -> V3 {
    [p[0] + d[0] * t, p[1] + d[1] * t, p[2] + d[2] * t]
}

fn unit(a: V3) -> V3 {
    let n = dot(a, a).sqrt();
    a.map(|v| v / n)
}

fn minus(a: V3, b: V3) -> V3 {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}

/// Direction in the plane of the board, degrees from x anticlockwise.
fn towards(deg: f64) -> V3 {
    let (s, c) = deg.to_radians().sin_cos();
    [c, s, 0.0]
}

/// Refractive index of N-BK7, Sellmeier formula with the constants of the data sheet of Schott.
pub fn n_bk7(um: f64) -> f64 {
    let s = um * um;
    let part = |b: f64, c: f64| b * s / (s - c);
    (1.0 + part(1.03961212, 0.00600069867) + part(0.231792344, 0.0200179144) + part(1.01046945, 103.560653)).sqrt()
}

/// A lens with two equal round faces. `axis`: the way the light goes.
#[derive(Clone, Copy, Debug)]
struct Lens {
    centre: V3,
    axis: V3,
    radius: f64,
    thick: f64,
    n: f64,
}

impl Lens {
    fn through(&self, mut p: V3, mut d: V3) -> (V3, V3) {
        for side in [-1.0, 1.0] {
            let ball = go(self.centre, self.axis, side * (self.thick / 2.0 - self.radius));
            let q = minus(p, ball);
            let b = dot(q, d);
            p = go(p, d, -b + side * (b * b - dot(q, q) + self.radius * self.radius).sqrt());
            let normal = minus(p, ball).map(|v| -v * side / self.radius);
            // Snell: n1 sin = n2 sin, written with vectors
            let k = if side < 0.0 { 1.0 / self.n } else { self.n };
            let normal = if dot(normal, d) > 0.0 { normal.map(|v| -v) } else { normal };
            let c = -dot(normal, d);
            let r = (1.0 - k * k * (1.0 - c * c)).sqrt();
            d = unit([0, 1, 2].map(|i| k * d[i] + (k * c - r) * normal[i]));
        }
        (p, d)
    }
}

/// The places of electronics/T1/optics.csv.
#[derive(Clone, Debug)]
pub struct Optics {
    pub name: String,
    pub near: f64,
    pub middle: f64,
    pub far: f64,
    pub front: f64,
    pub beam_x: f64,
    pub drop: f64, // from the plane of the beam to the slit
    chip_drop: f64,
    pub led_y: f64,
    pub slit: (f64, f64),
    pub stop1: (f64, f64),
    pub stop2: f64,
    pub lens1_y: f64,
    pub lens2: (f64, f64, f64),
    chip: (f64, f64, f64),
    pixel: (f64, f64),
    radius: f64,
    thick: f64,
    um: f64,
}

impl Optics {
    pub fn read(d: &Design, name: &str) -> Optics {
        let rows = d.rows("../electronics/T1/optics.csv");
        let at = |who: &str, what: &str| {
            let r = rows.iter().find(|r| &r["variant"] == who && &r["name"] == what);
            r.unwrap_or_else(|| panic!("no {who} {what} in optics.csv")).f("value")
        };
        let (own, all) = (|w: &str| at(name, w), |w: &str| at("all", w));
        Optics {
            name: name.into(),
            near: own("near"),
            middle: own("middle"),
            far: own("far"),
            front: all("front"),
            beam_x: all("beam.x"),
            drop: all("beam.z") - all("slit.z"),
            chip_drop: all("beam.z") - all("chip.z"),
            led_y: all("led.y"),
            slit: (all("slit.wide"), all("slit.long")),
            stop1: (all("stop1.wide"), all("stop1.high")),
            stop2: all("stop2.dia"),
            lens1_y: own("lens1.y"),
            lens2: (own("lens2.x"), own("lens2.y"), own("lens2.turn")),
            chip: (all("chip.x"), all("chip.y"), all("chip.turn")),
            pixel: (all("chip.pixel"), all("chip.high")),
            radius: all("lens.radius"),
            thick: all("lens.thick"),
            um: all("wave") / 1000.0,
        }
    }

    pub fn half(&self) -> f64 {
        (self.far - self.near) / 2.0
    }
}

/// How far one real piece is away from the drawing. All in mm, degrees or parts of one.
#[derive(Clone, Debug, Default)]
pub struct Flaws {
    slit: f64,
    lens1: [f64; 2],
    lens2: [f64; 2],
    turn2: f64,
    chip: [f64; 2], // along the pixels, and across the plane of the chip (height)
    chip_turn: f64,
    radius: [f64; 2],
    /// Growth of the plastic with heat, as a part of the usual value less 1.
    plastic: f64,
    /// Each pixel is a little more or less sensitive.
    grain: f64,
    seed: u64,
}

/// Printed parts ±0.10 mm after pressing on pins, chip placed by N21 ±0.15 mm, focal length ±1 % (data sheet of 32-964),
/// pixels ±10 % at most (data sheet of the chip), taken as 3 % standard deviation, plastic ±30 % (assumed).
pub fn flaws(dice: &mut Dice) -> Flaws {
    let mut of = |half: f64| dice.between(-half, half);
    Flaws {
        slit: of(0.10),
        lens1: [of(0.10), of(0.10)],
        lens2: [of(0.10), of(0.10)],
        turn2: of(0.5),
        chip: [of(0.15), of(0.10)],
        chip_turn: of(1.0),
        radius: [of(0.01), of(0.01)],
        plastic: of(0.3),
        grain: 0.03,
        seed: (of(1.0).abs() * 4e9) as u64,
    }
}

/// What stands in front of the sensor.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Target {
    /// mm from the front.
    pub at: f64,
    /// Part of the light that comes back, matt.
    pub white: f64,
    /// Shine: part of `white` that goes into a lobe around the mirrored beam, and its half width in degrees.
    pub shine: (f64, f64),
    /// Turn of the surface around the height of the line, and up or down, degrees.
    pub tilt: (f64, f64),
    /// A mirror at 45 degrees on the way: part that it reflects.
    pub mirror: f64,
    /// Other light on the target, lux, and the part of it that swings between two pictures.
    pub lux: (f64, f64),
    /// Part of the light that comes from beyond the middle of the line: 1 everywhere the same, 0.1 an edge from white to dark.
    pub edge: f64,
    /// Speckle of the surface: 1 is a metal that keeps the polarisation, the worst there is. A new number: the target has moved sideways.
    pub speckle: (f64, u64),
    /// The target slides past: new speckle in each picture.
    pub moves: bool,
    /// °C.
    pub warm: f64,
}

pub const PAPER: Target = Target {
    at: 30.0,
    white: 0.85,
    shine: (0.0, 20.0),
    tilt: (0.0, 0.0),
    mirror: 1.0,
    lux: (0.0, 0.0),
    edge: 1.0,
    speckle: (0.0, 1),
    moves: false,
    warm: 23.0,
};

/// Light of the lamp: 7 cd at 150 mA from a window of 2.74 x 2.14 mm, 238 lm/W at 625 nm (CIE 1931). Even over the window. mW/mm2 sr
pub const RADIANCE: f64 = 5.0;
/// Uncoated N-BK7 loses 4.2 % at each face (Fresnel). Protected aluminium: 85 % at least (data sheet of 31-004).
pub const LENS_PASS: f64 = 0.918;
pub const MIRROR_PASS: f64 = 0.85;
/// Electrons for each photon of 625 nm. ASSUMED: the data sheet gives no value, only 280 V/(lx s) for lamp light.
const YIELD: f64 = 0.5;
const PHOTON_J: f64 = 3.18e-19;
/// Data sheet of the S13131: 45 µV for each electron, readout 0.4 mV (1.0 at most), dark 0.6 V. The converter has 3.3 V / 4096.
const PER_STEP: f64 = 3.3 / 4096.0 / 45e-6;
const READ_STEPS: f64 = 0.4e-3 / (3.3 / 4096.0);
const CONVERTER_STEPS: f64 = 1.0; // noise of the STM32G031 converter, about 10.5 good bits
const DARK_STEPS: f64 = 745.0;
const FULL_STEPS: f64 = 1.1 / (3.3 / 4096.0); // the worst chip is full at 1.1 V
/// Growth with heat, 1/K, usual values: FR4 along the board, and printed PETG, 60 to 70 ppm/K. One roll of plastic differs from the next, see `flaws`.
const FR4: f64 = 14e-6;
const PLASTIC: f64 = 65e-6;
const WARM0: f64 = 23.0;

/// Pins of the cell, electronics/T1/circuit.py. Growth goes out from them.
const PINS2: [(f64, f64); 2] = [(25.3, 23.2), (34.5, 16.6)];

/// One real sensor: what the light of the lamp and other light give at each pixel in one microsecond.
pub struct Piece {
    pub o: Optics,
    pub flaws: Flaws,
    grain: Vec<f64>,
}

/// Contrast of the speckle under a lamp that is not a point. The slit is a lamp without order, so the opening of the first lens, seen from the
/// target, works like a lamp of this size (Hopkins). Two of its points give patterns that are alike as far as the opening of the second lens
/// covers itself when it is moved by the angle between them (Goodman, Speckle Phenomena in Optics, lamps of finite size). Angles in radians.
fn contrast(lamp: (f64, f64), eye: f64) -> f64 {
    const N: usize = 24;
    let mut sum = 0.0;
    // the difference of two places on an even lamp has the shape of a tent
    for i in 0..N {
        for k in 0..N {
            let (u, v) = ((i as f64 + 0.5) / N as f64, (k as f64 + 0.5) / N as f64);
            let s = ((u * lamp.0).hypot(v * lamp.1) / eye).min(1.0);
            let alike = 2.0 / PI * (s.acos() - s * (1.0 - s * s).sqrt());
            sum += 4.0 * (1.0 - u) * (1.0 - v) * alike * alike;
        }
    }
    (sum / (N * N) as f64).sqrt()
}

const ACROSS: usize = 31; // points across the line on the target
const RAYS: usize = 9; // rays across each opening

/// Light in the pixels in one microsecond.
#[derive(Clone)]
pub struct Light {
    /// Electrons from the lamp.
    pub line: Vec<f64>,
    /// Electrons from other light, the same everywhere.
    pub other: f64,
    /// Spread of the speckle in one pixel, as a part of its light.
    pub speckle: f64,
}

impl Piece {
    pub fn new(o: &Optics, flaws: Flaws) -> Piece {
        let mut dice = Dice::new(flaws.seed);
        let grain = (0..PIXELS).map(|_| 1.0 + flaws.grain * dice.normal()).collect();
        Piece { o: o.clone(), flaws, grain }
    }

    fn plastic(&self) -> f64 {
        PLASTIC * (1.0 + self.flaws.plastic)
    }

    fn lens1(&self, dt: f64) -> Lens {
        // the first lens stands on two pins under the beam: it cannot move sideways with the heat, only along the beam
        let far = (self.o.lens1_y - 11.5).min(23.6 - self.o.lens1_y);
        let y = self.o.lens1_y + self.flaws.lens1[1] + dt * (FR4 * self.o.lens1_y + self.plastic() * far);
        let x = self.o.beam_x * (1.0 + FR4 * dt) + self.flaws.lens1[0];
        Lens {
            centre: [x, y, 0.0],
            axis: [0.0, 1.0, 0.0],
            radius: self.o.radius * (1.0 + self.flaws.radius[0]),
            thick: self.o.thick,
            n: n_bk7(self.o.um) + 1e-6 * dt,
        }
    }

    fn lens2(&self, dt: f64) -> Lens {
        let (x, y, turn) = self.o.lens2;
        // foot of the lens on the line between its two pins: from there the plastic grows
        let (a, b) = (PINS2[0], PINS2[1]);
        let u = (b.0 - a.0, b.1 - a.1);
        let t = ((x - a.0) * u.0 + (y - a.1) * u.1) / (u.0 * u.0 + u.1 * u.1);
        let foot = (a.0 + t * u.0, a.1 + t * u.1);
        let warm = |v: f64, f: f64| v + dt * (FR4 * f + self.plastic() * (v - f));
        let centre = [warm(x, foot.0) + self.flaws.lens2[0], warm(y, foot.1) + self.flaws.lens2[1], 0.0];
        Lens {
            centre,
            axis: towards(turn + self.flaws.turn2),
            radius: self.o.radius * (1.0 + self.flaws.radius[1]),
            thick: self.o.thick,
            n: n_bk7(self.o.um) + 1e-6 * dt,
        }
    }

    /// Light across the line on the target: (x, µW for each step) and the middle of the line in x.
    fn line(&self, y: f64, dt: f64) -> (Vec<(f64, f64)>, f64) {
        let o = &self.o;
        let lens = self.lens1(dt);
        let path = lens.centre[1] - o.led_y * (1.0 + FR4 * dt) + o.drop;
        let x0 = o.beam_x * (1.0 + FR4 * dt) + self.flaws.slit;
        let mut hits = vec![];
        for s in 0..5 {
            let sx = x0 + o.slit.0 * ((s as f64 + 0.5) / 5.0 - 0.5);
            for i in 0..RAYS {
                for k in 0..RAYS {
                    let (u, v) = (((i as f64 + 0.5) / RAYS as f64 - 0.5), ((k as f64 + 0.5) / RAYS as f64 - 0.5));
                    let aim = [o.beam_x + u * o.stop1.0, lens.centre[1] - lens.thick / 2.0, v * o.stop1.1];
                    let from = [sx, lens.centre[1] - path, 0.0];
                    let (p, d) = lens.through(aim, unit(minus(aim, from)));
                    hits.push(p[0] + d[0] * (y - p[1]) / d[1]);
                }
            }
        }
        let mid = hits.iter().sum::<f64>() / hits.len() as f64;
        let solid = o.stop1.0 * o.stop1.1 / (path * path);
        let power = 1000.0 * RADIANCE * o.slit.0 * o.slit.1 * solid * LENS_PASS * MIRROR_PASS; // µW
        let wide = 0.6; // mm of the target that are looked at
        let mut bins = vec![0.0; ACROSS];
        for h in &hits {
            let at = ((h - mid) / wide + 0.5) * (ACROSS - 1) as f64;
            let i = at.floor().clamp(0.0, (ACROSS - 2) as f64) as usize;
            let f = (at - i as f64).clamp(0.0, 1.0);
            bins[i] += 1.0 - f;
            bins[i + 1] += f;
        }
        let each = power / hits.len() as f64;
        (
            bins.iter()
                .enumerate()
                .map(|(i, b)| (mid + wide * (i as f64 / (ACROSS - 1) as f64 - 0.5), b * each))
                .collect(),
            mid,
        )
    }

    pub fn picture(&self, t: &Target) -> Light {
        let o = &self.o;
        let dt = t.warm - WARM0;
        let y0 = o.front * (1.0 + FR4 * dt) + t.at;
        let (line, mid) = self.line(y0, dt);
        let lens = self.lens2(dt);
        let side = [-lens.axis[1], lens.axis[0], 0.0];
        let (cx, cy, turn) = o.chip;
        let turn = turn + self.flaws.chip_turn;
        let (along, across) = (towards(turn), towards(turn + 90.0));
        let grown = 1.0 + FR4 * dt;
        let deep = o.chip_drop + self.flaws.chip[1] + dt * self.plastic() * 3.0; // the cell holds the mirror 3 mm above its feet
        let chip = [cx * grown - across[0] * deep, cy * grown - across[1] * deep, 0.0];
        let slope = t.tilt.0.to_radians().tan();
        let normal = unit([slope, -1.0, t.tilt.1.to_radians().tan()]);
        let beam: V3 = [0.0, 1.0, 0.0];
        let k = 2.0 * dot(normal, beam);
        let glance = [0, 1, 2].map(|i| beam[i] - k * normal[i]);
        let mut out = vec![0.0; PIXELS + 1];
        let mut rays = vec![];
        for i in 0..RAYS {
            for k in 0..RAYS {
                let (u, v) =
                    (((i as f64 + 0.5) / RAYS as f64) * 2.0 - 1.0, ((k as f64 + 0.5) / RAYS as f64) * 2.0 - 1.0);
                if u * u + v * v <= 1.0 {
                    rays.push((u * o.stop2 / 2.0, v * o.stop2 / 2.0));
                }
            }
        }
        let area = PI * o.stop2 * o.stop2 / 4.0 / rays.len() as f64;
        // height of the line on the chip against the height of a pixel
        let far1 = (y0 - o.lens1_y) / (o.lens1_y - o.led_y + o.drop);
        let to_lens = minus(lens.centre, [mid, y0, 0.0]);
        let there = dot(to_lens, to_lens).sqrt();
        let back = dot(minus(chip, lens.centre), lens.axis).max(1.0);
        let high = o.slit.1 * far1 * back / there;
        let share = (o.pixel.1 / high).min(1.0);
        let (matt, lobe) = (t.white * (1.0 - t.shine.0) / PI, t.white * t.shine.0);
        let w = t.shine.1.to_radians();
        let lobe = lobe / (PI * w * w); // a bell with this half width, whole light 1
        for (x, uw) in &line {
            let uw = &(if *x > mid { uw * t.edge } else { *uw });
            if *uw == 0.0 {
                continue;
            }
            let y = y0 + (x - mid) * slope;
            for (u, v) in &rays {
                let mut aim = go(lens.centre, lens.axis, -lens.thick / 2.0);
                aim = go(aim, side, *u);
                aim[2] += v;
                let from = [*x, y, 0.0];
                let gap = minus(aim, from);
                let r2 = dot(gap, gap);
                let d = unit(gap);
                let off = dot(d, glance).clamp(-1.0, 1.0).acos();
                let shine = matt * dot(d, normal).max(0.0) + lobe * (-(off / w).powi(2)).exp();
                let got = uw * shine * area * dot(d, lens.axis) / r2;
                let (p, d) = lens.through(aim, d);
                let p = go(p, d, dot(minus(chip, p), across) / dot(d, across));
                let s = dot(minus(p, chip), along) / o.pixel.0 + PIXELS as f64 / 2.0 - self.flaws.chip[0] / o.pixel.0;
                // each ray lights three pixels, more in the middle: the grid of the rays must not show
                let i = s.floor();
                for (j, part) in [(i - 1.0, (1.0 - (s - i)) / 2.0), (i, 0.5), (i + 1.0, (s - i) / 2.0)] {
                    if (0.0..PIXELS as f64).contains(&j) {
                        out[j as usize] += got * part;
                    }
                }
            }
        }
        out.pop();
        // µW to electrons in a microsecond
        let gain = share * LENS_PASS * MIRROR_PASS * t.mirror * t.mirror * 1e-6 * 1e-6 / PHOTON_J * YIELD;
        out.iter_mut().zip(&self.grain).for_each(|(v, g)| *v *= gain * g);
        // a pixel is 63.5 µm high and holds many grains of the speckle, each as large as the finest thing that the lens can draw
        let grain = o.um / (o.stop2 / back) / 1000.0; // mm
        let many = (o.pixel.1 / grain) * (o.pixel.0 / grain).max(1.0);
        // white light on the target: 300 lm/W, picture of a bright surface (radiance x solid angle x pixel)
        let solid = PI * o.stop2 * o.stop2 / 4.0 / (back * back);
        let other = t.lux.0 / 300.0 * t.white / PI * solid * o.pixel.0 * o.pixel.1 * 1e-6 * LENS_PASS * MIRROR_PASS;
        let softer = contrast((o.stop1.0 / (y0 - o.lens1_y), o.stop1.1 / (y0 - o.lens1_y)), o.stop2 / there);
        Light { line: out, other: other * 1e-6 / PHOTON_J * YIELD, speckle: t.speckle.0 * softer / many.sqrt() }
    }
}

/// The piece with a target in front of it, as the program of the sensor sees it.
pub struct Eye {
    pub piece: Piece,
    pub target: Target,
    seen: Option<Light>,
    /// The line with its speckle.
    line: Vec<f64>,
    dice: Dice,
    /// Time that the pictures took, ms.
    pub ms: f64,
}

impl Eye {
    pub fn new(piece: Piece, target: Target, seed: u64) -> Eye {
        Eye { piece, target, seen: None, line: vec![], dice: Dice::new(seed), ms: 0.0 }
    }

    pub fn show(&mut self, target: Target) {
        // the same place with other speckle needs no new rays
        if (Target { speckle: self.target.speckle, moves: self.target.moves, ..target }) != self.target {
            self.seen = None;
        }
        self.target = target;
        self.line.clear();
    }
}

/// Mean 0, standard deviation 1, from a list of 65,536 drawn once: a simulated hour needs a billion of them.
fn bell(dice: &mut Dice) -> f64 {
    static ALL: OnceLock<Vec<f32>> = OnceLock::new();
    let all = ALL.get_or_init(|| {
        let mut d = Dice::new(77);
        (0..65536).map(|_| d.normal() as f32).collect()
    });
    f64::from(all[(dice.roll() * 65536.0) as usize])
}

impl Camera for Eye {
    fn shoot(&mut self, exposure: u32, picture: &mut [i16; PIXELS]) -> u16 {
        let target = &self.target;
        if self.line.is_empty() || target.moves {
            let light = self.seen.get_or_insert_with(|| self.piece.picture(target));
            let mut fixed = Dice::new(target.speckle.1);
            let dice = if target.moves { &mut self.dice } else { &mut fixed };
            self.line = light.line.iter().map(|v| v * (1.0 + light.speckle * bell(dice)).max(0.0)).collect();
        }
        let other = self.seen.as_ref().map_or(0.0, |l| l.other);
        let us = f64::from(exposure);
        self.ms += 2.0 * (us + 20.0 + 1590.0) / 1000.0; // two pictures: collect, and 1552 clocks of 1 µs to read
        let swing = target.lux.1;
        let dice = &mut self.dice;
        let mut top = 0;
        let read = READ_STEPS.powi(2) + CONVERTER_STEPS.powi(2);
        for (out, l) in picture.iter_mut().zip(self.line.iter()) {
            let mut one = |electrons: f64| {
                let n = (electrons / PER_STEP).min(FULL_STEPS);
                // the light itself, the chip and the converter
                let n = n + (n / PER_STEP + read).sqrt() * bell(dice);
                (n + DARK_STEPS).round().clamp(0.0, 4095.0)
            };
            let (light, dark) = (one((l + other * (1.0 + swing)) * us), one(other * us));
            top = top.max(light as u16);
            *out = (light - dark) as i16;
        }
        // the sensor learns its zero at the start and may be 100 steps too high in a bright room
        top.saturating_sub(DARK_STEPS as u16 + 100)
    }

    fn temperature(&mut self) -> i16 {
        (self.target.warm * 10.0).round() as i16
    }
}

/// Program memory of the simulated sensor.
#[derive(Default)]
pub struct Page(Option<Kept>);

impl Memory for Page {
    fn chip(&self) -> [u8; 12] {
        *b"simulated T1"
    }
    fn read(&self) -> Option<Kept> {
        self.0
    }
    fn write(&mut self, kept: &Kept) -> bool {
        self.0 = Some(*kept);
        true
    }
}

pub type Sensor = T1<Eye, Page, Box<[i16; PIXELS]>>;

/// The bench of N22: a sled with a glass scale. Its error is a slow wave and a slope, together at most 3 µm over 10 mm.
#[derive(Clone, Copy, Debug)]
pub struct Bench {
    slope: f64,
    wave: (f64, f64),
}

impl Bench {
    pub fn new(dice: &mut Dice) -> Bench {
        Bench { slope: dice.between(-1.5e-4, 1.5e-4), wave: (dice.between(0.0, 1.5e-3), dice.between(0.0, 2.0 * PI)) }
    }

    /// Where the target really is when the scale says `mm`, middle of the range at `mid`.
    pub fn really(&self, mm: f64, mid: f64) -> f64 {
        mm + self.slope * (mm - mid)
            + self.wave.0 * ((mm / 10.0 + self.wave.1).sin() - (mid / 10.0 + self.wave.1).sin())
    }
}

pub fn the_variant(o: &Optics) -> Variant {
    variant(o.name[1..].parse().unwrap()).unwrap()
}

pub const POINTS: usize = 32;

/// Calibrates one piece as N22 does it, over the wire. Gives the sensor and the seconds that it took.
pub fn calibrate(o: &Optics, flaws: Flaws, bench: &Bench, seed: u64) -> Option<(Sensor, f64)> {
    let white = Target { at: o.middle, speckle: (1.0, seed), ..PAPER };
    let mut s =
        T1::new(Eye::new(Piece::new(o, flaws), white, seed), Page::default(), the_variant(o), Box::new([0; PIXELS]));
    let (mut now, mut new) = (Table::default(), Table::default());
    let mut seconds = 0.0;
    let long = |f: &Frame, i: usize| i32::from_le_bytes(f.data[i..i + 4].try_into().unwrap());
    // a little more than the range, so that its ends lie inside of the table
    let half = o.half() * 1.01;
    let mut before = o.middle - half;
    for i in 0..POINTS {
        let mut mean = 0.0;
        // 16 places 7 µm apart around each point: each has other speckle and other pixels
        const NEAR: usize = 16;
        for k in 0..NEAR {
            let wish = o.middle - half + 2.0 * half * i as f64 / (POINTS - 1) as f64 + 0.007 * (k as f64 - 7.5);
            let scale = (wish * 1000.0).round() / 1000.0; // 1 µm
            seconds += 0.05 + (scale - before).abs() / 20.0;
            before = scale;
            let speckle = (1.0, seed.wrapping_mul(31).wrapping_add((i * NEAR + k) as u64 / 2));
            s.camera.show(Target { at: bench.really(scale, o.middle), speckle, ..white });
            let ms = s.camera.ms;
            let got = answer(&mut s, &mut now, &mut new, &Frame::new(2, &[0]));
            seconds += (s.camera.ms - ms) / 1000.0 + 0.01;
            if got.command != 0x82 || long(&got, 0) == i32::MIN {
                return None;
            }
            mean += f64::from(long(&got, 0)) / NEAR as f64;
        }
        let value = -half + 2.0 * half * i as f64 / (POINTS - 1) as f64;
        let d = [&[i as u8][..], &(mean.round() as i32).to_le_bytes(), &((value * 1e6).round() as i32).to_le_bytes()]
            .concat();
        answer(&mut s, &mut now, &mut new, &Frame::new(3, &d));
    }
    new.n = POINTS;
    let sum = new.sum();
    let got = answer(&mut s, &mut now, &mut new, &Frame::new(4, &[&[POINTS as u8][..], &sum.to_le_bytes()].concat()));
    (got.command == 0x84).then_some((s, seconds))
}

/// Reads a calibrated sensor `n` times after it has settled: mean error and spread in µm. None if it sees nothing.
pub fn read(s: &mut Sensor, t: Target, n: usize) -> Option<(f64, f64)> {
    use t1_core::Seen;
    s.camera.show(t);
    for _ in 0..14 {
        s.step();
    }
    let o = &s.camera.piece.o;
    let truth = (t.at - o.middle) * 1000.0;
    let mut v = vec![];
    for _ in 0..n {
        let Seen::Value(nm) = s.step() else { return None };
        v.push(f64::from(nm) / 1000.0 - truth);
    }
    let mean = v.iter().sum::<f64>() / n as f64;
    Some((mean, (v.iter().map(|x| (x - mean).powi(2)).sum::<f64>() / n as f64).sqrt()))
}

/// Reads a new surface `n` times: each time another piece of the same kind stands at the same distance and shows other speckle.
/// `slide`: each value is the mean over this many pictures while the surface slides past, 0 for one that stands still.
pub fn fresh(s: &mut Sensor, t: Target, slide: usize, n: usize, seed: u64) -> Option<(f64, f64)> {
    let mut v = vec![];
    for k in 0..n {
        let t = Target { speckle: (t.speckle.0, seed + 7919 * k as u64), moves: slide > 0, ..t };
        v.push(read(s, t, slide.max(16))?.0);
    }
    let mean = v.iter().sum::<f64>() / n as f64;
    Some((mean, (v.iter().map(|x| (x - mean).powi(2)).sum::<f64>() / (n - 1) as f64).sqrt()))
}

/// µm of the target for one pixel at this distance, by design.
pub fn per_pixel(o: &Optics, at: f64) -> f64 {
    let p = Piece::new(o, Flaws::default());
    let place = |at: f64| {
        let v = p.picture(&Target { at, ..PAPER }).line;
        v.iter().enumerate().map(|(i, w)| i as f64 * w).sum::<f64>() / v.iter().sum::<f64>()
    };
    (200.0 / (place(at + 0.1) - place(at - 0.1))).abs()
}

/// nm that the value rises for each °C by the design alone. Stands as `drift` in electronics/T1/core.
pub fn thermal(o: &Optics) -> f64 {
    let p = Piece::new(o, Flaws::default());
    let place = |at: f64, warm: f64| {
        let v = p.picture(&Target { at, warm, ..PAPER }).line;
        v.iter().enumerate().map(|(i, w)| i as f64 * w).sum::<f64>() / v.iter().sum::<f64>()
    };
    let m = o.middle;
    let slope = (place(m + 0.1, WARM0) - place(m - 0.1, WARM0)) / 0.2;
    (place(m, WARM0 + 10.0) - place(m, WARM0 - 10.0)) / 20.0 / slope * 1e6
}

/// Raw numbers in pixels, for people.
pub fn pixels(raw: i32) -> f64 {
    f64::from(raw) / f64::from(FINE)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_thin_lens_makes_its_picture_where_the_textbook_says() {
        assert!((n_bk7(0.5876) - 1.5168).abs() < 1e-4, "data sheet of N-BK7");
        let lens = Lens { centre: [0.0; 3], axis: [0.0, 1.0, 0.0], radius: 11.98, thick: 2.4, n: n_bk7(0.5876) };
        // parallel light near the axis meets 11.18 mm behind the last face: back focal length of Edmund 32-964
        let (p, d) = lens.through([0.05, -3.0, 0.0], [0.0, 1.0, 0.0]);
        let y = p[1] - p[0] * d[1] / d[0];
        assert!((y - 1.2 - 11.18).abs() < 0.05, "{y}");
    }

    fn one(name: &str, seed: u64) -> (Optics, Sensor, f64) {
        let o = Optics::read(&Design::here(), name);
        let mut dice = Dice::new(seed);
        let f = flaws(&mut dice);
        let (s, seconds) = calibrate(&o, f, &Bench::new(&mut dice), seed).expect("lost its line");
        (o, s, seconds)
    }

    #[test]
    fn speckle_moves_a_line_as_far_as_the_published_limit_says() {
        // Dorsch, Haeusler, Herrmann 1994: C wave / (2 pi sin u) for the place of one point in the picture, here with rows of a pixel beside each other
        let o = Optics::read(&Design::here(), "T25");
        let p = Piece::new(&o, Flaws { grain: 0.0, ..Flaws::default() });
        let light = p.picture(&Target { at: o.middle, speckle: (1.0, 1), ..PAPER });
        let mut dice = Dice::new(3);
        let places: Vec<f64> = (0..2000)
            .map(|_| {
                let v: Vec<f64> = light.line.iter().map(|v| v * (1.0 + light.speckle * bell(&mut dice))).collect();
                v.iter().enumerate().map(|(i, w)| i as f64 * w).sum::<f64>() / v.iter().sum::<f64>()
            })
            .collect();
        let mean = places.iter().sum::<f64>() / 2000.0;
        let spread = (places.iter().map(|x| (x - mean).powi(2)).sum::<f64>() / 2000.0).sqrt() * o.pixel.0 * 1000.0;
        // 19 mm behind a lens opening of 4.5 mm: the grains are 2.6 um wide, 24 of them lie in the height of a pixel
        let grain = o.um / (o.stop2 / 19.0);
        let rows = (o.pixel.1 * 1000.0 / grain).sqrt();
        assert!(
            (contrast((0.0, 0.0), 0.1) - 1.0).abs() < 0.01 && contrast((0.4, 0.4), 0.1) < 0.25,
            "a point, and a large lamp"
        );
        let softer = contrast((1.5 / 28.0, 4.0 / 28.0), 4.5 / 31.0);
        let point = softer * o.um / (PI * o.stop2 / 19.0) / rows;
        // our line is wider than a point: root of the squares of the places over the root of the grains
        let (sum, two) = (light.line.iter().sum::<f64>(), light.line.iter().map(|v| v * v).sum::<f64>());
        let mid = light.line.iter().enumerate().map(|(i, v)| i as f64 * v).sum::<f64>() / sum;
        let wide =
            (light.line.iter().enumerate().map(|(i, v)| v * v * (i as f64 - mid).powi(2)).sum::<f64>() / two).sqrt();
        let line = softer * wide * o.pixel.0 * 1000.0 / (sum * sum / two * o.pixel.0 * 1000.0 / grain).sqrt() / rows;
        assert!(spread > point && (spread / line - 1.0).abs() < 0.15, "{spread} um, a point {point}, a line {line}");
    }

    #[test]
    fn a_calibrated_sensor_is_right_all_over_its_range() {
        for (name, limit, time) in [("T30", 10.0, 60.0), ("T100", 100.0, 60.0)] {
            let (o, mut s, seconds) = one(name, 5);
            let mut worst: f64 = 0.0;
            for i in 0..20 {
                let at = o.near + (o.far - o.near) * (i as f64 + 0.5) / 20.0;
                worst = worst.max(read(&mut s, Target { at, ..PAPER }, 20).expect("no value").0.abs());
            }
            println!("{name}: {worst:.1} um, {seconds:.0} s");
            assert!(worst < limit && seconds < time, "{name}: {worst} um in {seconds} s");
        }
    }

    #[test]
    #[ignore = "prints numbers for README.md"]
    fn numbers_for_people() {
        for name in ["T30", "T25", "T60", "T100"] {
            let (o, mut s, seconds) = one(name, 11);
            println!("{name}: calibrated in {seconds:.0} s, drift by the rays {:.0} nm/K", thermal(&o));
            for at in [o.near, o.middle, o.far] {
                let at = at.clamp(o.near + 0.01, o.far - 0.01);
                let bright = Target { at, speckle: (1.0, 5), ..PAPER };
                let light = s.camera.piece.picture(&bright);
                let top = light.line.iter().cloned().fold(0.0, f64::max);
                println!("  {at:.0} mm: {:.1} um a pixel, {top:.1} electrons/us", per_pixel(&o, at));
                for (what, t) in [
                    ("white", bright),
                    ("milled", Target { white: 0.6, shine: (0.5, 15.0), ..bright }),
                    ("dark", Target { white: 0.08, ..bright }),
                    ("tilted 5", Target { tilt: (5.0, 5.0), ..bright }),
                    ("milled, tilted 2", Target { white: 0.6, shine: (0.5, 15.0), tilt: (2.0, 2.0), ..bright }),
                    ("3000 lx", Target { lux: (3000.0, 0.1), ..bright }),
                    ("35 C", Target { warm: 35.0, ..bright }),
                    ("20 C", Target { warm: 20.0, ..bright }),
                    ("edge", Target { edge: 0.1, ..bright }),
                ] {
                    let before = s.camera.ms;
                    let got = read(&mut s, t, 40);
                    let ms = (s.camera.ms - before) / 54.0;
                    let new = fresh(&mut s, t, 0, 12, 3);
                    println!("    {what:18} error, spread {got:.1?}, new surface {new:.1?} um, {ms:.1} ms a picture");
                }
            }
        }
    }

    #[test]
    fn the_drift_in_the_program_is_the_one_of_the_optics() {
        for name in ["T30", "T25", "T60", "T100"] {
            let o = Optics::read(&Design::here(), name);
            let (got, want) = (f64::from(the_variant(&o).drift), thermal(&o));
            assert!(
                (got - want).abs() < 0.03 * want.abs() + 20.0,
                "{name}: {got} in the program, {want:.0} by the rays"
            );
        }
    }
}
