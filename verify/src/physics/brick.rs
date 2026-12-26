//! Bending of small parts, by finite elements: a box of bricks, each filled with one material to some share.
//!
//! Brick with eight corners and the extra bending shapes of E. L. Wilson, R. L. Taylor and others (1973), so that thin plates do not come out too stiff. The shapes are made for bricks with square corners, and all bricks here have them.
//! The equations are solved by conjugate gradients, helped by one sweep there and back (symmetric Gauss-Seidel). Lengths in mm, forces in N, stress in MPa.

use std::collections::BTreeMap;

/// Modulus of elasticity in MPa and Poisson number.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Stuff {
    pub e: f64,
    pub nu: f64,
}

#[derive(Clone)]
pub struct Body {
    pub x: Vec<f64>,
    pub y: Vec<f64>,
    pub z: Vec<f64>,
    /// material and share of it in each brick, z fastest, then y, then x. Share 0: nothing there
    pub fill: Vec<(u8, f64)>,
    pub stuff: Vec<Stuff>,
}

type Ke = [[f64; 24]; 24];

const G: f64 = 0.577_350_269_189_625_8;

fn hooke(s: Stuff) -> [[f64; 6]; 6] {
    let l = s.e * s.nu / ((1.0 + s.nu) * (1.0 - 2.0 * s.nu));
    let m = s.e / (2.0 * (1.0 + s.nu));
    let mut d = [[0.0; 6]; 6];
    for i in 0..3 {
        d[i][..3].fill(l);
        d[i][i] += 2.0 * m;
        d[i + 3][i + 3] = m;
    }
    d
}

fn sign(corner: usize) -> [f64; 3] {
    // corner bits: 4 is x, 2 is y, 1 is z
    [4, 2, 1].map(|b| if corner & b == 0 { -1.0 } else { 1.0 })
}

/// Strain from the 24 moves of the corners and the 9 extra shapes 1 - s2, at a point of the brick from -1 to 1.
fn strain(p: [f64; 3], h: [f64; 3]) -> [[f64; 33]; 6] {
    let mut b = [[0.0; 33]; 6];
    let mut put = |n: usize, g: [f64; 3]| {
        for a in 0..3 {
            b[a][n + a] = g[a];
        }
        // shear xy, yz, zx
        for (row, (u, v)) in [(3, (0, 1)), (4, (1, 2)), (5, (2, 0))] {
            b[row][n + u] = g[v];
            b[row][n + v] = g[u];
        }
    };
    for c in 0..8 {
        let s = sign(c);
        let f = |a: usize| 1.0 + s[a] * p[a];
        put(3 * c, [s[0] * f(1) * f(2) / 4.0 / h[0], f(0) * s[1] * f(2) / 4.0 / h[1], f(0) * f(1) * s[2] / 4.0 / h[2]]);
    }
    for a in 0..3 {
        let mut g = [0.0; 3];
        g[a] = -2.0 * p[a] * 2.0 / h[a];
        put(24 + 3 * a, g);
    }
    b
}

/// Stiffness of a brick, and how the extra shapes follow the corners.
fn brick(h: [f64; 3], s: Stuff) -> (Ke, [[f64; 24]; 9]) {
    let d = hooke(s);
    let mut k = [[0.0; 33]; 33];
    for q in 0..8 {
        let b = strain(sign(q).map(|v| v * G), h);
        let mut db = [[0.0; 33]; 6];
        for i in 0..6 {
            for n in 0..33 {
                db[i][n] = (0..6).map(|j| d[i][j] * b[j][n]).sum();
            }
        }
        let v = h[0] * h[1] * h[2] / 8.0;
        for a in 0..33 {
            for c in 0..33 {
                k[a][c] += v * (0..6).map(|i| b[i][a] * db[i][c]).sum::<f64>();
            }
        }
    }
    // take the extra shapes out: they carry no outer force
    let mut follow = [[0.0; 24]; 9];
    for p in (24..33).rev() {
        for a in 0..p {
            let q = k[a][p] / k[p][p];
            for c in 0..p {
                k[a][c] -= q * k[p][c];
            }
        }
    }
    for p in 24..33 {
        for c in 0..24 {
            let before: f64 = (24..p).map(|o| k[p][o] * follow[o - 24][c]).sum();
            follow[p - 24][c] = -(k[p][c] + before) / k[p][p];
        }
    }
    let mut out = [[0.0; 24]; 24];
    for a in 0..24 {
        out[a].copy_from_slice(&k[a][..24]);
    }
    (out, follow)
}

