//! F1, the force button of our own: the bending metal, the coils that see it, the electronics, and what each place of the design needs.

use std::collections::BTreeMap;
use std::f64::consts::PI;
use std::sync::{Arc, Mutex};

use coil_core::button::{Button, CALM, VARIANTS, pulse};
use coil_core::swing;
use sense::{Sensor, Table};

use super::nest_bench::{BOW, Bench, CONVERTER, GAIN, NO_ERRORS, Piece, RANGE};
use super::panel::{Panel, Planter, nest, pads, places, remember};
use super::two_coils::{Amplifier, BETA, COPPER, Law, World, coils, loaded, mutual, value};
use crate::faults::{Fault, every, first, is, set, times};
use crate::judge::{Finding, Worst, least, missing, most, none};
use crate::physics::brick::{Body, Moves, Stuff, mises};
use crate::physics::coil::{Coil, Metal, Plate};
use crate::table::{Design, Row, num, numbers};

/// CuNi2SiCr, hardened (CW111C R650): thyssenkrupp data sheet. 140,000 MPa, 26 MS/m, at least 500 MPa at 0.2 %.
const ALLOY: Stuff = Stuff { e: 140_000.0, nu: 0.34 };
const ALLOY_SEES: Metal = Metal { sigma: 26e6, mu: 1.0 };
const YIELD: f64 = 500.0;
/// Side of the bricks in mm. With 0.33 mm the ways are 2 % larger, with 0.5 mm 7 % smaller.
const BRICK: f64 = 0.4;
/// FR4 along the glass. IPC-4101/21 laminates: 20,000 to 24,000 MPa
const FR4: Stuff = Stuff { e: 22_000.0, nu: 0.15 };
/// SAC305 at 25 C
const SOLDER: Stuff = Stuff { e: 45_000.0, nu: 0.36 };

pub struct Cup {
    pub name: String,
    pub range: f64,
    plate: f64,
    button: f64,
    floor: f64,
    body: Body,
    y0: usize,
    under: usize,
}

/// Half of the button, cut at x = 0. y goes from the wires to the far side, the middle is at 0.
impl Cup {
    pub fn read(r: &Row, h: f64) -> Cup {
        let (plate, floor, foot, top) = (r.f("plate_mm"), r.f("floor_z_mm"), r.f("foot_z_mm"), r.f("top_z_mm"));
        let (out, bore, button) = (r.f("ring_out_mm") / 2.0, r.f("bore_mm") / 2.0, r.f("button_mm") / 2.0);
        let (slot, tab_r, tab_out, tab) =
            (r.f("slot_mm") / 2.0, r.f("tab_r_mm"), r.f("tab_out_mm"), r.f("tab_deg") / 2.0);
        let tabs = numbers(&r["tabs_deg"], &[' ']);
        let n = (out / h).ceil() as usize;
        let x: Vec<f64> = (0..=n).map(|i| i as f64 * h).collect();
        let y: Vec<f64> = (0..=2 * n).map(|i| (i as f64 - n as f64) * h).collect();
        let solder = 2.0 + r.f("solder_mm");
        let mut z = vec![foot, 0.0, 0.5, 1.0, 1.5, 2.0, solder, floor];
        let parts = ((plate / 0.3).ceil() as usize).max(3);
        z.extend((1..=parts).map(|i| floor + plate * i as f64 / parts as f64));
        let high = top - floor - plate;
        let parts = ((high / 0.5).ceil() as usize).max(1);
        z.extend((1..=parts).map(|i| floor + plate + high * i as f64 / parts as f64));
        let mid: Vec<f64> = z.windows(2).map(|w| (w[0] + w[1]) / 2.0).collect();
        let mut body = Body::new(x, y, z.clone(), vec![ALLOY, FR4, SOLDER]);
        body.pour(|x, y, k| {
            let (q, z) = (x.hypot(y), mid[k]);
            let turn = y.atan2(x).to_degrees();
            // seen from above, half of it: a tab at 210 degrees lies at -30 in the mirror
            let near = tabs.iter().any(|t| {
                let t = if *t > 90.0 && *t < 270.0 { 180.0 - t } else { *t };
                ((turn - t + 540.0).rem_euclid(360.0) - 180.0).abs() <= tab
            });
            if z > floor + plate {
                (q <= button).then_some(0)
            } else if z > floor {
                (q <= out).then_some(0)
            } else if q >= bore && q <= out {
                if y < 0.0 && x <= slot { (z < 2.0 && z > 0.0 && x <= slot - 0.2).then_some(1) } else { Some(0) }
            } else if z > solder {
                (near && q >= tab_r && q < bore).then_some(0)
            } else if z > 2.0 {
                (near && q >= tab_r && q <= tab_out).then_some(2)
            } else if z > 0.0 {
                (q <= bore - 0.3 || (y < 0.0 && x <= slot - 0.2)).then_some(1)
            } else {
                None
            }
        });
        let under = z.iter().position(|v| *v == floor).unwrap();
        Cup { name: r["variant"].to_string(), range: r.f("range_N"), plate, button, floor, body, y0: n, under }
    }

    /// 1 N on the button while the foot lies on a few spots of its ring only, 16 degrees wide.
    fn press_on(&self, spots: &[f64]) -> Moves {
        let b = &self.body;
        let foot = b.z[0];
        self.push([0.0, 0.0], |i| {
            let [x, y, z] = b.place(i);
            let turn = y.atan2(x).to_degrees();
            let down = z == foot && spots.iter().any(|s| (turn - s).abs() < 8.0);
            [x == 0.0, i == b.node(0, b.y.len() - 1, 0), down]
        })
    }

