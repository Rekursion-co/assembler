//! I1, the metal switch of our own: from which distance it sees which metal, over warmth, supply, tolerances, neighbours, and at the flag of a fast motor.

use std::collections::BTreeMap;
use std::f64::consts::PI;
use std::sync::{Arc, Mutex};

use coil_core::metal::{MEAN, PERIOD, Switch};
use coil_core::swing;
use sense::{Sensor, Table};

use super::nest_bench::{Bench, NO_ERRORS, Piece};
use super::panel::{Panel, Planter, nest, pads, places, remember};
use super::two_coils::{Amplifier, BETA, CLOSED, COPPER_WARM, CROWDED, Law, OPEN, World, coils, mutual, value};
use crate::faults::{Fault, every, first, is, set, times};
use crate::judge::{Finding, Worst, least, missing, most, none};
use crate::physics::coil::{Coil, MU0, Metal, Plate};
use crate::table::{Design, numbers};

/// S235: 6 MS/m. Its permeability at 12 MHz is not in tables, 50 to 150 are used for the skin of rolled steel. The switch hardly sees the difference.
const STEEL: Metal = Metal { sigma: 6e6, mu: 150.0 };
const HARD: Metal = Metal { sigma: 4e6, mu: 50.0 };
/// 1.4301: 1.37 MS/m
const STAINLESS: Metal = Metal { sigma: 1.37e6, mu: 1.02 };
/// 6082: 26 MS/m
const ALUMINIUM: Metal = Metal { sigma: 26e6, mu: 1.0 };
/// Round discs with the area of a square of 8 and of 12 mm.
const EIGHT: f64 = 4.51e-3;
const TWELVE: f64 = 6.77e-3;

/// What setting.csv says, in mm: plastic in front of the coil, distances of the two limits and of the table from the bare board.
struct Setting {
    cover: f64,
    on: f64,
    off: f64,
    points: Vec<f64>,
}

impl Setting {
    fn new(d: &Design) -> Setting {
        let t = d.rows("../electronics/I1/setting.csv");
        let get = |n: &str| numbers(t.iter().find(|r| &r["name"] == n).map_or("", |r| &r["value"]), &[' ']);
        let one = |n: &str| get(n).first().copied().unwrap_or(f64::NAN);
        Setting { cover: one("cover"), on: one("on"), off: one("off"), points: get("points") }
    }
}

/// So far away the coil sees nothing.
const AWAY: f64 = 20.0;
/// Error of the distance in N22 in mm: spindle, and where the target touches. Assumed, its designer has not given a figure.
const NEST: f64 = 0.03;
/// What the sheets of the bought switches promise. Omron CSM_E2S_DS_E_3_1: 1.6 mm ± 15 % on iron of 12 x 12 mm, 10 % between on and off, to be set to 0 to 1.2 mm.
/// Autonics PR08-2DP, sheet DRW171499AA: 2 mm ± 10 % on iron of 8 x 8 mm, to be set to 0 to 1.4 mm.
const E2S: (f64, f64, f64) = (1.6, 0.15, 1.2);
const PR08_SET: f64 = 1.4;
/// Metal behind the coil at the bracket of the bought M8 sensor: the plate and the nut, from the lower side of the board.
const BEHIND: f64 = 8.0;

/// One world for the switch: target, warmth, supply, open contact, metal behind.
#[derive(Clone, Copy)]
struct Case {
    metal: Metal,
    edge: f64,
    warmer: f64,
    volts: f64,
    beta: f64,
    open: f64,
    behind: bool,
}

const BASE: Case =
    Case { metal: STEEL, edge: EIGHT, warmer: 0.0, volts: 3.3, beta: BETA[1], open: OPEN, behind: false };

/// A target of 8 x 8 mm out of the metal of the half discs, home_flag in Units/units.csv.
const HALF_DISC: Case = Case { metal: ALUMINIUM, ..BASE };
const DISC: usize = 12;

fn cases() -> Vec<(&'static str, Case)> {
    vec![
        ("steel 8 mm", BASE),
        ("15 °C", Case { warmer: -10.0, ..BASE }),
        ("35 °C", Case { warmer: 10.0, ..BASE }),
        ("supply 1 % low", Case { volts: 3.267, ..BASE }),
        ("supply 1 % high", Case { volts: 3.333, ..BASE }),
        ("hard steel 8 mm", Case { metal: HARD, ..BASE }),
        ("steel 12 mm", Case { edge: TWELVE, ..BASE }),
        ("stainless 12 mm", Case { metal: STAINLESS, edge: TWELVE, ..BASE }),
        ("aluminium 12 mm", Case { metal: ALUMINIUM, edge: TWELVE, ..BASE }),
        ("steel 8 mm, bracket behind", Case { behind: true, ..BASE }),
        ("open contact 10 pF", Case { open: 10e-12, metal: ALUMINIUM, ..BASE }),
        ("open contact 30 pF", Case { open: 30e-12, metal: ALUMINIUM, ..BASE }),
        // the half discs of the turning axes, from DISC on
        ("disc", HALF_DISC),
        ("disc, 15 °C", Case { warmer: -10.0, ..HALF_DISC }),
        ("disc, 35 °C", Case { warmer: 10.0, ..HALF_DISC }),
        ("disc, supply 1 % low", Case { volts: 3.267, ..HALF_DISC }),
        ("disc, supply 1 % high", Case { volts: 3.333, ..HALF_DISC }),
    ]
}

struct Eyes {
    upper: Coil,
    lower: Coil,
    cap: f64,
    resistor: f64,
}

impl Eyes {
    fn new(d: &Design) -> Eyes {
        let mut c = coils(d, "../electronics/I1/coil.csv");
        let (upper, lower) = (c.remove("upper").unwrap(), c.remove("lower").unwrap());
        Eyes { upper, lower, cap: value(d, "I1", "C180P"), resistor: value(d, "I1", "R100") }
    }

