//! Flat coils near metal: inductance and loss of rings between two plates, and of rings in front of a small disc.
//!
//! Plates without an end: C. V. Dodd and W. E. Deeds, J. Appl. Phys. 39 (1968) 2829. Every turn is a ring, a plate throws back the share R(k) of each wave number k.
//! A disc of limited size: its skin is cut into rings that carry the eddy current, a set of linear equations. Both ways have to agree for a large disc.
//! Lengths in m, all other values in SI units.

use std::f64::consts::PI;
use std::ops::{Add, Div, Mul, Neg, Sub};

pub const MU0: f64 = 4e-7 * PI;

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Complex(pub f64, pub f64);

impl Add for Complex {
    type Output = Complex;
    fn add(self, o: Complex) -> Complex {
        Complex(self.0 + o.0, self.1 + o.1)
    }
}

impl Sub for Complex {
    type Output = Complex;
    fn sub(self, o: Complex) -> Complex {
        Complex(self.0 - o.0, self.1 - o.1)
    }
}

impl Mul for Complex {
    type Output = Complex;
    fn mul(self, o: Complex) -> Complex {
        Complex(self.0 * o.0 - self.1 * o.1, self.0 * o.1 + self.1 * o.0)
    }
}

impl Div for Complex {
    type Output = Complex;
    fn div(self, o: Complex) -> Complex {
        let d = o.0 * o.0 + o.1 * o.1;
        Complex((self.0 * o.0 + self.1 * o.1) / d, (self.1 * o.0 - self.0 * o.1) / d)
    }
}

impl Neg for Complex {
    type Output = Complex;
    fn neg(self) -> Complex {
        Complex(-self.0, -self.1)
    }
}

impl Complex {
    pub const ZERO: Complex = Complex(0.0, 0.0);

    fn times(self, k: f64) -> Complex {
        Complex(self.0 * k, self.1 * k)
    }

    fn size(self) -> f64 {
        self.0.hypot(self.1)
    }

    /// The root with a positive real part.
    pub fn root(self) -> Complex {
        let a = ((self.size() + self.0) / 2.0).max(0.0).sqrt();
        let b = ((self.size() - self.0) / 2.0).max(0.0).sqrt();
        Complex(a, if self.1 < 0.0 { -b } else { b })
    }
}

/// A metal: conductivity in S/m and relative permeability.
#[derive(Clone, Copy, Debug)]
pub struct Metal {
    pub sigma: f64,
    pub mu: f64,
}

impl Metal {
    /// Depth at which the field has fallen to 1/e.
    pub fn skin(&self, f: f64) -> f64 {
        1.0 / (PI * f * MU0 * self.mu * self.sigma).sqrt()
    }

    /// Share of a wave k that a plate throws back.
    fn back(&self, k: f64, f: f64) -> Complex {
        let q = Complex(k * k, 2.0 * PI * f * MU0 * self.mu * self.sigma).root();
        let m = Complex(self.mu * k, 0.0);
        (m - q) / (m + q)
    }
}

/// Bessel function of the first kind and first order, by its integral: the mean of cos(t - x sin t) over half a turn. The trapezium rule converges faster than any power.
pub fn j1(x: f64) -> f64 {
    let n = 16 + (x.abs() * 0.75) as usize;
    let ends = 0.5 * (1.0 + (PI).cos());
    (ends + (1..n).map(|i| PI * i as f64 / n as f64).map(|t| (t - x * t.sin()).cos()).sum::<f64>()) / n as f64
}

/// Mutual inductance of two rings on one axis: Maxwell, with elliptic integrals from the arithmetic-geometric mean.
pub fn mutual(a: f64, b: f64, h: f64) -> f64 {
    let m = 4.0 * a * b / ((a + b).powi(2) + h * h);
    let (mut u, mut v, mut s, mut p) = (1.0, (1.0 - m).sqrt(), 1.0 - m / 2.0, 1.0);
    for _ in 0..9 {
        let c: f64 = (u - v) / 2.0;
        (u, v) = ((u + v) / 2.0, (u * v).sqrt());
        s -= p * c * c;
        p *= 2.0;
    }
    let k = PI / 2.0 / u;
    let e = k * s;
    let q = m.sqrt();
    MU0 * (a * b).sqrt() * ((2.0 / q - q) * k - 2.0 / q * e)
}