    /// 1 N on the button, on a spot of 0.6 mm. `how`: mm beside the middle along y, and N along y. `stuck`: the foot cannot slide at all, otherwise it slides without friction.
    pub fn press(&self, how: [f64; 2], stuck: bool) -> Moves {
        let b = &self.body;
        let (foot, far) = (b.z[0], b.node(0, b.y.len() - 1, 0));
        self.push(how, |i| {
            let [x, _, z] = b.place(i);
            let down = z == foot;
            [x == 0.0 || (down && stuck), (down && stuck) || i == far, down]
        })
    }

    fn push(&self, [off, side]: [f64; 2], held: impl Fn(usize) -> [bool; 3]) -> Moves {
        let b = &self.body;
        let top = *b.z.last().unwrap();
        let mut force = vec![[0.0; 3]; b.x.len() * b.y.len() * b.z.len()];
        let mut sum = 0.0;
        for (i, f) in force.iter_mut().enumerate() {
            let [x, y, z] = b.place(i);
            if z == top {
                let d = x.hypot(y - off);
                f[2] = (1.0 - (d / 0.6).powi(2)).max(0.0) * if x == 0.0 { 0.5 } else { 1.0 };
                sum += f[2];
            }
        }
        for f in &mut force {
            let share = 0.5 * f[2] / sum;
            *f = [0.0, side * share, -share];
        }
        b.solve(&force, held, 1e-6)
    }

    /// 1 K warmer, free of load. `along`: growth of the board along the glass, 1/K.
    pub fn warm(&self, along: f64) -> Moves {
        let b = &self.body;
        let force = b.warmth(&[[17e-6; 3], [along, along, 50e-6], [22e-6; 3]]);
        let (foot, far) = (b.z[0], b.node(0, b.y.len() - 1, 0));
        b.solve(
            &force,
            |i| {
                let [x, _, z] = b.place(i);
                [x == 0.0, i == far, z == foot]
            },
            1e-6,
        )
    }

    /// How far the plate comes down over the board, seen by a coil: weighted with the square of its field.
    pub fn seen(&self, m: &Moves, coil: &Coil) -> f64 {
        let b = &self.body;
        let weight: Vec<f64> = (0..90).map(|i| coil.along(i as f64 * 0.1e-3, self.floor * 1e-3, 0.035e-3)).collect();
        let (mut sum, mut all) = (0.0, 0.0);
        for i in 0..b.x.len() {
            for j in 0..b.y.len() {
                let q = b.x[i].hypot(b.y[j]);
                if q > 7.8 {
                    continue;
                }
                let at = q / 0.1;
                let k = at as usize;
                let w = (weight[k] * (1.0 - at.fract()) + weight[k + 1] * at.fract()) * if i == 0 { 0.5 } else { 1.0 };
                // the board moves too: its upper side is layer 5
                let gap = m.u[b.node(i, j, 5)][2] - m.u[b.node(i, j, self.under)][2];
                sum += w * gap;
                all += w;
            }
        }
        sum / all
    }

    /// Highest comparison stress in MPa for 1 N: under the button on the lower side of the plate, around the button on its upper side, at the ring, in the solder.
    /// The spot where the load touches is left out: that is a matter of hardness, not of bending.
    pub fn stress(&self, m: &Moves) -> [f64; 4] {
        let b = &self.body;
        let top = self.floor + self.plate;
        let mut out = [0.0f64; 4];
        for i in 0..b.x.len() - 1 {
            for j in 0..b.y.len() - 1 {
                let q = ((b.x[i] + b.x[i + 1]) / 2.0).hypot((b.y[j] + b.y[j + 1]) / 2.0);
                for k in 0..b.z.len() - 1 {
                    let (stuff, share) = b.fill[b.cell(i, j, k)];
                    let (low, high) = (b.z[k], b.z[k + 1]);
                    if share < 0.99 || low < 2.0 - 1e-9 || high > top + 1e-9 {
                        continue;
                    }
                    let at = |h: f64| mises(b.stress(m, (i, j, k), h));
                    let (lower, upper) = (at(-1.0), at(1.0));
                    if stuff == 2 {
                        out[3] = out[3].max(lower).max(upper);
                    } else if stuff == 0 && k >= self.under {
                        if q > 5.5 {
                            out[2] = out[2].max(lower).max(upper);
                        } else {
                            if k == self.under {
                                out[0] = out[0].max(lower);
                            }
                            if (high - top).abs() < 1e-9 && q > self.button + 0.3 {
                                out[1] = out[1].max(upper);
                            }
                        }
                    }
                }
            }
        }
        out
    }

    pub fn middle(&self, m: &Moves) -> f64 {
        -m.u[self.body.node(0, self.y0, self.under)][2]
    }
}

/// Loads and supports of bending.csv. "uneven" is a foot that lies on three or four spots only.
pub const CASES: [&str; 10] = [
    "press",
    "aside",
    "sideways",
    "foot_stuck",
    "solder_soft",
    "uneven_tabs",
    "uneven_between",
    "warm_12",
    "warm_18",
    "warm_15",
];

impl Cup {
    /// Gap that closes in um, seen by the force coil and by the rim coil, and the stress in MPa. For 1 N, or for 1 K with a board that grows by 12 to 18 ppm/K.
    pub fn case(&self, name: &str, force: &Coil, rim: &Coil) -> ([f64; 2], [f64; 4]) {
        let mut stress = [0.0; 4];
        let (mut soft, mut cup) = (None, self);
        if name == "solder_soft" {
            let mut c = Cup { body: self.body.clone(), name: self.name.clone(), ..*self };
            c.body.stuff[2].e /= 10.0;
            cup = soft.insert(c);
        }
        let m = match name {
            "press" | "solder_soft" => cup.press([0.0, 0.0], false),
            "aside" => cup.press([0.3, 0.0], false),
            "sideways" => cup.press([0.0, 0.1], false),
            "foot_stuck" => cup.press([0.0, 0.0], true),
            // degrees around the ring: under the tabs, and between them
            "uneven_tabs" => cup.press_on(&[90.0, -30.0]),
            "uneven_between" => cup.press_on(&[30.0, -65.0]),
            _ => cup.warm(num(name.trim_start_matches("warm_")) * 1e-6),
        };
        if !name.starts_with("warm") {
            stress = cup.stress(&m);
        }
        ([self.seen(&m, force) * 1e3, self.seen(&m, rim) * 1e3], stress)
    }
}