    /// Inductance and resistance of a coil with the target `gap` mm above the board.
    fn see(&self, c: &Coil, gap: f64, k: &Case) -> (f64, f64) {
        let metal = Metal { sigma: k.metal.sigma / (1.0 + 0.004 * k.warmer), ..k.metal };
        let (mut l, mut r) = (c.air(), c.steady() * CROWDED * (1.0 + COPPER_WARM * k.warmer) + CLOSED);
        if gap < 15.0 {
            let (dl, dr) = c.disc(12e6, (2.0 + gap) * 1e-3, k.edge, metal);
            (l, r) = (l + dl, r + dr);
        }
        if k.behind {
            let (dl, dr) = c.plates(12e6, None, Some(Plate(-BEHIND * 1e-3, STEEL)));
            (l, r) = (l + dl, r + dr);
        }
        (l, r)
    }

    fn amplifier(&self, k: &Case) -> Amplifier {
        Amplifier {
            volts: k.volts,
            beta: k.beta * ((298.0 + k.warmer) / 298.0f64).powf(-1.5),
            resistor: self.resistor,
            caps: (self.cap, self.cap),
            mutual: mutual(&self.upper, &self.lower),
        }
    }

    fn hz(&self, gap: f64, k: &Case) -> Option<(f64, f64)> {
        let (a, b) = (self.see(&self.upper, gap, k), self.see(&self.lower, gap, k));
        let one = |x, y| {
            let mut c = self.amplifier(k).circuit(x, y);
            c.other.3 = k.open;
            c.run(45e-6).map(|s| s.hz)
        };
        Some((one(a, b)?, one(b, a)?))
    }

    /// From the metal that lies on the cover, `from` mm above the board, to nothing at all.
    fn law(&self, from: f64, k: &Case) -> Option<Law> {
        let gaps = [
            0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.4, 1.6, 1.8, 2.0, 2.3, 2.6, 3.0, 3.6, 4.5, 6.0, 8.0, 11.0, 14.0,
            AWAY,
        ];
        let from = from.max(0.02);
        let all: Vec<f64> =
            std::iter::once(from).chain(gaps.into_iter().filter(|g| *g > 1.15 * from)).map(f64::ln).collect();
        Law::new(&all, |x| self.hz(x.exp(), k))
    }
}

/// All laws in the order of [`cases`], the gain at contact over what is needed, and the highest current in mA. Worked out once for the same tables.
type Laws = (Vec<Option<Arc<Law>>>, f64, f64);

fn laws(d: &Design) -> Arc<Laws> {
    static KNOWN: Mutex<BTreeMap<String, Arc<Laws>>> = Mutex::new(BTreeMap::new());
    let e = Eyes::new(d);
    let near = Setting::new(d).cover.max(0.02);
    let key = format!("{:?} {:?} {} {} {near}", e.upper, e.lower, e.cap, e.resistor);
    if let Some(l) = KNOWN.lock().unwrap().get(&key) {
        return l.clone();
    }
    let list = cases();
    let laws = std::thread::scope(|s| {
        let e = &e;
        let jobs: Vec<_> = list
            .chunks(2)
            .map(|two| s.spawn(move || two.iter().map(|c| e.law(near, &c.1).map(Arc::new)).collect::<Vec<_>>()))
            .collect();
        jobs.into_iter().flat_map(|j| j.join().unwrap()).collect()
    });
    // the weakest amplifier with steel that lies on the cover
    let weak = Case { volts: 3.2, beta: BETA[0], warmer: 10.0, ..BASE };
    let (a, b) = (e.see(&e.upper, near, &weak), e.see(&e.lower, near, &weak));
    let m = e.amplifier(&weak);
    let margin = m.circuit(a, b).margin().min(m.circuit(b, a).margin());
    let strong = Case { volts: 3.4, beta: BETA[2], warmer: -10.0, ..BASE };
    let m = e.amplifier(&strong);
    let most = [near, AWAY].map(|g| (e.see(&e.upper, g, &strong), e.see(&e.lower, g, &strong)));
    let amps = most
        .into_iter()
        .flat_map(|(a, b)| [m.swing(a, b), m.swing(b, a)])
        .flatten()
        .map(|s| s.amps * 1e3)
        .fold(0.0, f64::max);
    let out = Arc::new((laws, margin, amps));
    KNOWN.lock().unwrap().insert(key, out.clone());
    out
}

/// The sensor with its output.
pub(crate) struct Whole {
    switch: Switch<World>,
    /// Error of the distance in mm.
    late: f64,
    out: bool,
}

/// A new switch in front of steel of 8 x 8 mm. `late`: error of the distance in mm. None: its coils do not swing.
pub(crate) fn whole(d: &Design, late: f64) -> Option<Whole> {
    let known = laws(d);
    let w = World::new(known.0[0].as_ref()?, swing::METAL, AWAY.ln(), false);
    Some(Whole { switch: Switch::new(w, None), late, out: false })
}

impl Sensor for Whole {
    fn who(&self) -> (u8, u8) {
        self.switch.who()
    }
    fn version(&self) -> u16 {
        self.switch.version()
    }
    fn chip(&self) -> [u8; 12] {
        self.switch.chip()
    }
    fn raw(&mut self, power: u8) -> (i32, u16, i16) {
        self.switch.raw(power)
    }
    fn store(&mut self, t: &Table) -> bool {
        self.switch.store(t)
    }
    fn value(&mut self) -> (Option<i32>, bool) {
        self.switch.value()
    }
    fn limit(&mut self, on: i32, off: i32) -> bool {
        self.switch.limit(on, off)
    }
    fn hold(&mut self, value: i32) {
        self.switch.hold(value);
    }
}

