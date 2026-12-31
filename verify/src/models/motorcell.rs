//! The motor cell of design/Motors: is every part held, does every screw fit, does anything collide while a motor is
//! made, is the grip real, do its drives have enough torque?
//!
//! Reads the tables in design/Motors/data and shares no code with the tools that wrote them. Two bodies collide if a
//! point of a fine grid in the space that they share lies more than `TIGHT` inside both.

use std::collections::{BTreeMap, HashMap};

use crate::judge::{Finding, Status, Worst, least, none, round};
use crate::physics::motors::falling;
use crate::table::{Design, Row, num};

const TIGHT: f64 = 0.12; // mm
const GRID: usize = 11;

pub type P3 = [f64; 3];

fn sub(a: P3, b: P3) -> P3 {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}

fn dot(a: P3, b: P3) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

fn cross(a: P3, b: P3) -> P3 {
    [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
}

fn words(text: &str) -> P3 {
    let v: Vec<f64> = text.split_whitespace().map(num).collect();
    [v[0], v[1], v[2]]
}

#[derive(Clone, Copy, Debug)]
enum Shape {
    Box {
        lo: P3,
        hi: P3,
    },
    Rod {
        a: P3,
        along: P3,
        long: f64,
        r: f64,
        inner: f64,
    },
    /// The free lanes in the slots of a stator, round a line along z. The first tooth points along x.
    Lanes {
        x: f64,
        y: f64,
        slots: f64,
        half: f64,
        deep: f64,
    },
}

impl Shape {
    fn read(r: &Row) -> Shape {
        let (lo, hi) = ([r.f("x0"), r.f("y0"), r.f("z0")], [r.f("x1"), r.f("y1"), r.f("z1")]);
        if &r["shape"] == "box" {
            return Shape::Box { lo, hi };
        }
        let d = sub(hi, lo);
        let long = dot(d, d).sqrt();
        Shape::Rod { a: lo, along: d.map(|v| v / long), long, r: r.f("r"), inner: r.f("inner") }
    }

    fn has(&self, p: P3, tight: f64) -> bool {
        match self {
            Shape::Box { lo, hi } => (0..3).all(|i| p[i] > lo[i] + tight && p[i] < hi[i] - tight),
            Shape::Rod { a, along, long, r, inner } => {
                let v = sub(p, *a);
                let t = dot(v, *along);
                if t <= tight || t >= long - tight {
                    return false;
                }
                let away = (dot(v, v) - t * t).max(0.0).sqrt();
                away < r - tight && (*inner == 0.0 || away > inner + tight)
            }
            Shape::Lanes { x, y, slots, half, deep } => {
                let (dx, dy) = (p[0] - x, p[1] - y);
                let step = 2.0 * std::f64::consts::PI / slots;
                let turn = dy.atan2(dx).rem_euclid(step) - step / 2.0;
                let r = dx.hypot(dy);
                r * turn.cos() < deep - tight && (r * turn.sin()).abs() < half - tight
            }
        }
    }

    /// Where a line o + t d is inside this shape, without its bore: from t, to t, and the normals there.
    fn span(&self, o: P3, d: P3) -> Option<(f64, f64, P3, P3)> {
        let (mut t0, mut t1, mut n0, mut n1) = (f64::NEG_INFINITY, f64::INFINITY, [0.0; 3], [0.0; 3]);
        // between two planes with this normal
        let mut slab = |n: P3, low: f64, high: f64| -> bool {
            let (v, at) = (dot(n, d), dot(n, o));
            if v.abs() < 1e-12 {
                return at > low && at < high;
            }
            let (a, b) = ((low - at) / v, (high - at) / v);
            if a.min(b) > t0 {
                (t0, n0) = (a.min(b), n);
            }
            if a.max(b) < t1 {
                (t1, n1) = (a.max(b), n);
            }
            true
        };
        match *self {
            Shape::Box { lo, hi } => {
                for i in 0..3 {
                    let n = std::array::from_fn(|j| if i == j { 1.0 } else { 0.0 });
                    if !slab(n, lo[i], hi[i]) {
                        return None;
                    }
                }
            }
            Shape::Rod { a, along, long, r, .. } => {
                let at = dot(a, along);
                if !slab(along, at, at + long) {
                    return None;
                }
                let (v, u) = (sub(o, a), dot(d, along));
                let side = |t: f64| -> P3 {
                    let q: P3 = std::array::from_fn(|i| v[i] + d[i] * t);
                    let l = dot(q, along);
                    std::array::from_fn(|i| (q[i] - along[i] * l) / r)
                };
                let w = dot(v, along);
                let (aa, bb, cc) = (1.0 - u * u, dot(v, d) - u * w, dot(v, v) - w * w - r * r);
                if aa < 1e-12 {
                    if cc > 0.0 {
                        return None;
                    }
                } else {
                    let root = bb * bb - aa * cc;
                    if root <= 0.0 {
                        return None;
                    }
                    let (x, y) = ((-bb - root.sqrt()) / aa, (-bb + root.sqrt()) / aa);
                    if x > t0 {
                        (t0, n0) = (x, side(x));
                    }
                    if y < t1 {
                        (t1, n1) = (y, side(y));
                    }
                }
            }
            Shape::Lanes { .. } => return None, // lanes of a rail: too narrow to matter for light
        }
        (t0 < t1).then_some((t0, t1, n0, n1))
    }

    /// The bore of a tube as a shape of its own.
    fn bore(&self) -> Option<Shape> {
        match *self {
            Shape::Rod { a, along, long, inner, .. } if inner > 0.0 => {
                let from = std::array::from_fn(|i| a[i] - along[i]);
                Some(Shape::Rod { a: from, along, long: long + 2.0, r: inner, inner: 0.0 })
            }
            _ => None,
        }
    }

    fn bounds(&self) -> (P3, P3) {
        match *self {
            Shape::Box { lo, hi } => (lo, hi),
            Shape::Lanes { .. } => ([f64::NEG_INFINITY; 3], [f64::INFINITY; 3]), // only cuts
            Shape::Rod { a, along, long, r, .. } => {
                let e = along.map(|d| r * (1.0 - d * d).max(0.0).sqrt());
                let b: P3 = std::array::from_fn(|i| a[i] + along[i] * long);
                (std::array::from_fn(|i| a[i].min(b[i]) - e[i]), std::array::from_fn(|i| a[i].max(b[i]) + e[i]))
            }
        }
    }
}

#[derive(Clone, Debug)]
pub struct Part {
    pub name: String,
    pub group: String,
    add: Vec<Shape>,
    cut: Vec<Shape>,
    each: Vec<(P3, P3)>, // the box round each shape of `add`
    pub lo: P3,
    pub hi: P3,
    pub kg: f64,
}

impl Part {
    fn new(name: &str, group: &str, add: Vec<Shape>, cut: Vec<Shape>, kg: f64) -> Part {
        let all: Vec<(P3, P3)> = add.iter().map(Shape::bounds).collect();
        let lo = std::array::from_fn(|i| all.iter().map(|b| b.0[i]).fold(f64::INFINITY, f64::min));
        let hi = std::array::from_fn(|i| all.iter().map(|b| b.1[i]).fold(f64::NEG_INFINITY, f64::max));
        Part { name: name.into(), group: group.into(), add, cut, each: all, lo, hi, kg }
    }

    pub fn solid(&self, p: P3) -> bool {
        self.has(p, 0.0)
    }

    /// Where a ray from o along d first meets this part, nearer than `far`, and the normal there.
    pub fn first(&self, o: P3, d: P3, far: f64) -> Option<(f64, P3)> {
        let hull = Shape::Box { lo: self.lo, hi: self.hi };
        if hull.span(o, d).is_none_or(|(a, b, ..)| b < 1e-6 || a > far) {
            return None;
        }
        let add: Vec<_> = self.add.iter().filter_map(|s| s.span(o, d)).collect();
        let bores = self.add.iter().filter_map(Shape::bore);
        let cut: Vec<_> = self.cut.iter().cloned().chain(bores).filter_map(|s| s.span(o, d)).collect();
        // it begins where a body begins or where a hole ends
        let ends = add.iter().map(|s| (s.0, s.2)).chain(cut.iter().map(|s| (s.1, s.3)));
        ends.filter(|(t, _)| {
            let e = t + 1e-7;
            *t > 1e-6 && *t < far && add.iter().any(|s| s.0 < e && e < s.1) && !cut.iter().any(|s| s.0 < e && e < s.1)
        })
        .min_by(|a, b| a.0.total_cmp(&b.0))
    }

    fn has(&self, p: P3, tight: f64) -> bool {
        self.add.iter().any(|s| s.has(p, tight)) && !self.cut.iter().any(|s| s.has(p, -tight))
    }
}

/// Where a group stands: turned, then moved.
#[derive(Clone, Copy, Debug, PartialEq)]
struct Pose {
    m: [P3; 3], // lines of the matrix
    t: P3,
}

const HOME: Pose = Pose { m: [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]], t: [0.0; 3] };