/// Climates: K away from the 25 °C of the calibration, and growth of the board along the glass, 12 to 18 ppm/K for FR4 (IPC-4101).
const CLIMATES: [(f64, &str); 5] =
    [(0.0, "warm_12"), (-10.0, "warm_12"), (10.0, "warm_12"), (-10.0, "warm_18"), (10.0, "warm_18")];
/// Copper alloys lose 0.035 % of their stiffness for 1 K, 0.03 to 0.04 % in the tables of the copper associations. Taken as a round number.
const SOFTER: f64 = 0.00035;
/// The cap can be warmer or colder than the chip by this much, for example when its seat is warm. Assumed.
const APART: f64 = 3.0;
/// Strength of CW111C R650 before it breaks, in MPa.
const BREAKS: f64 = 650.0;
/// Stress of the bricks with 0.33 mm is 4 % above that with 0.4 mm. Allowance for still finer ones.
const FINER: f64 = 1.15;
/// Load of the output: 97 kOhm beside 210 kOhm in C1, and 94 kOhm in the board R1.
const LOADS: [f64; 2] = [66.3e3, 94e3];

/// Everything that the physics give about one variant.
struct Variant {
    name: String,
    range: f64,
    /// one for each climate
    laws: Vec<Arc<Law>>,
    start: f64, // us
    margin: f64,
    amps: f64, // mA
}

/// Row of bending.csv: ways of force coil and rim coil in um, stress in MPa.
fn bent(d: &Design, variant: &str, case: &str) -> ([f64; 2], [f64; 4]) {
    let t = d.rows("../electronics/F1/bending.csv");
    let Some(r) = t.iter().find(|r| &r["variant"] == variant && &r["case"] == case) else {
        return ([f64::NAN; 2], [f64::NAN; 4]);
    };
    let s = |n: &str| if r[n].is_empty() { 0.0 } else { r.f(n) };
    ([r.f("force_um"), r.f("rim_um")], [s("below_MPa"), s("around_MPa"), s("ring_MPa"), s("solder_MPa")])
}

/// Both coils under the plate, for a force and a climate.
struct Eyes {
    force: Coil,
    rim: Coil,
    cap: f64,
    resistor: f64,
    gap: f64,
}

impl Eyes {
    fn new(d: &Design) -> Eyes {
        let mut c = coils(d, "../electronics/F1/coil.csv");
        let t = d.rows("../electronics/F1/metal.csv");
        Eyes {
            force: c.remove("force").unwrap(),
            rim: c.remove("rim").unwrap(),
            cap: value(d, "F1", "C470P"),
            resistor: value(d, "F1", "R100"),
            gap: t[0].f("floor_z_mm") - 2.0,
        }
    }

    fn see(&self, c: &Coil, gap: f64, warmer: f64) -> (f64, f64) {
        let sigma = ALLOY_SEES.sigma / (1.0 + 0.0018 * warmer); // mixed crystals resist less to warmth than copper
        loaded(
            c,
            13e6,
            Some(Plate((2.0 + gap) * 1e-3, Metal { sigma, mu: 1.0 })),
            Some(Plate(0.035e-3, COPPER)),
            warmer,
        )
    }

    /// Transistors are weaker when warm: their steepness goes with the power -1.5 of the temperature.
    fn amplifier(&self, warmer: f64, beta: f64) -> Amplifier {
        Amplifier {
            volts: 3.3,
            beta: beta * ((298.0 + warmer) / 298.0f64).powf(-1.5),
            resistor: self.resistor,
            caps: (self.cap, self.cap),
            mutual: mutual(&self.force, &self.rim),
        }
    }

    /// `press` and `warm` in um for 1 N and for 1 K.
    fn law(&self, range: f64, press: [f64; 2], warm: [f64; 2], warmer: f64) -> Option<Law> {
        let a = self.amplifier(warmer, BETA[1]);
        Law::new(&[0.0, 0.25, 0.5, 0.75, 1.0, 1.25], |x| {
            let gap = |i: usize| self.gap - (press[i] * x * range * (1.0 + SOFTER * warmer) + warm[i] * warmer) * 1e-3;
            a.pair(self.see(&self.force, gap(0), warmer), self.see(&self.rim, gap(1), warmer))
        })
    }
}

