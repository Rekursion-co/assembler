//! The magnetic field between the teeth of a step motor, for one tooth pitch, solved with finite elements.
//!
//! The rotor lies below, the stator above, and the picture repeats sideways. The unknown is the magnetic potential in
//! ampere. The steel saturates, so the answer is found in steps (Newton). The table of the flux over potential and
//! position is all that the model of the whole motor needs.

use std::collections::HashMap;
use std::sync::{Arc, Mutex, OnceLock};

use super::MU0;
use super::steel::Grade;

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Teeth {
    pub pitch: f64,  // m, at the air gap
    pub gap: f64,    // m
    pub rotor: f64,  // width of a rotor tooth, share of the pitch
    pub stator: f64, // width of a stator tooth
    pub deep: f64,   // m, depth of the slots between the teeth
}

const NX: usize = 72; // elements over the pitch
const ROWS: [usize; 5] = [6, 14, 5, 14, 6]; // steel, slots, gap, slots, steel
const BACK: f64 = 0.9e-3; // m of solid steel behind the teeth
pub const PLACES: usize = 13; // positions from tooth facing tooth to tooth facing slot
pub const LEVELS: [f64; 15] =
    [0.0, 20.0, 40.0, 60.0, 85.0, 110.0, 140.0, 175.0, 215.0, 260.0, 320.0, 400.0, 520.0, 700.0, 1000.0]; // A
pub const WAVES: usize = 6;

/// Flux in Wb per metre of length and per tooth, over potential and position.
#[derive(Clone, Debug)]
pub struct Table {
    pub flux: Vec<[f64; PLACES]>,
    waves: Vec<[f64; WAVES]>,  // flux as a sum of cosines of the position
    energy: Vec<[f64; WAVES]>, // co-energy, J per metre, the same way
}

struct Mesh {
    y: Vec<f64>,
    steel: Vec<bool>, // element (row, column)
    dx: f64,
}

fn mesh(t: &Teeth, shift: usize) -> Mesh {
    let mut y = vec![0.0];
    let mut add = |length: f64, n: usize, fine: f64| {
        // cells get smaller towards one end: fine < 1 at the upper end, > 1 at the lower one
        let sum: f64 = (0..n).map(|i| fine.powf(i as f64 / (n - 1).max(1) as f64)).sum();
        for i in 0..n {
            y.push(y[y.len() - 1] + length * fine.powf(i as f64 / (n - 1).max(1) as f64) / sum);
        }
    };
    add(BACK, ROWS[0], 0.6);
    add(t.deep, ROWS[1], 0.12);
    add(t.gap, ROWS[2], 1.0);
    add(t.deep, ROWS[3], 1.0 / 0.12);
    add(BACK, ROWS[4], 1.0 / 0.6);
    let end: [usize; 5] = std::array::from_fn(|i| ROWS[..=i].iter().sum());
    let rows = y.len() - 1;
    let half = |w: f64| w * NX as f64 / 2.0;
    let inside = |x: usize, at: f64, w: f64| {
        let d = (x as f64 + 0.5 - at).rem_euclid(NX as f64);
        d.min(NX as f64 - d) < half(w)
    };
    let steel = (0..rows)
        .flat_map(|r| (0..NX).map(move |x| (r, x)))
        .map(|(r, x)| match () {
            _ if r < end[0] || r >= end[3] => true,
            _ if r < end[1] => inside(x, NX as f64 / 2.0, t.rotor),
            _ if r < end[2] => false,
            _ => inside(x, NX as f64 / 2.0 + shift as f64, t.stator),
        })
        .collect();
    Mesh { y, steel, dx: t.pitch / NX as f64 }
}

/// Field energy density and material for one element: secant and tangent permeability.
fn material(steel: Option<&Grade>, h: f64) -> (f64, f64) {
    let Some(steel) = steel else { return (MU0, MU0) };
    let (b, slope) = steel.b(h);
    (if h > 1e-9 { b / h } else { slope }, slope)
}