impl Pose {
    fn out(&self, p: P3) -> P3 {
        std::array::from_fn(|i| dot(self.m[i], p) + self.t[i])
    }

    /// From the world back into the drawing.
    fn back(&self, p: P3) -> P3 {
        let q = sub(p, self.t);
        std::array::from_fn(|i| self.m[0][i] * q[0] + self.m[1][i] * q[1] + self.m[2][i] * q[2])
    }

    /// First `inner`, then self.
    fn after(&self, inner: &Pose) -> Pose {
        let col = |j: usize| [inner.m[0][j], inner.m[1][j], inner.m[2][j]];
        Pose { m: std::array::from_fn(|i| std::array::from_fn(|j| dot(self.m[i], col(j)))), t: self.out(inner.t) }
    }

    fn slide(way: P3, by: f64) -> Pose {
        Pose { t: way.map(|w| w * by), ..HOME }
    }

    fn turn(way: P3, at: P3, degrees: f64) -> Pose {
        let (s, c) = degrees.to_radians().sin_cos();
        let col = |e: P3| -> P3 {
            let k = dot(way, e) * (1.0 - c);
            let x = cross(way, e);
            std::array::from_fn(|i| e[i] * c + x[i] * s + way[i] * k)
        };
        let (x, y, z) = (col([1.0, 0.0, 0.0]), col([0.0, 1.0, 0.0]), col([0.0, 0.0, 1.0]));
        let m = std::array::from_fn(|i| [x[i], y[i], z[i]]);
        let p = Pose { m, t: [0.0; 3] };
        Pose { m, t: sub(at, p.out(at)) }
    }

    /// The box in the world round a box of the drawing.
    fn bounds(&self, lo: P3, hi: P3) -> (P3, P3) {
        let mid: P3 = std::array::from_fn(|i| (lo[i] + hi[i]) / 2.0);
        let half: P3 = std::array::from_fn(|i| (hi[i] - lo[i]) / 2.0);
        let c = self.out(mid);
        let e: P3 = std::array::from_fn(|i| (0..3).map(|j| self.m[i][j].abs() * half[j]).sum());
        (std::array::from_fn(|i| c[i] - e[i]), std::array::from_fn(|i| c[i] + e[i]))
    }
}

/// A point that lies in both bodies. It looks shape by shape: one grid over the common room of two whole bodies has its points
/// up to some centimetres apart, and a thin overlap slips through between them.
fn clash(a: &Part, pa: &Pose, b: &Part, pb: &Pose) -> Option<P3> {
    let shared = |(alo, ahi): (P3, P3), (blo, bhi): (P3, P3)| {
        let lo: P3 = std::array::from_fn(|i| f64::max(alo[i], blo[i]));
        let hi: P3 = std::array::from_fn(|i| f64::min(ahi[i], bhi[i]));
        (0..3).all(|i| hi[i] - lo[i] >= 2.0 * TIGHT).then_some((lo, hi))
    };
    let whole = pb.bounds(b.lo, b.hi);
    shared(pa.bounds(a.lo, a.hi), whole)?;
    let others: Vec<(P3, P3)> = b.each.iter().map(|q| pb.bounds(q.0, q.1)).collect();
    for (one, room) in a.add.iter().zip(&a.each) {
        let room = pa.bounds(room.0, room.1);
        if shared(room, whole).is_none() {
            continue;
        }
        for (other, near) in b.add.iter().zip(&others) {
            let Some((lo, hi)) = shared(room, *near) else { continue };
            let f = |n: usize, q: usize| lo[n] + (hi[n] - lo[n]) * (q as f64 + 0.5) / GRID as f64;
            for n in 0..GRID.pow(3) {
                let p = [f(0, n / GRID / GRID), f(1, n / GRID % GRID), f(2, n % GRID)];
                let (q, r) = (pa.back(p), pb.back(p));
                if one.has(q, TIGHT)
                    && other.has(r, TIGHT)
                    && !a.cut.iter().any(|s| s.has(q, -TIGHT))
                    && !b.cut.iter().any(|s| s.has(r, -TIGHT))
                {
                    return Some(p);
                }
            }
        }
    }
    None
}

/// A bundle of cables between two groups that move against each other. design/src/cellloops.py finds its place.
struct Loop {
    name: String,
    group: usize,
    on: usize,
    moving: (P3, P3), // clamp on the group, in the drawn place
    still: (P3, P3),  // clamp on the group that carries it
    shape: Way,
}

enum Way {
    /// Two legs along axis `k` and a bend at their end. `reach`: from the middle of both clamps to the bend.
    U { k: usize, up: f64, reach: f64, bend: f64 },
    /// Round axis `k`, from the still clamp at `start` over `span` degrees, both in the drawn place.
    Bow { k: usize, at: P3, start: f64, span: f64, r: f64, z: f64, thick: f64 },
}

impl Loop {
    fn read(c: &Cell, r: &Row) -> Option<Loop> {
        let word: Vec<&str> = r["shape"].split_whitespace().collect();
        let n = |i: usize| word[i].parse::<f64>().expect("a number in the shape of a loop");
        let k = "xyz".find(*word.get(1)?)?;
        let six = |text: &str| {
            let v: Vec<f64> = text.split_whitespace().map(|x| x.parse().expect("a clamp of six numbers")).collect();
            ([v[0], v[1], v[2]], [v[3], v[4], v[5]])
        };
        let shape = match word[0] {
            "U" => Way::U { k, up: n(3), reach: n(4), bend: n(5) },
            _ => {
                let at = c.axes[c.groups[c.group(&r["group"])].axis?].at;
                Way::Bow { k, at, start: n(2), span: n(3), r: n(4), z: n(5), thick: n(6) }
            }
        };
        let (moving, still) = (six(&r["clamp_moving"]), six(&r["clamp_still"]));
        Some(Loop {
            name: r["loop"].into(),
            group: c.group(&r["group"]),
            on: c.group(&r["carried_by"]),
            moving,
            still,
            shape,
        })
    }

    /// The bundle as boxes in the frame of the group that carries it.
    fn shapes(&self, poses: &[Pose]) -> Vec<Shape> {
        let (own, on) = (&poses[self.group], &poses[self.on]);
        let seen = |p: P3| on.back(own.out(p));
        match self.shape {
            Way::U { k, up, reach, bend } => {
                let by = seen(self.moving.0)[k] - self.moving.0[k];
                let (mut a, f) = (self.moving, self.still);
                a.0[k] += by;
                a.1[k] += by;
                let front = |b: &(P3, P3)| if up > 0.0 { b.1[k] } else { b.0[k] };
                let p = (front(&a) + front(&f)) / 2.0 + up * reach;
                let across = (0..3).find(|i| *i != k && (a.0[*i] - f.0[*i]).abs() > bend).unwrap_or((k + 1) % 3);
                let end = p + up * (bend + (a.1[across] - a.0[across]) / 2.0);
                let to = |b: &(P3, P3)| {
                    let mut b = *b;
                    if up > 0.0 {
                        b.1[k] = p
                    } else {
                        b.0[k] = p
                    }
                    Shape::Box { lo: b.0, hi: b.1 }
                };
                let mut lo: P3 = std::array::from_fn(|i| a.0[i].min(f.0[i]));
                let mut hi: P3 = std::array::from_fn(|i| a.1[i].max(f.1[i]));
                (lo[k], hi[k]) = (p.min(end), p.max(end));
                vec![to(&a), to(&f), Shape::Box { lo, hi }]
            }
            Way::Bow { k, at, start, span, r, z, thick } => {
                let [i, j] = if k == 0 {
                    [1, 2]
                } else if k == 1 {
                    [0, 2]
                } else {
                    [0, 1]
                };
                let sign = if (i + 1) % 3 == j { 1.0 } else { -1.0 };
                let spot = |deg: f64, r: f64| {
                    let mut p = [0.0; 3];
                    (p[i], p[j], p[k]) =
                        (at[i] + r * deg.to_radians().cos(), at[j] + sign * r * deg.to_radians().sin(), z);
                    p
                };
                // how far the group has turned, from a point on it
                let q = seen(spot(0.0, 100.0));
                let turned = (sign * (q[j] - at[j])).atan2(q[i] - at[i]).to_degrees();
                // the finder keeps every bow between 50 and 405 degrees, so only one turn fits
                let bow = span.signum() * ((span.abs() + span.signum() * turned - 48.0).rem_euclid(360.0) + 48.0);
                (0..=40)
                    .map(|n| {
                        let f = n as f64 / 40.0;
                        let ease = (f.min(1.0 - f) * 8.0).min(1.0);
                        let p = spot(start + bow * f, r + (r * span / bow - r) * ease);
                        Shape::Box { lo: p.map(|v| v - thick / 2.0), hi: p.map(|v| v + thick / 2.0) }
                    })
                    .collect()
            }
        }
    }
}

