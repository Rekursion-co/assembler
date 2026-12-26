//! Beams, springs and masses in space: how far a machine frame gives way, and how it vibrates.
//!
//! Every node has six freedoms, three ways and three turns. Units: metre, newton, kilogram, second.

pub type P3 = [f64; 3];

/// Cross-section of a straight beam. `y` and `z` are its own directions across, `z` is the one named by `up`.
#[derive(Clone, Copy, Debug)]
pub struct Section {
    pub ea: f64,  // N, along
    pub gay: f64, // N, shear in y
    pub gaz: f64,
    pub gj: f64,  // Nm2, twist
    pub eiy: f64, // Nm2, bending round y: moves in z
    pub eiz: f64,
    pub kg: f64, // for one metre
}

/// E, G in N/m2 and density in kg/m3.
pub type Metal = (f64, f64, f64);
pub const STEEL: Metal = (210e9, 81e9, 7850.0);
pub const ALUMINIUM: Metal = (70e9, 26e9, 2700.0);
pub const MINERAL: Metal = (30e9, 12.5e9, 2300.0);
pub const CARBIDE: Metal = (600e9, 250e9, 14500.0);

impl Section {
    /// Flat bar: `wide` in y, `high` in z.
    pub fn bar(m: Metal, wide: f64, high: f64) -> Section {
        let (a, b) = (wide.max(high), wide.min(high));
        let j = a * b.powi(3) / 3.0 * (1.0 - 0.63 * b / a);
        let area = wide * high;
        Section {
            ea: m.0 * area,
            gay: m.1 * area / 1.2,
            gaz: m.1 * area / 1.2,
            gj: m.1 * j,
            eiy: m.0 * wide * high.powi(3) / 12.0,
            eiz: m.0 * high * wide.powi(3) / 12.0,
            kg: m.2 * area,
        }
    }

    pub fn round(m: Metal, d: f64, inner: f64) -> Section {
        let area = std::f64::consts::PI / 4.0 * (d * d - inner * inner);
        let i = std::f64::consts::PI / 64.0 * (d.powi(4) - inner.powi(4));
        Section {
            ea: m.0 * area,
            gay: m.1 * area * 0.85,
            gaz: m.1 * area * 0.85,
            gj: 2.0 * m.1 * i,
            eiy: m.0 * i,
            eiz: m.0 * i,
            kg: m.2 * area,
        }
    }

    /// Two sections that bend together round the same axis, such as a tube and its filling.
    pub fn with(self, o: Section) -> Section {
        Section {
            ea: self.ea + o.ea,
            gay: self.gay + o.gay,
            gaz: self.gaz + o.gaz,
            gj: self.gj + o.gj,
            eiy: self.eiy + o.eiy,
            eiz: self.eiz + o.eiz,
            kg: self.kg + o.kg,
        }
    }

    /// Square or flat tube with walls of `t`.
    pub fn tube(m: Metal, wide: f64, high: f64, t: f64) -> Section {
        let (o, i) = (Section::bar(m, wide, high), Section::bar(m, wide - 2.0 * t, high - 2.0 * t));
        let (w, h) = (wide - t, high - t);
        Section {
            ea: o.ea - i.ea,
            gay: m.1 * 2.0 * w * t,
            gaz: m.1 * 2.0 * h * t,
            gj: m.1 * 2.0 * t * (w * h).powi(2) / (w + h),
            eiy: o.eiy - i.eiy,
            eiz: o.eiz - i.eiz,
            kg: o.kg - i.kg,
        }
    }
}

pub struct Grid {
    pub at: Vec<P3>,
    /// Name for the springs and beams that are added next. `gives` says how much each name gives way.
    pub tag: &'static str,
    parts: Vec<(&'static str, Vec<usize>, Vec<f64>)>,
    k: Vec<f64>,
    m: Vec<f64>,
    n: usize,
}

/// Displacement of a point that hangs rigidly on a node, from the six freedoms of the node.
fn arm(node: P3, p: P3) -> [[f64; 6]; 6] {
    let r: P3 = std::array::from_fn(|i| p[i] - node[i]);
    let mut t = [[0.0; 6]; 6];
    (0..6).for_each(|i| t[i][i] = 1.0);
    (t[0][4], t[0][5]) = (r[2], -r[1]);
    (t[1][3], t[1][5]) = (-r[2], r[0]);
    (t[2][3], t[2][4]) = (r[1], -r[0]);
    t
}

impl Grid {
    pub fn new(at: Vec<P3>) -> Grid {
        let n = 6 * at.len();
        Grid { at, tag: "", parts: vec![], k: vec![0.0; n * n], m: vec![0.0; n * n], n }
    }