/// The variants, worked out once for the same tables.
fn variants(d: &Design) -> Arc<Vec<Variant>> {
    static KNOWN: Mutex<BTreeMap<String, Arc<Vec<Variant>>>> = Mutex::new(BTreeMap::new());
    let eyes = Eyes::new(d);
    let metal = d.rows("../electronics/F1/metal.csv");
    let mut key = format!("{:?} {:?} {} {} {}", eyes.force, eyes.rim, eyes.cap, eyes.resistor, eyes.gap);
    let list: Vec<(String, f64)> = metal.iter().map(|r| (r["variant"].to_string(), r.f("range_N"))).collect();
    for (n, range) in &list {
        key += &format!("{range} {:?}", ["press", "warm_12", "warm_18"].map(|c| bent(d, n, c)));
    }
    if let Some(v) = KNOWN.lock().unwrap().get(&key) {
        return v.clone();
    }
    let out: Vec<Variant> = std::thread::scope(|s| {
        let eyes = &eyes;
        let jobs: Vec<_> = (list.iter())
            .map(|(name, range)| {
                s.spawn(move || {
                    let press = bent(d, name, "press").0;
                    let laws = CLIMATES
                        .iter()
                        .map(|(k, w)| eyes.law(*range, press, bent(d, name, w).0, *k).map(Arc::new))
                        .collect::<Option<Vec<_>>>()
                        .unwrap_or_default();
                    let gap = eyes.gap - press[0] * range * 1.25e-3;
                    let two = (eyes.see(&eyes.force, gap, 10.0), eyes.see(&eyes.rim, eyes.gap, 10.0));
                    let weak = Amplifier { volts: 3.2, ..eyes.amplifier(10.0, BETA[0]) };
                    let strong = Amplifier { volts: 3.4, ..eyes.amplifier(-10.0, BETA[2]) };
                    let margin = weak.circuit(two.0, two.1).margin().min(weak.circuit(two.1, two.0).margin());
                    let slow = weak.swing(two.0, two.1);
                    let amps = strong.swing(two.1, two.0).map_or(f64::NAN, |s| s.amps * 1e3);
                    Variant {
                        name: name.clone(),
                        range: *range,
                        laws,
                        margin,
                        amps,
                        start: slow.map_or(f64::NAN, |s| s.start * 1e6),
                    }
                })
            })
            .collect();
        jobs.into_iter().map(|j| j.join().unwrap()).collect()
    });
    let out = Arc::new(out);
    KNOWN.lock().unwrap().insert(key, out.clone());
    out
}

/// The sensor with its output: pulses, two filters, amplifier, 100 ohm into the load.
pub(crate) struct Whole {
    button: Button<World>,
    range: f64,
    /// Error of the resistors that set 1.51, offset of the amplifier in V.
    gain: f64,
    zero: f64,
    load: f64,
    smooth: [f64; 2],
}

impl Whole {
    pub(crate) fn range(&self) -> f64 {
        self.range
    }

    fn new(v: &Variant, number: usize, gain: f64, zero: f64) -> Whole {
        let mut w = World::new(&v.laws[0], swing::FORCE, 0.0, true);
        w.warm = CALM;
        let button = Button::new(w, VARIANTS[number], None);
        Whole { button, range: v.range, gain, zero, load: LOADS[0], smooth: [0.0; 2] }
    }
}

/// A new button of the range with this name. None: there is no such one, or its coils do not swing.
pub(crate) fn whole(d: &Design, name: &str, gain: f64, zero: f64) -> Option<Whole> {
    let all = variants(d);
    let k = all.iter().position(|v| v.name == name && !v.laws.is_empty())?;
    Some(Whole::new(&all[k], k, gain, zero))
}

impl Sensor for Whole {
    fn who(&self) -> (u8, u8) {
        self.button.who()
    }
    fn version(&self) -> u16 {
        self.button.version()
    }
    fn chip(&self) -> [u8; 12] {
        self.button.chip()
    }
    fn raw(&mut self, power: u8) -> (i32, u16, i16) {
        self.button.raw(power)
    }
    fn store(&mut self, t: &Table) -> bool {
        self.button.store(t)
    }
    fn value(&mut self) -> (Option<i32>, bool) {
        self.button.value()
    }
    fn limit(&mut self, on: i32, off: i32) -> bool {
        self.button.limit(on, off)
    }
    fn hold(&mut self, value: i32) {
        self.button.hold(value);
    }
}

impl Piece for Whole {
    fn ms(&mut self, now: u32, _: f64, force: f64, _: f64) -> f64 {
        self.button.chip.ms = now;
        self.button.chip.x = force / self.range;
        let n = pulse(self.button.step(), 3300, 4096);
        let v = f64::from(n) / 4096.0 * 3.3 * 1.51 * (1.0 + self.gain) + self.zero;
        // twice 10 kOhm and 100 nF, one pole after the other: 2.6 ms and 0.38 ms
        self.smooth[0] += (v - self.smooth[0]) * (1.0 - (-1.0f64 / 2.6).exp());
        self.smooth[1] += (self.smooth[0] - self.smooth[1]) * (1.0 - (-1.0f64 / 0.38).exp());
        self.smooth[1] * self.load / (self.load + 100.0)
    }
}

/// How N22 calibrates a button: who, zero of the reference, points over the range, turn the output right, store. Seconds that C1 needs.
fn calibrate(b: &mut Bench<Whole>, range: f64) -> Result<f64, u16> {
    let start = b.clock();
    let job = |b: &mut Bench<Whole>, n| match b.job(n) {
        0 => Ok(()),
        why => Err(why),
    };
    b.put(0x100, 1);
    b.put(0x102, if range <= RANGE[1] { 2 } else { 1 });
    b.run(200);
    job(b, 1)?;
    b.run(250);
    b.put(0x106, 1);
    b.put(0x208, 2);
    b.put(0x20A, 6);
    for i in 0..9u16 {
        b.force = range / 8.0 * f64::from(i);
        b.run(100);
        b.put(0x203, i);
        job(b, 2)?;
    }
    b.put(0x209, 9);
    job(b, 4)?;
    job(b, 3)?;
    Ok(f64::from(b.clock() - start) * 1e-3)
}

/// What is left of the error, in % of the range.
#[derive(Clone, Debug, Default)]
struct Left {
    /// just calibrated: worst over the range, and with nothing on it
    whole: f64,
    zero: f64,
    /// 10 K warmer or colder, with the cap 3 K away from the chip: the change of both
    warm: f64,
    warm_zero: f64,
    /// 1 sigma of the output
    noise: f64,
    seconds: f64,
    load: f64,
}