pub struct Axis {
    pub name: String,
    group: String,
    on: String,
    turns: bool,
    way: P3,
    at: P3,
    pub low: f64,
    pub high: f64,
    home: f64,
    pub speed: f64,
    pub accel: f64,
    pub row: Row,
}

/// Parts that move together.
struct Group {
    name: String,
    parts: Vec<usize>,
    lo: P3,
    hi: P3,
    axis: Option<usize>, // carries the group
    on: usize,           // the group that carries this axis
}

pub struct Cell {
    folder: String, // below design/
    pub parts: Vec<Part>,
    pub axes: Vec<Axis>,
    groups: Vec<Group>,
}

pub type Places = Vec<f64>; // of each axis
/// Place of one part, and whether that is where it was drawn.
pub struct Still(Pose, bool);
/// Parts that move as one, where they are, the number of their group, whether they moved, and the space they fill.
type Together<'a> = (Vec<&'a Part>, Pose, usize, bool, (P3, P3));

fn round_all(parts: &[Part], some: &[usize]) -> (P3, P3) {
    let end = |f: fn(f64, f64) -> f64, from: f64, of: fn(&Part) -> P3| {
        std::array::from_fn(|i| some.iter().map(|p| of(&parts[*p])[i]).fold(from, f))
    };
    (end(f64::min, f64::INFINITY, |p| p.lo), end(f64::max, f64::NEG_INFINITY, |p| p.hi))
}

impl Cell {
    pub fn read(d: &Design) -> Cell {
        Cell::of(d, "Motors")
    }

    /// A cell whose tables lie in design/`folder`/data. The mill cell uses the same checks.
    pub fn of(d: &Design, folder: &str) -> Cell {
        let mut shapes: HashMap<String, (Vec<Shape>, Vec<Shape>)> = HashMap::new();
        for r in d.rows(&format!("{folder}/data/shapes.csv")).iter() {
            let s = shapes.entry(r["no"].into()).or_default();
            if &r["what"] == "add" { s.0.push(Shape::read(r)) } else { s.1.push(Shape::read(r)) }
        }
        let parts: Vec<Part> = (d.rows(&format!("{folder}/data/parts.csv")).iter())
            .map(|r| {
                let (add, cut) = shapes.remove(&r["no"]).unwrap_or_else(|| panic!("{} has no shape", &r["name"]));
                Part::new(&r["name"], &r["group"], add, cut, r.f("kg"))
            })
            .collect();
        let axes: Vec<Axis> = (d.rows(&format!("{folder}/data/axes.csv")).iter())
            .map(|r| Axis {
                name: r["axis"].into(),
                group: r["group"].into(),
                on: r["on"].into(),
                turns: &r["kind"] == "turn",
                way: words(&r["way"]),
                at: words(&r["at"]),
                low: r.f("low"),
                high: r.f("high"),
                home: r.f("home"),
                speed: r.f("speed"),
                accel: r.f("accel"),
                row: r.clone(),
            })
            .collect();
        let mut names = vec!["base".to_string()];
        for n in parts.iter().map(|p| &p.group).chain(axes.iter().flat_map(|a| [&a.on, &a.group])) {
            if !names.contains(n) {
                names.push(n.clone());
            }
        }
        let groups = (names.iter())
            .map(|n| {
                let own: Vec<usize> = (0..parts.len()).filter(|i| &parts[*i].group == n).collect();
                let (lo, hi) = round_all(&parts, &own);
                let axis = axes.iter().position(|a| &a.group == n);
                let on = axis.map_or(0, |a| names.iter().position(|x| x == &axes[a].on).unwrap());
                Group { name: n.clone(), parts: own, lo, hi, axis, on }
            })
            .collect();
        Cell { folder: folder.into(), parts, axes, groups }
    }

    /// A table of this cell, such as `data/moves.csv`.
    fn table(&self, name: &str) -> String {
        format!("{}/{name}", self.folder)
    }

    pub fn home(&self) -> Places {
        self.axes.iter().map(|a| a.home).collect()
    }

    fn group(&self, name: &str) -> usize {
        self.groups.iter().position(|g| g.name == name).unwrap_or_else(|| panic!("no group {name}"))
    }

    fn axis(&self, name: &str) -> usize {
        self.axes.iter().position(|a| a.name == name).unwrap_or_else(|| panic!("no axis {name}"))
    }

    fn pose(&self, group: usize, at: &Places) -> Pose {
        let g = &self.groups[group];
        let Some(i) = g.axis else { return HOME };
        let a = &self.axes[i];
        let own = if a.turns { Pose::turn(a.way, a.at, at[i]) } else { Pose::slide(a.way, at[i]) };
        self.pose(g.on, at).after(&own)
    }

    fn poses(&self, at: &Places) -> Vec<Pose> {
        (0..self.groups.len()).map(|g| self.pose(g, at)).collect()
    }

    /// The first part that a ray from o along d meets while the axes stand at `at`: how far, which part, and the normal there.
    pub fn first(&self, at: &[Still], o: P3, d: P3, some: &[usize]) -> Option<(f64, usize, P3)> {
        let mut best: Option<(f64, usize, P3)> = None;
        for i in some {
            let q = &at[*i].0;
            let far = best.map_or(1e9, |b| b.0);
            let (o_, d_) = if at[*i].1 { (o, d) } else { (q.back(o), q.back(std::array::from_fn(|k| d[k] + q.t[k]))) };
            if let Some((t, n)) = self.parts[*i].first(o_, d_, far) {
                best = Some((t, *i, std::array::from_fn(|k| dot(q.m[k], n))));
            }
        }
        best
    }

    /// Place of every part while the named axes stand somewhere else than at home.
    pub fn stand(&self, named: &[(&str, f64)]) -> Vec<Still> {
        let mut at = self.home();
        for (name, v) in named {
            at[self.axis(name)] = *v;
        }
        let poses = self.poses(&at);
        self.parts.iter().map(|p| Still(poses[self.group(&p.group)], poses[self.group(&p.group)] == HOME)).collect()
    }

    /// Speed and acceleration of an axis.
    pub fn pace(&self, name: &str) -> (f64, f64) {
        let a = &self.axes[self.axis(name)];
        (a.speed, a.accel)
    }

    /// Middle of the first part with this name, as drawn.
    pub fn middle(&self, name: &str) -> P3 {
        let p = self.parts.iter().find(|p| p.name == name).unwrap_or_else(|| panic!("no part {name}"));
        std::array::from_fn(|i| (p.lo[i] + p.hi[i]) / 2.0)
    }

    /// Lowest and highest corner of the first part with this name, as drawn.
    pub fn bounds(&self, name: &str) -> (P3, P3) {
        let p = self.parts.iter().find(|p| p.name == name).unwrap_or_else(|| panic!("no part {name}"));
        (p.lo, p.hi)
    }

    /// Thickness of a sheet along one direction. Its first shape is the flat sheet, the folded edges come after it.
    pub fn thick(&self, name: &str, i: usize) -> f64 {
        let p = self.parts.iter().find(|p| p.name == name).unwrap_or_else(|| panic!("no part {name}"));
        let (lo, hi) = p.add[0].bounds();
        hi[i] - lo[i]
    }

    /// What hangs on an axis, kg.
    pub fn load(&self, group: &str) -> f64 {
        let own: f64 = self.parts.iter().filter(|p| p.group == group).map(|p| p.kg).sum();
        own + self.axes.iter().filter(|a| a.on == group).map(|a| self.load(&a.group)).sum::<f64>()
    }

    /// Seconds of a step in which several axes start together. The slowest one decides. `at` is where they stand, and moves on.
    pub fn takes(&self, to: &str, at: &mut [f64]) -> f64 {
        let mut most = 0.0f64;
        for (i, v) in self.values(to) {
            let a = &self.axes[i];
            most = most.max(seconds((v - at[i]).abs(), a.speed, a.accel));
            at[i] = v;
        }
        most
    }

    /// Values of a line such as `Wind Z=12;Wind X=3`, by the number of the axis.
    pub fn values(&self, text: &str) -> Vec<(usize, f64)> {
        text.split(';').filter_map(|q| q.split_once('=')).map(|(k, v)| (self.axis(k), num(v))).collect()
    }
}

/// Bodies that are meant to share a place, with the reason.
fn may(c: &Cell, d: &Design) -> Vec<(String, String)> {
    d.rows(&c.table("inputs/may_touch.csv")).iter().map(|r| (r["a"].into(), r["b"].into())).collect()
}