const CORNER: [(usize, usize); 4] = [(0, 0), (0, 1), (1, 1), (1, 0)];
const SIDE: [(f64, f64); 4] = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)];

fn id(r: usize, x: usize) -> usize {
    r * NX + x % NX
}

/// What does not balance at each node, and if `k` is given the stiffness as nine numbers for each node: a grid of
/// rectangles needs no sparse matrix.
fn balance(m: &Mesh, grade: &Grade, v: &[f64], mut k: Option<&mut Vec<[f64; 9]>>) -> Vec<f64> {
    let mut rest = vec![0.0f64; v.len()];
    let g = 1.0 / 3f64.sqrt();
    for r in 0..m.y.len() - 1 {
        let dy = m.y[r + 1] - m.y[r];
        let area = m.dx * dy / 4.0;
        let slope_of = SIDE.map(|(gx, gy)| {
            SIDE.map(|(a, b)| (a * (1.0 + b * gy * g) / (2.0 * m.dx), b * (1.0 + a * gx * g) / (2.0 * dy)))
        });
        for x in 0..NX {
            let node = CORNER.map(|(a, b)| id(r + a, x + b));
            for n in &slope_of {
                let hx: f64 = (0..4).map(|i| n[i].0 * v[node[i]]).sum();
                let hy: f64 = (0..4).map(|i| n[i].1 * v[node[i]]).sum();
                let h = hx.hypot(hy);
                let (mu, slope) = material(m.steel[r * NX + x].then_some(grade), h);
                let more = if h > 1e-9 { (slope - mu) / (h * h) } else { 0.0 };
                for i in 0..4 {
                    let along = n[i].0 * hx + n[i].1 * hy;
                    rest[node[i]] -= mu * along * area;
                    let Some(k) = k.as_mut() else { continue };
                    for j in 0..4 {
                        let (a, b) = (CORNER[i], CORNER[j]);
                        let spot = (b.0 + 1 - a.0) * 3 + b.1 + 1 - a.1;
                        let flat = mu * (n[i].0 * n[j].0 + n[i].1 * n[j].1);
                        k[node[i]][spot] += area * (flat + more * along * (n[j].0 * hx + n[j].1 * hy));
                    }
                }
            }
        }
    }
    rest
}

/// Solves for one potential, starting from `v`. Returns the flux per metre through the pitch.
fn solve(m: &Mesh, grade: &Grade, v: &mut [f64], volt: f64) -> f64 {
    let rows = m.y.len() - 1;
    let old = v[id(rows, 0)];
    for (r, line) in v.chunks_mut(NX).enumerate() {
        for u in line {
            *u = if old > 0.0 { *u * volt / old } else { volt * m.y[r] / m.y[rows] };
        }
    }
    let free = NX..rows * NX;
    let mut flux = 0.0;
    for _ in 0..60 {
        let mut k = vec![[0.0f64; 9]; v.len()];
        let rest = balance(m, grade, v, Some(&mut k));
        flux = rest[..NX].iter().sum::<f64>(); // what leaves the lower edge
        let size = rest[free.clone()].iter().fold(0.0f64, |a, r| a.max(r.abs()));
        if size < 1e-6 * flux.abs() / NX as f64 {
            break;
        }
        let step = band(&k, &rest);
        // the energy has one lowest point. Go along the step to where it stops falling, or near to it
        let fall = |w: &[f64]| free.clone().map(|i| w[i] * step[i]).sum::<f64>();
        let (first, mut low, mut high) = (fall(&rest), 0.0, 1.0);
        let mut far = 1.0;
        let mut there: Vec<f64> = v.to_vec();
        for _ in 0..12 {
            for i in free.clone() {
                there[i] = v[i] + far * step[i];
            }
            let now = fall(&balance(m, grade, &there, None));
            if now.abs() < 0.3 * first.abs() || (far == 1.0 && now > 0.0) {
                break;
            }
            if now > 0.0 {
                low = far
            } else {
                high = far
            }
            far = (low + high) / 2.0;
        }
        v.copy_from_slice(&there);
    }
    flux.abs()
}