fn left(v: &Variant, number: usize) -> Result<Left, u16> {
    let mut out = Left::default();
    for sign in [1.0, -1.0] {
        let i = usize::from(v.range <= RANGE[1]);
        let mut e = NO_ERRORS;
        // the large cell has a certificate, the small one gets its weight
        let gain = if i == 1 { GAIN } else { GAIN + CONVERTER };
        (e.gain[i], e.bow[i]) = (sign * gain, sign * BOW[i]);
        let mut b = Bench::new(Whole::new(v, number, sign * 0.012, sign * 0.004), e);
        out.seconds = out.seconds.max(calibrate(&mut b, v.range)?);
        let mut look = |k: usize, apart: f64| -> Vec<(f64, f64, f64)> {
            b.piece.button.chip.law = v.laws[k].clone();
            b.piece.button.chip.warm = CALM + (CLIMATES[k].0 * 10.0 + apart * 10.0) as i16;
            (0..=10)
                .map(|i| {
                    let x = f64::from(i) / 10.0;
                    b.force = x * v.range;
                    b.run(60);
                    let (mut sum, mut square) = (0.0, 0.0);
                    for _ in 0..200 {
                        b.run(1);
                        let e = ((b.out - 0.5) / 4.0 - x) * 100.0;
                        sum += e;
                        square += e * e;
                    }
                    (x, sum / 200.0, (square / 200.0 - (sum / 200.0).powi(2)).max(0.0).sqrt())
                })
                .collect()
        };
        let first = look(0, 0.0);
        for (x, e, noise) in &first {
            out.whole = out.whole.max(e.abs());
            out.noise = out.noise.max(*noise);
            if *x == 0.0 {
                out.zero = out.zero.max(e.abs());
            }
        }
        for k in 1..CLIMATES.len() {
            for apart in [-APART, APART] {
                for (now, was) in look(k, apart).iter().zip(&first) {
                    let e = (now.1 - was.1).abs();
                    out.warm = out.warm.max(e);
                    if now.0 == 0.0 {
                        out.warm_zero = out.warm_zero.max(e);
                    }
                }
            }
        }
        b.piece.button.chip.law = v.laws[0].clone();
        b.piece.button.chip.warm = CALM;
        let mut one = |load: f64| {
            b.piece.load = load;
            b.run(60);
            (0..200)
                .map(|_| {
                    b.run(1);
                    b.out
                })
                .sum::<f64>()
                / 200.0
        };
        out.load = out.load.max((one(LOADS[1]) - one(LOADS[0])).abs() / 4.0 * 100.0);
    }
    Ok(out)
}

/// ppm of the raw number for ways of force coil and rim coil in um.
fn ppm(slope: [f64; 2], way: [f64; 2]) -> f64 {
    slope[0] * way[0] - slope[1] * way[1]
}

/// The rows "press" and the middle between both boards of bending.csv, worked out again.
fn same_bending(d: &Design) -> (f64, String) {
    type Known = BTreeMap<String, Vec<(String, f64)>>;
    static KNOWN: Mutex<Known> = Mutex::new(BTreeMap::new());
    let c = coils(d, "../electronics/F1/coil.csv");
    let rows = d.rows("../electronics/F1/metal.csv");
    let key = format!("{:?} {:?}", c, rows.iter().map(|r| r.cells().to_vec()).collect::<Vec<_>>());
    let mut known = KNOWN.lock().unwrap();
    let now = known.entry(key).or_insert_with(|| {
        std::thread::scope(|s| {
            let jobs: Vec<_> = (rows.iter())
                .flat_map(|r| ["press", "warm_15"].map(|n| (r, n)))
                .map(|(r, n)| {
                    let c = &c;
                    s.spawn(move || {
                        let (w, s) = Cup::read(r, BRICK).case(n, &c["force"], &c["rim"]);
                        let v = &r["variant"];
                        [(w[0], "force"), (w[1], "rim"), (s[0], "below")]
                            .map(|(x, what)| (format!("{v}/{n}/{what}"), x))
                    })
                })
                .collect();
            jobs.into_iter().flat_map(|j| j.join().unwrap()).collect()
        })
    });
    let mut worst = Worst::most();
    for (name, x) in now.iter() {
        let p: Vec<&str> = name.split('/').collect();
        let (one, two) = if p[1] == "press" { ("press", "press") } else { ("warm_12", "warm_18") };
        let pick = |c: &str| {
            let (w, s) = bent(d, p[0], c);
            match p[2] {
                "force" => w[0],
                "rim" => w[1],
                _ => s[0],
            }
        };
        let (table, whole) = ((pick(one) + pick(two)) / 2.0, if p[1] == "press" { pick(one) } else { 0.02 });
        if p[2] != "below" || p[1] == "press" {
            worst.see(((x - table) / whole).abs() * 100.0, name.clone());
        }
    }
    let v = worst.value().unwrap_or(f64::NAN);
    (v, worst.at)
}

/// Highest current that the button takes in mA: amplifier, processor at 64 MHz (7.5 mA, ST DS12991), 1 mA for the output and the rest.
pub fn need(d: &Design) -> f64 {
    variants(d).iter().map(|v| v.amps).fold(0.0, f64::max) + 7.5 + 1.0
}

/// tests_*.csv against the coils without a force: both frequencies and the raw number.
fn stand(d: &Design, all: &[Variant]) -> Vec<String> {
    let mut bad = vec![];
    for name in ["44", "222", "MIX"] {
        let t = d.rows(&format!("../electronics/F1/tests_{name}.csv"));
        for law in all.iter().flat_map(|v| &v.laws) {
            let (a, b) = law.hz(0.0);
            for r in t.iter().filter(|r| r["what"].contains('@') && !r["low"].is_empty()) {
                let (low, high) = (r.f("low"), r.f("high"));
                let right = |mhz: f64| low < mhz * 0.94 && high > mhz * 1.06 && low > mhz * 0.8 && high < mhz * 1.25;
                let raw = law.raw(0.0) / 10.0;
                let good = match r["what"].split('@').next().unwrap() {
                    "coil_a_MHz" => right(a * 1e-6),
                    "coil_b_MHz" => right(b * 1e-6),
                    // 0.02 mm of gap and 1 % between the coils
                    "raw_ppm" => low < raw - 25_000.0 && high > raw + 25_000.0,
                    _ => true,
                };
                if !good {
                    bad.push(format!("{name} {}: {a:.0} and {b:.0} Hz, {raw:.0} ppm", &r["what"]));
                }
            }
        }
    }
    bad
}