fn allowed(list: &[(String, String)], a: &str, b: &str) -> bool {
    // a name stands for all names that begin with it, with = before it for this one body only
    let fits = |n: &str, rule: &str| {
        rule == "*"
            || n == rule
            || rule.strip_prefix('=') == Some(n)
            || n.strip_prefix(rule).is_some_and(|x| x.starts_with(' '))
    };
    list.iter().any(|(p, q)| (fits(a, p) && fits(b, q)) || (fits(b, p) && fits(a, q)))
}

pub fn standing(c: &Cell, d: &Design) -> Vec<String> {
    let (at, list) = (c.home(), may(c, d));
    let poses = c.poses(&at);
    let mut bad = vec![];
    for (i, a) in c.parts.iter().enumerate() {
        for b in &c.parts[i + 1..] {
            if let Some(p) = clash(a, &poses[c.group(&a.group)], b, &poses[c.group(&b.group)]) {
                if !allowed(&list, &a.name, &b.name) {
                    bad.push(format!("{} in {} at {:.0} {:.0} {:.0}", a.name, b.name, p[0], p[1], p[2]));
                }
            }
        }
    }
    bad
}

// --- screws and what holds the parts

pub fn screws(c: &Cell, d: &Design) -> (Vec<String>, usize) {
    let by: HashMap<&str, &Part> = c.parts.iter().map(|p| (p.name.as_str(), p)).collect();
    let mut bad = vec![];
    let mut lines: Vec<(P3, P3, f64, String)> = vec![];
    let (rows, listed) = (d.rows(&c.table("data/screws.csv")), d.rows(&c.table("data/parts.csv")));
    for r in rows.iter() {
        let (at, way) = ([r.f("x"), r.f("y"), r.f("z")], words(&r["way"]));
        let dia = num(r["size"].trim_start_matches('M'));
        let (long, sink) = (r.f("long"), r.f("sink"));
        let names: Vec<&str> = r["parts"].split(" + ").collect();
        let who = format!("{}x{} {}", &r["size"], &r["long"], &r["parts"]);
        let step = 0.1;
        let on = |p: &Part, t: f64| p.has(std::array::from_fn(|i| at[i] + way[i] * t), 0.0);
        let span = |n: &str| -> Option<(f64, f64)> {
            let p = by.get(n).unwrap_or_else(|| panic!("no part {n}"));
            let inside: Vec<f64> = (-20..1200).map(|i| (i as f64 + 0.5) * step).filter(|t| on(p, *t)).collect();
            Some((*inside.first()? - step / 2.0, *inside.last()? + step / 2.0))
        };
        let spans: Vec<Option<(f64, f64)>> = names.iter().map(|n| span(n)).collect();
        if let Some(i) = spans.iter().position(|s| s.is_none()) {
            bad.push(format!("{who}: passes beside {}", names[i]));
            continue;
        }
        let spans: Vec<(f64, f64)> = spans.into_iter().flatten().collect();
        if spans[0].0.abs() > 0.3 {
            bad.push(format!("{who}: its head stands {:.1} mm off", spans[0].0));
        }
        let (last, tip) = (spans[spans.len() - 1], sink + long);
        // a part that lies inside the one before it is a plug in a tube
        let mut outer = vec![spans[0]];
        for q in &spans[1..] {
            let o = outer[outer.len() - 1];
            if q.0 < o.0 - 0.3 || q.1 > o.1 + 0.3 {
                outer.push(*q);
            }
        }
        let mut gaps: Vec<f64> = outer.windows(2).map(|w| w[1].0 - w[0].1).collect();
        if outer.len() < spans.len() {
            // the screw has to stand in metal all the way, or it would squeeze the tube
            let end = tip.min(last.1);
            let empty = (-20..1200)
                .map(|i| (i as f64 + 0.5) * step)
                .filter(|t| *t > spans[0].0 && *t < end && !names.iter().any(|n| on(by[n], *t)))
                .count();
            gaps.push(empty as f64 * step);
        }
        if gaps.iter().any(|g| g.abs() > 0.3) {
            let gaps: Vec<String> = gaps.iter().map(|g| format!("{g:.1}")).collect();
            bad.push(format!("{who}: gap of {} mm between the parts", gaps.join(", ")));
            continue;
        }
        let bite = tip.min(last.1) - last.0;
        // steel holds with one diameter of thread, aluminium wants more. The makers of small motors and blocks give less
        let bought = listed.iter().any(|p| p["name"] == *names[names.len() - 1] && &p["make"] == "buy");
        let want = if bought { 0.95 * dia } else { 1.35 * dia };
        if bite < want {
            bad.push(format!("{who}: only {bite:.1} mm of thread"));
        }
        if tip > last.1 + 0.5 {
            bad.push(format!("{who}: {:.1} mm too long", tip - last.1));
        }
        let through = |t: f64| std::array::from_fn(|i| at[i] + way[i] * t);
        let mut t = sink;
        while t < tip - 0.3 {
            for p in c.parts.iter().filter(|p| !names.contains(&p.name.as_str())) {
                let q = through(t);
                if (0..3).all(|i| q[i] > p.lo[i] && q[i] < p.hi[i]) && p.has(q, 0.05) {
                    bad.push(format!("{who}: goes into {}", p.name));
                    t = tip;
                    break;
                }
            }
            t += 1.0;
        }
        lines.push((through(sink), through(tip), dia / 2.0, who));
    }
    for (i, a) in lines.iter().enumerate() {
        for b in &lines[i + 1..] {
            if (0..3)
                .any(|k| a.0[k].min(a.1[k]) > b.0[k].max(b.1[k]) + 6.0 || b.0[k].min(b.1[k]) > a.0[k].max(a.1[k]) + 6.0)
            {
                continue;
            }
            let near = (0..=24)
                .flat_map(|m| (0..=24).map(move |n| (m as f64 / 24.0, n as f64 / 24.0)))
                .map(|(m, n)| {
                    let p: P3 =
                        std::array::from_fn(|k| a.0[k] + (a.1[k] - a.0[k]) * m - b.0[k] - (b.1[k] - b.0[k]) * n);
                    dot(p, p).sqrt()
                })
                .fold(f64::INFINITY, f64::min);
            if near < a.2 + b.2 + 0.2 {
                bad.push(format!("{} meets {}", a.3, b.3));
            }
        }
    }
    (bad, rows.len())
}

/// Every part must hang on the shelf or the floor through screws, clamps and slides.
pub fn loose(c: &Cell, d: &Design) -> Vec<String> {
    let mut near: HashMap<String, Vec<String>> = HashMap::new();
    let mut tie = |a: &str, b: &str, both: bool| {
        near.entry(a.into()).or_default().push(b.into());
        if both {
            near.entry(b.into()).or_default().push(a.into());
        }
    };
    for r in d.rows(&c.table("data/screws.csv")).iter() {
        let names: Vec<&str> = r["parts"].split(" + ").collect();
        names.windows(2).for_each(|w| tie(w[0], w[1], true));
    }
    // a bearing holds its shaft, and the shaft holds no bearing block: the screw would carry a block that nobody screws on
    for r in d.rows(&c.table("data/held.csv")).iter() {
        tie(&r["by"], &r["part"], !r["how"].contains("shoulder"));
    }
    let mut seen: Vec<String> = vec!["shelf".into(), "floor".into()];
    let mut i = 0;
    while i < seen.len() {
        for n in near.get(&seen[i]).cloned().unwrap_or_default() {
            if !seen.contains(&n) {
                seen.push(n);
            }
        }
        i += 1;
    }
    let mut bad: Vec<String> = c.parts.iter().filter(|p| !seen.contains(&p.name)).map(|p| p.name.clone()).collect();
    bad.extend(
        seen.iter().skip(2).filter(|n| !c.parts.iter().any(|p| &p.name == *n)).map(|n| format!("{n} is no part")),
    );
    bad
}

// --- the moves

/// A work piece: a body of its own that hangs on a group.
struct Piece {
    part: Part,
    on: usize,
    /// From the drawing of the piece to the drawing of its group.
    own: Pose,
}

#[derive(Default)]
struct Seen {
    hits: BTreeMap<String, String>,
    beyond: Vec<String>,
    empty: Vec<String>,
    poses: usize,
}

const STEP: f64 = 5.0; // mm, between two looks

pub fn seconds(way: f64, speed: f64, accel: f64) -> f64 {
    if way < speed * speed / accel { 2.0 * (way / accel).sqrt() } else { way / speed + speed / accel }
}

/// What stands still or moves as one while the moves are played.
struct Stage<'a> {
    c: &'a Cell,
    fitted: Cell, // tools may be changed for a motor
    around: Part2,
    list: Vec<(String, String)>,
    pieces: BTreeMap<String, Piece>,
    loops: Vec<Loop>,
    last: Vec<Pose>,
    seen: Seen,
}

/// The bodies of the factory near the cell.
struct Part2 {
    parts: Vec<Part>,
    lo: P3,
    hi: P3,
}