impl Piece for Whole {
    fn ms(&mut self, now: u32, nest: f64, _: f64, place: f64) -> f64 {
        self.switch.chip.ms = now;
        self.switch.chip.x = (place + self.late).max(0.02).ln();
        for _ in 0..1000 / PERIOD {
            self.out = self.switch.step(self.out);
        }
        if self.out { nest - 1.0 } else { 0.0 }
    }
}

/// How N22 calibrates a switch. Every distance is given by the control program, which knows where the press stands.
fn calibrate(b: &mut Bench<Whole>, set: &Setting) -> Result<f64, u16> {
    let start = b.clock();
    let job = |b: &mut Bench<Whole>, n| match b.job(n) {
        0 => Ok(()),
        why => Err(why),
    };
    b.put(0x100, 2);
    b.run(200);
    job(b, 1)?;
    b.put(0x208, 0);
    b.put(0x20A, 7);
    for (i, mm) in set.points.iter().enumerate() {
        b.place = *mm;
        b.run(50);
        b.put_long(0x204, (mm * 1e6) as i32);
        b.put(0x203, i as u16);
        job(b, 2)?;
    }
    let raw = |b: &mut Bench<Whole>, mm: f64| {
        let i = set.points.iter().position(|p| *p == mm).unwrap_or(0);
        b.long(0x300 + 8 * i as u16)
    };
    let (on, off) = (raw(b, set.on), raw(b, set.off));
    b.put(0x209, set.points.len() as u16);
    job(b, 3)?;
    b.put_long(0x204, on);
    b.put_long(0x206, off);
    job(b, 6)?;
    Ok(f64::from(b.clock() - start) * 1e-3)
}

/// Lets the target come nearer and go away again by 0.8 mm in a second. Gives the distances at which the output changes, in mm.
fn sweep(b: &mut Bench<Whole>, from: f64, to: f64) -> (f64, f64) {
    b.place = from;
    b.run(20);
    let (mut on, mut off) = (f64::NAN, f64::NAN);
    while b.place > to {
        b.place -= 0.0008;
        b.run(1);
        if b.out > 10.0 && on.is_nan() {
            on = b.place;
        }
    }
    while b.place < from {
        b.place += 0.0008;
        b.run(1);
        if b.out < 10.0 && off.is_nan() && !on.is_nan() {
            off = b.place;
        }
    }
    (on, off)
}

/// Mutual inductance of two equal coils side by side in one plane, by the formula of Neumann. Every turn in 40 pieces.
fn beside(c: &Coil, apart: f64) -> f64 {
    const N: usize = 40;
    let cut = |i: usize| (2.0 * PI * (i as f64 + 0.5) / N as f64).sin_cos();
    let mut sum = 0.0;
    for a in &c.turns {
        for b in &c.turns {
            for i in 0..N {
                let (s, k) = cut(i);
                for j in 0..N {
                    let (u, v) = cut(j);
                    let r = ((apart + b.r * v - a.r * k).powi(2) + (b.r * u - a.r * s).powi(2) + (a.z - b.z).powi(2))
                        .sqrt();
                    sum += (s * u + k * v) * a.r * b.r / r;
                }
            }
        }
    }
    MU0 / (4.0 * PI) * sum * (2.0 * PI / N as f64).powi(2)
}

/// Share of the field that a strip of the width `wide` covers when its middle stands `x` mm beside the coil.
fn covered(field: &[f64], x: f64, wide: f64) -> f64 {
    let (mut on, mut all) = (0.0, 0.0);
    for (i, w) in field.iter().enumerate() {
        let r = i as f64 * 0.2;
        // the part of the ring with the radius r that lies under the strip
        let part = |edge: f64| {
            let q = (edge - x) / r.max(1e-6);
            if q >= 1.0 {
                1.0
            } else if q <= -1.0 {
                0.0
            } else {
                1.0 - q.acos() / PI
            }
        };
        on += w * r * (part(wide / 2.0) - part(-wide / 2.0));
        all += w * r;
    }
    on / all
}

/// A flag of 30 degrees on a rim of 22 mm radius, design/src/homeswitch.py. It passes the coil 1 mm in front of the cover.
const RIM: f64 = 22.0;
const FLAG: f64 = 30.0;
const AIR: f64 = 1.0;

/// What a switch does while the flag comes by.
struct Passing {
    /// shortest time in ms
    on: f64,
    off: f64,
    /// where the middle of the flag stands beside the coil when the output goes on, in mm: mean and latest
    at: (f64, f64),
    /// mm in 1 ms
    speed: f64,
}

fn flag(b: &mut Bench<Whole>, law: &Law, field: &[f64], gap: f64, rpm: f64, rounds: f64) -> Passing {
    let speed = 2.0 * PI * RIM * rpm / 60.0 / 1000.0;
    let round = 60_000.0 / rpm;
    let wide = FLAG.to_radians() * RIM;
    let (far, near) = (law.raw(AWAY.ln()), law.raw(gap.ln()));
    let s = &mut b.piece.switch;
    s.chip.x = AWAY.ln();
    let (mut was, mut up, mut down, mut on, mut off) = (false, 0.0, None, f64::MAX, f64::MAX);
    let (mut sum, mut last, mut n) = (0.0, f64::MIN, 0.0);
    let mut t = 0.0;
    let begin = f64::from(s.chip.ms) + 1.0;
    while t < rounds * round {
        t += f64::from(PERIOD) * 1e-3;
        s.chip.ms = (begin + t) as u32;
        // starts with the flag on the far side of the shaft
        let x = (t.rem_euclid(round) - round / 2.0) * speed;
        if x.abs() > 16.0 {
            continue; // nothing to see. Saves time at a flag turned by hand
        }
        s.chip.add = (near - far) * covered(field, x, wide);
        let now = s.step(was);
        if now && !was {
            off = down.map_or(off, |d: f64| off.min(t - d));
            (up, sum, last, n) = (t, sum + x, last.max(x), n + 1.0);
        }
        if was && !now {
            down = Some(t);
            on = on.min(t - up);
        }
        was = now;
    }
    s.chip.add = 0.0;
    Passing { on, off, at: (sum / n, last), speed }
}