/// Inductance of one ring made of a strip of this width and thickness: F. W. Grover, Inductance Calculations, with the mean distance 0.2235 (w + t) of the strip from itself.
fn own(r: f64, w: f64, t: f64) -> f64 {
    MU0 * r * ((8.0 * r / (0.2235 * (w + t))).ln() - 2.0)
}

#[derive(Clone, Copy, Debug)]
pub struct Turn {
    pub r: f64,
    /// height above the bottom of the board
    pub z: f64,
    pub width: f64,
    pub thick: f64,
}

/// A plate without an end: height of its near side, and its metal.
#[derive(Clone, Copy, Debug)]
pub struct Plate(pub f64, pub Metal);

#[derive(Clone, Debug)]
pub struct Coil {
    pub turns: Vec<Turn>,
}

/// Waves that are added up: enough for plates that are 0.1 mm away.
const WAVES: usize = 1500;
const SHORTEST: f64 = 30e3; // 1/m
/// Radius of a disc that counts as endless for coils below 13 mm.
const LARGE: f64 = 25e-3;

impl Coil {
    /// Inductance far away from any metal.
    pub fn air(&self) -> f64 {
        let t = &self.turns;
        let mut l = 0.0;
        for (i, a) in t.iter().enumerate() {
            l += own(a.r, a.width, a.thick);
            l += 2.0 * t[..i].iter().map(|b| mutual(a.r, b.r, a.z - b.z)).sum::<f64>();
        }
        l
    }

    /// Resistance for steady current at 25 °C.
    pub fn steady(&self) -> f64 {
        self.turns.iter().map(|t| 1.75e-8 * 2.0 * PI * t.r / (t.width * t.thick)).sum()
    }

    /// What plates above and below add: (inductance, resistance).
    pub fn plates(&self, f: f64, up: Option<Plate>, down: Option<Plate>) -> (f64, f64) {
        let dk = SHORTEST / WAVES as f64;
        let mut sum = Complex::ZERO;
        for i in 0..WAVES {
            let k = (i as f64 + 0.5) * dk;
            let (mut su, mut sd) = (0.0, 0.0);
            for t in &self.turns {
                let j = t.r * j1(k * t.r);
                su += up.map_or(0.0, |p| j * (-k * (p.0 - t.z)).exp());
                sd += down.map_or(0.0, |p| j * (-k * (t.z - p.0)).exp());
            }
            let ru = up.map_or(Complex::ZERO, |p| p.1.back(k, f));
            let rd = down.map_or(Complex::ZERO, |p| p.1.back(k, f));
            let gap = if let (Some(a), Some(b)) = (up, down) { (-k * (a.0 - b.0)).exp() } else { 0.0 };
            let both = ru * rd;
            let over = Complex(1.0, 0.0) - both.times(gap * gap);
            sum = sum + (ru.times(su * su) + rd.times(sd * sd) + both.times(2.0 * gap * su * sd)) / over;
        }
        let z = sum.times(PI * MU0 * dk);
        (z.0, -z.1 * 2.0 * PI * f)
    }

    /// Square of the field along the upper plate at the radius r, for 1 A. It says how much a small move of the plate counts there.
    pub fn along(&self, r: f64, up: f64, down: f64) -> f64 {
        let dk = SHORTEST / WAVES as f64;
        let mut h = 0.0;
        for i in 0..WAVES {
            let k = (i as f64 + 0.5) * dk;
            // perfect plates: the field of a coil at height z between them, at the upper one
            let s: f64 = self.turns.iter().map(|t| t.r * j1(k * t.r) * (k * (t.z - down)).sinh()).sum();
            h += s / (k * (up - down)).sinh() * k * j1(k * r) * dk;
        }
        h * h
    }