fn apart(a: &(P3, P3), b: &(P3, P3)) -> bool {
    (0..3).any(|i| a.0[i] >= b.1[i] - TIGHT || b.0[i] >= a.1[i] - TIGHT)
}

/// Plays the moves of one motor.
/// busy: the tools of all stations but the visited one stand where they are most in the way.
fn play(c: &Cell, d: &Design, motor: &str, busy: bool) -> Seen {
    let bodies: Vec<Part> = (d.rows(&c.table("data/around.csv")).iter())
        .map(|r| {
            let s = Shape::Box { lo: [r.f("x0"), r.f("y0"), r.f("z0")], hi: [r.f("x1"), r.f("y1"), r.f("z1")] };
            Part::new(&format!("{} of the factory", &r["of"]), "", vec![s], vec![], 0.0)
        })
        .collect();
    let (lo, hi) = round_all(&bodies, &(0..bodies.len()).collect::<Vec<_>>());
    let sizes = d.rows(&c.table("data/pieces.csv"));
    let at_work: Vec<(String, Vec<(usize, f64)>)> =
        (d.rows_if(&c.table("data/busy.csv")).iter().flat_map(|t| t.iter()))
            .filter(|r| &r["motor"] == motor)
            .map(|r| (r["station"].to_string(), c.values(&r["to"])))
            .collect();
    let runner: Vec<bool> = c.axes.iter().map(|a| a.name.starts_with("Runner")).collect();
    // mm that the farthest body of a group moves for one unit of its axis
    let reach: Vec<f64> = c.axes.iter().map(|a| if a.turns { far_out(c, a).to_radians() } else { 1.0 }).collect();
    let mut s = Stage {
        c,
        fitted: Cell::of(d, &c.folder),
        around: Part2 { parts: bodies, lo, hi },
        list: may(c, d),
        pieces: BTreeMap::new(),
        loops: (d.rows_if(&c.table("data/loops.csv")).iter().flat_map(|t| t.iter()))
            .filter_map(|r| Loop::read(c, r))
            .collect(),
        last: vec![],
        seen: Seen::default(),
    };
    let mut at = c.home();
    for r in d.rows(&c.table("data/moves.csv")).iter().filter(|r| &r["motor"] == motor) {
        let when = format!("{motor} {}: {}", &r["station"], &r["what"]);
        let to = c.values(&r["to"]);
        for (k, v) in &to {
            let a = &c.axes[*k];
            if *v < a.low - 0.01 || *v > a.high + 0.01 {
                s.seen.beyond.push(format!("{when}: {} to {v:.1} but it ends at {} and {}", a.name, a.low, a.high));
            }
        }
        let mine = to.iter().any(|t| runner[t.0]);
        if !busy || mine {
            // round bodies that spin look the same after one turn
            let way = |(k, v): &(usize, f64)| {
                let by = (v - at[*k]).abs();
                (if c.axes[*k].turns { by.min(360.0) } else { by }) * reach[*k]
            };
            let n = if to.is_empty() {
                0
            } else {
                (to.iter().map(way).fold(0.0, f64::max) / STEP).ceil().max(1.0) as usize
            };
            for q in 1..=n {
                let mut now = at.clone();
                to.iter().for_each(|(k, v)| now[*k] += (v - at[*k]) * q as f64 / n as f64);
                if busy {
                    let others = at_work.iter().filter(|b| b.0 != r["station"]).flat_map(|b| &b.1);
                    others.for_each(|(k, v)| now[*k] = *v);
                }
                s.look(c.poses(&now), &when);
            }
        }
        to.iter().for_each(|(k, v)| at[*k] = *v);
        if &r["act"] == "fit" {
            s.fit(r);
        }
        s.event(r, &sizes, &at, &when);
    }
    s.seen
}

/// Largest distance of a body from the line round which its axis turns, with a piece in the hand.
fn far_out(c: &Cell, a: &Axis) -> f64 {
    let at = c.home();
    let mut groups = vec![c.group(&a.group)];
    let mut i = 0;
    while i < groups.len() {
        let on = groups[i];
        groups.extend((0..c.groups.len()).filter(|g| c.groups[*g].axis.is_some() && c.groups[*g].on == on));
        i += 1;
    }
    let own = c.pose(c.group(&a.on), &at);
    let (line, way) = (own.out(a.at), sub(own.out(a.way), own.t));
    let mut far = 30.0f64;
    for g in groups {
        let p = c.pose(g, &at);
        for part in &c.groups[g].parts {
            let (lo, hi) = p.bounds(c.parts[*part].lo, c.parts[*part].hi);
            for q in 0..8 {
                let corner: P3 = std::array::from_fn(|i| if q >> i & 1 == 0 { lo[i] } else { hi[i] });
                let v = sub(corner, line);
                far = far.max((dot(v, v) - dot(v, way).powi(2)).max(0.0).sqrt());
            }
        }
    }
    far
}

impl Stage<'_> {
    fn hit(&mut self, a: &str, b: &str, p: P3, when: &str) {
        if !allowed(&self.list, a, b) {
            let key = format!("{a} hits {b}");
            self.seen.hits.entry(key).or_insert_with(|| format!("{when} at {:.0} {:.0} {:.0}", p[0], p[1], p[2]));
        }
    }

    /// Compares every group that moved since the last look with all others, with the pieces and with the factory.
    fn look(&mut self, poses: Vec<Pose>, when: &str) {
        self.seen.poses += 1;
        let c = &self.fitted;
        // groups first, then the pieces
        let shown: Vec<usize> = (0..c.groups.len())
            .filter(|g| !c.groups[*g].parts.is_empty() && !self.pieces.contains_key(&c.groups[*g].name))
            .collect();
        let bundles: Vec<Part> = (self.loops.iter())
            .map(|q| Part::new(&q.name, &c.groups[q.on].name, q.shapes(&poses), vec![], 0.0))
            .collect();
        let mut sets: Vec<Together> = (shown.iter())
            .map(|&g| {
                let (q, p) = (&c.groups[g], poses[g]);
                let moved = self.last.get(g) != Some(&p);
                (q.parts.iter().map(|i| &c.parts[*i]).collect(), p, g, moved, p.bounds(q.lo, q.hi))
            })
            .collect();
        for q in self.pieces.values() {
            let p = poses[q.on].after(&q.own);
            let moved = self.last.get(q.on) != Some(&poses[q.on]);
            sets.push((vec![&q.part], p, q.on, moved, p.bounds(q.part.lo, q.part.hi)));
        }
        for (i, (q, part)) in self.loops.iter().zip(&bundles).enumerate() {
            let moved = [q.group, q.on].iter().any(|g| self.last.get(*g) != Some(&poses[*g]));
            // a number of its own, so that it is compared with both of its groups as well
            let p = poses[q.on];
            sets.push((vec![part], p, c.groups.len() + i, moved, p.bounds(part.lo, part.hi)));
        }
        let mut found: Vec<(String, String, P3)> = vec![];
        for (i, (these, pa, ga, _, all)) in sets.iter().enumerate().filter(|s| s.1.3) {
            for (j, (those, pb, gb, too, other)) in sets.iter().enumerate() {
                if ga == gb || (*too && j < i) || apart(all, other) {
                    continue;
                }
                let still = *pb == HOME;
                let near: Vec<(&&Part, (P3, P3))> = (those.iter())
                    .map(|b| (b, if still { (b.lo, b.hi) } else { pb.bounds(b.lo, b.hi) }))
                    .filter(|(_, space)| !apart(all, space))
                    .collect();
                if near.is_empty() {
                    continue;
                }
                for a in these {
                    let mine = pa.bounds(a.lo, a.hi);
                    for (b, _) in near.iter().filter(|(_, space)| !apart(&mine, space)) {
                        if let Some(p) = clash(a, pa, b, pb) {
                            found.push((a.name.clone(), b.name.clone(), p));
                        }
                    }
                }
            }
            if apart(all, &(self.around.lo, self.around.hi)) {
                continue;
            }
            for a in these {
                let mine = pa.bounds(a.lo, a.hi);
                for b in self.around.parts.iter().filter(|b| !apart(&mine, &(b.lo, b.hi))) {
                    if let Some(p) = clash(a, pa, b, &HOME) {
                        found.push((a.name.clone(), b.name.clone(), p));
                    }
                }
            }
        }
        found.into_iter().for_each(|(a, b, p)| self.hit(&a, &b, p, when));
        self.last = poses;
    }

    /// Changes a tool of the cell for this motor.
    fn fit(&mut self, r: &Row) {
        let shapes: Vec<Shape> = r["by"].split('|').map(solid).collect();
        let c = &mut self.fitted;
        let i = c.parts.iter().position(|p| p.name == r["piece"]).expect("a tool that is changed");
        c.parts[i] = Part::new(&c.parts[i].name, &c.parts[i].group, shapes, vec![], c.parts[i].kg);
        let g = c.group(&c.parts[i].group);
        (c.groups[g].lo, c.groups[g].hi) = round_all(&c.parts, &c.groups[g].parts);
    }

    fn event(&mut self, r: &Row, sizes: &[Row], at: &Places, when: &str) {
        let (name, by) = (&r["piece"], &r["by"]);
        let c = self.c;
        let poses = c.poses(at);
        match &r["act"] {
            "make" => {
                let s = (sizes.iter())
                    .find(|s| s["motor"] == r["motor"] && &s["piece"] == name)
                    .unwrap_or_else(|| panic!("no size of {name}"));
                self.pieces.insert(name.into(), Piece { part: body(name, s, words(by)), on: 0, own: HOME });
            }
            "gone" => {
                self.pieces.remove(name);
                return;
            }
            act @ ("take" | "put") => {
                // a carrier is a part of the cell that changes its group for a while: it is played as a piece
                if name.starts_with("carrier") && !self.pieces.contains_key(name) {
                    let part = c.parts[c.groups[c.group(name)].parts[0]].clone();
                    self.pieces.insert(name.into(), Piece { part, on: 0, own: HOME });
                }
                let group = c.group(if act == "take" { "hand" } else { by });
                let q = self.pieces.get_mut(name).unwrap_or_else(|| panic!("{when}: there is no {name}"));
                let world = poses[q.on].after(&q.own);
                let base = poses[group];
                // the piece keeps its place in the world and hangs on the new group from now on
                let t = base.back(world.t);
                let m = std::array::from_fn(|i| {
                    std::array::from_fn(|j| (0..3).map(|k| base.m[k][i] * world.m[k][j]).sum())
                });
                q.on = group;
                q.own = Pose { m, t };
                if act == "take" && !r["what"].contains("plug") {
                    let empty = grip(c, q, &poses, &world, when);
                    self.seen.empty.extend(empty);
                }
            }
            _ => return,
        }
        // where it lies now, nothing of its own group may be in it
        let q = &self.pieces[name];
        let p = poses[q.on].after(&q.own);
        let own = c.groups[q.on].parts.iter().map(|i| &self.fitted.parts[*i]);
        let found: Vec<(String, P3)> =
            own.filter_map(|b| Some((b.name.clone(), clash(&q.part, &p, b, &poses[q.on])?))).collect();
        found.into_iter().for_each(|(b, p)| self.hit(name, &b, p, when));
    }
}