/// What the metal, the coils and the program do.
fn own(d: &Design) -> Vec<Finding> {
    let mut out = vec![];
    let all = variants(d);
    let eyes = Eyes::new(d);
    // what 1 um is worth, in ppm of the inductance
    let slope = [&eyes.force, &eyes.rim].map(|c| {
        let l = |g: f64| eyes.see(c, g, 0.0).0;
        (l(eyes.gap + 0.005) - l(eyes.gap - 0.005)) / l(eyes.gap) / 10.0 * 1e6
    });
    let (mut yields, mut breaks, mut raw) = (Worst::most(), Worst::most(), Worst::least());
    let (mut seat, mut creep, mut aside) = (Worst::most(), Worst::most(), Worst::most());
    let (mut whole, mut warm, mut noise, mut wires) = (Worst::most(), Worst::most(), Worst::most(), Worst::most());
    let (mut margin, mut start, mut place, mut seconds) = (Worst::least(), Worst::most(), Worst::most(), Worst::most());
    let mut refused = vec![];
    let fit = d.rows("../electronics/F1/fit.csv");
    let calibrated: Vec<_> = std::thread::scope(|s| {
        let jobs: Vec<_> = all
            .iter()
            .enumerate()
            .map(|(i, v)| s.spawn(move || if v.laws.is_empty() { Err(0) } else { left(v, i) }))
            .collect();
        jobs.into_iter().map(|j| j.join().unwrap()).collect()
    });
    for (v, got) in all.iter().zip(calibrated) {
        let n = v.name.as_str();
        let base = bent(d, n, "press");
        let own = ppm(slope, base.0);
        let change = |case: &str| (ppm(slope, bent(d, n, case).0) / own - 1.0).abs() * 100.0;
        let top =
            |case: &str, which: std::ops::Range<usize>| bent(d, n, case).1[which].iter().copied().fold(0.0, f64::max);
        for case in ["press", "aside", "sideways", "uneven_tabs", "uneven_between"] {
            let s = top(case, 0..3) * v.range * FINER;
            yields.see(s * 1.5 / YIELD, format!("{n}, {case}: {:.0} MPa at full force", s));
            breaks.see(s * 2.0 / BREAKS, format!("{n}, {case}"));
        }
        seat.see(change("uneven_tabs").max(change("uneven_between")), n);
        aside.see(change("aside").max(change("sideways")).max(change("foot_stuck")), n);
        creep.see(
            change("solder_soft"),
            format!("{n}: {:.0} MPa in the solder at full force", top("press", 3..4) * v.range),
        );
        margin.see(v.margin, n);
        start.see(v.start, n);
        let Some(law) = v.laws.first() else {
            refused.push(format!("{n}: a coil does not swing"));
            continue;
        };
        raw.see((law.raw(1.0) - law.raw(0.0)).abs() / 10.0, n);
        let got = match got {
            Ok(g) => g,
            Err(why) => {
                refused.push(format!("{n}: reason {why}"));
                continue;
            }
        };
        whole.see(got.whole, n);
        warm.see(got.warm, n);
        noise.see(got.noise * 3.0, n);
        wires.see(got.load, n);
        seconds.see(got.seconds, n);
        // zero: what the output shows with nothing on it. Slope: everything that is a share of the force
        let zero = (got.zero + got.warm_zero + got.noise * 3.0) / 100.0 * v.range;
        let share = (change("uneven_tabs").max(change("uneven_between"))
            + change("aside")
            + change("sideways")
            + change("solder_soft")
            + got.load)
            / 100.0;
        for r in fit.iter().filter(|r| &r["variant"] == n) {
            let load = r.f("load_N");
            let at = format!("{} {}", &r["machine"], &r["item"]);
            if r["limit_N"].is_empty() {
                // no accuracy is asked for: only the range counts
                place.see(load * 1.1 / v.range, at);
                continue;
            }
            let limit = r.f("limit_N");
            let least = load * (1.0 - share) - (got.whole + got.warm) / 100.0 * v.range;
            place.see(zero / limit, format!("{at}: {zero:.2} N of {limit} N without a load"));
            place
                .see((load - least) / (load - limit), format!("{at}: shows {least:.2} N of {load} N, limit {limit} N"));
        }
    }
    let (same, at) = same_bending(d);
    // W. C. Young, Roark's Formulas, table 11.2: round plate held at its rim, with a stiff middle that carries the load
    let t = d.rows("../electronics/F1/metal.csv");
    let (a, b, h) = (t[0].f("bore_mm") / 2.0, t[0].f("button_mm") / 2.0, t[0].f("plate_mm"));
    let (q, bend) = (b / a, ALLOY.e * h.powi(3) / 12.0 / (1.0 - ALLOY.nu * ALLOY.nu));
    let formula = a * a / (16.0 * PI * bend) * (1.0 - q * q - 4.0 * q * q * q.ln().powi(2) / (1.0 - q * q)) * 1e3;
    let seen = bent(d, "44 N", "press").0[0];
    let sheet = "TE sheet of the FX29, 2025";
    out.extend([
        most("force_button.yields", "Stress at 1.5 times the range over what the alloy bears without staying bent", yields.value(), "x", 1.0)
            .worst(yields.at)
            .basis("bricks of 0.4 mm, 15 % added for finer ones, comparison stress of von Mises, CW111C R650: 500 MPa at 0.2 %"),
        most("force_button.breaks", "Stress at twice the range over the strength of the alloy", breaks.value(), "x", 1.0).worst(breaks.at).basis("the same, 650 MPa"),
        most("force_button.bending", "Largest difference between bending.csv and the same bending worked out now", same, "%", 3.0).worst(at).basis("bricks with 8 corners and inner modes, verify/src/physics/brick.rs, proved there on textbook cases"),
        most("force_button.formula", "Bending of the 44 N plate against the formula of a round plate with a stiff middle", (seen / formula - 1.0).abs() * 100.0, "%", 30.0)
            .worst(format!("{formula:.3} um for 1 N by the formula, {seen:.3} seen by the coil"))
            .basis("Roark's Formulas for Stress and Strain, table 11.2. The coil sees less than the middle, and three tabs make the rim stiffer"),
        least("force_button.raw", "Change of the raw number over the range", raw.value(), "ppm", 10_000.0)
            .worst(raw.at)
            .basis("rings between two plates by Dodd and Deeds, amplifier in time steps. Limit: one hundred times the 100 ppm of a single unlucky reading"),
        least("force_button.swings", "Gain of the amplifier over what the coil needs, weakest transistors, at 1.25 times the range", margin.value(), "x", 1.5)
            .worst(margin.at)
            .basis("rule of Barkhausen for small signals, SN74LVC1GU04 with the lowest current of its sheet"),
        most("force_button.start", "Time until the swing is steady", start.value(), "us", 4.0 * 53.0 / 13.5).worst(start.at).basis("time steps from rest. The program throws away the first four marks"),
        none("force_button.calibrated", "Variants that C1 refuses to calibrate", "variants", &refused, 3).basis("real programs of C1 and F1 on a simulated bench, reasons in C1/jobs.csv"),
        most("force_button.error", "Error of the output just after the calibration, worst place of the range", whole.value(), "%", 1.0)
            .worst(whole.at.clone())
            .basis(format!("real programs in the loop, reference cells with the errors of their sheets, nine points. Limit: line of the bought cell, {sheet}")),
        most("force_button.warm", "Change of the output between 15 and 35 °C, and with a cap that is 3 K warmer or colder than the chip", warm.value(), "%", 1.0)
            .worst(warm.at)
            .basis(format!("bending by warmth of cap and board (12 and 18 ppm/K), stiffness, resistance, amplifier. Limit: twice 0.05 % for 1 K x 10 K, {sheet}")),
        most("force_button.noise", "Noise of the output, three times its spread", noise.value(), "%", 0.8).worst(noise.at).basis(format!("steps of the timer, 1 ns of noise in each mark assumed, pulses of 12 bits. Limit: repeatability, {sheet}")),
        most("force_button.seat", "Change of the slope when the foot lies on a few spots instead of all around", seat.value(), "%", 2.6)
            .worst(seat.at)
            .basis(format!("bending.csv. Limit: line, hysteresis and repeatability of the bought cell added, {sheet}")),
        most("force_button.aside", "Change of the slope with the force 0.3 mm beside the middle, with 10 % of it sideways, or with a foot that cannot slide", aside.value(), "%", 1.0).worst(aside.at).basis("bending.csv"),
        most("force_button.creep", "Change of the slope if the solder under the tabs creeps until it carries a tenth", creep.value(), "%", 2.6)
            .worst(creep.at)
            .basis("bending.csv with solder of a tenth of its stiffness: an upper bound for years under load. The next calibration takes it away"),
        most("force_button.wires", "Change of the output between the load of C1 and that of the board R1", wires.value(), "%", 0.1).worst(wires.at).basis("100 ohm in front of 66 and of 94 kOhm"),
        most("force_button.place", "Errors over the room that the place has for them", place.value(), "x", 1.0)
            .worst(place.at)
            .basis("fit.csv: watches.csv says from which voltage a load counts. All errors above added, not the reading of the module"),
        none("force_button.tests", "Limits of the test plans that a good board does not pass, or that let a dead coil pass", "limits", &stand(d, &all), 3).basis("coils under the cap without a force, 15 to 35 °C. Capacitors, copper and transistors 6 % off, 0.02 mm of gap"),
        most("force_button.seconds", "Time that C1 needs to calibrate one button, without the moves of the press", seconds.value(), "s", 30.0).worst(seconds.at).basis("real program of C1, nine points of 0.2 s"),
        missing("force_button.jitter", "How much noise does the amplifier really have, and how much comes in over the wires?", "no measurement", "1 ns for each mark is assumed. The test of N21 reads the spread of 64 readings on every piece"),
        missing("force_button.years", "Hysteresis, creep and endurance of the hardened alloy", "no data for CW111C at 0.4 to 1.7 mm", "The bought cell gives 0.8 % hysteresis and a million loads. N22 can load a piece up and down and repeat it"),
        missing("force_button.surge", "Does it pass the tests for touch, burst and radio waves?", "IEC 61000-6-2", "arrester at the supply, 100 ohm in the output, metal over the coils. Nobody has tested it"),
    ]);
    out
}