    /// Spring between two nodes, or between a node and the ground, that acts at the place p along x, y, z and round them.
    pub fn spring(&mut self, a: Option<usize>, b: usize, p: P3, k: [f64; 6]) {
        let mut line: Vec<(usize, [[f64; 6]; 6], f64)> = vec![(b, arm(self.at[b], p), 1.0)];
        if let Some(a) = a {
            line.push((a, arm(self.at[a], p), -1.0));
        }
        let of: Vec<usize> = line.iter().flat_map(|l| (0..6).map(|i| 6 * l.0 + i)).collect();
        let mut block = vec![0.0; of.len() * of.len()];
        for (a, (_, t, s)) in line.iter().enumerate() {
            for (b, (_, u, r)) in line.iter().enumerate() {
                for i in 0..6 {
                    for j in 0..6 {
                        let v: f64 = (0..6).map(|q| t[q][i] * k[q] * u[q][j]).sum();
                        block[(6 * a + i) * of.len() + 6 * b + j] = s * r * v;
                    }
                }
            }
        }
        self.add(of, block);
    }

    fn add(&mut self, of: Vec<usize>, block: Vec<f64>) {
        for (i, a) in of.iter().enumerate() {
            for (j, b) in of.iter().enumerate() {
                self.k[a * self.n + b] += block[i * of.len() + j];
            }
        }
        self.parts.push((self.tag, of, block));
    }