/// A body from a text such as `box 0 0 0 9 9 9` or `rod 0 0 0 9 0 0 4`: two corners, or two ends and a radius.
fn solid(text: &str) -> Shape {
    let w: Vec<&str> = text.split(' ').collect();
    let v: Vec<f64> = w[1..].iter().map(|x| num(x)).collect();
    let (lo, hi) = ([v[0], v[1], v[2]], [v[3], v[4], v[5]]);
    let way = sub(hi, lo);
    let long = dot(way, way).sqrt();
    match w[0] {
        "box" => Shape::Box { lo, hi },
        _ => Shape::Rod { a: lo, along: way.map(|x| x / long), long, r: v[6], inner: 0.0 },
    }
}

/// The body of a work piece that stands on p.
fn body(name: &str, s: &Row, p: P3) -> Part {
    let up = [0.0, 0.0, 1.0];
    let block = |x: f64, y0: f64, y1: f64, z0: f64, z1: f64| Shape::Box {
        lo: [p[0] - x, p[1] + y0, p[2] + z0],
        hi: [p[0] + x, p[1] + y1, p[2] + z1],
    };
    let bar =
        |r: f64, z0: f64, z1: f64| Shape::Rod { a: [p[0], p[1], p[2] + z0], along: up, long: z1 - z0, r, inner: 0.0 };
    match &s["shape"] {
        // several bodies in the world, for pieces without a simple form. p is not used
        "bodies" => {
            return Part::new(name, "", s["bodies"].split('|').map(solid).collect(), vec![], s.f("kg"));
        }
        // a pallet of the mill: lower edges at both ends for the lips of the table, a groove for the pin of the arm
        "pallet" => {
            let (x, y, high, edge) = (s.f("x") / 2.0, s.f("y") / 2.0, s.f("high"), s.f("edge"));
            let add = vec![block(x, -y, y, 0.0, high - edge), block(x - 14.5, -y, y, high - edge, high)];
            let groove = s.f("groove");
            return Part::new(name, "", add, vec![block(131.0, groove - 5.3, groove + 5.3, -1.0, 6.0)], s.f("kg"));
        }
        // blanks: full height, but lower in the strip at the front under which the arm of the next pallet passes
        "work" => {
            let (x, y, high, strip, low) = (s.f("x") / 2.0, s.f("y") / 2.0, s.f("high"), s.f("strip"), s.f("low"));
            let add = vec![block(x, strip - y, y, 0.0, high), block(x, -y, strip - y, 0.0, low)];
            return Part::new(name, "", add, vec![], s.f("kg"));
        }
        // a cutter in its holder. p lies in the face of the spindle, the cone stands above it
        "tool" => {
            let (cone, holder, long, neck) = (s.f("cone"), s.f("holder"), s.f("long"), s.f("reach") - s.f("long"));
            let mut add = vec![bar(17.5, -5.0, -1.0), bar(14.8, -holder, -5.0), bar(s.f("r"), -long, neck)];
            if neck < -holder {
                add.push(bar(s.f("shank"), neck, -holder));
            }
            if cone > 0.0 {
                add.push(bar(10.0, -1.0, cone));
            }
            return Part::new(name, "", add, vec![], s.f("kg"));
        }
        // an angle head of the long mill: body with grooves for the fork, arm with its pin, a nut and a drill to both sides
        "corner" => {
            let (cone, long, r) = (s.f("cone"), s.f("long"), s.f("r"));
            let side = |r: f64, y0: f64, y1: f64| Shape::Rod {
                a: [p[0], p[1] + y0, p[2] - 48.0],
                along: [0.0, 1.0, 0.0],
                long: y1 - y0,
                r,
                inner: 0.0,
            };
            let pin =
                Shape::Rod { a: [p[0] + 25.0, p[1] + 49.0, p[2] - 4.0], along: up, long: 20.0, r: 4.0, inner: 0.0 };
            let arm =
                Shape::Box { lo: [p[0] + 12.0, p[1] + 25.0, p[2] - 12.0], hi: [p[0] + 38.0, p[1] + 58.0, p[2] - 4.0] };
            let mut add = vec![
                block(25.0, -32.0, 32.0, -64.0, -36.5),
                block(22.0, -32.0, 32.0, -36.5, -27.5),
                block(25.0, -32.0, 32.0, -27.5, -4.0),
                bar(17.5, -4.0, -1.0),
                side(11.0, 32.0, 54.0),
                side(11.0, -54.0, -32.0),
                side(r, 54.0, long),
                side(r, -long, -54.0),
                pin,
                arm,
            ];
            if cone > 0.0 {
                add.push(bar(10.0, -1.0, cone));
            }
            return Part::new(name, "", add, vec![], s.f("kg"));
        }
        _ => {}
    }
    let (h, high, inner, head) = (s.f("half"), s.f("high"), s.f("inner"), s.f("head"));
    let mut add = vec![if &s["shape"] == "square" {
        Shape::Box { lo: [p[0] - h, p[1] - h, p[2]], hi: [p[0] + h, p[1] + h, p[2] + high] }
    } else {
        Shape::Rod { a: p, along: up, long: high, r: h, inner: 0.0 }
    }];
    let mut cut = vec![];
    if inner > 0.0 {
        cut.push(Shape::Rod { a: [p[0], p[1], p[2] - 9.0], along: up, long: high + 18.0, r: inner, inner: 0.0 });
    }
    if head > 0.0 {
        // the coils stand over the stack on both sides
        let a = [p[0], p[1], p[2] - head];
        add.push(Shape::Rod { a, along: up, long: high + 2.0 * head, r: s.f("deep"), inner: s.f("lip") });
    }
    if s.f("slots") > 0.0 {
        cut.push(Shape::Lanes { x: p[0], y: p[1], slots: s.f("slots"), half: s.f("lane"), deep: s.f("deep") });
    }
    Part::new(name, "", add, cut, s.f("kg"))
}