/// The flag of a turning axis of the first line, electronics/I1/holders/flags.csv: half a disc, in mm.
#[derive(Clone, Copy)]
struct Half {
    /// from the shaft to the middle of the coil
    at: f64,
    /// the disc is whole between these radii
    from: f64,
    to: f64,
    /// hub or pulley behind the missing half: how far behind the face, and its radius
    step: f64,
    hub: f64,
    /// from the board to the face
    gap: f64,
    /// how much wider the gap gets by 10 degrees: bracket and shaft grow
    grows: f64,
}

impl Half {
    fn new(r: &crate::table::Row) -> Half {
        Half {
            at: r.f("coil_at_mm"),
            from: r.f("flag_from_mm"),
            to: r.f("flag_to_mm"),
            step: r.f("step_mm"),
            hub: r.f("metal_behind_to_mm"),
            gap: r.f("gap_mm"),
            grows: r.f("grows_mm"),
        }
    }

    /// What the coil sees at each degree, as a share of the target of 8 x 8 mm with which it was calibrated: (disc, metal behind the missing half).
    /// At 0 degrees the straight edge of the disc goes through the middle of the coil, up to 180 the coil stands in front of the disc.
    fn views(&self, field: &[f64]) -> Vec<(f64, f64)> {
        const STEP: f64 = 0.4;
        let spots: Vec<(f64, f64, f64)> = (-29..=29)
            .flat_map(|i| (-29..=29).map(move |j| (f64::from(i) * STEP, f64::from(j) * STEP)))
            .filter_map(|(x, y)| field.get((x.hypot(y) / 0.2).round() as usize).map(|w| (x, y, *w)))
            .collect();
        let whole: f64 = spots.iter().filter(|s| s.0.abs() <= 4.0 && s.1.abs() <= 4.0).map(|s| s.2).sum();
        (0..=360)
            .map(|a| {
                let (s, c) = f64::from(a).to_radians().sin_cos();
                let (mut disc, mut behind) = (0.0, 0.0);
                for (x, y, w) in &spots {
                    // turned back by a: the edge of the disc lies on the line v = 0
                    let (u, v) = ((self.at + x) * c - y * s, (self.at + x) * s + y * c);
                    let r = u.hypot(v);
                    // a spot on an edge counts with the part of it that lies inside, else a whole row of them would jump over the edge at once
                    let soft = |far: f64| (far / STEP + 0.5).clamp(0.0, 1.0);
                    let on = soft(v) * soft(r - self.from) * soft(self.to - r);
                    disc += w * on;
                    behind += w * (1.0 - on) * soft(self.hub - r);
                }
                (disc / whole, behind / whole)
            })
            .collect()
    }
}

/// What a switch does in front of half a disc.
struct Turning {
    /// shortest time in ms
    on: f64,
    off: f64,
    /// angles at which the output goes on and off, in degrees: mean, and farthest from the edge
    goes: [(f64, f64); 2],
    /// change of the raw number with the angle where it goes on
    slope: f64,
}

fn turning(b: &mut Bench<Whole>, law: &Law, h: &Half, views: &[(f64, f64)], rpm: f64, rounds: f64) -> Turning {
    let (far, near, deep) = (law.raw(AWAY.ln()), law.raw(h.gap.ln()), law.raw((h.gap + h.step).ln()));
    let raw = |a: f64| {
        let i = (a.floor() as usize).min(359);
        let (p, q, k) = (views[i], views[i + 1], a - i as f64);
        (near - far) * (p.0 + (q.0 - p.0) * k) + (deep - far) * (p.1 + (q.1 - p.1) * k)
    };
    let s = &mut b.piece.switch;
    s.chip.x = AWAY.ln();
    let (mut was, mut up, mut down, mut on, mut off) = (false, None, None, f64::MAX, f64::MAX);
    let mut seen: [Vec<f64>; 2] = [vec![], vec![]];
    let begin = f64::from(s.chip.ms) + 1.0;
    let speed = 0.006 * rpm; // degrees in 1 ms
    let mut t = 0.0;
    while t < rounds * 360.0 / speed {
        t += f64::from(PERIOD) * 1e-3;
        s.chip.ms = (begin + t) as u32;
        let a = (t * speed + 270.0).rem_euclid(360.0); // starts with the coil in front of the missing half
        let edge = (a + 90.0).rem_euclid(180.0) - 90.0;
        if rpm < 10.0 && edge.abs() > 60.0 {
            continue; // nothing changes there. Saves time at a flag turned by hand
        }
        s.chip.add = raw(a);
        let now = s.step(was);
        if now && !was {
            off = down.map_or(off, |d: f64| off.min(t - d));
            up = Some(t);
            seen[0].push((a + 180.0).rem_euclid(360.0) - 180.0);
        }
        if was && !now {
            on = up.map_or(on, |u: f64| on.min(t - u));
            down = Some(t);
            seen[1].push(a - 180.0);
        }
        was = now;
    }
    s.chip.add = 0.0;
    let goes = seen.map(|v| {
        let mean = v.iter().sum::<f64>() / v.len() as f64;
        (mean, v.iter().fold(mean, |m, a| m.max(*a)))
    });
    let at = goes[0].0.rem_euclid(360.0).clamp(0.5, 359.0);
    Turning { on, off, goes, slope: (raw(at + 0.5) - raw(at - 0.5)).abs() }
}