    /// Share of each name in the work that a load does, largest first.
    pub fn shares(&self, u: &[f64]) -> Vec<(&'static str, f64)> {
        let mut out: Vec<(&'static str, f64)> = vec![];
        for (tag, of, block) in &self.parts {
            let e: f64 = (0..of.len() * of.len()).map(|q| u[of[q / of.len()]] * block[q] * u[of[q % of.len()]]).sum();
            match out.iter_mut().find(|o| o.0 == *tag) {
                Some(o) => o.1 += e,
                None => out.push((tag, e)),
            }
        }
        let all: f64 = out.iter().map(|o| o.1).sum();
        out.iter_mut().for_each(|o| o.1 /= all);
        out.sort_by(|a, b| b.1.total_cmp(&a.1));
        out
    }

    /// Ties two nodes together.
    pub fn rigid(&mut self, a: usize, b: usize) {
        let p = std::array::from_fn(|i| (self.at[a][i] + self.at[b][i]) / 2.0);
        self.spring(Some(a), b, p, [1e11, 1e11, 1e11, 1e8, 1e8, 1e8]);
    }

    /// Mass with the size of a box, held rigidly by a node.
    pub fn mass(&mut self, a: usize, p: P3, kg: f64, size: P3) {
        let t = arm(self.at[a], p);
        let q = |i: usize, j: usize| kg / 12.0 * (size[i] * size[i] + size[j] * size[j]) + kg * 1e-6;
        let own = [kg, kg, kg, q(1, 2), q(0, 2), q(0, 1)];
        for i in 0..6 {
            for j in 0..6 {
                let v: f64 = (0..6).map(|k| t[k][i] * own[k] * t[k][j]).sum();
                self.m[(6 * a + i) * self.n + 6 * a + j] += v;
            }
        }
    }

    /// Beam with shear. up: direction of its own z. Half of its mass goes to each end.
    pub fn beam(&mut self, a: usize, b: usize, s: &Section, up: P3) {
        let d: P3 = std::array::from_fn(|i| self.at[b][i] - self.at[a][i]);
        let long = d.iter().map(|v| v * v).sum::<f64>().sqrt();
        let x = d.map(|v| v / long);
        let cross = |a: P3, b: P3| [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
        let y = cross(up, x);
        let size = y.iter().map(|v| v * v).sum::<f64>().sqrt();
        let y = y.map(|v| v / size);
        let r = [x, y, cross(x, y)];
        let mut k = [[0.0f64; 12]; 12];
        let mut set = |i: usize, j: usize, v: f64| {
            k[i][j] = v;
            k[j][i] = v;
        };
        for (q, v) in [(0, s.ea / long), (3, s.gj / long)] {
            set(q, q, v);
            set(q + 6, q + 6, v);
            set(q, q + 6, -v);
        }
        // moves in y and turns round z, moves in z and turns round y with the other sign
        for (w, t, ei, ga, sign) in [(1, 5, s.eiz, s.gay, 1.0), (2, 4, s.eiy, s.gaz, -1.0)] {
            let f = 12.0 * ei / (ga * long * long);
            let c = ei / (long.powi(3) * (1.0 + f));
            set(w, w, 12.0 * c);
            set(w + 6, w + 6, 12.0 * c);
            set(w, w + 6, -12.0 * c);
            set(t, t, (4.0 + f) * c * long * long);
            set(t + 6, t + 6, (4.0 + f) * c * long * long);
            set(t, t + 6, (2.0 - f) * c * long * long);
            set(w, t, sign * 6.0 * c * long);
            set(w, t + 6, sign * 6.0 * c * long);
            set(w + 6, t, -sign * 6.0 * c * long);
            set(w + 6, t + 6, -sign * 6.0 * c * long);
        }
        let of: Vec<usize> = (0..12).map(|i| 6 * if i < 6 { a } else { b } + i % 6).collect();
        let mut block = vec![0.0; 144];
        for i in 0..12 {
            for j in 0..12 {
                // blocks of three turn with the beam
                let (bi, bj) = (i / 3 * 3, j / 3 * 3);
                let v: f64 = (0..3)
                    .flat_map(|p| (0..3).map(move |q| (p, q)))
                    .map(|(p, q)| r[p][i % 3] * k[bi + p][bj + q] * r[q][j % 3])
                    .sum();
                block[12 * i + j] = v;
            }
        }
        self.add(of, block);
        let half = s.kg * long / 2.0;
        let thick = (s.kg / 5000.0).sqrt();
        let size = std::array::from_fn(|i| thick + x[i].abs() * long / 2.0);
        self.mass(a, self.at[a], half, size);
        self.mass(b, self.at[b], half, size);
    }

    /// Force along x, y or z at a point that hangs on a node.
    pub fn load(&self, node: usize, p: P3, way: usize, newton: f64, f: &mut [f64]) {
        let t = arm(self.at[node], p);
        (0..6).for_each(|i| f[6 * node + i] += t[way][i] * newton);
    }

    /// Forces of all masses while the ground speeds up along x, y or z with 1 m/s2.
    pub fn shaken(&self, way: usize) -> Vec<f64> {
        let steady = |j: usize| if j % 6 == way { -1.0 } else { 0.0 };
        (0..self.n).map(|i| (0..self.n).map(|j| self.m[i * self.n + j] * steady(j)).sum()).collect()
    }

    /// How a shape moves a point that hangs on a node.
    pub fn moves(&self, node: usize, p: P3, u: &[f64]) -> P3 {
        let t = arm(self.at[node], p);
        std::array::from_fn(|w| (0..6).map(|i| t[w][i] * u[6 * node + i]).sum())
    }

    /// Displacements under a load.
    pub fn solve(&self, f: &[f64]) -> Vec<f64> {
        let l = cholesky(&self.k, self.n);
        let mut u = f.to_vec();
        down(&l, self.n, &mut u);
        up(&l, self.n, &mut u);
        u
    }

    pub fn size(&self) -> usize {
        self.n
    }

    /// Natural vibrations: circular frequency, and shape for a modal mass of one, slowest first.
    pub fn modes(&self) -> Vec<(f64, Vec<f64>)> {
        let n = self.n;
        let l = cholesky(&self.m, n);
        // A = L^-1 K L^-T, column by column
        let mut a = self.k.clone();
        for _ in 0..2 {
            for r in 0..n {
                let mut v = a[r * n..(r + 1) * n].to_vec();
                down(&l, n, &mut v);
                a[r * n..(r + 1) * n].copy_from_slice(&v);
            }
            for i in 0..n {
                for j in 0..i {
                    a.swap(i * n + j, j * n + i);
                }
            }
        }
        let (w, v) = eigen(a, n);
        let mut out: Vec<(f64, Vec<f64>)> = (0..n)
            .map(|c| {
                let mut s: Vec<f64> = (0..n).map(|r| v[r * n + c]).collect();
                up(&l, n, &mut s);
                (w[c].max(0.0).sqrt(), s)
            })
            .collect();
        out.sort_by(|a, b| a.0.total_cmp(&b.0));
        out
    }
}

/// Lower triangle L with L L^T = a.
fn cholesky(a: &[f64], n: usize) -> Vec<f64> {
    let mut l = a.to_vec();
    for j in 0..n {
        let d = l[j * n + j] - (0..j).map(|k| l[j * n + k] * l[j * n + k]).sum::<f64>();
        assert!(d > 0.0, "a node of the frame hangs on nothing: freedom {} of node {}", j % 6, j / 6);
        let d = d.sqrt();
        l[j * n + j] = d;
        for i in j + 1..n {
            let (upper, lower) = l.split_at_mut(i * n);
            let s: f64 = lower[..j].iter().zip(&upper[j * n..j * n + j]).map(|(x, y)| x * y).sum();
            lower[j] = (lower[j] - s) / d;
        }
    }
    l
}

fn down(l: &[f64], n: usize, v: &mut [f64]) {
    for i in 0..n {
        let s: f64 = l[i * n..i * n + i].iter().zip(&v[..i]).map(|(x, y)| x * y).sum();
        v[i] = (v[i] - s) / l[i * n + i];
    }
}

fn up(l: &[f64], n: usize, v: &mut [f64]) {
    for i in (0..n).rev() {
        v[i] /= l[i * n + i];
        let x = v[i];
        v[..i].iter_mut().zip(&l[i * n..]).for_each(|(v, l)| *v -= l * x);
    }
}

/// Eigenvalues and vectors (as columns) of a symmetric matrix: first to three diagonals with mirrors, then with turns.
#[allow(clippy::needless_range_loop)] // rows and columns by number, as in the textbook
fn eigen(mut v: Vec<f64>, n: usize) -> (Vec<f64>, Vec<f64>) {
    let (mut d, mut e) = (vec![0.0; n], vec![0.0; n]);
    let at = |i: usize, j: usize| i * n + j;
    d.copy_from_slice(&v[(n - 1) * n..]);
    for i in (1..n).rev() {
        let scale: f64 = d[..i].iter().map(|x| x.abs()).sum();
        let mut h = 0.0;
        if scale == 0.0 {
            e[i] = d[i - 1];
            for j in 0..i {
                d[j] = v[at(i - 1, j)];
                v[at(i, j)] = 0.0;
                v[at(j, i)] = 0.0;
            }
        } else {
            for x in d[..i].iter_mut() {
                *x /= scale;
                h += *x * *x;
            }
            let f = d[i - 1];
            let g = if f > 0.0 { -f64::sqrt(h) } else { f64::sqrt(h) };
            e[i] = scale * g;
            h -= f * g;
            d[i - 1] = f - g;
            e[..i].fill(0.0);
            for j in 0..i {
                let f = d[j];
                v[at(j, i)] = f;
                let mut g = e[j] + v[at(j, j)] * f;
                for k in j + 1..i {
                    g += v[at(k, j)] * d[k];
                    e[k] += v[at(k, j)] * f;
                }
                e[j] = g;
            }
            let mut f = 0.0;
            for j in 0..i {
                e[j] /= h;
                f += e[j] * d[j];
            }
            let hh = f / (h + h);
            for j in 0..i {
                e[j] -= hh * d[j];
            }
            for j in 0..i {
                let (f, g) = (d[j], e[j]);
                for k in j..i {
                    v[at(k, j)] -= f * e[k] + g * d[k];
                }
                d[j] = v[at(i - 1, j)];
                v[at(i, j)] = 0.0;
            }
        }
        d[i] = h;
    }
    for i in 0..n - 1 {
        v[at(n - 1, i)] = v[at(i, i)];
        v[at(i, i)] = 1.0;
        let h = d[i + 1];
        if h != 0.0 {
            for k in 0..=i {
                d[k] = v[at(k, i + 1)] / h;
            }
            for j in 0..=i {
                let g: f64 = (0..=i).map(|k| v[at(k, i + 1)] * v[at(k, j)]).sum();
                for k in 0..=i {
                    v[at(k, j)] -= g * d[k];
                }
            }
        }
        for k in 0..=i {
            v[at(k, i + 1)] = 0.0;
        }
    }
    for j in 0..n {
        d[j] = v[at(n - 1, j)];
        v[at(n - 1, j)] = 0.0;
    }
    v[at(n - 1, n - 1)] = 1.0;
    // the three diagonals
    e.rotate_left(1);
    e[n - 1] = 0.0;
    let (mut f, mut most) = (0.0, 0.0f64);
    for l in 0..n {
        most = most.max(d[l].abs() + e[l].abs());
        let mut m = l;
        while m < n - 1 && e[m].abs() > f64::EPSILON * most {
            m += 1;
        }
        if m > l {
            for _ in 0..200 {
                let g = d[l];
                let p = (d[l + 1] - g) / (2.0 * e[l]);
                let r = if p < 0.0 { -p.hypot(1.0) } else { p.hypot(1.0) };
                d[l] = e[l] / (p + r);
                d[l + 1] = e[l] * (p + r);
                let dl1 = d[l + 1];
                let h = g - d[l];
                d[l + 2..].iter_mut().for_each(|x| *x -= h);
                f += h;
                let mut p = d[m];
                let (mut c, mut c2, mut c3) = (1.0, 1.0, 1.0);
                let el1 = e[l + 1];
                let (mut s, mut s2) = (0.0, 0.0);
                for i in (l..m).rev() {
                    c3 = c2;
                    c2 = c;
                    s2 = s;
                    let g = c * e[i];
                    let h = c * p;
                    let r = p.hypot(e[i]);
                    e[i + 1] = s * r;
                    s = e[i] / r;
                    c = p / r;
                    p = c * d[i] - s * g;
                    d[i + 1] = h + s * (c * g + s * d[i]);
                    for k in 0..n {
                        let h = v[at(k, i + 1)];
                        v[at(k, i + 1)] = s * v[at(k, i)] + c * h;
                        v[at(k, i)] = c * v[at(k, i)] - s * h;
                    }
                }
                let p = -s * s2 * c3 * el1 * e[l] / dl1;
                e[l] = s * p;
                d[l] = c * p;
                if e[l].abs() <= f64::EPSILON * most {
                    break;
                }
            }
        }
        d[l] += f;
        e[l] = 0.0;
    }
    (d, v)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn cantilever(parts: usize, s: &Section, long: f64) -> Grid {
        let mut g = Grid::new((0..=parts).map(|i| [long * i as f64 / parts as f64, 0.0, 0.0]).collect());
        g.spring(None, 0, [0.0; 3], [1e13, 1e13, 1e13, 1e11, 1e11, 1e11]);
        (0..parts).for_each(|i| g.beam(i, i + 1, s, [0.0, 0.0, 1.0]));
        g
    }

    #[test]
    fn a_cantilever_bends_and_swings_as_in_the_textbook() {
        let s = Section::bar(STEEL, 0.02, 0.01);
        let long = 0.5;
        let g = cantilever(12, &s, long);
        let mut f = vec![0.0; g.size()];
        g.load(12, [long, 0.0, 0.0], 2, 10.0, &mut f);
        let down = g.moves(12, [long, 0.0, 0.0], &g.solve(&f))[2];
        assert!((down / (10.0 * long.powi(3) / 3.0 / s.eiy) - 1.0).abs() < 0.01);
        let first = 1.8751f64.powi(2) * (s.eiy / s.kg).sqrt() / long.powi(2);
        assert!((g.modes()[0].0 / first - 1.0).abs() < 0.01);
    }

    #[test]
    fn the_shapes_of_the_vibrations_add_up_to_the_static_answer() {
        let g = cantilever(4, &Section::round(CARBIDE, 0.01, 0.0), 0.08);
        let mut f = vec![0.0; g.size()];
        g.load(4, [0.08, 0.0, 0.0], 1, 1.0, &mut f);
        let still = g.moves(4, [0.08, 0.0, 0.0], &g.solve(&f))[1];
        let sum: f64 = g.modes().iter().map(|(w, s)| (g.moves(4, [0.08, 0.0, 0.0], s)[1] / w).powi(2)).sum();
        assert!((sum / still - 1.0).abs() < 1e-3);
    }
}