pub fn run(d: &Design) -> Vec<Finding> {
    let board = Panel {
        name: "F1",
        area: "force_button",
        old: &["FX293X-040B-0010-L", "FX293X-100A-0050-L", "FX293X-100A-0200-L"],
    };
    let tests: &[&str] = &["what", "low", "high"];
    let tables: [(&str, &[&str]); 8] = [
        ("../electronics/F1/coil.csv", &[]),
        ("../electronics/F1/metal.csv", &[]),
        ("../electronics/F1/bending.csv", &[]),
        ("../electronics/F1/tests_44.csv", tests),
        ("../electronics/F1/tests_222.csv", tests),
        ("../electronics/F1/tests_MIX.csv", tests),
        ("../electronics/F1/parts.csv", &["kind", "value"]),
        ("../electronics/F1/fit.csv", &["machine", "item", "variant", "load_N", "limit_N"]),
    ];
    let mut out = remember(d, &tables, "F1", || own(d));
    out.push(places(d, "force_button", "F1", board.old));
    out.push(nest(d, "force_button", "F1"));
    out.push(pads(d, "force_button", "F1"));
    out.extend(board.run(d));
    out
}

pub fn faults() -> Vec<Fault> {
    let mut p = Planter::new("F1", "force_button");
    p.shared(true);
    // the cases whose name begins like this, with these columns k times larger
    let rows = |case: &'static str, columns: &'static [&'static str], k: f64| {
        every(move |r| {
            if r["case"].starts_with(case) {
                for c in columns {
                    if !r[*c].is_empty() {
                        r.set(c, r.f(c) * k);
                    }
                }
            }
        })
    };
    const WAY: &[&str] = &["force_um", "rim_um"];
    const STRESS: &[&str] = &["below_MPa", "around_MPa", "ring_MPa"];
    let part = |kind: &'static str, value: &'static str| first(is("kind", kind), set("value", value));
    p.plant("stress 20 % higher", "bending.csv", rows("", STRESS, 1.2), "yields");
    p.plant("stress a quarter higher", "bending.csv", rows("", STRESS, 1.25), "breaks");
    p.plant("old ways after a change of the metal", "bending.csv", rows("press", WAY, 1.1), "bending");
    p.plant("ways twice as large", "bending.csv", rows("press", WAY, 2.0), "formula");
    p.plant("metal twice as stiff", "bending.csv", rows("", WAY, 0.5), "raw");
    p.plant("metal four times as stiff", "bending.csv", rows("", WAY, 0.25), "noise");
    p.plant("a cap that bends when it gets warm", "bending.csv", rows("warm", WAY, 6.0), "warm");
    p.plant("a foot that feels an uneven seat", "bending.csv", rows("uneven", WAY, 1.1), "seat");
    p.plant("a cap that feels where the force stands", "bending.csv", rows("aside", WAY, 1.1), "aside");
    p.plant("solder that carries a tenth of the force", "bending.csv", rows("solder_soft", WAY, 1.1), "creep");
    p.plant("1 kohm where 100 ohm belong", "parts.csv", part("R100", "1 kohm"), "swings");
    p.plant("100 kohm where 100 ohm belong", "parts.csv", part("R100", "100 kohm"), "calibrated");
    p.plant("2.2 nF where 470 pF belong", "parts.csv", part("C470P", "2.2 nF"), "start");
    p.plant("loads a third higher than the design knew", "fit.csv", every(times("load_N", 1.35)), "place");
    p.plant(
        "a test that a good coil cannot pass",
        "tests_44.csv",
        every(|r| {
            if r["what"].starts_with("coil_a") {
                r.set("high", 12.5)
            }
        }),
        "tests",
    );
    p.all
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::judge::Status;

    #[test]
    fn what_fails_and_what_nobody_knows() {
        let found = run(&Design::here());
        found.iter().for_each(|f| println!("{}  {} | {}", f.line(), f.worst, f.note));
        let not = |s: Status| found.iter().filter(|f| f.status == s).map(|f| f.id.as_str()).collect::<Vec<_>>();
        assert_eq!(not(Status::Fail), ["force_button.price_guess"]);
        assert_eq!(
            not(Status::NoData),
            ["force_button.jitter", "force_button.years", "force_button.surge", "force_button.oven_unknown"]
        );
    }

    /// Prints what the raw number does with warmth: it belongs into VARIANTS of electronics/coil/core/src/button.rs.
    #[test]
    #[ignore = "a look at the numbers, not a check"]
    fn warmth() {
        for v in variants(&Design::here()).iter() {
            let r: Vec<_> = v.laws.iter().map(|l| (-l.raw(0.0), l.raw(0.0) - l.raw(1.0))).collect();
            println!("{} {:.0?}, margin {:.2}, start {:.1} us, {:.1} mA", v.name, r, v.margin, v.start, v.amps);
            for k in 1..5 {
                let t = CLIMATES[k].0;
                println!(
                    "  {:?}: zero {:.0} for 1 K, slope {:.0} ppm for 1 K",
                    CLIMATES[k],
                    (r[k].0 - r[0].0) / t,
                    (r[k].1 / r[0].1 - 1.0) * 1e6 / t
                );
            }
        }
    }

    /// Works out electronics/F1/bending.csv again: cargo test --release bending_table -- --ignored --nocapture, and copy the lines. It takes 2 minutes.
    #[test]
    #[ignore = "makes a table"]
    fn bending_table() {
        let d = Design::here();
        let c = coils(&d, "../electronics/F1/coil.csv");
        let cups: Vec<Cup> = d.rows("../electronics/F1/metal.csv").iter().map(|r| Cup::read(r, BRICK)).collect();
        let jobs: Vec<(usize, &str)> = (0..3).flat_map(|i| CASES[..9].iter().map(move |n| (i, *n))).collect();
        let next = std::sync::atomic::AtomicUsize::new(0);
        std::thread::scope(|s| {
            for _ in 0..6 {
                s.spawn(|| {
                    while let Some((i, n)) = jobs.get(next.fetch_add(1, std::sync::atomic::Ordering::Relaxed)) {
                        let ([f, r], s) = cups[*i].case(n, &c["force"], &c["rim"]);
                        println!(
                            "ROW {i}{:02},{},{n},{f:.6},{r:.6},{:.4},{:.4},{:.4},{:.4}",
                            CASES.iter().position(|x| x == n).unwrap(),
                            cups[*i].name,
                            s[0],
                            s[1],
                            s[2],
                            s[3]
                        );
                    }
                });
            }
        });
    }
}