/// Highest current that the switch takes for itself in mA: amplifier, processor at 64 MHz (7.5 mA, ST DS12991), lamp, and 1 mA for the rest.
pub fn need(d: &Design) -> f64 {
    laws(d).2 + 7.5 + (3.3 - 1.9) / value(d, "I1", "R1K") * 1e3 + 1.0
}

/// tests.csv against the coils: the stand reads both frequencies, the raw number and its spread with nothing near the board.
fn stand(d: &Design, laws: &[Option<Arc<Law>>]) -> Vec<String> {
    let mut bad = vec![];
    let t = d.rows("../electronics/I1/tests.csv");
    for law in laws.iter().take(3).flatten() {
        let (a, b) = law.hz(AWAY.ln());
        for r in t.iter().filter(|r| r["what"].contains('@') && !r["low"].is_empty()) {
            let (low, high) = (r.f("low"), r.f("high"));
            let what = r["what"].split('@').next().unwrap();
            // a shorted turn or a missing capacitor changes the frequency by more than 20 %
            let right = |mhz: f64| low < mhz * 0.94 && high > mhz * 1.06 && low > mhz * 0.8 && high < mhz * 1.25;
            let good = match what {
                "coil_a_MHz" => right(a * 1e-6),
                "coil_b_MHz" => right(b * 1e-6),
                // 1 % between both coils, by the copper and the open contact
                "raw_ppm" => low <= -20_000.0 && high >= 20_000.0 && low > -110_000.0,
                _ => true,
            };
            if !good {
                bad.push(format!("{}: {a:.0} and {b:.0} Hz", &r["what"]));
            }
        }
    }
    bad
}