/// Solves for the free nodes, all but the first and last row. Counting to and fro around the pitch keeps neighbours
/// close in number, so the matrix is a narrow band.
fn band(k: &[[f64; 9]], rest: &[f64]) -> Vec<f64> {
    const B: usize = NX + 3;
    let n = rest.len() - 2 * NX;
    let fold = |x: usize| if 2 * x <= NX { 2 * x - (x > 0) as usize } else { 2 * (NX - x) };
    let number = |i: usize| (i / NX - 1) * NX + fold(i % NX);
    let mut a = vec![[0.0f64; B]; n + B]; // the diagonal and what lies right of it
    let mut b = vec![0.0f64; n + B];
    for i in NX..NX + n {
        let (r, x, me) = (i / NX, i % NX, number(i));
        b[me] = rest[i];
        for (j, value) in k[i].iter().enumerate() {
            let row = r + j / 3 - 1;
            if row == 0 || row > n / NX {
                continue;
            }
            let other = number(row * NX + (x + NX + j % 3 - 1) % NX);
            if other >= me {
                a[me][other - me] += value;
            }
        }
    }
    for c in 0..n {
        let line = a[c];
        for i in 1..B {
            let f = line[i] / line[0];
            if f != 0.0 {
                for (x, y) in a[c + i].iter_mut().zip(&line[i..]) {
                    *x -= f * y;
                }
                b[c + i] -= f * b[c];
            }
        }
    }
    for c in (0..n).rev() {
        let sum: f64 = (1..B).map(|i| a[c][i] * b[c + i]).sum();
        b[c] = (b[c] - sum) / a[c][0];
    }
    (0..rest.len()).map(|i| if (NX..NX + n).contains(&i) { b[number(i)] } else { 0.0 }).collect()
}

impl Table {
    /// The table of these teeth. The same teeth of the same steel are solved once in a run: the planted faults ask for them
    /// again and again.
    pub fn of(t: &Teeth, grade: &Grade) -> Arc<Table> {
        type Known = Mutex<HashMap<Vec<u64>, Arc<OnceLock<Arc<Table>>>>>;
        static KNOWN: OnceLock<Known> = OnceLock::new();
        let size = [t.pitch, t.gap, t.rotor, t.stator, t.deep];
        let key = size.into_iter().chain(grade.points().iter().flat_map(|p| [p.0, p.1])).map(f64::to_bits).collect();
        let place = KNOWN.get_or_init(Default::default).lock().unwrap().entry(key).or_default().clone();
        place.get_or_init(|| Arc::new(Table::new(t, grade))).clone()
    }

    /// Solves every position in its own thread, from low to high potential.
    pub fn new(t: &Teeth, grade: &Grade) -> Table {
        let one = |place: usize| {
            let m = mesh(t, place * NX / 2 / (PLACES - 1));
            let mut v = vec![0.0; m.y.len() * NX];
            LEVELS.map(|u| if u == 0.0 { 0.0 } else { solve(&m, grade, &mut v, u) })
        };
        let sides: Vec<[f64; LEVELS.len()]> = std::thread::scope(|s| {
            let run: Vec<_> = (0..PLACES).map(|p| s.spawn(move || one(p))).collect();
            run.into_iter().map(|t| t.join().unwrap()).collect()
        });
        Table::from((0..LEVELS.len()).map(|l| std::array::from_fn(|p| sides[p][l])).collect())
    }

