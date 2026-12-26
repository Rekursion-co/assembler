//! What the metal switch I1 and the force button F1 have in common: two coils of the board, the amplifier that makes them swing, and the way to the raw number.
//! Everything is read from the tables and the files for the board maker: the copper of the coils, the parts, the list of nets.

use std::collections::BTreeMap;
use std::sync::Arc;

use coil_core::swing::{self, Plan};
use coil_core::{Chip, Kept};

use crate::physics::coil::{Coil, Metal, Plate, Turn};
use crate::physics::oscillator::{Circuit, Swing};
use crate::table::{Design, found, num};

/// Copper of the board, IACS 100 %: 58 MS/m.
pub const COPPER: Metal = Metal { sigma: 58e6, mu: 1.0 };
/// More resistance of copper in a warm coil: 0.39 % for 1 K.
pub const COPPER_WARM: f64 = 0.0039;
/// Clock of the timers.
pub const CLOCK: u32 = 64_000_000;
/// SN74LVC1GU04 at 3.3 V. TI gives 0.4 V at 16 mA as the highest loss at 3 V (SCES215): at least 14 mA/V2 for a threshold of 0.7 V.
/// The curve of steepness in the data sheet of Nexperia for the same kind (74LVC1GU04) shows about 100 mA/V for both transistors together at 3.3 V: 50 mA/V2.
pub const BETA: [f64; 3] = [0.014, 0.030, 0.050];
pub const THRESHOLD: f64 = 0.7;
/// F: output of the inverter, pin of the processor and tracks. Data sheets: 5 pF for the pin, 6 pF for the inverter.
pub const LOAD: f64 = 13e-12;
/// TS5A3159: 18 pF at the open contact. Resistance when closed, at 3.3 V: 3 ohm at most by the curve of TI for 2.7 V.
pub const OPEN: f64 = 18e-12;
pub const CLOSED: f64 = 3.0;

pub fn coils(d: &Design, table: &str) -> BTreeMap<String, Coil> {
    let mut out: BTreeMap<String, Coil> = BTreeMap::new();
    for r in d.rows(table).iter() {
        let turns = (0..r.f("turns") as usize).map(|i| Turn {
            r: (r.f("inner_mm") + i as f64 * r.f("pitch_mm")) * 1e-3,
            z: r.f("z_mm") * 1e-3,
            width: r.f("track_mm") * 1e-3,
            thick: r.f("copper_mm") * 1e-3,
        });
        out.entry(r["coil"].to_string()).or_insert(Coil { turns: vec![] }).turns.extend(turns);
    }
    out
}

/// Inductance of two coils on each other.
pub fn mutual(a: &Coil, b: &Coil) -> f64 {
    let one = |t: &Turn| b.turns.iter().map(|u| crate::physics::coil::mutual(t.r, u.r, t.z - u.z)).sum::<f64>();
    a.turns.iter().map(one).sum()
}

/// The skin of the current and the neighbours: the tracks have this much more resistance than for steady current. Estimate for 7 to 14 MHz, skin depth 18 to 25 um.
pub const CROWDED: f64 = 1.7;

/// Inductance and resistance of a coil between plates, with the closed switch.
pub fn loaded(c: &Coil, f: f64, up: Option<Plate>, down: Option<Plate>, warmer: f64) -> (f64, f64) {
    let (dl, dr) = c.plates(f, up, down);
    (c.air() + dl, c.steady() * CROWDED * (1.0 + COPPER_WARM * warmer) + dr + CLOSED)
}

/// The amplifier with one coil at work and the other one open.
pub struct Amplifier {
    pub volts: f64,
    pub beta: f64,
    pub resistor: f64,
    pub caps: (f64, f64),
    pub mutual: f64,
}

impl Amplifier {
    pub fn circuit(&self, coil: (f64, f64), other: (f64, f64)) -> Circuit {
        Circuit {
            volts: self.volts,
            beta: self.beta,
            threshold: THRESHOLD,
            load: LOAD,
            resistor: self.resistor,
            caps: self.caps,
            coil,
            other: (other.0, other.1, self.mutual, OPEN),
        }
    }

    pub fn swing(&self, coil: (f64, f64), other: (f64, f64)) -> Option<Swing> {
        self.circuit(coil, other).run(45e-6)
    }

    /// Frequencies of two coils that swing one after the other.
    pub fn pair(&self, first: (f64, f64), second: (f64, f64)) -> Option<(f64, f64)> {
        Some((self.swing(first, second)?.hz, self.swing(second, first)?.hz))
    }
}

/// Value of a part of the list in ohm or farad.
pub fn value(d: &Design, board: &str, kind: &str) -> f64 {
    let parts = d.rows(&format!("../electronics/{board}/parts.csv"));
    let text = parts.iter().find(|r| &r["kind"] == kind).map_or("", |r| &r["value"]);
    let unit = [("pF", 1e-12), ("nF", 1e-9), ("uF", 1e-6), ("uH", 1e-6), ("k", 1e3), ("ohm", 1.0)];
    let (n, u) = (found(r"^([\d.]+)", text), unit.iter().find(|u| text.contains(u.0)));
    n.zip(u).map_or(f64::NAN, |(n, u)| num(&n) * u.1)
}

/// Both frequencies as smooth curves over one number: the force, or the logarithm of a distance. Polynomials of the third degree through four neighbours.
#[derive(Clone, Debug)]
pub struct Law {
    at: Vec<f64>,
    ln: Vec<[f64; 2]>,
}

impl Law {
    /// None as soon as one coil does not swing at one of the places.
    pub fn new(at: &[f64], hz: impl Fn(f64) -> Option<(f64, f64)>) -> Option<Law> {
        let ln = at.iter().map(|x| hz(*x).map(|(a, b)| [a.ln(), b.ln()])).collect::<Option<Vec<_>>>()?;
        Some(Law { at: at.to_vec(), ln })
    }