/// Do the fingers touch the piece, and far enough down?
fn grip(c: &Cell, q: &Piece, poses: &[Pose], world: &Pose, when: &str) -> Vec<String> {
    let (lo, hi) = world.bounds(q.part.lo, q.part.hi);
    // of a carrier the handle is gripped
    let carrier = q.part.name.starts_with("Carrier");
    let (lo, hi) = if carrier { ([lo[0], lo[1], hi[2] - 26.0], hi) } else { (lo, hi) };
    let half = if carrier { 14.0 } else { (hi[0] - lo[0]) / 2.0 };
    let mid: P3 = std::array::from_fn(|i| (lo[i] + hi[i]) / 2.0);
    let mut empty = vec![];
    for f in c.parts.iter().filter(|p| p.name.starts_with("Finger") && !p.name.contains("foot")) {
        let (a, b) = poses[c.group(&f.group)].bounds(f.lo, f.hi);
        // the hand may stand along x or along y
        let off = |i: usize| (a[i] + b[i]) / 2.0 - mid[i];
        let i = if off(0).abs() > off(1).abs() { 0 } else { 1 };
        let gap = if a[i] > mid[i] { a[i] - mid[i] } else { mid[i] - b[i] } - half;
        let deep = hi[2].min(b[2]) - lo[2].max(a[2]);
        if gap.abs() > 0.5 || deep < 4.0 || off(1 - i).abs() > 1.0 {
            empty.push(format!("{when}: gap {gap:.1} mm and {deep:.0} mm deep"));
        }
    }
    empty
}

/// The coils stand over the stack. The end caps must have room for them and keep a wall.
fn heads(d: &Design) -> Finding {
    let mut wall = Worst::least();
    let pieces = d.rows("Motors/data/pieces.csv");
    for file in ["Motors/inputs/step_motors.csv", "Motors/inputs/magnet_motors.csv"] {
        for m in d.rows(file).iter() {
            let of = |r: &&Row| &r["piece"] == "wound" && r["motor"].trim_end_matches('B') == &m["motor"];
            let head = pieces.iter().find(of).map_or(f64::NAN, |r| r.f("head"));
            wall.see(m.f("front").min(m.f("back")) - head - 0.5, format!("{}, coil heads of {head} mm", &m["motor"]));
        }
    }
    least(
        "motorcell.coil_heads",
        "Wall of the end caps over the coil heads",
        round(wall.value().unwrap_or(f64::NAN), 2),
        "mm",
        1.0,
    )
    .worst(wall.at)
    .basis("a coil is as high over the stack as it is wide at the slot bottom, 0.5 mm of air and paper")
}

/// A value of inputs/process.csv.
pub fn process(d: &Design, name: &str) -> f64 {
    let list = d.rows("Motors/inputs/process.csv");
    list.iter().find(|r| &r["name"] == name).unwrap_or_else(|| panic!("no value {name}")).f("value")
}

// --- drives

/// Torque that the hardest move of each axis needs over what an unlucky motor of our own gives.
fn drives(c: &Cell, d: &Design) -> Vec<Finding> {
    let extra: HashMap<&str, f64> = // process force in N, or torque in Nm at the axis
        [("Press Z", process(d, "press_N")), ("Join Z", process(d, "bearing_N")), ("Grind Z", 20.0), ("Wind Z", 8.0), ("Join driver", 2.0), ("Grind spindle", 0.012), ("Cut feed", 0.203)].into(); // the small actuators have a check of their own, design/src/motorfit.py
    let heaviest = d.rows("Motors/data/pieces.csv").iter().map(|r| r.f("kg")).fold(0.0, f64::max);
    let mut slip = Worst::least();
    let low = margins(c, d, &|a| {
        let hand = ["Runner", "Shoulder"].iter().any(|w| a.name.starts_with(w)) && !a.name.contains("finger");
        let kg = if hand { heaviest } else { 0.0 };
        (extra.get(a.name.as_str()).copied().unwrap_or(0.0), kg, None)
    });
    // fingers: friction of the grip against weight and the fastest stop. One small actuator pushes the first rack, and a pinion gives half of it to the second one
    let small = d.rows("Motors/inputs/small_limits.csv");
    let push = small.iter().find(|r| &r["actuator"] == "A15").expect("an A15").f("force_N");
    let grip = (push - 1.0) * 0.9 / 2.0; // 1 N rubs in the rail, the teeth give 0.9. Assumption
    let moves = d.rows("Motors/data/moves.csv");
    let pieces = d.rows("Motors/data/pieces.csv");
    let heaviest = (moves.iter().filter(|r| &r["act"] == "take" && &r["by"] == "hand"))
        .flat_map(|r| pieces.iter().filter(move |q| q["motor"] == r["motor"] && q["piece"] == r["piece"]))
        .map(|r| r.f("kg"))
        .fold(0.0, f64::max);
    let stop = (9.81f64.powi(2) + 1.5f64.powi(2)).sqrt();
    slip.see(2.0 * 0.25 * grip / (heaviest * stop), format!("{heaviest:.2} kg, {grip:.0} N at each finger"));
    vec![
        least(
            "motorcell.torque",
            "Torque of an unlucky own motor over the hardest move of each axis of the cell",
            low.value(),
            "x",
            1.3,
        )
        .worst(low.at)
        .basis("masses of data/parts.csv, speeds of data/axes.csv, curves of data/motors.csv"),
        least(
            "motorcell.grip_force",
            "Friction of the fingers over the weight of the heaviest piece that the hand carries",
            slip.value(),
            "x",
            1.05,
        )
        .worst(slip.at)
        .basis("friction 0.25 of rubber pads on steel, both fingers")
        .note("The push of the actuator comes from a simulation. Nobody has tried it, and the reserve is small"),
    ]
}

/// Force in N or torque in Nm of the work at an axis, kg that it carries besides its own parts, and their kg m2 if it turns.
pub type Load = (f64, f64, Option<f64>);

/// Torque of an unlucky own motor over the hardest move of each axis.
pub fn margins(c: &Cell, d: &Design, load: &dyn Fn(&Axis) -> Load) -> Worst {
    let own = d.rows("Motors/data/motors.csv");
    let mut low = Worst::least();
    for a in &c.axes {
        let motor = a.row["motor"].trim_end_matches('B');
        let Some(m) = own.iter().find(|r| &r["motor"] == motor) else { continue };
        let curve: Vec<(f64, f64)> = m["curve_unlucky"]
            .split_whitespace()
            .filter_map(|q| q.split_once(':'))
            .map(|(n, t)| (num(n), num(t)))
            .collect();
        let per = a.row.f("per_turn");
        let (force, more, inertia) = load(a);
        let kg = c.load(&a.group) + more;
        let rotor = m.f("rotor_kgcm2") * 1e-4;
        let rpm = a.speed / per * 60.0;
        let eta = a.row.f("eff");
        let need = if a.turns {
            // turning load: every body as a point in its middle, plus its own size
            let j: f64 = turning(c, &a.group, a, if inertia.is_some() { 0.0 } else { more }) + inertia.unwrap_or(0.0);
            let ratio = per / 360.0; // of the axis for one of the motor
            let angle = a.accel.to_radians();
            (j * angle * ratio + force * ratio) / eta + rotor * angle / ratio
        } else {
            let lift = if a.way[2].abs() > 0.5 { kg * 9.81 } else { kg * 9.81 * 0.02 + 6.0 };
            let lead = per / 1000.0 / (2.0 * std::f64::consts::PI);
            // a press does not move fast while it presses
            let moving = kg * a.accel / 1000.0 + lift;
            (moving.max(force + lift) * lead) / eta + rotor * a.accel / 1000.0 / lead
        };
        let rub = 0.04 * curve[0].1;
        let slow = if force * 1.0 > 100.0 { rpm.min(200.0) } else { rpm };
        let margin = falling(slow, &curve) / (need + rub);
        low.see(margin, format!("{} with {}, {:.3} Nm at {slow:.0} rpm", a.name, &a.row["motor"], need + rub));
    }
    low
}

/// kg m² of everything that turns with an axis.
fn turning(c: &Cell, group: &str, a: &Axis, piece: f64) -> f64 {
    let home = c.home();
    let mut groups = vec![group.to_string()];
    let mut i = 0;
    while i < groups.len() {
        let next: Vec<String> = c.axes.iter().filter(|x| x.on == groups[i]).map(|x| x.group.clone()).collect();
        groups.extend(next);
        i += 1;
    }
    let mut j = 0.0;
    let mut far = 0.0f64;
    for p in c.parts.iter().filter(|p| groups.contains(&p.group)) {
        let (lo, hi) = c.pose(c.group(&p.group), &home).bounds(p.lo, p.hi);
        let mid: P3 = std::array::from_fn(|i| (lo[i] + hi[i]) / 2.0 - a.at[i]);
        let across: P3 = std::array::from_fn(|i| (hi[i] - lo[i]) * (1.0 - a.way[i].abs()));
        let away: P3 = std::array::from_fn(|i| mid[i] * (1.0 - a.way[i].abs()));
        j += p.kg * (dot(away, away) + dot(across, across) / 12.0) * 1e-6;
        far = far.max(dot(away, away).sqrt());
    }
    j + piece * ((if far > 200.0 { 380.0f64 } else { 20.0 }).powi(2)) * 1e-6
}