pub struct Moves {
    pub u: Vec<[f64; 3]>,
    pub rounds: usize,
    /// what is left over, as a share of the load
    pub rest: f64,
}

impl Body {
    pub fn new(x: Vec<f64>, y: Vec<f64>, z: Vec<f64>, stuff: Vec<Stuff>) -> Body {
        let n = (x.len() - 1) * (y.len() - 1) * (z.len() - 1);
        Body { x, y, z, fill: vec![(0, 0.0); n], stuff }
    }

    pub fn node(&self, i: usize, j: usize, k: usize) -> usize {
        (i * self.y.len() + j) * self.z.len() + k
    }

    pub fn cell(&self, i: usize, j: usize, k: usize) -> usize {
        (i * (self.y.len() - 1) + j) * (self.z.len() - 1) + k
    }

    pub fn place(&self, node: usize) -> [f64; 3] {
        let (nz, ny) = (self.z.len(), self.y.len());
        [self.x[node / nz / ny], self.y[node / nz % ny], self.z[node % nz]]
    }

    fn cells(&self) -> impl Iterator<Item = (usize, usize, usize)> + '_ {
        let (a, b, c) = (self.x.len() - 1, self.y.len() - 1, self.z.len() - 1);
        (0..a).flat_map(move |i| (0..b).flat_map(move |j| (0..c).map(move |k| (i, j, k))))
    }

    /// Fills by a rule on places: which material lies at x, y in the layer k. The share comes from 6 x 6 places in each brick.
    pub fn pour(&mut self, rule: impl Fn(f64, f64, usize) -> Option<u8>) {
        const N: usize = 6;
        let all: Vec<_> = self.cells().collect();
        for (i, j, k) in all {
            let mut seen: BTreeMap<u8, usize> = BTreeMap::new();
            for a in 0..N {
                for b in 0..N {
                    let at = |g: &[f64], i: usize, a: usize| g[i] + (g[i + 1] - g[i]) * (a as f64 + 0.5) / N as f64;
                    if let Some(m) = rule(at(&self.x, i, a), at(&self.y, j, b), k) {
                        *seen.entry(m).or_default() += 1;
                    }
                }
            }
            let c = self.cell(i, j, k);
            self.fill[c] =
                seen.into_iter().max_by_key(|(_, n)| *n).map_or((0, 0.0), |(m, n)| (m, n as f64 / (N * N) as f64))
        }
    }

    fn size(&self, i: usize, j: usize, k: usize) -> [f64; 3] {
        [self.x[i + 1] - self.x[i], self.y[j + 1] - self.y[j], self.z[k + 1] - self.z[k]]
    }

    fn corners(&self, i: usize, j: usize, k: usize) -> [usize; 8] {
        std::array::from_fn(|c| self.node(i + (c >> 2), j + (c >> 1 & 1), k + (c & 1)))
    }

    /// Moves of all corners under forces. `held` says which directions of a corner cannot move.
    pub fn solve(&self, force: &[[f64; 3]], held: impl Fn(usize) -> [bool; 3], limit: f64) -> Moves {
        let n = force.len();
        let (ny, nz) = (self.y.len(), self.z.len());
        // each corner has up to 27 neighbours: 3 x 3 numbers for each
        let mut near = vec![[[0.0f64; 9]; 27]; n];
        let mut kinds: BTreeMap<(u8, [u64; 3]), Ke> = BTreeMap::new();
        for (i, j, k) in self.cells() {
            let (m, share) = self.fill[self.cell(i, j, k)];
            if share <= 0.0 {
                continue;
            }
            let h = self.size(i, j, k);
            let ke = kinds.entry((m, h.map(f64::to_bits))).or_insert_with(|| brick(h, self.stuff[usize::from(m)]).0);
            let at = self.corners(i, j, k);
            for a in 0..8 {
                for b in 0..8 {
                    let step = |bit: usize| 1 + (b >> bit & 1) - (a >> bit & 1);
                    let slot = &mut near[at[a]][(step(2) * 3 + step(1)) * 3 + step(0)];
                    for p in 0..3 {
                        for q in 0..3 {
                            slot[3 * p + q] += share * ke[3 * a + p][3 * b + q];
                        }
                    }
                }
            }
        }
        let jump: Vec<isize> =
            (0..27).map(|s: isize| ((s / 9 - 1) * ny as isize + (s / 3 % 3 - 1)) * nz as isize + (s % 3 - 1)).collect();
        let fixed: Vec<[bool; 3]> = (0..n)
            .map(|i| {
                let h = held(i);
                std::array::from_fn(|a| h[a] || near[i][13][4 * a] <= 0.0)
            })
            .collect();
        // held directions leave the equations
        for i in 0..n {
            for s in 0..27 {
                let o = i as isize + jump[s];
                if near[i][s].iter().all(|v| *v == 0.0) || o < 0 || o as usize >= n {
                    continue;
                }
                for p in 0..3 {
                    for q in 0..3 {
                        if fixed[i][p] || fixed[o as usize][q] {
                            near[i][s][3 * p + q] = f64::from(u8::from(s == 13 && p == q));
                        }
                    }
                }
            }
        }
        // only the neighbours that count
        let mut first = vec![0usize; n + 1];
        let mut who: Vec<usize> = vec![];
        let mut k: Vec<[f64; 9]> = vec![];
        let mut mid = vec![0usize; n];
        for i in 0..n {
            for s in 0..27 {
                if s == 13 || near[i][s].iter().any(|v| *v != 0.0) {
                    if s == 13 {
                        mid[i] = who.len();
                        for p in 0..3 {
                            if near[i][s][4 * p] == 0.0 {
                                near[i][s][4 * p] = 1.0;
                            }
                        }
                    }
                    who.push((i as isize + jump[s]) as usize);
                    k.push(near[i][s]);
                }
            }
            first[i + 1] = who.len();
        }
        drop(near);
        let inv: Vec<[f64; 9]> = mid.iter().map(|m| turned(&k[*m])).collect();
        let mul = |m: &[f64; 9], v: &[f64; 3]| -> [f64; 3] {
            std::array::from_fn(|p| m[3 * p] * v[0] + m[3 * p + 1] * v[1] + m[3 * p + 2] * v[2])
        };
        let times = |v: &[[f64; 3]], out: &mut [[f64; 3]]| {
            for i in 0..n {
                let mut s = [0.0; 3];
                for e in first[i]..first[i + 1] {
                    let a = mul(&k[e], &v[who[e]]);
                    (0..3).for_each(|p| s[p] += a[p]);
                }
                out[i] = s;
            }
        };
        // one sweep there and back: (D + L) D^-1 (D + U) z = r
        let sweep = |r: &[[f64; 3]], z: &mut [[f64; 3]]| {
            for i in 0..n {
                let mut s = r[i];
                for e in first[i]..mid[i] {
                    let a = mul(&k[e], &z[who[e]]);
                    (0..3).for_each(|p| s[p] -= a[p]);
                }
                z[i] = mul(&inv[i], &s);
            }
            for i in (0..n).rev() {
                let mut s = [0.0; 3];
                for e in mid[i] + 1..first[i + 1] {
                    let a = mul(&k[e], &z[who[e]]);
                    (0..3).for_each(|p| s[p] += a[p]);
                }
                let a = mul(&inv[i], &s);
                (0..3).for_each(|p| z[i][p] -= a[p]);
            }
        };
        let dot = |a: &[[f64; 3]], b: &[[f64; 3]]| -> f64 {
            a.iter().zip(b).map(|(p, q)| p[0] * q[0] + p[1] * q[1] + p[2] * q[2]).sum()
        };
        let mut u = vec![[0.0; 3]; n];
        let mut r: Vec<[f64; 3]> =
            (0..n).map(|i| std::array::from_fn(|p| if fixed[i][p] { 0.0 } else { force[i][p] })).collect();
        let whole = dot(&r, &r).sqrt();
        let (mut z, mut ad) = (vec![[0.0; 3]; n], vec![[0.0; 3]; n]);
        sweep(&r, &mut z);
        let mut d = z.clone();
        let mut rz = dot(&r, &z);
        let mut rounds = 0;
        while rounds < 6000 && dot(&r, &r).sqrt() > limit * whole {
            times(&d, &mut ad);
            let a = rz / dot(&d, &ad);
            for i in 0..n {
                for p in 0..3 {
                    u[i][p] += a * d[i][p];
                    r[i][p] -= a * ad[i][p];
                }
            }
            sweep(&r, &mut z);
            let new = dot(&r, &z);
            for i in 0..n {
                for p in 0..3 {
                    d[i][p] = z[i][p] + new / rz * d[i][p];
                }
            }
            rz = new;
            rounds += 1;
        }
        Moves { rest: dot(&r, &r).sqrt() / whole, u, rounds }
    }

    /// The forces that take the place of warming by 1 K. `grow`: growth of each material along x, y and z, in 1/K.
    pub fn warmth(&self, grow: &[[f64; 3]]) -> Vec<[f64; 3]> {
        let mut f = vec![[0.0; 3]; self.x.len() * self.y.len() * self.z.len()];
        for (i, j, k) in self.cells() {
            let (m, share) = self.fill[self.cell(i, j, k)];
            if share <= 0.0 {
                continue;
            }
            let (h, d, a) = (self.size(i, j, k), hooke(self.stuff[usize::from(m)]), grow[usize::from(m)]);
            // the strain is the same all over the brick, so its middle speaks for the whole
            let b = strain([0.0; 3], h);
            let v = h[0] * h[1] * h[2] * share;
            for (c, n) in self.corners(i, j, k).into_iter().enumerate() {
                for p in 0..3 {
                    f[n][p] +=
                        v * (0..3).map(|r| b[r][3 * c + p] * (0..3).map(|q| d[r][q] * a[q]).sum::<f64>()).sum::<f64>();
                }
            }
        }
        f
    }

    /// Stress in a brick at a height from -1 (its lower side) to 1: xx, yy, zz, xy, yz, zx.
    pub fn stress(&self, m: &Moves, (i, j, k): (usize, usize, usize), height: f64) -> [f64; 6] {
        let h = self.size(i, j, k);
        let s = self.stuff[usize::from(self.fill[self.cell(i, j, k)].0)];
        let follow = brick(h, s).1;
        let at = self.corners(i, j, k);
        let u: Vec<f64> = at.iter().flat_map(|n| m.u[*n]).collect();
        let b = strain([0.0, 0.0, height], h);
        let extra: Vec<f64> = follow.iter().map(|f| f.iter().zip(&u).map(|(a, b)| a * b).sum()).collect();
        let e: Vec<f64> = b.iter().map(|b| b.iter().zip(u.iter().chain(&extra)).map(|(a, b)| a * b).sum()).collect();
        let d = hooke(s);
        std::array::from_fn(|i| (0..6).map(|k| d[i][k] * e[k]).sum())
    }
}