    fn from(flux: Vec<[f64; PLACES]>) -> Table {
        let n = PLACES - 1;
        let wave = |line: &[f64; PLACES], m: usize| {
            let sum: f64 = (0..PLACES)
                .map(|p| {
                    let w = if p == 0 || p == n { 0.5 } else { 1.0 };
                    w * line[p] * (std::f64::consts::PI * (m * p) as f64 / n as f64).cos()
                })
                .sum();
            sum * if m == 0 { 1.0 } else { 2.0 } / n as f64
        };
        let waves: Vec<[f64; WAVES]> = flux.iter().map(|l| std::array::from_fn(|m| wave(l, m))).collect();
        let mut energy = vec![[0.0; WAVES]; flux.len()];
        for l in 1..flux.len() {
            let du = LEVELS[l] - LEVELS[l - 1];
            energy[l] = std::array::from_fn(|m| energy[l - 1][m] + du * (waves[l][m] + waves[l - 1][m]) / 2.0);
        }
        Table { flux, waves, energy }
    }

    fn place(u: f64) -> (usize, f64) {
        let i = LEVELS.partition_point(|l| *l <= u.abs()).clamp(1, LEVELS.len() - 1);
        (i, (u.abs() - LEVELS[i - 1]) / (LEVELS[i] - LEVELS[i - 1]))
    }

    /// Flux per metre and its slope over the potential. `at` is the position in pitches.
    pub fn flux(&self, u: f64, cos: &[f64; WAVES]) -> (f64, f64) {
        let (i, f) = Table::place(u);
        let sum = |w: &[f64; WAVES]| (0..WAVES).map(|m| w[m] * cos[m]).sum::<f64>();
        let (a, b) = (sum(&self.waves[i - 1]), sum(&self.waves[i]));
        ((a + (b - a) * f).copysign(u), (b - a) / (LEVELS[i] - LEVELS[i - 1]))
    }

    /// Co-energy per metre, differentiated by the position in pitches: the force that pulls the teeth.
    pub fn pull(&self, u: f64, at: f64) -> f64 {
        let (i, f) = Table::place(u);
        let du = u.abs() - LEVELS[i - 1];
        (0..WAVES)
            .map(|m| {
                let w = 2.0 * std::f64::consts::PI * m as f64;
                let (a, b) = (self.waves[i - 1][m], self.waves[i][m]);
                let e = self.energy[i - 1][m] + du * (a + (a + (b - a) * f)) / 2.0;
                -e * w * (w * at).sin()
            })
            .sum()
    }

    pub fn cosines(at: f64) -> [f64; WAVES] {
        std::array::from_fn(|m| (2.0 * std::f64::consts::PI * m as f64 * at).cos())
    }
}

#[cfg(test)]
mod tests {
    use super::super::steel::SHEET;
    use super::*;

    const SMALL: Teeth = Teeth { pitch: 1.62e-3, gap: 0.06e-3, rotor: 0.42, stator: 0.42, deep: 0.7e-3 };

    #[test]
    fn flat_faces_give_the_textbook_answer() {
        // teeth as wide as the pitch leave a plain gap: flux = mu0 * pitch / gap * potential
        let flat = Teeth { rotor: 1.1, stator: 1.1, ..SMALL };
        let m = mesh(&flat, 0);
        let mut v = vec![0.0; m.y.len() * NX];
        let got = solve(&m, &Grade::new(&SHEET), &mut v, 20.0);
        let want = MU0 * flat.pitch / flat.gap * 20.0;
        assert!((got / want - 1.0).abs() < 0.03, "{got} {want}");
    }

    #[test]
    fn teeth_carry_what_a_second_calculation_says() {
        // finite differences between two faces of perfect iron, in another program: 13.64 and 5.07 times mu0
        let t = Table::new(&SMALL, &Grade::new(&SHEET));
        let low = t.flux[1].map(|f| f / (MU0 * LEVELS[1]));
        assert!((low[0] / 13.64 - 1.0).abs() < 0.02, "{low:?}");
        assert!((low[PLACES - 1] / 5.07 - 1.0).abs() < 0.02, "{low:?}");
        assert!(low.windows(2).all(|w| w[1] < w[0]), "{low:?}");
    }
}