fn names(c: &Cell, d: &Design) -> Vec<String> {
    let mut out: Vec<String> = vec![];
    for r in d.rows(&c.table("data/moves.csv")).iter() {
        if !out.iter().any(|n| n == &r["motor"]) {
            out.push(r["motor"].into());
        }
    }
    out
}

/// Seconds of all moves of one motor by station, those of the runner apart.
pub fn timing(c: &Cell, d: &Design, motor: &str) -> BTreeMap<String, f64> {
    let mut at = c.home();
    let mut out: BTreeMap<String, f64> = BTreeMap::new();
    for r in d.rows(&c.table("data/moves.csv")).iter().filter(|r| &r["motor"] == motor) {
        let to = c.values(&r["to"]);
        let mut time = 0.0f64;
        for (k, v) in &to {
            time = time.max(seconds((v - at[*k]).abs(), c.axes[*k].speed, c.axes[*k].accel));
            at[*k] = if c.axes[*k].name == "Cut feed" { 0.0 } else { *v }; // the feed roll goes on from where it stands
        }
        let mine = to.iter().any(|t| c.axes[t.0].name.starts_with("Runner"));
        *out.entry(if mine { "runner".into() } else { r["station"].to_string() }).or_default() += time;
    }
    out
}

pub fn run(d: &Design) -> Vec<Finding> {
    look_at(d, 4)
}

/// Every fault on a line of its own.
pub fn every(d: &Design) -> bool {
    tell(&look_at(d, usize::MAX))
}

/// Prints results with every fault on a line of its own. Says whether all are good.
pub fn tell(all: &[Finding]) -> bool {
    for f in all {
        println!("{}", f.line());
        if f.status == Status::Fail {
            f.worst.split(", ").for_each(|w| println!("    {w}"));
        }
    }
    all.iter().all(|f| f.status == Status::Pass)
}

/// What a cell plays: hits, moves beyond an end, empty grips, and the text that says how much was looked at.
type Played = (Vec<Finding>, Vec<String>);

/// Bodies, screws, holds and moves of a cell. `twice`: played again with the tools of all other stations at work.
pub fn shapes(c: &Cell, d: &Design, area: &str, cell: &str, twice: bool, limit: usize) -> Played {
    let id = |what: &str| format!("{area}.{what}");
    let wants = |what: &str| d.wants(&id(what));
    let moves = wants("collisions") || wants("reach") || wants("empty_grip");
    let motors = if moves { names(c, d) } else { vec![] };
    let ways: &[bool] = if twice { &[false, true] } else { &[false] };
    let (still, (screw, count), runs) = std::thread::scope(|s| {
        let a = s.spawn(|| if wants("overlap") { standing(c, d) } else { vec![] });
        let b = s.spawn(|| if wants("screws") { screws(c, d) } else { (vec![], 0) });
        let r: Vec<_> = (motors.iter())
            .flat_map(|m| ways.iter().map(move |busy| (m, *busy)))
            .map(|(m, busy)| s.spawn(move || play(c, d, m, busy)))
            .collect();
        (a.join().unwrap(), b.join().unwrap(), r.into_iter().map(|t| t.join().unwrap()).collect::<Vec<_>>())
    });
    let mut hits: BTreeMap<String, String> = BTreeMap::new();
    let (mut beyond, mut empty, mut poses) = (vec![], vec![], 0);
    for r in runs {
        hits.extend(r.hits);
        beyond.extend(r.beyond);
        empty.extend(r.empty);
        poses += r.poses;
    }
    beyond.sort();
    beyond.dedup();
    empty.sort();
    empty.dedup();
    let hits: Vec<String> = hits.into_iter().map(|(k, v)| format!("{k} ({v})")).collect();
    let seen =
        format!("{} parts, {} programs, {poses} positions, grid of {GRID} points a side", c.parts.len(), motors.len());
    let mut out = vec![
        none(&id("overlap"), &format!("Parts of the {cell} that stand inside each other"), "pairs", &still, limit)
            .basis(&seen),
        none(
            &id("screws"),
            "Screws that miss a part, hold with too little thread or meet another one",
            "faults",
            &screw,
            limit,
        )
        .basis(format!("{count} screws of data/screws.csv, followed through the bodies")),
        none(
            &id("loose"),
            "Parts that nothing holds",
            "parts",
            &if wants("loose") { loose(c, d) } else { vec![] },
            limit,
        )
        .basis("followed from the shelf and the floor through screws, clamps and slides"),
        none(&id("collisions"), &format!("Bodies that meet while the {cell} works"), "pairs", &hits, limit)
            .basis(&seen)
            .note(if twice { "Played twice: alone, and with the tools of all other stations at work" } else { "" }),
        none(&id("reach"), "Moves beyond the end of an axis", "moves", &beyond, limit),
    ];
    out.retain(|f| d.wants(&f.id));
    (out, empty)
}

fn look_at(d: &Design, limit: usize) -> Vec<Finding> {
    let c = Cell::read(d);
    let (mut out, empty) = shapes(&c, d, "motorcell", "motor cell", true, limit);
    // the frame counts 1.5 times the weight of the machines and 100 N on each shelf panel
    let mut counted = Worst::least();
    let light = d.rows("Frame/light.csv");
    for q in d.json("data/frame_source.json").as_array().into_iter().flatten() {
        let v = |i: usize| q[i].as_f64().unwrap_or(f64::NAN);
        let shelf = q[0].as_str().is_some_and(|n| n.starts_with("Shelf panel")) && (v(3) + v(6) - 915.0).abs() < 1.0;
        let mine = |p: &&Part| {
            let mid: P3 = std::array::from_fn(|i| (p.lo[i] + p.hi[i]) / 2.0);
            p.lo[2] > 910.0 && (v(1)..v(1) + v(4)).contains(&mid[0]) && (v(2)..v(2) + v(5)).contains(&mid[1])
        };
        let n = if shelf { c.parts.iter().filter(mine).map(|p| p.kg * 9.81).sum() } else { 0.0 };
        if n > 0.0 {
            let row = light.iter().find(|r| num(&r["id"]) == v(9));
            let load = row.map_or(f64::NAN, |r| r.f("load_N"));
            counted
                .see(load / (1.5 * n + 100.0), format!("panel {} at x {:.0} carries {n:.0} N of the cell", v(9), v(1)));
        }
    }
    out.extend([
        none("motorcell.empty_grip", "Grips in which a finger does not touch the piece", "grips", &empty, limit)
            .basis("less than 0.5 mm of gap, at least 4 mm deep"),
        least("motorcell.shelf", "Load that the frame is designed for over the load of the cell, weakest shelf panel", round(counted.value().unwrap_or(f64::NAN), 2), "x", 1.0)
            .worst(counted.at)
            .basis("Frame/light.csv, with 1.5 times the weight and 100 N as for every machine. Sag and stress of the panels are checked with the frame"),
    ]);
    out.push(heads(d));
    out.extend(drives(&c, d));
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_turn_brings_a_point_round_its_axis() {
        let p = Pose::turn([0.0, 0.0, 1.0], [10.0, 0.0, 0.0], 90.0);
        let q = p.out([20.0, 0.0, 5.0]);
        assert!((q[0] - 10.0).abs() < 1e-9 && (q[1] - 10.0).abs() < 1e-9 && (q[2] - 5.0).abs() < 1e-9);
        let b = p.back(q);
        assert!((b[0] - 20.0).abs() < 1e-9 && b[1].abs() < 1e-9);
    }

    #[test]
    fn a_bar_in_its_bore_does_not_collide_and_beside_it_does() {
        let along = [0.0, 0.0, 1.0];
        let rod = |x: f64, r: f64| Shape::Rod { a: [x, 0.0, 0.0], along, long: 10.0, r, inner: 0.0 };
        let block = Part::new(
            "block",
            "",
            vec![Shape::Box { lo: [-5.0, -5.0, 0.0], hi: [5.0, 5.0, 10.0] }],
            vec![rod(0.0, 3.0)],
            1.0,
        );
        let bar = |x| Part::new("bar", "", vec![rod(x, 2.9)], vec![], 1.0);
        assert!(clash(&block, &HOME, &bar(0.0), &HOME).is_none());
        assert!(clash(&block, &HOME, &bar(1.0), &HOME).is_some());
    }

    #[test]
    fn a_block_one_millimetre_deep_in_a_large_angle_is_seen() {
        let plate = |lo: P3, hi: P3| Shape::Box { lo, hi };
        let legs = vec![plate([0.0; 3], [300.0, 300.0, 10.0]), plate([0.0; 3], [10.0, 300.0, 300.0])];
        let angle = Part::new("angle", "", legs, vec![], 1.0);
        let block = |x: f64| Part::new("block", "", vec![plate([x, 100.0, 100.0], [200.0; 3])], vec![], 1.0);
        assert!(clash(&angle, &HOME, &block(9.0), &HOME).is_some());
        assert!(clash(&angle, &HOME, &block(10.0), &HOME).is_none());
    }
}