/// What the coils, the program and the output do.
fn own(d: &Design) -> Vec<Finding> {
    let mut out = vec![];
    let set_to = Setting::new(d);
    let cover = set_to.cover;
    let known = laws(d);
    let (list, margin, _) = &*known;
    let names = cases();
    let dead: Vec<String> =
        list.iter().zip(&names).filter(|(l, _)| l.is_none()).map(|(_, n)| n.0.to_string()).collect();
    let mut rises = vec![];
    for (l, n) in list.iter().zip(&names) {
        let Some(l) = l else { continue };
        let raws: Vec<f64> = (0..400).map(|i| l.raw(cover.ln() + i as f64 / 399.0 * (8.0 / cover).ln())).collect();
        if raws.windows(2).any(|w| w[1] < w[0] - 20.0) {
            rises.push(n.0.to_string());
        }
    }
    let (mut other, mut set, mut far, mut near, mut gap, mut widest) =
        (Worst::most(), Worst::most(), Worst::most(), Worst::least(), Worst::least(), Worst::most());
    let (mut edge, mut side, mut on, mut off, mut wait, mut seconds) =
        (Worst::most(), Worst::most(), Worst::least(), Worst::least(), Worst::most(), Worst::most());
    let mut refused = vec![];
    let mut noise = f64::NAN;
    let (mut turn, mut middle) = (Worst::most(), Worst::most());
    let e = Eyes::new(d);
    let coupled = beside(&e.upper, 20e-3) / e.upper.air();
    if let (Some(base), true) = (&list[0], dead.is_empty()) {
        let field: Vec<f64> = (0..60).map(|i| e.upper.along(i as f64 * 0.2e-3, 3.0e-3, -5e-3)).collect();
        for sign in [-1.0, 1.0] {
            let w = World::new(base, swing::METAL, AWAY.ln(), false);
            let whole = Whole { switch: Switch::new(w, None), late: sign * NEST, out: false };
            let mut b = Bench::new(whole, NO_ERRORS);
            match calibrate(&mut b, &set_to) {
                Ok(s) => seconds.see(s, ""),
                Err(why) => {
                    refused.push(format!("reason {why}"));
                    continue;
                }
            }
            b.piece.late = 0.0;
            // noise of the running mean, as a distance
            b.piece.switch.chip.x = set_to.on.ln();
            let raws: Vec<f64> = (0..400).map(|_| f64::from(b.piece.raw(MEAN.ilog2() as u8).0)).collect();
            let mean = raws.iter().sum::<f64>() / 400.0;
            let spread = (raws.iter().map(|r| (r - mean).powi(2)).sum::<f64>() / 400.0).sqrt();
            let slope = (base.raw((set_to.on + 0.05).ln()) - base.raw((set_to.on - 0.05).ln())) / 0.1;
            noise = spread / slope;
            for ((name, _), law) in names.iter().zip(list).take(10) {
                b.piece.switch.chip.law = law.clone().unwrap();
                let (i, o) = sweep(&mut b, 3.2, 1.3);
                // seen from the outer side of the cover
                let (i, o) = (i - cover, o - cover);
                if name.contains("alu") || name.contains("stainless") {
                    other.see(o, *name);
                } else {
                    far.see(o, *name);
                }
                near.see(i, *name);
                gap.see((o - i) / i * 100.0, *name);
                widest.see((o - i) / i * 100.0, *name);
                if !name.contains("mm") {
                    set.see((i / E2S.0 - 1.0).abs() * 100.0, *name);
                }
            }
            b.piece.switch.chip.law = base.clone();
            let (i, o) = sweep(&mut b, 3.2, 1.3);
            set.see(((i - cover) / E2S.0 - 1.0).abs() * 100.0, "calibration alone");
            for s in [-1.0, 1.0] {
                b.piece.switch.chip.add = s * coupled.abs() * 1e7;
                let (j, p) = sweep(&mut b, 3.2, 1.3);
                side.see(((j - i).abs()).max((p - o).abs()) / E2S.0 * 100.0, "");
            }
            b.piece.switch.chip.add = 0.0;
            // the flag is 8 mm thick: law of the target of 8 mm. Turned by hand it shows where the edge is seen
            let slow = flag(&mut b, base, &field, AIR + cover, 5.0, 2.0);
            let halves = d.rows("../electronics/I1/holders/flags.csv");
            for r in halves.iter() {
                let h = Half::new(r);
                let views = h.views(&field);
                let rows = d.rows("Electrical/home_sensors.csv");
                let Some(axis) = rows.iter().find(|x| x["axis"] == r["axis"]) else {
                    turn.see(f64::INFINITY, format!("{} has no home sensor", &r["axis"]));
                    continue;
                };
                let disc = list[DISC].as_ref().unwrap();
                b.piece.switch.chip.law = disc.clone();
                let slow = turning(&mut b, disc, &h, &views, 5.0, 3.0);
                let rpm = axis.f("turns_per_min");
                let p = turning(&mut b, disc, &h, &views, rpm, 6.0);
                on.see(p.on / axis.f("drive_needs_ms"), format!("{}: on for {:.1} ms", &r["axis"], p.on));
                off.see(p.off / axis.f("drive_needs_ms"), format!("{}: off for {:.1} ms", &r["axis"], p.off));
                for i in 0..2 {
                    wait.see((p.goes[i].1 - slow.goes[i].0) / (0.006 * (rpm - 5.0)), &r["axis"]);
                }
                let shake = 3.0 * spread / slow.slope;
                for ((name, _), law) in names.iter().zip(list).skip(DISC + 1) {
                    let law = law.as_ref().unwrap();
                    b.piece.switch.chip.law = law.clone();
                    let warm = if name.ends_with("35 °C") {
                        h.grows
                    } else if name.ends_with("15 °C") {
                        -h.grows
                    } else {
                        0.0
                    };
                    let q = turning(&mut b, law, &Half { gap: h.gap + warm, ..h }, &views, 5.0, 3.0);
                    middle.see(
                        (0..2).map(|i| q.goes[i].0 - slow.goes[i].0).sum::<f64>().abs() / 2.0 + shake / 2f64.sqrt(),
                        &r["unit"],
                    );
                    for i in 0..2 {
                        let off = (q.goes[i].0 - slow.goes[i].0).abs() + shake;
                        turn.see(
                            if off.is_nan() { f64::INFINITY } else { off },
                            format!(
                                "{}, {name}, {:.2} by noise, goes on {:.1} and off {:.1} degrees behind the edge",
                                &r["unit"], shake, slow.goes[0].0, slow.goes[1].0
                            ),
                        );
                    }
                }
                b.piece.switch.chip.law = base.clone();
            }
            for r in d.rows("Electrical/home_sensors.csv").iter() {
                if halves.iter().any(|h| h["axis"] == r["axis"]) {
                    continue;
                }
                let p = flag(&mut b, base, &field, AIR + cover, r.f("turns_per_min"), 6.0);
                on.see(p.on / r.f("drive_needs_ms"), format!("{}: on for {:.1} ms", &r["axis"], p.on));
                off.see(p.off / r.f("drive_needs_ms"), format!("{}: off for {:.1} ms", &r["axis"], p.off));
                wait.see((p.at.1 - slow.at.0) / (p.speed - slow.speed), &r["axis"]);
            }
            for ((name, _), law) in names.iter().zip(list).take(5).skip(1) {
                let law = law.as_ref().unwrap();
                b.piece.switch.chip.law = law.clone();
                edge.see((flag(&mut b, law, &field, AIR + cover, 5.0, 2.0).at.0 - slow.at.0).abs(), *name);
            }
        }
    }
    let share = E2S.0 * (1.0 + E2S.1) * 1.1;
    // heat: 30 V, diode 0.3 V, regulator to 3.3 V in SOT-89 on this small board, 120 K/W assumed
    let watts = (30.0 - 0.3 - 3.3) * need(d) * 1e-3;
    let hot = 35.0 + watts * 120.0;
    // output at the lowest supply: diode, 10 ohm, saturated PNP
    let left = 19.2 - 0.45 - 0.05 * value(d, "I1", "R10") - 1.0;
    let sheet = "Omron CSM_E2S_DS_E_3_1";
    out.extend([
        none("metal_switch.swings", "Cases in which a coil does not swing", "cases", &dead, 4).basis("amplifier in time steps, verify/src/physics/oscillator.rs"),
        least("metal_switch.touch", "Gain of the amplifier over what the coil needs, weakest transistors, steel lies on the cover", *margin, "x", 1.2)
            .basis("rule of Barkhausen, SN74LVC1GU04 with the lowest current of its sheet, rings between coil and disc. 1 is the edge, 20 % for the parts"),
        none("metal_switch.one_way", "Cases in which the raw number does not always rise with the distance", "cases", &rises, 4).basis("cover to 8 mm. The second coil hangs on the open contact and has its own resonance at 26 MHz"),
        none("metal_switch.calibrated", "Calibrations that C1 refuses", "", &refused, 2).basis("real programs of C1 and I1 on a simulated bench"),
        most("metal_switch.distance", "Error of the switching distance at 15 to 35 °C, with the supply 1 % off, and by the calibration", set.value(), "%", E2S.1 * 100.0)
            .worst(set.at)
            .basis(format!("real programs in the loop, {NEST} mm of error in N22 assumed. Limit: {sheet}")),
        most("metal_switch.far", "Farthest distance at which steel still holds the switch on", far.value(), "mm", share).worst(far.at).basis(format!("two kinds of steel, 8 and 12 mm, from the outer side of the cover. Limit: 1.6 mm + 15 %, and 10 % between on and off, {sheet}")),
        least("metal_switch.near", "Nearest distance at which any metal does not yet switch on", near.value(), "mm", PR08_SET)
            .worst(near.at)
            .basis("the same with stainless steel and aluminium, and with the bracket 8 mm behind. Limit: set distance of PR08-2DP, sheet DRW171499AA. E2S-W15 is to be set to 1.2 mm at most"),
        least("metal_switch.gap", "Distance between on and off", gap.value(), "%", 3.0).worst(gap.at).basis("Limit: 3 to 15 % are usual, IEC 60947-5-2 allows up to 20 %"),
        most("metal_switch.gap_most", "The same, the largest", widest.value(), "%", 20.0).worst(widest.at).basis("IEC 60947-5-2: at most 20 % of the real distance"),
        most("metal_switch.noise", "Six times the noise over the distance between on and off", noise * 6.0 / (set_to.off - set_to.on), "x", 0.5).basis("steps of the timer, 1 ns of noise in each mark assumed, mean of four"),
        most("metal_switch.side_by_side", "Change of the distance by a second switch 20 mm beside it", side.value(), "%", 10.0)
            .worst(format!("{:.0} ppm of coupling", coupled.abs() * 1e6))
            .basis(format!("formula of Neumann, both swing alike and pull each other as far as they can. 20 mm: {sheet}, page 6")),
        least("metal_switch.flag_on", "Time that the output is on at a passing flag over what the drive needs", on.value(), "x", 2.0).worst(on.at).basis("flag of 30 degrees at 22 mm, 8 mm thick, 1 mm in front of the cover, real program every 0.25 ms, Electrical/home_sensors.csv"),
        least("metal_switch.flag_off", "Time that it is off between two flags over what the drive needs", off.value(), "x", 2.0).worst(off.at).basis("the same"),
        most("metal_switch.delay", "Longest time by which the output is late at a passing flag", wait.value(), "ms", 1.0).worst(wait.at).basis("against the same flag turned by hand. Limit: one period of the 1 kHz of both bought switches"),
        most("metal_switch.edge", "Change of the place at which the flag is seen, 15 to 35 °C and supply 1 % off", edge.value(), "mm", 0.5).worst(edge.at).basis("on the rim of 22 mm. Limit: 0.5 mm is good enough, Electrical/home_switches.csv"),
        most("metal_switch.turn", "Change of the angle at which a turning axis finds its home, 15 to 35 °C, supply 1 % off, and noise", turn.value(), "degrees", 0.5)
            .worst(turn.at)
            .basis("half a disc of aluminium, electronics/I1/holders/flags.csv, turned by hand, real program, the gap changes as bracket and shaft grow. Three times the noise. Limit: SLIP of design/Control/ethercat.py, beyond it the program says that the axis has lost steps")
            .note(format!("the middle between on and off moves by {:.2} degrees only: warmth, supply and gap move both ends of the arc against each other", middle.value().unwrap_or(f64::NAN))),
        most("metal_switch.heat", "Regulator at 30 V and 35 °C", hot, "°C", 125.0).worst(format!("{:.2} W, {:.1} mA", watts, need(d))).basis("strongest transistors of the amplifier, 120 K/W for SOT-89 on this board assumed"),
        least("metal_switch.output", "Voltage at the output with 50 mA and the lowest supply of 19.2 V", left, "V", 15.0).basis("diode 0.45 V, 10 ohm, 1 V for the PNP with 2.3 mA at its base. Limit: input of type 1, IEC 61131-2"),
        none("metal_switch.tests", "Limits of tests.csv that a good board does not pass, or that let a dead coil pass", "limits", &stand(d, list), 4).basis("coils without metal at 15 and 35 °C. Capacitors, copper and transistors 6 % off"),
        most("metal_switch.seconds", "Time that C1 needs to calibrate one switch, without the moves of the press", seconds.value(), "s", 30.0).basis("real program of C1, thirteen points of 0.2 s"),
        missing(
            "metal_switch.other_metal",
            "Does aluminium come near a place where the bought switch would not have seen it?",
            "the moves around the 27 places were not looked at",
            &format!("stainless steel and aluminium of 12 mm hold it on up to {:.1} mm ({}). The bought switch sees them only from much nearer", other.value().unwrap_or(f64::NAN), other.at),
        ),
        missing("metal_switch.short", "Does the output transistor survive a short to 0 V for ever?", "MMBT5401: no curve for pulses of 0.75 ms was read", "75 mA at 30 V for at most 0.75 ms, then 100 ms of rest: 0.02 W in the mean, 2.2 W in the pulse"),
        missing("metal_switch.surge", "Does it pass the tests for touch, burst and radio waves?", "IEC 60947-5-2", "arrester at the supply, diode against wrong polarity. The coil is an open aerial for 12 MHz. Nobody has tested it"),
        missing("metal_switch.jitter", "How much noise does the amplifier really have?", "no measurement", "1 ns for each mark is assumed. The test of N21 reads the spread on every piece"),
    ]);
    out
}