    /// What a round disc of the radius `edge` in front of the coil adds: (inductance, resistance). `z` is the height of its near side.
    ///
    /// The rings of [`Coil::sheet`] carry current only. In steel the skin is magnetic too, which they leave out: 8 % of the inductance for S235 at 5 MHz.
    /// So the exact value of the endless plate is taken, times what the rings lose from a large disc to this one.
    pub fn disc(&self, f: f64, z: f64, edge: f64, metal: Metal) -> (f64, f64) {
        let whole = self.plates(f, Some(Plate(z, metal)), None);
        let small = self.sheet(f, z, edge, metal);
        let large = self.sheet(f, z, LARGE, metal);
        (whole.0 * small.0 / large.0, whole.1 * small.1 / large.1)
    }

    fn sheet(&self, f: f64, z: f64, edge: f64, metal: Metal) -> (f64, f64) {
        const N: usize = 48;
        let w = 2.0 * PI * f;
        let step = edge / N as f64;
        let r: Vec<f64> = (0..N).map(|i| (i as f64 + 0.5) * step).collect();
        // surface resistance and inner inductance of a thick metal: (1 + j) / (conductivity x skin)
        let skin = 1.0 / (metal.sigma * metal.skin(f));
        let mut a = vec![[Complex::ZERO; N]; N];
        let mut b = vec![Complex::ZERO; N];
        for i in 0..N {
            for k in 0..N {
                let m = if i == k { own(r[i], step, 0.0) } else { mutual(r[i], r[k], 0.0) };
                a[i][k] = Complex(0.0, w * m);
            }
            let ring = 2.0 * PI * r[i] / step * skin;
            a[i][i] = a[i][i] + Complex(ring, ring);
            b[i] = Complex(0.0, w * self.turns.iter().map(|t| mutual(t.r, r[i], z - t.z)).sum::<f64>());
        }
        let source = b.clone();
        for i in 0..N {
            let (top, rest) = a.split_at_mut(i + 1);
            for (row, line) in rest.iter_mut().enumerate() {
                let q = line[i] / top[i][i];
                for k in i..N {
                    line[k] = line[k] - q * top[i][k];
                }
                b[i + 1 + row] = b[i + 1 + row] - q * b[i];
            }
        }
        for i in (0..N).rev() {
            for k in i + 1..N {
                b[i] = b[i] - a[i][k] * b[k];
            }
            b[i] = b[i] / a[i][i];
        }
        // the ring carries -b for 1 A in the coil, and gives back the voltage of its mutual inductance
        let z = (0..N).fold(Complex::ZERO, |s, i| s - source[i] * b[i]);
        (z.1 / w, z.0)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const COPPER: Metal = Metal { sigma: 58e6, mu: 1.0 };

    fn ring(r: f64, z: f64) -> Coil {
        Coil { turns: vec![Turn { r, z, width: 0.15e-3, thick: 35e-6 }] }
    }

    fn near(a: f64, b: f64, share: f64) {
        assert!((a / b - 1.0).abs() < share, "{a:e} is not {b:e}");
    }

    #[test]
    fn bessel() {
        // Abramowitz and Stegun, table 9.1
        for (x, y) in [(1.0, 0.44005059), (5.0, -0.32757914), (10.0, 0.04347275), (0.1, 0.04993753)] {
            assert!((j1(x) - y).abs() < 2e-8, "{x}");
        }
    }

    /// A square winding whose inner radius is its width: L = 1.6994e-6 R N2, R the mean radius in m. Grover, for the coil of Brooks.
    #[test]
    fn coil_of_brooks() {
        let (c, n) = (10e-3, 24);
        let d = c / n as f64;
        let turns = (0..n * n)
            .map(|i| Turn { r: c + (0.5 + (i % n) as f64) * d, z: (0.5 + (i / n) as f64) * d, width: d, thick: d })
            .collect();
        near(Coil { turns }.air(), 1.6994e-6 * 1.5 * c * (n as f64).powi(4), 0.003);
    }

    /// A perfect plate is a mirror: the same ring at twice the distance, turned round.
    #[test]
    fn mirror() {
        let perfect = Metal { sigma: 1e16, mu: 1.0 };
        let (l, r) = ring(4e-3, 1e-3).plates(5e6, None, Some(Plate(0.0, perfect)));
        near(l, -mutual(4e-3, 4e-3, 2e-3), 1e-4);
        assert!(r.abs() < 1e-3);
    }

    /// Two mirrors: a row of images without an end, worked out one by one.
    #[test]
    fn two_mirrors() {
        let perfect = Metal { sigma: 1e16, mu: 1.0 };
        let (r, z, d) = (4e-3, 0.8e-3, 2.4e-3);
        let (l, _) = ring(r, z).plates(5e6, Some(Plate(d, perfect)), Some(Plate(0.0, perfect)));
        let images: f64 = (-400..400)
            .map(|n| {
                let s = 2.0 * d * n as f64;
                (if n == 0 { 0.0 } else { mutual(r, r, s) }) - mutual(r, r, 2.0 * z + s)
            })
            .sum();
        near(l, images, 2e-3);
    }

    /// In a good conductor the mirror lies half a skin depth inside, and the loss is that of the current in one skin depth.
    #[test]
    fn skin() {
        let f = 5e6;
        near(COPPER.skin(f), 29.6e-6, 0.01);
        let (l, r) = ring(4e-3, 1e-3).plates(f, None, Some(Plate(0.0, COPPER)));
        near(l, -mutual(4e-3, 4e-3, 2e-3 + COPPER.skin(f)), 2e-3);
        let slope = (mutual(4e-3, 4e-3, 2e-3) - mutual(4e-3, 4e-3, 2e-3 + 1e-6)) / 1e-6;
        near(r, 2.0 * PI * f * slope * COPPER.skin(f), 0.02);
    }

    /// Two ways that share nothing but the rings: waves in front of an endless plate, and eddy rings in a large disc.
    #[test]
    fn disc_and_plate_agree() {
        let coil = Coil { turns: [3e-3, 3.5e-3, 4e-3].map(|r| ring(r, 0.0).turns[0]).into() };
        for z in [1e-3, 2e-3, 4e-3] {
            let (l, r) = coil.plates(5e6, Some(Plate(z, COPPER)), None);
            let (m, s) = coil.sheet(5e6, z, LARGE, COPPER);
            println!("at {z}: inductance {l:e} {m:e}, resistance {r:e} {s:e}");
            near(m, l, 0.03);
            near(s, r, 0.12);
        }
    }

    /// Steel: what the rings leave out stays below 12 %, and a small disc counts for less than a large one.
    #[test]
    fn steel_disc() {
        let steel = Metal { sigma: 6e6, mu: 150.0 };
        let coil = Coil { turns: [3e-3, 3.5e-3, 4e-3].map(|r| ring(r, 0.0).turns[0]).into() };
        let (l, _) = coil.plates(5e6, Some(Plate(2e-3, steel)), None);
        near(coil.sheet(5e6, 2e-3, LARGE, steel).0, l, 0.12);
        let small = coil.disc(5e6, 2e-3, 4.5e-3, steel).0;
        assert!(small < 0.0 && small > l, "{small:e} {l:e}");
    }

    /// The pull on the plate from the field equals the slope of the inductance.
    #[test]
    fn field_and_slope_agree() {
        let perfect = Metal { sigma: 1e16, mu: 1.0 };
        let coil = Coil { turns: (0..8).map(|i| ring(1e-3 + 0.4e-3 * i as f64, 1.9e-3).turns[0]).collect() };
        let at = |h: f64| coil.plates(5e6, Some(Plate(h, perfect)), Some(Plate(0.0, perfect))).0;
        let slope = (at(2.41e-3) - at(2.39e-3)) / 0.02e-3;
        let step = 0.05e-3;
        let sum: f64 = (0..300)
            .map(|i| (i as f64 + 0.5) * step)
            .map(|r| MU0 * coil.along(r, 2.4e-3, 0.0) * 2.0 * PI * r * step)
            .sum();
        near(sum, slope, 0.02);
    }
}