/// The comparison stress of von Mises.
pub fn mises(s: [f64; 6]) -> f64 {
    let [a, b, c, d, e, f] = s;
    (((a - b).powi(2) + (b - c).powi(2) + (c - a).powi(2)) / 2.0 + 3.0 * (d * d + e * e + f * f)).sqrt()
}

fn turned(m: &[f64; 9]) -> [f64; 9] {
    let c = |a: usize, b: usize, p: usize, q: usize| m[a] * m[b] - m[p] * m[q];
    let d = m[0] * c(4, 8, 5, 7) - m[1] * c(3, 8, 5, 6) + m[2] * c(3, 7, 4, 6);
    [
        c(4, 8, 5, 7),
        c(2, 7, 1, 8),
        c(1, 5, 2, 4),
        c(5, 6, 3, 8),
        c(0, 8, 2, 6),
        c(2, 3, 0, 5),
        c(3, 7, 4, 6),
        c(1, 6, 0, 7),
        c(0, 4, 1, 3),
    ]
    .map(|v| v / d)
}

pub fn steps(from: f64, to: f64, n: usize) -> Vec<f64> {
    (0..=n).map(|i| from + (to - from) * i as f64 / n as f64).collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    const STEEL: Stuff = Stuff { e: 210_000.0, nu: 0.3 };

    /// A bar that is held at one end and pushed at the other: w = F l3 / 3 E I, and the share of the shear.
    #[test]
    fn bar() {
        let (l, b, h, f) = (40.0, 4.0, 2.0, 10.0);
        let mut body =
            Body::new(steps(0.0, l, 20), steps(0.0, b, 2), steps(0.0, h, 2), vec![Stuff { nu: 0.0, ..STEEL }]);
        body.pour(|_, _, _| Some(0));
        let n = body.x.len() * body.y.len() * body.z.len();
        let end: Vec<usize> = (0..n).filter(|i| body.place(*i)[0] == l).collect();
        let mut force = vec![[0.0; 3]; n];
        end.iter().for_each(|i| force[*i][2] = f / end.len() as f64);
        let m = body.solve(&force, |i| [body.place(i)[0] == 0.0; 3], 1e-9);
        let i = b * h * h * h / 12.0;
        let want = f * l * l * l / (3.0 * STEEL.e * i) + 1.2 * f * l / (STEEL.e / 2.0 * b * h);
        let w = m.u[end[0]][2];
        assert!((w / want - 1.0).abs() < 0.005, "{w} {want}");
        // stress at the held end: M h / 2 I, in the middle of the first brick
        let s = body.stress(&m, (0, 0, 1), 1.0)[0];
        let want = -f * (l - 1.0) * h / 2.0 / i;
        assert!((s / want - 1.0).abs() < 0.03, "{s} {want}");
    }

    /// Two strips of different metals, joined flat, bend when they get warm. S. Timoshenko, Analysis of Bi-Metal Thermostats (1925):
    /// for equal thickness and stiffness 1 / R = 3 (a2 - a1) dT / 2 h.
    #[test]
    fn two_metals() {
        let (l, h) = (30.0, 1.0);
        let one = Stuff { e: 100_000.0, nu: 0.0 };
        let mut body = Body::new(steps(0.0, l, 30), steps(0.0, 1.0, 1), steps(0.0, h, 4), vec![one, one]);
        body.pour(|_, _, k| Some(if k < 2 { 0 } else { 1 }));
        let f = body.warmth(&[[10e-6; 3], [20e-6; 3]]);
        let m = body.solve(
            &f,
            |i| {
                let [x, y, z] = body.place(i);
                [x == 0.0, y == 0.0, x == 0.0 && z == 0.0]
            },
            1e-9,
        );
        let want = 1.5 * 10e-6 / h * l * l / 2.0;
        let w = -m.u[body.node(30, 0, 0)][2];
        assert!((w / want - 1.0).abs() < 0.01, "{w:e} {want:e}");
    }

    /// Round plate, held all round, pushed on a small circle c in the middle. S. Timoshenko, Theory of Plates and Shells, article 16 to 19:
    /// w = P / (64 pi D) (4 a2 - 4 c2 ln(a/c) - 3 c2). A plate of 1 mm on 16 mm also gives way in shear, by about P / (4 pi k G t) x 2 ln(a/c) and a little.
    #[test]
    fn round_plate() {
        let (a, c, t, p) = (8.0, 1.5, 0.5, 40.0);
        let mut body = Body::new(steps(0.0, 9.0, 36), steps(-9.0, 9.0, 72), steps(0.0, t, 2), vec![STEEL]);
        body.pour(|_, _, _| Some(0));
        let n = body.x.len() * body.y.len() * body.z.len();
        let mut force = vec![[0.0; 3]; n];
        let mut sum = 0.0;
        for (i, f) in force.iter_mut().enumerate() {
            let [x, y, z] = body.place(i);
            if z == t && x.hypot(y) <= c {
                f[2] = if x == 0.0 { 0.5 } else { 1.0 };
                sum += f[2];
            }
        }
        force.iter_mut().for_each(|f| f[2] *= -p / 2.0 / sum); // half of the plate
        let m = body.solve(
            &force,
            |i| {
                let [x, y, _] = body.place(i);
                if x.hypot(y) >= a { [true; 3] } else { [x == 0.0, false, false] }
            },
            1e-7,
        );
        let d = STEEL.e * t.powi(3) / 12.0 / (1.0 - 0.09);
        let l = (a / c).ln();
        let bend = p / (64.0 * std::f64::consts::PI * d) * (4.0 * a * a - 4.0 * c * c * l - 3.0 * c * c);
        let shear = p / (4.0 * std::f64::consts::PI * 5.0 / 6.0 * STEEL.e / 2.6 * t) * (1.0 + 2.0 * l);
        let w = -m.u[body.node(0, 36, 0)][2];
        assert!((w / (bend + shear) - 1.0).abs() < 0.03, "{w} {bend} {shear} after {} rounds", m.rounds);
    }
}