pub fn run(d: &Design) -> Vec<Finding> {
    let board = Panel { name: "I1", area: "metal_switch", old: &["E2S-W15 1M", "PR08-2DP"] };
    let tables: [(&str, &[&str]); 6] = [
        ("../electronics/I1/coil.csv", &[]),
        ("../electronics/I1/setting.csv", &[]),
        ("../electronics/I1/tests.csv", &["what", "low", "high"]),
        ("../electronics/I1/parts.csv", &["kind", "value"]),
        ("Electrical/home_sensors.csv", &["axis", "turns_per_min", "drive_needs_ms"]),
        (
            "../electronics/I1/holders/flags.csv",
            &[
                "axis",
                "unit",
                "coil_at_mm",
                "flag_from_mm",
                "flag_to_mm",
                "step_mm",
                "metal_behind_to_mm",
                "gap_mm",
                "grows_mm",
            ],
        ),
    ];
    let mut out = remember(d, &tables, "I1", || own(d));
    out.push(places(d, "metal_switch", "I1", board.old));
    out.push(nest(d, "metal_switch", "I1"));
    out.push(pads(d, "metal_switch", "I1"));
    out.extend(board.run(d));
    out
}

pub fn faults() -> Vec<Fault> {
    let mut p = Planter::new("I1", "metal_switch");
    p.shared(true);
    p.plant(
        "half of the price guessed",
        "parts.csv",
        first(is("group", "assembly"), set("basis", "guess")),
        "price_guess",
    );
    let part = |kind: &'static str, value: &'static str| first(is("kind", kind), set("value", value));
    let at = |name: &'static str, value: &'static str| first(is("name", name), set("value", value));
    p.plant("no cover: aluminium lies on the coil", "setting.csv", at("cover", "0.02"), "swings");
    p.plant("3.3 kohm where 100 ohm belong", "parts.csv", part("R100", "3.3 kohm"), "touch");
    p.plant("47 pF where 180 pF belong", "parts.csv", part("C180P", "47 pF"), "one_way");
    p.plant(
        "two points at one place",
        "setting.csv",
        at("points", "0.2 0.4 0.6 0.9 1.5 1.5 1.85 2.03 2.5 3.2 4.5 6 20"),
        "calibrated",
    );
    let limits = |on: &'static str, off: &'static str| {
        every(move |r| match &r["name"] {
            "on" => r.set("value", on),
            "off" => r.set("value", off),
            "points" => r.set("value", format!("0.4 0.9 1.2 {on} {off} 3.2 4.5 6 20")),
            _ => {}
        })
    };
    p.plant("set for a distance from the board instead of the cover", "setting.csv", limits("2.25", "2.5"), "distance");
    p.plant("set too far", "setting.csv", limits("2.05", "2.3"), "far");
    p.plant("set too near", "setting.csv", limits("1.55", "1.7"), "near");
    p.plant("on and off close together", "setting.csv", limits("1.85", "1.87"), "gap");
    p.plant("on and off far apart", "setting.csv", limits("1.85", "2.3"), "gap_most");
    p.plant("less between on and off than the noise", "setting.csv", limits("1.85", "1.86"), "noise");
    p.plant("a flag ten times faster", "Electrical/home_sensors.csv", every(times("turns_per_min", 10.0)), "flag_on");
    p.plant("a drive that needs 60 ms", "Electrical/home_sensors.csv", every(set("drive_needs_ms", "60")), "flag_off");
    p.plant(
        "coils half as far from the shaft",
        "../electronics/I1/holders/flags.csv",
        every(times("coil_at_mm", 0.5)),
        "turn",
    );
    p.plant(
        "brackets that grow five times as much",
        "../electronics/I1/holders/flags.csv",
        every(times("grows_mm", 5.0)),
        "turn",
    );
    p.plant("half discs twice as far away", "../electronics/I1/holders/flags.csv", every(times("gap_mm", 2.0)), "turn");
    p.plant("47 ohm at the lamp", "parts.csv", part("R1K", "47 ohm"), "heat");
    p.plant("100 ohm where 10 ohm belong", "parts.csv", part("R10", "100 ohm"), "output");
    p.plant(
        "a test that a good coil cannot pass",
        "tests.csv",
        every(|r| {
            if r["what"].starts_with("coil_a") {
                r.set("high", 10.5)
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
        assert_eq!(not(Status::Fail), [""; 0]);
        assert_eq!(
            not(Status::NoData),
            [
                "metal_switch.other_metal",
                "metal_switch.short",
                "metal_switch.surge",
                "metal_switch.jitter",
                "metal_switch.oven_unknown"
            ]
        );
    }

    #[test]
    #[ignore = "a look at the numbers, not a check"]
    fn look() {
        let e = Eyes::new(&Design::here());
        let field: Vec<f64> = (0..60).map(|i| e.upper.along(i as f64 * 0.2e-3, 3.0e-3, -5e-3)).collect();
        println!("field {:.3?}", field.iter().map(|f| f / field[8]).collect::<Vec<_>>());
        println!("share gap {:?}", (0..16).map(|i| covered(&field, i as f64, 11.52)).collect::<Vec<_>>());
        for (n, k) in [cases()[0], cases()[8], cases()[10], cases()[11]] {
            for g in [0.02, 0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.4, 1.6, 2.0, 3.0, 6.0, 11.0, 20.0] {
                let (a, b) = (e.see(&e.upper, g, &k), e.see(&e.lower, g, &k));
                let m = e.amplifier(&k);
                let h = e.hz(g, &k);
                println!(
                    "{n} {g}: {:.3} uH {:.1} ohm, margin {:.2} {:.2}, {:.3?} MHz, raw {:.0} ppm",
                    a.0 * 1e6,
                    a.1,
                    m.circuit(a, b).margin(),
                    m.circuit(b, a).margin(),
                    h.map(|h| (h.0 * 1e-6, h.1 * 1e-6)),
                    h.map_or(0.0, |h| 4e6 * (h.1 - h.0) / (h.0 + h.1))
                );
            }
        }
    }

    /// Far apart two coils are two small magnets: M = mu0 m m / (4 pi d^3), with m the area of all turns.
    #[test]
    fn coils_far_apart_are_small_magnets() {
        let c = Eyes::new(&Design::here()).upper;
        let m: f64 = c.turns.iter().map(|t| PI * t.r * t.r).sum();
        let d = 0.2f64;
        let far = MU0 * m * m / (4.0 * PI * d.powi(3));
        assert!((beside(&c, d).abs() / far - 1.0).abs() < 0.01, "{} {far}", beside(&c, d));
    }

    #[test]
    fn a_strip_covers_all_half_or_nothing() {
        let field = vec![1.0; 20];
        assert!((covered(&field, 0.0, 100.0) - 1.0).abs() < 1e-9);
        assert!((covered(&field, 50.0, 100.0) - 0.5).abs() < 1e-9);
        assert!(covered(&field, 60.0, 100.0) < 1e-9);
    }
}