    pub fn hz(&self, x: f64) -> (f64, f64) {
        let x = x.clamp(self.at[0], *self.at.last().unwrap());
        let i = self.at.partition_point(|a| *a < x).clamp(2, self.at.len() - 2) - 2;
        let four = &self.at[i..i + 4];
        let mut out = [0.0; 2];
        for (k, a) in four.iter().enumerate() {
            let w: f64 = four.iter().enumerate().filter(|(q, _)| *q != k).map(|(_, b)| (x - b) / (a - b)).product();
            (0..2).for_each(|c| out[c] += w * self.ln[i + k][c]);
        }
        (out[0].exp(), out[1].exp())
    }

    /// Raw number without steps and noise, in 0.1 ppm: the first coil slower than the second one counts up.
    pub fn raw(&self, x: f64) -> f64 {
        let (a, b) = self.hz(x);
        4e7 * (b - a) / (a + b)
    }
}

/// Numbers by chance, the same ones in every run: S. Vigna, splitmix64.
#[derive(Clone, Debug)]
pub struct Dice(pub u64);

impl Dice {
    /// 0 to 1
    pub fn even(&mut self) -> f64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        ((z ^ (z >> 31)) >> 11) as f64 / (1u64 << 53) as f64
    }

    /// Normal distribution with the spread 1 (Box and Muller).
    pub fn bell(&mut self) -> f64 {
        (-2.0 * (1.0 - self.even()).ln()).sqrt() * (2.0 * std::f64::consts::PI * self.even()).cos()
    }
}

/// Error of the time of a single mark, 1 sigma. Assumed: nobody has measured the noise of this amplifier. One step of the timer is 15.6 ns.
pub const JITTER: f64 = 1e-9;

/// The chip of a sensor as its program sees it, with the two coils of a [`Law`].
pub struct World {
    pub law: Arc<Law>,
    pub plan: Plan,
    pub x: f64,
    /// Another sensor, or a metal, that adds to the raw number: 0.1 ppm.
    pub add: f64,
    /// The first coil quicker than the second one counts up, as in the force button.
    pub turned: bool,
    pub warm: i16,
    pub ms: u32,
    turn: usize,
    dice: Dice,
}

impl World {
    pub fn new(law: &Arc<Law>, plan: Plan, x: f64, turned: bool) -> World {
        World { law: law.clone(), plan, x, add: 0.0, turned, warm: 300, ms: 0, turn: 0, dice: Dice(7) }
    }
}

impl Chip for World {
    fn measure(&mut self) -> Option<i32> {
        self.turn = (self.turn + 1) % 8;
        let (a, b) = self.law.hz(self.x);
        let a = a * (1.0 - self.add * 0.5e-7);
        let mut one = |hz: f64| {
            let start = 10.0 + self.dice.even() * 60_000.0;
            let m = marks(self.plan, self.turn, hz, start, || self.dice.bell() * JITTER * f64::from(CLOCK));
            swing::length(self.plan, self.turn, CLOCK, &m)
        };
        let (a, b) = (one(a)?, one(b)?);
        Some(if self.turned { swing::raw(b, a) } else { swing::raw(a, b) })
    }

    fn warm(&mut self) -> i16 {
        self.warm
    }

    fn number(&self) -> [u8; 12] {
        *b"made by hand"
    }

    fn keep(&mut self, _: &Kept) -> bool {
        true
    }

    fn now(&mut self) -> u32 {
        self.ms
    }
}

/// Marks as the timers write them down, with the start at `start` ticks and an error of the time of each mark, also in ticks.
pub fn marks(plan: Plan, turn: usize, hz: f64, start: f64, mut late: impl FnMut() -> f64) -> [u16; swing::MOST] {
    let group = f64::from(plan.swings[turn % 8]) * f64::from(CLOCK) / hz;
    std::array::from_fn(|i| ((start + i as f64 * group + late()) as u64 % 65536) as u16)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn law_goes_through_its_points_and_a_cube_between_them() {
        let f = |x: f64| (x * x * x - x).exp();
        let law = Law::new(&[0.0, 0.3, 0.7, 1.0, 1.4, 2.0], |x| Some((f(x), 1.0))).unwrap();
        for x in [0.0, 0.1, 0.5, 0.7, 0.9, 1.3, 1.9, 2.0] {
            assert!((law.hz(x).0 / f(x) - 1.0).abs() < 1e-9, "{x}");
        }
        assert!(Law::new(&[0.0, 1.0], |_| None).is_none());
    }

    #[test]
    fn the_program_sees_what_the_law_says() {
        let law = Arc::new(Law::new(&[0.0, 1.0, 2.0, 3.0], |x| Some((12.0e6 * (1.0 + 0.01 * x), 12.0e6))).unwrap());
        let mut w = World::new(&law, swing::FORCE, 1.0, false);
        let mean = (0..512).map(|_| f64::from(w.measure().unwrap())).sum::<f64>() / 512.0;
        assert!((mean - law.raw(1.0)).abs() < 60.0, "{mean} is not {}", law.raw(1.0));
        w.turned = true;
        assert!(f64::from(w.measure().unwrap()) > 0.0);
    }

    #[test]
    fn dice_are_fair() {
        let mut d = Dice(1);
        let v: Vec<f64> = (0..20_000).map(|_| d.bell()).collect();
        let mean = v.iter().sum::<f64>() / 2e4;
        let spread = (v.iter().map(|x| (x - mean).powi(2)).sum::<f64>() / 2e4).sqrt();
        assert!(mean.abs() < 0.02 && (spread - 1.0).abs() < 0.02, "{mean} {spread}");
    }
}
